# Verifying a JPA Repository with a Real Database Container and Migrations

## 1. Comprehensive Practice Exercise: Is the Repository Correct with Real PostgreSQL or Only with Mocks?

A learning platform manages **course enrollments**. When a student registers, the service calls `EnrollmentRepository` to persist a record in PostgreSQL. Each student may only be enrolled once for the same course **within a single tenant**. The repository must also query the enrollment list for the right tenant, return a deterministic order, preserve status, and handle concurrent updates.

A unit test using a mock repository can prove that the service **called** `save()`, but it does not prove that:

- The SQL actually executes on PostgreSQL.
- The JPA entity matches the table created by the migration.
- The unique constraint blocks two enrollments with duplicate business keys.
- `UUID`, `TIMESTAMPTZ`, enum, and `@Version` columns are mapped correctly.
- A real query method does not mistakenly return data from another tenant.
- `flush()`/`commit` detects errors at the right time.
- Flyway actually runs the migration, rather than Hibernate silently creating the table instead.

In this **Comprehensive Practice** chapter, we will build an integration test with the following execution path:

```mermaid
flowchart LR
    J["JUnit Jupiter + Spring Data JPA slice"] --> R["Real EnrollmentRepository"]
    R --> H["Hibernate / EntityManager"]
    H --> JDBC["JDBC + transaction manager"]
    JDBC --> PG[("PostgreSQL Testcontainers")]
    F["Flyway migration V1"] --> PG
    J --> Q["JDBC query / assert after flush-commit"]
    Q --> PG
```

**Goal:** verify the repository using a **real database engine and real migrations**. This lesson belongs to the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, which guides designing integration tests to verify real interactions between API, service, database, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to keep the test suite stable in CI.

In this lesson, we **do not need** an HTTP server, Kafka, or Redis to prove the repository contract. Not invoking those boundaries does not weaken the test **if** the actual target is JPA mapping, SQL, constraints, transactions, and Flyway. When verifying an API → outbox → broker flow, a higher-level integration test is needed.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish a repository integration test from a mock/unit test and a full API integration test.
2. Configure Spring `@DataJpaTest`, PostgreSQL Testcontainers, and Flyway to run **real DDL**.
3. Create entities/repositories matching the migration schema without letting Hibernate auto-create tables and mask errors.
4. Test inserts, queries, tenant isolation, sorting, constraints, enums, and mappings.
5. Understand `save()`, `flush()`, `clear()`, and `commit`, as well as why `@DataJpaTest` rollback has limitations.
6. Test optimistic locking and read visibility using independent transactions.
7. Design isolated fixtures, migration versioning, container lifecycles, and safe cleanup when CI runs in parallel.
8. Collect JUnit/SQL/Flyway/Testcontainers evidence and identify the failure category when a test turns red.
9. Define acceptance criteria, practice exercises, and a checklist applicable to real projects.

## 2. Scope and Boundaries of the Lab

We assume a **Spring Boot 3.x**, **Java 17+**, **Spring Data JPA/Hibernate**, **Flyway**, **PostgreSQL 16**, and **Testcontainers 1.x** application for package/class examples. Actual versions must align with the project's dependency management; in particular, Testcontainers 2.x and newer Spring/Flyway versions may change artifact/package/API names. The code snippets below illustrate a consistent configuration and **have not been compiled/executed in the learner's workspace**.

| Component | Real or Simulated? | Why? |
| --- | --- | --- |
| Repository interface | **Real** | Spring Data generates the implementation/proxy from query methods |
| Entity manager/Hibernate | **Real** | Verifies mapping, dirty checking, flush |
| PostgreSQL | **Real, isolated container** | Verifies SQL dialect, indexes, constraints, transactions |
| Flyway | **Real** | Migration creates the schema just as when the application starts |
| Transaction manager | **Real** | Tests commit/rollback and visibility |
| Fixture | **Synthetic**, with ownership | Repeatable, does not use real user data |
| HTTP/API, Kafka, Redis | Not started in this lesson | Outside the boundary of the repository contract |
| H2 or mocked repository | Not used as primary DB | May differ from PostgreSQL in SQL/DDL/locking |
| JUnit/AssertJ | **Real** | Clear oracle and complete CI reporting |

A test qualifies as an integration test without necessarily booting the **entire** application. The minimal set of components must match the contract being verified. For a JPA repository, that is typically **JPA provider + driver + PostgreSQL + migrations + transaction manager**.

### Definition of "PASS"

The lab is considered complete when the test suite provides evidence that:

- The JDBC DataSource points to PostgreSQL Testcontainers.
- Flyway `V1` executes successfully before Hibernate validates the schema.
- `spring.jpa.hibernate.ddl-auto=validate` detects mismatches instead of auto-creating/altering tables.
- The repository writes/reads records using the DB rather than merely returning an entity still in the first-level cache.
- Unique constraints and CHECK constraints are enforced on the real database.
- Queries filter by the correct tenant and sort deterministically.
- A dedicated test proves that **committed** data is visible from another transaction.
- The test runs repeatedly in CI without depending on leftover data from other tests.

## 3. Business Design and Data Invariants

An `Enrollment` contains:

| Column | PostgreSQL type | Meaning |
| --- | --- | --- |
| `id` | `UUID` | Technical primary key |
| `tenant_id` | `UUID` | Data owner |
| `student_id` | `UUID` | Student |
| `course_id` | `UUID` | Course |
| `status` | `VARCHAR(16)` | `PENDING`, `CONFIRMED`, `CANCELLED` |
| `created_at` | `TIMESTAMPTZ` | Enrollment UTC/instant timestamp |
| `version` | `BIGINT` | Version for optimistic locking |

Invariants:

1. `id` is unique and non-null.
2. `tenant_id`, `student_id`, and `course_id` are non-null.
3. The tuple `(tenant_id, student_id, course_id)` is **unique**.
4. `status` has only three valid values.
5. `created_at` is non-null and stored with `Instant` semantics.
6. `version` is updated by Hibernate when the entity changes, helping detect lost updates via optimistic locking.
7. Lookups must filter by tenant **in the SQL/query**, rather than relying on filtering in Java after reading the entire table.
8. List reads have a deterministic order so CI does not become flaky when rows share identical timestamps.

### Why Does the Unique Constraint Need the Tenant?

If the unique key were only `(student_id, course_id)`, two tenants using the same business identifiers could collide. If `student_id` were omitted, a course could accept only one student. This is the exact class of bugs a repository integration test should catch using a **real constraint**, rather than simulating it with Mockito.

## 4. Assumed Lab Structure

The example illustrates files that **would exist in a hands-on project**, not an instruction to create additional files in a worker workspace:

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
    application-integration.yml            (project-dependent)
```

Package names and layout are examples. A project may use Maven, multi-module Gradle, or place integration tests in a separate source set. **Do not change tasks/source sets based solely on the `*IT` filename:** configure JUnit/Gradle discovery accordingly.

A useful lab session includes code, SQL migrations, a rerun script, and an acceptance criteria table at the end.

## 5. Declaring Dependencies with Gradle

For a **Spring Boot Gradle plugin project with appropriate dependency management** and Testcontainers 1.x, the conceptual declaration is:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    implementation("org.flywaydb:flyway-core")

    // Depending on the Flyway major version, PostgreSQL database support
    // may live in a separate module.
    runtimeOnly("org.flywaydb:flyway-database-postgresql")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
}
```

Key distinctions:

- `spring-boot-starter-data-jpa` brings Spring Data JPA, Hibernate, and the transaction stack onto the classpath.
- `flyway-core` drives migrations; modern Flyway versions may require a database-specific module—verify compatibility with the major version.
- The PostgreSQL JDBC driver must be present on the **test runtime classpath**.
- Testcontainers' `junit-jupiter` module integrates the JUnit extension with the `@Container` lifecycle.
- Testcontainers' `postgresql` module creates the PostgreSQL container and mapped JDBC URL.
- Spring Boot starter test brings in JUnit Jupiter, AssertJ, and test support.
- Versions are typically managed via a BOM/plugin, but do not mix Testcontainers 1.x artifacts with 2.x packages/APIs.
- Testcontainers 2.x may require different artifacts/packages; check the documentation for the exact project version.

**Do not add H2 to this lesson** lest the Spring Test slice automatically switch to an embedded database. Having H2 on the classpath is also harmless if `@AutoConfigureTestDatabase(replace = NONE)` is present and the DataSource is verified to be PostgreSQL.

## 6. Migration V1: Schema as the Source of Truth

Assumed file `src/main/resources/db/migration/V1__create_enrollments.sql`:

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

### Why Have Both Constraints and an Index?

- `PRIMARY KEY` uniquely identifies each row.
- `UNIQUE (tenant_id, student_id, course_id)` prevents business-key duplicates in the DB, even when two requests race.
- `CHECK` rejects invalid status values if the DB is accessed by tools other than JPA.
- The multi-column index can support queries by tenant/course and sorting by created_at/id; whether the optimizer actually uses the index depends on data volume and execution plan.
- `@Version` on the entity uses the `version` column to detect optimistic locking conflicts across transactions.

**Migration is the schema source of truth.** The test does not allow Hibernate `ddl-auto=create` or `update` to generate tables automatically; if the JPA mapping diverges from the migration, the test should **fail early** during `validate` or query execution.

### Standard Migration Naming

By default, Flyway picks up scripts named `V1__description.sql` in `classpath:db/migration`. Once V1 has been applied in a shared environment, **do not edit V1 arbitrarily**: Flyway stores a checksum and may report a migration mismatch. Add `V2__...` for subsequent changes and test the upgrade path.

Do not use `CREATE TABLE IF NOT EXISTS` to mask Flyway running against the wrong database or schema. An empty container created per class/test suite exposes migration errors much more clearly.

## 7. Entity Enum Mapping

Assumed file `EnrollmentStatus.java`:

```java
package com.example.enrollment;

public enum EnrollmentStatus {
    PENDING,
    CONFIRMED,
    CANCELLED
}
```

In the entity, `@Enumerated(EnumType.STRING)` persists the enum name rather than its numeric ordinal. This is generally easier to maintain alongside migration/schema CHECK constraints, though **renaming an enum constant** remains a data change requiring a corresponding migration.

## 8. Enrollment Entity Mapped to the Flyway Schema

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

### Important Design Decisions

- The example **assigns the UUID in the constructor**, without relying on a database sequence or `@GeneratedValue`; this lets tests construct deterministic fixture IDs. In a real project, a JPA UUID generator can be used if the schema aligns.
- Hibernate 6 in Spring Boot 3.x maps `UUID` and `Instant` to PostgreSQL with types suitable for this scenario; verify with actual tests on the version in use.
- `@Version long` defaults to 0 for a new entity; Hibernate increments the version when the entity changes and flushes/commits.
- `status` uses `STRING` to match the CHECK constraint in the migration.
- A `protected` no-arg constructor is provided for JPA; the business constructor requires non-null fields.
- There is no need to expose setters for `tenantId`, `createdAt`, or `id` because they are immutable in this simple model.
- Because no associations are declared, tests encounter no N+1 issues from this entity; if `@ManyToOne` is added later, lazy loading, joins, and query counts must be verified separately.
- For this lesson, `version` is not a business counter. Do not let the service increment version manually via a setter; leave it to Hibernate.

If you want to transition `status` to a new enum value, you must add a migration updating the CHECK constraint before deploying logic that writes the new value.

## 9. Real Spring Data JPA Repository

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

Method names are parsed by Spring Data into queries based on entity property names. Specifically:

- `findByTenantIdAndStudentIdAndCourseId` must filter by **all three: tenant, student, and course**.
- `countByTenantIdAndCourseId` must not count records belonging to another tenant.
- `OrderByCreatedAtAscIdAsc` adds `id` as a tiebreaker if `createdAt` values are equal; the migration index also includes `(tenant_id, course_id, created_at, id)`.
- Asserting that a repository method returns the expected result is insufficient unless you bypass the first-level cache: when testing mappings, `flush()` and then `clear()` before reading back.

### Do Not Use Mocks in This Lesson

`@MockBean`/Mockito has its place in unit/service tests, but mocking `EnrollmentRepository` bypasses JPA/Hibernate/PostgreSQL entirely. A green mock test only proves simulated interactions; it does not verify migrations/schema/SQL.

## 10. Configuring @DataJpaTest and PostgreSQLContainer

Create a test class `EnrollmentRepositoryIT`. With Spring Boot 3.x + Testcontainers 1.x, the main structure is:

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

    // Add the @Test methods below into this same class.
}
```

**Why is this setup more reliable than H2?**

- `@DataJpaTest` loads only the JPA slice instead of the full web application, making it faster while still providing a real entity manager and transaction manager.
- `@AutoConfigureTestDatabase(replace = NONE)` prevents the test slice from replacing the DataSource with an embedded database.
- `@Testcontainers` + static `@Container` lets the JUnit extension start/stop the PostgreSQL container according to the class lifecycle.
- `@DynamicPropertySource` supplies the **actual** JDBC URL/username/password exposed by the container to the Spring context during initialization.
- `spring.jpa.hibernate.ddl-auto=validate` instructs Hibernate to verify mappings against the schema. It **does not replace Flyway** with automatic table generation.
- When Flyway is on the classpath and auto-configured in the JPA test slice, migrations must execute before Hibernate validates the schema.
- `TestEntityManager` provides `flush` and `clear` to force queries to hit the DB.
- `JdbcTemplate` enables direct inspection of metadata/constraints independently of how repository methods map data.

### Limitations to Understand

- Across different Spring Boot/Testcontainers versions, annotations/packages or dependency coordinates may vary. Do not mix Testcontainers 1.x samples with 2.x APIs.
- A static container has class-level lifecycle; avoid reusing a Spring `ApplicationContext` that points to a stopped container from another class. Configure compatible context/container ownership or use `@DirtiesContext` when genuinely needed.
- A JPA slice may apply Hibernate naming strategies and auto-scan entities/repositories within the package hierarchy. Place the test in the same package or configure scanning properly to avoid "no repository bean found".
- **Do not write example usernames/passwords into production CI logs**; the credentials here are solely for disposable test containers.
- If Flyway is excluded from the slice due to customization, explicitly import/configure migration auto-configuration before running; do not work around it with `ddl-auto=create`.
- `@ServiceConnection` from Spring Boot Testcontainers is an alternative to `@DynamicPropertySource` in supported versions; there is no need to use both if one is sufficient and verified.
- Containers require a working Docker engine; Docker not running is an **infrastructure/setup failure**, not a business assertion failure.

## 11. Proving the Test Actually Connects to PostgreSQL

Do not stop at seeing "container started" in logs. You need a positive control running through Spring's DataSource:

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

Here `JdbcTemplate.execute(ConnectionCallback<T>)` borrows a connection from the DataSource Spring is actually using; `DatabaseMetaData` comes from the real JDBC driver/DB connection. This alone does not prove the HTTP application uses the same DB (that is a different scope), but it proves the repository test slice was not swapped out for H2.

If the example runs through a Spring DataSource with multi-tenant routing or `AbstractRoutingDataSource`, add a `current_schema()` query and verify the appropriate tenant/schema.

## 12. Proving Flyway Ran the Migration

After the Spring context initializes, Flyway creates the `flyway_schema_history` table in the target schema (typically `public` in the example). Add a test:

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

**Limitation:** the Flyway history table/schema name can be configured differently. If using schema-per-test, queries must target the right history/table schema instead of assuming `public`. The metadata query verifies table existence, while proving constraint/index definitions requires the tests below or querying `pg_catalog`.

### Required Failure Experiment

In an **isolated lab environment**, temporarily rename a column in the entity or migration so they mismatch, then initialize the test context:

- With `ddl-auto=validate`: the context must fail with a schema validation error.
- With `ddl-auto=create`: Hibernate may create the schema so the test still passes—that is an anti-pattern.
- When finished, restore the migration/entity consistency; never alter a published migration in a real environment.

The purpose of this negative control is to prove the test **is not green because the schema was secretly auto-generated**.

## 13. Testing the Persist → Flush → Clear → Query Lifecycle

Calling `save()` and `findById()` back-to-back in the same persistence context can return the very object still sitting in the first-level cache. To test real mapping, force Hibernate to emit SQL, clear the first-level cache, and then query again:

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

    // Force SQL INSERT to be emitted in the current transaction.
    entityManager.flush();

    // Force the next lookup to load from the DB, not the first-level cache.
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

To add this snippet into the declared test class, add the imports:

```java
import static org.assertj.core.api.Assertions.assertThat;
import java.time.Instant;
import java.util.UUID;
```

### What Is Proven?

- Mapping of `UUID`, `Instant`, enum, and version round-trips through PostgreSQL.
- Real SQL INSERT/SELECT statements are executed via Hibernate.
- Reloaded data does not come merely from the persistence context.

### What Is **Not Yet** Proven?

- That the transaction **committed** (in `@DataJpaTest` by default, the transaction rolls back after the method).
- That an HTTP request running on another thread can read an uncommitted fixture.
- That query performance holds with millions of rows.
- That timing/ordering of events outside the DB (Kafka/Redis) has completed.

Do not confuse calling `flush()` with "commit". PostgreSQL can still roll back the entire transaction afterward.

## 14. Testing Tenant Isolation with a Real Repository Query

Create two tenants with the same course ID and student ID if the business model permits, then query from tenant A:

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

**Security note:** this test proves the repository query filters by tenant; it does **not** prove the entire system enforces tenant authorization. Verifying that "a tenant A user cannot read tenant B" through the API/security filter requires a separate integration test with a real principal/JWT and policy.

If the schema has globally unique student IDs under a different rule, the fixture must preserve the real schema's invariants rather than dropping constraints just to make the test pass.

## 15. Testing Deterministic Ordering and Tie-Breaker

SQL does not guarantee row order without an `ORDER BY`. Even with `ORDER BY created_at`, two rows with the same timestamp can swap places across runs. The repository method declares sorting by `id` as well:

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

**Fixture warning:** `lower` and `higher` are fixed UUIDs solely for testing ordering; they are **unsafe if multiple tests share a schema/DB and the same fixture IDs**. In parallel CI environments, use separate schemas or generate two distinct IDs and sort them by actual UUID order (for example, take two `UUID.randomUUID()` values and sort them with a comparator) so tests do not collide. For this lesson, each test class has its own container and `@DataJpaTest` rolls back, so fixed IDs are safe when no other test writes concurrently to the same schema.

When using pagination, the same tiebreaker is needed across every page to avoid skipping or duplicating rows when timestamps are equal. However, pagination can still shift if data is concurrently inserted; that is a separate consistency/snapshot problem.

## 16. Testing the Unique Constraint in PostgreSQL

Testing duplicate business keys should not just mock the repository to throw `DuplicateEnrollmentException`. Let PostgreSQL enforce the constraint:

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

    // After a constraint error, the current PostgreSQL transaction may
    // be in an aborted state; DO NOT continue querying in this test.
    // @DataJpaTest rolls back the transaction at the end of the method.
}
```

### Why Use `saveAndFlush`?

`save()` only registers the entity for persistence, and the SQL INSERT may only be sent at flush/commit time. Asserting the exception immediately after `save()` without flushing can miss the constraint error. `saveAndFlush()` forces Hibernate to send the SQL at a point the test can observe.

### Transaction State After a SQL Error

In PostgreSQL, after many kinds of statement errors inside a transaction, subsequent statements report `current transaction is aborted` until rollback. Therefore this test only asserts the exception and lets the test framework roll back. If you need to inspect the DB after an error, use a **separate transaction** for the candidate insert and roll it back before querying in a clean transaction.

### Do Not Assert the Wrong Exception Detail

Spring Data exception translation typically maps a unique violation to `DataIntegrityViolationException`. The stack trace may contain `SQLSTATE 23505` from PostgreSQL. Across different configurations/versions, inspect SQLSTATE/cause via a helper rather than rigidly matching driver message text (which can vary by locale/version).

## 17. Testing Database-Level CHECK and NOT NULL Constraints

Because the entity uses an enum, Java cannot construct `EnrollmentStatus.UNKNOWN` directly. Nevertheless, PostgreSQL must still protect data if another process writes via JDBC/SQL. Test the constraint directly via `JdbcTemplate`:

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

Similarly, you can add a test passing `tenant_id=null` to verify `NOT NULL`, and a test inserting a valid status as a positive control.

| Protection Layer | Example | Effect |
| --- | --- | --- |
| Java constructor | `Objects.requireNonNull` | Blocks immediately upon entity creation |
| Bean Validation (if used) | `@NotNull` | Blocks when validation runs |
| JPA mapping | `@Column(nullable=false)` | ORM metadata, schema check depends on provider |
| PostgreSQL | `NOT NULL`/`CHECK`/`UNIQUE` | Protects data regardless of which client writes |
| Business service | Closed course disallows enrollment | Enforces business rules at the appropriate layer |

After a CHECK error, PostgreSQL may mark the current transaction `aborted`. This test **does not issue further queries** in the same transaction, letting `@DataJpaTest` roll back at the end of the method. To inspect state after the error, use a separate transaction that is properly rolled back or committed.

## 18. Testing Optimistic Locking with Independent Transactions

`@Version` is designed to prevent an entity read at an old version from overwriting a newly committed version state. The wrong approach is calling `findById` twice in the **same persistence context**: Hibernate may return the exact same managed object.

Inject `PlatformTransactionManager` into `EnrollmentRepositoryIT` and use `TransactionTemplate`. To make the transactions truly independent, override `@DataJpaTest`'s default test-managed transaction:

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

// Additional field in EnrollmentRepositoryIT:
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

        // Transaction 1 reads the entity and finishes.
        Enrollment stale = tx.execute(status ->
            repository.findById(id).orElseThrow());

        // Transaction 2 changes status and commits -> @Version increments.
        tx.executeWithoutResult(status ->
            repository.findById(id).orElseThrow().confirm());

        // Transaction 3 attempts to merge a detached copy with the old version.
        stale.cancel();

        assertThatThrownBy(() ->
            tx.executeWithoutResult(status ->
                repository.saveAndFlush(stale)))
            .isInstanceOf(OptimisticLockingFailureException.class);

    } finally {
        // Because rows were committed, cannot rely on JUnit rollback.
        tx.executeWithoutResult(status -> repository.deleteById(id));
    }
}
```

**Condition:** this is an example in standard Spring Data JPA/Hibernate. Spring exception translation typically turns a stale update into a subtype of `OptimisticLockingFailureException`; if the stack is configured differently, inspect the `OptimisticLockException` cause and DB state. Do not match driver error message text.

`@Transactional(propagation=NOT_SUPPORTED)` prevents JUnit from wrapping the test method in a shared rollback transaction. `TransactionTemplate` with default propagation `REQUIRED` starts an independent transaction on each call and completes commit/rollback before returning. The `stale` entity becomes detached once the first transaction's persistence context closes.

Do not extrapolate that this test reproduces all concurrent HTTP interleavings. It proves **lost update prevention via version check**, not full request concurrency.

## 19. Flush and Commit Are Two Different Milestones

```mermaid
sequenceDiagram
    participant T as JUnit/transaction A
    participant H as Hibernate
    participant PG as PostgreSQL
    participant B as Transaction B

    T->>H: repository.save(entity)
    H-->>T: Managed entity
    T->>H: entityManager.flush()
    H->>PG: INSERT in transaction A
    B->>PG: SELECT same ID
    PG-->>B: Uncommitted row not visible
    T->>PG: COMMIT A
    B->>PG: SELECT in fresh snapshot/transaction
    PG-->>B: Committed row visible
```

`@DataJpaTest` normally has a transaction managed by Spring TestContext that **rolls back after each test method**. This is ideal for CRUD tests, but does not prove that committed data will be visible to an HTTP server thread or Kafka consumer.

To verify commit visibility, use a `NOT_SUPPORTED` test with two `TransactionTemplate` executions:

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

Here the assertion reads in a separate transaction after commit. Under PostgreSQL `READ COMMITTED`, a new query sees committed data. Other isolation levels or previously opened snapshots have different semantics.

**Do not rely on the test method's default rollback to clean up data committed in other transactions.** If an API/worker/consumer writes data outside the test's transaction, clean it up by owner ID in a fresh transaction.

## 20. Time: Instant, TIMESTAMPTZ, and Deterministic Fixtures

The schema declares `created_at TIMESTAMPTZ NOT NULL`, and the entity maps `Instant`. In tests, use fixed `Instant.parse("...Z")` values instead of calling `Instant.now()` multiple times and comparing near nanosecond precision.

- `TIMESTAMPTZ` represents an instant normalizable on a timeline; session/timezone rendering is not a business property of `Instant`.
- PostgreSQL's `now()` is tied to the transaction start time, unlike the application's `Clock.fixed`.
- The example migration **sets no default `now()`**, so Java must supply `createdAt` on INSERT.
- If production switches to database-generated timestamps, update the migration and mapping accordingly and test that as a different contract.
- Sorting by timestamp requires an ID tiebreaker because multiple rows can share the same instant.

When a test checks TTL/expiration in Redis, Kafka, or another broker, advancing a Java `Clock` alone is insufficient; that leaves the JPA repository scope and requires managing the corresponding dependency's clock properly.

## 21. Pagination and Query Determinism

The repository can add:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

Page<Enrollment> findByTenantIdAndCourseId(
        UUID tenantId, UUID courseId, Pageable page);
```

When calling it, use a deterministic order:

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

The example above requires adding the method to the `EnrollmentRepository` interface; it is not generated automatically unless declared.

Assert `totalElements`, that content belongs strictly to the tenant/course, ordering by `createdAt` then `id`, and no duplicates if joins are introduced later. `ORDER BY created_at` alone does not guarantee order for rows with equal timestamps.

**Do not assert that PostgreSQL always uses an Index Scan on 3 rows.** The optimizer may legitimately choose a Sequential Scan; query performance requires representative data volumes and separate plan/latency measurements.

## 22. Migration Evolution: V1, V2, and the Upgrade Path

A repository test against a blank DB only proves **clean bootstrap**. An application with existing data also needs an **upgrade path**.

Example next migration:

```sql
-- V2__add_cancel_reason.sql
ALTER TABLE enrollments
    ADD COLUMN cancel_reason VARCHAR(255);
```

If a `NOT NULL` column must be added to a table with existing rows, a default/backfill strategy or multi-step migration is required before tightening the constraint. Do not modify `V1__create_enrollments.sql` once it has run in real environments: Flyway validates version/checksum and may fail.

| Goal | Initial Data | Evidence |
| --- | --- | --- |
| Clean bootstrap | Empty PostgreSQL container | Flyway V1+V2, JPA validate, CRUD pass |
| Upgrade from V1 | V1 schema with committed rows | V2 preserves existing data, new mapping works |
| No missing migration | Missing V2 file | Hibernate validate fails if entity requires new column |
| Checksum integrity | V1 previously applied | Flyway detects modified script |
| Backfill old data | Old rows lacking new column | SQL transform succeeds before adding NOT NULL |

**Do not invoke `flyway repair` unconditionally just to make CI green**. Uncontrolled history/checksum edits can mask migration drift in production.

## 23. Fixture Isolation and Avoiding Interference Across CI Shards

A static `PostgreSQLContainer` per test class creates an isolated DB, making it well suited for testing migrations from a clean slate. Larger suites, however, may prefer sharing a single container:

| Design | Cost | Safety Conditions |
| --- | --- | --- |
| Separate container per class | More startups, strong isolation | Context does not use container after stop |
| Container per suite + schema per class | Fewer startups | Correct Flyway/schema/currentSchema; cleanup by owner |
| Container per suite + unique business IDs | Fast for CRUD tests | No destructive DDL, no shared TRUNCATE |
| Container per CI job | Isolated across jobs | Fits CPU/RAM and startup quotas |
| Serialized migrations on shared DB | Fewer resources | Locks/coordination applied across all jobs |

A suite that rolls back every method can still cause interference if DDL/Flyway shares a schema, if tests perform global resets, or if a pool/context outlives the container. When committed state is needed, generate unique test IDs and clean up only after background work stops.

**Do not use** `TRUNCATE CASCADE`, `DROP SCHEMA public`, or unfiltered `DELETE` in a suite with parallel tests.

## 24. Spring TestContext Cache and Testcontainers Lifecycle

`@Testcontainers` manages the `@Container` lifecycle for a class. Spring TestContext may **cache `ApplicationContext`** across multiple test classes if their configurations are deemed equivalent. If class A stops its `PostgreSQLContainer`, yet class B reuses a cached context still holding A's JDBC URL, class B may fail with `Connection refused`.

Options:

1. Keep the container alive for the shared suite/context, isolating schemas/business IDs per test owner.
2. With per-class containers, ensure contexts are not reused after a container closes; use `@DirtiesContext(classMode = AFTER_CLASS)` when needed and accept the startup overhead.
3. Use `@ServiceConnection` on supported Spring Boot versions, though lifecycle/ownership must still remain clear.
4. Do not mutate static namespace/JDBC URL fields after the DataSource/Hikari pool has initialized.
5. Inspect actual logs: container startup, Flyway migration, Hibernate validation, test execution, then shutdown.

Testcontainers guarantees the dependency is real PostgreSQL; it does not automatically guarantee an empty fixture if containers are reused across runs or if migrations execute into a different schema.

## 25. Distinguishing Setup Errors from Assertion Failures

| Symptom | Suspected Source | How to Verify |
| --- | --- | --- |
| Docker unavailable/image pull fail | Runner/registry | Testcontainers logs, Docker daemon |
| `Failed to configure DataSource` | JDBC driver/properties | Runtime classpath, URL, replace NONE |
| JDBC metadata reports H2 | Test slice replaced DB | `@AutoConfigureTestDatabase` and config |
| Flyway checksum mismatch | V1 edited after being applied | `flyway_schema_history` |
| Hibernate missing table/column | Migration did not run/wrong schema | `ddl-auto`, currentSchema, Flyway logs |
| `permission denied for schema` | DB role lacks DDL privileges | Container/schema role |
| Duplicate-key error | Business constraint/fixture collision | SQLSTATE 23505 + IDs |
| `current transaction is aborted` | Caught SQL error and kept querying | Rollback, transaction scope |
| Stale-version test does not fail | Shared persistence context | Separate transactions/detached entity |
| Test returns another tenant's row | Wrong repository predicate | Generated SQL, method parameters |
| Subsequent class connection refused | Spring cached stale context | Container/context lifetime |
| Flaky sort | ORDER BY lacks tiebreaker | SQL, createdAt/id |
| Test passes when migration is missing | Hibernate auto-created schema | Effective `ddl-auto` |

Triage in order: Docker → DataSource → Flyway → Hibernate validation → fixture/transaction → SQL/constraint → assertion. If the context fails to initialize, there is no evidence yet that repository logic is wrong. Never "fix" setup by skipping migrations or replacing PostgreSQL with H2.

## 26. Observing SQL and Inspecting Schema Metadata

You can temporarily enable loggers in the test profile:

```properties
spring.jpa.show-sql=true
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
logging.level.org.flywaydb=INFO
```

Enable bind-value logging **only with synthetic data**, since query parameters can contain sensitive data; CI artifacts require masking/retention per policy.

Useful read-only SQL queries:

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

If Flyway uses a schema other than `public`, fully qualify the table/history schema. Do not treat a "migrations complete" log as sole proof; the positive controls in sections 11–12 confirm DataSource and history from the exact connection used by tests.

## 27. Evidence Matrix: What Does Each Assertion Prove?

A common maintenance pitfall is writing **syntactically valid assertions that overclaim**:

| Check | Established Evidence | Not Yet Proven |
| --- | --- | --- |
| `verify(mockRepo).save(...)` | Service called a mock method | ORM, SQL, constraints, migration |
| `repository.save(entity)` succeeds | Entity placed in persistence context | INSERTed/committed |
| `repository.saveAndFlush(entity)` | SQL write sent to DB in transaction | Transaction committed |
| `flush + clear + findById` | Round-trip through PostgreSQL in that transaction | Another server thread sees the data |
| Flyway history + Hibernate `validate` | DDL migrations ran and basic mapping matches | All business queries are correct |
| JDBC metadata `PostgreSQL` | Test uses the right database engine | HTTP application uses the same DB |
| PostgreSQL `UNIQUE`/`CHECK` violation | Constraint enforced by DB | Service returns the right HTTP error |
| Read from new transaction after commit | Committed data visible | Background consumer processed it |
| Detached stale `@Version` + save fails | ORM/DB protects updates via version | All concurrency interleavings are safe |
| Query filtering two tenants | Repository predicate partitions correctly | API/JWT authorization is correct |
| `EXPLAIN` on small data | Plan for that dataset | Performance at production scale |

A JPA repository test must answer precisely: **which integration layers actually ran, which state was observed, and at what transaction milestone?** Avoid claiming "everything is integrated properly" when only testing two CRUD methods.

## 28. Running the Lab Locally and in CI

Example command for a Gradle project with task `:backend:integrationTest`:

```bash
./gradlew :backend:integrationTest \
  --tests 'com.example.enrollment.EnrollmentRepositoryIT' \
  --stacktrace
```

On Windows PowerShell:

```powershell
.\gradlew.bat :backend:integrationTest --tests "com.example.enrollment.EnrollmentRepositoryIT" --stacktrace
```

**This is an example**, not a command run in the workspace. If the project puts `src/test` under `:backend:test`, use that task; a class suffixed with `IT` does not automatically create a Gradle task.

### Explicit Gradle Task Configuration

If an `integrationTest` task is declared and tests reside in the `test` source set, verify that the task filter selects `*IT`. An illustrative Kotlin DSL snippet when the task **already exists**:

```kotlin
import org.gradle.api.tasks.testing.Test

tasks.named<Test>("integrationTest") {
    useJUnitPlatform()
    maxParallelForks = 1
    // Add include/exclude filters only if test inventory
    // and CI shard manifest are explicitly designed by the project.
}
```

If the project uses the Gradle JVM Test Suite plugin or a separate `src/integrationTest`, source sets/classpaths may be declared differently. Do not copy snippets while ignoring the actual build script.

### What Does the CI Runner Need?

- A Docker engine capable of running Testcontainers.
- Exact JDK and Gradle wrapper versions.
- PostgreSQL container image with the right major version; pin image digest if strict reproducibility is required.
- No fixed external PostgreSQL service outside the lesson's container.
- Limit `maxParallelForks` and CI shard count according to Docker RAM/CPU.
- Fixtures with unique IDs and non-stale container/context lifecycles.
- Migrations running on the test owner's DB/schema.
- JUnit XML and Flyway/Testcontainers logs preserved even when a job fails.
- A test filter matching 0 tests must be caught—never treat exit 0 as PASS.

### Sample Execution Record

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

Keep the exact commit, Gradle task, selectors, and container image ref when reproducing CI-only failures. Do not copy CI's mapped JDBC port/host locally; `@DynamicPropertySource` retrieves the endpoint newly allocated by Testcontainers.

## 29. Practice Exercise A: Running the Repository Against Real Migrations

### Scenario

The development team wants to verify: "A student cannot enroll twice in the same course within one tenant; two different tenants may use the same student/course IDs; data can be queried accurately via the repository."

Steps:

1. Create a Spring Boot project with Spring Data JPA, Flyway, and PostgreSQL driver.
2. Pick compatible Spring Boot/Testcontainers versions, ensuring API imports match versions.
3. Create `V1__create_enrollments.sql` with PK, UNIQUE, CHECK, index, and version as in section 6.
4. Create `EnrollmentStatus`, `Enrollment`, and `EnrollmentRepository`.
5. Create `EnrollmentRepositoryIT` using `@DataJpaTest`, `@Testcontainers`, and `@DynamicPropertySource`.
6. Configure `@AutoConfigureTestDatabase(replace = NONE)`.
7. Enable `spring.jpa.hibernate.ddl-auto=validate` and Flyway migrations.
8. Run positive control: JDBC metadata returns `PostgreSQL` and the correct database name.
9. Query Flyway history: V1 succeeded; verify table via `information_schema`.
10. Create an enrollment fixture with unique UUIDs; invoke `save`, `flush`, `clear`, `findById`.
11. Assert `UUID`, `Instant`, enum, version, and status round-trip.
12. Create two tenants; verify queries never return the other tenant's data.
13. Verify deterministic ordering with two rows sharing the same `createdAt`.
14. Test duplicate business key returns a database constraint violation.
15. Test invalid status via JDBC rather than the Java enum.
16. Test stale version using separate transactions, ensuring cleanup of committed rows.
17. Collect JUnit XML, Flyway migration logs, and JDBC metadata as evidence.

### Practice Exercise B: Intentionally Breaking Each Boundary

Perform this only inside a **disposable database container**, then restore source code after each experiment:

| Intentional Change | Expectation for a Quality Test |
| --- | --- |
| Remove Flyway V1 file from classpath | Context/schema validation fails |
| Rename `created_at` column in entity without migration | Hibernate validation or SQL fails |
| Drop `tenantId` condition in repository query | Tenant isolation test fails |
| Drop UNIQUE in a new migration on test DB | Duplicate insert is not blocked, negative test fails |
| Drop CHECK status in a new migration | JDBC invalid-status test fails |
| Call only `save` and assert exception immediately | May not have flushed yet, weakening the check |
| Change `ddl-auto=validate` to `create` | Test risks masking missing migrations |
| Enable embedded H2 replacement | JDBC metadata positive control fails |
| Share one persistence context for both "versions" | Optimistic lock test no longer tests stale data |
| Stop container before cached context finishes | Subsequent test class may hit connection refused |
| Run `TRUNCATE` on shared DB | Other tests may lose fixtures |

**Principle:** after each change, distinguish an *expected failure because the contract was violated* from a *new failure because setup did not run*. A test reporting only `Connection refused` does not prove constraints right or wrong.

### Practice Exercise C: Implementing V2 Migration and Upgrade

1. Add a nullable `cancel_reason` column via `V2__add_cancel_reason.sql`.
2. Update the entity (if reading/writing that column is needed).
3. Run a clean bootstrap on an empty PostgreSQL container with V1+V2.
4. Create a database at V1 only, insert committed fixtures, then apply Flyway V2.
5. Verify existing rows remain intact and the new column holds the expected value.
6. If `NOT NULL` is required, design a backfill migration before enforcing the constraint.
7. Record Flyway history/checksum, JDBC metadata, and repository assertions.
8. Explain why a clean bootstrap test does not replace an upgrade test with historical data.

## 30. Given–When–Then Matrix

| Given | When | Then |
| --- | --- | --- |
| PostgreSQLContainer ready | Spring JPA slice builds context | JDBC metadata is PostgreSQL |
| Empty database | Flyway V1 executes | Table/index/constraints created |
| Entity and V1 match | Hibernate `ddl-auto=validate` | Context starts |
| Entity declares unmigrated column | Hibernate validate | Context fails, does not auto-create table |
| New enrollment | Save, flush, clear, load | All fields round-trip accurately |
| Two tenants with same student/course IDs | Query for tenant A | Does not return row B |
| Two rows with identical timestamp | Query OrderByCreatedAtAscIdAsc | Deterministic order |
| Same tenant/student/course | Write two rows with different IDs | UNIQUE constraint blocks second row |
| Different tenant | Write duplicate student/course | Allowed per UNIQUE in migration |
| Invalid status | JDBC INSERT | CHECK blocks data |
| Null tenant | JDBC INSERT | NOT NULL blocks data |
| Entity flushed only, uncommitted | Another transaction reads | Uncommitted data not visible |
| Committed fixture | New transaction reads | Data visible |
| Detached entity with old version | New transaction already updated | Stale merge rejected |
| Rollback test method | Method finishes | Rows from that transaction are rolled back |
| Worker/HTTP request commits independently | Test method rolls back | Does not auto-roll back worker transaction |
| Altered Flyway history | Context bootstrap | Reports migration mismatch |
| Spring context reuses old endpoint | Container stopped | Exposes stale lifecycle setup |
| No Docker | Testcontainers start | Clear infrastructure failure |
| Existing V1 data | Flyway upgrades to V2 | Existing rows preserved accurately |
| Multiple CI shards | Run tests with separate owners | No data/cleanup collisions |

## 31. Common Learner Mistakes

### Mistake 1 — Testing a Repository with Mockito and Calling It an Integration Test

`verify(repository).save(...)` only checks how the service interacts with a mock. It emits no SQL, does not verify Flyway, and does not exercise constraints. Keep mocks for unit tests; a JPA lab must use the real repository implementation.

### Mistake 2 — Using H2 Because `@DataJpaTest` Picks It by Default

If the slice auto-replaces the DataSource with an embedded database, Hibernate/SQL semantics may differ from PostgreSQL. Add `replace=NONE` and verify JDBC metadata with a positive control test.

### Mistake 3 — Letting Hibernate Create/Update the Schema

Doing so lets the ORM compensate for missing tables/columns in migrations. For Flyway tests, choose `ddl-auto=validate` so the real migration remains the source of truth.

### Mistake 4 — Reading an Object from the First-Level Cache and Assuming the DB Saved It

`repository.save` followed by `findById` in the same context can return the managed entity. Use `flush`/`clear` before querying to verify the round-trip.

### Mistake 5 — Catching a Constraint Violation Too Early

If SQL is only emitted at flush/commit, `assertThrows` around `save` may miss the error. Use `saveAndFlush` or `entityManager.flush`.

### Mistake 6 — Continuing to SELECT Inside a Failed Transaction

PostgreSQL may report `current transaction is aborted`. Stop and roll back the transaction, then query in a new transaction.

### Mistake 7 — Using the Same Transaction to Simulate Two Concurrent Updaters

Two `findById` calls in the same persistence context do not produce stale copies. Use detached entities and independent transactions for optimistic locking.

### Mistake 8 — Assuming Test Rollback Cleans Up Everything

Commits from an HTTP server, Kafka consumer, `TransactionTemplate`, or background worker are not rolled back by the test thread. Clean up owner resources in a separate transaction.

### Mistake 9 — Static Container Stopping Before a Cached Context

Spring contexts retain the DataSource pointing to the old port; subsequent classes fail intermittently. Align lifecycles or prevent invalid context reuse.

### Mistake 10 — Testing Ordering Without a Tiebreaker

PostgreSQL does not guarantee natural row order. Sort by `createdAt` and `id` so the test has a deterministic oracle.

## 32. Self-Assessment Questions

1. At which boundary does a JPA repository integration test differ from a mocked-repository unit test?
2. Why must Flyway be the source of truth instead of Hibernate `ddl-auto=create`?
3. How does `@DataJpaTest` differ from `@SpringBootTest` in Spring context initialization?
4. What is the role of `@AutoConfigureTestDatabase(replace=NONE)`?
5. When does `@DynamicPropertySource` receive the JDBC URL from PostgreSQLContainer?
6. What evidence confirms the DataSource actually uses PostgreSQL?
7. Can Flyway execution be proven merely by checking that the table exists?
8. Why query `flyway_schema_history` and cross-check `ddl-auto`?
9. How do `save`, `flush`, and `commit` differ?
10. Why does `clear` help detect mapping errors during round-trips?
11. Which columns are in the lesson's unique constraint, and why?
12. Why does tenant isolation in the repository not automatically prove API authorization?
13. When does the error occur if a duplicate entity is only passed to `save` without flushing?
14. Why can a PostgreSQL transaction become aborted after a DB constraint violation?
15. How must a test that both catches a DB error and queries afterward separate transactions?
16. What does Hibernate's `@Version` control?
17. Why do two reads of the same entity in one persistence context fail to test optimistic locking?
18. How does `@Transactional(propagation=NOT_SUPPORTED)` on a test method help test committed state?
19. Why does `@DataJpaTest` rollback not roll back an HTTP worker thread?
20. What timezone considerations apply when testing `Instant` and `TIMESTAMPTZ`?
21. Why can `ORDER BY created_at` be non-deterministic?
22. Why does the optimizer not necessarily use an index on a table with a few rows?
23. How does a clean bootstrap test differ from a V1 → V2 upgrade test?
24. Why must a V1 migration already deployed in other environments not be edited?
25. When should you use a dedicated PostgreSQLContainer vs a dedicated schema?
26. Why can a cached Spring context end up with a stale JDBC URL?
27. Which cases show a test failed due to infrastructure rather than repository logic?
28. Which CI artifacts help reproduce a schema migration failure locally?
29. Why does this lab not need Kafka/Redis yet even though the module is integration testing?
30. When should the test be expanded to API/service layers to verify additional contracts?

## 33. Pre-CI Delivery Checklist

- [ ] JUnit actually discovers/executes the test class in the right Gradle task.
- [ ] Spring Data JPA, PostgreSQL JDBC, Flyway, and Testcontainers dependencies are compatible.
- [ ] Docker daemon is running and the runner has sufficient CPU/RAM/disk.
- [ ] PostgreSQL JDBC metadata positive control PASSED.
- [ ] `@DataJpaTest` does not auto-replace with H2/embedded DB.
- [ ] `spring.jpa.hibernate.ddl-auto=validate`, not `create`/`update`.
- [ ] Flyway V1/V2 ran successfully, with valid checksum/history.
- [ ] Schema/column types, enum, UUID, Instant, and version mappings match.
- [ ] Insert/flush/clear/reload actually traverses the database.
- [ ] Tenant isolation is tested with at least two tenants.
- [ ] Sorting includes a tiebreaker to prevent flakiness.
- [ ] UNIQUE, CHECK, and NOT NULL are tested at the PostgreSQL level.
- [ ] Negative DB tests do not continue querying inside an aborted transaction.
- [ ] Optimistic locking uses two independent persistence contexts/transactions.
- [ ] Commit visibility is distinguished from the test's default rollback.
- [ ] Fixtures use unique IDs/namespaces per owner, without hardcoded cross-shard collisions.
- [ ] Cleanup deletes only committed rows created by the test.
- [ ] No `TRUNCATE`/`DROP SCHEMA` runs on shared resources.
- [ ] Spring context/cache lifetime aligns with Testcontainers lifecycle.
- [ ] Clean bootstrap and migration upgrade have clear scope/acceptance criteria.
- [ ] No absolute performance assertions are made from a DB with only a few rows.
- [ ] Results outside the repository boundary are not claimed as verified.
- [ ] JUnit XML, Flyway logs, container logs, and execution contract are retained on failure.
- [ ] Rerun commands are provided for Linux/macOS and Windows PowerShell.
- [ ] Logs contain no passwords, tokens, or real student data.
- [ ] Content has been saved/read back; dedicated academic Content QA remains a subsequent step.

## 34. Summary

**Verifying a JPA repository with a real database container and real migrations is an integration test at the ORM – JDBC – PostgreSQL – DDL boundary.** PostgreSQL Testcontainers provides a real database engine, Flyway creates a versioned schema with real constraints, Spring `@DataJpaTest` wires the repository/Hibernate/transaction manager into the test, and `ddl-auto=validate` prevents Hibernate from masking missing migrations.

An evidence-backed test does more than call `save()`: it **flushes, clears, and queries again**, verifies tenant isolation, UNIQUE/CHECK/NOT NULL constraints, deterministic ordering, and uses independent transactions when proving commit visibility or optimistic locking. With proper management of fixture ownership, migration evolution, Spring context/Testcontainers lifecycle, and CI logs, a repository test suite stays small enough to run frequently while real enough to catch JPA/SQL/schema bugs that mock-based unit tests cannot detect.
