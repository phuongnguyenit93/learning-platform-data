# Ranh giới transaction giữa test và thành phần ứng dụng

## 1. Bài toán: test xanh nhưng giao dịch thực tế chưa được kiểm chứng

Giả sử ứng dụng Spring Boot tiếp nhận `POST /api/enrollments` để ghi danh học viên vào khóa học. Theo hợp đồng nghiệp vụ, hệ thống phải ghi **một enrollment** và **một outbox event `EnrollmentCreated` trong cùng transaction PostgreSQL**. Nếu ghi event thất bại, enrollment cũng phải rollback; nếu tạo thành công và HTTP trả `201 Created`, dữ liệu phải được commit để các transaction khác nhìn thấy.

Một integration test có thể viết:

```java
@SpringBootTest
@AutoConfigureMockMvc
@Transactional
class EnrollmentApiIT {
    @Autowired MockMvc mvc;
    @Autowired EnrollmentRepository repository;

    @Test
    void createsEnrollment() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(validJson))
            .andExpect(status().isCreated());

        assertThat(repository.findByLearnerIdAndCourseId(
            learnerId, courseId)).isPresent();
    }
}
```

**Vấn đề:** khi `MockMvc` xử lý request đồng bộ trên cùng thread, một service dùng `@Transactional(propagation = REQUIRED)` có thể **tham gia transaction do test mở**, thay vì tự tạo transaction ứng dụng. Repository nhìn thấy dữ liệu chưa commit, assertion pass, nhưng Spring TestContext **rollback transaction của test sau method**. Nếu production bị thiếu transaction boundary cần thiết, kiểu test này có thể cho kết quả “xanh giả”.

Ngược lại, khi test gửi HTTP tới server trên cổng thật, request thường chạy ở thread khác; transaction của test không được tự mang sang server, và rollback test có thể **không xóa** dữ liệu đã commit bởi request. Cùng một annotation `@Transactional` nhưng kết quả isolation khác, tùy đường thực thi.

Đó là chủ đề của bài học **“Ranh giới transaction giữa test và thành phần ứng dụng”** trong chương **Giao dịch** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Phạm vi module là kiểm thử tích hợp tương tác thật giữa API, service, database, messaging và phụ thuộc ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để chạy ổn định trong CI.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **test-managed transaction**, **Spring application-managed transaction** và **database transaction**.
2. Giải thích vì sao `@Transactional` trên test, trên service và trên repository có phạm vi khác nhau.
3. Dự đoán cách transaction hoạt động khi dùng `MockMvc` cùng thread hoặc HTTP server `RANDOM_PORT` khác thread.
4. Dùng `@Rollback`, `@Commit`, `@BeforeTransaction`, `@AfterTransaction` và `TestTransaction` có chủ đích.
5. Kiểm chứng commit/rollback thật bằng Spring TestContext, PostgreSQL Testcontainers và một oracle ngoài transaction đang kiểm tra.
6. Phân tích propagation `REQUIRED`, `REQUIRES_NEW`, `NESTED`, `NOT_SUPPORTED` và self-invocation.
7. Xác định những tác dụng phụ **không** được rollback tự động: cache, Kafka, HTTP và các tác vụ bất đồng bộ.
8. Thiết kế fixture, cleanup, concurrency và báo cáo CI để tránh test phụ thuộc thứ tự.

## 2. Ba lớp quản lý transaction cần tách bạch

Trong dự án Spring, cùng một thao tác CRUD có thể chịu tác động của ba cơ chế:

| Cơ chế | Ai khởi tạo/quản lý? | Mục tiêu | Ví dụ |
| --- | --- | --- | --- |
| **Test-managed transaction** | Spring TestContext, thường qua `TransactionalTestExecutionListener` | Cô lập dữ liệu test, rollback sau test method | `@Transactional` trên `@DataJpaTest` hoặc một lớp test |
| **Application-managed transaction** | Spring transaction infrastructure/proxy quanh bean ứng dụng | Bảo đảm nguyên tử nghiệp vụ | `@Transactional` trên `EnrollmentService.enroll` |
| **Resource-local/database transaction** | PostgreSQL/JDBC connection hoặc JPA provider | Thực thi SQL với commit, rollback và isolation | `BEGIN … INSERT … COMMIT` |

Tên gọi “application-managed” ở đây chỉ transaction do **các thành phần ứng dụng Spring** quản lý, không hàm ý phải tự gọi `EntityManager.getTransaction()`. Trong ứng dụng Spring thường dùng `PlatformTransactionManager` và `@Transactional` để điều phối database transaction.

### Sơ đồ hai ranh giới có thể trùng hoặc khác

```mermaid
flowchart TD
    JT["JUnit test method"] --> TM{"Test có @Transactional?"}
    TM -->|Có| TT["Spring TestContext mở test transaction"]
    TM -->|Không| NTT["Không có test transaction mặc định"]
    TT --> MVC["MockMvc cùng thread"]
    NTT --> MVC
    MVC --> S["@Transactional service proxy"]
    S --> P{"Propagation?"}
    P -->|REQUIRED và đã có tx| JOIN["Join transaction hiện tại"]
    P -->|REQUIRED và chưa có tx| NEW["Service mở transaction mới"]
    P -->|REQUIRES_NEW| INDEP["Suspend tx cũ, bắt đầu tx mới"]
    JOIN --> PG[("PostgreSQL")]
    NEW --> PG
    INDEP --> PG
    TT -. "Sau test: rollback mặc định" .-> PG
    NEW -. "Sau service: commit/rollback" .-> PG
    INDEP -. "Sau service: commit/rollback riêng" .-> PG
```

**Điểm mấu chốt:** nếu test transaction đã tồn tại trên thread và service dùng `REQUIRED`, việc service trả về **không đồng nghĩa đã commit transaction**. Service chỉ kết thúc scope của nó, còn transaction thực sự vẫn do test sở hữu và có thể rollback khi JUnit method hoàn tất.

### Transaction gắn với gì?

Trong Spring MVC/JDBC/JPA kiểu imperative thông thường, Spring transaction context được liên kết với **thread thực thi** qua `TransactionSynchronizationManager`. Nó không tự truyền qua HTTP request mới, thread pool, Kafka listener hay task bất đồng bộ. Trong ứng dụng reactive, mô hình transaction có thể dùng Reactor context thay vì thread-bound context; bài này tập trung vào Spring MVC và JDBC/JPA imperative.

## 3. Test-managed transaction của Spring TestContext hoạt động thế nào?

Khi test có `@Transactional` và Spring TestContext tìm thấy transaction manager phù hợp, `TransactionalTestExecutionListener` có thể mở transaction **trước test method**. Mặc định, transaction đó được **rollback sau test method**.

```java
@DataJpaTest
class EnrollmentRepositoryIT {
    @Autowired EnrollmentRepository repository;

    @Test
    void savesEntity() {
        repository.saveAndFlush(entity);
        // Method kết thúc: test-managed transaction rollback mặc định.
    }
}
```

`@DataJpaTest` của Spring Boot thường được cấu hình transactional và rollback theo mặc định. Điều này rất hợp lý cho **repository mapping, query, constraint và CRUD trong transaction**. Nó không tự kiểm tra rằng một lời gọi HTTP đã commit theo hợp đồng nghiệp vụ.

### 3.1. `@Rollback` và `@Commit`

```java
@Transactional
@Rollback
@Test
void rollsBackTestChanges() {
    // Rollback sau method; đây thường là mặc định.
}

@Transactional
@Commit
@Test
void commitsTestChangesOnPurpose() {
    // Commit sau method, để lại dữ liệu nếu không cleanup.
}
```

`@Commit` tương đương ý nghĩa `@Rollback(false)` cho test-managed transaction. Chỉ chọn commit khi bài test thực sự cần; **commit fixture vào một DB dùng chung rồi không dọn có thể gây nhiễm suite**.

### 3.2. Không phải mọi attribute của `@Transactional` trên test đều được xử lý như trên service

Spring TestContext hỗ trợ dùng `@Transactional` để chọn transaction manager và chế độ transactional của test; `Propagation.NOT_SUPPORTED` hoặc `NEVER` thường cho phép test chạy **không có test-managed transaction**. Các attribute như timeout, isolation, read-only, rollback rules của annotation **không nên mặc định được Spring TestContext áp dụng giống interceptor trên application bean**. Test-managed rollback/commit được quyết định bằng cơ chế dành cho test như `@Rollback`, `@Commit` hoặc `TestTransaction`.

Nếu cần kiểm chứng isolation/timeout/rollback rule của **service**, hãy tạo tình huống thông qua Spring-managed bean với transaction thực, thay vì chỉ gắn các attribute đó lên lớp test rồi suy luận.

### 3.3. Test-managed transaction không bao trùm mọi thao tác

- SQL dùng Spring-managed `DataSource`/JPA và cùng thread có thể tham gia transaction test.
- Code tự tạo `DriverManager.getConnection(...)` ngoài Spring manager có thể mở transaction riêng.
- Task thực thi trên thread khác không tự tham gia.
- Kafka broker, Redis cache, HTTP server bên ngoài không rollback cùng JDBC transaction chỉ vì test kết thúc.
- Dữ liệu từ một transaction `REQUIRES_NEW` đã commit có thể **còn lại sau rollback của test**.

## 4. JUnit lifecycle và callback nằm trong hay ngoài transaction?

Khi `TransactionalTestExecutionListener` quản lý transaction, các callback thông thường như JUnit `@BeforeEach` và `@AfterEach` thường chạy **bên trong test-managed transaction**; còn `@BeforeAll` và `@AfterAll` ở cấp lớp không chạy bên trong transaction riêng của từng test method.

Spring cung cấp thêm:

- `@BeforeTransaction`: chạy trước khi test-managed transaction bắt đầu.
- `@AfterTransaction`: chạy sau khi test-managed transaction kết thúc.

Các callback này hữu ích để so sánh **database trước và sau rollback/commit** mà không bị chính transaction test che mất.

```mermaid
sequenceDiagram
    participant J as JUnit Jupiter
    participant T as Spring TestContext
    participant DB as PostgreSQL
    J->>T: Chuẩn bị test
    T->>DB: @BeforeTransaction (ngoài test tx)
    T->>DB: BEGIN test-managed tx
    J->>DB: @BeforeEach (trong test tx)
    J->>DB: @Test (trong test tx)
    J->>DB: @AfterEach (trong test tx)
    T->>DB: ROLLBACK mặc định / COMMIT nếu được yêu cầu
    T->>DB: @AfterTransaction (ngoài test tx)
    J->>J: Hoàn tất test
```

Đây là luồng khái niệm trong cấu hình JUnit/Spring thông thường. `@BeforeTransaction`/`@AfterTransaction` chỉ có ý nghĩa khi Spring TestContext thực sự quản lý một test transaction; chúng không phải callback “trước/sau mọi database operation”.

### Ví dụ quan sát rollback

```java
@SpringBootTest
@Transactional
class TransactionLifecycleIT {
    @Autowired JdbcTemplate jdbc;
    private UUID enrollmentId;

    @BeforeTransaction
    void beforeTransaction() {
        enrollmentId = UUID.randomUUID();
        assertThat(countEnrollment(enrollmentId)).isZero();
    }

    @Test
    void insertIsVisibleInsideTestTransaction() {
        // Giả định có learner và course hợp lệ được chuẩn bị sẵn.
        jdbc.update(
            """
            INSERT INTO enrollments
                (id, learner_id, course_id, status)
            VALUES (?, ?, ?, 'ACTIVE')
            """,
            enrollmentId, learnerId, courseId
        );
        assertThat(countEnrollment(enrollmentId)).isEqualTo(1);
    }

    @AfterTransaction
    void afterRollback() {
        // Query ngoài test tx: mặc định test transaction đã rollback.
        assertThat(countEnrollment(enrollmentId)).isZero();
    }

    private int countEnrollment(UUID id) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM enrollments WHERE id = ?",
            Integer.class, id
        );
    }
}
```

Mã minh họa giả định lớp có `learnerId`, `courseId` trỏ đến parent rows **đã commit** và schema tương ứng; cần import phù hợp. Trong project thật, hãy chuẩn bị tiền điều kiện độc lập bên ngoài test transaction ở setup thích hợp, hoặc dùng một DB test riêng. Ý nghĩa chính là **assert trong transaction và assert sau rollback là hai phép quan sát khác nhau**.

## 5. Application-managed transaction và Spring AOP proxy

Trong ứng dụng Spring, `@Transactional` thường được thực thi nhờ transaction interceptor khi lời gọi **đi qua Spring-managed proxy**.

```java
@Service
class EnrollmentService {
    private final EnrollmentRepository repository;
    private final OutboxWriter outboxWriter;

    EnrollmentService(EnrollmentRepository repository,
                      OutboxWriter outboxWriter) {
        this.repository = repository;
        this.outboxWriter = outboxWriter;
    }

    @Transactional
    public UUID enroll(EnrollCommand command) {
        Enrollment saved = repository.create(command);
        outboxWriter.insertEnrollmentCreated(saved);
        return saved.id();
    }
}
```

Các type `EnrollmentRepository`, `OutboxWriter`, `EnrollCommand` và `Enrollment` chỉ minh họa kiến trúc nghiệp vụ. Test ứng dụng cần gọi bean service **do Spring inject**, không tự `new EnrollmentService(...)` rồi mặc định transaction interceptor đang chạy.

### Self-invocation không đi qua proxy thông thường

```java
@Service
class EnrollmentService {
    public UUID process(EnrollCommand command) {
        return saveWithOutbox(command); // this.saveWithOutbox(...)
    }

    @Transactional
    public UUID saveWithOutbox(EnrollCommand command) {
        // SQL enrollment + outbox
    }
}
```

Trong chế độ Spring AOP proxy thường dùng, lời gọi nội bộ trên cùng instance **không đi qua proxy**, nên `@Transactional` trên `saveWithOutbox` không tự tạo giao dịch như mong đợi. Một test tự mở `@Transactional` bao bên ngoài rồi gọi `process` có thể làm cả SQL vẫn nằm trong transaction test, che lỗi thiếu transaction ở application.

**Phép thử đúng:** kích hoạt entry point production thực tế qua controller/service bean khi **không có test-managed transaction**, rồi thử happy path, failure/rollback và quan sát DB sau request. Nếu cần điều phối nhiều service, cân nhắc đặt transaction boundary ở bean được gọi qua proxy từ bên ngoài, thay vì dựa vào self-invocation.

## 6. Propagation: mỗi lời gọi tham gia transaction nào?

Propagation định nghĩa cách method có `@Transactional` hành xử khi đã có transaction ở thread hiện tại.

| Propagation | Khi có transaction sẵn | Khi chưa có transaction | Điều dễ làm integration test sai |
| --- | --- | --- | --- |
| `REQUIRED` (mặc định) | Tham gia transaction hiện tại | Tạo transaction mới | Service join transaction test, không tự commit |
| `REQUIRES_NEW` | Tạm ngưng transaction hiện tại, mở transaction mới | Tạo transaction mới | Transaction con commit dù test transaction cuối cùng rollback |
| `SUPPORTS` | Tham gia transaction hiện tại | Chạy không transaction | Test có transaction làm code “trông như luôn transactional” |
| `MANDATORY` | Tham gia transaction hiện tại | Báo lỗi nếu không có | Test có transaction che lỗi entry point thiếu tx |
| `NOT_SUPPORTED` | Tạm ngưng transaction hiện tại | Chạy không transaction | Một số SQL chạy ngoài rollback của test |
| `NEVER` | Báo lỗi nếu đã có transaction | Chạy không transaction | Test `@Transactional` tạo điều kiện khác production |
| `NESTED` | Có thể tạo savepoint trong transaction hiện tại, nếu transaction manager/resource hỗ trợ | Thường tương tự REQUIRED | Không phải transaction commit độc lập như `REQUIRES_NEW` |

**Hai lưu ý chính xác:** `NESTED` phụ thuộc hỗ trợ của transaction manager và underlying resource; không mặc định mọi `JpaTransactionManager`/provider đều cho phép savepoint như JDBC thuần. `REQUIRES_NEW` cần tài nguyên kết nối riêng trong nhiều cấu hình và có thể làm cạn pool khi nhiều request đồng thời đang giữ transaction ngoài.

### Ví dụ: test rollback nhưng audit row vẫn còn

```java
@Service
class AuditWriter {
    private final JdbcTemplate jdbc;

    AuditWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAttempt(UUID attemptId) {
        jdbc.update(
            "INSERT INTO audit_attempts(id) VALUES (?)", attemptId);
    }
}
```

Giả sử lớp test có `@Transactional` và gọi `auditWriter.recordAttempt(id)` qua Spring bean:

```text
Test transaction T (chưa commit)
    ↓
AuditWriter.recordAttempt (REQUIRES_NEW)
    → suspend T
    → BEGIN transaction N
    → INSERT audit_attempts
    → COMMIT N
    → resume T
    ↓
Test kết thúc: ROLLBACK T
    ↓
audit_attempts của N vẫn còn
```

Đây có thể là hành vi đúng khi **audit phải tồn tại dù business transaction thất bại**. Nhưng nếu test tưởng mọi fixture sẽ tự rollback, nó gây nhiễm database cho bài khác. Hãy tạo attempt ID riêng, kiểm tra và cleanup ở transaction độc lập nếu cần.

### Lỗi rollback-only không luôn xuất hiện tại method gây lỗi

Khi một inner method tham gia transaction `REQUIRED` và đánh dấu transaction rollback-only (chẳng hạn sau một unchecked exception), outer method có thể bắt exception rồi cố trả thành công. Khi outer boundary cố commit, Spring có thể ném `UnexpectedRollbackException` vì transaction đã bị đánh dấu rollback-only.

**Đừng “sửa” bằng cách bỏ assertion lỗi.** Hãy xác định ai sở hữu transaction, exception nào bị bắt, và hợp đồng có cho phép tiếp tục sau failure hay không.

## 7. MockMvc: cùng thread khiến transaction của test đi vào ứng dụng

`MockMvc` được thiết kế để kiểm tra Spring MVC trong tiến trình, không mở HTTP socket. Với xử lý controller **đồng bộ thông thường**, request được xử lý trong thread của bài test.

```mermaid
sequenceDiagram
    participant J as JUnit @Transactional test
    participant M as MockMvc/Controller
    participant S as EnrollmentService @Transactional(REQUIRED)
    participant DB as PostgreSQL
    J->>DB: BEGIN T_test
    J->>M: perform(POST /api/enrollments)
    M->>S: enroll(command)
    Note over S: Join T_test đang gắn thread
    S->>DB: INSERT enrollment/outbox vào T_test
    DB-->>S: SQL thành công, chưa commit
    S-->>M: Kết quả
    M-->>J: HTTP 201
    J->>DB: SELECT thấy row trong T_test
    DB-->>J: Row tồn tại (uncommitted)
    J->>DB: ROLLBACK T_test sau method
    Note over DB: Row biến mất
```

### Ví dụ “xanh giả” điển hình

```java
@SpringBootTest
@AutoConfigureMockMvc
@Transactional
class MisleadingEnrollmentIT {

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    @Test
    void reportsCreatedButNeverTestsCommit() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(validBody))
            .andExpect(status().isCreated());

        Integer rows = jdbc.queryForObject(
            "SELECT COUNT(*) FROM enrollments WHERE id = ?",
            Integer.class, expectedId
        );
        assertThat(rows).isEqualTo(1);
    }
}
```

Lớp này là **anti-pattern minh họa**, không phải test được khuyến nghị. `JdbcTemplate` cũng tham gia transaction gắn với thread khi dùng datasource/transaction manager phù hợp, nên việc đọc thấy row **chưa chứng minh commit**. Đôi khi test còn vô tình giúp code thiếu transaction ở service trông như có transaction.

### Ngoại lệ cần biết

- Controller async, `Callable`, `DeferredResult`, task executor hoặc mã tự mở thread có thể khiến công việc được thực hiện **ngoài thread/transaction test**; phải xét đúng luồng thực.
- Service có `REQUIRES_NEW` có thể commit riêng ngay cả trong test `@Transactional`.
- Code sử dụng datasource khác hoặc tự tạo connection độc lập có thể nằm ngoài transaction test.
- Một request dùng `MockMvc` cũng không tự kiểm thử TCP, TLS, reverse proxy hoặc gateway.

**Quy tắc thực hành:** khi kiểm chứng **commit/rollback của use case qua HTTP**, ưu tiên không đặt `@Transactional` trên lớp/method API integration test. Dùng database test cô lập và cleanup được quản lý.

## 8. HTTP server thật: ranh giới request thường ở thread khác

Với Spring Boot:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class EnrollmentHttpIT {
    @Autowired TestRestTemplate client;
    // Gửi HTTP vào server tại cổng ngẫu nhiên.
}
```

Request được xử lý bởi embedded server (thường trên thread khác với test method). **Transaction của JUnit test không tự truyền qua HTTP**, cho dù lớp test cũng được gắn `@Transactional`.

```mermaid
sequenceDiagram
    participant Test as Test thread
    participant Server as HTTP server thread
    participant Service as Service proxy
    participant PG as PostgreSQL
    Test->>PG: BEGIN T_test (nếu @Transactional)
    Test->>Server: HTTP POST thật
    Server->>Service: enroll(command)
    Service->>PG: BEGIN T_app → INSERT
    PG-->>Service: COMMIT T_app
    Service-->>Server: thành công
    Server-->>Test: HTTP 201
    Test->>PG: Query thấy dữ liệu đã commit
    Test->>PG: ROLLBACK T_test
    Note over PG: T_app vẫn đã commit
```

### Hệ quả cho fixture

Nếu test tạo learner/course trong transaction test **chưa commit**, server thread có thể **không nhìn thấy** fixture đó ở isolation thông thường. Request trả `404` hoặc lỗi foreign key, dù query từ thread test lại thấy learner/course.

**Cách làm đúng:** seed fixture ở transaction độc lập và commit trước HTTP request; sau response, query trạng thái đã commit, cleanup theo ID. Nếu test cần kiểm tra giao thức HTTP thực, embedded server là lựa chọn phù hợp; nếu chỉ cần MVC binding và service-to-DB, `MockMvc` không có test-managed transaction thường nhanh hơn.

### Không dùng @Transactional trên HTTP test như cơ chế cleanup

Rollback cuối test không tự xóa những gì server thread đã commit. Dùng database/schema/container test riêng, ID riêng và cleanup chắc chắn. Không xóa toàn bộ bảng trong một database được dùng bởi nhiều test chạy song song.

## 9. Schema và ứng dụng minh họa: enrollment + outbox atomic

Các ví dụ tiếp theo giả định một nền tảng học tập có:

- Endpoint `POST /api/enrollments` nhận `learnerId`, `courseId`, `requestId` và trả `201`/`409` theo contract.
- `EnrollmentService` là bean Spring, transaction boundary đặt ở public method được gọi qua proxy.
- `EnrollmentRepository` ghi enrollment và `OutboxWriter` ghi event trong **cùng PostgreSQL datasource và transaction manager**.
- Flyway/Liquibase quản lý schema tương đương production; Hibernate không âm thầm tạo schema khác cho test.
- Một publisher có thể gửi outbox tới Kafka sau commit, nhưng ở bài test database transaction publisher được điều phối để không xóa event trước assertion.

### 9.1. Hình dạng schema minh họa

```sql
CREATE TABLE learners (
    id UUID PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);

CREATE TABLE courses (
    id UUID PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL
);

CREATE TABLE enrollments (
    id UUID PRIMARY KEY,
    learner_id UUID NOT NULL REFERENCES learners(id),
    course_id UUID NOT NULL REFERENCES courses(id),
    status TEXT NOT NULL,
    request_id UUID NOT NULL UNIQUE,
    CONSTRAINT uq_enrollment_pair
        UNIQUE (learner_id, course_id)
);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    request_id UUID NOT NULL,
    aggregate_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL
);
```

Đây là SQL để minh họa hợp đồng, **không phải chỉ thị tạo migration khác nguồn production**. Test thực nên chạy Flyway/Liquibase migrations của ứng dụng trên PostgreSQL container, sau đó mới tạo dữ liệu fixture.

### 9.2. Một transaction ở service có dạng

```java
@Service
class EnrollmentService {
    private final JdbcTemplate jdbc;
    private final OutboxWriter outbox;

    EnrollmentService(JdbcTemplate jdbc, OutboxWriter outbox) {
        this.jdbc = jdbc;
        this.outbox = outbox;
    }

    @Transactional
    public UUID enroll(EnrollCommand command) {
        UUID enrollmentId = UUID.randomUUID();

        jdbc.update(
            """
            INSERT INTO enrollments(
                id, learner_id, course_id, status, request_id
            ) VALUES (?, ?, ?, 'ACTIVE', ?)
            """,
            enrollmentId,
            command.learnerId(),
            command.courseId(),
            command.requestId()
        );

        outbox.appendCreated(
            command.requestId(), enrollmentId,
            command.learnerId(), command.courseId()
        );

        return enrollmentId;
    }
}
```

`EnrollCommand`, `OutboxWriter` và controller là type của ứng dụng giả định. Điều kiện trọng yếu là **outbox writer dùng cùng datasource/transaction manager với service** và không tự chuyển thành `REQUIRES_NEW` nếu yêu cầu atomic. Nếu outbox gọi một transaction manager khác hoặc gửi Kafka/HTTP trực tiếp, tính nguyên tử của một database transaction không được tự bảo đảm.

## 10. Dựng PostgreSQL Testcontainers cho transaction integration test

Dùng PostgreSQL container giúp kiểm chứng behavior thực của `COMMIT`, `ROLLBACK`, unique/FK constraint, isolation và SQL dialect. Không dùng H2 rồi suy luận PostgreSQL chắc chắn giống hệt.

```java
import org.junit.jupiter.api.Tag;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Tag("integration")
@Tag("database")
@Testcontainers
@SpringBootTest
@ActiveProfiles("test")
@AutoConfigureMockMvc
class EnrollmentTransactionIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    // @Autowired MockMvc, JdbcTemplate và các test methods phía dưới.
    // Cố ý KHÔNG có @Transactional trên lớp test này.
}
```

Khai báo cần các dependency JUnit Jupiter, Spring Boot Test, PostgreSQL JDBC driver, Testcontainers JUnit Jupiter/PostgreSQL, Docker/runtime tương thích và migration tool nếu ứng dụng có. Image version là minh họa cần pin theo quy tắc dự án.

Với Spring Boot hỗ trợ `@ServiceConnection` (ví dụ Boot 3.1+ cùng `spring-boot-testcontainers` và các dependency thích hợp), có thể dùng service connection thay `@DynamicPropertySource`. Không thêm hai cơ chế cung cấp datasource mâu thuẫn trong cùng test.

### 10.1. Chứng minh đúng database và đúng schema

```java
String name = jdbc.execute(
    (ConnectionCallback<String>) connection ->
        connection.getMetaData().getDatabaseProductName()
);
assertThat(name).isEqualTo("PostgreSQL");
```

Đoạn trên cần `JdbcTemplate`, `ConnectionCallback` và import AssertJ. Nó xác minh **engine**, nhưng chưa chứng minh migration đúng. Với contract transaction, còn cần thử hành vi DB như foreign key, unique constraint và state sau commit/rollback. Nên giữ startup/migration logs khi CI lỗi.

### 10.2. Container lifecycle phải tương thích Spring context cache

`@Container static` thường được Testcontainers extension quản lý theo class, còn Spring TestContext có thể cache `ApplicationContext` giữa class. Nếu class A đã dừng container A nhưng class B dùng lại context giữ datasource của A, test có thể `connection refused`. Cần chọn một chiến lược rõ: container sống đủ lâu cho context dùng chung hoặc context riêng cho container mới. `@DirtiesContext` chỉ dùng khi thật sự cần; nó không tự xóa các side effect bên ngoài Spring context.

## 11. Test đúng: HTTP success và dữ liệu đã commit

Ta thiết kế test **không dùng test-managed transaction**, tạo fixture đã commit bằng `JdbcTemplate`, kích hoạt HTTP qua `MockMvc` rồi query PostgreSQL qua đường đọc độc lập.

### 11.1. Setup fixture bằng các UUID riêng

```java
@Autowired MockMvc mvc;
@Autowired JdbcTemplate jdbc;

private UUID learnerId;
private UUID courseId;

@BeforeEach
void seedIndependentFixture() {
    learnerId = UUID.randomUUID();
    courseId = UUID.randomUUID();

    jdbc.update(
        "INSERT INTO learners(id, email) VALUES (?, ?)",
        learnerId, "learner-" + learnerId + "@example.test"
    );
    jdbc.update(
        "INSERT INTO courses(id, code, status) VALUES (?, ?, ?)",
        courseId, "COURSE-" + courseId, "OPEN"
    );
}
```

Vì lớp test **không `@Transactional`**, những lệnh JDBC đơn lẻ thường được commit qua connection auto-commit trong cấu hình Spring JDBC thông thường. Nếu project cấu hình connection/transaction khác, cần bảo đảm fixture đã commit một cách tường minh. Không dùng UUID cố định hoặc test khác làm Given.

### 11.2. Kiểm chứng side effects bền vững

```java
@Test
void successfulPostCommitsEnrollmentAndOutbox() throws Exception {
    UUID requestId = UUID.randomUUID();

    mvc.perform(post("/api/enrollments")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "learnerId":"%s",
                  "courseId":"%s",
                  "requestId":"%s"
                }
                """.formatted(learnerId, courseId, requestId)))
        .andExpect(status().isCreated());

    UUID enrollmentId = jdbc.queryForObject(
        """
        SELECT id FROM enrollments
        WHERE learner_id = ? AND course_id = ?
          AND request_id = ?
        """,
        UUID.class, learnerId, courseId, requestId
    );

    Integer rows = jdbc.queryForObject(
        """
        SELECT COUNT(*) FROM enrollments
        WHERE id = ? AND status = 'ACTIVE'
        """,
        Integer.class, enrollmentId
    );

    Integer events = jdbc.queryForObject(
        """
        SELECT COUNT(*) FROM outbox_events
        WHERE request_id = ?
          AND aggregate_id = ?
          AND event_type = 'EnrollmentCreated'
        """,
        Integer.class, requestId, enrollmentId
    );

    assertThat(rows).isEqualTo(1);
    assertThat(events).isEqualTo(1);
}
```

Test method này là phần mở rộng trong lớp `EnrollmentTransactionIT` ở mục 10. Nó giả định controller/service/outbox đúng hợp đồng schema và Spring Security cho phép request. Nếu endpoint dùng JWT/CSRF/role, phải thiết lập principal và token test phù hợp để request thực sự tới service.

**Vì sao mạnh hơn `@Transactional` test?** Không có test transaction bao ngoài, nên một service `@Transactional(REQUIRED)` đi qua proxy thông thường có thể tự mở và kết thúc transaction trước khi request đồng bộ trả về. Query JDBC phía test đọc từ transaction/kết nối quan sát sau hành động, không bị giữ trong cùng transaction test.

Tuy vậy, **một bài success không đủ chứng minh atomic rollback khi có lỗi**. Cần thêm bài test failure.

### 11.3. Bản ghi outbox không đồng nghĩa Kafka đã nhận

Query outbox chứng minh thao tác ghi event trong PostgreSQL, chưa chứng minh publisher đã serialize/gửi record qua Kafka hoặc consumer xử lý. Nếu API yêu cầu Kafka propagation, cần test publisher/consumer qua Kafka Testcontainers và probe message hoặc DB effect. Một database transaction **không tự bao Kafka broker**.

## 12. Kiểm tra rollback thực chất khi outbox gặp lỗi

Giả sử service có trình tự:

```text
BEGIN T_app
  INSERT enrollments
  INSERT outbox_events     ← cố ý phát sinh exception trước commit
ROLLBACK T_app
HTTP error theo hợp đồng
```

**Bất biến:** không có enrollment và không có outbox event của request thất bại. Nếu enrollment vẫn tồn tại, có lỗi atomicity (chẳng hạn service thiếu transaction, outbox chạy transaction riêng hoặc exception bị bắt và nuốt).

### 12.1. Chọn cách gây lỗi

| Cách tạo failure | Điều được chứng minh | Hạn chế |
| --- | --- | --- |
| Vi phạm constraint thật của PostgreSQL ở outbox | Đường SQL và rollback khi DB từ chối ghi | Cần fixture/schema trigger được lỗi tại bước mong muốn |
| Fault injection tại outbox adapter nhưng repository/DB thật | Service transaction rollback với exception từ adapter | Không kiểm chứng SQL của outbox adapter ở nhánh lỗi |
| Mock toàn bộ repository và outbox | Service xử lý exception/call order | **Không** chứng minh PostgreSQL rollback |
| Network lỗi khi gọi external HTTP | Error policy và transaction state | Không thể rollback HTTP đã được đối tác thực hiện |

Một kỹ thuật là tạo **điều kiện lỗi nghiệp vụ có thể tái hiện** trong test profile hoặc dữ liệu, để outbox writer ném unchecked exception sau khi enrollment đã được insert nhưng trước commit. Đường HTTP/transaction phải gọi service bean thật. Nếu dùng fault injection, mô tả chính xác adapter nào được giả lập và oracle nào vẫn dùng PostgreSQL thật.

### 12.2. Test contract của rollback

```java
@Test
void outboxFailureRollsBackEnrollment() throws Exception {
    UUID requestId = UUID.randomUUID();
    // Given: cấu hình dữ liệu hoặc fault injector khiến
    // outbox append thất bại SAU enrollment INSERT.

    mvc.perform(post("/api/enrollments")
            .contentType(MediaType.APPLICATION_JSON)
            .content(requestWithId(requestId)))
        .andExpect(status().is5xxServerError());

    Integer enrollmentCount = jdbc.queryForObject(
        """
        SELECT COUNT(*) FROM enrollments
        WHERE request_id = ?
        """,
        Integer.class, requestId
    );
    Integer outboxCount = jdbc.queryForObject(
        """
        SELECT COUNT(*) FROM outbox_events
        WHERE request_id = ?
        """,
        Integer.class, requestId
    );
    assertThat(enrollmentCount).isZero();
    assertThat(outboxCount).isZero();
}
```

Đây là **mẫu về cách đặt oracle**, không phải test sẵn chạy độc lập: project phải cung cấp cách kích hoạt lỗi và helper `requestWithId`. Một lỗi có thể được map thành 4xx hoặc 5xx tùy API contract; chỉ assert loại status phù hợp hệ thống. Không cố làm lỗi bằng cách thay repository thật thành Mockito rồi tuyên bố đã kiểm chứng DB.

### 12.3. Checked và unchecked exception

Theo mặc định thông thường của Spring `@Transactional`, unchecked exception (`RuntimeException`) và `Error` gây rollback; checked exception không tự động gây rollback trừ khi cấu hình phù hợp, ví dụ:

```java
@Transactional(rollbackFor = Exception.class)
public void importEnrollment(ImportCommand command)
        throws ExternalSchemaException {
    // ...
}
```

Nếu service bắt exception bên trong transaction rồi trả về bình thường, transaction interceptor có thể không thấy exception để rollback. Phải quyết định rõ: có nên đánh dấu rollback-only, ném lại exception, hay coi lỗi là có thể phục hồi. **Không chỉ assert response lỗi; hãy query dữ liệu sau commit/rollback.**

## 13. TestTransaction: điều khiển kết thúc test-managed transaction khi thực sự cần

Spring TestContext có `TestTransaction` cho phép kiểm tra trạng thái transaction và kết thúc/khởi động lại test transaction một cách có chủ đích.

```java
@SpringBootTest
@Transactional
class ExplicitCommitTest {
    @Autowired JdbcTemplate jdbc;

    @Test
    void commitsThenVerifiesOutsideTestTransaction() {
        UUID id = UUID.randomUUID();
        // Giả định fixture parent đã được commit.
        jdbc.update(
            """
            INSERT INTO enrollments(
                id, learner_id, course_id, status, request_id
            ) VALUES (?, ?, ?, 'ACTIVE', ?)
            """,
            id, learnerId, courseId, UUID.randomUUID()
        );

        assertThat(TestTransaction.isActive()).isTrue();
        TestTransaction.flagForCommit();
        TestTransaction.end(); // commit ngay test tx hiện tại

        assertThat(TestTransaction.isActive()).isFalse();
        Integer count = jdbc.queryForObject(
            "SELECT COUNT(*) FROM enrollments WHERE id = ?",
            Integer.class, id
        );
        assertThat(count).isEqualTo(1);

        // Cần cleanup id này trong transaction độc lập.
        // Khi cần kiểm tra phần tiếp theo trong test tx:
        // TestTransaction.start();
    }
}
```

Đoạn code minh họa ý nghĩa của `TestTransaction`, không yêu cầu áp dụng thay cho thiết kế API test **không `@Transactional`**. Nó tạo thay đổi **đã commit** nên phải cleanup theo ID hoặc dùng database riêng; `TestTransaction.start()` sau đó không “thu hồi” commit vừa thực hiện.

### Khi nào nên dùng?

- Test đặc biệt cần phân biệt trước/sau commit trong cùng một test method.
- Kiểm tra callback lifecycle `@AfterTransaction` hoặc transaction synchronization.
- Có lý do chính đáng để bắt đầu bằng test transaction nhưng cần kết thúc trước khi quan sát từ kết nối độc lập.

### Khi nào không?

- Chỉ cần chứng minh `POST` tạo bản ghi: thường đơn giản hơn nếu **không mở test transaction**.
- Muốn dọn dữ liệu tự động: commit tường minh phá giả định rollback mặc định.
- Muốn làm cho lỗi transaction trong service biến mất: không được dùng thao tác trên test transaction để sửa business semantics.

## 14. Fixture với @Sql: transaction setup và cleanup có thể khác nhau

`@Sql` được Spring TestContext hỗ trợ để chạy script SQL tại những giai đoạn của test. Nhưng script cũng có **transaction semantics** cần hiểu.

```java
@Test
@Sql(
    scripts = "/db/testdata/learner-and-open-course.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD,
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED
    )
)
void postFindsCommittedParents() throws Exception {
    // HTTP request có thể nhìn thấy fixture đã commit.
}
```

Trong cấu hình phù hợp với transaction manager, `ISOLATED` dùng transaction độc lập cho script, commit khi script hoàn tất. Điều này giúp request server thread khác thấy fixture. Tuy nhiên, nếu script dùng ID cố định hoặc cleanup không đúng, dữ liệu vẫn còn sau test.

### Phân biệt ba cách seed fixture

| Cách seed | Test nhìn thấy | Request ở thread khác nhìn thấy | Cleanup |
| --- | --- | --- | --- |
| `@BeforeEach` trong test `@Transactional` | Có, trong cùng transaction | Thường **không**, cho tới commit | Rollback test cho SQL cùng tx |
| `@SqlConfig(ISOLATED)` với transaction manager phù hợp | Có, vì đã commit | Có, theo isolation bình thường | Xóa theo ID hoặc DB riêng |
| `JdbcTemplate` ở test không transaction, auto-commit | Có, sau lệnh hoàn tất | Có | Xóa theo ID hoặc DB riêng |

**Không** tạo fixture bằng script chạy trong PostgreSQL entrypoint trước khi migration tạo bảng. Với Flyway/Liquibase, hãy để migration chạy trước rồi mới seed. Mỗi test cần dữ liệu độc lập; nếu dùng `@Sql` với ID cố định, phải tránh va chạm khi chạy đồng thời.

### Cleanup phải đúng ownership

`@Sql(... AFTER_TEST_METHOD)` có thể chạy cleanup, nhưng không nên xóa toàn bộ bảng chia sẻ với test khác. Ưu tiên tạo ID riêng rồi cleanup những bản ghi thuộc test, theo thứ tự foreign key. Khi có Kafka/HTTP side effect, script SQL không xóa được message đã publish hoặc request đã gửi.

## 15. Propagation và nhiều DataSource/transaction manager

Khi ứng dụng có nhiều datasource hoặc adapter, một annotation `@Transactional` không mặc định bao được **tất cả** resource.

Ví dụ:

```java
@Transactional(transactionManager = "primaryTxManager")
public void enroll(EnrollCommand command) {
    enrollmentRepository.save(...);   // PostgreSQL A
    analyticsRepository.insert(...);  // PostgreSQL B?
}
```

Nếu `analyticsRepository` sử dụng một datasource/transaction manager khác, lời gọi thứ hai có thể không tham gia transaction A. Khi một bước thất bại, hai nguồn dữ liệu có thể không rollback cùng nhau. Để thực sự cần atomic cross-resource transactions, phải có cơ chế điều phối phù hợp (ví dụ XA/JTA khi hạ tầng hỗ trợ) hoặc thiết kế eventual consistency/outbox/saga có kiểm soát.

### Bảng quyết định cho test

| Phạm vi cần chứng minh | Hành động | Oracle |
| --- | --- | --- |
| Một datasource, nhiều repository | Gọi service transaction thật, gây lỗi ở repository thứ hai | Hai bảng trong **cùng DB** cùng rollback |
| Hai datasource độc lập | Gọi use case liên quan hai DB, gây lỗi ở một DB | Đọc từng DB, xác định policy partial failure/compensation |
| DB + Kafka | Commit DB/outbox rồi publish Kafka qua worker | DB outbox và Kafka broker là hai ranh giới, không mặc định một transaction |
| DB + external HTTP | Gọi adapter HTTP thật tới stub, gây timeout/lỗi | DB status và stub request journal; xem compensation policy |

Thử nhiều datasource bằng hai repository mock không chứng minh transaction thực tế. Khi cần kiểm tra atomicity, phải đi qua resource thật hoặc mô phỏng lỗi có giới hạn được khai báo rõ ràng.

## 16. Outbox, Kafka và HTTP: không rollback cùng transaction PostgreSQL

Database transaction có thể rollback SQL trên cùng connection/resource; nó **không thể lấy lại một HTTP request đã gửi** hoặc xóa một Kafka record đã được broker nhận chỉ vì sau đó service ném exception.

### 16.1. Gửi Kafka ngay bên trong DB transaction

```java
@Transactional
public void enroll(EnrollCommand command) {
    repository.save(...);
    kafkaTemplate.send("enrollment-created", ...);
    // Một lỗi xảy ra sau send
}
```

Trong trường hợp này, producer có thể đã gửi event thành công trước khi database rollback. Spring Kafka có transaction support và các tùy chọn đồng bộ/điều phối theo cấu hình, nhưng **không tự suy luận có atomic commit hai hệ thống** chỉ vì cả hai API mang tên transaction. Đặc biệt, cần xét lỗi ở giai đoạn commit, retry và trạng thái “đã gửi nhưng chưa ghi DB”.

### 16.2. Transactional outbox

Một hướng phổ biến là:

1. Trong **một transaction PostgreSQL**, insert enrollment và một outbox event.
2. Commit DB.
3. Publisher độc lập lấy outbox đã commit và gửi Kafka.
4. Ghi nhận publish result/retry; consumer xử lý idempotent.

```mermaid
flowchart LR
    API["HTTP / Service"] --> TX["BEGIN PostgreSQL transaction"]
    TX --> E["INSERT enrollments"]
    TX --> O["INSERT outbox_events"]
    E --> C{"COMMIT?"}
    O --> C
    C -->|Không| R["ROLLBACK cả hai"]
    C -->|Có| P["Outbox publisher"]
    P --> K[("Kafka")]
    K --> W["Consumer / HTTP client"]
    W --> G[("Quyền học tập / external state")]
```

Một test API-to-DB kiểm tra enrollment + outbox **sau commit**; một test publisher-to-Kafka cần broker thật và consumer probe; test consumer cần tạo event qua topic rồi quan sát DB/HTTP side effect. Không gộp “outbox tồn tại” với “Kafka delivered”.

### 16.3. `@TransactionalEventListener(AFTER_COMMIT)`

`@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)` giúp một listener chỉ được kích hoạt sau commit transaction gốc trong những điều kiện mà Spring event synchronization được áp dụng. Nó có ích cho các tác dụng phụ hậu commit, nhưng **không biến Kafka/HTTP thành một phần commit nguyên tử với DB**. Nếu publish sau commit thất bại, database đã commit; muốn bảo đảm retry bền vững vẫn cần lưu trạng thái/outbox hoặc cơ chế thích hợp.

Một test dùng `@Transactional` trên JUnit và rollback mặc định có thể khiến listener `AFTER_COMMIT` **không được gọi**, dù trong production service tự commit và listener được gọi. Đây là một minh họa nữa về cách test transaction làm thay đổi hành vi runtime.

## 17. Async và thread boundary: lời gọi tiếp tục khi test đã kết thúc

Một HTTP endpoint có thể trả `202 Accepted` trong khi:

- Task executor đang xử lý một enrollment command.
- Publisher đang gửi Kafka event.
- Consumer đang ghi quyền truy cập vào PostgreSQL.
- HTTP client đang retry gọi đối tác.

Nếu test vừa nhận `202` đã query DB và thấy `0` row, điều đó **không chứng minh lệnh không có side effect**: có thể worker chưa chạy.

### Chờ điều kiện có thể quan sát

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        Integer count = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM access_grants
            WHERE enrollment_id = ?
            """,
            Integer.class, enrollmentId
        );
        assertThat(count).isEqualTo(1);
    });
```

Đây là mẫu Awaitility, giả định project có dependency và `access_grants` cùng consumer/job phù hợp. Đợi **business state** thay vì dùng `Thread.sleep(2000)`. Với negative assertion “không có grant”, phải chờ message/job đạt **trạng thái kết thúc** (ack, DLQ, terminal command status) trước khi kiểm tra sự vắng mặt.

### Preemptive timeout có thể làm mất transaction context

Một số hình thức timeout chạy thân test trên thread khác, ví dụ `assertTimeoutPreemptively(...)` hoặc cơ chế timeout riêng thread khi được cấu hình. Vì Spring TestContext quản lý test transaction theo thread trong ứng dụng imperative, code chạy trong thread đó có thể **không tham gia test transaction** và commit side effect ngoài mong muốn.

Nếu đang dựa vào rollback test để cô lập DB, hãy cẩn trọng với **preemptive timeout**. Ưu tiên timeout có semantics rõ, hoặc thiết kế fixture/transaction độc lập không dựa vào thread-local của test.

## 18. Isolation và concurrent transactions: không suy luận từ một transaction duy nhất

Một integration test CRUD chỉ dùng một transaction không thể chứng minh mọi hành vi dưới concurrency. PostgreSQL có các mức isolation và cơ chế lock/unique constraint; chúng cần được kiểm tra bằng **ít nhất hai transaction độc lập** khi rủi ro yêu cầu.

### 18.1. Lost update và optimistic locking

```text
T1 đọc enrollment E, version=0
T2 đọc enrollment E, version=0
T1 cập nhật E, commit version=1
T2 cố cập nhật E với version=0
→ Nếu dùng optimistic locking đúng, T2 bị từ chối
```

Để kiểm chứng `@Version` của JPA, dùng hai EntityManager/transaction scopes độc lập, không chỉ sửa cùng một entity trong transaction test. Khi gặp conflict, quan sát DB sau transaction hoàn tất để bảo đảm dữ liệu của transaction thắng vẫn được giữ.

### 18.2. Unique constraint dưới concurrent Create

Hai request cùng `learnerId`/`courseId` có thể đồng thời thấy “chưa có enrollment”. Một service check `exists(...)` rồi insert không đủ bảo vệ; database cần unique constraint nếu nghiệp vụ yêu cầu.

```mermaid
sequenceDiagram
    participant A as Request A, tx A
    participant B as Request B, tx B
    participant DB as PostgreSQL
    A->>DB: SELECT pair → không có
    B->>DB: SELECT pair → không có
    A->>DB: INSERT same pair
    B->>DB: INSERT same pair
    DB-->>A: Một transaction commit
    DB-->>B: Transaction còn lại bị unique conflict
    Note over A,B: Không giả định A luôn thắng
```

Với test concurrent, hãy tạo fixture đã commit trước khi chạy hai request; dùng barrier/latch và timeout hữu hạn để điều phối, rồi assert **cuối cùng chỉ có một row** và số event phù hợp. Đừng yêu cầu thứ tự bất định của các thread bằng `Thread.sleep`.

### 18.3. Transaction lỗi trên PostgreSQL

Sau một lỗi SQL như unique violation trong PostgreSQL transaction, transaction hiện tại thường rơi vào trạng thái failed cho tới khi rollback (hoặc rollback tới savepoint hợp lệ). Một test cố query ngay trên cùng transaction sau `DataIntegrityViolationException` có thể gặp `current transaction is aborted`.

**Đừng coi đó là lỗi query oracle.** Kết thúc/rollback transaction lỗi, rồi kiểm tra trạng thái cuối từ transaction mới hoặc từ API test có các request được xử lý trong transaction riêng.

## 19. Fixture isolation: rollback test không phải cơ chế dọn toàn hệ thống

Có ba chiến lược chính:

| Chiến lược | Dùng khi | Giới hạn |
| --- | --- | --- |
| **Test transaction rollback** | Repository/JPA test cùng thread, không cần chứng minh commit | Không rollback DB transaction khác, Kafka, HTTP, cache |
| **ID riêng + cleanup chọn lọc** | Service/API test cần commit, nhiều test dùng chung DB | Cleanup theo foreign key, tránh race và đảm bảo tài nguyên thật sự do test sở hữu |
| **DB/schema/container riêng** | Destructive SQL, migration, concurrency hoặc isolation nghiêm ngặt | Tốn startup và resources |

### Ví dụ cleanup đúng bản ghi do test tạo

```sql
DELETE FROM outbox_events WHERE request_id = :requestId;
DELETE FROM enrollments WHERE request_id = :requestId;
DELETE FROM courses WHERE id = :courseId;
DELETE FROM learners WHERE id = :learnerId;
```

Đây là hình dạng cleanup minh họa; project phải dùng transaction, thứ tự foreign key và các bảng phụ thuộc thực của nó. Không `TRUNCATE ... CASCADE` toàn bảng trong một database được nhiều test song song sử dụng. Không xóa dữ liệu người dùng thật hoặc database không dành riêng cho test.

### Không phụ thuộc test order

Một test không được giả định test trước đã tạo `learnerId` hoặc test sau sẽ xóa dữ liệu giúp nó. Mỗi method tạo fixture của mình hoặc dùng nguồn fixture immutable được thiết kế rõ ràng; ID nên khác nhau và oracle query theo những ID đó.

### Spring singleton/cache không rollback

`@Transactional` rollback SQL không tự reset field mutable của singleton, Spring Cache, static variables hay HTTP stub mappings. Nếu service cache kết quả tồn tại giữa hai test có cùng `ApplicationContext`, test sau có thể đọc dữ liệu cũ dù DB đã rollback. Thiết kế stateless, evict theo nghiệp vụ, tách namespace hoặc reset đúng resource ở setup. Dùng `@DirtiesContext` có chủ đích, không coi đó là cách mặc định xóa mọi side effect.

## 20. Ma trận thiết kế test theo mục tiêu transaction

| Muốn kiểm chứng | Test nên transactional? | Điểm vào | Oracle |
| --- | --- | --- | --- |
| Repository mapping và constraint trong transaction | Có thể dùng `@DataJpaTest` rollback | Repository/JPA | Flush, clear, SQL error; đọc trong tx |
| Service tự commit dữ liệu | **Không** dùng test tx bao ngoài | Spring service bean qua proxy | Query DB sau service return |
| HTTP đồng bộ commit enrollment/outbox | **Không** dùng test tx bao ngoài | `MockMvc` hoặc real HTTP | Response + DB sau request |
| HTTP request thread khác nhìn thấy fixture | Fixture phải commit trước request | `RANDOM_PORT` HTTP client | Server response + query DB |
| Rollback service khi outbox lỗi | Không để test tx che boundary | API/service thật, failure injection có giới hạn | Không có partial commit |
| `REQUIRES_NEW` ghi audit | Chủ động đối chiếu transaction độc lập | Bean qua Spring proxy | Audit row còn sau rollback ngoài |
| `AFTER_COMMIT` listener | Cần application transaction thực sự commit | Service/API | Tác dụng hậu commit được quan sát |
| Kafka delivery | Test DB tx không đủ | Kafka publisher/consumer thật | Broker record, key, payload, consumer effect |
| Concurrent write/locking | Hai tx độc lập | Hai request/service calls | Constraint/version và state cuối |
| Database fixture cleanup | Phụ thuộc loại test | Setup/teardown có ownership | Không còn dữ liệu của test |

## 21. Triage lỗi transaction trong integration test

| Triệu chứng | Nguyên nhân cần nghi ngờ | Bằng chứng cần kiểm tra |
| --- | --- | --- |
| `MockMvc` trả `201`, DB rỗng sau suite | Test `@Transactional` rollback | Đọc DB từ transaction ngoài test sau khi method kết thúc |
| Repository query thấy row nhưng HTTP server trả `404` | Fixture chưa commit, server thread khác | Test-managed tx, isolation, parent row visibility |
| Row còn lại dù test rollback | `REQUIRES_NEW`, HTTP thread khác, datasource ngoài manager | SQL logs, transaction owner, tx manager |
| Outbox có row nhưng enrollment không | Sai transaction boundary/outbox riêng | Transaction managers, propagation và FK |
| Enrollment có nhưng outbox rỗng | Exception bị bắt, outbox dùng tx khác, publisher đã xử lý | Query theo request ID, publisher lifecycle |
| `UnexpectedRollbackException` | Inner `REQUIRED` đánh dấu rollback-only | Exception bị nuốt, outer commit |
| Rollback không xảy ra với checked exception | Default rollback rules | `rollbackFor` trên service, type exception |
| `@Transactional` trên method không có tác dụng | Self-invocation, bean tạo thủ công, proxy mismatch | Đường gọi qua Spring bean |
| `current transaction is aborted` | SQL lỗi trước đó trong PostgreSQL tx | Rollback tx lỗi trước khi query |
| Kafka record xuất hiện dù DB rollback | Broker ngoài DB transaction | Producer/outbox design và broker probe |
| `AFTER_COMMIT` không chạy trong test | Test transaction rollback mặc định | Kiểm tra application commit và event phase |
| Lỗi chỉ xảy ra khi chạy cả suite | Shared DB/cache, context giữ container đã dừng | IDs, cache key, container lifecycle |
| Lỗi khi bật parallel | Transaction/concurrency, pool cạn, cleanup toàn cục | Separate tx, locks, pool metrics |
| Gradle/Maven build xanh nhưng test DB không chạy | Task, tag/filter, profile hoặc Docker skip | Test count, report và logs |

### Quy trình điều tra từng bước

1. Xác định **ai khởi tạo transaction**: test listener hay service proxy? Có `@Transactional` trên test class không?
2. Xác định **thread** thực thi request; `MockMvc` đồng bộ hay HTTP server thread khác; có async không?
3. Kiểm tra **propagation**: `REQUIRED` join hay `REQUIRES_NEW` mở độc lập?
4. Xác nhận transaction manager và datasource nào được dùng; PostgreSQL thật hay database nhúng?
5. Kiểm tra migration/constraint trước khi kết luận lỗi business.
6. Tách thời điểm **flush**, **commit**, **rollback** và đọc DB từ một transaction quan sát sau xử lý.
7. Đánh giá các side effect ngoài transaction: Kafka, HTTP, cache, background jobs.
8. Chạy test độc lập, trong suite và lặp lại; xem context cache, fixture và cleanup.

## 22. Bài thực hành: sửa ba bài test “xanh giả”

Một đội phát triển thấy ba tình huống:

**Tình huống A:** `@SpringBootTest + @AutoConfigureMockMvc + @Transactional` gửi `POST` rồi query repository thấy enrollment. Sau test, database trống. Developer nói “service có commit vì test đã pass”.

**Tình huống B:** `@SpringBootTest(RANDOM_PORT) + @Transactional` insert learner trong `@BeforeEach`, sau đó gửi HTTP request nhưng server báo learner không tồn tại. Query từ test vẫn đọc thấy learner.

**Tình huống C:** service ghi enrollment trong transaction mặc định, nhưng `AuditWriter.recordAttempt` dùng `REQUIRES_NEW`. Khi test rollback, audit row vẫn còn và test tiếp theo bị duplicate.

### Yêu cầu

1. Chỉ rõ ai sở hữu transaction ở A/B/C.
2. Vì sao mỗi test có thể cho kết quả sai hoặc dữ liệu ngoài ý muốn?
3. Thay đổi setup/test boundary nào là đúng?
4. Chọn oracle để chứng minh service **thật sự commit hoặc rollback**.
5. Nếu hệ thống gửi Kafka sau commit, test cần thêm bằng chứng nào?

### Gợi ý đáp án

| Tình huống | Nguyên nhân | Phương án sửa | Oracle phù hợp |
| --- | --- | --- | --- |
| A | Service `REQUIRED` join transaction test cùng thread; rollback cuối test | Bỏ `@Transactional` trên API integration, fixture có ID riêng | Query PostgreSQL sau request, kiểm tra enrollment/outbox |
| B | Fixture chỉ tồn tại trong transaction test chưa commit; HTTP server ở thread khác | Seed trong transaction độc lập và commit trước HTTP | Server nhận request đúng và DB có state mong đợi |
| C | `REQUIRES_NEW` commit audit transaction riêng | Chấp nhận semantics nếu đúng nghiệp vụ, dùng attempt ID riêng và cleanup | Audit tồn tại sau outer rollback; kiểm tra đúng policy |

### Mở rộng bài thực hành

1. Đổi service từ `REQUIRED` sang `REQUIRES_NEW` và dự đoán thay đổi trong một test `@Transactional`.
2. Cho service tự gọi method `@Transactional` nội bộ rồi assert sau commit; xác định đường proxy bị bỏ qua.
3. Cho outbox writer throw checked exception; so sánh rollback mặc định với `rollbackFor` có chủ đích.
4. Dùng `@BeforeTransaction`/`@AfterTransaction` để xác minh khác biệt trước/sau rollback.
5. Test Kafka publisher chỉ gửi sau DB commit; kiểm tra không publish sau rollback theo contract.
6. Tạo hai request đồng thời ghi danh cùng cặp ID và assert unique constraint cùng số event.
7. Bật chạy song song trong một suite thí nghiệm; quan sát chiến lược cleanup toàn bảng làm nhiễm test khác, sau đó sửa bằng fixture ID riêng.

### Câu hỏi tự đánh giá

1. Test-managed transaction khác application-managed transaction thế nào?
2. Vì sao `MockMvc` đồng bộ thường chia sẻ transaction thread với JUnit test?
3. Khi nào `@Transactional` trên test phù hợp, và khi nào khiến kết quả về commit không đáng tin?
4. `flush`, `clear` và `commit` khác nhau ra sao?
5. Vì sao `RANDOM_PORT` khiến fixture chưa commit của test có thể vô hình với request?
6. `REQUIRES_NEW` có được rollback khi outer test transaction rollback không?
7. `@BeforeEach` và `@BeforeTransaction` khác nhau về thời điểm chạy thế nào?
8. `@Commit`/`TestTransaction.flagForCommit()` ảnh hưởng cleanup của suite ra sao?
9. Lời gọi self-invocation có thể làm mất `@Transactional` như thế nào?
10. Vì sao Kafka record/HTTP call không tự biến mất khi PostgreSQL rollback?
11. Muốn kiểm tra transaction atomic giữa enrollment và outbox, cần gây lỗi và assert những gì?
12. Có thể kiểm tra optimistic locking với một transaction test duy nhất không?

## 23. Checklist review bài test transaction

- [ ] Đã xác định ranh giới cần kiểm tra: repository mapping, service transaction hay HTTP-to-DB commit.
- [ ] Biết chính xác test-managed transaction có tồn tại hay không.
- [ ] Với `MockMvc` đồng bộ, đã xét khả năng service `REQUIRED` join transaction test.
- [ ] Với `RANDOM_PORT`, fixture đã commit trước request ở server thread khác.
- [ ] Service được gọi qua Spring-managed proxy; không tự `new` hoặc self-invocation ngoài ý muốn.
- [ ] Propagation `REQUIRED`, `REQUIRES_NEW`, `NESTED` và transaction manager được hiểu rõ.
- [ ] Không dùng `@Transactional` trên API test nếu mục tiêu chứng minh application commit mà nó che đi.
- [ ] Nếu dùng `@Rollback`, `@Commit`, `TestTransaction`, lifecycle và cleanup được tính đúng.
- [ ] `@BeforeEach`/`@Sql` seed fixture ở transaction phù hợp; không dùng dữ liệu chưa commit cho HTTP khác thread.
- [ ] Đã phân biệt `save/flush/clear` với `commit`.
- [ ] PostgreSQL Testcontainers chạy engine thật, schema từ migration thực.
- [ ] Query oracle sau service/request theo business key/request ID riêng và ngoài transaction đang kiểm tra khi cần.
- [ ] Test success kiểm tra dữ liệu bền vững; test lỗi kiểm tra **không partial commit**.
- [ ] Test checked/unchecked exception và rollback rules đúng contract.
- [ ] Lỗi PostgreSQL transaction aborted được rollback trước các truy vấn độc lập tiếp theo.
- [ ] Outbox được kiểm tra trong DB; Kafka delivery được kiểm tra qua broker riêng khi trong scope.
- [ ] Tác dụng phụ HTTP/cache/async được kiểm soát, không giả định rollback cùng DB.
- [ ] Test concurrency dùng transaction riêng, constraint/version thực và timeout hữu hạn.
- [ ] Không cleanup toàn bảng khi chạy song song; fixture có ID riêng.
- [ ] Spring context cache và Testcontainers lifecycle tương thích.
- [ ] CI thực sự chạy test integration và lưu test count, failure logs, correlation IDs an toàn.

## 24. Tổng kết

**Ranh giới transaction giữa test và thành phần ứng dụng quyết định integration test đang chứng minh điều gì.** Một test `@Transactional` có thể rất tốt để kiểm tra repository/JPA mapping và tự rollback fixture, nhưng có thể khiến `MockMvc`/service `REQUIRED` chạy trong transaction **do test sở hữu**, làm assertion đọc thấy dữ liệu chưa commit và bỏ qua điều kiện commit thật của production. Khi dùng HTTP server khác thread, tình huống ngược lại xảy ra: request không thấy fixture chưa commit và rollback test không thu hồi dữ liệu server đã ghi.

Hãy chọn transaction boundary theo mục tiêu; chạy Spring bean qua proxy thật; dùng PostgreSQL Testcontainers và migration thực; kiểm chứng trạng thái **sau transaction nghiệp vụ** bằng oracle theo request/aggregate ID; tạo các nhánh lỗi để xác minh rollback và tránh partial commit. Với `REQUIRES_NEW`, Kafka, HTTP và các tác vụ bất đồng bộ, phải kiểm soát từng transaction/tài nguyên riêng thay vì trông chờ rollback của test. Khi kết hợp JUnit, Spring TestContext, fixture độc lập và kiểm tra CI có bằng chứng rõ ràng, bộ integration test mới đáng tin cậy về cả tính đúng đắn và tính nguyên tử của nghiệp vụ.
