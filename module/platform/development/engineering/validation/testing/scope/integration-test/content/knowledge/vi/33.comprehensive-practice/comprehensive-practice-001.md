# Kiểm chứng repository JPA với database container và migration thật

## 1. Bài thực hành tổng hợp: repository đúng với PostgreSQL thật hay chỉ đúng với mock?

Một nền tảng học tập quản lý **ghi danh khóa học**. Khi học viên đăng ký, service gọi `EnrollmentRepository` để lưu bản ghi trong PostgreSQL. Mỗi học viên chỉ được ghi danh một lần cho cùng khóa học **trong một tenant**. Repository còn phải tìm danh sách ghi danh đúng tenant, trả về thứ tự ổn định, duy trì trạng thái và xử lý cập nhật đồng thời.

Một bài unit test dùng mock repository có thể chứng minh service **đã gọi** `save()`, nhưng không chứng minh:

- SQL thực sự thực thi được trên PostgreSQL.
- Entity JPA khớp với bảng được tạo bởi migration.
- Unique constraint chặn hai ghi danh trùng business key.
- Các cột `UUID`, `TIMESTAMPTZ`, enum và `@Version` được ánh xạ đúng.
- Một query method thật không trả nhầm dữ liệu tenant khác.
- `flush()`/`commit` phát hiện lỗi đúng thời điểm.
- Flyway thực sự chạy migration, chứ không phải Hibernate âm thầm tạo bảng thay.

Trong chương **Thực hành tổng hợp**, ta sẽ xây một bài kiểm thử tích hợp có đường thực thi:

```mermaid
flowchart LR
    J["JUnit Jupiter + Spring Data JPA slice"] --> R["EnrollmentRepository thật"]
    R --> H["Hibernate / EntityManager"]
    H --> JDBC["JDBC + transaction manager"]
    JDBC --> PG[("PostgreSQL Testcontainers")]
    F["Flyway migration V1"] --> PG
    J --> Q["JDBC query / assert sau flush-commit"]
    Q --> PG
```

**Mục tiêu:** kiểm chứng repository bằng **database engine thật và migration thật**. Đây là bài của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, hướng dẫn thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm giữ bộ test ổn định trong CI.

Ở bài này ta **không cần** HTTP server, Kafka hay Redis để chứng minh contract của repository. Không gọi những boundary đó không làm bài test yếu đi **nếu** mục tiêu thực sự là JPA mapping, SQL, constraint, transaction và Flyway. Khi kiểm chứng luồng API → outbox → broker, cần bài integration test ở cấp cao hơn.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt repository integration test với mock/unit test và full API integration test.
2. Cấu hình Spring `@DataJpaTest`, PostgreSQL Testcontainers và Flyway để chạy **DDL thật**.
3. Tạo entity/repository khớp với schema migration, không để Hibernate tự tạo bảng che lỗi.
4. Kiểm tra insert, query, tenant isolation, sorting, constraint, enum và mapping.
5. Hiểu `save()`, `flush()`, `clear()` và `commit`, cũng như vì sao `@DataJpaTest` rollback có giới hạn.
6. Kiểm tra optimistic locking và read visibility bằng các transaction độc lập.
7. Thiết kế fixture riêng, migration versioning, container lifecycle và cleanup an toàn khi CI chạy song song.
8. Thu JUnit/SQL/Flyway/Testcontainers evidence và xác định loại lỗi khi test đỏ.
9. Đưa ra bộ acceptance criteria, bài thực hành và checklist có thể áp dụng cho dự án thật.

## 2. Phạm vi và giới hạn của bài lab

Ta giả định một ứng dụng **Spring Boot 3.x**, **Java 17+**, **Spring Data JPA/Hibernate**, **Flyway**, **PostgreSQL 16** và **Testcontainers 1.x** cho ví dụ về package/class. Phiên bản thực tế phải được đồng bộ theo dependency management của dự án; đặc biệt, Testcontainers 2.x và các phiên bản Spring/Flyway mới có thể thay tên artifact/package/API. Các đoạn code dưới đây minh họa một cấu hình nhất quán, **chưa được biên dịch/chạy trong repository của người học**.

| Thành phần | Thật hay giả lập? | Vì sao? |
| --- | --- | --- |
| Repository interface | **Thật** | Spring Data tạo implementation/proxy từ query methods |
| Entity manager/Hibernate | **Thật** | Kiểm chứng mapping, dirty checking, flush |
| PostgreSQL | **Thật, container riêng** | Kiểm chứng SQL dialect, index, constraint, transaction |
| Flyway | **Thật** | Migration tạo schema như khi ứng dụng khởi động |
| Transaction manager | **Thật** | Kiểm tra commit/rollback và visibility |
| Fixture | **Synthetic**, có ownership | Lặp lại được, không dùng dữ liệu người dùng |
| HTTP/API, Kafka, Redis | Không khởi động trong bài này | Chưa nằm trên ranh giới của repository contract |
| H2 hoặc mocked repository | Không sử dụng làm DB chính | Có thể khác PostgreSQL ở SQL/DDL/locking |
| JUnit/AssertJ | **Thật** | Oracle rõ và báo cáo CI đầy đủ |

Một bài kiểm thử được gọi là integration test không nhất thiết phải dựng **toàn bộ** application. Tập thành phần tối thiểu phải đúng với contract được kiểm chứng. Với repository JPA, đó thường là **JPA provider + driver + PostgreSQL + migrations + transaction manager**.

### Định nghĩa “PASS”

Bài lab được coi là hoàn thành khi bộ test có bằng chứng rằng:

- JDBC DataSource trỏ đến PostgreSQL Testcontainers.
- Flyway `V1` chạy thành công trước khi Hibernate xác minh schema.
- `spring.jpa.hibernate.ddl-auto=validate` phát hiện mismatch thay vì tự tạo/sửa bảng.
- Repository ghi/đọc bản ghi và dùng DB thay vì chỉ trả entity còn trong first-level cache.
- Unique constraint và CHECK constraint được thực thi trên database thật.
- Query lọc đúng tenant và sắp thứ tự ổn định.
- Một test riêng chứng minh dữ liệu **đã commit** nhìn thấy được từ transaction khác.
- Bài test chạy lặp trong CI không phụ thuộc dữ liệu còn sót từ test khác.

## 3. Thiết kế nghiệp vụ và bất biến dữ liệu

Một `Enrollment` chứa:

| Cột | PostgreSQL type | Ý nghĩa |
| --- | --- | --- |
| `id` | `UUID` | Primary key kỹ thuật |
| `tenant_id` | `UUID` | Chủ sở hữu dữ liệu |
| `student_id` | `UUID` | Học viên |
| `course_id` | `UUID` | Khóa học |
| `status` | `VARCHAR(16)` | `PENDING`, `CONFIRMED`, `CANCELLED` |
| `created_at` | `TIMESTAMPTZ` | Thời điểm đăng ký UTC/instant |
| `version` | `BIGINT` | Version cho optimistic locking |

Các bất biến:

1. `id` duy nhất và không null.
2. `tenant_id`, `student_id`, `course_id` không null.
3. Tổ hợp `(tenant_id, student_id, course_id)` là **duy nhất**.
4. `status` chỉ có ba giá trị hợp lệ.
5. `created_at` không null và được lưu với semantics của `Instant`.
6. `version` được Hibernate cập nhật khi entity thay đổi, giúp phát hiện lost update theo optimistic locking.
7. Tìm kiếm phải lọc tenant **trên SQL/query**, không trông cậy vào việc list trên Java sau khi đọc toàn bảng.
8. Đọc danh sách có thứ tự xác định để CI không flaky nếu các rows có timestamp bằng nhau.

### Vì sao unique constraint cần tenant?

Nếu unique key chỉ là `(student_id, course_id)`, hai tenants dùng cùng định danh nghiệp vụ có thể va chạm. Nếu thiếu `student_id`, một khóa học chỉ có thể nhận một học viên. Đây là loại lỗi repository integration test cần phát hiện bằng **constraint thật**, không phải mô phỏng bằng Mockito.

## 4. Cấu trúc bài lab giả định

Ví dụ minh họa các file **sẽ tồn tại trong một dự án thực hành**, không phải hướng dẫn tạo thêm file trong workspace worker:

```text
backend/
  build.gradle.kts
  src/main/java/com/example/enrollment/
    Enrollment.java
    EnrollmentStatus.java
    EnrollmentRepository.java
  src/main/resources/db/migration/
    V1__create_enrollments.sql
  src/test/java/com/example/enrollment/
    EnrollmentRepositoryIT.java
    EnrollmentCommitVisibilityIT.java
  src/test/resources/
    application-integration.yml            (tùy dự án)
```

Tên package và layout là ví dụ. Dự án có thể dùng Maven, Gradle multi-module hoặc đặt integration tests trong source set riêng. **Không được thay đổi task/source set chỉ dựa vào tên file `*IT`:** cần cấu hình JUnit/Gradle discovery tương ứng.

Một phiên lab hữu ích bao gồm cả code, SQL migration, script chạy lại và bảng acceptance criteria ở cuối.

## 5. Khai báo dependencies với Gradle

Với dự án **Spring Boot Gradle plugin có dependency management thích hợp** và Testcontainers 1.x, ý tưởng khai báo:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    implementation("org.flywaydb:flyway-core")

    // Tùy Flyway major version, PostgreSQL database support
    // có thể nằm ở module tách riêng.
    runtimeOnly("org.flywaydb:flyway-database-postgresql")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
}
```

Điểm cần phân biệt:

- `spring-boot-starter-data-jpa` đưa Spring Data JPA, Hibernate và transaction stack vào classpath.
- `flyway-core` điều khiển migrations; với Flyway hiện đại có thể cần thêm database-specific module, phải kiểm tra major version tương thích.
- PostgreSQL JDBC driver cần có trên **test runtime classpath**.
- `junit-jupiter` module của Testcontainers tích hợp JUnit extension với lifecycle `@Container`.
- `postgresql` module của Testcontainers tạo PostgreSQL container và mapped JDBC URL.
- Spring Boot starter test mang theo JUnit Jupiter, AssertJ và test support.
- Các phiên bản thường được quản lý bằng BOM/plugin, nhưng không nên trộn artifacts Testcontainers 1.x với package/API 2.x.
- Với Testcontainers 2.x có thể phải dùng artifact/package khác; kiểm tra documentation của đúng version dự án.

**Không thêm H2 vào bài này** để Spring Test slice tự chuyển sang embedded database. Có H2 trong classpath cũng không phải lỗi nếu có `@AutoConfigureTestDatabase(replace = NONE)` và DataSource được xác nhận là PostgreSQL.

## 6. Migration V1: schema là nguồn sự thật

File giả định `src/main/resources/db/migration/V1__create_enrollments.sql`:

```sql
CREATE TABLE enrollments (
    id          UUID         PRIMARY KEY,
    tenant_id   UUID         NOT NULL,
    student_id  UUID         NOT NULL,
    course_id   UUID         NOT NULL,
    status      VARCHAR(16)  NOT NULL,
    created_at  TIMESTAMPTZ  NOT NULL,
    version     BIGINT       NOT NULL DEFAULT 0,

    CONSTRAINT uk_enrollments_tenant_student_course
        UNIQUE (tenant_id, student_id, course_id),

    CONSTRAINT ck_enrollments_status
        CHECK (status IN ('PENDING', 'CONFIRMED', 'CANCELLED'))
);

CREATE INDEX ix_enrollments_tenant_course_created
    ON enrollments (tenant_id, course_id, created_at, id);
```

### Vì sao có cả constraint và index?

- `PRIMARY KEY` xác định từng row.
- `UNIQUE (tenant_id, student_id, course_id)` chống trùng theo business key ở DB, kể cả khi hai requests race.
- `CHECK` chặn giá trị status không hợp lệ nếu truy cập DB bằng công cụ khác ngoài JPA.
- Index đa cột có thể hỗ trợ query theo tenant/course và sort by created_at/id; việc optimizer thực sự dùng index phụ thuộc dữ liệu và kế hoạch thực thi.
- `@Version` ở entity dùng cột `version` để phát hiện optimistic locking giữa các transactions.

**Migration là nguồn sự thật của schema.** Bài test không để Hibernate `ddl-auto=create` hoặc `update` tự sinh bảng; nếu JPA mapping khác migration, test nên **fail sớm** trong `validate` hoặc khi chạy query.

### Đặt tên migration đúng chuẩn

Flyway mặc định nhận script kiểu `V1__description.sql` ở `classpath:db/migration`. Khi V1 đã được áp dụng ở môi trường dùng chung, **không sửa V1 tùy tiện**: Flyway lưu checksum và có thể báo migration mismatch. Thêm `V2__...` cho thay đổi tiếp theo và kiểm tra upgrade path.

Đừng dùng `CREATE TABLE IF NOT EXISTS` để che việc Flyway chạy sai database hoặc schema. Một container trống tạo theo mỗi class/test suite sẽ làm lộ lỗi migration rõ hơn.

## 7. Entity enum mapping

File giả định `EnrollmentStatus.java`:

```java
package com.example.enrollment;

public enum EnrollmentStatus {
    PENDING,
    CONFIRMED,
    CANCELLED
}
```

Trong entity, `@Enumerated(EnumType.STRING)` lưu tên enum, thay vì thứ tự số (ordinal). Điều này thường dễ bảo trì hơn khi có migration/schema CHECK constraint, nhưng việc **đổi tên enum** vẫn là một thay đổi dữ liệu cần migration tương ứng.

## 8. Entity Enrollment ánh xạ đúng schema Flyway

```java
package com.example.enrollment;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

@Entity
@Table(name = "enrollments")
public class Enrollment {

    @Id
    @Column(name = "id", nullable = false, updatable = false)
    private UUID id;

    @Column(name = "tenant_id", nullable = false, updatable = false)
    private UUID tenantId;

    @Column(name = "student_id", nullable = false, updatable = false)
    private UUID studentId;

    @Column(name = "course_id", nullable = false, updatable = false)
    private UUID courseId;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 16)
    private EnrollmentStatus status;

    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected Enrollment() {
        // JPA requires a public or protected no-arg constructor.
    }

    public Enrollment(UUID id, UUID tenantId, UUID studentId,
                      UUID courseId, Instant createdAt) {
        this.id = Objects.requireNonNull(id);
        this.tenantId = Objects.requireNonNull(tenantId);
        this.studentId = Objects.requireNonNull(studentId);
        this.courseId = Objects.requireNonNull(courseId);
        this.createdAt = Objects.requireNonNull(createdAt);
        this.status = EnrollmentStatus.PENDING;
    }

    public UUID getId() {
        return id;
    }

    public UUID getTenantId() {
        return tenantId;
    }

    public UUID getStudentId() {
        return studentId;
    }

    public UUID getCourseId() {
        return courseId;
    }

    public EnrollmentStatus getStatus() {
        return status;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public long getVersion() {
        return version;
    }

    public void confirm() {
        this.status = EnrollmentStatus.CONFIRMED;
    }

    public void cancel() {
        this.status = EnrollmentStatus.CANCELLED;
    }
}
```

### Những quyết định quan trọng

- Ví dụ **gán UUID trong constructor**, không phụ thuộc database sequence hoặc `@GeneratedValue`; điều này giúp test tạo fixture IDs xác định rõ. Trong dự án thật có thể dùng JPA UUID generator nếu schema phù hợp.
- Hibernate 6 trong Spring Boot 3.x ánh xạ `UUID` và `Instant` vào PostgreSQL với type phù hợp cho tình huống này; cần kiểm chứng bằng test thực tế của phiên bản đang dùng.
- `@Version long` mặc định bắt đầu từ 0 cho entity mới; Hibernate cập nhật version khi entity thay đổi và flush/commit.
- `status` dùng `STRING` để khớp CHECK constraint trong migration.
- `protected` no-arg constructor cho JPA; business constructor yêu cầu các trường không null.
- Không cần expose setter cho `tenantId`, `createdAt` hoặc `id` vì chúng bất biến theo mô hình đơn giản này.
- Vì không khai báo association, test không có N+1 từ entity này; nếu thêm `@ManyToOne`, cần kiểm tra lazy loading, join và query count riêng.
- Với bài này, `version` không phải business counter. Không cho service tự tăng version bằng setter, để Hibernate quản lý.

Nếu muốn chuyển `status` sang một enum value mới, phải bổ sung migration thay CHECK constraint trước khi deploy logic ghi giá trị mới.

## 9. Repository Spring Data JPA thật

```java
package com.example.enrollment;

import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface EnrollmentRepository
        extends JpaRepository<Enrollment, UUID> {

    Optional<Enrollment> findByTenantIdAndStudentIdAndCourseId(
            UUID tenantId, UUID studentId, UUID courseId);

    long countByTenantIdAndCourseId(
            UUID tenantId, UUID courseId);

    List<Enrollment> findByTenantIdAndCourseIdOrderByCreatedAtAscIdAsc(
            UUID tenantId, UUID courseId);
}
```

Các method names được Spring Data phân tích thành query theo tên property entity. Đặc biệt:

- `findByTenantIdAndStudentIdAndCourseId` phải lọc **đủ tenant, student, course**.
- `countByTenantIdAndCourseId` không được đếm bản ghi tenant khác.
- `OrderByCreatedAtAscIdAsc` thêm `id` làm tiebreaker nếu `createdAt` bằng nhau; index trong migration cũng có `(tenant_id, course_id, created_at, id)`.
- Chỉ assert repository method trả kết quả mong đợi là chưa đủ nếu không loại first-level cache: khi test mapping, nên `flush()` rồi `clear()` trước khi đọc lại.

### Không sử dụng mock trong bài này

`@MockBean`/Mockito có chỗ đứng trong unit/service tests, nhưng nếu mock `EnrollmentRepository` thì bài kiểm tra không còn đi qua JPA/Hibernate/PostgreSQL. Một green mock test chỉ chứng minh tương tác giả lập, không kiểm chứng migration/schema/SQL.

## 10. Cấu hình @DataJpaTest và PostgreSQLContainer

Tạo một test class `EnrollmentRepositoryIT`. Với Spring Boot 3.x + Testcontainers 1.x, cấu trúc chính:

```java
package com.example.enrollment;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@DataJpaTest(properties = {
    "spring.jpa.hibernate.ddl-auto=validate",
    "spring.flyway.enabled=true",
    "spring.flyway.locations=classpath:db/migration"
})
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
@Testcontainers
class EnrollmentRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("enrollment_it")
            .withUsername("it_user")
            .withPassword("it_password");

    @DynamicPropertySource
    static void postgres(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired EnrollmentRepository repository;
    @Autowired TestEntityManager entityManager;
    @Autowired JdbcTemplate jdbc;

    // Bổ sung các @Test bên dưới vào cùng class.
}
```

**Vì sao cấu hình này đáng tin hơn H2?**

- `@DataJpaTest` nạp JPA slice thay vì full web application, nên nhanh hơn nhưng vẫn có entity manager và transaction manager thật.
- `@AutoConfigureTestDatabase(replace = NONE)` ngăn test slice thay DataSource bằng embedded database.
- `@Testcontainers` + static `@Container` để JUnit extension khởi động/dừng PostgreSQL container theo lifecycle của class.
- `@DynamicPropertySource` đưa JDBC URL/username/password **thực tế do container cấp** vào Spring context khi khởi tạo.
- `spring.jpa.hibernate.ddl-auto=validate` yêu cầu Hibernate xác minh mapping/schema. Nó **không thay Flyway** bằng cơ chế tạo bảng tự động.
- Khi Flyway ở classpath và được auto-config trong JPA test slice, migration phải được chạy trước khi Hibernate validate schema.
- `TestEntityManager` hỗ trợ `flush` và `clear` để buộc query đọc DB.
- `JdbcTemplate` cho phép kiểm tra metadata/constraint trực tiếp, độc lập với cách repository method ánh xạ dữ liệu.

### Những giới hạn cần hiểu

- Với Spring Boot/Testcontainers versions khác, annotations/package hoặc dependency coordinates có thể khác. Không trộn sample của Testcontainers 1.x với API 2.x.
- Static container có lifecycle class; tránh reuse Spring `ApplicationContext` trỏ tới container đã dừng ở class khác. Cần cấu hình context/container ownership tương thích hoặc `@DirtiesContext` khi thực sự cần.
- JPA slice có thể áp dụng Hibernate naming strategies và tự động scan entity/repository trong package hierarchy. Đặt test ở cùng package hoặc cấu hình scan đúng để tránh “no repository bean found”.
- **Không ghi username/password dùng trong ví dụ vào logs của CI production**; credentials ở đây chỉ dành cho container test disposable.
- Nếu Flyway không nằm trong slice do customization, phải explicitly import/configure migration auto-config trước khi chạy; đừng chữa bằng `ddl-auto=create`.
- `@ServiceConnection` từ Spring Boot Testcontainers là một lựa chọn thay `@DynamicPropertySource` ở các version hỗ trợ; không cần dùng cả hai nếu một cách đã đủ và kiểm chứng.
- Container cần Docker engine sẵn sàng; việc Docker không chạy là **infrastructure/setup failure**, không phải business assertion failure.

## 11. Chứng minh bài test thực sự kết nối PostgreSQL

Đừng dừng ở việc thấy log “container started”. Cần một positive control chạy qua DataSource của Spring:

```java
@Test
void connectsToRealPostgresContainer() {
    String product = jdbc.execute(
        (java.sql.Connection connection) ->
            connection.getMetaData().getDatabaseProductName()
    );

    org.assertj.core.api.Assertions.assertThat(product)
        .isEqualTo("PostgreSQL");

    String database = jdbc.queryForObject(
        "SELECT current_database()", String.class);

    org.assertj.core.api.Assertions.assertThat(database)
        .isEqualTo("enrollment_it");
}
```

Ở đây `JdbcTemplate.execute(ConnectionCallback<T>)` mượn connection từ DataSource Spring đang dùng; thông tin `DatabaseMetaData` đến từ JDBC driver/DB connection thật. Nó không tự chứng minh ứng dụng HTTP dùng cùng DB (đó là scope khác), nhưng chứng minh test repository slice không bị thay bởi H2.

Nếu ví dụ chạy qua Spring DataSource có nhiều routing tenants hoặc `AbstractRoutingDataSource`, cần thêm query `current_schema()` và đối chiếu tenant/schema phù hợp.

## 12. Chứng minh Flyway đã chạy migration

Sau khi Spring context khởi tạo, Flyway tạo bảng lịch sử `flyway_schema_history` ở schema đích (thường `public` trong ví dụ). Tạo test:

```java
@Test
void flywayV1WasAppliedSuccessfully() {
    Long applied = jdbc.queryForObject(
        """
        SELECT COUNT(*)
          FROM flyway_schema_history
         WHERE version = '1' AND success = TRUE
        """,
        Long.class);

    org.assertj.core.api.Assertions.assertThat(applied)
        .isEqualTo(1L);

    Long tables = jdbc.queryForObject(
        """
        SELECT COUNT(*)
          FROM information_schema.tables
         WHERE table_schema = current_schema()
           AND table_name = 'enrollments'
        """,
        Long.class);

    org.assertj.core.api.Assertions.assertThat(tables)
        .isEqualTo(1L);
}
```

**Giới hạn:** tên Flyway history table/schema có thể được cấu hình khác. Nếu dùng schema-per-test, câu query cần trỏ đến đúng schema history/table thay vì mặc định `public`. Câu query metadata kiểm tra bảng tồn tại, nhưng để chứng minh nội dung constraint/index cần các bài test dưới đây hoặc query `pg_catalog`.

### Thử nghiệm lỗi cần có

Trong **môi trường bài lab riêng**, đổi tạm tên cột trong entity hoặc migration thành tên không khớp rồi khởi tạo test context:

- Với `ddl-auto=validate`: context phải báo lỗi schema validation.
- Với `ddl-auto=create`: Hibernate có thể tạo schema khiến test vẫn pass — đó là anti-pattern.
- Khi hoàn tất, khôi phục migration/entity nhất quán; không sửa migration đã phát hành ở môi trường thật.

Mục đích của negative control là chứng minh bài test **không xanh vì schema bị tạo lén**.

## 13. Test vòng đời persist → flush → clear → query

Các method `save()` và `findById()` gọi liên tiếp trong một persistence context có thể đọc lại chính object còn trong first-level cache. Để test mapping thực, cần buộc Hibernate gửi SQL, xóa entity cache cấp 1, rồi query lại:

```java
@Test
void savesAndReloadsEnrollmentFromDatabase() {
    UUID id = UUID.randomUUID();
    UUID tenant = UUID.randomUUID();
    UUID student = UUID.randomUUID();
    UUID course = UUID.randomUUID();
    Instant createdAt = Instant.parse("2026-01-15T08:30:00Z");

    repository.save(new Enrollment(
        id, tenant, student, course, createdAt));

    // Buộc SQL INSERT phát ra trong transaction hiện tại.
    entityManager.flush();

    // Buộc lần tìm tiếp theo nạp từ DB, không từ first-level cache.
    entityManager.clear();

    Enrollment reloaded = repository.findById(id).orElseThrow();

    assertThat(reloaded.getTenantId()).isEqualTo(tenant);
    assertThat(reloaded.getStudentId()).isEqualTo(student);
    assertThat(reloaded.getCourseId()).isEqualTo(course);
    assertThat(reloaded.getStatus())
        .isEqualTo(EnrollmentStatus.PENDING);
    assertThat(reloaded.getCreatedAt()).isEqualTo(createdAt);
    assertThat(reloaded.getVersion()).isZero();
}
```

Để đưa snippet này vào test class đã khai báo, bổ sung imports:

```java
import static org.assertj.core.api.Assertions.assertThat;
import java.time.Instant;
import java.util.UUID;
```

### Điều gì được chứng minh?

- Mapping `UUID`, `Instant`, enum và phiên bản được round-trip qua PostgreSQL.
- SQL INSERT/SELECT thật được thực thi qua Hibernate.
- Dữ liệu đọc lại không chỉ đến từ persistence context.

### Điều gì **chưa** được chứng minh?

- Transaction đã **commit** (ở `@DataJpaTest` mặc định, transaction sẽ rollback sau method).
- Một HTTP request chạy thread khác đọc được fixture chưa commit.
- Query performance ổn khi có hàng triệu rows.
- Thời gian/thứ tự event ngoài DB (Kafka/Redis) đã hoàn tất.

Không gọi `flush()` là “commit”. PostgreSQL vẫn có thể rollback toàn bộ transaction sau đó.

## 14. Kiểm tra tenant isolation bằng repository query thật

Tạo hai tenants, cùng course ID và student ID nếu business model cho phép, rồi query từ tenant A:

```java
@Test
void queryByTenantDoesNotLeakOtherTenants() {
    UUID tenantA = UUID.randomUUID();
    UUID tenantB = UUID.randomUUID();
    UUID student = UUID.randomUUID();
    UUID course = UUID.randomUUID();
    Instant at = Instant.parse("2026-01-15T09:00:00Z");

    Enrollment a = new Enrollment(
        UUID.randomUUID(), tenantA, student, course, at);
    Enrollment b = new Enrollment(
        UUID.randomUUID(), tenantB, student, course, at);

    repository.saveAll(java.util.List.of(a, b));
    repository.flush();
    entityManager.clear();

    assertThat(repository.findByTenantIdAndStudentIdAndCourseId(
            tenantA, student, course))
        .get()
        .extracting(Enrollment::getId)
        .isEqualTo(a.getId());

    assertThat(repository.countByTenantIdAndCourseId(tenantA, course))
        .isEqualTo(1L);
    assertThat(repository.countByTenantIdAndCourseId(tenantB, course))
        .isEqualTo(1L);
}
```

**Lưu ý bảo mật:** test này chứng minh repository query có filter tenant, **không** chứng minh toàn hệ thống thực hiện tenant authorization. Kiểm tra “user tenant A không đọc được tenant B” qua API/security filter cần một bài integration test khác với principal/JWT và policy thật.

Nếu schema có globally unique student IDs theo một quy tắc khác, fixture phải giữ invariant của schema thật, không xóa constraint để test qua được.

## 15. Kiểm tra deterministic ordering và tie-breaker

SQL không đảm bảo thứ tự rows khi không có `ORDER BY`. Ngay cả khi có `ORDER BY created_at`, hai rows có cùng timestamp có thể đổi chỗ giữa runs. Method repository đã khai báo sắp thêm `id`:

```java
@Test
void ordersByCreatedAtThenId() {
    UUID tenant = UUID.randomUUID();
    UUID course = UUID.randomUUID();
    Instant sameTime = Instant.parse("2026-01-15T10:00:00Z");

    UUID lower = UUID.fromString(
        "00000000-0000-0000-0000-000000000001");
    UUID higher = UUID.fromString(
        "00000000-0000-0000-0000-000000000002");

    Enrollment e2 = new Enrollment(
        higher, tenant, UUID.randomUUID(), course, sameTime);
    Enrollment e1 = new Enrollment(
        lower, tenant, UUID.randomUUID(), course, sameTime);

    repository.saveAll(java.util.List.of(e2, e1));
    repository.flush();
    entityManager.clear();

    var rows = repository
        .findByTenantIdAndCourseIdOrderByCreatedAtAscIdAsc(
            tenant, course);

    assertThat(rows)
        .extracting(Enrollment::getId)
        .containsExactly(lower, higher);
}
```

**Cảnh báo về fixture:** `lower` và `higher` là fixed UUIDs chỉ để kiểm tra ordering, **không an toàn nếu nhiều tests dùng chung schema/DB và cùng fixture IDs**. Trong môi trường CI song song, nên dùng schema riêng hoặc tạo hai IDs riêng rồi sắp xếp theo thứ tự UUID thực tế (ví dụ lấy hai `UUID.randomUUID()`, sắp theo comparator) để không trùng giữa tests. Đối với bài này, mỗi test class có container riêng và `@DataJpaTest` rollback nên có thể dùng fixed IDs khi không có test khác đồng thời ghi vào cùng schema.

Khi sử dụng phân trang, cần cùng tiebreaker ở mọi page để tránh bỏ hoặc lặp rows khi timestamp bằng nhau. Nhưng pagination vẫn có thể thay đổi nếu dữ liệu đang concurrent insert; điều đó là bài toán consistency/snapshot riêng.

## 16. Kiểm tra unique constraint trong PostgreSQL

Kiểm tra duplicate business key không nên chỉ mock repository báo `DuplicateEnrollmentException`. Hãy để PostgreSQL thực thi ràng buộc:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import org.springframework.dao.DataIntegrityViolationException;

@Test
void rejectsDuplicateEnrollmentForSameTenantStudentCourse() {
    UUID tenant = UUID.randomUUID();
    UUID student = UUID.randomUUID();
    UUID course = UUID.randomUUID();
    Instant now = Instant.parse("2026-01-15T11:00:00Z");

    repository.saveAndFlush(new Enrollment(
        UUID.randomUUID(), tenant, student, course, now));

    assertThatThrownBy(() -> repository.saveAndFlush(
        new Enrollment(
            UUID.randomUUID(), tenant, student, course, now)))
        .isInstanceOf(DataIntegrityViolationException.class);

    // Sau lỗi constraint, PostgreSQL transaction hiện tại có thể
    // ở trạng thái aborted; KHÔNG tiếp tục query trong test này.
    // @DataJpaTest rollback transaction ở cuối method.
}
```

### Tại sao phải `saveAndFlush`?

`save()` mới đăng ký entity để persist và SQL INSERT có thể chỉ được gửi lúc flush/commit. Nếu assert exception ngay sau `save()` mà không flush, test có thể bỏ lỡ lỗi constraint. `saveAndFlush()` buộc Hibernate gửi SQL trong thời điểm test có thể quan sát.

### Trạng thái transaction sau SQL error

Trong PostgreSQL, sau nhiều loại statement error bên trong một transaction, các statements tiếp theo sẽ báo `current transaction is aborted` cho đến khi rollback. Vì thế test này chỉ assert exception, rồi để test framework rollback. Nếu cần tiếp tục kiểm tra DB sau lỗi, dùng **transaction riêng** cho candidate insert và rollback nó trước khi query ở transaction sạch.

### Đừng khẳng định sai loại exception

Spring Data exception translation thường ánh xạ unique violation thành `DataIntegrityViolationException`. Stack trace có thể chứa `SQLSTATE 23505` từ PostgreSQL. Với các cấu hình/version khác, kiểm tra SQLSTATE/cause bằng helper thay vì cứng nhắc dựa vào message text của driver (có thể đổi theo locale/version).

## 17. Kiểm tra CHECK và NOT NULL ở cấp database

Entity dùng enum nên Java không thể tự tạo `EnrollmentStatus.UNKNOWN`. Tuy vậy, PostgreSQL vẫn cần tự bảo vệ dữ liệu nếu một tiến trình khác ghi bằng JDBC/SQL. Test trực tiếp constraint từ `JdbcTemplate`:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.UUID;
import org.springframework.dao.DataIntegrityViolationException;

@Test
void databaseRejectsUnknownStatus() {
    assertThatThrownBy(() -> jdbc.update(
        """
        INSERT INTO enrollments
            (id, tenant_id, student_id, course_id,
             status, created_at, version)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        UUID.randomUUID(),
        UUID.randomUUID(),
        UUID.randomUUID(),
        UUID.randomUUID(),
        "UNKNOWN",
        Timestamp.from(Instant.parse("2026-01-15T12:00:00Z")),
        0L
    )).isInstanceOf(DataIntegrityViolationException.class);
}
```

Tương tự, có thể thêm test gửi `tenant_id=null` để kiểm tra `NOT NULL`, và test ghi một status hợp lệ để làm positive control.

| Lớp bảo vệ | Ví dụ | Tác dụng |
| --- | --- | --- |
| Constructor Java | `Objects.requireNonNull` | Chặn ngay khi tạo entity |
| Bean Validation (nếu dùng) | `@NotNull` | Chặn khi validation chạy |
| JPA mapping | `@Column(nullable=false)` | Metadata ORM, schema check tùy provider |
| PostgreSQL | `NOT NULL`/`CHECK`/`UNIQUE` | Bảo vệ dữ liệu bất kể client ghi |
| Business service | Course đóng không cho đăng ký | Kiểm tra nghiệp vụ ở layer thích hợp |

Sau lỗi CHECK, PostgreSQL có thể đánh dấu transaction hiện tại `aborted`. Bài test này **không query tiếp** trong cùng transaction mà để `@DataJpaTest` rollback cuối method. Muốn kiểm tra trạng thái sau lỗi, dùng transaction khác đã được rollback/commit đúng cách.

## 18. Test optimistic locking bằng transactions độc lập

`@Version` được thiết kế để ngăn một entity được đọc ở version cũ ghi đè trạng thái version mới đã commit. Cách sai là gọi hai lần `findById` trong **cùng persistence context**: Hibernate có thể trả cùng managed object.

Thêm `PlatformTransactionManager` vào `EnrollmentRepositoryIT` và dùng `TransactionTemplate`. Để các transaction thật sự khác nhau, override test-managed transaction mặc định của `@DataJpaTest`:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.time.Instant;
import java.util.UUID;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;

// Field bổ sung trong EnrollmentRepositoryIT:
@Autowired PlatformTransactionManager transactionManager;

@Test
@Transactional(propagation = Propagation.NOT_SUPPORTED)
void staleVersionCannotOverwriteCommittedChange() {
    TransactionTemplate tx =
        new TransactionTemplate(transactionManager);

    UUID id = UUID.randomUUID();
    UUID tenant = UUID.randomUUID();
    UUID student = UUID.randomUUID();
    UUID course = UUID.randomUUID();

    try {
        tx.executeWithoutResult(status ->
            repository.save(new Enrollment(
                id, tenant, student, course,
                Instant.parse("2026-01-15T13:00:00Z"))));

        // Transaction 1 đọc entity rồi kết thúc.
        Enrollment stale = tx.execute(status ->
            repository.findById(id).orElseThrow());

        // Transaction 2 đổi status và commit -> @Version tăng.
        tx.executeWithoutResult(status ->
            repository.findById(id).orElseThrow().confirm());

        // Transaction 3 cố merge một bản detached dùng version cũ.
        stale.cancel();

        assertThatThrownBy(() ->
            tx.executeWithoutResult(status ->
                repository.saveAndFlush(stale)))
            .isInstanceOf(OptimisticLockingFailureException.class);

    } finally {
        // Vì đã commit, không thể dựa vào rollback của JUnit.
        tx.executeWithoutResult(status -> repository.deleteById(id));
    }
}
```

**Điều kiện:** đây là ví dụ trong Spring Data JPA/Hibernate thông thường. Spring exception translation thường biến stale update thành một subtype của `OptimisticLockingFailureException`; nếu stack cấu hình khác, cần xem cause của `OptimisticLockException` và trạng thái DB. Không so khớp message text của driver.

`@Transactional(propagation=NOT_SUPPORTED)` ngăn JUnit test method bao ngoài bằng một transaction rollback chung. `TransactionTemplate` với propagation mặc định `REQUIRED` sẽ bắt đầu một transaction độc lập mỗi lần gọi và hoàn tất commit/rollback trước khi trả về. Entity `stale` đã detach khi persistence context của transaction thứ nhất đóng.

Không suy diễn rằng test này tái hiện mọi interleaving concurrent HTTP. Nó chứng minh **lost update prevention bằng version check**, chứ chưa kiểm chứng toàn bộ request concurrency.

## 19. Flush và commit là hai mốc khác nhau

```mermaid
sequenceDiagram
    participant T as JUnit/transaction A
    participant H as Hibernate
    participant PG as PostgreSQL
    participant B as Transaction B

    T->>H: repository.save(entity)
    H-->>T: Entity managed
    T->>H: entityManager.flush()
    H->>PG: INSERT trong transaction A
    B->>PG: SELECT cùng ID
    PG-->>B: Chưa thấy uncommitted row
    T->>PG: COMMIT A
    B->>PG: SELECT ở snapshot/transaction mới
    PG-->>B: Row đã commit
```

`@DataJpaTest` thường có transaction quản lý bởi Spring TestContext và **rollback sau mỗi test method**. Điều này lý tưởng cho CRUD test, nhưng không chứng minh dữ liệu đã commit sẽ được HTTP server thread hoặc Kafka consumer nhìn thấy.

Để kiểm chứng commit visibility, dùng một test `NOT_SUPPORTED` với hai `TransactionTemplate` executions:

```java
@Test
@Transactional(propagation = Propagation.NOT_SUPPORTED)
void committedFixtureIsVisibleInAnotherTransaction() {
    TransactionTemplate tx =
        new TransactionTemplate(transactionManager);

    UUID id = UUID.randomUUID();
    UUID tenant = UUID.randomUUID();
    UUID student = UUID.randomUUID();
    UUID course = UUID.randomUUID();

    try {
        tx.executeWithoutResult(status ->
            repository.save(new Enrollment(
                id, tenant, student, course,
                Instant.parse("2026-01-15T14:00:00Z"))));

        Boolean visible = tx.execute(status ->
            repository.findById(id).isPresent());

        assertThat(visible).isTrue();
    } finally {
        tx.executeWithoutResult(status -> repository.deleteById(id));
    }
}
```

Ở đây assertion đọc trong transaction riêng sau commit. Với PostgreSQL `READ COMMITTED`, query mới nhìn thấy dữ liệu đã commit. Các mức isolation hoặc snapshot đã được mở từ trước có semantics khác.

**Không dùng rollback mặc định của test method để dọn dữ liệu đã commit ở transaction khác.** Nếu API/worker/consumer ghi dữ liệu ngoài transaction của test, phải cleanup theo owner ID bằng transaction mới.

## 20. Thời gian: Instant, TIMESTAMPTZ và deterministic fixture

Schema khai báo `created_at TIMESTAMPTZ NOT NULL`, entity ánh xạ `Instant`. Trong các test, dùng `Instant.parse("...Z")` cố định thay vì gọi `Instant.now()` nhiều lần rồi so gần đúng đến nanoseconds.

- `TIMESTAMPTZ` biểu diễn thời điểm có thể chuẩn hóa trên timeline; cách render theo timezone/session không phải thuộc tính business của `Instant`.
- `now()` của PostgreSQL gắn với thời điểm bắt đầu transaction, không giống `Clock.fixed` của ứng dụng.
- Migration ví dụ **không đặt default `now()`**, nên Java phải truyền `createdAt` khi INSERT.
- Nếu production thay sang database-generated timestamps, cần sửa migration và mapping tương ứng rồi kiểm thử đó là một contract khác.
- Sorting theo timestamp cần tiebreaker ID vì nhiều rows có thể cùng một instant.

Khi test kiểm tra thời gian hết hạn/TTL của Redis, Kafka hoặc broker khác, không thể chỉ advance Java `Clock`; đó không còn là bài repository JPA và cần giữ dependency clock đúng phạm vi.

## 21. Pagination và tính xác định của query

Repository có thể bổ sung:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

Page<Enrollment> findByTenantIdAndCourseId(
        UUID tenantId, UUID courseId, Pageable page);
```

Khi gọi, dùng thứ tự ổn định:

```java
var request = org.springframework.data.domain.PageRequest.of(
    0, 20,
    org.springframework.data.domain.Sort.by(
        org.springframework.data.domain.Sort.Order.asc("createdAt"),
        org.springframework.data.domain.Sort.Order.asc("id")
    )
);

var page = repository.findByTenantIdAndCourseId(
    tenantId, courseId, request);
```

Ví dụ trên yêu cầu thêm method vào interface `EnrollmentRepository`; không phải method được tạo tự động nếu chưa khai báo.

Nên assert `totalElements`, content chỉ thuộc tenant/course, thứ tự theo `createdAt` rồi `id` và việc không trả duplicate khi có query join sau này. `ORDER BY created_at` đơn độc không đảm bảo thứ tự của các rows có timestamp bằng nhau.

**Không assert PostgreSQL luôn dùng Index Scan trên 3 rows.** Optimizer có thể đúng khi chọn Sequential Scan; query performance cần dữ liệu khối lượng đại diện và phép đo kế hoạch/latency riêng.

## 22. Migration evolution: V1, V2 và đường upgrade

Repository test với DB trắng chỉ chứng minh **clean bootstrap**. Một ứng dụng có dữ liệu cũ còn cần **upgrade path**.

Ví dụ migration tiếp theo:

```sql
-- V2__add_cancel_reason.sql
ALTER TABLE enrollments
    ADD COLUMN cancel_reason VARCHAR(255);
```

Nếu cần thêm `NOT NULL` vào cột mới trên bảng đang có rows, phải có chiến lược default/backfill hoặc nhiều bước migration trước khi siết constraint. Không sửa `V1__create_enrollments.sql` đã chạy ở môi trường thực: Flyway kiểm tra version/checksum và có thể fail.

| Mục tiêu | Dữ liệu ban đầu | Bằng chứng |
| --- | --- | --- |
| Clean bootstrap | PostgreSQL container trống | Flyway V1+V2, JPA validate, CRUD pass |
| Upgrade from V1 | Schema V1 có committed rows | V2 không làm mất dữ liệu, mapping mới hoạt động |
| Không bỏ sót migration | Thiếu file V2 | Hibernate validate fail nếu entity đòi cột mới |
| Checksum bảo toàn | V1 từng áp dụng | Flyway detect script bị thay đổi |
| Backfill dữ liệu cũ | Rows cũ không có cột mới | SQL transform đúng trước khi thêm NOT NULL |

**Không gọi `flyway repair` vô điều kiện chỉ để CI xanh**. Sửa history/checksum thiếu kiểm soát có thể che migration drift trong production.

## 23. Cô lập fixture và tránh nhiễu giữa CI shards

Một `PostgreSQLContainer` static per test class tạo DB riêng, nên rất phù hợp để thử migration từ trạng thái trắng. Nhưng suite lớn có thể muốn chia sẻ một container:

| Thiết kế | Chi phí | Điều kiện an toàn |
| --- | --- | --- |
| Container riêng per class | Startup nhiều, isolation mạnh | Context không dùng container sau khi stop |
| Container per suite + schema per class | Startup ít hơn | Flyway/schema/currentSchema đúng; cleanup theo owner |
| Container per suite + business IDs riêng | Nhanh cho CRUD tests | Không destructive DDL, không TRUNCATE shared |
| Container per CI job | Tách giữa jobs | Phù hợp quota CPU/RAM và startup |
| Serialization migration trên shared DB | Ít resource hơn | Lock/điều phối áp dụng trên tất cả jobs |

Bộ test rollback mỗi method vẫn có thể gây ảnh hưởng nếu DDL/Flyway dùng chung schema, nếu test thực hiện global reset hoặc nếu pool/context sống lâu hơn container. Khi cần state đã commit, tạo unique test IDs, dọn đúng chúng sau các công việc background đã dừng.

**Không dùng** `TRUNCATE CASCADE`, `DROP SCHEMA public` hoặc `DELETE` không filter trong suite có tests chạy song song.

## 24. Spring TestContext cache và Testcontainers lifecycle

`@Testcontainers` quản lý lifecycle `@Container` của một class. Spring TestContext có thể **cache ApplicationContext** giữa nhiều test classes nếu cấu hình được coi tương đương. Nếu class A stop PostgreSQLContainer, nhưng class B reuse context còn giữ JDBC URL của A, B có thể fail `Connection refused`.

Các lựa chọn:

1. Giữ container sống theo suite/context dùng chung, tách schema/business IDs theo test owner.
2. Với container per class, đảm bảo context không bị reuse sau khi container đóng; dùng `@DirtiesContext(classMode = AFTER_CLASS)` khi cần và chấp nhận startup overhead.
3. Dùng `@ServiceConnection` trên Spring Boot version hỗ trợ, nhưng quản lý lifecycle/ownership vẫn cần rõ.
4. Không thay field static namespace/JDBC URL sau khi DataSource/Hikari pool được khởi tạo.
5. Theo dõi logs thực tế: container startup, Flyway migration, Hibernate validation, test execution rồi shutdown.

Testcontainers giúp đảm bảo dependency là PostgreSQL thật; nó không tự bảo đảm fixture rỗng nếu container reuse giữa runs hoặc nếu migration chạy vào schema khác.

## 25. Khác biệt giữa lỗi setup và lỗi assertion

| Triệu chứng | Nguồn nghi ngờ | Cách xác minh |
| --- | --- | --- |
| Docker unavailable/image pull fail | Runner/registry | Testcontainers logs, Docker daemon |
| `Failed to configure DataSource` | JDBC driver/properties | Runtime classpath, URL, replace NONE |
| JDBC metadata nói H2 | Test slice thay DB | `@AutoConfigureTestDatabase` và config |
| Flyway checksum mismatch | V1 bị đổi sau khi áp dụng | `flyway_schema_history` |
| Hibernate missing table/column | Migration chưa chạy/sai schema | `ddl-auto`, currentSchema, Flyway logs |
| `permission denied for schema` | DB role không đủ quyền DDL | Container/schema role |
| Duplicate-key error | Business constraint/fixture collision | SQLSTATE 23505 + IDs |
| `current transaction is aborted` | Bắt SQL error rồi tiếp tục query | Rollback, transaction scope |
| Stale-version test không fail | Dùng chung persistence context | Separate transactions/detached entity |
| Test trả row tenant khác | Sai repository predicate | Generated SQL, method parameters |
| Class sau connection refused | Spring cached stale context | Container/context lifetime |
| Sort flaky | ORDER BY thiếu tiebreaker | SQL, createdAt/id |
| Test tự pass khi migration thiếu | Hibernate tự tạo schema | Effective `ddl-auto` |

Triage theo thứ tự: Docker → DataSource → Flyway → Hibernate validation → fixture/transaction → SQL/constraint → assertion. Nếu context không khởi tạo, chưa có bằng chứng repository logic sai. Không chữa setup bằng cách bỏ migration hoặc thay PostgreSQL bằng H2.

## 26. Quan sát SQL và kiểm tra schema metadata

Có thể bật tạm các logger trong test profile:

```properties
spring.jpa.show-sql=true
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
logging.level.org.flywaydb=INFO
```

Chỉ bật bind-value logging với **dữ liệu synthetic**, vì query parameters có thể chứa dữ liệu nhạy cảm; CI artifacts cần masking/retention theo chính sách.

Những SQL truy vấn chỉ đọc hữu ích:

```sql
SELECT current_database();
SELECT current_schema();

SELECT installed_rank, version, description, success
FROM flyway_schema_history
ORDER BY installed_rank;

SELECT conname, contype
FROM pg_constraint
WHERE conrelid = 'enrollments'::regclass;

SELECT indexname, indexdef
FROM pg_indexes
WHERE tablename = 'enrollments';
```

Nếu Flyway dùng schema khác `public`, phải fully-qualify đúng table/history schema. Đừng dùng log “migrations complete” như bằng chứng duy nhất; positive controls ở phần 11–12 giúp xác nhận DataSource và history từ chính kết nối test sử dụng.

## 27. Ma trận bằng chứng: assertion nào chứng minh điều gì?

Một lỗi bảo trì thường gặp là dùng **assertion đúng cú pháp nhưng kết luận quá mức**:

| Phép kiểm tra | Bằng chứng được xác lập | Chưa chứng minh |
| --- | --- | --- |
| `verify(mockRepo).save(...)` | Service gọi một mock method | ORM, SQL, constraint, migration |
| `repository.save(entity)` không lỗi | Entity được đưa vào persistence context | Đã INSERT/commit |
| `repository.saveAndFlush(entity)` | SQL write đã gửi xuống DB trong transaction | Transaction đã commit |
| `flush + clear + findById` | Round-trip qua PostgreSQL ở transaction đó | Server thread khác thấy dữ liệu |
| Flyway history + Hibernate `validate` | DDL migrations đã chạy và mapping cơ bản khớp | Mọi business query đúng |
| JDBC metadata `PostgreSQL` | Test dùng đúng database engine | HTTP application dùng cùng DB |
| PostgreSQL `UNIQUE`/`CHECK` violation | Constraint được DB thực thi | Service trả đúng HTTP error |
| Read từ transaction mới sau commit | Committed data visible | Background consumer đã xử lý |
| Detached stale `@Version` + save fail | ORM/DB bảo vệ update theo version | Mọi concurrency interleaving đều an toàn |
| Query lọc hai tenants | Repository predicate phân vùng đúng | Authorization của API/JWT đúng |
| `EXPLAIN` trên dữ liệu nhỏ | Kế hoạch với dataset đó | Hiệu năng ở sản lượng thực |

Một test repository JPA phải trả lời chính xác: **lớp tích hợp nào đã được chạy thật, trạng thái nào được quan sát, ở mốc transaction nào?** Tránh câu “mọi thứ đã được tích hợp đúng” nếu chỉ kiểm tra hai method CRUD.

## 28. Chạy bài lab trên local và CI

Ví dụ command cho dự án Gradle có task `:backend:integrationTest`:

```bash
./gradlew :backend:integrationTest \
  --tests 'com.example.enrollment.EnrollmentRepositoryIT' \
  --stacktrace
```

Trên Windows PowerShell:

```powershell
.\gradlew.bat :backend:integrationTest --tests "com.example.enrollment.EnrollmentRepositoryIT" --stacktrace
```

**Đây là ví dụ**, không phải lệnh đã được chạy trên workspace. Nếu dự án chỉ định `src/test` chạy trong task `:backend:test`, hãy dùng đúng task đó; tên class có hậu tố `IT` không tự tạo một Gradle task.

### Cấu hình Gradle task phải rõ ràng

Nếu đã khai báo một `integrationTest` task và tests nằm ở source set `test`, có thể kiểm tra filter của task chọn đúng `*IT`. Một Kotlin DSL snippet minh họa khi task **đã tồn tại**:

```kotlin
import org.gradle.api.tasks.testing.Test

tasks.named<Test>("integrationTest") {
    useJUnitPlatform()
    maxParallelForks = 1
    // Chỉ thêm include/exclude filters nếu test inventory
    // và CI shard manifest đã được dự án thiết kế rõ.
}
```

Nếu dự án dùng Gradle JVM Test Suite plugin hoặc riêng `src/integrationTest`, source set/classpath có thể được khai báo khác. Không copy snippet mà bỏ qua thực tế của build script.

### CI runner cần gì?

- Docker engine chạy được Testcontainers.
- JDK và Gradle wrapper đúng version.
- PostgreSQL container image có major version đúng; pin image digest nếu yêu cầu tái hiện nghiêm ngặt.
- Không cần PostgreSQL service cố định ngoài container của bài.
- Giới hạn `maxParallelForks` và số CI shards theo Docker RAM/CPU.
- Fixture có unique IDs, container/context lifecycle không stale.
- Migration chạy trên DB/schema thuộc test owner.
- JUnit XML và Flyway/Testcontainers logs vẫn được lưu khi job fail.
- Một test filter match 0 test phải được nhận diện, không xem exit 0 là PASS.

### Execution record mẫu

```yaml
module: VALIDATION_TESTING_SCOPE_INTEGRATION_TEST
testClass: com.example.enrollment.EnrollmentRepositoryIT
task: ":backend:integrationTest"
sourceCommit: "<actual-sha>"
jdk: "<test-toolchain-version>"
springSlice: "@DataJpaTest"
postgresImage: "<actual-version-or-digest>"
flywayMigration: "V1__create_enrollments.sql"
hibernateDdlAuto: "validate"
fixtureStrategy: "unique UUIDs per method"
containerOwner: "test class"
junitXmlArtifact: "<actual-report-path>"
secretValuesRecorded: false
```

Giữ đúng commit, Gradle task, selectors và container image ref khi cần tái hiện CI-only failure. Không copy mapped JDBC port/host của CI sang local; `@DynamicPropertySource` lấy endpoint do Testcontainers cấp mới.

## 29. Bài thực hành A: chạy repository với migration thật

### Kịch bản

Nhóm phát triển muốn xác minh: “Một học viên không được ghi danh hai lần vào cùng một khóa học trong một tenant; hai tenants khác nhau có thể dùng cùng student/course IDs; dữ liệu có thể truy vấn chính xác bằng repository.”

Các bước:

1. Tạo project Spring Boot có Spring Data JPA, Flyway và PostgreSQL driver.
2. Chọn phiên bản Spring Boot/Testcontainers tương thích, bảo đảm API imports khớp version.
3. Tạo `V1__create_enrollments.sql` có PK, UNIQUE, CHECK, index và version như phần 6.
4. Tạo `EnrollmentStatus`, `Enrollment` và `EnrollmentRepository`.
5. Tạo `EnrollmentRepositoryIT` dùng `@DataJpaTest`, `@Testcontainers` và `@DynamicPropertySource`.
6. Cấu hình `@AutoConfigureTestDatabase(replace = NONE)`.
7. Bật `spring.jpa.hibernate.ddl-auto=validate` và Flyway migrations.
8. Chạy positive control: JDBC metadata trả `PostgreSQL`, database name đúng.
9. Query Flyway history: V1 thành công; kiểm tra bảng từ `information_schema`.
10. Tạo enrollment fixture với UUIDs riêng; gọi `save`, `flush`, `clear`, `findById`.
11. Assert `UUID`, `Instant`, enum, version và status round-trip.
12. Tạo hai tenants; verify query không trả data của tenant khác.
13. Kiểm tra deterministic ordering với hai rows cùng `createdAt`.
14. Test duplicate business key trả database constraint violation.
15. Test invalid status qua JDBC chứ không qua enum Java.
16. Test stale version bằng transactions riêng, đảm bảo cleanup committed row.
17. Thu JUnit XML, Flyway migration log và JDBC metadata làm bằng chứng.

### Bài thực hành B: cố ý làm sai từng boundary

Thực hiện chỉ trong **database container disposable**, rồi khôi phục source code sau mỗi lần thử:

| Thay đổi chủ đích | Kỳ vọng khi test có chất lượng |
| --- | --- |
| Bỏ file Flyway V1 khỏi classpath | Context/schema validation fail |
| Đổi tên cột `created_at` trong entity nhưng không migration | Hibernate validation hoặc SQL fail |
| Bỏ điều kiện `tenantId` trong repository query | Tenant isolation test fail |
| Bỏ UNIQUE khỏi migration mới ở DB test | Duplicate insert không bị chặn, negative test fail |
| Bỏ CHECK status khỏi migration mới | JDBC invalid-status test fail |
| Chỉ gọi `save` và assert exception ngay | Có thể chưa flush nên phép đo yếu đi |
| Đổi `ddl-auto=validate` thành `create` | Test có nguy cơ che thiếu migration |
| Bật embedded H2 replacement | JDBC metadata positive control fail |
| Dùng chung persistence context cho hai “versions” | Optimistic lock test không còn kiểm tra stale data |
| Dừng container trước khi cached context hết dùng | Test class sau có thể connection refused |
| Dùng `TRUNCATE` trên shared DB | Test khác có thể mất fixture |

**Nguyên tắc:** sau mỗi thay đổi cần phân biệt *failure đúng vì hợp đồng bị vi phạm* với *failure mới do setup không chạy*. Một test chỉ báo `Connection refused` không chứng minh constraint đúng hay sai.

### Bài thực hành C: triển khai migration V2 và upgrade

1. Thêm một cột nullable `cancel_reason` bằng `V2__add_cancel_reason.sql`.
2. Cập nhật entity (nếu cần đọc/ghi cột đó).
3. Chạy clean bootstrap trên PostgreSQL container trống với V1+V2.
4. Tạo database chỉ ở V1, ghi committed fixtures, sau đó chạy Flyway V2.
5. Kiểm tra rows cũ còn đúng và column mới có giá trị mong đợi.
6. Nếu cần NOT NULL, thiết kế migration backfill rồi mới áp constraint.
7. Ghi nhận Flyway history/checksum, JDBC metadata và repository assertions.
8. Giải thích vì sao bài clean bootstrap không thay thế bài upgrade có dữ liệu lịch sử.

## 30. Ma trận Given–When–Then

| Given | When | Then |
| --- | --- | --- |
| PostgreSQLContainer đã ready | Spring JPA slice tạo context | Metadata JDBC là PostgreSQL |
| Database trống | Flyway V1 chạy | Bảng/index/constraints được tạo |
| Entity và V1 khớp | Hibernate `ddl-auto=validate` | Context khởi tạo |
| Entity khai báo cột chưa migrate | Hibernate validate | Context fail, không tự tạo bảng |
| Enrollment mới | Save, flush, clear, load | Mọi trường round-trip chính xác |
| Hai tenants có cùng student/course IDs | Query theo tenant A | Không trả row B |
| Hai rows cùng timestamp | Query OrderByCreatedAtAscIdAsc | Thứ tự ổn định |
| Cùng tenant/student/course | Ghi hai rows khác ID | UNIQUE constraint chặn row thứ hai |
| Khác tenant | Ghi student/course trùng | Được phép theo UNIQUE trong migration |
| Status không hợp lệ | JDBC INSERT | CHECK chặn dữ liệu |
| Tenant null | JDBC INSERT | NOT NULL chặn dữ liệu |
| Một entity chỉ flush, chưa commit | Transaction khác đọc | Không thấy uncommitted data |
| Fixture đã commit | Transaction mới đọc | Thấy dữ liệu |
| Detached entity version cũ | Transaction mới đã update | Stale merge bị từ chối |
| Test method rollback | Kết thúc method | Rows của transaction đó được rollback |
| Một worker/HTTP request tự commit | Test method rollback | Không tự rollback worker transaction |
| Flyway history sai | Context bootstrap | Báo migration mismatch |
| Spring context reuse endpoint cũ | Container đã stop | Phát hiện stale lifecycle setup |
| Không có Docker | Testcontainers start | Infrastructure failure rõ |
| V1 data có sẵn | Flyway nâng lên V2 | Rows cũ được giữ đúng |
| Nhiều CI shards | Chạy tests có owner riêng | Không collision dữ liệu/cleanup |

## 31. Các lỗi người học thường mắc

### Lỗi 1 — Test repository bằng Mockito nhưng gọi là integration test

`verify(repository).save(...)` chỉ kiểm tra cách service tương tác với mock. Nó không phát SQL, không kiểm chứng Flyway và không thử constraint. Giữ mock cho unit tests, còn bài lab JPA phải dùng repository implementation thật.

### Lỗi 2 — Dùng H2 vì `@DataJpaTest` mặc định tự chọn

Nếu slice auto-replace DataSource bằng embedded database, Hibernate/SQL semantics có thể khác PostgreSQL. Thêm `replace=NONE` và kiểm tra JDBC metadata bằng test positive control.

### Lỗi 3 — Để Hibernate create/update schema

Làm vậy migration thiếu bảng/cột vẫn có thể được ORM bù. Với bài kiểm tra Flyway, chọn `ddl-auto=validate` để source of truth là migration thật.

### Lỗi 4 — Đọc object từ first-level cache rồi tưởng DB đã lưu

`repository.save` sau đó `findById` trong cùng context có thể trả managed entity. Thử `flush`/`clear` rồi mới query để kiểm tra round-trip.

### Lỗi 5 — Bắt constraint violation quá sớm

Nếu SQL chỉ phát ở flush/commit, `assertThrows` quanh `save` có thể không thấy lỗi. Dùng `saveAndFlush` hoặc `entityManager.flush`.

### Lỗi 6 — Tiếp tục SELECT trong transaction đã lỗi

PostgreSQL có thể báo `current transaction is aborted`. Dừng và rollback transaction, sau đó query bằng transaction mới.

### Lỗi 7 — Dùng cùng transaction để giả lập hai người cập nhật

Hai `findById` trong cùng persistence context thường không tạo stale copies. Sử dụng detached entity và transactions độc lập cho optimistic locking.

### Lỗi 8 — Cho rằng rollback test dọn mọi dữ liệu

Các commits của HTTP server, Kafka consumer, `TransactionTemplate` hoặc background worker không bị rollback bởi test thread. Dọn resource owner bằng transaction riêng.

### Lỗi 9 — Static container dừng trước cached context

Spring context giữ DataSource đến port cũ; class sau fail ngẫu nhiên. Đồng bộ lifecycle hoặc làm context không reuse sai.

### Lỗi 10 — Test ordering không có tiebreaker

PostgreSQL không cam kết thứ tự rows tự nhiên. Sắp `createdAt` và `id` để test có oracle ổn định.

## 32. Câu hỏi tự đánh giá

1. JPA repository integration test khác unit test mock repository ở boundary nào?
2. Vì sao Flyway phải là nguồn sự thật thay vì Hibernate `ddl-auto=create`?
3. `@DataJpaTest` khác `@SpringBootTest` ở mức khởi tạo Spring context như thế nào?
4. Vai trò của `@AutoConfigureTestDatabase(replace=NONE)` là gì?
5. `@DynamicPropertySource` nhận JDBC URL từ PostgreSQLContainer khi nào?
6. Chứng cứ nào xác nhận DataSource thật sự dùng PostgreSQL?
7. Có thể chứng minh Flyway chạy chỉ bằng việc bảng tồn tại không?
8. Vì sao nên query `flyway_schema_history` và đối chiếu `ddl-auto`?
9. `save`, `flush` và `commit` khác nhau như thế nào?
10. Vì sao `clear` giúp phát hiện sai mapping khi round-trip?
11. Unique constraint trong bài có những cột nào và vì sao?
12. Vì sao tenant isolation ở repository không tự chứng minh API authorization?
13. Lỗi xảy ra khi nào nếu duplicate entity chỉ được `save` nhưng chưa flush?
14. Vì sao PostgreSQL transaction có thể bị aborted sau DB constraint violation?
15. Một test vừa bắt lỗi DB vừa query lại cần tách transactions như thế nào?
16. `@Version` của Hibernate kiểm soát điều gì?
17. Vì sao hai lần đọc cùng entity trong một persistence context chưa kiểm thử optimistic locking?
18. `@Transactional(propagation=NOT_SUPPORTED)` trên test method hỗ trợ bài thử committed state ra sao?
19. Vì sao rollback của `@DataJpaTest` không rollback HTTP worker thread?
20. `Instant` và `TIMESTAMPTZ` cần kiểm tra yếu tố timezone nào?
21. Vì sao `ORDER BY created_at` có thể không ổn định?
22. Tại sao optimizer không nhất thiết dùng index trên bảng có vài rows?
23. Test clean bootstrap khác test nâng cấp V1 → V2 như thế nào?
24. Vì sao không sửa migration V1 đã được triển khai ở môi trường khác?
25. Khi nào nên dùng PostgreSQLContainer riêng và khi nào dùng schema riêng?
26. Vì sao cached Spring context có thể bị stale JDBC URL?
27. Những trường hợp nào chứng tỏ test thất bại vì hạ tầng, không phải repository logic?
28. CI artifact nào giúp tái hiện lỗi schema migration trên máy cá nhân?
29. Tại sao bài lab này chưa cần Kafka/Redis dù module là integration testing?
30. Khi nào bài test cần mở rộng đến API/service để kiểm chứng thêm contract khác?

## 33. Checklist trước khi giao CI

- [ ] JUnit thực sự discover/execute test class thuộc đúng Gradle task.
- [ ] Dependencies Spring Data JPA, PostgreSQL JDBC, Flyway và Testcontainers tương thích.
- [ ] Docker daemon hoạt động và runner có đủ CPU/RAM/disk.
- [ ] PostgreSQL JDBC metadata positive control đã PASS.
- [ ] `@DataJpaTest` không tự thay bằng H2/embedded DB.
- [ ] `spring.jpa.hibernate.ddl-auto=validate`, không `create`/`update`.
- [ ] Flyway V1/V2 chạy thành công, checksum/history đúng.
- [ ] Schema/column types, enum, UUID, Instant và version mapping khớp.
- [ ] Insert/flush/clear/reload thật sự đi qua database.
- [ ] Tenant isolation được thử với ít nhất hai tenants.
- [ ] Sorting có tiebreaker để tránh flakiness.
- [ ] UNIQUE, CHECK, NOT NULL được kiểm tra ở cấp PostgreSQL.
- [ ] Negative DB tests không query tiếp trong transaction lỗi.
- [ ] Optimistic locking có hai persistence contexts/transactions độc lập.
- [ ] Commit visibility được phân biệt với rollback mặc định của test.
- [ ] Fixture dùng unique IDs/namespace theo owner, không hardcode trùng giữa shards.
- [ ] Cleanup chỉ xóa committed rows do test tạo.
- [ ] Không chạy `TRUNCATE`/`DROP SCHEMA` trên resource dùng chung.
- [ ] Spring context/cache lifetime phù hợp với Testcontainers lifecycle.
- [ ] Clean bootstrap và migration upgrade có phạm vi/acceptance rõ.
- [ ] Không assert hiệu năng tuyệt đối từ một DB chỉ có vài rows.
- [ ] Không gọi các kết quả ngoài repository boundary là đã được kiểm chứng.
- [ ] JUnit XML, Flyway logs, container logs và execution contract được lưu khi fail.
- [ ] Có lệnh tái chạy trên Linux/macOS và Windows PowerShell.
- [ ] Logs không chứa passwords, tokens, dữ liệu học viên thật.
- [ ] Nội dung đã được lưu/readback; vòng Content QA học thuật chuyên biệt vẫn thuộc bước tiếp theo.

## 34. Tổng kết

**Kiểm chứng repository JPA với database container và migration thật là phép thử tích hợp tại ranh giới ORM – JDBC – PostgreSQL – DDL.** PostgreSQL Testcontainers cung cấp database engine thật, Flyway tạo schema có version và constraints thật, Spring `@DataJpaTest` đưa repository/Hibernate/transaction manager vào test, còn `ddl-auto=validate` ngăn Hibernate che đi migration thiếu.

Một bài test có bằng chứng không chỉ gọi `save()`: nó **flush, clear, query lại**, kiểm tra tenant isolation, unique/CHECK/NOT NULL, thứ tự xác định, và dùng transactions độc lập khi cần chứng minh commit visibility hoặc optimistic locking. Khi quản lý fixture owner, migration evolution, Spring context/Testcontainers lifecycle và logs CI đúng cách, bộ repository tests vừa đủ nhỏ để chạy thường xuyên, vừa đủ thật để bắt những lỗi JPA/SQL/schema mà mock-based unit tests không thể phát hiện.





