# Repository CRUD Against Real Schemas and Databases

## 1. Why Must CRUD Tests Hit a Real Database?

An `EnrollmentRepository` class may behave flawlessly when faked with a `Map<UUID, Enrollment>`, yet fail on PostgreSQL due to foreign keys, data types, column names, transactions, migrations, or ORM flush behavior. Likewise, tests on H2 may pass while PostgreSQL rejects a SQL statement or handles `UUID`, `JSONB`, constraints, and isolation differently from assumptions.

CRUD covers four fundamental data operations:

- **Create:** insert a new record, satisfy constraints, and generate keys properly.
- **Read:** accurately retrieve data, relationships, and query conditions.
- **Update:** mutate the right fields on the right record while preserving invariants.
- **Delete:** remove or transition state per contract, respecting foreign keys and side effects.

In integration testing, those operations must pass through the **real repository**, **real ORM/JDBC mappings**, **migration-created schemas**, and a **database engine of the same family as deployment**. Only then can tests uncover bugs at the seams between Java, SQL, transactions, and persistence infrastructure.

This lesson belongs to the **Persistence and ORM** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. The module focuses on verifying real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to keep suites stable in CI.

### Learning Objectives

After this lesson, you will be able to:

1. Select the proper boundary and oracle for a repository CRUD integration test.
2. Spin up PostgreSQL with Testcontainers and run real schema migrations before seeding fixtures.
3. Write JUnit integration tests for Create, Read, Update, and Delete via Spring Data JPA.
4. Distinguish `save`, `flush`, `clear`, dirty checking, and `commit`, avoiding self-reads of unpersisted state.
5. Verify primary keys, foreign keys, unique/check constraints, data type mappings, and transaction failures.
6. Organize isolated test data, verify race conditions, and design test suites that run reliably in CI.
7. Know when to expand from repository slices to service/API-to-database integration tests.

## 2. Setting the Right Test Boundary

Repository testing is part of integration testing: tests boot a suitable `ApplicationContext`, obtain the real repository bean, and let it hit a real database. What it proves **differs** from unit tests with mocks or API tests going through controllers.

| Test Type | Execution Path | Evidence Obtained | Cannot Be Inferred |
| --- | --- | --- | --- |
| Service unit test with mocked repository | Service → mock | Rules and calls simulated by mocks | Valid SQL/constraints/migrations |
| Repository integration test | JUnit → repository/JPA/JDBC → PostgreSQL | Mappings, SQL, CRUD, constraints, flush | HTTP mappings, security, full service transactions |
| Service-to-database test | JUnit → service bean → repository → PostgreSQL | Transactions/logic and data written via service path | Controller JSON/HTTP if not invoked |
| API-to-database test | `MockMvc`/HTTP → controller → service → repository → PostgreSQL | HTTP contract and DB side effects | Kafka delivery if only writing to outbox |
| Messaging integration test | Publisher/consumer → Kafka → repository/DB | Delivery, payloads, consumer side effects in scope | End-to-end API if HTTP was bypassed |

This lesson focuses on **repository CRUD against real schemas and databases**. We will examine repository integration in depth and then tie results back to transactions, services, and APIs to avoid overclaiming beyond scope.

```mermaid
flowchart LR
    Test["JUnit Jupiter Test"] --> Spring["Spring TestContext"]
    Spring --> Context["ApplicationContext<br/>Repository + EntityManager"]
    Context --> Repo["Spring Data JPA Repository"]
    Repo --> Hibernate["Hibernate / ORM"]
    Hibernate --> DataSource["DataSource + JDBC driver"]
    DataSource --> Pg[("PostgreSQL Testcontainer<br/>schema from Flyway")]
    Test -. "Independent JDBC assertion" .-> Pg
```

**Principle:** a test only provides value if the path in the diagram **actually runs**. Having `@DataJpaTest` in code does not guarantee the datasource is PostgreSQL. You must supply connection details and verify the active engine.

## 3. Running Example: Enrolling Learners in Courses

We use an enrollment domain with three tables:

- `learners`: learner identities.
- `courses`: courses that are `OPEN` or `CLOSED`.
- `enrollments`: learner–course relationship and enrollment status.

Assumed storage contract:

| Column/Table | PostgreSQL Type | Constraints | Meaning |
| --- | --- | --- | --- |
| `learners.id` | `UUID` | Primary key | Learner identifier |
| `learners.email` | `VARCHAR` | `NOT NULL`, `UNIQUE` | No duplicate emails |
| `courses.id` | `UUID` | Primary key | Course identifier |
| `courses.code` | `VARCHAR` | `NOT NULL`, `UNIQUE` | Course code |
| `courses.status` | `VARCHAR` | `CHECK` | `OPEN` or `CLOSED` |
| `enrollments.id` | `UUID` | Primary key | Enrollment identifier |
| `enrollments.learner_id` | `UUID` | Foreign key, `NOT NULL` | Must reference a learner |
| `enrollments.course_id` | `UUID` | Foreign key, `NOT NULL` | Must reference a course |
| `enrollments.status` | `VARCHAR` | `CHECK` | `ACTIVE`, `CANCELLED` |
| `enrollments.version` | `BIGINT` | `NOT NULL` | Used for optimistic locking |
| `enrollments.created_at` | `TIMESTAMPTZ` | `NOT NULL` | Creation timestamp |
| `enrollments(learner_id, course_id)` | UUID pair | `UNIQUE` | At most one record per pair |

This is an **example contract**, not a schema from a pre-supplied repository. If a system permits re-enrolling multiple times, the unique constraint must change—for instance storing separate history or scoping uniqueness to active rows. Tests must mirror the real contract.

### 3.1. Migrations as the Source of Truth for Schema

An example Flyway migration in an application might live at `src/main/resources/db/migration/V1__create_enrollment_schema.sql`:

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

This SQL is illustrative for learning how to test; **do not create new migration files for this lesson**. In a real project, application migrations belong under Flyway/Liquibase and version control, running against test PostgreSQL before fixtures are seeded.

### 3.2. Why Not Let the ORM Generate a Schema Different from Production?

Settings like `spring.jpa.hibernate.ddl-auto=create-drop` can make repository tests pass against a schema generated directly from entity classes. Yet production may run a different schema managed by Flyway/Liquibase: different constraint names, indexes, nullability, defaults, or data types.

To test the deployment schema:

1. Start a fresh PostgreSQL container rather than reusing a developer's local database.
2. Run the **application's actual migrations**.
3. Set Hibernate to `validate` mode when appropriate so entity/schema mismatches fail loudly instead of silently altering the schema.
4. Seed fixtures after migrations.
5. Run CRUD through repositories and verify PostgreSQL constraints.

```text
Testcontainers PostgreSQL startup
    ↓
Spring DataSource connects to dynamic port
    ↓
Flyway/Liquibase migrations
    ↓
Hibernate EntityManagerFactory (schema validation if configured)
    ↓
JUnit @BeforeEach seeds learner/course
    ↓
Repository CRUD + SQL/constraint assertions
    ↓
Rollback/cleanup according to test type
```

In typical Spring Boot setups, Spring Boot auto-configuration orders migrations before `EntityManagerFactory`; do not run fixture entrypoints ahead of migrations and touch nonexistent tables.

## 4. Mapping JPA Entities to the Real Schema

To stay focused on CRUD, the example entity uses two **scalar foreign keys** `learnerId` and `courseId`. PostgreSQL still enforces real foreign keys; JPA does not force `@ManyToOne` just to take advantage of DB constraints.

### 4.1. Enum and Entity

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
        // JPA requires a suitable no-arg constructor.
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

These Java snippets assume compatible Java, Jakarta Persistence, and Spring Boot versions. They are not standalone runnable code without a project, migrations, and datasource.

**Two key mapping details:**

- `@Enumerated(EnumType.STRING)` persists `ACTIVE` instead of ordinal `0`. Adding enum constants is less disruptive to stored values, yet **renaming an enum constant** remains a data/contract change requiring migration.
- `@Version` lets Hibernate detect lost updates when two transactions update the same entity, though proving concurrency requires a test with **two independent transactions**; a sequential single-transaction test cannot verify it.

The example intentionally keeps foreign keys as scalars so SQL paths stay clear. Other codebases may use:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "course_id", nullable = false)
private CourseEntity course;
```

When using association mappings, additionally test lazy loading, cascades, joins, and serialization. Never put `CascadeType.ALL` indiscriminately from enrollment to learner/course: deleting an enrollment must never accidentally delete the course or learner.

### 4.2. Real Repository Interface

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

Spring Data JPA derives query methods from entity property names; they must match real mappings. `findByLearnerIdAndCourseId` uses **Java property names**, not SQL column names `learner_id` or `course_id`. Renaming properties without updating the repository can fail bean/query initialization or test execution.

## 5. Testcontainers: Using Real PostgreSQL Instead of H2

Testcontainers runs PostgreSQL inside a test-scoped container. Because PostgreSQL binds a **dynamic** host port, Spring's datasource must never hardcode `localhost:5432`.

### 5.1. Spring Boot JPA Test Slice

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

    // @Autowired repository, EntityManager, JdbcTemplate in subsequent examples.
}
```

**Applicability conditions:** this setup assumes the project has Spring Data JPA, the PostgreSQL JDBC driver, Testcontainers JUnit Jupiter/PostgreSQL, Flyway with valid migrations, and compatible Java/Spring Boot versions. `spring.flyway.enabled=true` only takes effect if Flyway is present and auto-configuration applies. If using Liquibase, configure Liquibase instead; never accidentally enable both migration engines simultaneously.

### 5.2. Proving the Active Database Is Actually PostgreSQL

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

This snippet requires importing `JdbcTemplate`, `ConnectionCallback`, and JUnit/AssertJ. Metadata reports the engine JDBC connects to; it does **not** prove migrations are valid. For further proof, inspect schema/constraints, run PostgreSQL-specific SQL, or execute the corresponding CRUD/constraint tests.

### 5.3. The `@ServiceConnection` Alternative

With Spring Boot versions supporting Testcontainers service connections (e.g. Boot 3.1+ with matching `spring-boot-testcontainers`), you can write:

```java
@Container
@ServiceConnection
static final PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine");
```

Spring Boot derives connection details from supported containers automatically instead of registering properties individually via `@DynamicPropertySource`. **Pick one consistent connection strategy** for your version/project; avoid conflicting datasource property sources.

## 6. Fixtures: Seed Preconditions, Not Expected Outcomes

A Create test must never insert the target enrollment in setup and then assert it exists: doing so tests the **fixture builder**, not repository `save`. A proper fixture only prepares parent **learner** and **course** rows for foreign keys.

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

### Fixture Principles

- Use `UUID.randomUUID()` for learner, course, and enrollment IDs per test, avoiding fixed IDs across classes.
- Use **distinct values** so swapped learner/course mappings are caught.
- Seed after migrations have created the schema; never run `@BeforeEach` before context initialization.
- When committed data is needed by another HTTP server thread, use an explicitly committed fixture transaction rather than an uncommitted test transaction.
- Never `TRUNCATE` whole tables in parallel tests sharing a database.
- Never copy real user data into CI fixtures; use synthetic data and never log secrets.

### Using `@Sql` for Complex Fixtures

Spring TestContext supports `@Sql` before/after tests:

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

The script path here is illustrative; create actual resources in real projects. `@Sql` can run inside the test transaction depending on `@SqlConfig` and the active transaction manager. For API requests on separate threads, fixtures must **commit** before requests start; `@SqlConfig(transactionMode = ISOLATED)` may fit, though it requires managing explicit cleanup. Do not assume `@Sql` always commits by default.

## 7. C — CREATE: Persisting Entities and Checking Keys, Data, and Constraints

### Goal

We want to prove `repository.saveAndFlush(...)` creates exactly one enrollment in PostgreSQL; the database stores learner/course/status/created_at per contract; and unique and foreign key constraints are enforced.

### 7.1. Record Creation Test

Assume the test class from Section 5 also injects:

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

    // Clear identity map so the next read does not return the managed instance.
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

In `@DataJpaTest`, tests normally run **inside a transaction rolled back after each method**. `saveAndFlush` pushes SQL to PostgreSQL inside that transaction, and `entityManager.clear()` prevents reading the entity back from the first-level cache. Yet **flush does not mean commit**: this test proves INSERT, mappings, and readability within the transaction; it does not yet prove a real HTTP request commits.

### 7.2. Why Not Just `assertThat(repository.save(entity)).isNotNull()`?

`save(...)` returns an entity that may sit managed inside the persistence context before SQL is emitted to the DB. If a test only asserts that the returned entity has an ID or is non-null, many SQL/constraint errors never have a chance to surface. `saveAndFlush` flushes SQL so failures trigger at an explicit point.

### 7.3. Foreign Keys Checked in PostgreSQL

The contract states an enrollment cannot reference a nonexistent course. A test can pass an unseeded random `courseId` and call `saveAndFlush`:

```java
@Test
void createRejectsUnknownCourseForeignKey() {
    UUID missingCourse = UUID.randomUUID();
    EnrollmentEntity invalid = EnrollmentEntity.create(
        learnerId, missingCourse, Instant.parse("2027-03-01T00:00:00Z")
    );

    assertThatThrownBy(() -> repository.saveAndFlush(invalid))
        .isInstanceOf(DataIntegrityViolationException.class);

    // After an SQL error, do not continue querying in the same transaction:
    // PostgreSQL may mark the current transaction as failed.
}
```

This snippet needs imports for `DataIntegrityViolationException`, `assertThatThrownBy`, and related types. Spring exception translation can vary by provider and access path; verify exact exception types in your project. With PostgreSQL, after a constraint error in a transaction, **do not continue executing SQL on that transaction** as if it were still clean; finish/roll back the test and give each scenario its own transaction.

### 7.4. Unique Constraint: Duplicate Learner/Course Pair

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

Both entities have **distinct record IDs** while sharing the business key. If the test reused the same enrollment primary key, it might only verify primary key conflict rather than the unique constraint on `(learner_id, course_id)`.

**Transaction caution:** this is a standalone test that stops after observing the error. To verify final post-conflict state, inspect from an independent transaction/connection after rollback of the failing transaction, or test through the service/API where each request has its own transaction.

## 8. R — READ: Beyond Lookup by ID

Reads can fail due to property names, joins, filters, sorting, pagination, soft deletes, tenant conditions, or caching. Verify both returned rows **and rows that must be excluded**.

### 8.1. Testing `findById` and Derived Queries

Example seeding the enrollment fixture via JDBC (since the goal of this test is **reading**, not testing `save`):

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

The snippet uses `java.sql.Timestamp` when binding `TIMESTAMPTZ` and assumes compatible driver/JPA mappings. When comparing timestamps, assert exact `Instant` values rather than relying on the CI machine's local timezone.

### 8.2. Reading by Business Criteria

For `findByCourseIdAndStatus(courseId, ACTIVE)`:

- Seed at least one `ACTIVE` enrollment for the target course.
- Seed a `CANCELLED` enrollment for the **same course**.
- Seed an `ACTIVE` enrollment for **another course**.
- Assert the result contains **only** the permitted enrollment.

If the fixture only has one `ACTIVE` row, a repository method that accidentally omits the `courseId` filter still passes. **Control records** expose missing predicates.

### 8.3. Pagination and Sorting

For paginated queries, assert:

1. Page size and total record count are accurate.
2. Ordering uses a deterministic tie-breaking key, e.g. `ORDER BY created_at, id`.
3. Subsequent pages neither duplicate nor skip records when data is unchanged.
4. Do not rely on implicit PostgreSQL ordering when a query lacks `ORDER BY`.

```java
PageRequest page = PageRequest.of(
    0, 10, Sort.by("createdAt").ascending().and(
        Sort.by("id").ascending()
    )
);

// Call a repository method returning Page and assert order/page metadata
// after seeding a suitable multi-record fixture.
```

This illustrates `PageRequest`/`Sort`, without claiming `findByCourseIdAndStatus` in Section 4 already defines a paginated overload. In practice, declare `Page<EnrollmentEntity> findByCourseIdAndStatus(UUID, EnrollmentStatus, Pageable)` or an appropriate query.

## 9. U — UPDATE: Dirty Checking, Flush, and Final State

In JPA, mutating a **managed entity** inside a transaction can be detected by the ORM and emitted as an SQL `UPDATE` at flush/commit (*dirty checking*). Thus:

- `repository.save(entity)` may not be the only way SQL updates occur.
- Setters/domain methods must be invoked on the entity loaded by the repository.
- To truly test an update, **flush then clear** so re-reading does not return the same managed object.

### 9.1. Status Update Test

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

In this example, `@Version` lets us assert the entity version increments on update; how the provider initializes/reads versions must align with the entity. If a system does not use optimistic locking, omit the version assertion while keeping the "right record, right fields" invariants.

### 9.2. Common Mistake When Testing Updates

**Mistake:** load an entity from the repository, change a field, immediately assert on the same instance, and declare it saved to the DB.

```java
EnrollmentEntity enrollment = repository.findById(id).orElseThrow();
enrollment.cancel();
assertThat(enrollment.getStatus())
    .isEqualTo(EnrollmentStatus.CANCELLED); // Only proves the setter/method!
```

Without `flush`/independent read-back, the test can pass even if the transaction later rolls back or the update mapping fails to emit SQL as expected. To prove durability across transactions, also verify after a **real commit** from another transaction.

### 9.3. Checking Immutable Fields

If business rules forbid changing `learnerId`, `courseId`, and `createdAt` during a status update, assert all three fields after the update. A test asserting only `status` could miss a mapper bug that accidentally overwrites a foreign key or timestamp.

## 10. D — DELETE: Physical Delete, Soft Delete, and Foreign Keys

The meaning of `DELETE` must come from the data contract:

- **Hard delete:** the row is removed from the table.
- **Soft delete:** the row remains, marked with `deleted_at`, `status=DELETED`, or equivalent.
- **Cancel:** business operation shifts status `ACTIVE → CANCELLED` without deleting the enrollment.

Never force `repository.deleteById` onto a system requiring audit/history retention. When hard delete is allowed, a test can look like:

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

To verify deletion does not **accidentally remove unrelated records**, add a control enrollment for another learner/course pair and assert the control row survives deletion.

### Foreign Keys on Delete

If an enrollment is referenced by `payments` or `access_grants`, PostgreSQL may reject a hard delete when the foreign key forbids cascading. If `ON DELETE CASCADE` or JPA cascading is configured, tests must verify **only** permitted child rows are deleted. Never add cascades merely to silence test failures; that is a business and data-retention decision.

### Soft Delete and Repository Filters

If the application uses soft deletes:

1. Create an active record.
2. Call the business/repository method to mark it deleted.
3. Flush and clear the persistence context.
4. Assert the row still exists in the DB with the updated `deleted_at`/`status`.
5. Assert repository queries that **must hide** deleted records actually omit it.
6. Verify unique constraints with soft-deleted rows if users are allowed to re-create records.

Merely asserting `findById(id).isEmpty()` is insufficient to prove data is **preserved for auditing** under soft delete.

## 11. Flush, Clear, and Commit: Three Distinct Concepts

This area causes the most false-positive tests when doing CRUD with an ORM.

| Concept | Meaning | What It Does **Not** Guarantee |
| --- | --- | --- |
| `persist/save` | Make entity managed or ask repository to save | SQL was sent immediately |
| `flush` | Synchronize persistence context changes to SQL in current transaction | Transaction committed |
| `clear` | Detach managed entities from persistence context | Database rolled back or cleared state |
| `commit` | Complete transaction successfully; changes visible per isolation | Kafka message sent or external HTTP succeeded |
| `rollback` | Undo database changes of transaction | Undo caches, Kafka records, or emitted HTTP calls |

### A Timeline

```mermaid
sequenceDiagram
    participant Test as JUnit @DataJpaTest
    participant EM as EntityManager
    participant DB as PostgreSQL
    Test->>EM: repository.save(entity)
    Note over EM: Entity becomes managed
    Test->>EM: repository.flush()
    EM->>DB: INSERT/UPDATE inside transaction
    DB-->>EM: SQL succeeds / constraint error
    Test->>EM: entityManager.clear()
    Test->>EM: repository.findById(id)
    EM->>DB: SELECT
    DB-->>Test: Row read within transaction
    Note over Test,DB: @DataJpaTest rolls back after test method by default
    Test->>DB: ROLLBACK
```

**Key takeaway:** flush + clear is great for catching broken ORM mappings/queries inside a single test transaction, but it is not equivalent to testing a committed transaction.

## 12. Repository Test Transactions vs. Business Transactions

### 12.1. `@DataJpaTest` Normally Auto-Rolls Back

Spring Boot `@DataJpaTest` typically marks tests transactional and rolls back after each method by default. This makes tests fast and isolates CRUD data inside the transaction.

Benefits:

- SQL/JPA fixtures inside the test transaction roll back after the method.
- No manual `DELETE` cleanup needed per test if everything stays in one transaction with no external side effects.
- Easy reuse of a PostgreSQL container without leaving committed rows behind.

Limitations:

- Does not prove the application service opens/commits transactions itself.
- Does not prove data becomes visible to HTTP requests on another thread.
- Does not roll back singleton caches, Kafka records, or out-of-process HTTP calls.
- Does not guarantee all SQL helpers share the transaction if they open separate connections or switch threads.

### 12.2. When Do You Need to Test a Real Commit?

When business requirements state "after the API returns `201`, the enrollment is committed" or "writing enrollment and outbox is atomic", write a **separate service/API integration test**:

```java
@Tag("integration")
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class EnrollmentApiDatabaseIT {

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    // PostgreSQL container + test datasource configured
    // similarly to the @DynamicPropertySource example above.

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

This pattern assumes controller/service/schema follow the contract and the full-context test class configures a PostgreSQL container; JUnit/Spring imports are omitted. **Do not** annotate the API test with `@Transactional` if the goal is verifying commit. With synchronous `MockMvc`, a test transaction can wrap the service call, letting DB queries read uncommitted data and rolling back at the end. When network sockets must be proven, use `@SpringBootTest(webEnvironment = RANDOM_PORT)` with a real HTTP client while managing committed fixtures.

### 12.3. Service Rollback and End-of-Transaction Failures

If a service saves an enrollment and writes an outbox row in the same transaction, write an outbox failure test verifying **both roll back**. Standalone repository CRUD tests do not prove this.

```text
Given: valid learner/course already committed in PostgreSQL
When: call real service/API, outbox writer fails prior to commit
Then:
  - No enrollment is committed for the request
  - No outbox event is committed for the request
  - Response/error matches the business contract
```

Use deliberate failure injection or real database constraints; never mock every repository and then claim PostgreSQL rolled back. On PostgreSQL, after an SQL error, let the failed transaction roll back before running assertions in an independent transaction.

## 13. Constraints Are Part of the CRUD Contract

Application validation is necessary, yet the database is the **final line of defense** for invariants that must hold even under concurrency or multiple write paths.

| Constraint | Risk if Missing | How to Test |
| --- | --- | --- |
| Primary key | Duplicate IDs not rejected | Insert two rows with same `id` in separate transactions |
| Foreign key | Orphaned enrollment | Create enrollment with nonexistent `courseId` |
| Unique business key | Duplicate enrollments under race | Two enrollments with distinct IDs, same learner/course |
| `NOT NULL` | Rows missing critical attributes | Insert null via JDBC/appropriate adapter |
| `CHECK` | Invalid status like `UNKNOWN` enters DB | JDBC insert/update with out-of-set status |
| Precision/scale | Tuition rounded or loses decimals | Compare `BigDecimal` after DB read-back |
| Index | Queries degrade under load | Check schema/indexes and query plans in suitable environment |
| Optimistic lock | Two updates overwrite each other | Two independent transactions/`EntityManager`s, check conflict |

**Distinguish constraint testing from service validation testing.** A JPA entity with a valid enum cannot easily pass `UNKNOWN` status via setters; direct JDBC inserts are valid when testing **schema constraints** rather than mappers/services.

### Inspecting Constraints via Metadata Queries

```sql
SELECT conname, contype, pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid = 'enrollments'::regclass
ORDER BY conname;
```

Metadata queries confirm migrations created expected constraints. However, metadata tests **do not replace** behavioral tests such as attempting duplicates; they complement one another when schema correctness is critical.

## 14. CRUD with JPA Relationships: Lazy Loading, Cascades, and N+1

The main example uses scalar foreign keys to keep SQL paths transparent. With `@ManyToOne`/`@OneToMany` mappings, tests must additionally cover:

### 14.1. Lazy Loading

An association may be configured `LAZY`. Accessing it after the persistence context/transaction closes can throw `LazyInitializationException`. Tests running solely inside an always-open `@DataJpaTest` transaction may **hide** errors that production APIs hit when mapping entities outside the transaction.

**How to verify:** run service/response mapping under the same transaction boundaries used by the API, adding full-context tests where needed. Do not enable `Open Session in View` merely to mask broken fetch designs when production policy forbids it.

### 14.2. Cascade and Orphan Removal

When saving/deleting entities with associations:

- Test which entities cascade `PERSIST`/`MERGE`/`REMOVE`.
- Never let deleting an enrollment accidentally delete shared learners or courses.
- If using `orphanRemoval`, remove an element from the collection, flush/clear, and verify the exact row is gone.
- Inspect DB state, not merely the managed collection object.

### 14.3. N+1 Queries

A test checking `findAll` returns all 100 enrollments can pass even as the ORM fires 101 queries lazy-loading each course. Functional correctness and query efficiency are separate questions.

When control is needed:

- Use `@EntityGraph`, fetch joins, or projections suited to the use case.
- Observe query counts/SQL logs in tests with stable contexts, excluding setup queries from counts.
- Avoid overly rigid exact-query-count assertions across provider changes not in the contract; prefer clear criteria like no per-item queries.

## 15. Optimistic Locking and Concurrent Writes

Real-world CRUD often sees multiple requests updating the same entity concurrently. Without control, two transactions can both read `ACTIVE` and overwrite each other's changes (*lost update*).

### 15.1. What Does `@Version` Handle?

Hibernate can issue `UPDATE ... WHERE id = ? AND version = ?` and increment the version on update. If two transactions update against the same stale version, the later transaction fails with an optimistic locking error instead of silently overwriting.

```text
T1 reads enrollment #E version=0
T2 reads enrollment #E version=0
T1 sets status → CANCELLED, commits, version=1
T2 sets status → ACTIVE, flushes/commits with version=0
→ Optimistic lock conflict, does not overwrite newer version
```

To test this properly, you need **two independent transactions**, such as two separate `EntityManager`s or two separate `TransactionTemplate`s/HTTP requests. A `@DataJpaTest` reading and updating sequentially inside one transaction never tests a race condition.

### 15.2. Unique Constraints Under Concurrent Creates

Two concurrent requests can both run `existsByLearnerIdAndCourseId(...)` and both observe it does not exist. Relying on "check then insert" in the service without a DB unique constraint allows duplicates.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as PostgreSQL
    A->>DB: SELECT enrollment pair (absent)
    B->>DB: SELECT enrollment pair (absent)
    A->>DB: INSERT learner/course
    B->>DB: INSERT learner/course
    DB-->>A: One transaction commits successfully
    DB-->>B: Unique conflict on insert/commit
```

The diagram models a race; exact lock/insert/commit ordering is scheduled by PostgreSQL. Proper concurrency tests give each request its own transaction, synchronize start points with latches/barriers as needed, and assert **only one row exists at the end**. Never rely on fixed sleeps or require Request A to always win.

### 15.3. Isolation Levels

`READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` govern what data a transaction can see and how conflicts are detected. Never change the entire datasource's isolation level just to make one test pass; verify service policy and database design. When testing locks, use separate connections/transactions and finite timeouts to avoid hanging CI.

## 16. Hidden Data: Soft Deletes, Tenants, and Auditing

Not all CRUD operates across "the entire table":

- **Multi-tenant:** every query must filter by `tenant_id`, or the database enforces Row Level Security by design.
- **Soft delete:** read queries must exclude soft-deleted rows when required by the contract.
- **Audit:** create/update/delete must record `created_by`, `updated_at`, version, or audit events.
- **Business state:** deleting a course with active enrollments may be forbidden.

### Multi-Tenant Tests Need Control Fixtures

```text
Given:
  Tenant A has enrollment E-A
  Tenant B has enrollment E-B
When:
  Tenant A calls repository/query service for its courseId
Then:
  Receives only E-A
  Never sees E-B
```

If a test seeds only one tenant, a repository missing the tenant filter still passes. Creating **control data** is a universal principle for catching missing query predicates.

### Auditing After Update/Delete

When using JPA auditing or database triggers:

1. Seed the entity and controllable time/actor.
2. Execute updates through real beans/repositories.
3. Flush/commit per test type.
4. Read `updated_at`, `updated_by`, or audit events back from the DB.
5. Avoid brittle exact assertions on default system wall-clock timestamps; use `Clock` or bounded range checks when allowed by the contract.

## 17. Spring TestContext Cache and Container Lifecycle

Spring TestContext caches `ApplicationContext` instances to avoid rebuilding `EntityManagerFactory`, `DataSource`, and migrations. Yet a class-managed Testcontainers container can stop when its test class ends.

Risk:

1. Class A builds a context connected to PostgreSQL container A.
2. Class A finishes and container A stops.
3. Class B matches the context cache key and receives the stale context.
4. The cached datasource still points at container A's port, causing `connection refused` or wrong connections.

**Design lifecycles together:**

- Keep shared containers alive long enough if multiple classes share a context.
- Or isolate contexts per distinct container/config, using `@DirtiesContext` where genuinely needed.
- Never slap `@DirtiesContext` onto every test as a DB cleanup hack: it incurs context rebuild cost without cleaning external state.
- Business data still requires distinct IDs, transactions, and cleanup even when contexts and containers are shared.

Note that `@DynamicPropertySource` participates in context configuration: if a method registers suppliers tied to containers with differing per-class lifecycles, carefully evaluate **cache reuse** and actual connection details.

## 18. Isolating CRUD Tests Without Sacrificing Speed

### Three Practical Strategies

| Strategy | When Appropriate | Limitations |
| --- | --- | --- |
| **Test transaction rollback** | Repository slice CRUD within one transaction | Does not prove commit, does not roll back non-DB side effects |
| **UUID fixtures + selective cleanup** | API/service tests needing commits across a shared DB | Must clean up in FK order and avoid parallel collisions |
| **Dedicated DB/schema/container** | Concurrency, migration, destructive SQL, high isolation | Startup and CI resource overhead |

No single strategy fits every test. What matters is that **one test's data never alters another test's outcome**, whether run alone, in a suite, repeated, or in parallel.

### Safe Cleanup

When cleaning up fixtures after a committed API test:

```sql
-- Illustrative cleanup scoped to this test's exact IDs.
DELETE FROM enrollments WHERE learner_id = :learnerId;
DELETE FROM courses WHERE id = :courseId;
DELETE FROM learners WHERE id = :learnerId;
```

In real projects, cleanup must account for all child/outbox tables, foreign key order, and transactions. Never run `TRUNCATE enrollments CASCADE` on a shared database during parallel tests; it can wipe another test's data. Never point cleanup routines at a production DB with sensitive data.

### Parallel Execution

JUnit Jupiter supports parallel test execution; CRUD tests sharing a DB/schema or global cache need clear policies:

- Unique UUID fixtures per test, no hardcoded IDs.
- Never mutate global system properties or singletons without restoring them.
- Never clear an entire shared cache while another test asserts cache hits.
- If using `@ResourceLock` for in-JVM resources, remember it **does not lock across separate JVMs or CI runners**.
- For concurrency tests, use executors/latches with timeouts and never assume exact thread scheduling order.

## 19. Connecting CRUD to APIs, Outbox, and Kafka

Repository CRUD proves the persistence layer, while the broader integration testing module calls for testing **real paths** across APIs, services, databases, messaging, and external dependencies.

### From Repository to HTTP

If a service creates an enrollment and an outbox row in the same transaction, add a test:

```text
Given: learner + course already committed in test PostgreSQL
When: POST /api/enrollments via MockMvc with valid principal
Then:
  - HTTP 201 per API contract
  - Exactly one ACTIVE enrollment in DB
  - Exactly one EnrollmentCreated outbox row for the request/aggregate
  - No duplicates or orphaned rows
```

For invalid JSON requests, tests should also prove **no side effects**: no new enrollment or outbox rows. A standalone repository CRUD test bypasses JSON converters, validation, controllers, and security.

### From Outbox to Kafka

An outbox row holding an event payload does not prove Kafka received the record. You need a real publisher + Kafka Testcontainers + consumer probe asserting topic, key, schema, and event ID. For consumers, produce records through the broker and observe DB side effects or HTTP stub requests after the listener runs.

### Asynchronous Operations

When side effects occur after the HTTP response, use Awaitility or bounded waiting:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(accessQueries.countGranted(enrollmentId))
            .isEqualTo(1)
    );
```

This pattern requires Awaitility and a real query service; the test must actually trigger the corresponding event/consumer. Never use fixed `Thread.sleep` to guess that a record finished processing. For negative assertions ("no side effect"), wait for an explicit signal that processing completed before concluding.

## 20. Diagnosing CRUD Failures on PostgreSQL

| Symptom | Possible Cause | Investigation Step |
| --- | --- | --- |
| Green on H2, red on PostgreSQL | Dialect/constraint/type mismatch | Inspect datasource metadata and real migrations |
| `relation ... does not exist` | Flyway/Liquibase did not run or wrong schema | Check migration history, `search_path`, container DB |
| `column ... does not exist` | Entity mapping and migration drifted | Check `@Column`, DDL, and executed query |
| `DataIntegrityViolationException` on Create | Unique/FK/NOT NULL/CHECK violation | Read SQLState/constraint name and fixture IDs |
| Save passes yet other test sees nothing | `@DataJpaTest` rolled back or never committed | Distinguish flush/clear from commit |
| `LazyInitializationException` mapping response | Lazy relation read outside session | Inspect fetch plans and transaction boundaries |
| Update leaves row unchanged | Detached entity, missing flush/dirty checking | Check entity state, SQL logs, DB read-back |
| Read returns "stale" record | First-level or second-level cache | `flush/clear` or independent query |
| Delete does not physically remove row | Soft delete or FK from child table | Check contract, SQL, and DB state |
| Delete also removes learner/course | Overly broad cascade | Check JPA cascade mappings and DB cascades |
| Duplicate happens only in CI | Shared hardcoded business key or race | Use unique UUIDs and DB constraints |
| `OptimisticLockException` | Updating entity with stale version | Check concurrent transactions and `@Version` |
| Class B hits connection refused | Context cache holds datasource to stopped container A | Align container and context lifecycles |
| Fails only in full suite | Shared state, global cleanup, context cache | Run standalone vs. suite, compare fixtures |
| Tests did not run in CI | Gradle/Maven filter or missing task | Check test counts, tags, and build phases |

### Layer-by-Layer Debugging Workflow

1. **Container and datasource:** Is PostgreSQL ready? Are JDBC URL host/port coming from the container or overridden by another property?
2. **Migrations:** Are tables/indexes/constraints at the expected version? Never let Hibernate auto-create tables and skip migrations.
3. **Fixtures:** Do parent learner/course rows exist with the right IDs? Is another test sharing a business key?
4. **Repository mapping:** Do entity properties, enums, columns, associations, derived queries, and SQL logs match?
5. **Transactions:** Did operations flush, did they commit, and are queries in the same or a different transaction?
6. **Oracle:** Are you reading the right ID and asserting the right fields? Are you accidentally reading a managed object?
7. **Suite/CI:** Are context caches, container lifecycles, parallelism, and resource cleanup stable?

Read the deepest root cause in the exception chain rather than stopping at "Failed to load ApplicationContext". Keep correlation IDs and SQLStates in logs without printing passwords or secrets.

## 21. Hands-On Exercise: Designing a CRUD Integration Test Suite

Suppose a team has `EnrollmentRepository extends JpaRepository<EnrollmentEntity, UUID>` and the PostgreSQL migration from Section 3. Right now the team only has `Mockito.when(repository.findById(...))` tests and failed to catch a broken migration.

### Requirements

Design at least seven test cases:

| # | Scenario | Given | Act | Oracle |
| --- | --- | --- | --- | --- |
| 1 | Valid Create | Learner/course exist | `saveAndFlush` | SQL row has right learner/course/status |
| 2 | Create invalid FK | Missing course ID | `saveAndFlush` | PostgreSQL rejects |
| 3 | Create duplicate | One row with same business key flushed | `saveAndFlush` second row | Unique violation |
| 4 | Read by key | Multiple control rows | `findByLearnerIdAndCourseId` | Only the expected row returned |
| 5 | Update status | ACTIVE enrollment | `cancel`, flush, clear | Row is CANCELLED, foreign keys unchanged |
| 6 | Delete | Target and one control row | `deleteById`, flush, clear | Target gone, control row remains |
| 7 | API Commit | Committed fixtures | HTTP POST via real service | Response and DB row after request |
| 8 | Atomic failure | Outbox failure in transaction | HTTP/service call | No partial commit of enrollment or outbox |
| 9 | Concurrency | Two commands for same learner/course | Two independent transactions | At most one enrollment exists |

### Three Injected Bugs to Test Detection Power

**Bug A — Column mismatch:** entity maps `courseId` to the wrong column name; Hibernate auto-DDL would hide it if table generation were enabled, whereas Flyway + `ddl-auto=validate` or real CRUD queries expose it.

**Bug B — Incomplete read filter:** lookup method filters only by `courseId` and drops `learnerId`; a single-learner fixture misses it, requiring at least two learners as controls.

**Bug C — Confusing flush with commit:** a `@DataJpaTest` calls flush/clear and concludes the HTTP endpoint commits; a separate API/service test without an outer test transaction is needed.

### Self-Assessment Questions

1. Does a passing mocked repository test prove SQL and PostgreSQL constraints are correct?
2. Why use real migrations instead of `ddl-auto=create-drop`?
3. How do `save`, `flush`, `clear`, and `commit` differ?
4. When does `@DataJpaTest` usually roll back? Does it roll back Kafka records?
5. Why must duplicate tests use two distinct record IDs?
6. How can a managed JPA entity make a read-back query falsely pass?
7. Why do Read fixtures require control records?
8. When deleting an enrollment, how do you detect an unintended cascade deleting learner/course?
9. When are two independent transactions required to test optimistic locking?
10. Why does `@SpringBootTest` + `MockMvc` still not prove network gateways or Kafka delivery?
11. How can a class-scoped static PostgreSQL container interact poorly with the Spring context cache?
12. Which cleanup strategy is safest when multiple CI workers share a database?

## 22. Review Checklist for Real-Repository CRUD Tests

- [ ] Test boundary is real repository → real ORM/JDBC → real PostgreSQL; not confused with mocks.
- [ ] Real application migrations run and configuration prevents Hibernate from generating non-equivalent schemas.
- [ ] Verified JDBC datasource actually targets PostgreSQL Testcontainers.
- [ ] Fixtures seed valid foreign key parents with unique UUIDs and do not pre-create the row under test.
- [ ] Create asserts persisted data accurately, not merely that `save` returned non-null.
- [ ] Explicit flush surfaces constraint/SQL errors; clear avoids first-level cache on re-reads.
- [ ] Read includes control records to catch missing filters, sorting, tenant checks, or soft-delete bugs.
- [ ] Update asserts both changed and immutable fields, plus version when optimistic locking is used.
- [ ] Delete asserts target removal and retention of unrelated rows; cascades follow policy.
- [ ] Unique, FK, `NOT NULL`, and `CHECK` constraints are verified per contract.
- [ ] Distinguishes test transaction rollback from committed service transactions.
- [ ] Never continues querying inside a PostgreSQL transaction already failed by a constraint violation.
- [ ] Concurrent write tests use independent transactions and assert final invariants.
- [ ] Separate API/service tests cover side effects and rollbacks at required business boundaries.
- [ ] Does not infer Kafka delivery from outbox rows; includes messaging tests when in scope.
- [ ] Tests are order-independent and cleanup never deletes another test's data.
- [ ] Spring TestContext cache and container lifecycles stay compatible across classes.
- [ ] CI runs the proper tasks/tags and captures test counts, logs, and results beyond "BUILD SUCCESSFUL".

## 23. Summary

**Repository CRUD against real schemas and databases** verifies the integration seam across Java entities, Spring Data JPA/JDBC, transactions, migrations, and PostgreSQL. To make tests meaningful, run the real deployment schema on Testcontainers, build deliberate fixtures, exercise Create–Read–Update–Delete through real repositories, apply `flush`/`clear` and SQL oracles to catch mapping/constraint defects, and distinguish **flushed within a transaction** from **committed** data. When scope expands to APIs, outbox, Kafka, or HTTP adapters, add tests at those exact boundaries instead of extrapolating from repository slices. Combining JUnit, Spring TestContext, Testcontainers, independent transactions, and isolated fixtures catches persistence bugs before deployment while keeping CI suites reliable.
