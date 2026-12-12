# CRUD qua repository với schema và database thực tế

## 1. Vì sao kiểm thử CRUD phải đi qua database thực?

Một lớp `EnrollmentRepository` có thể hoạt động hoàn hảo khi được giả lập bằng `Map<UUID, Enrollment>`, nhưng thất bại trên PostgreSQL vì khóa ngoại, kiểu dữ liệu, tên cột, transaction, migration hoặc cơ chế flush của ORM. Tương tự, test dùng H2 có thể xanh trong khi PostgreSQL từ chối một câu SQL hoặc xử lý `UUID`, `JSONB`, constraint và isolation khác với giả định.

CRUD là bốn thao tác cơ bản trên dữ liệu:

- **Create:** tạo một bản ghi mới, đáp ứng ràng buộc và sinh khóa đúng.
- **Read:** đọc lại chính xác dữ liệu, quan hệ và điều kiện truy vấn.
- **Update:** thay đổi đúng trường, đúng bản ghi và bảo toàn invariant.
- **Delete:** xóa hoặc chuyển trạng thái theo hợp đồng, tôn trọng khóa ngoại và các side effect.

Trong bài kiểm thử tích hợp, các thao tác đó phải đi qua **repository thật**, **ORM/JDBC mapping thật**, **schema do migration tạo** và **database engine cùng họ với môi trường triển khai**. Như vậy test có cơ hội phát hiện lỗi ở điểm nối giữa Java, SQL, transaction và persistence infrastructure.

Bài thuộc chương **Persistence và ORM** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Module hướng tới xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài, sử dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để bộ test ổn định trong CI.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn đúng ranh giới và oracle cho một bài kiểm thử CRUD qua repository.
2. Dựng PostgreSQL bằng Testcontainers và chạy schema migration thật trước fixture.
3. Viết JUnit integration test cho Create, Read, Update và Delete qua Spring Data JPA.
4. Phân biệt `save`, `flush`, `clear`, dirty checking và `commit`; tránh tự đọc lại dữ liệu chưa bền vững.
5. Kiểm tra khóa chính, khóa ngoại, unique/check constraint, mapping kiểu dữ liệu và lỗi transaction.
6. Tổ chức dữ liệu độc lập, kiểm tra race condition và thiết kế bộ test chạy ổn định trong CI.
7. Biết khi nào cần mở rộng từ repository slice sang service/API-to-database integration test.

## 2. Xác định đúng ranh giới của bài test

Kiểm thử repository là một phần của kiểm thử tích hợp: test tạo `ApplicationContext` phù hợp, lấy bean repository thật và để repository truy cập database thật. Điều nó chứng minh **khác** với unit test dùng mock hoặc API test đi qua controller.

| Loại test | Đường thực thi | Bằng chứng nhận được | Không thể suy ra |
| --- | --- | --- | --- |
| Unit test service với repository mock | Service → mock | Quy tắc và lệnh gọi mà mock mô phỏng | SQL/constraint/migration đúng |
| Repository integration test | JUnit → repository/JPA/JDBC → PostgreSQL | Mapping, SQL, CRUD, constraint, flush | HTTP mapping, security, service transaction đầy đủ |
| Service-to-database test | JUnit → service bean → repository → PostgreSQL | Transaction/logic và dữ liệu được ghi theo đường service | Controller JSON/HTTP nếu không kích hoạt |
| API-to-database test | `MockMvc`/HTTP → controller → service → repository → PostgreSQL | Hợp đồng HTTP và side effect trên DB | Kafka delivery nếu chỉ ghi outbox |
| Messaging integration test | Publisher/consumer → Kafka → repository/DB | Delivery, payload, consumer side effect trong phạm vi | Toàn bộ API end-to-end nếu chưa đi qua HTTP |

Mục tiêu của bài này là **CRUD qua repository với schema và database thực tế**. Ta sẽ đi sâu nhất vào repository integration, sau đó kết nối kết quả với transaction/service/API để tránh suy diễn quá phạm vi.

```mermaid
flowchart LR
    Test["JUnit Jupiter Test"] --> Spring["Spring TestContext"]
    Spring --> Context["ApplicationContext<br/>Repository + EntityManager"]
    Context --> Repo["Spring Data JPA Repository"]
    Repo --> Hibernate["Hibernate / ORM"]
    Hibernate --> DataSource["DataSource + JDBC driver"]
    DataSource --> Pg[("PostgreSQL Testcontainer<br/>schema từ Flyway")]
    Test -. "JDBC assertion độc lập" .-> Pg
```

**Nguyên tắc:** test chỉ có giá trị nếu đường trong sơ đồ **thực sự được chạy**. `@DataJpaTest` có mặt trong code không tự bảo đảm datasource là PostgreSQL. Cần cung cấp connection details và xác minh engine thực tế.

## 3. Ví dụ xuyên suốt: đăng ký học viên vào khóa học

Ta sử dụng miền nghiệp vụ ghi danh (*enrollment*) với ba bảng:

- `learners`: danh tính học viên.
- `courses`: khóa học đang `OPEN` hoặc `CLOSED`.
- `enrollments`: quan hệ học viên–khóa học và trạng thái ghi danh.

Hợp đồng lưu trữ giả định:

| Cột/bảng | Kiểu PostgreSQL | Ràng buộc | Ý nghĩa |
| --- | --- | --- | --- |
| `learners.id` | `UUID` | Primary key | Định danh học viên |
| `learners.email` | `VARCHAR` | `NOT NULL`, `UNIQUE` | Không trùng email |
| `courses.id` | `UUID` | Primary key | Định danh khóa học |
| `courses.code` | `VARCHAR` | `NOT NULL`, `UNIQUE` | Mã khóa học |
| `courses.status` | `VARCHAR` | `CHECK` | `OPEN` hoặc `CLOSED` |
| `enrollments.id` | `UUID` | Primary key | Định danh ghi danh |
| `enrollments.learner_id` | `UUID` | Foreign key, `NOT NULL` | Phải có học viên |
| `enrollments.course_id` | `UUID` | Foreign key, `NOT NULL` | Phải có khóa học |
| `enrollments.status` | `VARCHAR` | `CHECK` | `ACTIVE`, `CANCELLED` |
| `enrollments.version` | `BIGINT` | `NOT NULL` | Dùng cho optimistic locking |
| `enrollments.created_at` | `TIMESTAMPTZ` | `NOT NULL` | Thời điểm tạo |
| `enrollments(learner_id, course_id)` | Cặp UUID | `UNIQUE` | Không có hai bản ghi cho cùng một cặp |

Đây là **hợp đồng ví dụ**, không phải schema của một repository đã được cung cấp. Nếu hệ thống cho phép ghi danh lại nhiều lần, cần thay đổi unique constraint, chẳng hạn lưu lịch sử riêng hoặc dùng quy tắc unique cho bản ghi còn hiệu lực. Test phải phản ánh hợp đồng thật.

### 3.1. Migration là nguồn sự thật về schema

Ví dụ migration Flyway có thể được đặt trong ứng dụng ở `src/main/resources/db/migration/V1__create_enrollment_schema.sql`:

```sql
CREATE TABLE learners (
    id UUID PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE
);

CREATE TABLE courses (
    id UUID PRIMARY KEY,
    code VARCHAR(64) NOT NULL UNIQUE,
    status VARCHAR(16) NOT NULL
        CHECK (status IN ('OPEN', 'CLOSED'))
);

CREATE TABLE enrollments (
    id UUID PRIMARY KEY,
    learner_id UUID NOT NULL REFERENCES learners(id),
    course_id UUID NOT NULL REFERENCES courses(id),
    status VARCHAR(16) NOT NULL
        CHECK (status IN ('ACTIVE', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_enrollment_learner_course
        UNIQUE (learner_id, course_id)
);

CREATE INDEX idx_enrollments_course_status
    ON enrollments(course_id, status);
```

Đây là đoạn SQL minh họa để học cách kiểm tra; **không tạo file migration mới trong bài học**. Ở một project thực, migration của ứng dụng phải được quản lý qua Flyway/Liquibase và version control, rồi chạy trên PostgreSQL test trước khi fixture được nạp.

### 3.2. Tại sao không nên để ORM tự tạo schema khác production?

Một cấu hình như `spring.jpa.hibernate.ddl-auto=create-drop` có thể làm repository test chạy xanh bằng một schema được Hibernate sinh trực tiếp từ entity class. Nhưng production có thể dùng schema khác do Flyway/Liquibase quản lý: tên constraint, index, nullability, default hoặc data type khác nhau.

Để kiểm tra schema triển khai:

1. Khởi động PostgreSQL container mới, không dùng database local của developer.
2. Chạy **chính migration của ứng dụng**.
3. Đặt chế độ Hibernate `validate` nếu phù hợp để phát hiện entity/schema không khớp thay vì sửa schema âm thầm.
4. Seed fixture sau migration.
5. Chạy CRUD qua repository và kiểm tra constraint của PostgreSQL.

```text
Testcontainers PostgreSQL startup
    ↓
Spring DataSource kết nối cổng động
    ↓
Flyway/Liquibase migration
    ↓
Hibernate EntityManagerFactory (schema validation nếu cấu hình)
    ↓
JUnit @BeforeEach seed learner/course
    ↓
Repository CRUD + SQL/constraint assertions
    ↓
Rollback/cleanup theo loại test
```

Trong một số cấu hình, thứ tự migration và EntityManagerFactory được Spring Boot điều phối qua auto-configuration; đừng tự chạy fixture từ entrypoint script trước migration rồi truy cập bảng chưa tồn tại.

## 4. Mapping entity JPA bám schema thực

Để tập trung vào CRUD, ví dụ entity dùng hai **scalar foreign key** `learnerId` và `courseId`. PostgreSQL vẫn áp đặt foreign key thật; JPA không bắt buộc phải khai báo `@ManyToOne` chỉ để dùng ràng buộc trong DB.

### 4.1. Enum và entity

```java
public enum EnrollmentStatus {
    ACTIVE,
    CANCELLED
}
```

```java
import java.time.Instant;
import java.util.UUID;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "enrollments")
public class EnrollmentEntity {

    @Id
    private UUID id;

    @Column(name = "learner_id", nullable = false, updatable = false)
    private UUID learnerId;

    @Column(name = "course_id", nullable = false, updatable = false)
    private UUID courseId;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 16)
    private EnrollmentStatus status;

    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected EnrollmentEntity() {
        // JPA yêu cầu constructor không tham số phù hợp.
    }

    public static EnrollmentEntity create(
            UUID learnerId, UUID courseId, Instant now) {
        EnrollmentEntity result = new EnrollmentEntity();
        result.id = UUID.randomUUID();
        result.learnerId = learnerId;
        result.courseId = courseId;
        result.status = EnrollmentStatus.ACTIVE;
        result.createdAt = now;
        return result;
    }

    public void cancel() {
        if (status != EnrollmentStatus.ACTIVE) {
            throw new IllegalStateException(
                "Only ACTIVE enrollment can be cancelled");
        }
        status = EnrollmentStatus.CANCELLED;
    }

    public UUID getId() { return id; }
    public UUID getLearnerId() { return learnerId; }
    public UUID getCourseId() { return courseId; }
    public EnrollmentStatus getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
    public Long getVersion() { return version; }
}
```

Các đoạn Java giả định Java, Jakarta Persistence và Spring Boot phiên bản tương thích. Chúng không phải code tự chạy độc lập nếu thiếu project, migration và datasource.

**Hai điểm mapping quan trọng:**

- `@Enumerated(EnumType.STRING)` lưu `ACTIVE` thay vì ordinal `0`. Việc thêm enum member ít làm thay đổi biểu diễn hơn, nhưng **đổi tên enum** vẫn là thay đổi dữ liệu/contract cần migration.
- `@Version` giúp Hibernate phát hiện lost update khi hai transaction cập nhật cùng entity, nhưng cần một test **hai transaction độc lập** để kiểm chứng concurrency; một test tuần tự thông thường không chứng minh được điều đó.

Ví dụ chủ ý giữ foreign keys dạng scalar để thấy đường DB. Trong code khác, có thể dùng:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "course_id", nullable = false)
private CourseEntity course;
```

Khi chọn association mapping, cần kiểm thử thêm lazy loading, cascade, join và serialization. Không dùng `CascadeType.ALL` một cách tùy tiện từ enrollment sang learner/course: xóa một enrollment không được vô ý xóa khóa học hoặc học viên.

### 4.2. Repository interface thật

```java
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.jpa.repository.JpaRepository;

public interface EnrollmentRepository
        extends JpaRepository<EnrollmentEntity, UUID> {

    Optional<EnrollmentEntity> findByLearnerIdAndCourseId(
        UUID learnerId, UUID courseId);

    List<EnrollmentEntity> findByCourseIdAndStatus(
        UUID courseId, EnrollmentStatus status);
}
```

Các method query được Spring Data JPA suy ra từ tên property của entity; chúng phải khớp với mapping thực. `findByLearnerIdAndCourseId` dùng **property names**, không phải tên cột `learner_id` hay `course_id`. Nếu đổi property mà không cập nhật repository, có thể lỗi lúc khởi tạo bean/query hoặc khi test thực thi.

## 5. Testcontainers: dùng PostgreSQL thật thay vì H2

Testcontainers chạy PostgreSQL trong container được quản lý ở phạm vi test. PostgreSQL có thể dùng host port **động**, vì vậy Spring datasource không nên hardcode `localhost:5432`.

### 5.1. Spring Boot test slice cho JPA

```java
import org.junit.jupiter.api.Tag;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Tag("integration")
@Tag("database")
@Testcontainers
@DataJpaTest(properties = {
    "spring.jpa.hibernate.ddl-auto=validate",
    "spring.flyway.enabled=true"
})
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@ActiveProfiles("test")
class EnrollmentRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void configureDatasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    // @Autowired repository, EntityManager, JdbcTemplate ở ví dụ sau.
}
```

**Điều kiện áp dụng:** cấu hình này giả định project có Spring Data JPA, PostgreSQL JDBC driver, Testcontainers JUnit Jupiter/PostgreSQL, thư viện Flyway cùng migration phù hợp và Java/Spring Boot version tương thích. `spring.flyway.enabled=true` chỉ có tác dụng nếu Flyway hiện diện và auto-configuration hợp lệ. Nếu dùng Liquibase thì cấu hình theo Liquibase; không bật song song hai migration engine một cách vô ý.

### 5.2. Chứng minh database đang dùng thực sự là PostgreSQL

```java
@Autowired JdbcTemplate jdbc;

@Test
void usesActualPostgreSqlDatabase() {
    String databaseProductName = jdbc.execute(
        (ConnectionCallback<String>) connection ->
            connection.getMetaData().getDatabaseProductName()
    );
    assertThat(databaseProductName).isEqualTo("PostgreSQL");
}
```

Đoạn code cần import `JdbcTemplate`, `ConnectionCallback` và JUnit/AssertJ. Metadata cho biết engine mà JDBC đang kết nối tới; nó **chưa** chứng minh migration đúng. Muốn thêm bằng chứng, đọc schema/constraint, thử một câu SQL phụ thuộc PostgreSQL hoặc thực thi các CRUD/constraint tests tương ứng.

### 5.3. Phương án `@ServiceConnection`

Với phiên bản Spring Boot hỗ trợ Testcontainers service connections (ví dụ Boot 3.1+ và có dependency `spring-boot-testcontainers` phù hợp), có thể khai báo:

```java
@Container
@ServiceConnection
static final PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine");
```

Spring Boot có thể tạo connection details từ container được hỗ trợ, thay vì phải tự đăng ký từng thuộc tính bằng `@DynamicPropertySource`. **Hãy chọn một chiến lược kết nối thống nhất** với version/project đang dùng; đừng để nhiều nguồn cấu hình datasource mâu thuẫn nhau.

## 6. Fixture: tạo dữ liệu tiền điều kiện, không tạo sẵn kết quả cần kiểm tra

Một test Create không được tự insert enrollment trong setup rồi kiểm tra nó tồn tại: như vậy test đang kiểm tra **fixture builder**, không phải repository `save`. Fixture phù hợp chỉ chuẩn bị **learner** và **course** làm khóa ngoại.

```java
private UUID learnerId;
private UUID courseId;

@BeforeEach
void seedForeignKeyParents() {
    learnerId = UUID.randomUUID();
    courseId = UUID.randomUUID();

    jdbc.update(
        "INSERT INTO learners(id, email) VALUES (?, ?)",
        learnerId,
        "learner-" + learnerId + "@example.test"
    );

    jdbc.update(
        "INSERT INTO courses(id, code, status) VALUES (?, ?, ?)",
        courseId,
        "course-" + courseId,
        "OPEN"
    );
}
```

### Nguyên tắc cho fixture

- Dùng `UUID.randomUUID()` cho learner, course, enrollment của mỗi test, tránh khóa cố định giữa các lớp.
- Dùng **giá trị phân biệt** để phát hiện map nhầm learner/course.
- Seed ở thời điểm schema đã được migration tạo; không chạy `@BeforeEach` trước context initialization.
- Khi cần dữ liệu đã commit cho HTTP server thread khác, hãy dùng fixture transaction được commit rõ ràng thay vì transaction của test chưa commit.
- Không `TRUNCATE` toàn bảng trong test chạy song song nếu các test dùng chung database.
- Dữ liệu thật của người dùng không được sao chép vào CI fixture; dùng dữ liệu giả và không log secret.

### Dùng `@Sql` khi fixture có cấu trúc phức tạp

Spring TestContext hỗ trợ `@Sql` trước/sau test:

```java
@Sql(
    scripts = "/db/testdata/open-course.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
@Test
void readsSeededCourse() {
    // ...
}
```

Script path ở đây chỉ là ví dụ; user cần tạo resource trong project thực khi triển khai. `@Sql` có thể chạy trong transaction test theo `@SqlConfig` và transaction manager đang dùng. Với API request ở thread khác, fixture cần **được commit** trước khi request; `@SqlConfig(transactionMode = ISOLATED)` có thể phù hợp, nhưng đòi quản lý cleanup riêng. Không giả định `@Sql` mặc định luôn commit.

## 7. C — CREATE: lưu entity và kiểm tra khóa, dữ liệu, constraint

### Mục tiêu

Ta muốn chứng minh `repository.saveAndFlush(...)` tạo đúng một enrollment trên PostgreSQL; database giữ learner/course/status/created_at đúng contract; unique và foreign key áp dụng.

### 7.1. Test tạo bản ghi

Giả sử test class ở mục 5 inject thêm:

```java
@Autowired EnrollmentRepository repository;
@Autowired EntityManager entityManager;
@Autowired JdbcTemplate jdbc;
```

Test method:

```java
@Test
void createPersistsEnrollmentWithCorrectForeignKeys() {
    Instant now = Instant.parse("2027-03-01T09:15:30Z");
    EnrollmentEntity newEnrollment =
        EnrollmentEntity.create(learnerId, courseId, now);

    UUID enrollmentId = newEnrollment.getId();
    repository.saveAndFlush(newEnrollment);

    // Xóa identity map để lần đọc sau không lấy entity đang managed.
    entityManager.clear();

    EnrollmentEntity stored = repository.findById(enrollmentId)
        .orElseThrow();

    assertThat(stored.getLearnerId()).isEqualTo(learnerId);
    assertThat(stored.getCourseId()).isEqualTo(courseId);
    assertThat(stored.getStatus())
        .isEqualTo(EnrollmentStatus.ACTIVE);
    assertThat(stored.getCreatedAt()).isEqualTo(now);

    Integer rows = jdbc.queryForObject(
        """
        SELECT COUNT(*) FROM enrollments
        WHERE id = ? AND learner_id = ? AND course_id = ?
        """,
        Integer.class, enrollmentId, learnerId, courseId
    );
    assertThat(rows).isEqualTo(1);
}
```

Ở `@DataJpaTest`, mặc định test thường chạy **trong transaction được rollback sau method**. `saveAndFlush` đẩy SQL tới PostgreSQL trong transaction, và `entityManager.clear()` giúp test không tự đọc entity từ first-level cache. Nhưng **flush không đồng nghĩa commit**: bài test này chứng minh INSERT, mapping và khả năng đọc trong transaction; chưa chứng minh một request HTTP thực sự commit.

### 7.2. Vì sao không nên chỉ dùng `assertThat(repository.save(entity)).isNotNull()`?

`save(...)` trả về một entity có thể đang được quản lý trong persistence context trước khi SQL được phát xuống DB. Nếu test chỉ assert entity có ID hoặc không null, nhiều lỗi SQL/constraint chưa có cơ hội bộc lộ. `saveAndFlush` làm SQL được flush để bắt lỗi ở thời điểm chủ động.

### 7.3. Foreign key được kiểm tra ở PostgreSQL

Hợp đồng nói enrollment không thể tham chiếu khóa học không tồn tại. Một test có thể thực thi với `courseId` ngẫu nhiên chưa seed, rồi `saveAndFlush`:

```java
@Test
void createRejectsUnknownCourseForeignKey() {
    UUID missingCourse = UUID.randomUUID();
    EnrollmentEntity invalid = EnrollmentEntity.create(
        learnerId, missingCourse, Instant.parse("2027-03-01T00:00:00Z")
    );

    assertThatThrownBy(() -> repository.saveAndFlush(invalid))
        .isInstanceOf(DataIntegrityViolationException.class);

    // Sau lỗi SQL, không tiếp tục query trong cùng transaction:
    // PostgreSQL có thể đánh dấu transaction hiện tại đã failed.
}
```

Ví dụ cần import `DataIntegrityViolationException`, `assertThatThrownBy` và các kiểu liên quan. Việc Spring dịch exception có thể khác theo provider và đường truy cập; khi áp dụng cần xác minh exception cụ thể đúng thực tế. Với PostgreSQL, sau một lỗi constraint trong transaction, **không tiếp tục chạy SQL trên transaction đó** như thể nó vẫn sạch; kết thúc test/rollback và để kịch bản khác có transaction riêng.

### 7.4. Unique constraint: duplicate cùng cặp learner/course

```java
@Test
void createRejectsDuplicateLearnerCoursePair() {
    Instant createdAt = Instant.parse("2027-03-01T00:00:00Z");

    repository.saveAndFlush(
        EnrollmentEntity.create(learnerId, courseId, createdAt)
    );

    EnrollmentEntity duplicate = EnrollmentEntity.create(
        learnerId, courseId, createdAt.plusSeconds(1)
    );

    assertThatThrownBy(() -> repository.saveAndFlush(duplicate))
        .isInstanceOf(DataIntegrityViolationException.class);
}
```

Hai entity có **ID bản ghi khác nhau** nhưng cùng business key. Nếu test lại dùng cùng enrollment primary key, nó có thể chỉ kiểm tra primary key conflict chứ không phải unique constraint trên cặp learner/course.

**Chú ý transaction:** đây là bài test riêng, dừng sau khi quan sát lỗi. Để chứng minh trạng thái cuối sau conflict, nên kiểm tra từ một transaction/kết nối độc lập sau rollback của transaction gây lỗi, hoặc kiểm thử qua service/API với mỗi request có transaction riêng.

## 8. R — READ: không chỉ đọc theo ID

Read có thể sai do tên property, join, filter, sort, pagination, soft delete, tenant condition hoặc cache. Cần kiểm tra cả dữ liệu trả về **và những dữ liệu không được trả về**.

### 8.1. Kiểm tra `findById` và derived query

Ví dụ dùng JDBC tạo enrollment fixture (vì mục tiêu của test này là **đọc**, không phải kiểm tra save):

```java
@Test
void readFindsCorrectEnrollmentByBusinessKey() {
    UUID enrollmentId = UUID.randomUUID();
    Instant createdAt = Instant.parse("2027-03-01T09:15:30Z");

    jdbc.update(
        """
        INSERT INTO enrollments
            (id, learner_id, course_id, status, created_at, version)
        VALUES (?, ?, ?, 'ACTIVE', ?, 0)
        """,
        enrollmentId, learnerId, courseId,
        Timestamp.from(createdAt)
    );

    entityManager.clear();

    EnrollmentEntity byId = repository.findById(enrollmentId)
        .orElseThrow();

    EnrollmentEntity byBusinessKey =
        repository.findByLearnerIdAndCourseId(learnerId, courseId)
            .orElseThrow();

    assertThat(byId.getId()).isEqualTo(enrollmentId);
    assertThat(byBusinessKey.getId()).isEqualTo(enrollmentId);
    assertThat(byBusinessKey.getStatus())
        .isEqualTo(EnrollmentStatus.ACTIVE);
    assertThat(repository.findById(UUID.randomUUID())).isEmpty();
}
```

Đoạn code dùng `java.sql.Timestamp` khi truyền giá trị `TIMESTAMPTZ` và giả định driver/JPA mapping phù hợp. Khi cần so sánh timezone, hãy kiểm tra `Instant` chính xác thay vì dùng giờ local của máy CI.

### 8.2. Read theo điều kiện nghiệp vụ

Với `findByCourseIdAndStatus(courseId, ACTIVE)`:

- Seed ít nhất một enrollment `ACTIVE` của course cần test.
- Seed một enrollment `CANCELLED` của **cùng course**.
- Seed một enrollment `ACTIVE` của **course khác**.
- Assert kết quả **chỉ** chứa enrollment được phép.

Nếu fixture chỉ có một bản ghi ACTIVE duy nhất, một repository method bị quên filter `courseId` có thể vẫn pass. Các bản ghi **đối chứng** giúp test phát hiện thiếu predicate.

### 8.3. Pagination và sorting

Với query phân trang, cần assert:

1. Kích thước page và tổng số bản ghi đúng.
2. Thứ tự có key ổn định, ví dụ `ORDER BY created_at, id`.
3. Page sau không trùng hoặc bỏ sót bản ghi khi dữ liệu không đổi.
4. Không dựa vào thứ tự ngầm của PostgreSQL nếu query thiếu `ORDER BY`.

```java
PageRequest page = PageRequest.of(
    0, 10, Sort.by("createdAt").ascending().and(
        Sort.by("id").ascending()
    )
);

// Dùng repository method trả Page và assert order/page metadata
// sau khi có fixture nhiều bản ghi phù hợp.
```

Đây là mẫu `PageRequest`/`Sort`, không phải lời cam kết rằng `findByCourseIdAndStatus` trong interface ở mục 4 đã có overload phân trang. Muốn dùng thực, khai báo signature `Page<EnrollmentEntity> findByCourseIdAndStatus(UUID, EnrollmentStatus, Pageable)` hoặc query phù hợp.

## 9. U — UPDATE: dirty checking, flush và dữ liệu cuối cùng

Ở JPA, thay đổi một **managed entity** trong transaction có thể được ORM phát hiện và chuyển thành SQL `UPDATE` lúc flush/commit (*dirty checking*). Vì vậy:

- `repository.save(entity)` có thể không phải cách duy nhất tạo SQL update.
- Setter/method thay đổi domain phải được gọi trên entity do repository đọc về.
- Muốn test update thật, cần **flush rồi clear** để lần đọc lại không chỉ là cùng object đang managed.

### 9.1. Test cập nhật trạng thái

```java
@Test
void updateChangesOnlyEnrollmentStatus() {
    Instant createdAt = Instant.parse("2027-03-01T09:15:30Z");
    EnrollmentEntity created = repository.saveAndFlush(
        EnrollmentEntity.create(learnerId, courseId, createdAt)
    );

    UUID enrollmentId = created.getId();
    entityManager.clear();

    EnrollmentEntity managed = repository.findById(enrollmentId)
        .orElseThrow();
    Long versionBefore = managed.getVersion();

    managed.cancel();
    repository.flush();
    entityManager.clear();

    EnrollmentEntity updated = repository.findById(enrollmentId)
        .orElseThrow();

    assertThat(updated.getStatus())
        .isEqualTo(EnrollmentStatus.CANCELLED);
    assertThat(updated.getLearnerId()).isEqualTo(learnerId);
    assertThat(updated.getCourseId()).isEqualTo(courseId);
    assertThat(updated.getCreatedAt()).isEqualTo(createdAt);
    assertThat(updated.getVersion()).isGreaterThan(versionBefore);

    String dbStatus = jdbc.queryForObject(
        "SELECT status FROM enrollments WHERE id = ?",
        String.class, enrollmentId
    );
    assertThat(dbStatus).isEqualTo("CANCELLED");
}
```

Trong ví dụ, `@Version` giúp kiểm tra entity version tăng sau update; cách provider khởi tạo/đọc version cần tương thích với entity. Nếu hệ thống không dùng optimistic locking, bỏ assertion version nhưng vẫn giữ invariant “đúng bản ghi, đúng các trường”.

### 9.2. Lỗi phổ biến khi test update

**Sai lầm:** đọc entity từ repository, đổi field, assert ngay trên cùng instance rồi tuyên bố đã lưu DB.

```java
EnrollmentEntity enrollment = repository.findById(id).orElseThrow();
enrollment.cancel();
assertThat(enrollment.getStatus())
    .isEqualTo(EnrollmentStatus.CANCELLED); // Chỉ chứng minh setter/method!
```

Không có `flush`/readback độc lập, test có thể xanh khi transaction sau đó rollback hoặc mapping update không phát SQL như mong đợi. Để chứng minh bền vững qua transaction, còn phải kiểm tra sau **commit thực** từ một transaction khác.

### 9.3. Kiểm tra trường bất biến

Nếu nghiệp vụ không cho thay `learnerId`, `courseId` và `createdAt` khi cập nhật trạng thái, assert cả ba trường sau update. Một test chỉ assert status có thể bỏ sót bug mapper vô tình ghi đè foreign key hoặc timestamp.

## 10. D — DELETE: xóa vật lý, xóa mềm và khóa ngoại

Ý nghĩa `DELETE` phải được định nghĩa từ hợp đồng dữ liệu:

- **Hard delete:** dòng bị xóa khỏi bảng.
- **Soft delete:** dòng vẫn còn nhưng bị đánh dấu `deleted_at`, `status=DELETED` hoặc tương đương.
- **Cancel:** nghiệp vụ thay trạng thái `ACTIVE → CANCELLED` nhưng không xóa enrollment.

Không áp đặt `repository.deleteById` cho một hệ thống yêu cầu lưu lịch sử/audit. Nếu ứng dụng cho phép hard delete enrollment, bài test có thể viết:

```java
@Test
void deleteRemovesOnlyRequestedEnrollment() {
    Instant now = Instant.parse("2027-03-01T09:15:30Z");

    EnrollmentEntity target = repository.saveAndFlush(
        EnrollmentEntity.create(learnerId, courseId, now)
    );
    UUID targetId = target.getId();

    entityManager.clear();
    repository.deleteById(targetId);
    repository.flush();
    entityManager.clear();

    assertThat(repository.findById(targetId)).isEmpty();

    Integer rows = jdbc.queryForObject(
        "SELECT COUNT(*) FROM enrollments WHERE id = ?",
        Integer.class, targetId
    );
    assertThat(rows).isZero();
}
```

Để test không xóa **nhầm những bản ghi khác**, bổ sung một enrollment đối chứng với cặp learner/course khác, rồi assert đối chứng vẫn còn sau delete.

### Khóa ngoại khi xóa

Nếu enrollment bị tham chiếu bởi bảng `payments` hoặc `access_grants`, PostgreSQL có thể từ chối hard delete nếu foreign key không cho cascade. Nếu dùng `ON DELETE CASCADE` hay JPA cascade, test cần xác nhận **chỉ** những bản ghi con được phép xóa. Không thêm cascade chỉ để test không lỗi; đây là quyết định nghiệp vụ và chính sách giữ dữ liệu.

### Soft delete và repository filter

Nếu ứng dụng dùng soft delete:

1. Tạo bản ghi còn hiệu lực.
2. Gọi phương thức nghiệp vụ/repository đánh dấu xóa.
3. Flush và clear persistence context.
4. Assert row vẫn tồn tại ở DB cùng `deleted_at`/`status` mới.
5. Assert các query repository **phải ẩn** bản ghi đã xóa thì thực sự không trả nó.
6. Kiểm tra cách xử lý unique constraint với các bản ghi mềm xóa nếu người dùng được phép tạo mới.

Một test chỉ `findById(id).isEmpty()` không đủ để chứng minh dữ liệu **được lưu trữ để audit** khi ứng dụng dùng soft delete.

## 11. Flush, clear và commit: ba khái niệm khác nhau

Đây là phần dễ gây test “xanh giả” nhất khi làm CRUD với ORM.

| Khái niệm | Ý nghĩa | Điều **không** bảo đảm |
| --- | --- | --- |
| `persist/save` | Đưa entity vào quản lý hoặc yêu cầu repository lưu | SQL đã được gửi ngay |
| `flush` | Đồng bộ thay đổi trong persistence context thành SQL trong transaction hiện tại | Transaction đã commit |
| `clear` | Detach các entity đang managed khỏi persistence context | Database rollback hoặc xóa state |
| `commit` | Hoàn tất transaction thành công, thay đổi có thể được transaction khác quan sát theo isolation | Message Kafka đã gửi hoặc HTTP bên ngoài thành công |
| `rollback` | Hoàn tác thay đổi database của transaction | Hoàn tác cache, Kafka record, HTTP call đã phát |

### Một dòng thời gian

```mermaid
sequenceDiagram
    participant Test as JUnit @DataJpaTest
    participant EM as EntityManager
    participant DB as PostgreSQL
    Test->>EM: repository.save(entity)
    Note over EM: Entity được managed
    Test->>EM: repository.flush()
    EM->>DB: INSERT/UPDATE trong transaction
    DB-->>EM: SQL thành công / constraint error
    Test->>EM: entityManager.clear()
    Test->>EM: repository.findById(id)
    EM->>DB: SELECT
    DB-->>Test: Bản ghi đọc trong transaction
    Note over Test,DB: @DataJpaTest mặc định rollback sau test method
    Test->>DB: ROLLBACK
```

**Thông điệp:** flush + clear là cách tốt để phát hiện ORM mapping/query lỗi trong một transaction test; nhưng nó không tương đương thử một giao dịch đã commit.

## 12. Transaction của repository test và transaction nghiệp vụ

### 12.1. `@DataJpaTest` thường tự rollback

Spring Boot `@DataJpaTest` thường đánh dấu test là transactional và mặc định rollback sau mỗi method. Điều này đem lại tốc độ, giúp test tự cô lập dữ liệu CRUD trong transaction.

Ưu điểm:

- Fixture SQL/JPA trong test transaction có thể rollback sau method.
- Không cần cleanup bằng `DELETE` cho mọi test nếu chỉ dùng cùng transaction và không có side effect ngoài nó.
- Dễ tái sử dụng PostgreSQL container mà không giữ các bản ghi đã commit.

Giới hạn:

- Không chứng minh application service tự mở/commit transaction.
- Không chứng minh dữ liệu được nhìn thấy bởi HTTP request trên thread khác.
- Không rollback cache singleton, Kafka, request HTTP ngoài process.
- Không bảo đảm toàn bộ SQL helper dùng chung transaction nếu tự mở connection hoặc chuyển thread khác.

### 12.2. Cần test commit thật khi nào?

Khi nghiệp vụ yêu cầu “sau API trả `201`, enrollment đã được commit” hoặc “ghi enrollment và outbox là atomic”, tạo **service/API integration test riêng**:

```java
@Tag("integration")
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class EnrollmentApiDatabaseIT {

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    // PostgreSQL container + datasource test được cung cấp
    // tương tự ví dụ @DynamicPropertySource ở trên.

    @Test
    void postEnrollmentCommitsExactlyOneRow() throws Exception {
        UUID learnerId = UUID.randomUUID();
        UUID courseId = UUID.randomUUID();

        jdbc.update(
            "INSERT INTO learners(id, email) VALUES (?, ?)",
            learnerId,
            "learner-" + learnerId + "@example.test"
        );
        jdbc.update(
            "INSERT INTO courses(id, code, status) VALUES (?, ?, ?)",
            courseId, "COURSE-" + courseId, "OPEN"
        );

        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"learnerId":"%s","courseId":"%s"}
                    """.formatted(learnerId, courseId)))
            .andExpect(status().isCreated());

        Integer rows = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            Integer.class, learnerId, courseId
        );
        assertThat(rows).isEqualTo(1);
    }
}
```

Mẫu này giả định controller/service/schema hoạt động theo hợp đồng và có cấu hình PostgreSQL container trong full-context test class; các import JUnit/Spring được lược bớt. **Không** gắn `@Transactional` lên API test nếu mục tiêu đo commit. Với `MockMvc` đồng bộ, test transaction có thể bao cả service call, khiến DB query đọc dữ liệu chưa commit rồi test tự rollback khi kết thúc. Nếu cần chứng minh network socket, dùng `@SpringBootTest(webEnvironment = RANDOM_PORT)` với HTTP client thật, đồng thời quản lý fixture đã commit.

### 12.3. Rollback service và lỗi ở cuối transaction

Nếu service lưu enrollment rồi ghi outbox trong cùng transaction, cần một bài test lỗi outbox để xác minh **cả hai rollback**. Repository CRUD test riêng không chứng minh điều này.

```text
Given: learner/course hợp lệ, đã commit trong PostgreSQL
When: gọi service/API thật, outbox writer thất bại trước commit
Then:
  - Không có enrollment được commit cho request
  - Không có outbox event được commit cho request
  - Response/lỗi phù hợp hợp đồng nghiệp vụ
```

Chọn failure injection có chủ đích hoặc database constraint thật; đừng mock toàn bộ repository rồi kết luận PostgreSQL rollback. Với PostgreSQL, sau SQL error cần rollback transaction lỗi trước khi tiếp tục assertion ở transaction độc lập.

## 13. Constraint là một phần của CRUD contract

Application validation cần thiết, nhưng database là **tuyến bảo vệ cuối cùng** cho những invariant phải đúng cả khi có concurrency hoặc nhiều đường ghi.

| Ràng buộc | Rủi ro nếu thiếu | Cách kiểm tra |
| --- | --- | --- |
| Primary key | Trùng ID không bị từ chối | Insert hai row cùng `id` trong transaction tách biệt |
| Foreign key | Enrollment mồ côi | Tạo enrollment với `courseId` không tồn tại |
| Unique business key | Ghi danh trùng khi có race | Hai enrollment khác ID, cùng learner/course |
| `NOT NULL` | Row thiếu thuộc tính quan trọng | Insert null bằng JDBC/adapter phù hợp |
| `CHECK` | Status lạ như `UNKNOWN` lọt vào DB | JDBC insert/update với status ngoài tập |
| Precision/scale | Học phí bị làm tròn/mất số lẻ | So sánh `BigDecimal` sau DB readback |
| Index | Truy vấn dưới tải chậm | Kiểm tra schema/index và query plan ở môi trường thích hợp |
| Optimistic lock | Hai cập nhật ghi đè nhau | Hai transaction/entity managers độc lập, kiểm tra conflict |

**Phân biệt kiểm thử constraint với kiểm thử service validation.** Một JPA entity với enum hợp lệ không dễ tạo giá trị status `UNKNOWN` thông qua setter; có thể dùng JDBC insert trực tiếp để thử `CHECK`. Điều này là hợp lệ nếu mục tiêu là **schema constraint**, không phải mapper/service.

### Kiểm tra constraint bằng query metadata

```sql
SELECT conname, contype, pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid = 'enrollments'::regclass
ORDER BY conname;
```

Metadata giúp xác nhận migration tạo constraint mong đợi. Tuy nhiên, metadata test **không thay thế** behavior test như cố tạo duplicate; cả hai bổ sung cho nhau khi schema quan trọng.

## 14. CRUD với quan hệ JPA: lazy loading, cascade và N+1

Ví dụ chính dùng scalar foreign key để dễ nhìn đường SQL. Với mapping quan hệ `@ManyToOne`/`@OneToMany`, test cần bổ sung:

### 14.1. Lazy loading

Một association có thể được cấu hình `LAZY`. Nếu truy cập quan hệ sau khi persistence context/transaction đóng, có thể gặp `LazyInitializationException`. Test chỉ chạy trong transaction `@DataJpaTest` luôn mở có thể **không lộ** lỗi mà API production gặp khi mapper đọc entity ở ngoài transaction.

**Cách kiểm tra:** thực thi service/response mapping trong cùng điều kiện transaction mà API sử dụng, có test full-context khi cần. Không bật `Open Session in View` chỉ để che thiết kế fetch sai nếu production policy không cho phép.

### 14.2. Cascade và orphan removal

Khi lưu/xóa một entity có association:

- Test xác định entity nào được cascade `PERSIST`/`MERGE`/`REMOVE`.
- Không để xóa enrollment vô tình xóa learner hoặc course dùng chung.
- Nếu dùng `orphanRemoval`, thử xóa phần tử khỏi collection rồi flush/clear và kiểm tra đúng row bị xóa.
- So sánh cả state ở DB, không chỉ collection object đang managed.

### 14.3. N+1 query

Một test kiểm tra `findAll` trả đủ 100 enrollment có thể xanh trong khi ORM chạy 101 query do lazy loading từng course. Tính đúng chức năng và hiệu năng truy vấn là hai câu hỏi khác nhau.

Khi cần kiểm soát:

- Dùng `@EntityGraph`, fetch join hoặc projection phù hợp theo use case.
- Quan sát số query/SQL logs trong test có context ổn định, không gộp query setup vào số đếm.
- Tránh ép số query quá cứng với thay đổi provider không thuộc hợp đồng; ưu tiên tiêu chí rõ như không có query theo từng item.

## 15. Optimistic locking và đồng thời ghi dữ liệu

CRUD thực tế thường có nhiều request cập nhật cùng entity. Nếu không có cơ chế kiểm soát, hai transaction có thể cùng đọc `ACTIVE` rồi ghi đè thay đổi của nhau (*lost update*).

### 15.1. `@Version` xử lý gì?

Hibernate có thể dùng câu `UPDATE ... WHERE id = ? AND version = ?` và tăng version khi cập nhật. Nếu hai transaction cập nhật cùng version cũ, transaction đến sau có thể thất bại với lỗi optimistic locking thay vì ghi đè lặng lẽ.

```text
T1 đọc enrollment #E version=0
T2 đọc enrollment #E version=0
T1 đổi status → CANCELLED, commit, version=1
T2 đổi status → ACTIVE, flush/commit với version=0
→ Optimistic lock conflict, không ghi đè bản mới
```

Để kiểm thử đúng, cần **hai transaction độc lập**, ví dụ mở hai `EntityManager` riêng hoặc dùng hai `TransactionTemplate`/HTTP requests tách biệt. Một bài `@DataJpaTest` chỉ đọc và update tuần tự trong cùng transaction không kiểm tra race condition.

### 15.2. Unique constraint dưới concurrent Create

Hai request đồng thời có thể đều chạy `existsByLearnerIdAndCourseId(...)` và cùng thấy chưa tồn tại. Nếu chỉ kiểm tra “check rồi insert” ở service mà không có unique constraint DB, hệ thống có thể tạo trùng.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as PostgreSQL
    A->>DB: SELECT enrollment pair (chưa có)
    B->>DB: SELECT enrollment pair (chưa có)
    A->>DB: INSERT learner/course
    B->>DB: INSERT learner/course
    DB-->>A: Một transaction commit thành công
    DB-->>B: Unique conflict khi insert/commit
```

Sơ đồ là mô hình race; thứ tự lock/insert/commit thực tế do PostgreSQL điều phối. Test concurrency đúng cần mỗi request có transaction riêng, đồng bộ điểm bắt đầu bằng latch/barrier khi cần và assert **cuối cùng chỉ có một row**. Không dựa vào sleep cố định hay ép request A phải luôn thắng.

### 15.3. Isolation level

Các mức `READ COMMITTED`, `REPEATABLE READ` và `SERIALIZABLE` ảnh hưởng dữ liệu transaction có thể nhìn thấy và cách phát hiện xung đột. Đừng thay isolation của toàn datasource chỉ để một test xanh; kiểm tra policy của service và thiết kế database. Khi cần test locking, dùng connection/transaction riêng và timeout hữu hạn để tránh CI treo.

## 16. Dữ liệu bị thiếu: soft delete, tenant và audit

Không phải mọi CRUD đều tác động vào “toàn bộ bảng”:

- **Multi-tenant:** mọi query phải lọc theo `tenant_id`, hoặc database có Row Level Security theo thiết kế.
- **Soft delete:** read query phải loại bỏ bản ghi đã xóa mềm khi contract yêu cầu.
- **Audit:** create/update/delete phải ghi `created_by`, `updated_at`, version hoặc audit event.
- **Trạng thái nghiệp vụ:** có thể cấm xóa khóa học đang có enrollment hiệu lực.

### Test multi-tenant cần fixture đối chứng

```text
Given:
  Tenant A có enrollment E-A
  Tenant B có enrollment E-B
When:
  Tenant A gọi repository/query service theo courseId của mình
Then:
  Chỉ nhận E-A
  Không bao giờ thấy E-B
```

Nếu test chỉ seed một tenant, repository bị quên filter tenant vẫn có thể xanh. Tạo **dữ liệu đối chứng** là một nguyên tắc chung để phát hiện query thiếu predicate.

### Audit sau update/delete

Nếu dùng JPA auditing hoặc database trigger:

1. Seed entity và thời gian/actor có thể kiểm soát.
2. Thực hiện update qua bean/repository thực.
3. Flush/commit theo loại test.
4. Đọc lại `updated_at`, `updated_by` hoặc audit event từ DB.
5. Không dùng giờ hệ thống mặc định với độ chính xác tùy môi trường làm assertion cứng; dùng `Clock` hoặc so sánh theo khoảng hợp lý khi contract cho phép.

## 17. Spring TestContext cache và vòng đời container

Spring TestContext có thể cache `ApplicationContext` để tránh dựng lại EntityManagerFactory, DataSource và migrations. Nhưng container do Testcontainers quản lý theo class có thể dừng khi class kết thúc.

Rủi ro:

1. Class A tạo context kết nối PostgreSQL container A.
2. A kết thúc, container A dừng.
3. Class B có context cache key tương thích và được trả context cũ.
4. Datasource trong context vẫn trỏ port container A, gây `connection refused` hoặc kết nối sai.

**Cần thiết kế vòng đời cùng nhau:**

- Dùng container sống đủ lâu nếu nhiều class thực sự chia sẻ context.
- Hoặc tách context tương ứng với container/config khác nhau; dùng `@DirtiesContext` ở vị trí cần thiết.
- Không dùng `@DirtiesContext` trên mọi test như biện pháp dọn DB: nó tốn chi phí khởi tạo lại context mà không tự xóa các state nằm ngoài context.
- Dữ liệu nghiệp vụ vẫn cần ID/transaction/cleanup riêng, kể cả khi context và container được chia sẻ.

Lưu ý `@DynamicPropertySource` tham gia cấu hình context: nếu một method đăng ký supplier tới container có vòng đời khác qua các lớp, phải đánh giá cẩn thận **cache reuse** và connection details thực tế.

## 18. Cô lập test CRUD mà không đánh đổi tốc độ

### Ba chiến lược thực dụng

| Chiến lược | Khi phù hợp | Hạn chế |
| --- | --- | --- |
| **Rollback transaction của test** | Repository slice với CRUD chạy trong cùng transaction | Không chứng minh commit, không rollback side effect ngoài DB |
| **UUID fixture + cleanup có chọn lọc** | API/service tests cần commit và nhiều test chia sẻ DB | Cần dọn đúng khóa ngoại, tránh va chạm parallel |
| **DB/schema/container riêng** | Test concurrency, migration, destructive SQL, isolation cao | Tốn startup và tài nguyên CI |

Không có một chiến lược nào tối ưu cho mọi loại test. Điều quan trọng là **dữ liệu của một test không làm thay đổi kết quả của test khác**, dù chạy riêng, chạy trong suite, chạy lại hoặc chạy đồng thời.

### Cleanup an toàn

Nếu cần xóa fixture sau một API test đã commit:

```sql
-- Minh họa cleanup theo chính ID của test.
DELETE FROM enrollments WHERE learner_id = :learnerId;
DELETE FROM courses WHERE id = :courseId;
DELETE FROM learners WHERE id = :learnerId;
```

Trong project thực, cleanup phải xét mọi bảng con/outbox, thứ tự foreign key và transaction phù hợp. Không chạy `TRUNCATE enrollments CASCADE` trên một database dùng chung khi test song song; nó có thể xóa dữ liệu của bài khác. Với dữ liệu nhạy cảm, không dùng một DB production làm môi trường cleanup.

### Chạy song song

JUnit Jupiter có thể được cấu hình parallel execution; các test CRUD chia sẻ DB/schema hoặc global cache cần chiến lược rõ:

- Fixture UUID riêng, không dùng ID cố định.
- Không sửa global system property hoặc singleton state mà không hoàn nguyên.
- Không clear toàn cache khi test khác đang kiểm tra cache hit.
- Nếu cần `@ResourceLock` cho tài nguyên trong JVM, nhớ rằng nó **không khóa giữa nhiều JVM/CI runner**.
- Với concurrency test, dùng executor/latch có timeout và không suy luận thứ tự chính xác của các thread.

## 19. Kết nối CRUD với API, outbox và Kafka

CRUD qua repository là bằng chứng ở tầng persistence, nhưng module kiểm thử tích hợp rộng hơn đòi hỏi kiểm tra **đường đi thật** giữa API, service, database, messaging và dependency bên ngoài.

### Từ repository tới HTTP

Nếu service tạo enrollment và outbox trong cùng transaction, hãy thêm một test:

```text
Given: learner + course đã commit trên PostgreSQL test
When: POST /api/enrollments qua MockMvc với principal hợp lệ
Then:
  - HTTP 201 theo API contract
  - Đúng một enrollment ACTIVE trong DB
  - Đúng một outbox EnrollmentCreated theo request/aggregate
  - Không có duplicate hoặc row mồ côi
```

Nếu request JSON sai, test cũng nên chứng minh **không có side effect**: không có enrollment/outbox mới. Một repository CRUD test đơn lẻ không đi qua JSON converter, validation, controller hoặc security.

### Từ outbox tới Kafka

Một row outbox có event payload không chứng minh Kafka đã nhận record. Cần publisher thật + Kafka Testcontainers + consumer probe, assert topic/key/schema/event ID. Với consumer, produce record qua broker và quan sát DB side effect hoặc HTTP stub request sau khi listener xử lý.

### Tác vụ bất đồng bộ

Khi side effect xảy ra sau response, dùng Awaitility/đợi điều kiện:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(accessQueries.countGranted(enrollmentId))
            .isEqualTo(1)
    );
```

Mẫu này cần dependency Awaitility và query service thật; test phải tạo được event/consumer tương ứng. Đừng dùng `Thread.sleep` cứng để suy luận record đã được xử lý. Với negative assertion “không có side effect”, cần tín hiệu message/job đã xử lý xong trước khi kết luận.

## 20. Chẩn đoán lỗi CRUD trên PostgreSQL

| Triệu chứng | Nguyên nhân có thể | Bước điều tra |
| --- | --- | --- |
| Test xanh trên H2, đỏ trên PostgreSQL | Dialect/constraint/kiểu dữ liệu khác | Kiểm tra datasource metadata và migration thật |
| `relation ... does not exist` | Flyway/Liquibase chưa chạy hoặc sai schema | Xem migration history, search path, container DB |
| `column ... does not exist` | Entity mapping và migration lệch | Kiểm tra `@Column`, DDL và query thực |
| `DataIntegrityViolationException` khi Create | Unique/FK/NOT NULL/CHECK violation | Đọc SQLState/constraint name và fixture ID |
| Save pass nhưng dữ liệu không thấy ở test khác | `@DataJpaTest` rollback hoặc chưa commit | Phân biệt flush/clear với commit |
| `LazyInitializationException` khi map response | Đọc lazy relation ngoài session | Kiểm tra fetch plan và transaction boundary |
| Update không thay đổi row | Entity detached, thiếu flush/dirty checking | Kiểm tra entity state, SQL log, readback DB |
| Đọc trả bản ghi “cũ” | First-level cache/second-level cache | `flush/clear` hoặc query độc lập |
| Delete không xóa thật | Soft delete hoặc FK từ bảng con | Kiểm tra contract, SQL và DB state |
| Delete xóa thêm learner/course | Cascade quá rộng | Kiểm tra cascade mapping/DB cascade |
| Duplicate chỉ xảy ra trên CI | Test dùng business key cố định hoặc race | Dùng UUID riêng và constraint DB |
| `OptimisticLockException` | Cập nhật entity version cũ | Kiểm tra concurrent tx và `@Version` |
| Class B bị connection refused | Context cache giữ datasource của container A đã dừng | Đồng bộ lifecycle container/context |
| Test chỉ fail khi chạy suite | Shared state, cleanup toàn cục, context cache | Chạy độc lập/suite, đối chiếu fixture |
| Test không chạy trong CI | Gradle/Maven filter hoặc task thiếu | Kiểm tra test count, tag, build phase |

### Quy trình debug theo từng lớp

1. **Container và datasource:** PostgreSQL đã ready chưa? JDBC URL host/port được lấy từ container hay bị property khác ghi đè?
2. **Migration:** bảng/index/constraint có đúng version không? Đừng để Hibernate tự tạo schema rồi bỏ qua migration.
3. **Fixture:** learner/course có tồn tại và đúng ID? Có test khác dùng chung business key?
4. **Repository mapping:** entity property, enum, cột, association, query derivation và SQL log có khớp không?
5. **Transaction:** thao tác đã flush chưa, đã commit chưa, query đang ở cùng hay khác transaction?
6. **Oracle:** đang đọc đúng ID và so đúng trường không? Có đang tự nhìn object managed?
7. **Suite/CI:** context cache, container lifecycle, parallelism và resource cleanup có ổn định không?

Đọc nguyên nhân sâu nhất trong chuỗi exception thay vì chỉ nhìn “Failed to load ApplicationContext”. Giữ log có correlation ID và SQLState phù hợp, nhưng không in password hoặc secret.

## 21. Bài thực hành: thiết kế bộ CRUD integration test

Giả sử một nhóm có `EnrollmentRepository extends JpaRepository<EnrollmentEntity, UUID>` và migration PostgreSQL như mục 3. Đội ngũ hiện chỉ có test `Mockito.when(repository.findById(...))`, chưa phát hiện migration sai.

### Yêu cầu

Hãy thiết kế ít nhất bảy trường hợp:

| # | Kịch bản | Given | Act | Oracle |
| --- | --- | --- | --- | --- |
| 1 | Create hợp lệ | Learner/course tồn tại | `saveAndFlush` | SQL row đúng learner/course/status |
| 2 | Create FK sai | Course ID không tồn tại | `saveAndFlush` | PostgreSQL từ chối |
| 3 | Create duplicate | Một row cùng business key đã flush | `saveAndFlush` row thứ hai | Unique violation |
| 4 | Read theo key | Nhiều row đối chứng | `findByLearnerIdAndCourseId` | Chỉ đúng row mong đợi |
| 5 | Update trạng thái | Enrollment ACTIVE | `cancel`, flush, clear | Row CANCELLED, foreign keys giữ nguyên |
| 6 | Delete | Target và một row đối chứng | `deleteById`, flush, clear | Target mất, đối chứng còn |
| 7 | Commit ở API | Fixture đã commit | HTTP POST qua service thật | Response và row DB sau request |
| 8 | Atomic failure | Lỗi outbox trong transaction | HTTP/service call | Không có enrollment/outbox partial commit |
| 9 | Concurrency | Hai command cùng learner/course | Hai transaction độc lập | Tối đa một enrollment tồn tại |

### Ba lỗi chủ động cài vào để kiểm tra sức phát hiện

**Lỗi A – lệch cột:** entity map `courseId` sang tên cột không đúng; Hibernate auto DDL có thể che lỗi nếu bật tạo schema, nhưng Flyway + `ddl-auto=validate` hoặc CRUD query thật sẽ lộ.

**Lỗi B – read không đủ filter:** method tìm enrollment chỉ lọc theo `courseId`, bỏ `learnerId`; fixture chỉ một learner có thể không phát hiện, cần ít nhất hai learner đối chứng.

**Lỗi C – test nhầm flush với commit:** test `@DataJpaTest` flush/clear rồi kết luận request HTTP sẽ commit; cần thêm API/service test không bị transaction test bao ngoài.

### Câu hỏi tự đánh giá

1. Repository mock pass có chứng minh SQL và PostgreSQL constraint đúng không?
2. Tại sao cần migration thật thay vì `ddl-auto=create-drop`?
3. `save`, `flush`, `clear` và `commit` khác nhau thế nào?
4. `@DataJpaTest` thường rollback khi nào? Nó có rollback Kafka record không?
5. Vì sao test duplicate phải dùng hai ID bản ghi khác nhau?
6. Một JPA entity đang managed có thể làm query readback “xanh giả” ra sao?
7. Tại sao fixture Read cần các bản ghi đối chứng?
8. Khi xóa enrollment, làm thế nào phát hiện cascade xóa nhầm learner/course?
9. Khi nào cần hai transaction độc lập để test optimistic locking?
10. Vì sao một `@SpringBootTest` + `MockMvc` vẫn chưa chứng minh network gateway hoặc Kafka delivery?
11. Test dùng PostgreSQL container static theo class có thể tương tác xấu với Spring context cache như thế nào?
12. Chiến lược cleanup nào an toàn hơn khi nhiều CI worker chạy cùng database?

## 22. Checklist khi review bài CRUD qua repository thực

- [ ] Ranh giới bài test là repository thật → ORM/JDBC thật → PostgreSQL thật; không nhầm với mock.
- [ ] Có migration thực của ứng dụng và cấu hình tránh Hibernate sinh schema không tương đương.
- [ ] Đã xác nhận JDBC datasource trỏ đúng PostgreSQL Testcontainers.
- [ ] Fixture seed đúng cha của foreign key, có UUID riêng và không tạo sẵn row cần test.
- [ ] Create assert dữ liệu lưu đúng, không chỉ kết quả `save` khác null.
- [ ] Flush chủ động để quan sát constraint/SQL error; clear để tránh first-level cache khi đọc lại.
- [ ] Read có dữ liệu đối chứng để bắt sai filter/sort/tenant/soft delete.
- [ ] Update assert cả trường thay đổi lẫn trường không được đổi; version khi có optimistic locking.
- [ ] Delete assert đúng target và giữ lại row không liên quan; cascade đúng policy.
- [ ] Kiểm tra unique, FK, NOT NULL và CHECK constraint theo hợp đồng.
- [ ] Phân biệt test transaction rollback với transaction service đã commit.
- [ ] Không tiếp tục query trong transaction PostgreSQL đã failed vì constraint violation.
- [ ] Khi kiểm tra concurrent write, dùng transaction độc lập và assertion dựa vào invariant cuối.
- [ ] Có test API/service riêng cho side effect và rollback khi ranh giới nghiệp vụ yêu cầu.
- [ ] Không suy Kafka delivery từ outbox row; có messaging test khi phạm vi cần.
- [ ] Test không phụ thuộc thứ tự; không xóa dữ liệu của test khác khi cleanup.
- [ ] Spring TestContext cache và container lifecycle tương thích giữa các lớp.
- [ ] CI chạy đúng task/tag, lưu test count, logs và kết quả thay vì chỉ thấy “BUILD SUCCESSFUL”.

## 23. Tổng kết

**CRUD qua repository với schema và database thực tế** là bài kiểm chứng đường nối giữa Java entity, Spring Data JPA/JDBC, transaction, migration và PostgreSQL. Để bài test có giá trị, hãy chạy chính schema triển khai trên Testcontainers, seed fixture có chủ đích, thực hiện Create–Read–Update–Delete qua repository thật, dùng `flush`/`clear` và SQL oracle để bắt lỗi mapping/constraint, đồng thời phân biệt rõ trạng thái đã **flush trong transaction** với dữ liệu đã **commit**. Khi phạm vi mở rộng tới API, outbox, Kafka hoặc HTTP adapter, bổ sung test ở đúng ranh giới tương ứng thay vì suy diễn từ repository test. Một chiến lược kết hợp JUnit, Spring TestContext, Testcontainers, transaction độc lập và fixture cô lập giúp phát hiện lỗi persistence trước triển khai, duy trì bộ integration test ổn định và đáng tin cậy trong CI.
