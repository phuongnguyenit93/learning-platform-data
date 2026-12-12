# @Transactional trong test và các giả định về rollback

## Mục tiêu học tập

Trong kiểm thử tích hợp, annotation `@Transactional` thường khiến test dễ viết: tạo dữ liệu, gọi repository, thực hiện assertion và để Spring rollback sau khi test kết thúc. Nhưng một kết luận như “test có `@Transactional` nên mọi thay đổi đều tự được hoàn tác” là **không đúng trong nhiều tình huống**. Transaction của test có phạm vi cụ thể: nó gắn với Spring TestContext, transaction manager và thường là thread hiện tại. HTTP server chạy trên thread khác, `REQUIRES_NEW`, tác vụ bất đồng bộ, message broker, file system hoặc transaction commit độc lập đều có thể nằm ngoài phạm vi rollback đó.

Bài học nằm trong chương **Giao dịch** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, tập trung vào thiết kế kiểm thử tích hợp để xác minh tương tác thực giữa API, service, database, messaging và phụ thuộc bên ngoài. Các ví dụ dùng JUnit 5, Spring TestContext, Spring Data JPA, Testcontainers, fixture, transaction và cơ chế cô lập dữ liệu, nhằm giúp bộ test ổn định trong CI.

Sau bài học, bạn có thể:

- Giải thích ai khởi tạo transaction, transaction bắt đầu/kết thúc lúc nào và khi nào Spring TestContext rollback.
- Phân biệt **test-managed transaction** với **Spring-managed transaction của service** và transaction độc lập từ một request/thread khác.
- Phát hiện các giả định sai về `repository.save()`, `flush()`, `clear()`, commit và dữ liệu có thể nhìn thấy từ connection khác.
- Chọn đúng giữa `@Transactional` test, `@Rollback`, `@Commit`, `TestTransaction` và cleanup tường minh.
- Thiết kế test cho `@TransactionalEventListener(AFTER_COMMIT)`, `REQUIRES_NEW`, MockMvc, HTTP thật và tác dụng phụ ngoài database.
- Dùng PostgreSQL qua Testcontainers để kiểm chứng hành vi transaction thực, tránh false positive do mock hoặc database không tương đương production.

## 1. “Transaction của test” là transaction nào?

Giả sử test gọi một service:

~~~java
@Test
@Transactional
void createsOrder() {
    orderService.createOrder(...);
    assertThat(orderRepository.count()).isEqualTo(1);
}
~~~

Ở đây có thể xuất hiện ba loại transaction khác nhau:

| Loại | Ai điều khiển | Ví dụ | Có chịu rollback mặc định của test không? |
| --- | --- | --- | --- |
| **Test-managed** | Spring TestContext, chủ yếu qua `TransactionalTestExecutionListener` | Method test có `@Transactional` | **Có**, nếu thuộc transaction được listener mở |
| **Spring-managed** | `PlatformTransactionManager` theo `@Transactional` ở bean/service | `OrderService.createOrder()` | **Có nếu cùng tham gia test transaction**; không nếu mở transaction độc lập |
| **Application-managed** | Code trực tiếp dùng `TransactionTemplate`/transaction manager, hoặc cơ chế transaction ngoài ứng dụng | Một khối `TransactionTemplate.execute` | Phụ thuộc propagation và transaction thực tế được mở |

Điều quan trọng là **tham gia cùng transaction**, không chỉ có cùng annotation. Khi service sử dụng propagation mặc định `REQUIRED`, được gọi đồng bộ trong thread của test và sử dụng cùng transaction manager, nó thường tham gia test transaction đang hoạt động. Khi service chạy trong một transaction độc lập, rollback ở method test không thể hoàn tác commit trước đó.

### Sơ đồ ranh giới

~~~mermaid
flowchart TD
    T["JUnit test method @Transactional"] --> L["Spring TestContext: begin test transaction"]
    L --> S["Gọi service REQUIRED trong cùng thread"]
    S --> D["Repository / SQL trong test transaction"]
    D --> R["Spring TestContext: rollback mặc định"]
    L --> N["Service REQUIRES_NEW qua Spring proxy"]
    N --> C["Transaction độc lập: commit/rollback riêng"]
    L --> H["HTTP RANDOM_PORT hoặc @Async"]
    H --> O["Thread/transaction khác"]
    O --> E["Commit theo logic ứng dụng"]
    R -. "Không tự rollback" .-> C
    R -. "Không tự rollback" .-> E
~~~

Trong một test tích hợp nhiều thành phần, rollback database cũng **không tự đảo ngược** message đã gửi Kafka/RabbitMQ, file đã ghi, email đã gửi, request đến API bên ngoài hoặc thay đổi trong một database khác. Muốn kiểm soát side effect, cần fixture/namespace test, cơ chế cleanup, outbox hoặc quy trình bù trừ phù hợp.

## 2. Spring TestContext quản lý vòng đời transaction thế nào?

`TransactionalTestExecutionListener` của Spring TestContext hỗ trợ tạo **test-managed transaction** khi method/class test có `@Transactional` phù hợp và có transaction manager trong ApplicationContext.

Trình tự đơn giản hóa cho mỗi method:

~~~mermaid
sequenceDiagram
    participant J as JUnit Jupiter
    participant T as Spring TestContext
    participant DB as Database
    J->>T: @BeforeTransaction
    Note over T: Chưa có test-managed transaction
    T->>DB: BEGIN test transaction
    J->>T: @BeforeEach
    J->>T: @Test
    T->>DB: INSERT / UPDATE / SELECT
    J->>T: @AfterEach
    T->>DB: ROLLBACK mặc định
    J->>T: @AfterTransaction
    Note over T: Đã kết thúc test-managed transaction
~~~

Các chú ý chính:

- `@BeforeTransaction` và `@AfterTransaction` chạy **ngoài** test-managed transaction; phù hợp kiểm chứng trạng thái đã commit trước/sau test.
- `@BeforeEach` và `@AfterEach` thường chạy **bên trong** test-managed transaction khi method có transaction. Các thay đổi dữ liệu tạo ở đó cũng có thể bị rollback.
- `@BeforeAll`/`@AfterAll` không nằm trong transaction của một method test; nếu setup DB tại đó, bạn cần cleanup riêng.
- Nếu method không được quản lý transaction, Spring TestContext không tự rollback chỉ vì có Spring Boot.
- Annotation `@Transactional` dùng trên method/class test chỉ có hiệu lực khi test chạy với Spring TestContext và transaction manager tương ứng. Việc test có thể gọi repository không tự chứng minh listener đang quản lý transaction.

### Mặc định ở các kiểu test

| Cấu hình | Transaction mặc định của method test | Hệ quả |
| --- | --- | --- |
| `@DataJpaTest` | Thường **có** test-managed transaction, rollback mặc định | Rất tiện kiểm JPA/repository, nhưng cần test riêng khi muốn quan sát commit |
| `@JdbcTest` | Thường có transaction và rollback mặc định | Kiểm SQL/JDBC với dữ liệu cô lập |
| `@SpringBootTest` | **Không tự tạo** transaction test chỉ vì có annotation này | Request/service có thể commit bình thường |
| `@SpringBootTest + @Transactional` trên test | Có test-managed transaction | Synchronous service `REQUIRED` có thể tham gia; cần kiểm thread/propagation |
| `@SpringBootTest(webEnvironment=RANDOM_PORT)` | Server chạy qua kết nối HTTP thật | Transaction ở thread test **không** bao phủ request của server |

Các annotation `@DataJpaTest`/`@JdbcTest` mang tính định hướng kiểm thử một lát cắt, không chứng minh đã chạy toàn bộ API, messaging hay phụ thuộc bên ngoài. Cần chọn tầng kiểm thử theo rủi ro muốn xác minh.

## 3. Rollback mặc định, @Rollback và @Commit

Trong test transaction do Spring TestContext quản lý, **mặc định rollback** ngay cả khi test thành công. Có thể thay đổi bằng:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.test.annotation.Commit;
import org.springframework.test.annotation.Rollback;
import org.springframework.transaction.annotation.Transactional;

class TransactionPolicyExamples {

    @Test
    @Transactional
    void defaultRollback() {
        // Các thay đổi trong test-managed transaction sẽ rollback.
    }

    @Test
    @Transactional
    @Rollback(false)
    void commitsInstead() {
        // Spring TestContext commit transaction khi method kết thúc.
    }

    @Test
    @Transactional
    @Commit
    void alsoCommits() {
        // @Commit tương đương cách chọn commit thay vì rollback.
    }
}
~~~

Đoạn trên chỉ minh họa annotation: ứng dụng vẫn cần Spring TestContext/transaction manager được cấu hình đúng. **Không nên dùng `@Commit` chỉ để “test dữ liệu vẫn còn”** rồi bỏ mặc database bẩn cho test tiếp theo. Nếu cần kiểm sau commit, phải có fixture và cleanup rõ ràng.

### Phân biệt quy tắc rollback của service và test

- Với transaction **của ứng dụng**, quy tắc mặc định thường rollback khi có `RuntimeException` hoặc `Error`; checked exception có thể không kích hoạt rollback nếu không cấu hình `rollbackFor` hoặc chính sách toàn cục tương ứng.
- Với **test-managed transaction**, Spring TestContext chọn rollback theo chính sách test, mặc định **rollback dù assertion pass**; `@Rollback`/`@Commit` là cách điều khiển trực tiếp.
- Các thuộc tính như `rollbackFor`/`noRollbackFor` trên `@Transactional` của test **không thay thế** `@Rollback`/`@Commit` của Spring TestContext.

Điểm này rất dễ gây nhầm: một test có thể pass và rollback, trong khi service thực tế khi được gọi qua HTTP sẽ commit. Kết quả test chỉ xác nhận nghiệp vụ **trong transaction mà test đang mở**.

### Một số thuộc tính @Transactional không dùng như bạn tưởng trong test

Spring TestContext hỗ trợ chính thức một tập thuộc tính `@Transactional` dành cho test. Có thể dùng `value`/`transactionManager` để chọn manager; propagation `NOT_SUPPORTED` hoặc `NEVER` làm test **không chạy trong test-managed transaction**. Các thuộc tính như isolation, timeout, readOnly, rollbackFor/noRollbackFor không nên được giả định là listener sẽ áp dụng như khi gọi service qua proxy.

Nếu muốn kiểm isolation hoặc timeout của nghiệp vụ, hãy đặt cấu hình ở **service/transaction thực**, chạy test qua ranh giới tương ứng và quan sát từ các connection độc lập. Đừng gắn `@Transactional(isolation=SERIALIZABLE)` vào method test rồi kết luận rằng giao dịch nghiệp vụ luôn chạy ở isolation đó.

## 4. Ví dụ tối thiểu với JUnit 5, JPA và PostgreSQL

Ta xây dựng một entity đặt chỗ nhỏ để quan sát khác biệt giữa **SQL đã chạy** và **dữ liệu được commit**.

### 4.1. Entity và repository

~~~java
import jakarta.persistence.*;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

@Entity
@Table(name = "test_reservations")
public class ReservationEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "reservation_code",
            nullable = false,
            unique = true,
            length = 80)
    private String reservationCode;

    protected ReservationEntity() {}

    public ReservationEntity(String reservationCode) {
        this.reservationCode = reservationCode;
    }

    public Long getId() {
        return id;
    }

    public String getReservationCode() {
        return reservationCode;
    }
}

interface ReservationRepository
        extends JpaRepository<ReservationEntity, Long> {
    Optional<ReservationEntity> findByReservationCode(String code);
}
~~~

Migration PostgreSQL minh họa:

~~~sql
CREATE TABLE test_reservations (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    reservation_code VARCHAR(80) NOT NULL UNIQUE
);
~~~

Ở môi trường học tập, migration cần được áp dụng qua Flyway/Liquibase hoặc cơ chế tạo schema đã được quy định. Ví dụ phía dưới giả định bảng đã tồn tại và Hibernate có thể validate mapping.

### 4.2. Test chứng minh flush vẫn có thể bị rollback

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import jakarta.persistence.EntityManager;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.transaction.AfterTransaction;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
        replace = AutoConfigureTestDatabase.Replace.NONE)
@TestPropertySource(properties =
        "spring.jpa.hibernate.ddl-auto=validate")
class ReservationRollbackIT {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired ReservationRepository repository;
    @Autowired EntityManager entityManager;
    @Autowired JdbcTemplate jdbc;

    private String code;

    @Test
    void flushSendsSqlButTestStillRollsBack() {
        code = "RES-" + UUID.randomUUID();

        ReservationEntity saved =
                repository.save(new ReservationEntity(code));
        entityManager.flush();   // SQL được gửi trong transaction
        Long id = saved.getId();
        entityManager.clear();   // Bỏ cache cấp một

        assertThat(repository.findById(id)).isPresent();
        Integer visibleInsideTest = jdbc.queryForObject(
                """
                SELECT COUNT(*) FROM test_reservations
                WHERE reservation_code = ?
                """, Integer.class, code);
        assertThat(visibleInsideTest).isEqualTo(1);
    }

    @AfterTransaction
    void rowIsAbsentAfterAutomaticRollback() {
        Integer afterRollback = jdbc.queryForObject(
                """
                SELECT COUNT(*) FROM test_reservations
                WHERE reservation_code = ?
                """, Integer.class, code);
        assertThat(afterRollback).isZero();
    }
}
~~~

Để chạy ví dụ, cần Spring Boot có `@ServiceConnection` (Spring Boot 3.1+), các dependency `spring-boot-starter-data-jpa`, `spring-boot-starter-test`, `spring-boot-testcontainers`, Testcontainers PostgreSQL/JUnit và driver PostgreSQL. Với `ddl-auto=validate`, schema phải do migration hoặc setup của test tạo trước.

**Giải thích từng mốc:**

1. `@DataJpaTest` khởi tạo test-managed transaction, mặc định rollback.
2. `repository.save(...)` đưa entity vào persistence context. Vì dùng `IDENTITY`, SQL INSERT có thể xảy ra sớm để lấy ID.
3. `entityManager.flush()` đảm bảo những thay đổi cần flush đã được gửi xuống database, **không commit**.
4. `entityManager.clear()` tránh trường hợp `findById` chỉ trả object còn nằm trong persistence context.
5. JDBC đọc thấy row trong cùng test transaction; đây là bằng chứng dữ liệu có mặt **trong transaction**, chưa phải bằng chứng transaction đã commit.
6. Sau khi method kết thúc, Spring TestContext rollback. `@AfterTransaction` chạy ngoài test-managed transaction và chứng minh row không tồn tại nữa.

`@AfterTransaction` có thể chạy ngay cả khi test method thất bại, nên fixture phải được thiết kế để không dereference biến chưa khởi tạo trong trường hợp setup thất bại trước khi gán. Trong ví dụ dành cho một test method, biến `code` được gán trước thao tác ghi; khi mở rộng nhiều test, nên quản lý fixture rõ theo từng method.

**Một hệ quả nhỏ nhưng quan trọng:** giá trị sequence/identity đã cấp **không nhất thiết được hoàn lại** khi rollback. Không viết test kỳ vọng các ID luôn liên tiếp hoặc số ID quay về ban đầu.

## 5. Save, flush, clear, commit và rollback là các bước khác nhau

| Thao tác | Tác động điển hình | Có chứng minh commit không? |
| --- | --- | --- |
| `repository.save(entity)` | Persist/merge entity theo Spring Data JPA; SQL có thể chưa phát hết | Không |
| `repository.saveAndFlush(entity)` | Save rồi flush thay đổi xuống DB | Không |
| `entityManager.flush()` | Đồng bộ thay đổi đang chờ thành SQL trong transaction hiện tại | Không |
| `entityManager.clear()` | Detach các entity trong persistence context | Không |
| `transactionManager.commit(...)` | Commit transaction thực nếu thành công | Có, với phạm vi transaction đó |
| Spring TestContext rollback | Đảo ngược thay đổi còn nằm trong test transaction | Không áp dụng cho transaction độc lập đã commit |

**Flush không đồng nghĩa commit.** Một SQL INSERT thành công sau flush vẫn có thể biến mất khi transaction rollback. Ngược lại, lỗi cũng có thể chỉ xuất hiện ở commit, chẳng hạn constraint được khai báo `DEFERRABLE INITIALLY DEFERRED` trong PostgreSQL hoặc xử lý/synchronization có logic tại thời điểm commit.

Do đó, `@DataJpaTest` rollback mặc định **không đủ để kiểm tất cả hành vi của commit**. Nếu rủi ro nằm ở commit hoặc event after-commit, dùng test có commit thật rồi cleanup tường minh.

### Ngộ nhận về first-level cache

~~~java
repository.save(entity);
assertThat(repository.findById(entity.getId())).isPresent();
~~~

Đoạn này có thể chỉ nhìn thấy entity đang được quản lý trong persistence context. Đối với mục tiêu **kiểm mapping entity-column**, hãy flush, clear, truy vấn lại; đối với mục tiêu **độ bền sau commit**, hãy commit rồi quan sát từ transaction/connection độc lập.

Ngay cả sau `clear()`, nếu vẫn ở **cùng transaction**, kết quả truy vấn mới có thể nhìn thấy những thay đổi chưa commit do transaction đó thực hiện. Nó không chứng minh rằng client khác đã có thể nhìn thấy row.

## 6. MockMvc: khi test và controller cùng thread

Một test `@SpringBootTest` sử dụng `MockMvc` thường chạy controller đồng bộ trong thread của test:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
@Transactional
class ReservationMvcIT {
    @Autowired MockMvc mvc;

    @Test
    void postReservation() throws Exception {
        mvc.perform(post("/api/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"reservationCode":"RES-MOCK"}
                    """))
           .andExpect(status().isCreated());
    }
}
~~~

Đây là **một phương thức kiểm thử ví dụ**: giả định controller `POST /api/reservations`, các import MockMvc/JUnit/Spring tương ứng và service/repository thực đã tồn tại. Nếu Spring Security bật, cần bổ sung xác thực/CSRF theo contract.

Khi controller gọi service `@Transactional(propagation=REQUIRED)` **đồng bộ** và cùng transaction manager, transaction của service thường tham gia transaction do test mở. Kết thúc method test, listener rollback: request mô phỏng trả `201` nhưng database không giữ lại row.

Điều này hữu ích khi kiểm API mapping/service trong môi trường cách ly. Tuy nhiên, nó có thể **che một số vấn đề**:

- Event chỉ phát sau commit không chạy vì test không commit.
- Constraint hoặc callback chỉ xảy ra lúc commit chưa được kiểm chứng.
- Lazy-loading có thể vô tình hoạt động vì transaction còn mở trong suốt test, dù khi truy cập thực tế transaction kết thúc trước serialization.
- Một service vốn commit ở cuối request thật lại bị trì hoãn đến cuối transaction của test.
- Kiểm tra “row đã tạo” bằng repository trong cùng thread/transaction chỉ chứng minh visibility bên trong transaction.

Không nên kết luận rằng hành vi request qua HTTP thật cũng sẽ tự rollback chỉ vì MockMvc test rollback.

### Khi nào không thêm @Transactional cho MockMvc test?

Nếu mục tiêu là xác minh transaction boundary thực của service, event sau commit, failure khi commit hoặc cleanup khi request hoàn tất, hãy **không mở transaction ở test**. Khi đó controller/service quản lý transaction như luồng ứng dụng thường lệ. Test phải cleanup các row và tác dụng phụ đã commit.

## 7. RANDOM_PORT: rollback của test không đi qua HTTP socket

Với `@SpringBootTest(webEnvironment = RANDOM_PORT)`, test client thực hiện request tới một embedded server đang chạy trên cổng ngẫu nhiên. Luồng xử lý HTTP của server thường ở thread khác thread test. Transaction của test dựa trên thread-bound context nên **không bao phủ** transaction của request trên server.

~~~mermaid
sequenceDiagram
    participant T as JUnit test thread
    participant M as Test transaction manager
    participant W as Web server thread
    participant D as PostgreSQL
    T->>M: BEGIN (nếu test @Transactional)
    T->>W: HTTP POST /api/reservations
    W->>D: BEGIN application transaction
    W->>D: INSERT reservation
    W->>D: COMMIT
    W-->>T: HTTP 201 Created
    T->>M: ROLLBACK test transaction
    Note over D: Row do server commit vẫn tồn tại
~~~

Ví dụ test HTTP thật, **không dùng `@Transactional` trên method test**:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest(webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT)
class ReservationHttpIT {
    @LocalServerPort int port;
    @Autowired JdbcTemplate jdbc;

    @Test
    void committedHttpWriteNeedsExplicitCleanup() throws Exception {
        String code = "RES-HTTP-" + UUID.randomUUID();

        String json = """
                {"reservationCode":"%s"}
                """.formatted(code);

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:" + port
                        + "/api/reservations"))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(json))
                .build();

        try {
            HttpResponse<String> response =
                    HttpClient.newHttpClient().send(
                        request,
                        HttpResponse.BodyHandlers.ofString());

            assertThat(response.statusCode()).isEqualTo(201);

            Integer stored = jdbc.queryForObject(
                "SELECT COUNT(*) FROM test_reservations "
                        + "WHERE reservation_code = ?",
                Integer.class, code);
            assertThat(stored).isEqualTo(1);
        } finally {
            jdbc.update(
                "DELETE FROM test_reservations "
                        + "WHERE reservation_code = ?", code);
        }
    }
}
~~~

Ví dụ giả định API/DB thật có tên bảng và hợp đồng như mục 4; cần cấu hình PostgreSQL container test tương ứng trong ApplicationContext. Nếu test chạy trong hệ thống có phân quyền, thêm header/token test hợp lệ. `finally` giúp cleanup ngay cả khi assertion fail, nhưng với hệ thống có FK/outbox/message, phải cleanup tất cả dữ liệu liên quan theo đúng thứ tự.

**Không thêm `@Transactional` lên test trên để “tự cleanup”**. Ngay cả nếu làm vậy, transaction thread test và transaction thread web server vẫn độc lập; cleanup tường minh mới kiểm soát được dữ liệu đã commit.

## 8. Propagation: REQUIRED và REQUIRES_NEW

Propagation của service có thể thay đổi hoàn toàn khả năng rollback của test.

### 8.1. REQUIRED thường tham gia transaction của test

~~~java
@Service
class ReservationService {
    private final ReservationRepository repository;

    ReservationService(ReservationRepository repository) {
        this.repository = repository;
    }

    @Transactional // Propagation.REQUIRED là mặc định
    public Long create(String code) {
        return repository.save(
                new ReservationEntity(code)).getId();
    }
}
~~~

Nếu gọi method trên qua Spring bean proxy trong cùng thread với test-managed transaction và cùng transaction manager, nó thường **tham gia** test transaction. Khi test rollback, row sẽ biến mất. Đây là behavior đúng với propagation REQUIRED.

### 8.2. REQUIRES_NEW có transaction độc lập

~~~java
@Service
class ReservationAuditService {
    private final AuditRepository auditRepository;

    ReservationAuditService(AuditRepository auditRepository) {
        this.auditRepository = auditRepository;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAudit(String reference) {
        auditRepository.save(new AuditEntry(reference));
    }
}
~~~

Đây là snippet minh họa; `AuditRepository` và `AuditEntry` là các thành phần ứng dụng cần triển khai. Khi gọi `recordAudit()` **qua Spring proxy**, Spring tạm ngưng transaction hiện tại và mở một transaction khác. Nếu method hoàn tất thành công, transaction mới có thể commit, **dù transaction ngoài của test sau đó rollback**.

Ví dụ một service tạo đơn trong test transaction rồi ghi audit bằng `REQUIRES_NEW`. Sau rollback của test:

- Row đơn ở transaction ngoài bị rollback.
- Row audit ở transaction độc lập **có thể vẫn tồn tại**.
- Nếu audit mang FK trỏ tới row đơn chưa commit của transaction ngoài, hành vi có thể khác: transaction mới không nhìn thấy row chưa commit và có thể bị FK violation, lock hoặc timeout.

Do đó, trong test propagation, fixture phải được thiết kế theo thứ tự commit và FK thực. Nếu muốn đo đúng hành vi `REQUIRES_NEW`, khởi tạo trước những parent row đã commit ở transaction độc lập/fixture và dọn row audit đã commit sau test.

**Lưu ý về proxy:** Gọi `this.methodAnnotatedRequiresNew()` từ một method khác trong **cùng bean** thường không đi qua Spring proxy, nên annotation propagation có thể không được áp dụng. Kiểm thử transaction nên gọi qua bean thực do container quản lý và, khi cần, quan sát transaction tại database/connection thay vì chỉ dựa vào annotation.

### 8.3. Bảng quyết định theo đường thực thi

| Đường gọi | Tham gia test transaction? | Có bị rollback khi test kết thúc? |
| --- | --- | --- |
| Repository gọi trực tiếp từ test `@Transactional` | Thường có | Có |
| Service `@Transactional(REQUIRED)` đồng bộ, cùng thread/manager | Thường có | Có |
| Service `@Transactional(REQUIRES_NEW)` qua proxy | Không, transaction mới | Không nếu transaction mới đã commit |
| Service `NOT_SUPPORTED` qua proxy | Không, transaction hiện tại bị tạm ngưng | Tác động DB có thể auto-commit hoặc do transaction khác |
| `@Async`/thread pool | Không tự kế thừa test transaction thread-bound | Không tự bị rollback |
| HTTP `RANDOM_PORT` | Không, server dùng thread/transaction riêng | Không |
| Message broker/object storage/external HTTP | Nằm ngoài transaction DB thông thường | Không |

Các kết luận “thường có” giả định chỉ một `PlatformTransactionManager` phù hợp, các service dùng cùng manager và không có logic transaction tùy chỉnh. Khi nhiều datasource/manager, phải xác định chính xác transaction manager sở hữu mỗi tài nguyên.

## 9. TestTransaction: điều khiển commit/rollback trong test

Spring TestContext cung cấp `TestTransaction` để điều khiển một test-managed transaction đang hoạt động. Nó hữu ích khi một method cần:

1. Tạo dữ liệu trong test transaction.
2. **Commit thật** để kích hoạt after-commit hoặc quan sát từ connection khác.
3. Chạy assertion ngoài transaction vừa commit.
4. Cleanup rõ ràng.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.test.context.transaction.TestTransaction;
import org.springframework.transaction.annotation.Transactional;

@Test
@Transactional
void explicitCommitForAfterCommitBehavior() {
    String code = "RES-COMMIT-" + UUID.randomUUID();

    ReservationEntity created = repository.save(
            new ReservationEntity(code));
    repository.flush();
    Long id = created.getId();

    assertThat(TestTransaction.isActive()).isTrue();

    TestTransaction.flagForCommit();
    TestTransaction.end(); // kết thúc và commit transaction hiện tại

    assertThat(TestTransaction.isActive()).isFalse();
    assertThat(repository.findById(id)).isPresent();

    try {
        // Kiểm tra after-commit event, outbox, state từ connection mới...
    } finally {
        repository.deleteById(id); // cleanup dữ liệu đã commit
    }
}
~~~

Snippet là method đặt trong một test class Spring đã inject `ReservationRepository` và cấu hình DB. Sau `TestTransaction.end()`, repository method có thể mở transaction riêng cho thao tác đọc/ghi theo cấu hình Spring Data JPA. Khi dự án có FK/event/outbox, cần cleanup các resource liên quan; có thể dùng `JdbcTemplate` hoặc service cleanup riêng.

Nếu muốn tiếp tục test bằng một **test-managed transaction mới** trong cùng method, dùng `TestTransaction.start()` sau `end()`, rồi chọn cờ commit/rollback phù hợp. `TestTransaction` chỉ quản lý transaction do Spring TestContext mở; nó không cung cấp cơ chế rollback transaction của request HTTP ở thread khác.

### Không dùng commit tường minh một cách tràn lan

Commit trong test có chi phí: phải dọn dữ liệu đã lưu, side effect ngoài DB và trạng thái có thể ảnh hưởng test khác. Hãy giữ phần lớn test repository ở rollback mặc định, chỉ dùng commit thực cho những hành vi cần thiết như:

- `@TransactionalEventListener(phase = AFTER_COMMIT)`.
- Constraint/callback chỉ kích hoạt khi commit.
- Transaction visibility từ một connection độc lập.
- Concurrent transactions và isolation thực.
- Contract API với service commit ở ranh giới request.

## 10. Sự kiện AFTER_COMMIT và outbox: lý do test rollback có thể bỏ sót lỗi

Giả sử service phát một domain event:

~~~java
@Service
class ReservationApplicationService {
    private final ReservationRepository repository;
    private final ApplicationEventPublisher events;

    ReservationApplicationService(
            ReservationRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public Long create(String code) {
        ReservationEntity saved = repository.save(
                new ReservationEntity(code));
        events.publishEvent(
                new ReservationCreated(saved.getId(), code));
        return saved.getId();
    }
}
~~~

Một listener giả định:

~~~java
@Component
class ReservationEventListener {
    private final NotificationGateway gateway;

    ReservationEventListener(NotificationGateway gateway) {
        this.gateway = gateway;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    void afterCommit(ReservationCreated event) {
        gateway.notifyCreated(event);
    }
}
~~~

Trong test `@Transactional` được rollback mặc định, listener `AFTER_COMMIT` **không chạy** do không có commit thành công. Test có thể pass dù implementation của listener bị lỗi. Nếu nghiệp vụ yêu cầu gửi event sau commit, phải dùng một test có commit thực hoặc gọi qua ranh giới request commit như production.

### Nhưng commit có bảo đảm gửi message thành công không?

**Không.** Database transaction commit và broker publish là hai tài nguyên độc lập nếu ứng dụng không có cơ chế phối hợp. Listener chạy sau commit có thể lỗi khi gửi message; row DB vẫn đã commit. Với yêu cầu bảo đảm phát event, cân nhắc **transactional outbox**: service ghi dữ liệu nghiệp vụ và outbox trong cùng DB transaction; publisher riêng gửi event từ outbox với retry/idempotency.

Integration test nên kiểm hai lớp:

- Trong transaction nghiệp vụ, order/reservation và outbox được ghi atomically; rollback không để lại cả hai.
- Sau commit, publisher/broker/consumer test dùng Testcontainers hoặc phụ thuộc test cô lập; message được gửi/consume theo contract, không mất event và xử lý duplicate đúng.

Nếu dùng Kafka/RabbitMQ, không dùng broker chung của môi trường phát triển làm fixture. Dùng namespace/topic/queue/correlation ID riêng và polling với deadline; tránh `Thread.sleep` cố định để “chờ event”.

## 11. Tác vụ bất đồng bộ và preemptive timeout

### 11.1. @Async, scheduler và executor

Transaction của Spring thường gắn với thread hiện tại qua `TransactionSynchronizationManager`. Khi code chạy trong `@Async`, `CompletableFuture.supplyAsync`, thread pool hoặc scheduled task, nó không tự kế thừa test-managed transaction.

~~~java
@Service
class ReportService {
    @Async
    public CompletableFuture<Void> createReportAsync(
            String reference) {
        // Thực thi trên thread khác.
        // Không tự tham gia transaction đang mở ở thread test.
        return CompletableFuture.completedFuture(null);
    }
}
~~~

Nếu tác vụ đó dùng repository với transaction riêng, nó có thể commit. Hơn nữa, nó **không nhìn thấy dữ liệu chưa commit** của thread test tùy isolation/DB; test có thể flaky nếu worker async đọc parent row vừa được insert trong test-managed transaction nhưng chưa commit.

Giải pháp là xây dựng fixture đã commit trước khi khởi động tác vụ, dùng giao thức đồng bộ hóa có deadline, rồi cleanup dữ liệu đã commit. Không bật transaction cho test chỉ để tránh phải quản lý các thread.

### 11.2. Timeout chạy test ở thread khác có thể phá giả định rollback

Một bẫy đặc biệt: `assertTimeoutPreemptively(...)` của JUnit Jupiter chạy đoạn code được kiểm tra trong **thread riêng**. Transaction mà Spring TestContext đã gắn vào thread method test **không tự xuất hiện ở thread riêng này**. Do đó, thao tác service/repository trong callback có thể commit ngoài test transaction, dù method test được annotate `@Transactional`.

Ví dụ **tránh** khi callback ghi database:

~~~java
@Test
@Transactional
void riskyTimeoutExample() {
    assertTimeoutPreemptively(
            Duration.ofSeconds(2),
            () -> reservationService.create("RES-TIMEOUT"));
}
~~~

Tương tự, cấu hình `@Timeout` thực thi riêng thread (ví dụ `threadMode = SEPARATE_THREAD`) cần được đánh giá cẩn thận. Với thao tác DB trong test-managed transaction, ưu tiên timeout không chuyển execution sang thread khác khi thích hợp, và timeout ở driver/client/DB thực cho I/O. Nếu bắt buộc test concurrent behavior, chủ động thiết kế transaction riêng cho mỗi worker thay vì dựa vào rollback của thread test.

## 12. Negative test: lỗi SQL, rollback-only và transaction đã hỏng

Một integration test kiểm FK/unique thường viết:

~~~java
@Test
void duplicateCodeFails() {
    repository.saveAndFlush(
            new ReservationEntity("RES-DUP"));

    assertThatThrownBy(() ->
            repository.saveAndFlush(
                new ReservationEntity("RES-DUP")))
            .isInstanceOf(DataIntegrityViolationException.class);
}
~~~

Trong PostgreSQL, sau một statement gây vi phạm constraint, transaction hiện tại thường ở trạng thái lỗi cho đến rollback. Không nên tiếp tục query trong **chính transaction** để khẳng định “row cũ vẫn tồn tại”:

~~~java
// Dễ dẫn tới lỗi transaction aborted trên PostgreSQL:
assertThat(repository.count()).isEqualTo(1);
~~~

Thay vào đó, đưa các negative test vào transaction riêng, để transaction lỗi rollback, rồi dùng một transaction/connection sạch đọc lại trạng thái. Nếu cần kiểm service đã tự rollback khi exception, test qua API/service transaction độc lập và assert sau khi request kết thúc.

Một nhầm lẫn khác: service có thể đánh dấu transaction **rollback-only** sau khi bắt exception, khiến method test không thấy exception ban đầu nhưng nhận `UnexpectedRollbackException` khi cố commit. Hãy kiểm các đường propagate exception và hành vi rollback theo contract; không “nuốt” exception chỉ để làm test xanh.

**Với FK và unique:** kiểm constraint ở database thật bằng JDBC/repository, đồng thời kiểm API trả lỗi nghiệp vụ phù hợp (ví dụ `409 Conflict`) và không phát success event. Chỉ thấy một exception ở repository chưa chứng minh mapping HTTP lỗi đúng.

## 13. Định nghĩa isolation và concurrency ở đúng tầng

Transaction rollback của test khác với isolation trong database.

Các mức isolation phổ biến theo SQL (cách thực thi khác theo DB):

| Isolation | Ý nghĩa khái quát | Rủi ro cần test |
| --- | --- | --- |
| `READ_UNCOMMITTED` | Cho phép mức cô lập thấp theo DB | Dirty read nếu DB thực sự hỗ trợ |
| `READ_COMMITTED` | Không đọc dữ liệu chưa commit | Non-repeatable read, phantom, lost update có thể xảy ra tùy giao thức |
| `REPEATABLE_READ` | Các lần đọc lặp trong transaction thường ổn định hơn | Write conflict, serialization anomaly tùy DB |
| `SERIALIZABLE` | Kết quả tương đương một thứ tự tuần tự được DB bảo đảm | Serialization failure cần retry |

Đừng cố xác minh tính đồng thời bằng hai repository call liên tiếp trong **một** test-managed transaction: chúng không mô phỏng hai client độc lập.

Ví dụ nghiệp vụ đặt chỗ còn một ghế:

1. Hai client gửi request đồng thời.
2. Mỗi transaction đọc số ghế còn lại.
3. Cả hai cùng muốn ghi.
4. Database/locking/versioning phải bảo đảm tổng số ghế bán không vượt số ghế có sẵn.

Kiểm thử đúng cần hai transaction/connection khác nhau, fixture có dữ liệu đã commit, cơ chế đồng bộ để ép cạnh tranh và deadline tránh treo CI. Có thể dùng `@Version`/optimistic locking hoặc `SELECT ... FOR UPDATE` theo kiến trúc. Quan sát trạng thái cuối cùng từ connection thứ ba sau khi cả hai kết thúc.

### Rollback không đảm bảo ID/sequence quay lại

PostgreSQL sequence không phải một phần transactional rollback theo nghĩa có thể lấy lại ID đã tiêu thụ. Vì vậy, test không nên assert rằng sau rollback, lần tạo tiếp theo phải có id bằng id cũ hoặc tăng đúng một. Đây là nguyên nhân flaky khi test chạy song song.

## 14. @Sql, fixture và thay đổi ngoài transaction của test

`@Sql` tiện seed và cleanup, nhưng cần biết script chạy trong transaction nào. Ví dụ:

~~~java
@Sql(
    scripts = "/fixtures/reservations-seed.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
@Test
@Transactional
void readsSeed() {
    // Query dữ liệu fixture.
}
~~~

Với cách suy luận transaction mặc định của Spring TestContext, `@Sql` có thể tham gia transaction đang tồn tại nếu thích hợp; nếu cần script chạy trong transaction riêng và commit trước khi test, dùng chế độ isolated theo cấu hình:

~~~java
@Sql(
    scripts = "/fixtures/reservations-seed.sql",
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED
    )
)
@Test
@Transactional
void readsCommittedSeed() {
    // Seed có thể đã commit ở transaction độc lập.
}
~~~

**Cảnh báo thực hành:** Fixture `ISOLATED` có thể tồn tại **sau khi test transaction rollback**, vì script seed đã commit. Phải có cleanup riêng hoặc isolation bằng schema/container. Không chỉ bật `@Sql` rồi mặc định mọi row seed sẽ tự biến mất.

### @DirtiesContext không phải cleanup database

`@DirtiesContext` đánh dấu ApplicationContext không còn tái sử dụng; nó không có nhiệm vụ xóa dữ liệu database, object storage hoặc message broker. Dùng annotation này để chữa dữ liệu bẩn thường khiến test suite chậm hơn nhưng không giải quyết nguyên nhân.

### Chiến lược cô lập dữ liệu

| Chiến lược | Khi phù hợp | Hạn chế |
| --- | --- | --- |
| Transaction test + rollback mặc định | Repository/JPA test đồng bộ, không cần commit | Không phủ side effect/transaction độc lập |
| UUID/test namespace + cleanup ở finally/@AfterEach | HTTP thật, service commit | Phải cleanup đúng FK/outbox/resource |
| Database/schema riêng cho test class/suite | Migration, concurrency, có nhiều bảng liên quan | Chi phí khởi tạo |
| Testcontainers database/broker cô lập | DB dialect và messaging thật trong CI | Chi phí startup/container |
| `@Sql` cleanup trong transaction độc lập | Dữ liệu commit ngoài test transaction | Phải biết thứ tự chạy, FK và propagation |
| Reset fixture bằng migration/truncate có kiểm soát | Nhóm test cô lập trên schema riêng | Không thực hiện trên DB dùng chung |

Không dùng cleanup toàn bộ database trừ khi môi trường database **thực sự chỉ thuộc riêng test**. Ưu tiên xóa theo ID/correlation ID của fixture hoặc tạo schema/container riêng.

## 15. Kiểm thử transaction trong toàn bộ luồng API → service → DB → messaging

Một bộ integration test đầy đủ nên có ít nhất hai nhóm:

### 15.1. Test nhanh cho repository/mapping

- `@DataJpaTest` + PostgreSQL Testcontainers.
- Rollback mặc định cho các test insert/update/query và mapping.
- `flush()`/`clear()` khi muốn kiểm round-trip SQL thay vì persistence context.
- Negative test riêng cho FK/unique/NOT NULL để transaction lỗi được rollback sạch.
- Test có commit thực khi kiểm constraint deferred hoặc transaction lifecycle.

### 15.2. Test theo hành vi request thật

- `@SpringBootTest + @AutoConfigureMockMvc` khi muốn kiểm MVC/service/DB nhưng không cần socket.
- `RANDOM_PORT` + HTTP client thực khi contract có server/container/network behavior.
- Không mở test transaction nếu mục tiêu là quan sát commit của service, event after-commit hoặc failure path ngoài transaction.
- Sau response, query từ transaction/connection mới để xem dữ liệu đã commit.
- Dùng Testcontainers cho database/broker phụ thuộc; nếu có outbox, kiểm cùng transaction với nghiệp vụ.
- Cleanup toàn bộ row, queue/topic namespace, object storage key và side effect test đã tạo.

### Ma trận thiết kế test

| Tình huống | Cách test | Assertion quan trọng |
| --- | --- | --- |
| JPA save được gọi trong test transaction | `@DataJpaTest` rollback | SQL/field đúng sau flush/clear; row mất sau rollback |
| Service REQUIRED tham gia transaction | `@SpringBootTest + @Transactional` đồng bộ | Dữ liệu nhìn thấy trong test, rollback đúng phạm vi |
| Service REQUIRES_NEW commit riêng | Test với Spring bean proxy, transaction riêng | Row độc lập còn sau rollback ngoài; cleanup |
| POST qua RANDOM_PORT | HTTP thật, không dựa vào rollback test | Row commit và được cleanup bằng fixture |
| `AFTER_COMMIT` listener | `TestTransaction` commit hoặc request commit | Event chỉ phát sau commit, đúng payload |
| Request trả lỗi sau ghi DB | API/service transaction thực | Không có row/outbox thành công sau rollback |
| Message broker mất kết nối | Service + broker/container lỗi có kiểm soát | Retry/outbox đúng hợp đồng; DB không bị suy diễn là tự rollback |
| Hai request cạnh tranh | Hai transaction độc lập | Không overbooking, status/error và cuối cùng DB nhất quán |
| Test dùng preemptive timeout | Test cụ thể về thread-bound context | Không âm thầm commit dữ liệu qua thread khác |

## 16. Những dấu hiệu test đang cho kết quả sai

### Dấu hiệu 1: Test xanh nhưng production mất event

**Nguyên nhân có thể:** test chạy trong transaction rollback mặc định, nên listener `AFTER_COMMIT` không chạy. Test chỉ assert row thấy được ngay trong transaction.

**Cách sửa:** thêm integration test có commit thật và broker/outbox test cô lập; assert event sau commit qua consumer hoặc outbox.

### Dấu hiệu 2: Test khác fail vì mã đặt chỗ đã tồn tại

**Nguyên nhân có thể:** service `REQUIRES_NEW`, request HTTP thật hoặc script `@Sql(ISOLATED)` đã commit, trong khi người viết tưởng test rollback mọi thứ.

**Cách sửa:** dùng mã/ID duy nhất, xác định transaction boundary, cleanup trong transaction riêng hoặc database/schema cô lập.

### Dấu hiệu 3: MockMvc pass, RANDOM_PORT fail

**Nguyên nhân có thể:** controller synchronous trong MockMvc tham gia transaction của test, trong khi server HTTP chạy thread/transaction khác; code phụ thuộc lazy loading, uncommitted seed hoặc commit event.

**Cách sửa:** tạo fixture đã commit khi request phải đọc, kiểm transaction service thật và mapping DTO ngoài persistence context; bổ sung test RANDOM_PORT.

### Dấu hiệu 4: Sau assert unique violation, mọi truy vấn đều lỗi

**Nguyên nhân có thể:** PostgreSQL transaction bị đánh dấu aborted sau constraint violation.

**Cách sửa:** rollback transaction lỗi trước khi query; chia negative test riêng, dùng transaction mới để kiểm state cuối.

### Dấu hiệu 5: Lúc chạy một mình pass, chạy song song fail

**Nguyên nhân có thể:** nhiều test cùng dùng mã cố định, topic chung, row fixture chung, hoặc dựa vào thứ tự ID/sequence.

**Cách sửa:** namespace theo test, fixture độc lập, container/schema phù hợp, polling có deadline và cleanup chính xác.

## 17. Bài thực hành

**Bối cảnh:** Ứng dụng đặt chỗ có endpoint `POST /api/reservations`; service ghi bảng `test_reservations` rồi phát `ReservationCreated` bằng listener sau commit hoặc transactional outbox. Database là PostgreSQL, môi trường test dùng Testcontainers.

Hãy triển khai:

1. Viết `ReservationRepository` và migration chứa unique constraint trên `reservation_code`.
2. Dùng `@DataJpaTest` để lưu một reservation, `flush()`/`clear()`, assert query JDBC thấy row trong transaction; dùng `@AfterTransaction` chứng minh rollback mặc định.
3. Viết test service `REQUIRED` gọi từ method test `@Transactional`; xác minh vì sao row bị rollback khi test kết thúc.
4. Viết test service `REQUIRES_NEW` qua Spring proxy; quan sát row độc lập đã commit, rồi cleanup bằng transaction riêng.
5. Viết test HTTP qua `RANDOM_PORT`; assert `201` và DB có row **sau request**, dọn row bằng ID/unique code của fixture.
6. Viết test event `AFTER_COMMIT`/outbox bằng commit thật; assert không phát event thành công khi transaction rollback.
7. Viết test negative unique conflict: kiểm transaction thất bại không để row/outbox thành công, không query tiếp trong transaction PostgreSQL đã lỗi.
8. Chạy lặp hoặc chạy song song với namespace riêng; không dựa vào ID liên tiếp hoặc dữ liệu từ test khác.

**Tiêu chí hoàn thành:** Bạn giải thích và chứng minh được bằng assertion sự khác biệt giữa **SQL đã flush**, **transaction test đã rollback** và **transaction ứng dụng đã commit**. Mọi dữ liệu/sự kiện đã commit phục vụ test đều được dọn đúng cách; bộ test không phụ thuộc thứ tự thực thi.

## 18. Checklist trước khi review

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Có xác định test-managed transaction đang hoạt động? | Annotation + Spring TestContext/transaction manager đúng, hoặc `TestTransaction.isActive()` |
| Có biết test default rollback hay commit? | `@Rollback`/`@Commit`/cấu hình test rõ ràng |
| Đã phân biệt flush và commit? | Assert SQL trong transaction và kiểm state sau commit/rollback |
| Test dùng MockMvc hay HTTP thật? | Mô tả thread/transaction boundary, cleanup phù hợp |
| Service propagation có thể tạo transaction độc lập? | Test `REQUIRES_NEW` và proxy invocation |
| Có async/thread pool? | Fixture đã commit, chờ có deadline, không dựa vào rollback test |
| Có listener AFTER_COMMIT/outbox? | Test có commit thật và kiểm side effect |
| Có negative SQL test trên PostgreSQL? | Transaction lỗi rollback trước khi đọc state mới |
| Có cleanup dữ liệu đã commit? | ID/namespace riêng, SQL/service cleanup, bảo toàn FK |
| Có dùng `@Sql` isolated hoặc setup ngoài transaction? | Biết phạm vi commit của fixture và cleanup |
| Có tránh preemptive timeout làm mất thread-bound transaction? | Chọn timeout/transaction boundary có chủ đích |
| Có dùng DB/broker tương đương production? | Testcontainers hoặc dependency test cô lập |
| Có tránh assertion ID liên tiếp và dữ liệu dùng chung? | UUID fixture, chạy được độc lập/song song |

**Ghi nhớ:** `@Transactional` ở method test là công cụ **quản lý transaction của test theo một phạm vi xác định**, không phải lời hứa rằng mọi thay đổi của ứng dụng sẽ được rollback. Hãy xác định **thread, transaction manager, propagation, thời điểm commit và tài nguyên chịu tác động**, rồi kiểm chứng ở ranh giới phù hợp: repository/JPA, HTTP thực, database sau commit, outbox và broker.
