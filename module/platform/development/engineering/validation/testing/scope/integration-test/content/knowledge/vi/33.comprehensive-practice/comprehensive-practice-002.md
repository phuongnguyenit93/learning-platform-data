# Phát hiện test pass giả do chưa flush hoặc transaction chưa commit

## 1. Bài toán tổng hợp: test xanh nhưng dữ liệu không tồn tại sau request

Một nhóm phát triển Order Service bằng Spring Boot và Spring Data JPA. Integration test gọi `orderService.placeOrder()`, dùng repository đọc lại Order ngay trong test và assert rằng Order có trạng thái `PLACED`. Test PASS. Khi chạy thật, PostgreSQL từ chối một ràng buộc ở lúc flush hoặc commit, transaction rollback và API trả lỗi. Tại sao test không phát hiện?

Ba diễn biến có thể khác nhau:

~~~text
TEST ĐỌC TRONG CÙNG PERSISTENCE CONTEXT
  entity.setStatus(PLACED)
  repository.findById(id) -> entity object trong memory
  assertion PASS

DATABASE CHƯA NHẬN SQL
  JPA thay đổi state, chờ flush
  unique / FK / NOT NULL violation có thể chưa nổ
  test kết thúc, test-managed transaction rollback

PRODUCTION
  HTTP request -> service transaction
  Hibernate flush / DB COMMIT -> constraint failure
  transaction rollback -> Order không tồn tại như test đã kết luận
~~~

Một trường hợp khác tinh vi hơn: test đã gọi `entityManager.flush()` và PostgreSQL đã thực thi SQL nhưng dữ liệu vẫn **chưa commit**; một connection/consumer độc lập không nhìn thấy dữ liệu. Nếu test gọi code “sau commit” trong cùng transaction rồi assert trên mock, nó có thể báo xanh dù callback sẽ không chạy sau rollback.

**Mục tiêu bài học:** xây dựng kiểm thử tích hợp có khả năng phân biệt **đã đổi object trong memory**, **đã flush SQL**, **transaction thực sự commit**, **connection độc lập quan sát được committed state**, và **tác dụng phụ sau commit đã hoàn tất**. Đây là bài thực hành tổng hợp của chương **Thực hành tổng hợp**, trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**: thiết kế kiểm thử tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để CI ổn định.

Sau bài học, bạn có thể:

1. Tạo một test **cố ý xanh giả**, ghi lại lý do sai và sửa thành test có bằng chứng thật.
2. Chủ động flush và clear persistence context để phát hiện lỗi SQL/constraint trước khi test rollback.
3. Xác minh COMMIT bằng `TestTransaction` hoặc application transaction thực; đọc lại bằng transaction/connection độc lập.
4. Phân biệt mặc định rollback của Spring test với commit của request HTTP chạy ở server thread.
5. Kiểm tra atomicity giữa Order và transactional outbox, callback sau commit, publisher Kafka và consumer effects.
6. Thiết kế negative controls, fault injection, fixture ownership, test isolation và CI diagnostics đủ phân biệt xanh thật và xanh giả.

> **Nguyên tắc:** không kết luận “đã lưu thành công” chỉ vì repository trả entity, `saveAndFlush()` không ném lỗi hoặc test đọc lại từ cùng persistence context. Phải khớp **mức bằng chứng** với điều requirement thực sự cần.

## 2. Thang bằng chứng: từ object state đến hiệu ứng bền vững

| Mức | Quan sát | Bằng chứng cho điều gì? | Chưa chứng minh |
| --- | --- | --- | --- |
| 0 | Java entity có field mới | Object trong JVM đã đổi | SQL đã chạy |
| 1 | `repository.save(...)` trả entity | Entity được persist/merge trong context theo JPA semantics | DB đã commit |
| 2 | `EntityManager.flush()` hoàn thành | Provider đã cố đồng bộ pending writes xuống DB; lỗi SQL tức thời có thể xuất hiện | Transaction đã commit |
| 3 | Transaction manager commit thành công | Transaction được framework coi là đã commit | Kafka/HTTP side effect đã hoàn tất |
| 4 | Reader ở transaction mới đọc được | State đã commit và visible theo isolation/replica rules | Consumer đã xử lý |
| 5 | Outbox row đã commit | Ý định publish đã bền vững cùng business state | Broker đã acknowledge |
| 6 | Kafka producer acknowledgement | Broker đã acknowledge record theo producer settings | Consumer DB commit |
| 7 | Consumer/provider ledger đã commit | Side effect được xác minh ở boundary riêng | Mọi observer eventual đều đã cập nhật |

Không phải mọi test cần mức 7. Test mapper/validation chỉ cần logic, repository test cần SQL constraints, workflow test cần committed state, cross-service test cần broker/provider outcome. **Đặt assertion sai tầng** là nguồn gốc lớn của test pass giả.

### 2.1. Flush, commit và visibility khác nhau thế nào?

~~~mermaid
sequenceDiagram
    participant T as Test or Service
    participant EM as JPA EntityManager
    participant DB as PostgreSQL Tx A
    participant R as Independent Reader Tx B
    T->>EM: persist(order)
    Note over EM: Pending INSERT
    T->>EM: flush()
    EM->>DB: INSERT order
    DB-->>EM: SQL accepted
    R->>DB: SELECT under READ COMMITTED
    Note over R: Cannot see uncommitted row
    T->>DB: COMMIT
    DB-->>T: Commit succeeds
    R->>DB: SELECT in fresh statement/snapshot
    Note over R: Committed row visible
~~~

Sơ đồ mô tả trường hợp PostgreSQL thông thường với reader ở `READ COMMITTED` và không dùng cache/replica trễ. Reader transaction giữ snapshot `REPEATABLE READ` cũ có thể tiếp tục không nhìn thấy row đến khi khởi tạo transaction mới. Kết quả từ read replica bất đồng bộ có thể trễ dù primary đã commit.

### 2.2. Flush không đồng nghĩa durable commit

`flush()` gửi pending SQL để DB kiểm tra những ràng buộc được đánh giá tại thời điểm statement. Transaction có thể rollback sau đó; các ràng buộc deferred đến commit vẫn có thể fail. `saveAndFlush()` là **save + flush**, không phải “save + commit”.

### 2.3. Java exception không phải chỉ dấu duy nhất

Một method return bình thường không chứng minh đã commit nếu transaction do caller/test mở vẫn active. Với `@Transactional` service, commit thường xảy ra khi call qua proxy hoàn tất **nếu service thực sự sở hữu transaction**; nếu join transaction của test thì method return không gây commit. Phải biết ai là transaction owner.

## 3. Hibernate/JPA: cơ chế khiến test đọc thấy dữ liệu chưa commit

JPA sử dụng **persistence context** (first-level cache/identity map) để quản lý entity. Với managed entity:

~~~java
Order order = entityManager.find(Order.class, orderId);
order.setStatus(OrderStatus.PLACED);

Order again = entityManager.find(Order.class, orderId);
assertThat(again.getStatus()).isEqualTo(OrderStatus.PLACED);
~~~

Assertion có thể PASS nhờ cùng object identity, ngay cả khi chưa có `UPDATE` nào chạy. Dirty checking thường tạo SQL khi flush (do commit, explicit flush hoặc trước query theo flush mode/provider).

### 3.1. Flush timing không tuyệt đối giống mọi provider

`FlushModeType.AUTO` có thể khiến provider flush trước một số queries hoặc lúc commit; `COMMIT` thay đổi timing. Với identifier strategy `IDENTITY`, SQL `INSERT` có thể xảy ra sớm để lấy ID; với sequence allocator, có thể chưa insert. Vì vậy đừng dạy quy tắc sai rằng “`save()` luôn không gửi SQL” hoặc “`findById()` luôn query database”.

### 3.2. Entity state và persistence context

| State | Mô tả | Hiểu nhầm cần tránh |
| --- | --- | --- |
| Transient | Object mới, chưa managed | Có ID trong object không chứng minh row tồn tại |
| Managed | Được persistence context theo dõi | Thay field không bảo đảm UPDATE đã flush |
| Detached | Không còn managed | Thay detached object không tự đồng bộ DB |
| Removed | Đã đánh dấu xóa | Row có thể chưa DELETE đến lúc flush |

### 3.3. `clear()` có ích nhưng không thay commit

Sau `entityManager.flush(); entityManager.clear();`, subsequent repository load phải đi qua DB hoặc cache khác theo cấu hình, thay vì returning cùng managed object. Điều này phát hiện lỗi “đọc lại Java object” nhưng nếu vẫn trong **cùng transaction**, query sẽ thấy chính uncommitted writes của nó. Chỉ **reader độc lập sau commit** mới kiểm tra được độ bền/visibility.

### 3.4. Second-level cache và query cache

Hibernate second-level cache, Spring `@Cacheable` hoặc Redis có thể trả data cũ/mới khác DB. Khi test yêu cầu chứng minh committed state, sử dụng JDBC reader độc lập với persistence context và tránh cache. Test cache behavior nên là bài riêng, không trộn cache-hit thành DB proof.

## 4. Spring TestContext: `@Transactional` test thường rollback

Spring TestContext hỗ trợ **test-managed transaction**. Khi test method/class dùng `@Transactional` với `TransactionalTestExecutionListener`, transaction thường bắt đầu trước test method và **rollback mặc định** sau test. Setup/teardown chạy trong những phase nhất định có thể cũng tham gia transaction; callbacks có quy tắc riêng.

~~~java
@SpringBootTest
@Transactional
class MisleadingOrderIT {

    @Autowired OrderService orderService;
    @Autowired OrderRepository orderRepository;

    @Test
    void greenButDoesNotProveCommittedOrder() {
        UUID id = orderService.placeOrder(command()).id();

        assertThat(orderRepository.findById(id)).isPresent();
        // PASS, nhưng test-managed transaction còn mở.
        // Spring TestContext thường ROLLBACK sau test.
    }
}
~~~

Nếu `OrderService.placeOrder` dùng propagation `REQUIRED`, nó thường **join transaction của test**, không commit khi service method return. Test pass chứng minh rất ít về production commit boundary.

### 4.1. `@DataJpaTest` mặc định transactional và rollback

Repository slices thường thuận tiện vì mỗi test rollback dữ liệu, nhưng test đang chứng minh flush/commit/visibility cần chủ ý chuyển boundary. `@DataJpaTest` cũng có thể sử dụng embedded DB thay PostgreSQL nếu chưa cấu hình Testcontainers đúng, gây false confidence về SQL dialect và constraint semantics.

### 4.2. `@Rollback(false)` và `@Commit`

Các annotation này điều chỉnh việc Spring **kết thúc test-managed transaction bằng commit** thay vì rollback. Nhưng commit thường diễn ra **sau test method**, nên assertion bên trong method trước commit vẫn không tự chứng minh commit thành công. Một lỗi commit cuối test vẫn có thể khiến test fail; tuy nhiên nếu cần assert committed DB state và callbacks sau commit, phải tổ chức phase/boundary bằng `TestTransaction` hoặc `@AfterTransaction`.

### 4.3. `@AfterTransaction`

`@AfterTransaction` chạy sau khi test-managed transaction kết thúc (với Spring test-managed transaction tương ứng). Có thể đặt assertion về committed state tại đây nếu test được cấu hình commit và fixture/run IDs còn truy cập được. Nó không phải mọi test lifecycle callback nói chung; đảm bảo cần transaction thực và nắm rõ cleanup.

### 4.4. Các lời khẳng định sai thường gặp

- “Repository tìm thấy entity nên đã ghi DB”: có thể chỉ thấy object trong persistence context.
- “Tôi đã `flush()` nên đã commit”: flush vẫn nằm trong transaction.
- “Service có `@Transactional` nên đã commit”: nếu join test transaction thì chưa.
- “Test PASS và rollback sạch nên production sẽ PASS”: rollback có thể bỏ qua lỗi commit hoặc after-commit behavior.
- “`@DirtiesContext` làm transaction commit”: không; nó chỉ ảnh hưởng Spring context cache.

## 5. Bài toán xuyên suốt: Order và transactional outbox

Ví dụ một Order API tạo đơn và ghi event intent để publisher gửi Kafka:

~~~text
Client POST /orders
   |
OrderController
   |
OrderService.placeOrder()  @Transactional
   |-- INSERT orders
   |-- INSERT outbox_events
   +-- COMMIT (atomic)
           |
Outbox publisher (async)
   +-- Kafka order.created
           |
Order consumer
   +-- update downstream view
~~~

### 5.1. Business invariants

1. Đơn hợp lệ: Order và outbox event cùng commit, không có “Order tồn tại nhưng event intent mất”.
2. Nếu outbox insert thất bại: **cả Order lẫn outbox rollback**.
3. Chỉ publish event sau khi intent đã commit và publisher lấy được row.
4. Khi Kafka down: Order/outbox vẫn có thể commit; event ở trạng thái retryable theo contract.
5. Kafka ack không chứng minh consumer đã hoàn thành; kiểm tra boundary riêng nếu requirement cần.
6. Retry publisher/redelivery không tạo duplicate business effect, nhờ stable event ID và consumer idempotency.

### 5.2. Data model minh họa

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    test_run_id VARCHAR(80) NOT NULL,
    external_ref VARCHAR(120) NOT NULL UNIQUE,
    status VARCHAR(40) NOT NULL,
    total_cents BIGINT NOT NULL CHECK (total_cents > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL REFERENCES orders(id),
    event_type VARCHAR(100) NOT NULL,
    payload_json JSONB NOT NULL,
    published_at TIMESTAMPTZ NULL,
    test_run_id VARCHAR(80) NOT NULL
);

CREATE INDEX idx_outbox_run ON outbox_events(test_run_id);
~~~

Đây là schema teaching example, không phải migration bắt buộc cho mọi project. Với production schema không có `test_run_id`, có thể dùng namespace ở business key và fixture registry thay vì sửa production model tùy tiện.

### 5.3. Service skeleton

~~~java
@Service
class OrderService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    OrderService(OrderRepository orders, OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public PlaceOrderResult placeOrder(PlaceOrderCommand command) {
        Order order = new Order(
            command.orderId(),
            command.testRunId(),
            command.externalRef(),
            OrderStatus.PLACED,
            command.totalCents()
        );
        orders.save(order);

        OutboxEvent event = new OutboxEvent(
            command.eventId(),
            order.getId(),
            "order.created",
            command.eventJson(),
            command.testRunId()
        );
        outbox.save(event);
        return new PlaceOrderResult(order.getId(), event.getEventId());
    }
}
~~~

Các constructors, repository types, DTOs và JSON serialization là helpers giả định. **Service return value không phải chứng cứ commit** nếu caller/test đang giữ transaction. Bài thực hành tiếp theo sẽ tạo test đỏ có mục đích và sửa bằng các read boundaries.

## 6. Testcontainers: dùng PostgreSQL thật cho bằng chứng SQL

H2/embedded DB không thay thế được PostgreSQL khi cần kiểm tra `JSONB`, constraint timing, SQLSTATE, transaction isolation, locks, commit và JDBC driver semantics. Dùng PostgreSQL Testcontainers với schema/migrations giống production.

~~~java
@Testcontainers
@SpringBootTest
class OrderCommitIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
~~~

Ví dụ dùng Testcontainers JUnit Jupiter và Spring TestContext hỗ trợ dynamic properties. Thêm dependencies, migrations và cấu hình thay thế embedded DB theo dự án; image tag cần được pin theo policy ứng dụng. Nếu lifecycle container kết thúc nhưng cached Spring context còn giữ JDBC URL cũ, tests khác có thể fail ngẫu nhiên. Container scope phải phù hợp context reuse.

### 6.1. Hai reader khác nhau

- `JpaRepository` trong transaction hiện tại: kiểm tra domain mapping và dirty checking, có thể thấy uncommitted writes.
- `JdbcTemplate`/JDBC connection mới, transaction độc lập: kiểm tra state đã commit và SQL constraints thật.

Nếu datasource pool trả lại cùng physical connection sau transaction kết thúc, điều quan trọng là **không còn cùng active transaction/snapshot/persistence context**, chứ không phải physical connection phải khác vĩnh viễn. Khi kiểm tra **trước commit**, dùng concurrent independent transaction/connection thật.

### 6.2. Không dùng annotation theo thói quen

Test cần xác minh commit thường **không gắn `@Transactional` lên toàn test**; để application service tự sở hữu transaction, gọi qua Spring proxy rồi đọc bằng connection mới. Với trường hợp cần điều khiển test transaction bằng tay, dùng `TestTransaction` có chủ đích.

## 7. Test pass giả loại A: `save()` chưa flush SQL

Giả sử `orders.external_ref` có unique constraint, `orders.total_cents` có CHECK > 0. Test dưới đây có thể xanh giả:

~~~java
@DataJpaTest
class FalseGreenRepositoryIT {
    @Autowired OrderRepository orders;

    @Test
    void misleadingSaveAssertion() {
        Order invalid = orderWithInvalidTotal(-100);
        orders.save(invalid);

        assertThat(invalid.getTotalCents()).isEqualTo(-100);
        // Assertion chỉ xác minh Java object đang chứa -100.
        // Không chứng minh SQL được chấp nhận hoặc commit.
    }
}
~~~

Trong một số ID generation/flush modes, database có thể nhận INSERT sớm và test đã fail trước assertion; vì vậy đây là **pattern rủi ro**, không bảo đảm tái hiện trên mọi ORM setup. Muốn thí nghiệm deterministic, dùng managed entity update rồi kiểm soát explicit flush:

~~~java
@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
class ConstraintFlushIT {
    @Autowired EntityManager entityManager;
    @Autowired OrderRepository orders;

    @Test
    void invalidManagedUpdateFailsWhenFlushed() {
        Order valid = existingManagedOrderWithPositiveTotal();
        valid.setTotalCents(-100);

        // Trước flush: object đã đổi nhưng DB chưa chắc chạy UPDATE.
        assertThat(valid.getTotalCents()).isEqualTo(-100);

        assertThatThrownBy(entityManager::flush)
            .isInstanceOf(PersistenceException.class);
    }
}
~~~

`existingManagedOrderWithPositiveTotal` phải seed hợp lệ và bảo đảm entity là managed, constraint thật được migration tạo. Spring/provider có thể wrap `PersistenceException` thành type khác nếu gọi qua repository/translation layer; test thực nên inspect cause/SQLSTATE theo contract. Trong PostgreSQL, CHECK thường được kiểm tra ở statement execution, do đó explicit flush làm lỗi xuất hiện khi UPDATE được gửi.

### 7.1. Sửa test theo yêu cầu

- Mục tiêu “SQL constraint có hiệu lực”: explicit flush và assert exception/root SQLSTATE trong transaction test.
- Mục tiêu “business operation commit thành công”: để service sở hữu transaction, assert committed DB state từ reader riêng.
- Mục tiêu “commit bị từ chối”: cần kiểm tra exception tại transaction completion/commit, không chỉ `flush()`.

### 7.2. `flush()` để làm lộ lỗi, không tự làm test xanh

Nếu after flush test vẫn rollback theo mặc định, việc `flush()` không ném lỗi chỉ chứng minh SQL ở thời điểm đó hợp lệ. Không suy ra row sẽ tồn tại sau test. Nếu statement bị fail trong PostgreSQL transaction, cần rollback, không tiếp tục query/flush trong cùng failed transaction để rút kết luận mới.
## 8. Test pass giả loại B: flush thành công nhưng transaction chưa commit

Đây là lỗ hổng thường gặp nhất trong integration tests: SQL được database chấp nhận nhưng chỉ trong transaction riêng của test. Reader ở cùng connection nhìn thấy row; reader độc lập không thấy. Để quan sát rõ ràng, dùng PostgreSQL JDBC thật:

~~~java
@Test
void flushLikeSqlExecutionDoesNotMeanCommit() throws Exception {
    UUID orderId = UUID.randomUUID();
    String runId = "it-" + UUID.randomUUID();
    String externalRef = runId + "-order";

    try (Connection writer = dataSource.getConnection();
         Connection reader = dataSource.getConnection()) {

        writer.setAutoCommit(false);
        reader.setAutoCommit(true); // Mỗi SELECT là transaction mới.

        try (PreparedStatement insert = writer.prepareStatement("""
                INSERT INTO orders
                    (id, test_run_id, external_ref, status, total_cents)
                VALUES (?, ?, ?, 'PLACED', 5000)
                """)) {
            insert.setObject(1, orderId);
            insert.setString(2, runId);
            insert.setString(3, externalRef);
            assertThat(insert.executeUpdate()).isEqualTo(1);
        }

        assertThat(countOrders(writer, orderId)).isEqualTo(1);
        assertThat(countOrders(reader, orderId)).isZero();

        writer.commit();

        assertThat(countOrders(reader, orderId)).isEqualTo(1);
    }
    // Cleanup scoped by runId on a separate committed connection.
}

private long countOrders(Connection connection, UUID id)
        throws SQLException {
    try (PreparedStatement statement = connection.prepareStatement(
            "SELECT count(*) FROM orders WHERE id = ?")) {
        statement.setObject(1, id);
        try (ResultSet rows = statement.executeQuery()) {
            rows.next();
            return rows.getLong(1);
        }
    }
}
~~~

Code là skeleton của test class đã inject `DataSource` và apply migration `orders`. `countOrders` ở ví dụ phải nằm trong cùng class/helper. **Chạy cleanup bằng ID chính xác trong `finally` hoặc test-owned resource scope**; chú thích “cleanup” một mình không tự dọn dữ liệu.

### 8.1. Vì sao test này thuyết phục?

- INSERT đã thực thi thành công trong writer transaction.
- Writer SELECT trả 1, chứng minh chính transaction thấy pending write.
- Reader SELECT trước commit trả 0, chứng minh chưa visible bên ngoài.
- Reader SELECT sau commit trả 1, chứng minh committed visibility.

Không cần đoán từ JPA logger có `insert into orders`. Log SQL cho thấy statement được gửi, **không có nghĩa COMMIT đã thành công**.

### 8.2. Thử nhánh rollback

Thay `writer.commit()` bằng `writer.rollback()`, assert reader vẫn trả 0. Với test-managed transaction mặc định rollback, đây mới là outcome thực nếu test không chủ động commit.

### 8.3. Phạm vi kết luận

PostgreSQL `READ COMMITTED` reader nhìn commit mới ở statement kế tiếp. Reader `REPEATABLE READ` đang giữ snapshot cũ hoặc replica async có thể không thấy ngay; trường hợp đó không tự chứng minh writer chưa commit. Để kiểm tra commit thật, chọn connection mới trên primary và transaction/snapshot mới.

## 9. Test pass giả loại C: Spring service join transaction test

Đặt `@Transactional` trên một test có thể khiến production service không bao giờ được thử ở commit boundary:

~~~java
@SpringBootTest
@Transactional
class MisleadingServiceIT {
    @Autowired OrderService orderService;
    @Autowired OrderRepository orders;

    @Test
    void doesNotProveCommit() {
        UUID orderId = UUID.randomUUID();
        PlaceOrderResult result = orderService.placeOrder(
            validCommand(orderId)
        );

        assertThat(orders.findById(result.orderId()))
            .isPresent(); // Test transaction vẫn active.
    }
}
~~~

### 9.1. Vì sao service không commit?

Khi transaction propagation mặc định là `REQUIRED`, transaction interceptor thường tham gia transaction test đã mở. Service trả result, còn **test-managed transaction** giữ quyền quyết định commit/rollback. Cuối test Spring rollback theo mặc định, nên bên ngoài không có Order.

### 9.2. Cách sửa nhanh nhất: không bọc toàn test trong transaction

~~~java
@SpringBootTest
class CommittedServiceIT {
    @Autowired OrderService orderService;
    @Autowired JdbcTemplate jdbc;

    @Test
    void orderAndOutboxAreCommitted() {
        String runId = uniqueRunId();
        PlaceOrderCommand command = validCommand(runId);

        PlaceOrderResult result =
            orderService.placeOrder(command);

        assertThat(countOrder(jdbc, result.orderId()))
            .isEqualTo(1);
        assertThat(countOutbox(jdbc, result.eventId()))
            .isEqualTo(1);
    }
}
~~~

Các helpers/DTO ở đây minh họa. Test này cần service được gọi qua **Spring proxy**, service `@Transactional` thực sự quản lý commit, JDBC đọc ở transaction mới và cleanup bằng run ID. Nếu service có `@Async` hoặc trả `202 Accepted` để worker xử lý sau, return value của service có thể chỉ là acceptance; lúc đó phải await committed state của worker bằng deadline.

### 9.3. Không đưa repository assertion vào cùng service transaction

Một test gọi `orderRepository.findById()` bên trong cùng `@Transactional` method đang thử không chứng minh commit. Đặt assertion **sau khi service call hoàn tất** ở test không transactional, dùng JDBC độc lập.

## 10. Điều khiển transaction test một cách có chủ đích với `TestTransaction`

Đôi khi test cần setup/execute trong test-managed transaction rồi chủ động commit trước khi assert. Spring cung cấp `org.springframework.test.context.transaction.TestTransaction` khi có transaction đang được test framework quản lý.

~~~java
@SpringBootTest
@Transactional
class ExplicitCommitIT {
    @Autowired OrderService orderService;
    @Autowired JdbcTemplate jdbc;

    @Test
    void committedStateIsVisibleAfterTestTransactionEnds() {
        String runId = uniqueRunId();
        PlaceOrderResult result =
            orderService.placeOrder(validCommand(runId));

        assertThat(TestTransaction.isActive()).isTrue();

        TestTransaction.flagForCommit();
        TestTransaction.end(); // Commit test-managed transaction now.

        assertThat(TestTransaction.isActive()).isFalse();
        assertThat(countOrder(jdbc, result.orderId()))
            .isEqualTo(1);
        assertThat(countOutbox(jdbc, result.eventId()))
            .isEqualTo(1);
    }
}
~~~

Các helpers phải hiện thực, và test phải dọn committed rows theo run ID sau khi hoàn tất. `TestTransaction.end()` sẽ kết thúc transaction theo flag đã đặt; nếu commit fail, exception phải làm test FAIL. Khi test method không còn trong test transaction, `JdbcTemplate` autocommit query là fresh read. Không gọi `flagForCommit` trong một test không có active test-managed transaction.

### 10.1. Tạo một phase mới với `TestTransaction.start()`

Sau `end()` có thể `start()` để mở một test-managed transaction mới; useful cho một phase đọc tiếp, nhưng nếu transaction mới rollback, mọi writes của phase đó bị rollback. Không coi transaction mới là bằng chứng durable của phase cũ nếu query bị JPA cache che; clear/reader JDBC thích hợp.

### 10.2. `@AfterTransaction` như nơi assert

Nếu test method được đánh dấu `@Commit`, có thể dùng `@AfterTransaction` để assert committed state vì callback chạy sau test transaction. Tuy nhiên nếu class có nhiều methods, field state/test instance lifecycle và cleanup phải được quản lý rõ để callback đọc đúng run. Test method thường dễ đọc hơn khi explicit `TestTransaction.end()` đặt ngay trước JDBC assertions.

### 10.3. Đừng commit tất cả tests chỉ để “trông thật”

Nhiều tests repository có mục tiêu nhanh và isolated; rollback mặc định là hợp lý. Chỉ các scenarios yêu cầu committed visibility, constraint deferred, after-commit behavior mới chủ động commit. Mỗi test committed cần cleanup theo ownership và không chạy `DELETE FROM orders` không điều kiện.

## 11. Test pass giả loại D: entity cache làm query trông như DB proof

Ví dụ:

~~~java
@Transactional
@Test
void deceptiveReadback() {
    Order order = managedOrder();
    order.setStatus(OrderStatus.PAID);

    assertThat(repository.findById(order.getId()))
        .get()
        .extracting(Order::getStatus)
        .isEqualTo(OrderStatus.PAID);
}
~~~

Với persistence context quản lý cùng object, test có thể đọc state vừa sửa dù SQL UPDATE chưa chạy. Sửa theo hai tầng:

~~~java
entityManager.flush(); // Phát lộ statement-time DB constraints.
entityManager.clear(); // Không dùng managed object cũ.

Order reloaded = repository.findById(orderId)
    .orElseThrow();
assertThat(reloaded.getStatus()).isEqualTo(OrderStatus.PAID);
~~~

**Nhưng:** nếu code vẫn trong cùng transaction, reload thấy chính uncommitted changes. Để kiểm tra committed durability, kết thúc transaction trước rồi query qua reader độc lập. Không coi `clear()` là một lệnh commit.

### 11.1. Native SQL hay JPA query?

JPA JPQL query trong `FlushModeType.AUTO` có thể trigger flush và vẫn đọc trong cùng transaction. Native JDBC reader từ connection độc lập giúp tách persistence context và transaction. Một test có thể cần cả hai: JPA mapping assertion và committed JDBC assertion.

## 12. Test qua HTTP thật: transaction nằm ở server thread

Một `@SpringBootTest(webEnvironment = RANDOM_PORT)` chạy embedded server và client gọi qua socket thật. Request được xử lý trong server thread, thường **không dùng transaction test-managed của JUnit thread**.

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderHttpCommitIT {
    @Autowired TestRestTemplate rest;
    @Autowired JdbcTemplate jdbc;

    @Test
    void returnsCreatedOnlyAfterServiceCommit() {
        String runId = uniqueRunId();
        PlaceOrderHttpRequest request = validHttpRequest(runId);

        ResponseEntity<PlaceOrderHttpResponse> response =
            rest.postForEntity(
                "/orders",
                request,
                PlaceOrderHttpResponse.class
            );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        UUID id = response.getBody().orderId();
        assertThat(countOrder(jdbc, id)).isEqualTo(1);
    }
}
~~~

`TestRestTemplate` có thể được cung cấp khi dùng Spring Boot web test dependencies; API/DTO ở trên là illustrative, version-specific imports cần kiểm chứng. Không dùng `@Transactional` trên test và tin nó rollback dữ liệu server thread; phải cleanup committed data.

### 12.1. So với `MockMvc`

| Cách gọi | Boundary đang kiểm tra | Transaction implication |
| --- | --- | --- |
| Service method trực tiếp từ `@Transactional` JUnit test | Spring service bean | `REQUIRED` thường join test transaction |
| `MockMvc` synchronous request | Spring MVC stack không mở real socket | Có thể ở test thread và join test-managed transaction; tùy async handling |
| `RANDOM_PORT` + HTTP client | TCP/HTTP + server request thread | Server transaction thường độc lập với JUnit transaction |
| Application/service gọi async worker | Queue/thread/process khác | Phải await worker committed effect |

`MockMvc` rất hữu ích cho validation/controller/security và MVC serialization, không tự thấp cấp hơn về chất lượng. Chỉ cần tránh suy nó kiểm tra same commit boundary như real HTTP server. Nếu `MockMvc` test không transactional, service vẫn có thể tự commit bình thường; nhận định phải dựa trên thực tế transaction ownership.

### 12.2. HTTP 201 không tự đảm bảo mọi side effects xong

Nếu controller trả `201` sau service transaction bình thường thì local DB commit có thể đã xong. Nhưng nếu code gửi event async hoặc trả `202 Accepted`, không suy Kafka consumer đã xử lý. Requirement ở đâu, assert ở boundary đó.

### 12.3. Test đối chiếu app response với database

Một API có thể trả body ID dù insert fail sau đó khi commit; integration test phải assert HTTP status và DB committed state, cũng như scenario constraint violation mapping ra HTTP error, không chỉ deserialize response.

## 13. Commit-time constraint: lỗi chỉ xuất hiện khi hoàn tất transaction

Phần lớn CHECK/NOT NULL/UNIQUE/FK không deferrable ở PostgreSQL thường fail khi statement được thực thi. Nhưng PostgreSQL hỗ trợ ràng buộc `DEFERRABLE` cho một số constraint như UNIQUE/FK/EXCLUDE (không phải CHECK/NOT NULL theo cách này). Với constraint deferred, `flush()` có thể thành công nhưng `COMMIT` thất bại.

### 13.1. DDL minh họa

~~~sql
CREATE TABLE commit_probe (
    id UUID PRIMARY KEY,
    external_ref TEXT NOT NULL,
    CONSTRAINT uq_commit_probe_ref
        UNIQUE (external_ref)
        DEFERRABLE INITIALLY DEFERRED
);
~~~

### 13.2. Một transaction chứa hai rows trùng

~~~text
BEGIN;
INSERT INTO commit_probe(id, external_ref) VALUES (id1, 'same-key');
INSERT INTO commit_probe(id, external_ref) VALUES (id2, 'same-key');

-- Statements/flush có thể thành công.
COMMIT;
-- PostgreSQL từ chối do deferred UNIQUE.
-- Transaction không được commit.
~~~

Nếu test chỉ thực hiện insert/flush và cuối test rollback mặc định, nó có thể PASS mà không phát hiện ràng buộc sẽ nổ ở COMMIT. Đây là negative control rất mạnh để xác minh test harness thực sự chạm commit boundary.

### 13.3. JUnit integration test

~~~java
@Test
void deferredConstraintMustFailOnCommit() {
    String externalRef = "it-" + UUID.randomUUID();

    assertThatThrownBy(() -> transactionTemplate.execute(status -> {
        jdbc.update(
            "INSERT INTO commit_probe(id, external_ref) VALUES (?, ?)",
            UUID.randomUUID(), externalRef
        );
        jdbc.update(
            "INSERT INTO commit_probe(id, external_ref) VALUES (?, ?)",
            UUID.randomUUID(), externalRef
        );
        // Callback returns normally. TransactionTemplate commit happens after.
        return null;
    })).isInstanceOf(DataAccessException.class);
}
~~~

Ví dụ giả định `TransactionTemplate` sử dụng PostgreSQL transaction manager và `JdbcTemplate` tham gia cùng transaction. Framework có thể wrap commit exception thành `TransactionSystemException` hoặc translated exception khác; nếu cần strict type, inspect exception cause/SQLSTATE `23505`. **Assertion bao trùm toàn `transactionTemplate.execute`**, không chỉ hai lệnh INSERT.

### 13.4. Không dùng `@Transactional` trên test ngoài transactionTemplate

Nếu `TransactionTemplate` dùng propagation `REQUIRED` và test đã mở transaction, nó join test transaction nên khi callback kết thúc chưa commit. Hãy để test **không transactional** hoặc cấu hình transaction boundary riêng có chủ đích để negative control thực sự chạm COMMIT.

## 14. AOP/self-invocation có thể làm transaction boundary không như tưởng tượng

Spring `@Transactional` thường dùng proxy. Một method trong cùng bean gọi `this.saveOrder()` có thể bypass proxy advice của method được annotate, khiến transaction không mở như kỳ vọng.

~~~java
@Service
class OrderFacade {
    public void placeOrder() {
        this.saveInTransaction(); // Self-invocation may bypass proxy.
    }

    @Transactional
    public void saveInTransaction() {
        // ...
    }
}
~~~

### 14.1. Cách thiết kế rõ transaction owner

Đưa operation transactional vào bean riêng được inject; gọi qua bean Spring và test public production entrypoint. Hoặc dùng `TransactionTemplate` để biên transaction explicit. Không gọi annotated method bằng reflection/new instance rồi kết luận Spring AOP đã được test.

### 14.2. Propagation `REQUIRES_NEW`

Một method `REQUIRES_NEW` có thể commit transaction riêng ngay cả khi test-managed transaction bên ngoài rollback. Vì vậy “JUnit rollback sẽ dọn hết” có thể sai; phải kiểm tra rows do transaction mới commit và cleanup. Nếu muốn atomicity Order+Outbox, một `REQUIRES_NEW` ở outbox có thể phá invariant: outbox commit trước, order outer transaction rollback.

### 14.3. `NESTED` và savepoints

`NESTED` thường dựa vào savepoints khi transaction manager hỗ trợ; release savepoint **không tương đương top-level commit**. Test cần xác minh top-level transaction outcome và rollback behavior. Không suy `NESTED` commit độc lập chỉ vì nested block return.

## 15. False pass quanh after-commit callback

Ứng dụng có thể dùng `TransactionSynchronization.afterCommit()` hoặc `@TransactionalEventListener(phase = AFTER_COMMIT)` để thực hiện việc sau commit.

~~~java
@Component
class OrderCreatedListener {
    private final AuditRecorder audit;

    OrderCreatedListener(AuditRecorder audit) {
        this.audit = audit;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void onOrderCreated(OrderCreated event) {
        audit.recordOrderCreated(event.orderId());
    }
}
~~~

Nếu event được publish **trong test-managed transaction rồi rollback**, listener `AFTER_COMMIT` thường **không chạy**. Một test mock `applicationEventPublisher.publishEvent` và verify invocation chỉ chứng minh event đã phát trong JVM, không chứng minh callback sau commit.

### 15.1. Test commit phase

1. Gọi service trong transaction do ứng dụng sở hữu hoặc dùng `TestTransaction.flagForCommit()/end()`.
2. Assert business state committed qua JDBC.
3. Quan sát listener effect theo boundary thực: audit row committed hoặc external test provider ledger.
4. Test nhánh rollback và assert **không có after-commit effect**.
5. Với listener async, await committed outcome có deadline; không đoán bằng `Thread.sleep`.

### 15.2. Viết database trong `AFTER_COMMIT` cần transaction mới

Ở after-commit phase, transaction resources có thể còn gắn với thread, nhưng transaction gốc đã hoàn tất. Nếu listener cần ghi DB bền vững, dùng transaction **mới** (chẳng hạn bean riêng `@Transactional(propagation = REQUIRES_NEW)`) theo Spring semantics; test phải chứng minh audit row đã commit. Gọi repository từ listener rồi thấy log “save” không đủ.

### 15.3. Crash window của after-commit callback

Sau DB commit, process có thể crash trước callback/publish; callback in-memory không phải durable queue. Transactional outbox biến event intent thành row committed cùng business state; publisher có thể resume sau crash. Test crash/restart nên quan sát outbox recovery, không tuyên bố callback đơn thuần bảo đảm exactly-once delivery.
## 16. Kiểm tra atomicity: Order và Outbox phải cùng commit

Với transactional outbox, requirement không phải “Order đã gọi save và Event đã gọi save”, mà là **cả hai cùng commit hoặc cùng rollback**.

### 16.1. Thành công: committed Order và outbox

~~~java
@SpringBootTest
class OrderOutboxAtomicityIT {
    @Autowired OrderService service;
    @Autowired JdbcTemplate jdbc;

    @Test
    void commitsOrderAndOutboxTogether() {
        String runId = uniqueRunId();
        PlaceOrderCommand command = validCommand(runId);

        PlaceOrderResult result = service.placeOrder(command);

        assertThat(countOrder(jdbc, result.orderId()))
            .isEqualTo(1);
        assertThat(countOutbox(jdbc, result.eventId()))
            .isEqualTo(1);
        assertThat(outboxAggregateId(jdbc, result.eventId()))
            .isEqualTo(result.orderId());
    }
}
~~~

Ở đây test **không** gắn `@Transactional`; service transaction được Spring proxy quản lý. JDBC test query là query mới sau khi service return/commit. Cần assert payload/event type và run ID nếu contract yêu cầu, không chỉ count.

### 16.2. Failure injection: outbox save thất bại

Một negative scenario có thể tạo event ID trùng với row đã commit từ trước để vi phạm unique constraint:

~~~text
Given:
  outbox event E already committed (belongs to test fixture)

When:
  create Order O2
  attempt to insert outbox event E again

Then:
  application transaction fails
  O2 is NOT committed
  previous outbox E remains unchanged
  no new event intent for O2
~~~

Test:

~~~java
@Test
void rollsBackOrderWhenOutboxInsertFails() {
    String runId = uniqueRunId();
    UUID reusedEventId = seedExistingCommittedEvent(runId);
    UUID attemptedOrderId = UUID.randomUUID();

    assertThatThrownBy(() -> service.placeOrder(
        commandWithIds(runId, attemptedOrderId, reusedEventId)
    )).isInstanceOf(RuntimeException.class);

    assertThat(countOrder(jdbc, attemptedOrderId)).isZero();
    assertThat(countOutbox(jdbc, reusedEventId)).isEqualTo(1);
}
~~~

Exception type ở đây rộng vì Spring/JPA translation có thể khác nhau; integration suite thực nên assert root SQLSTATE `23505` hoặc domain exception mapping **phù hợp contract**, không dùng “có RuntimeException là PASS” làm oracle duy nhất. Điều quyết định là Order mới không được commit.

### 16.3. Ngược lại: Order insert lỗi

Nếu `orders.external_ref` bị trùng, outbox event cho order attempt mới **không tồn tại**. Kiểm tra cả hai chiều. Nếu service dùng hai transactions khác nhau hoặc `REQUIRES_NEW` sai, test có thể phát hiện orphan outbox.

### 16.4. Test này chứng minh local DB atomicity

Order+Outbox cùng transaction chứng minh atomic DB intent, **không** chứng minh Kafka record hay downstream action đã xảy ra. Một test riêng cần kiểm tra publisher và consumer.

## 17. Phân biệt commit thành công với event đã publish lên Kafka

Một luồng đúng có thể như sau:

~~~mermaid
sequenceDiagram
    participant T as JUnit
    participant S as OrderService
    participant P as PostgreSQL
    participant W as Outbox Publisher
    participant K as Kafka
    participant C as Consumer
    T->>S: placeOrder(command)
    S->>P: INSERT Order + Outbox
    P-->>S: COMMIT succeeds
    S-->>T: orderId/eventId
    T->>P: Independent SELECT
    Note over T,P: Assert committed Order + Outbox
    T->>W: trigger publisher in test
    W->>K: Produce event E
    K-->>W: Acknowledgement
    C->>K: Poll event E
    C->>P: Commit inbox/projection
    T->>P: Await committed projection
~~~

### 17.1. Kafka unavailable không làm database commit “biến mất”

Nếu broker down sau Order/Outbox commit, outbox row vẫn là durable intent theo design. Test cần assert Order và Outbox đã commit, `published_at`/publish state vẫn retryable, và sau khi broker phục hồi publisher có thể publish.

### 17.2. Producer ack khác consumer commit

Kafka producer ack nói record được broker acknowledge theo producer configuration, chưa chứng minh consumer đọc/commit business effect. Nếu requirement chỉ đòi event enqueued, assert broker read với consumer độc lập. Nếu requirement đòi downstream projection, await **committed consumer-side DB state** với correlation ID.

### 17.3. Tránh “test publishEvent() được gọi”

Mockito verify `publisher.publish(...)` hoặc `KafkaTemplate.send(...)` call chỉ là interaction assertion trong JVM, không bảo đảm broker acknowledgement. Khi thực hành Testcontainers, yêu cầu giữ broker thật cho integration boundary cần chứng minh.

### 17.4. Exactly-once là khái niệm phạm vi

Publisher có thể gửi event, mất acknowledgement, rồi retry; Kafka có thể nhận duplicate logical event tùy scope/idempotent producer semantics. Consumer nên có inbox/unique event ID để không thực hiện business effect hai lần. Test nên assert exactly-once **business effect theo event ID**, không tuyên bố mạng cung cấp exactly-once end-to-end chỉ vì một test thấy một record.

## 18. Đọc committed state từ một transaction độc lập

Có hai kiểu quan sát khác nhau:

### 18.1. Trước commit: chứng minh reader không thấy dữ liệu

Tạo writer transaction và reader transaction riêng. Writer insert/flush, nhưng **chưa commit**. Reader query và assert 0. Cần bảo đảm reader không vô tình tham gia transaction writer qua Spring thread-bound transaction.

### 18.2. Sau commit: chứng minh reader thấy dữ liệu

Cho writer COMMIT, rồi reader mở transaction/snapshot mới và query. Với PostgreSQL `READ COMMITTED`, statement tiếp theo trong reader có thể thấy commit mới. Nếu reader giữ `REPEATABLE READ` snapshot cũ, phải end/restart transaction; dùng primary thay vì async replica để tránh replication lag.

### 18.3. Dùng `TransactionTemplate` tách reader/writer

~~~java
TransactionTemplate writeTx = new TransactionTemplate(txManager);
TransactionTemplate readTx = new TransactionTemplate(txManager);
readTx.setReadOnly(true);

UUID id = UUID.randomUUID();

writeTx.execute(status -> {
    jdbc.update("""
        INSERT INTO orders(id,test_run_id,external_ref,status,total_cents)
        VALUES (?, ?, ?, 'PLACED', ?)
        """, id, runId, runId + "-o1", 5000);
    return null;
}); // COMMIT khi execute() hoàn thành.

Long persisted = readTx.execute(status ->
    jdbc.queryForObject(
        "SELECT COUNT(*) FROM orders WHERE id = ?",
        Long.class, id
    )
);
assertThat(persisted).isEqualTo(1L);
~~~

Đây là skeleton giả định **không có outer active transaction**, JDBC và TransactionTemplate dùng cùng đúng `PlatformTransactionManager`, Testcontainers schema đã sẵn sàng. Nếu hai template dùng propagation `REQUIRED` trong test `@Transactional`, chúng có thể join transaction test, làm mất tính độc lập. `REQUIRES_NEW` có thể cho transaction riêng nhưng cần kiểm tra outer connection/visibility và connection pool capacity.

### 18.4. Không gọi một read API tự tạo cache proof

Nếu HTTP GET response lấy từ Redis vừa được test seed, nó không chứng minh PostgreSQL đã commit. Dùng JDBC query và cache assertions riêng. Khi requirement là user-facing read API sau commit, có thể assert cả hai: committed DB state và GET response theo consistency contract.

## 19. Tránh test pass giả do các assertions không đủ mạnh

| Assertion yếu | Vì sao có thể xanh giả | Assertion tốt hơn |
| --- | --- | --- |
| `assertThat(order.getId()).isNotNull()` | ID có thể được tạo trong memory | Reader độc lập thấy row đã commit |
| `verify(repository).save(order)` | Chỉ chứng minh method được gọi | SQL/transaction outcome thật |
| `assertThat(repository.findById(id)).isPresent()` trong cùng tx | Persistence context thấy object | Commit rồi query JDBC/new tx |
| `entityManager.flush()` không ném lỗi | Có thể rollback hoặc commit-deferred constraint fail | Commit và assert bằng reader |
| HTTP 201 response | Có thể handler return trước async workflow | DB committed + follow-up state |
| EventPublisher called | Callback có thể chạy trước rollback | Committed outbox / broker ack |
| Kafka producer send future created | Future chưa complete | Producer ack và broker read |
| `Thread.sleep(500)` rồi query | Timing không đồng bộ, không deterministic | Await condition committed có deadline |
| DB row count > 0 | Có thể row cũ từ test trước | Count theo unique run/order/event ID |
| Không thấy event trong 50ms | Consumer có thể chưa ready | Quiescent state hoặc bounded observation có ý nghĩa |

### 19.1. Assertion cần nhận diện logical operation

Gắn `testRunId`, `orderId`, `eventId` và business operation key rõ ràng; một test có 3 rows từ các runs khác không được PASS cho “đã tạo một row” bằng `SELECT count(*) > 0`.

### 19.2. Test “không có side effect” khó hơn “có”

Nếu listener async chưa chạy, đọc 0 ngay lập tức **không chứng minh** listener sẽ không bao giờ chạy. Trong rollback case, hãy:

- Xác minh transaction rollback đã hoàn tất.
- Đọc **durable outbox state** để chứng minh không có intent.
- Chờ/đạt quiescence checkpoint của publisher/consumer nếu chúng có thể đang chạy.
- Assert test provider ledger không có operation key sau khi work đã settle.

### 19.3. Oracle nhiều tầng phải nhất quán

Ví dụ Order PLACED có outbox event, event có đúng aggregate ID, consumer downstream state cùng operation ID. Một test chỉ count outbox 1 nhưng không kiểm payload/event identity có thể PASS dù event sai order.

## 20. Negative controls: chứng minh test có thể đỏ khi hệ thống sai

Một integration test đúng không chỉ cần PASS trên code hiện tại; nó cần **FAIL khi một invariant quan trọng bị cố ý phá**. Không cần thay production code bằng mutation lâu dài; có thể tạo fault test configuration hoặc negative test scenario:

| Fault kiểm soát | Test nào phải đỏ? | Vì sao |
| --- | --- | --- |
| Bỏ COMMIT / force rollback | Committed-state test | Reader độc lập không thấy row |
| Bỏ `flush()` trong constraint-only test | Statement constraint test | Không phát lộ pending SQL trước rollback |
| Duplicate deferred UNIQUE key | Commit negative test | Flush có thể pass, commit phải fail |
| Outbox insert ném SQL error | Atomicity test | Order không được commit đơn độc |
| Đưa Outbox vào `REQUIRES_NEW` sai | Rollback atomicity test | Có orphan event intent |
| Skip publisher | Broker publishing test | Không có Kafka ack/record |
| Skip consumer commit | Downstream outcome test | Ledger không update |
| Sử dụng stale JPA EntityManager | Reader independence test | Same-context read đánh lừa |
| Dùng consumer group cũ | Kafka event correlation test | Offset/readiness bug lộ ra |
| Cleanup xóa rows khác run | Isolation test | Sibling-run rows bị ảnh hưởng |

### 20.1. Cách triển khai negative control

Tạo một fake `OutboxRepository` throwing có kiểm soát chỉ trong focused test configuration nếu mục tiêu là transaction rollback; nhưng để kiểm tra **DB constraint timing thật**, dùng PostgreSQL Testcontainers và constraint thực. Phạm vi mock/fake cần nêu rõ: một mocked repository exception không chứng minh lỗi SQL ở flush/commit.

### 20.2. Khi mutation làm test không đỏ

Nếu thay `COMMIT` thành `ROLLBACK` mà test vẫn xanh, assertion đang đọc quá sớm hoặc từ source không độc lập. Nếu xóa outbox insert mà test vẫn xanh, test không kiểm tra atomic intent. Cần sửa oracle chứ không đơn thuần tăng test count.

## 21. Fault injection: đặt lỗi đúng chỗ

Một lỗi có thể xuất hiện ở 5 phase:

~~~text
A: before persistence method
B: during flush/SQL execution
C: during COMMIT
D: after COMMIT, before after-commit publisher
E: after Kafka publish, before consumer commit
~~~

### 21.1. Tại A

Validation/domain exception trước SQL: transaction chưa ghi gì. Test cần assert DB không có Order/Outbox và API mapping đúng.

### 21.2. Tại B

Unique/NOT NULL/CHECK violation lúc statement thực thi: test explicit flush (nếu đang kiểm repository) hoặc để service transaction hoàn tất và assert exception; rollback phải loại bỏ mọi pending writes.

### 21.3. Tại C

Deferrable constraint fail hoặc mất connection khi COMMIT: client có thể nhận lỗi, nhưng outcome ambiguity khác nhau. Với deterministic deferred constraint, expected commit fail/rollback. Với connection loss tại commit, phải query operation ID trên connection mới để reconcile: **không mặc định chưa commit**.

### 21.4. Tại D

DB đã commit, nhưng process crash trước callback/publisher: Order/Outbox tồn tại; event chưa chắc lên Kafka. Test restart publisher và xác minh outbox recovery, không rollback Order chỉ vì broker chưa nhận.

### 21.5. Tại E

Kafka đã nhận record, consumer xử lý fail hoặc acknowledgement mất. Event có thể redeliver. Test inbox/dedup, consumer DB commit và retry/DLT theo policy; không suy “send succeeded” = “business processing succeeded”.

### 21.6. Checkpoint thay sleep

Test process dùng latches/barriers hoặc test-only hooks ở ranh giới đã chọn: sau SQL insert, trước commit, ngay sau committed row, sau broker ack. Với external process, dùng test HTTP hook/IPC có điều khiển. Bảo đảm `finally` release mọi barrier để CI không deadlock nếu assertion fail.

## 22. Concurrency: đọc và ghi ở các transactions khác nhau

Một race test có thể cho reader đọc giữa flush và commit:

~~~mermaid
sequenceDiagram
    participant W as Writer thread (Tx A)
    participant DB as PostgreSQL
    participant R as Reader thread (Tx B)
    W->>DB: INSERT + flush
    W-->>R: checkpoint "SQL executed, not committed"
    R->>DB: SELECT by orderId
    DB-->>R: 0 rows
    R-->>W: checkpoint "read complete"
    W->>DB: COMMIT
    W-->>R: checkpoint "commit completed"
    R->>DB: SELECT in fresh snapshot
    DB-->>R: 1 row
~~~

### 22.1. Tại sao dùng barriers?

`Thread.sleep(100)` không kiểm soát được thread scheduling, GC, connection pool và database latency. Barriers giúp test biết chính xác reader đã query **sau flush nhưng trước commit**, chứng minh visibility boundary một cách deterministic. Các waits có timeout để tránh treo CI.

### 22.2. Hai Java threads chưa chắc là hai DB transactions độc lập?

Spring transaction context thường bind theo thread, nên hai threads thường có transaction riêng; nhưng helper có thể vô tình pass same JDBC connection (không thread-safe) hoặc query cache thay vì DB. Mở/đóng connections riêng, đảm bảo test có đủ pool size và isolation phù hợp.

### 22.3. Connection pool exhaustion

Nếu writer giữ một connection, reader chờ pool nhưng pool size=1, reader không tiến đến query trước commit: test deadlock/time out thay vì visibility proof. Với test concurrent connections, cấp pool ít nhất đủ cho concurrent transactions và ghi effective pool config trong diagnostics.

### 22.4. Isolation levels

Với PostgreSQL, `READ COMMITTED` statement mới có thể thấy commit vừa xảy ra; `REPEATABLE READ`/`SERIALIZABLE` dùng snapshot semantics khác và có thể cần new transaction. Đừng khẳng định “reader không thấy = writer chưa commit” nếu chưa biết snapshot và replica.

## 23. Đối chiếu transaction manager, proxy và connection ownership

Khi một test “đã commit” nhưng reader vẫn không thấy row, hãy kiểm:

1. Service được lấy từ Spring Context, hay class được tạo thủ công bằng `new`?
2. `@Transactional` nằm trên public method được proxy intercept hay self-invoked?
3. Service join test transaction (`REQUIRED`) hay mở transaction riêng?
4. `TransactionTemplate` và `JdbcTemplate` dùng cùng datasource/transaction manager hay hai databases khác nhau?
5. Test query primary DB hay replica có replication lag?
6. Hibernate persistence context/caches có thể trả state cũ không?
7. Reader đang giữ `REPEATABLE READ` snapshot trước commit không?
8. Transaction commit fail do exception/deferred constraint nhưng exception bị catch/swallow không?
9. Có `@Async`/scheduler Kafka consumer commit ở transaction khác chưa hoàn tất?
10. Background cleanup/purge có xóa row sau commit và trước assertion không?

### 23.1. Diagnostic log an toàn

~~~text
testAttemptId      = it-commit-a3
threadName         = junit-worker-3
transactionActive  = true
txOwner            = test-managed
propagation        = REQUIRED
orderId            = order-test-782
flushCompleted     = true
commitObserved     = false
readerIsolation    = READ_COMMITTED
readerSource       = postgres-primary
outboxEventId      = event-test-783
~~~

Các giá trị minh họa, không phải API dump tự động của Spring. Không log passwords/PII. Đừng lấy log “Transaction is active” làm proof commit; cần after-transaction status và committed state.
## 24. Asynchronous assertions: chờ đúng state, không chờ đoán

Sau COMMIT, outbox publisher và Kafka consumer có thể chạy bất đồng bộ. Nếu test assert `consumer_projection.count == 1` ngay sau service return, nó có thể fail dù system đúng; nếu test assert “không có projection” ngay lúc này, nó có thể pass giả vì consumer chưa xử lý.

### 24.1. Awaitility với committed JDBC read

~~~java
await()
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        Long count = jdbc.queryForObject(
            """
            SELECT COUNT(*)
            FROM order_projections
            WHERE source_event_id = ?
              AND test_run_id = ?
            """,
            Long.class,
            eventId,
            runId
        );
        assertThat(count).isEqualTo(1L);
    });
~~~

Đoạn này cần Awaitility, JDBC reader không bị bao trong test transaction/snapshot cũ và consumer thực sự có thể xử lý event. Polling có deadline rõ, không thay bằng `Thread.sleep(2000)`. Nếu consumer xử lý đúng nhưng đọc stale replica, await có thể đang kiểm replication lag thay vì business logic; phân biệt boundaries.

### 24.2. Test không có event sau rollback

Khi service transaction rollback và outbox không tồn tại, có thể assert **durable invariant**: không có outbox intent. Nếu publisher async có test-owned queue/scheduler khác, dừng/đợi quiescence trước khi xác nhận không có publish/provider effect. Không dùng một quan sát 0 Kafka messages trong 50 ms làm proof âm tính.

### 24.3. Không cho Awaitility che commit failure

Nếu `placeOrder()` nuốt exception rồi return “pending” trong khi DB transaction rollback, Awaitility chờ Order 10 giây chỉ lãng phí. Test cần assert đúng exception/API contract và đọc DB state, không catch mọi lỗi rồi chờ đến timeout để coi là “eventual”.

### 24.4. Completion khác acceptance

HTTP `202 Accepted` thường là đã nhận request/ghi job intent, chưa phải business completion. Test cần chờ job ledger `COMPLETED` hoặc downstream committed state; không coi 202 là transaction đã commit ở subsystem khác.

## 25. Fixture ownership: committed tests cần cleanup chủ động

Mặc định rollback của `@Transactional` tests thuận tiện vì không cần dọn rows đã rollback. Khi chuyển sang commit/HTTP thật, **dữ liệu tồn tại sau test**. Nếu không cleanup, test tiếp theo có thể gặp unique conflicts hoặc event cũ và PASS/FAIL giả.

### 25.1. Dùng run ID duy nhất

~~~java
String runId = "it-" + UUID.randomUUID();
UUID orderId = UUID.randomUUID();
UUID eventId = UUID.randomUUID();
String externalRef = runId + ":order-001";
~~~

Không chỉ dùng timestamp, test method name hoặc sequence cố định khi CI chạy nhiều forks/shards. Gắn run/attempt ID vào business keys hoặc test-owned columns/manifest; tránh mang PII vào fixture.

### 25.2. Cleanup thứ tự phụ thuộc

~~~text
1. Stop test-owned outbox publisher/consumer and scheduled jobs.
2. Await in-flight operations / quiescence.
3. Capture failure evidence (if test failed) before destructive cleanup.
4. Delete consumer projections/inbox rows by test-run/event IDs.
5. Delete outbox rows belonging to run.
6. Delete orders and related child rows belonging to run.
7. Verify absence using independent DB reader.
8. Release test-owned topics/queues/stubs/containers.
~~~

Không xóa shared tables bằng `TRUNCATE ... CASCADE`, Redis bằng `FLUSHDB` hoặc Kafka topic chung. Nếu tests dùng shared broker, tạo consumer group riêng theo run và lọc event IDs; cleanup không được ảnh hưởng sibling runs.

### 25.3. Teardown cũng có thể fail

Nếu test assertion FAIL và cleanup fail, giữ assertion failure chính, gắn cleanup exception làm suppressed/secondary và ghi resource IDs. Nếu test PASS nhưng cleanup FAIL, CI cần phản ánh failure, không để xanh giả và leaked data. Có thể dùng test resource registry quản lý các handles.

### 25.4. Không cleanup trước khi chụp bằng chứng

Khi test fail ở commit, giữ SQLSTATE, transaction exception, outbox state và HTTP/Kafka request journals trước khi xóa. Một rerun pass sau cleanup không xóa sự thật lần đầu đã fail; artifact mỗi attempt cần path riêng và immutable.

## 26. Phân tầng test để vừa nhanh vừa thật

| Tầng test | Phụ thuộc | Mục tiêu | Điểm giới hạn |
| --- | --- | --- | --- |
| Unit test | Fakes/mocks | Domain validation, state transitions | Không chứng minh DB flush/commit |
| JPA slice | EntityManager + DB | Mapping, SQL generation, immediate constraints | Transaction rollback mặc định |
| Repository transaction IT | PostgreSQL Testcontainer + explicit commit | Deferred constraints, transaction visibility | Không tự chứng minh HTTP/Kafka |
| Service IT | Spring context + real Postgres | Service-owned commit và outbox atomicity | Không chứng minh request thread/HTTP |
| HTTP IT | Spring `RANDOM_PORT` + client + Postgres | Controller-service-DB boundary | Async downstream cần await |
| Messaging IT | Kafka Testcontainer + outbox publisher/consumer | Broker/consumer committed effects | Có latency, cần isolation |
| Crash/recovery IT | Worker process + DB + broker | Durable outbox/restart behavior | Chi phí cao, chọn critical cases |

### 26.1. Chọn test level bằng câu hỏi “mức bằng chứng tối thiểu?”

- Unique CHECK constraint hoạt động khi SQL chạy? JPA slice + explicit flush có thể đủ.
- UNIQUE deferred fail khi COMMIT? PostgreSQL transaction IT có real commit.
- Order và outbox cùng commit? Service IT.
- HTTP 201 chỉ trả sau transaction success? HTTP IT.
- Broker có nhận record và consumer có persist outcome? Messaging IT.
- Crash sau commit, trước publish có recover? Crash/restart IT.

Không cần đưa mọi test lên full stack, nhưng **không hạ thấp mức bằng chứng** của requirement.

## 27. Thực hành có định hướng: từ false green đến true green

### 27.1. Pha đỏ có chủ đích

Tạo một test JPA có entity managed invalid nhưng không gọi flush, chỉ assert trên object. Ghi nhận test PASS dù database constraint không chấp nhận trạng thái đó. Chạy thử explicit flush và thấy test fail. Không lưu bài test xanh giả như regression guard cuối cùng.

### 27.2. Pha kiểm tra SQL

Seed valid entity, set invalid field, explicit flush, assert đúng SQL exception/constraint, rollback và verify không có row invalid. Dùng PostgreSQL Testcontainer thay embedded DB nếu constraint/dialect cần PostgreSQL.

### 27.3. Pha kiểm tra transaction visibility

Một transaction insert/flush, independent reader query trước commit trả 0; sau commit trả 1. Lặp lại với rollback: reader mãi 0. Chú ý isolation, pool size và không reuse same transaction.

### 27.4. Pha commit-deferred constraint

Tạo `DEFERRABLE INITIALLY DEFERRED UNIQUE`, insert hai rows trùng trong một transaction. Confirm statements hoàn tất, rồi assert `commit` thất bại; reader độc lập thấy 0 rows mới. Chứng minh một test chỉ flush/rollback có thể bỏ sót lỗi này.

### 27.5. Pha service integration

Gọi `OrderService.placeOrder()` qua Spring bean từ test **không transactional**. Assert Order và Outbox committed qua JDBC, đồng thời phát sinh một lỗi SQL ở outbox để assert cả hai rollback.

### 27.6. Pha HTTP

Gọi endpoint thật trên random port: valid request trả expected status và DB committed; invalid request gây DB constraint/domain error, API mapping đúng, DB không lưu partial data. Test không dựa vào `MockMvc` trong cùng test-managed transaction để tuyên bố server-thread behavior.

### 27.7. Pha Kafka

Sau commit, trigger publisher dưới test harness; assert event ID trên broker bằng consumer test riêng. Chờ consumer committed projection/inbox. Kiểm tra duplicate delivery và Kafka unavailable để phân biệt committed DB intent với downstream effect.

### 27.8. Pha CI và isolation

Chạy hai run namespaces song song trên cùng PostgreSQL/Kafka Testcontainers; cleanup run A, assert rows/events run B vẫn còn. Lưu diagnostics nếu test fail, không rerun tự động rồi báo xanh.

## 28. Ma trận kiểm thử: một requirement, một bằng chứng đúng

| Mã | Given | When | Then / bằng chứng |
| --- | --- | --- | --- |
| `JPA01` | Managed Order hợp lệ | Set status khác | Same-context find có thể thấy state dù chưa flush |
| `JPA02` | Invalid total_cents | Set field, không flush | Weak object assertion có thể xanh giả |
| `JPA03` | Invalid total_cents | Explicit flush | Constraint failure được nhận |
| `JPA04` | Persisted entity | `flush(); clear()` | Reload không dùng first-level identity map |
| `JPA05` | Entity detached | Modify detached object | Không tự cập nhật DB nếu không merge |
| `JPA06` | IDENTITY generation | Save new entity | Kiểm tra INSERT timing thực, không assume deferred |
| `JPA07` | FlushMode AUTO | Query trước commit | Có thể flush trước query, nhưng chưa commit |
| `TX01` | JUnit test `@Transactional` | Call `REQUIRED` service | Service join test transaction |
| `TX02` | Test-managed transaction | Test completes normally | Default rollback, no committed row |
| `TX03` | Same tx sees row | Independent tx reads before commit | Row invisible |
| `TX04` | Writer flushes | Independent read before commit | No row at READ COMMITTED |
| `TX05` | Writer commits | New reader reads | Row visible |
| `TX06` | Writer rolls back | New reader reads | No row |
| `TX07` | `TestTransaction.flagForCommit()` | `TestTransaction.end()` | Commit executed, JDBC reads committed row |
| `TX08` | Test `@Commit` | `@AfterTransaction` callback | Post-transaction assertion sees committed state |
| `TX09` | Test `@Rollback(false)` | Assertion before method exit | Cannot claim commit already happened |
| `TX10` | Outer `@Transactional` test | `TransactionTemplate(REQUIRED)` | No independent commit before test ends |
| `TX11` | `REQUIRES_NEW` service | Outer test rolls back | Inner committed row may remain |
| `TX12` | `NESTED` savepoint | Nested completes | Top-level commit still required |
| `TX13` | Service self-invokes annotated method | Call entrypoint | Transaction proxy may be bypassed |
| `TX14` | Connection pool size 1 | Concurrent reader/writer | Diagnose pool wait vs visibility |
| `TX15` | Reader uses REPEATABLE READ snapshot | Writer commits | Old snapshot may not see new data |
| `TX16` | Reader uses async replica | Writer commits primary | Lag is not proof of rollback |
| `SQL01` | CHECK total_cents > 0 | UPDATE -100, flush | Statement failure |
| `SQL02` | Duplicate normal UNIQUE | INSERT/flush | Constraint failure at statement |
| `SQL03` | DEFERRABLE UNIQUE duplicate | Statements/flush | May succeed before commit |
| `SQL04` | DEFERRABLE UNIQUE duplicate | COMMIT | Failure; no committed duplicate rows |
| `SQL05` | FK deferred | Child references absent parent | Commit can fail even after successful flush |
| `SQL06` | Connection lost at COMMIT | Reconnect and query ID | Outcome reconciled rather than assumed rollback |
| `SVC01` | Valid Order request | Service-owned transaction | Order committed |
| `SVC02` | Valid Order and event | Commit service | Both Order and Outbox committed |
| `SVC03` | Outbox insert fails | Service transaction ends | Order rolled back, existing outbox unaffected |
| `SVC04` | Order insert fails | Service transaction ends | No new orphan outbox |
| `SVC05` | Outbox uses wrong REQUIRES_NEW | Outer rollback | Test detects orphan intent |
| `HTTP01` | Valid body | POST through RANDOM_PORT | Correct HTTP status and committed row |
| `HTTP02` | Invalid body | POST through RANDOM_PORT | Error mapping, no partial commit |
| `HTTP03` | `MockMvc` in transactional test | Controller call | Cannot infer real request-thread commit |
| `HTTP04` | Controller returns 202 | Worker async | Acceptance separated from completion |
| `EVT01` | Event published inside rolled-back tx | AFTER_COMMIT listener | No after-commit effect |
| `EVT02` | Business tx committed | AFTER_COMMIT listener | Listener invoked per phase |
| `EVT03` | Listener writes DB without new tx | After-commit save | Test checks durable audit, not just save call |
| `EVT04` | Process crashes after DB commit | Restart publisher | Outbox intent survives |
| `KAFKA01` | Outbox committed | Publisher disabled | No broker ack yet; DB remains |
| `KAFKA02` | Outbox committed | Publisher sends | Broker record acknowledged |
| `KAFKA03` | Broker record acknowledged | Consumer delayed | Consumer state not yet committed |
| `KAFKA04` | Consumer receives event | Handler commits | Projection/inbox row visible |
| `KAFKA05` | Duplicate event delivery | Handler retries | One business effect by event ID |
| `KAFKA06` | Kafka down | Order transaction commits | Outbox remains retryable |
| `NEG01` | Force rollback | Run committed-state test | Test must FAIL on missing row |
| `NEG02` | Skip outbox insert | Run atomicity test | Test must FAIL |
| `NEG03` | Skip publisher | Run broker integration test | Test must FAIL |
| `NEG04` | First-level cache seeded | Independent JDBC query | Test cannot falsely PASS from cache |
| `NEG05` | Old event exists from run A | Run B query | Run B must filter by own event ID |
| `CI01` | Two runs A/B | Cleanup A | B rows remain |
| `CI02` | Cached Spring context | Container port changes | No stale endpoint false result |
| `CI03` | Scheduler still active | Teardown | No in-flight write after cleanup |
| `CI04` | Assertion failure | Rerun attempt | First-failure DB/outbox evidence retained |
| `CI05` | Constraint fails only on commit | Transaction rollback-only test | Weak test exposed by negative control |

### 28.1. Tiêu chí gán PASS

Với mỗi scenario, report cần ghi **Given**, transaction owner, phase assertion, data source đã đọc, actual persisted result và cleanup. Một test “đã commit” phải có bằng chứng từ transaction completion hoặc independent committed read, không chỉ method return.

### 28.2. Nhóm theo chi phí

- Nhanh: JPA mapping/flush constraints và negative controls.
- Trung bình: PostgreSQL Testcontainers, service commit, `TestTransaction`, deferrable constraints.
- Cao hơn: HTTP RANDOM_PORT, Kafka producer/consumer/outbox.
- Stress: two-worker concurrency, crash/restart, race, parallel suite isolation.

Không cần chạy toàn bộ stress matrix ở mỗi PR nếu chi phí quá cao, nhưng các transaction invariants quan trọng phải được bảo vệ bởi tests đủ mạnh trong CI.
## 29. Chẩn đoán một test xanh đáng ngờ

~~~mermaid
flowchart TD
    A["Test báo PASS cho persistence behavior"] --> B{"Assertion đọc ở đâu?"}
    B -->|Object/managed entity| C["Có thể chưa flush: force flush + clear"]
    B -->|Cùng test transaction| D["Có thể chưa commit: close/commit tx"]
    B -->|Reader độc lập| E{"Snapshot primary sau commit?"}
    E -->|Không| F["Kiểm tra isolation, replica, cache"]
    E -->|Có| G{"Business invariant còn đúng?"}
    G -->|Không| H["Phát hiện false pass; sửa test oracle"]
    G -->|Có| I{"Async side effect trong scope?"}
    I -->|Có| J["Await outbox/broker/consumer boundary"]
    I -->|Không| K["PASS theo commit requirement"]
~~~

### A. `save()` trả object, test xanh, DB row không tồn tại

Đọc xem test có `@Transactional`, rollback mặc định, same persistence context hay không. Quan sát SQL flush, transaction begin/commit/rollback. Đừng chỉ thêm `saveAndFlush()` rồi kết luận đã commit; cần explicit commit và independent read nếu business yêu cầu durability.

### B. `flush()` không ném lỗi, nhưng production COMMIT thất bại

Kiểm tra deferred UNIQUE/FK, transaction synchronization và external transaction owner. Chạy negative control với constraint `DEFERRABLE INITIALLY DEFERRED`, assert ở top-level COMMIT. Trong rollback-only test, commit-deferred constraint có thể không được đánh giá theo đường production.

### C. Service trả response success nhưng JDBC reader không có row

Service có join test transaction, self-invocation bypass Spring proxy, transaction rollback vì exception bị swallow, app ghi vào datasource khác, hay workflow trả `202` trước async write? Ghi transaction owner và query primary database bằng correct IDs.

### D. Reader đã clear JPA cache nhưng vẫn thấy row trước commit

`clear()` chỉ giải phóng managed entities; query trong **cùng transaction** được DB cho đọc own writes. Dùng JDBC connection transaction khác để test visibility; khi cần query committed state, kết thúc writer transaction trước.

### E. Reader không thấy row dù writer đã commit

Reader giữ `REPEATABLE READ` snapshot cũ, đang query async read replica, SQL predicate dùng sai `testRunId`, cache stale hoặc cleanup khác vừa xóa row. Đo commit completion, transaction/snapshot start, datasource URL và exact IDs.

### F. Rollback test lại thấy một outbox row

Outbox có thể bị lưu bởi `REQUIRES_NEW`, trigger khác ghi row, hoặc row đến từ test trước dùng cùng event key. Dùng unique `eventId`, inspect transaction propagation và reader committed state. Nếu outbox commit độc lập khi Order rollback, đó là atomicity bug thực.

### G. HTTP test xanh nhưng service transaction fail ở real server

`MockMvc` synchronous test trong `@Transactional` test có thể không chạm real server-thread transaction. Chạy focused `RANDOM_PORT` test không transactional để xác minh HTTP status + database. Phân biệt endpoint đồng bộ với async 202 contract.

### H. Outbox committed nhưng test không thấy Kafka message

Kafka publisher chưa chạy, broker down, producer ack fail, consumer assignment chưa sẵn sàng hoặc test đọc sai group/offset. Tách outbox DB proof, publisher ack, broker topic record và consumer ledger. Không reset Kafka global topic để “sửa”.

### I. Test đỏ/flaky chỉ trên CI

Container startup, connection-pool size, parallel tests dùng chung schema, scheduler cleanup và consumer readiness đều có thể gây timing bugs. Dùng correlation ID và bounded checkpoints; không tăng `Thread.sleep` vô hạn. Lưu first-failure logs/committed snapshots trước rerun.

### J. Lỗi constraint xuất hiện sau khi test method đã kết thúc

Với `@Commit`, transaction completion có thể xảy ra trong test lifecycle sau method. Test runner có thể báo exception ở teardown/after test phase. Nếu cần assertion chính xác ở phương thức, dùng `TestTransaction.end()` rồi assert. Xem failure cause chứ không đánh dấu “test body pass = overall pass”.

## 30. Những anti-pattern khi viết kiểm thử persistence

| Anti-pattern | Vì sao yếu | Thay bằng |
| --- | --- | --- |
| `verify(repo).save(...)` là oracle duy nhất | Mock invocation không là DB write | PostgreSQL committed read |
| `assertNotNull(entity.getId())` | ID có thể tạo trước SQL/commit | Query exact row bằng ID |
| `flush()` rồi coi là commit | Transaction có thể rollback | Explicit commit + JDBC read |
| `clear()` rồi coi là independent | Vẫn có cùng transaction | New transaction/connection |
| Dùng `@Transactional` bao toàn HTTP test | Có thể che commit behavior ở MVC/test thread | HTTP RANDOM_PORT không test transaction |
| `@Commit` nhưng assert trong method | Assertion có thể trước commit | `TestTransaction.end()`/`@AfterTransaction` |
| `TransactionTemplate` trong outer tx nhưng coi independent | `REQUIRED` join outer | Remove outer tx hoặc đúng propagation |
| Query tổng row count | Stale rows làm false PASS | Exact test-owned IDs |
| Kafka `send()` được gọi là event delivered | Future/ack/consumer chưa chứng minh | Ack + broker/consumer proof |
| Sleep cố định để chờ callback | Timing flaky | Await committed state/checkpoint |
| Mock constraint SQL | Không chứng minh DB semantics | Testcontainers + migration |
| H2 cho PostgreSQL-specific features | Dialect/constraint timing khác | PostgreSQL Testcontainer |
| `TRUNCATE` shared table sau commit test | Phá tests parallel | Delete theo owner/run ID |
| Mọi test đều `@Commit` | Leaked state, CI chậm | Chỉ commit-focused tests, scoped cleanup |
| Bỏ qua commit exception trong finally | Test xanh dù commit fail | Preserve failure, assert correct phase |
| Test chỉ success path | Không bắt rollback/partial commit | Negative controls + fault matrix |

## 31. Bài tập thực hành và tiêu chí nghiệm thu

### Bài 1 — Tự tạo một test xanh giả

**Given:** `orders.total_cents > 0` là CHECK constraint trong PostgreSQL.

**When:** tạo managed Order, sửa `total_cents = -1`, không flush, assert trên Java field.

**Then:** test có thể xanh dù object không hợp lệ. Ghi lại **đó là false confidence**, không phải chứng minh database chấp nhận dữ liệu.

**Mở rộng:** thêm `entityManager.flush()` và expect constraint exception. Nếu ORM gửi SQL sớm do IDENTITY, đổi scenario sang dirty-checking UPDATE để kiểm soát timing.

### Bài 2 — Phân biệt flush với commit

**Given:** bảng `orders` có một run ID riêng.

**When:** JDBC writer bắt đầu transaction, insert row; reader độc lập query trước và sau commit.

**Then:** 0 trước commit, 1 sau commit. Lặp lại với rollback: 0 sau rollback. Dùng PostgreSQL `READ COMMITTED` và query primary.

**Nghiệm thu:** test có checkpoint rõ và không dùng same JDBC connection cho cả writer/reader.

### Bài 3 — Spring TestTransaction commit

**Given:** `@SpringBootTest @Transactional`, service `REQUIRED`.

**When:** gọi service, assert `TestTransaction.isActive()`, `flagForCommit()/end()`.

**Then:** JDBC independent read thấy Order/Outbox committed. Thử thay flag bằng rollback và reader không thấy. Cleanup committed rows by run ID.

**Nghiệm thu:** test không chỉ query repository trước transaction completion.

### Bài 4 — Deferred constraint chỉ fail ở commit

**Given:** PostgreSQL table có DEFERRABLE UNIQUE.

**When:** insert hai rows có cùng unique key trong một transaction, flush thành công nếu constraint deferred, sau đó commit.

**Then:** commit fail và cả hai rows bị rollback. Chạy đối chứng với test-managed rollback không chủ động commit để thấy nguy cơ bỏ sót lỗi.

**Nghiệm thu:** assertion bao trùm transaction completion, kiểm SQLSTATE/constraint.

### Bài 5 — Order/Outbox atomicity

**Given:** Order Service có một transaction ghi hai tables.

**When:** normal request rồi inject lỗi outbox insert ở request kế.

**Then:** normal: 1 Order + 1 Outbox committed; failure: 0 Order mới + 0 Outbox mới. Existing fixture không bị phá.

**Nghiệm thu:** kiểm committed primary database bằng unique IDs, không Mockito verify làm oracle duy nhất.

### Bài 6 — HTTP thật vs MockMvc transaction

**Given:** cùng endpoint OrderController.

**When:** gọi bằng `MockMvc` trong test-managed transaction rồi gọi bằng HTTP `RANDOM_PORT` từ test không transactional.

**Then:** ghi nhận transaction owner và commit behavior có thể khác nhau. Với real HTTP, assert status và committed row; với validation/controller behavior, `MockMvc` vẫn phù hợp.

**Nghiệm thu:** giải thích được tại sao HTTP response đơn thuần chưa chứng minh Kafka consumer completion.

### Bài 7 — After-commit phase

**Given:** listener `@TransactionalEventListener(AFTER_COMMIT)` ghi audit trong transaction mới.

**When:** publish event trong rollback transaction và commit transaction riêng ở hai scenarios.

**Then:** rollback: không có committed audit; commit: audit row tồn tại ở reader JDBC. Nếu async, await completion.

**Nghiệm thu:** không chỉ verify publishEvent call hoặc auditRepository.save invocation.

### Bài 8 — Broker down, Order vẫn commit

**Given:** transactional outbox + Kafka Testcontainer.

**When:** ngăn publisher gọi broker sau Order commit; đọc Order/Outbox, rồi khôi phục broker và trigger publisher.

**Then:** DB state vẫn durable trước Kafka; sau recovery broker có event E, consumer committed projection đúng. Retry cùng E không tạo duplicate business effect.

**Nghiệm thu:** phân biệt 3 boundaries: DB COMMIT, broker ack, consumer committed effect.

### Bài 9 — Hai runs song song

**Given:** Run A/B có unique namespaces nhưng dùng chung PostgreSQL/Kafka Testcontainers.

**When:** chạy commit-focused tests song song, cleanup A trước.

**Then:** rows/event của B vẫn tồn tại và B test không bị ảnh hưởng; cleanup sau đó chỉ dọn B.

**Nghiệm thu:** không `TRUNCATE`/`FLUSHDB`/xóa topic shared, và có negative ownership assertion.

### Bài 10 — Mutation/negative-control campaign

**Given:** bộ tests xanh trên code đúng.

**When:** lần lượt inject các faults: no flush trong repository constraint test, force rollback, skip outbox, skip publisher, use stale reader.

**Then:** đúng test oracle phải fail khi contract bị phá. Nếu vẫn xanh, xác định assertion nào chỉ đọc in-memory state/cùng transaction và sửa.

**Nghiệm thu:** ghi bảng `mutation → test expected to fail → observed result → action`; không sửa production behavior bằng hacks chỉ để làm bài.

### Câu hỏi tự kiểm tra

1. Tại sao `save()` trả entity không chứng minh đã commit?
2. `IDENTITY` có thể khiến INSERT chạy sớm hơn sequence strategy như thế nào?
3. `EntityManager.flush()` làm gì và không làm gì?
4. `EntityManager.clear()` có thay transaction boundary không?
5. `@DataJpaTest` mặc định xử lý transaction/rollback ra sao?
6. Service `@Transactional(REQUIRED)` làm gì khi caller đã mở test transaction?
7. Tại sao `@Commit` không đảm bảo assertion bên trong test đã chạy sau commit?
8. `TestTransaction.end()` có tác dụng gì sau `flagForCommit()`?
9. Vì sao reader ở cùng DB transaction nhìn được dữ liệu chưa commit?
10. Tại sao reader ở snapshot REPEATABLE READ có thể không thấy commit mới?
11. Constraint nào có thể deferrable trong PostgreSQL? CHECK có phải ví dụ đúng không?
12. Điều gì xảy ra nếu outbox insert fail sau Order insert trong cùng transaction?
13. Vì sao `REQUIRES_NEW` có thể phá outbox atomicity?
14. Self-invocation làm transaction proxy mất hiệu lực trong điều kiện nào?
15. `MockMvc` synchronous khác HTTP RANDOM_PORT về test thread/transaction thế nào?
16. Khi nào HTTP 202 chứng minh request accepted mà chưa chứng minh completion?
17. `@TransactionalEventListener(AFTER_COMMIT)` có chạy sau rollback không?
18. Lưu audit row trong after-commit callback cần transaction boundary gì?
19. Kafka producer acknowledgement chứng minh những gì?
20. Đọc 0 consumer events tức thì có chứng minh event sẽ không được publish không?
21. Vì sao test cleanup phải theo run ID chứ không xóa toàn bảng?
22. Negative control force rollback mà test vẫn PASS cho thấy gì?
23. Nếu PostgreSQL connection mất ở COMMIT, có thể suy ra transaction rollback không?
24. Vì sao một test “đã flush và clear” vẫn có thể pass giả?
## 32. Checklist trước khi chấp nhận một test về persistence/commit

### 32.1. Hiểu đúng assertion

- [ ] Requirement đã được phân loại rõ: entity state, SQL constraint, committed DB state hay downstream effect.
- [ ] Test biết `EntityManager`/repository đang chạy trong transaction nào.
- [ ] Không dùng managed object/repository mock như bằng chứng duy nhất cho database commit.
- [ ] Nếu mục tiêu là SQL constraint, có explicit flush hoặc boundary chắc chắn chạy SQL.
- [ ] Nếu mục tiêu là committed state, có real commit và independent read.
- [ ] Nếu mục tiêu là after-commit callback, không chỉ assert event published trong JVM.
- [ ] Nếu mục tiêu là Kafka/consumer, có broker/consumer outcome ở đúng boundary.

### 32.2. JPA và flush

- [ ] Biết identifier strategy, Hibernate flush mode và timing có thể thay đổi SQL.
- [ ] `save()`/`saveAndFlush()` không bị mô tả là commit.
- [ ] `flush(); clear()` chỉ được dùng đúng mục đích, không thay independent transaction.
- [ ] SQL constraint test dùng cùng DB dialect/migrations khi behavior phụ thuộc PostgreSQL.
- [ ] Test đọc exception/root cause/SQLSTATE phù hợp, không nuốt lỗi commit.
- [ ] Deferred constraint được test tại COMMIT nếu requirement liên quan.

### 32.3. Spring transaction boundary

- [ ] Không gắn `@Transactional` vô thức lên test cần chứng minh production commit.
- [ ] Khi test-managed transaction hiện diện, `REQUIRED` service join transaction được hiểu đúng.
- [ ] Test dùng `TestTransaction.flagForCommit()/end()` khi cần assert ngay sau commit.
- [ ] Nếu dùng `@Commit`/`@AfterTransaction`, callback phase và fixture IDs được thiết kế rõ.
- [ ] Kiểm tra service được gọi qua Spring proxy, không self-invoke sai boundary.
- [ ] `REQUIRES_NEW`/`NESTED` được chọn theo atomicity contract, không chỉ để “test dễ PASS”.
- [ ] Reader query primary database bằng new transaction/snapshot, không dùng cache/replica vô thức.
- [ ] Với concurrent transaction test, connection pool đủ connections, barriers có timeout.

### 32.4. Atomicity và side effects

- [ ] Order và outbox cùng commit khi success.
- [ ] Fault outbox insert làm Order rollback.
- [ ] Fault Order insert không tạo orphan outbox.
- [ ] Rollback không kích hoạt `AFTER_COMMIT` effect.
- [ ] Audit write sau commit nếu có phải dùng transaction phù hợp và kiểm committed row.
- [ ] Kafka unavailable sau DB COMMIT không làm mất durable outbox intent.
- [ ] Broker acknowledgement và consumer committed effect được assert riêng.
- [ ] Event ID/idempotency key ổn định qua retry, không có duplicate business effect.
- [ ] Negative assertion chờ quiescence hoặc dựa vào durable invariant đúng.

### 32.5. Fixture và CI

- [ ] Sử dụng PostgreSQL Testcontainers với migrations; connection URL effective đúng.
- [ ] Shared Spring TestContext cache phù hợp Testcontainers lifecycle và dynamic ports.
- [ ] Mỗi test/run dùng unique IDs, namespace/tenant hoặc owned schema.
- [ ] Test committed được cleanup trong resource scope, không `TRUNCATE` shared DB.
- [ ] Dừng scheduled/async workers trước khi cleanup, tránh late writes.
- [ ] Parallel tests không reset global Kafka topic/Redis DB/WireMock mappings.
- [ ] Failure artifacts giữ SQL exception, commit state, event IDs và correlation IDs.
- [ ] Rerun PASS không ghi đè lỗi đầu tiên; test có fault/mutation negative controls.
- [ ] Timeout/polling có deadline hữu hạn và không dựa vào ngủ đoán.

## 33. Một quy trình kiểm tra nhanh khi nghi test xanh giả

Thực hành debug theo thứ tự tiết kiệm thời gian:

1. **Xác định contract:** “đã gọi save”, “SQL hợp lệ”, “row commit” hay “consumer effect”?
2. **Đọc assertion:** test đang assert Java object, mock invocation, same-context repository hay independent reader?
3. **Ghi transaction ownership:** Spring test-managed active? Service `@Transactional` proxy? `REQUIRED` hay `REQUIRES_NEW`?
4. **Ép flush có chủ đích:** nếu cần bắt statement constraints, gọi `flush()` và quan sát DB exception trước rollback.
5. **Chạm commit thật:** bỏ outer `@Transactional` của test hoặc dùng `TestTransaction.end()`/explicit transaction template.
6. **Đọc bằng transaction/snapshot mới:** JDBC query primary bằng exact `orderId`/`eventId`.
7. **Inject negative control:** force rollback/duplicate deferred key/throw outbox insert; test có đỏ đúng điểm không?
8. **Tách async phase:** nếu có outbox/Kafka/after-commit, trigger/await riêng và ghi rõ acceptance vs completion.
9. **Kiểm tra fixture isolation:** không có stale rows/events từ runs khác; cleanup không giết workers đang chạy.
10. **Lưu evidence và sửa assertion:** commit SQLSTATE, transaction complete/rollback, independent DB counts, broker/consumer state và first-failure artifact.

### 33.1. Ví dụ báo cáo chẩn đoán

~~~text
testId                    = OrderOutboxAtomicityIT.commitsOrderAndOutbox
testRunId                 = it-4d2a
testManagedTxActive       = true
servicePropagation       = REQUIRED
serviceJoinedTestTx      = true
orderRepositorySave      = invoked
entityManagerFlush       = completed
transactionCommit        = NOT_EXECUTED_YET
independentReaderOrder   = 0
independentReaderOutbox  = 0
testOriginalAssertion    = PASS in same persistence context
diagnosis                 = FALSE_GREEN
fix                       = end/commit transaction, JDBC readback
~~~

Đây là minh họa cho cách ghi chứng cứ; các trường `serviceJoinedTestTx` và `transactionCommit` phải đến từ instrumentation/transaction-aware diagnostics được cấu hình an toàn, không tự phỏng đoán từ một logger. Không xuất tokens/passwords hoặc dữ liệu khách hàng vào artifact.

### 33.2. Gắn test với failure phase

| Failure phase | Log/exception gợi ý | Trạng thái có thể chứng minh |
| --- | --- | --- |
| Trước flush | Validation/domain exception | Chưa gửi pending SQL đó |
| Flush/statement | DB constraint SQLSTATE | Transaction phải rollback hoặc xử lý đúng |
| Commit | Deferred constraint, connection loss | Commit fail chắc chắn hoặc outcome ambiguous |
| Sau commit | After-commit callback/publisher error | Local DB có thể đã durable |
| Broker/consumer | Kafka ack timeout/handler failure | Phải đọc broker và consumer ledger riêng |

Nếu một test assert ở phase trước nhưng requirement ở phase sau, nâng test oracle thay vì chỉ tăng timeout.

## 34. Rubric đánh giá bài thực hành tổng hợp

| Hạng mục | Chưa đạt | Đạt | Tốt |
| --- | --- | --- | --- |
| Phân biệt flush/commit | Dùng như từ đồng nghĩa | Giải thích và test riêng | Có trước/sau commit independent reader |
| JPA persistence context | Assert trên managed object | `flush/clear` đúng | Tách cache, SQL và commit oracles |
| Spring TestContext | `@Transactional` bao hết | Biết rollback mặc định | Dùng `TestTransaction`/service-owned tx đúng |
| DB constraint | Chỉ mock exception | Real immediate constraint | Có deferred commit-time case |
| Atomicity | Verify save calls | Order/Outbox committed together | Inject fault, kiểm rollback hai chiều |
| HTTP boundary | Chỉ mock controller | HTTP RANDOM_PORT + DB read | Kiểm response/error mapping/async scope |
| Messaging | Assert send invocation | Broker ack/record | Consumer committed effect + idempotency |
| Negative controls | Không có | Một mutation làm test đỏ | Fault matrix theo từng phase |
| Isolation | Xóa toàn table | Cleanup theo IDs | Chạy parallel, sibling data còn |
| Diagnostics | Chỉ “test xanh” | Assertion/SQLSTATE/root cause | First-failure evidence + transaction ownership |

### 34.1. Đầu ra kỳ vọng từ người học

Một submission tốt nên có:

- Bản test xanh giả đầu tiên và giải thích chính xác vì sao oracle sai.
- Bản test có flush/constraint assertion hoặc commit/independent-read assertion đúng requirement.
- Ít nhất một test rollback atomicity và một test commit success.
- Logs/notes cho transaction ownership và committed visibility.
- Đoạn code cleanup theo unique run IDs.
- Bằng chứng negative control làm test đỏ khi thiếu commit/outbox.
- Phần trình bày “đã kiểm chứng” vs “chưa kiểm chứng” cho Kafka/consumer/HTTP scope.

Không cần mọi exercise compile độc lập từ snippets minh họa trong giáo trình; khi hiện thực trong một repository, người học cần dùng DTO/schema/dependency/framework versions của dự án để chạy được.

## 35. Tổng kết

**Phát hiện test pass giả do chưa flush hoặc transaction chưa commit** là kỹ năng kiểm thử tích hợp cốt lõi. JPA cho phép test nhìn thấy object đã đổi trong persistence context; `save()` có thể chưa gửi SQL, `flush()` chỉ đồng bộ pending statements, còn Spring `@Transactional` test thường rollback sau khi method kết thúc. Vì vậy một assertion trên entity hoặc repository trong cùng test transaction có thể báo PASS dù business data chưa từng commit.

Để có **bằng chứng commit thực sự**, hãy điều khiển transaction boundary rõ ràng: để service qua Spring proxy sở hữu transaction ở test không `@Transactional`, hoặc sử dụng `TestTransaction.flagForCommit()/end()` hay `TransactionTemplate` đúng phạm vi. Sau commit, đọc committed state từ JDBC/transaction/snapshot độc lập trên PostgreSQL primary. Với deferred constraints, assert phải chạy qua **COMMIT** chứ không dừng ở `flush()`.

Với workflow **Order → Outbox → Kafka → Consumer**, đừng gộp các mức bằng chứng. Order và Outbox phải cùng commit/rollback theo local transaction. Kafka producer ack chỉ chứng minh broker acknowledgement, còn consumer effect cần committed ledger của consumer. Callback `AFTER_COMMIT` và asynchronous publishers cũng cần test phase riêng; failure sau DB commit không tự đảo ngược DB transaction.

Sử dụng **JUnit 5, Spring TestContext, PostgreSQL/Kafka Testcontainers, JDBC committed readers, TestTransaction, Awaitility và fixtures có unique run IDs** để thực hành từng tầng. Kiểm tra cả happy path lẫn negative controls: nếu bỏ commit, làm outbox fail hoặc nuốt event mà test vẫn xanh, oracle của test đang thiếu bằng chứng. Một integration test đáng tin phải trả lời được: **đã flush SQL nào, transaction nào đã commit, observer độc lập nhìn thấy gì, side effect nào hoàn tất, và test có thực sự FAIL khi invariant bị phá hay không?**
