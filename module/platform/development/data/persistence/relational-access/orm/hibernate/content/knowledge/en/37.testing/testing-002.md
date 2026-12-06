# Provisioning a Real Database with Testcontainers When Needed

## 1. When Does a Test Need a Real Database?

A repository can run fine on H2 yet fail when deployed to PostgreSQL or MySQL. The reason is that **a database is not just a place to store a few rows of data**. Each management system has its own SQL dialect, data types, comparison rules, NULL handling, indexes, locking, transaction isolation, DDL, and specific features.

For example, an application uses a PostgreSQL partial unique index:

~~~sql
CREATE UNIQUE INDEX ux_users_active_email
ON users (tenant_id, normalized_email)
WHERE deleted_at IS NULL;
~~~

A test using H2 may not properly support the syntax or semantics of this index. If the test only uses H2, it does not prove that production PostgreSQL will block two active accounts with the same email.

**Testcontainers** allows starting a real database inside a Docker container for tests, connecting the application via JDBC like a normal database, and then stopping and cleaning up the container according to the test lifecycle.

This lesson belongs to the **Testing** chapter of the *Data Persistence Relational Access ORM Hibernate* module. The focus is knowing **when a real database is needed**, how to provision and manage containers, integrate with Spring/JPA/Hibernate, and keep tests reliable.

### 1.1. Objectives

After this lesson, you can:

1. Choose among mocks, H2, and a real database based on the test goal.
2. Start PostgreSQL/MySQL using Testcontainers with JUnit Jupiter.
3. Wire a Spring Boot datasource via `@ServiceConnection` or `@DynamicPropertySource`.
4. Run Flyway/Liquibase migrations and Hibernate schema validation against a database container.
5. Test SQL dialects, unique constraints, partial indexes, locking, isolation, and native queries.
6. Manage transactions/test data so commit or concurrency bugs are not accidentally hidden.
7. Avoid issues with container lifecycles, Spring context caching, parallel tests, and CI.
8. Build reproducible integration tests that do not depend on a shared developer database.

## 2. Test Pyramid: Not Every Test Needs a Container

A real database provides high confidence for DB-dependent behavior, but has startup, resource, and time costs. There is no need to turn every unit test into an integration test.

| Test type | What to use? | Question answered |
|---|---|---|
| Domain logic unit test | No DB needed; mock dependencies if needed | Are the Java/domain rules correct? |
| Simple repository/service test | H2 may suffice if SQL/mapping is portable | Do JPQL, basic mappings, and wiring work? |
| ORM integration test | Database matching production engine/version | Does Hibernate generate SQL and manage transactions properly? |
| Migration/schema test | Real database + migration tool | Can DDL/indexes/constraints be created on the target DB? |
| Concurrency/locking test | Real database, separate transactions/connections | Are unique, lock, isolation, and optimistic/pessimistic behaviors right? |
| End-to-end test | Production-like stack, possibly including DB container | Do integrated components work together? |

### 2.1. When Is H2 Usually Sufficient?

H2 can be suitable when testing:
- A domain/service rule independent of the DB.
- Basic JPA CRUD, portable JPQL.
- Standard entity and association mappings.
- A simple repository query not using vendor-specific functions.
- Application-level transaction logic without verifying DB-specific locking/behavior.

However, H2 is **not automatically equivalent** to PostgreSQL/MySQL just because both support SQL and JDBC.

### 2.2. When Should You Use a Real Database?

Use Testcontainers when a test depends on one or more of the following:

- Partial/filtered unique indexes or generated columns.
- JSON/JSONB, arrays, enums, UUIDs, spatial types, full-text search.
- Native SQL, stored procedures, functions, or dialect-specific syntax.
- Collation, case sensitivity, Unicode comparison, and NULL semantics.
- Foreign keys, CHECK constraints, cascades, and deferrable constraints.
- Locking, transaction isolation, deadlocks, and concurrent writes.
- Optimistic/pessimistic locking and `@Version`.
- Flyway/Liquibase migrations, extensions, triggers, generated columns.
- Hibernate SQL generation differences across dialects.
- Query plans, indexes, and database-specific performance behavior.

A practical rule: **test whatever can fail on the production database using that same type of database**.

### 2.3. Testcontainers Does Not Replace All Tests

You should not spin up a container for simple checks such as:
- An email normalization function.
- A pure Java tax calculation method.
- A DTO mapper with no DB access.
- A validation rule independent of the database.

Separating fast tests from integration tests gives developers a fast feedback loop and clearer failure triage in CI.

## 3. How Does Testcontainers Work?

Testcontainers is a Java library that controls a container runtime (usually Docker) to launch services for tests. Test code creates a container object, configures the image/credentials/database, waits for the service to be ready, and then retrieves the dynamically mapped JDBC URL/host/port.

~~~text
JUnit test starts
       |
       v
Testcontainers requests Docker
       |
       v
Start PostgreSQL container
       |
       +--> wait until database accepts connections
       |
       v
Expose mapped host/port + JDBC URL
       |
       v
Spring DataSource / Hibernate / JDBC
       |
       v
Run test + migrations + assertions
       |
       v
Stop container / cleanup resources
~~~

### 3.1. Why Is the Port Usually Not Fixed?

A PostgreSQL container may listen on port 5432 **inside the container**, while Testcontainers typically maps it to an available host port. Do not hard-code `localhost:5432` in tests; get connection details from the container or Spring Boot service connection.

This allows:
- Multiple test suites running in parallel.
- Developers having local PostgreSQL on port 5432 without conflicts.
- CI not needing a pre-configured fixed database service.
- Tests using isolated credentials/databases.

### 3.2. Requirements on Local Machine / CI

- Project-compatible Java/JDK.
- Build tool (Gradle/Maven).
- Running Docker Engine or Docker Desktop, or a compatible container runtime supported by Testcontainers.
- Access permissions to the Docker socket/daemon.
- Network and image registry access to pull database images the first time.
- Adequate disk/RAM capacity.

If the Docker daemon is not running, Testcontainers cannot create a database in Java by itself. Failures usually lie in the container runtime/permissions/image pull, not Hibernate.

### 3.3. Pick a Specific Image, Do Not Use latest

Example:

~~~java
new PostgreSQLContainer<>("postgres:16.4-alpine");
~~~

In real projects, choose a version matching production, pinning major/minor/patch or image digest per policy. Avoid `postgres:latest` because a new pull can change behavior and cause tests to differ between developers/CI.

Database image versions need to be compatible with:
- Production engine/version.
- Migration scripts.
- Extensions.
- JDBC driver.
- SQL syntax used.
- CI architecture.

## 4. Dependencies in Gradle and Maven

The examples below illustrate common Testcontainers 1.x APIs and Spring Boot 3.1+ integration. Use the BOM/version managed by the project and imports matching the installed Testcontainers major version; **do not mix modules from different major versions**.

### 4.1. Gradle Kotlin DSL

~~~kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")

    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
}
~~~

If the project lacks dependency management controlling the Testcontainers version, import the Testcontainers BOM at a single version:

~~~kotlin
dependencies {
    testImplementation(platform("org.testcontainers:testcontainers-bom:$testcontainersVersion"))
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
}
~~~

`testcontainersVersion` is a project-managed Gradle property/version, not a dependency declared by itself here. If the Spring Boot BOM already manages a compatible version, avoid declaring two conflicting BOMs.

### 4.2. Gradle Groovy DSL

~~~groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:postgresql'
}
~~~

### 4.3. Maven

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-testcontainers</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>postgresql</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

If Spring Boot dependency management does not yet manage Testcontainers, import `org.testcontainers:testcontainers-bom` in `dependencyManagement`. Do not pick independent versions for individual Testcontainers modules.

### 4.4. If Using MySQL

Replace the PostgreSQL module with the corresponding MySQL module:

~~~kotlin
testImplementation("org.testcontainers:mysql")
~~~

Commonly used container class in the 1.x API:

~~~java
MySQLContainer<?> mysql =
    new MySQLContainer<>("mysql:8.4");
~~~

Pick an image with the same major/version/collation as the target environment. If production uses MariaDB, test with a MariaDB container rather than assuming MySQL is equivalent.

### 4.5. The JDBC Driver Is Still Needed

The Testcontainers module does not necessarily replace the JDBC driver used by the application. For example, the PostgreSQL driver:

~~~kotlin
runtimeOnly("org.postgresql:postgresql")
~~~

If Spring Boot needs the driver on the test runtime, the dependency scope must cover test runtime (e.g., `runtimeOnly` in the main source set or `testRuntimeOnly` depending on project layout). MySQL uses its corresponding driver.

## 5. Testing the Database Directly with JUnit Jupiter

Before integrating Spring, you can verify Testcontainers works using plain JDBC.

### 5.1. Basic PostgreSQLContainer

~~~java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.Statement;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Testcontainers
class PostgreSqlContainerTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16.4-alpine")
            .withDatabaseName("app_test")
            .withUsername("test")
            .withPassword("test");

    @Test
    void connectsToRealPostgres() throws Exception {
        try (Connection connection = DriverManager.getConnection(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword());
             Statement statement = connection.createStatement();
             ResultSet result = statement.executeQuery(
                "select current_database()")) {

            result.next();
            assertEquals("app_test", result.getString(1));
        }
    }
}
~~~

`@Testcontainers` registers the JUnit Jupiter extension; `@Container static` indicates the container is started once for the class and stopped after the class per the extension lifecycle.

### 5.2. Getting Connection Details from the Container

| Method | Value |
|---|---|
| `getJdbcUrl()` | JDBC URL with mapped host/port |
| `getUsername()` | Configured DB username |
| `getPassword()` | Configured password |
| `getHost()` | Host accessible by the test process |
| `getMappedPort(5432)` | Host port mapped from the internal container port |

Do not construct the JDBC URL by manually concatenating `localhost:5432`. The port can change on each run.

### 5.3. Running an SQL Init Script

~~~java
static final PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16.4-alpine")
        .withDatabaseName("app_test")
        .withUsername("test")
        .withPassword("test")
        .withInitScript("db/container-init.sql");
~~~

`withInitScript` locates the script on the test classpath and runs it when the database container initializes per the module contract.

Use this script for container-specific bootstrapping, such as creating required extensions/roles. If the application uses Flyway/Liquibase, **let the application's migration tool create business schemas** to avoid having two sources of schema definitions that easily drift apart.

### 5.4. Direct MySQL Container

~~~java
import org.testcontainers.containers.MySQLContainer;

@Testcontainers
class MySqlContainerTest {

    @Container
    static final MySQLContainer<?> mysql =
        new MySQLContainer<>("mysql:8.4")
            .withDatabaseName("app_test")
            .withUsername("test")
            .withPassword("test");

    @Test
    void usesTargetDatabase() throws Exception {
        try (Connection connection = DriverManager.getConnection(
                mysql.getJdbcUrl(),
                mysql.getUsername(),
                mysql.getPassword())) {

            assertTrue(connection.isValid(2));
        }
    }
}
~~~

If testing collation, timezone, or SQL modes, configure them properly in the container/database and assert via SQL. A MySQL container of the "same engine" with a different collation/SQL mode still may not represent production.

## 6. Connecting Spring Boot via @ServiceConnection

Spring Boot 3.1+ supports service connection integration for several Testcontainers modules. The `@ServiceConnection` annotation lets Boot infer connection details from the container object.

### 6.1. Simple Usage on a Test Class

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
class UserRepositoryIntegrationTest {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16.4-alpine")
            .withDatabaseName("app_test")
            .withUsername("test")
            .withPassword("test");

    @Autowired
    UserRepository userRepository;

    @Test
    void loadsUsersFromPostgres() {
        // Perform repository assertions.
    }
}
~~~

Requires the `spring-boot-testcontainers` dependency in test scope and the corresponding Testcontainers module. Boot obtains connection details from the container, so manually declaring `spring.datasource.url`, username/password for this container is usually unnecessary.

### 6.2. @DataJpaTest Requires Attention to Replacing DataSource

`@DataJpaTest` is a JPA-focused slice test. By default configuration, Spring Boot may replace the datasource with an embedded database if present on the classpath.

When wanting to use a PostgreSQL container, declare:

~~~java
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@Testcontainers
class UserRepositoryJpaTest {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16.4-alpine")
            .withDatabaseName("app_test")
            .withUsername("test")
            .withPassword("test");

    @Autowired
    UserRepository repository;

    @Test
    void savesAndFindsUser() {
        // Arrange/act/assert with the DB container.
    }
}
~~~

`replace = NONE` tells Spring Boot to keep the configured datasource rather than automatically replacing it with an embedded DB. Confirm the test actually connects to the container via logs/connection metadata during initial setup.

### 6.3. @ServiceConnection with @TestConfiguration

When multiple test classes share one Spring context, the container can be declared as a bean in test configuration so its lifecycle is tied to the Spring context:

~~~java
@TestConfiguration(proxyBeanMethods = false)
class DatabaseContainerConfiguration {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgresContainer() {
        return new PostgreSQLContainer<>("postgres:16.4-alpine")
            .withDatabaseName("app_test")
            .withUsername("test")
            .withPassword("test");
    }
}
~~~

Import the config into the test:

~~~java
@SpringBootTest
@Import(DatabaseContainerConfiguration.class)
class UserServiceIntegrationTest {
    // Tests...
}
~~~

Spring Boot can manage the container bean lifecycle alongside the ApplicationContext. This is useful when Spring TestContext caches contexts and multiple test classes reuse the same configuration.

**Verify the exact Spring Boot version**: service connection packages/behavior and container bean lifecycle depend on the version. If corresponding support is absent, use `@DynamicPropertySource`.

## 7. Manual Connection with @DynamicPropertySource

Before Spring Boot service connections, or when custom properties are needed, use `@DynamicPropertySource`.

### 7.1. Spring Boot Example

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
class UserRepositoryDynamicPropertyTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16.4-alpine")
            .withDatabaseName("app_test")
            .withUsername("test")
            .withPassword("test");

    @DynamicPropertySource
    static void datasourceProperties(
            DynamicPropertyRegistry registry) {

        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add(
            "spring.datasource.driver-class-name",
            postgres::getDriverClassName
        );
    }
}
~~~

`@DynamicPropertySource` is a static method receiving `DynamicPropertyRegistry`; suppliers are used to register dynamic property values.

### 7.2. Custom DataSource or Migration DataSource

If the project configures a datasource under a custom prefix, register the exact keys read by the configuration class. If Flyway uses a separate datasource, configure the migration connection per the architecture; do not assume setting only `spring.datasource.*` covers every DataSource.

Do not hard-code container ports/passwords into `application-test.yml`. Container details must come from the runtime object.

### 7.3. Choosing a Connection Approach

| Approach | Suitable when |
|---|---|
| `@ServiceConnection` | Spring Boot version supports it and the container module is recognized |
| `@DynamicPropertySource` | Broad compatibility, custom property keys, or service connections are not used |
| Manual JDBC | Standalone JDBC tests or frameworks without automatic integration |
| Testcontainers JDBC URL | Wanting to spin up the container from the datasource URL and the use case fits |

Do not declare both a service connection and dynamic properties for the same datasource without reason; prefer one clear source of connection configuration.

## 8. Testcontainers JDBC URL

Testcontainers has a JDBC module allowing URLs of the form:

~~~properties
spring.datasource.url=jdbc:tc:postgresql:16.4:///app_test
spring.datasource.username=test
spring.datasource.password=test
~~~

When the corresponding JDBC driver/module is configured, the container can be created when the datasource is used. Exact syntax and options depend on the Testcontainers version/module.

Pros:
- Less container object boilerplate in tests.
- Fits applications using standard datasource configs.
- Can integrate init scripts following Testcontainers JDBC URL conventions.

Limitations:
- Lifecycle and startup timing are less explicit than with a container field/bean.
- Not easily passed as a container object to `@ServiceConnection`.
- Custom ports, network aliases, wait strategies, and advanced configuration can be hard to express.
- Requires the corresponding JDBC module and driver.
- With Spring context caching, you still need to understand datasource/container lifecycles.

If tests need fine-grained container control, **container object + service connection/dynamic properties** is usually easier to read and debug.

## 9. Running Flyway/Liquibase Against a Database Container

A meaningful integration test needs to verify the **application's real schema**, not just a manually created test table.

### 9.1. Using Flyway Migrations Like Production

Example layout:

~~~text
src/
  main/
    resources/
      db/
        migration/
          V1__create_users.sql
          V2__active_email_unique_index.sql
  test/
    java/
      ...UserRepositoryIntegrationTest.java
~~~

Migration `V1__create_users.sql`:

~~~sql
CREATE TABLE users (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    normalized_email VARCHAR(320) NOT NULL,
    deleted_at TIMESTAMP NULL
);
~~~

Migration `V2__active_email_unique_index.sql` on PostgreSQL:

~~~sql
CREATE UNIQUE INDEX ux_users_active_tenant_email
ON users (tenant_id, normalized_email)
WHERE deleted_at IS NULL;
~~~

When the Spring context starts, Flyway applies migrations to the container database. Tests verify the constraint is created properly on the production engine.

### 9.2. Configuring Hibernate Schema Validation

If Flyway/Liquibase is the source of truth for the schema, configure Hibernate only to validate:

~~~properties
spring.jpa.hibernate.ddl-auto=validate
spring.flyway.enabled=true
~~~

This lets Hibernate check mapping/schema compatibility to the extent it supports. However, Hibernate schema validation **does not guarantee** partial-index predicates, triggers, collations, generated expressions, or all database-specific DDL are accurate. Integration tests must check the behavior/catalog of those objects.

Do not use `ddl-auto=create-drop` in migration tests if the goal is to verify production migrations; Hibernate could generate its own schema, causing tests to miss migration errors.

### 9.3. Liquibase

If the application uses Liquibase, let Liquibase run the official changelog when the Spring context starts. Changesets can have preconditions or database-specific SQL blocks per DB support.

Do not create the test schema with a separate SQL file if production uses Liquibase, because the two schemas can drift.

### 9.4. Container Init Script Is Not a Migration Tool

`withInitScript("db/container-init.sql")` runs a bootstrap script when the database container initializes. It can be used to:
- Create PostgreSQL extensions required before migrations.
- Create test-specific roles/permissions.
- Set up a small database bootstrap.

Avoid putting all application tables in both an init script and Flyway. Having two DDL sources lets tests pass while real migrations fail.

### 9.5. Testing Migrations on an Empty Database

A good test should create a fresh container/database or clean schema, then:
1. Start the application context.
2. Let Flyway/Liquibase run from scratch.
3. Verify migration version/history.
4. Perform repository operations.
5. Assert constraint/index behavior.
6. Stop/clean up the container.

This catches migrations that only work when a developer's DB already had pre-existing objects.

## 10. Testing Data and Transactions Purposefully

### 10.1. @DataJpaTest Normally Rolls Back Each Test

`@DataJpaTest` normally runs tests in a transaction and rolls back when the test ends. This helps isolation, but can hide certain bugs:
- Commit-time constraints/deferred constraints.
- After-commit listeners.
- Transaction visibility from another connection.
- Background workers needing to read committed data.
- Locking between two transactions.

`entityManager.flush()` emits SQL and checks many constraints right inside the test, but **flush is not commit**. With deferred constraints, errors may only surface at transaction commit.

### 10.2. Using TestEntityManager to Verify Persistence

~~~java
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class UserPersistenceTest {

    @Autowired
    TestEntityManager entityManager;

    @Test
    void persistsAndReloads() {
        User user = new User("a@example.com");

        entityManager.persist(user);
        entityManager.flush();

        Long id = user.getId();
        entityManager.clear();

        User reloaded = entityManager.find(User.class, id);
        assertEquals("a@example.com", reloaded.getEmail());
    }
}
~~~

`clear()` detaches managed objects in the persistence context, ensuring the subsequent `find` reloads per DB/cache semantics rather than returning the currently managed object. If second-level cache is enabled, a separate cache policy may be needed to test a DB round trip.

### 10.3. Do Not Only Assert Object State Before Flush

~~~java
User user = new User("a@example.com");
repository.save(user);

assertNotNull(user.getId());
~~~

This does not yet prove SQL succeeded or the transaction committed. With an IDENTITY generator, INSERT may run early; other generators may allocate IDs beforehand. If the test intends to prove a DB constraint, flush or complete the transaction and re-query from a new context.

### 10.4. Testing a Real Commit When Needed

You can use `TransactionTemplate` or Spring `TestTransaction` to intentionally terminate a transaction:

~~~java
transactionTemplate.executeWithoutResult(status -> {
    repository.save(user);
    // TransactionTemplate commits when the callback finishes normally.
});
~~~

Then read in a new transaction. If the test method itself is wrapped in `@Transactional`, TransactionTemplate by default may join the current transaction per propagation; to get an independent commit, configure appropriate boundaries and understand rollback test semantics.

**Do not add `@Commit` to every test just to "make sure it wrote to the DB"**; doing so can leave test data across tests and break isolation.

### 10.5. Seeding Data After Migration

Options:
- Builders/factories creating entities through JPA when testing the ORM lifecycle.
- `@Sql` running SQL fixtures when exact or database-specific data is needed.
- Test data builders in code.
- Separate datasets per test class.

Whichever option you choose, ensure fixtures do not create test-order dependencies and cleanup does not delete another test's data.

## 11. Testing Database-Specific Constraints with Testcontainers

### 11.1. PostgreSQL Partial Unique Index Example

Suppose a migration created:

~~~sql
CREATE UNIQUE INDEX ux_users_active_tenant_email
ON users (tenant_id, normalized_email)
WHERE deleted_at IS NULL;
~~~

Test:

~~~java
@Test
void allowsManyDeletedRowsButOnlyOneActiveEmail() {
    repository.saveAndFlush(
        new User(7L, "a@example.com", Instant.parse("2025-01-01T00:00:00Z"))
    );
    repository.saveAndFlush(
        new User(7L, "a@example.com", Instant.parse("2025-02-01T00:00:00Z"))
    );

    repository.saveAndFlush(
        new User(7L, "a@example.com", null)
    );

    assertThrows(
        DataIntegrityViolationException.class,
        () -> repository.saveAndFlush(
            new User(7L, "a@example.com", null)
        )
    );
}
~~~

This is a conceptual example; constructors/repository mappings must match. Because an exception may mark the transaction rollback-only, do not continue repository operations in the same transaction after an expected failure assertion. If the test method is transactional by default, letting the test end and roll back is appropriate.

This test must run against a PostgreSQL container to prove a PostgreSQL partial index; H2 compatibility mode is not equivalent evidence.

### 11.2. Testing Generated Columns on MySQL

With a MySQL generated active key:
- Insert deleted rows with the same email.
- Insert one active row.
- Attempt to insert a duplicate active row and assert a unique violation.
- Soft-delete the active row, then insert a new active row.
- Restore the old row while the new row is still active and assert a conflict.
- Check the generated column value directly via SQL.

This is DB-specific behavior, so test with a MySQL container of the exact version/collation.

### 11.3. Testing Collation and Normalization

If production uses a case-insensitive collation or an expression index `lower(email)`:
- Insert `Alice@example.com`.
- Attempt to insert `alice@example.com`.
- Assert per business policy.
- Test Unicode normalization if the domain requires it.
- Test trailing spaces and DB collation rules.
- Confirm application normalization and database equality do not contradict each other.

### 11.4. Native Queries and Database Functions

If code uses:
- `jsonb_path_query`.
- `ON CONFLICT ... WHERE`.
- PostgreSQL `RETURNING`.
- MySQL `JSON_EXTRACT`.
- SQL Server filtered indexes.
- Oracle analytic/function syntax.

execute the query against the exact DB engine. Mocks only confirm the code called a method; H2 may not support the exact syntax/function semantics.


## 12. Testing Transactions, Locking, and Concurrency

### 12.1. Why Are Two Connections/Transactions Needed?

A test method running in a single transaction cannot verify two competing clients. To test concurrency, you need:
- Two separate threads.
- Two independent transactions.
- Each thread having its own persistence context/EntityManager.
- A barrier/latch synchronizing timing.
- A real database with isolation/config matching production.

**Never share the same Hibernate Session/EntityManager across threads.**

### 12.2. Example Testing a Unique Constraint Under Concurrency

Assume a Spring service/repository is injected and the DB has a unique index:

~~~java
@Test
void onlyOneConcurrentRegistrationCanCommit() throws Exception {
    CyclicBarrier barrier = new CyclicBarrier(2);

    Callable<Boolean> attempt = () -> {
        try {
            transactionTemplate.executeWithoutResult(status -> {
                boolean exists = repository
                    .existsByTenantIdAndEmail(7L, "race@example.com");

                await(barrier);

                if (exists) {
                    throw new DuplicateEmailException();
                }

                repository.saveAndFlush(
                    new User(7L, "race@example.com")
                );
            });
            return true;
        } catch (DataIntegrityViolationException ex) {
            return false;
        }
    };

    ExecutorService pool = Executors.newFixedThreadPool(2);
    try {
        Future<Boolean> first = pool.submit(attempt);
        Future<Boolean> second = pool.submit(attempt);

        int successes =
            (first.get() ? 1 : 0) + (second.get() ? 1 : 0);

        assertEquals(1, successes);
        assertEquals(
            1,
            repository.countByTenantIdAndEmail(
                7L, "race@example.com"
            )
        );
    } finally {
        pool.shutdownNow();
    }
}
~~~

Helper for the barrier:

~~~java
private static void await(CyclicBarrier barrier) {
    try {
        barrier.await(10, TimeUnit.SECONDS);
    } catch (Exception ex) {
        throw new IllegalStateException(ex);
    }
}
~~~

This is an illustrative pattern requiring `java.util.concurrent.*` imports and matching test setup. `TransactionTemplate` must use an appropriate transaction manager; each invocation from a worker thread opens its own transaction if that thread has none.

Both transactions can observe `exists=false` and both attempt to INSERT. The unique index is the final mechanism ensuring only one row commits. Specific DBs/isolation levels may throw a unique violation, serialization failure, or deadlock; if testing a specific exception type, configure the corresponding isolation and DB version.

**Do not catch every exception as a duplicate** in production code. Concurrency tests must distinguish deterministic conflicts from infrastructure/transient errors.

### 12.3. Beware of Test Method Transactions

If the test method is annotated with `@Transactional`:
- The main thread has a test transaction.
- Worker threads do not automatically inherit the main thread's transaction.
- Uncommitted fixtures may not be visible to worker connections.
- Test rollback cleanup does not roll back transactions committed by workers.
- Tests may leave data behind if workers commit independently.

Therefore, concurrency tests should usually **omit test-level @Transactional**; create committed fixtures beforehand, run workers, and then clean up via a separate transaction or isolated database/schema.

### 12.4. Testing Optimistic Locking with @Version

To prove an optimistic conflict:
1. Two EntityManagers/transactions load the same entity and version V.
2. T1 updates and commits, bumping version to V+1.
3. T2 updates the entity with snapshot V and flushes/commits.
4. T2 must receive an optimistic locking failure per provider/transaction integration.

Do not share one EntityManager between two threads; a single persistence context is not a tool to simulate two concurrent users.

### 12.5. Testing Pessimistic Locking and Deadlocks

With `LockModeType.PESSIMISTIC_WRITE` or query locks:
- Use a real DB.
- Use separate transactions and barriers.
- Set explicit timeouts.
- Avoid hanging tests indefinitely.
- Assert lock contention/timeouts per DB/driver semantics.
- Clean up connections/threads in `finally`.

Deadlock behavior depends on execution plans, lock order, and DB engines. Do not write tests relying on JVM thread scheduling without synchronization.

## 13. Container Lifecycle and Spring TestContext Cache

This is one of the most confusing pitfalls when using Testcontainers with Spring.

### 13.1. @Container Static and Lifecycle Per Test Class

~~~java
@Testcontainers
@SpringBootTest
class FirstIntegrationTest {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16.4-alpine");
}
~~~

A `static @Container` normally starts once for the class and stops when the class finishes. However, Spring TestContext may cache the ApplicationContext to reuse for another test class.

Failure scenario:
1. Class A starts the container and the Spring context connects to it.
2. Class A finishes, and the Testcontainers extension stops the container.
3. Spring still holds the cached context.
4. Class B reuses that context.
5. The DataSource in the context points to the stopped host port/container → connection failure.

This is not a Hibernate mapping bug; it is a **lifecycle mismatch between the JUnit extension and the Spring context cache**.

### 13.2. Container Bean Tied to Spring ApplicationContext

With Spring Boot supporting service connections, declare the container in a test configuration:

~~~java
@TestConfiguration(proxyBeanMethods = false)
class SharedDatabaseTestConfiguration {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgresContainer() {
        return new PostgreSQLContainer<>("postgres:16.4-alpine")
            .withDatabaseName("app_test")
            .withUsername("test")
            .withPassword("test");
    }
}
~~~

Import the configuration into test classes sharing the context:

~~~java
@SpringBootTest
@Import(SharedDatabaseTestConfiguration.class)
class OrderIntegrationTest {
}
~~~

Container lifecycle is bound to the Spring context per Spring Boot integration. When the context closes, the container is cleaned up per the bean lifecycle.

Check the behavior of your exact Spring Boot/Testcontainers version. If using an older version, you can use the singleton container pattern or manage a suite-wide container explicitly.

### 13.3. Singleton Container Pattern

For JUnit/test suites not using a Spring-managed container bean, a singleton container started once and kept until JVM exit can reduce startup time:

~~~java
abstract class AbstractPostgresIntegrationTest {

    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16.4-alpine")
            .withDatabaseName("app_test")
            .withUsername("test")
            .withPassword("test");

    static {
        POSTGRES.start();
    }
}
~~~

Subclasses can share the same container. However:
- JVM/test suite cleanup must be managed.
- Data between test classes must be isolated.
- Parallel tests must not arbitrarily share table rows/sequence state.
- Spring contexts must be configured with connection details compatible with the singleton.
- If the test suite runs in forked JVMs, each fork has its own lifecycle/container.

The singleton pattern lowers startup cost but increases data isolation requirements.

### 13.4. Instance @Container

~~~java
@Container
PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16.4-alpine");
~~~

The container is started/stopped per test method per JUnit extension semantics. This gives strong isolation but very high startup cost, especially with hundreds of tests.

Use it when container-level isolation is genuinely required, not by default for every repository test.

### 13.5. Choosing Lifecycle by Scope

| Lifecycle | Cost | Suitable for |
|---|---|---|
| Per test method | High | Requiring completely isolated DB state / differing container configs |
| Per test class | Medium | A single test class sharing a DB where the context is not reused after container stop |
| Per Spring ApplicationContext | Usually efficient | Multiple test classes sharing the same Boot context/container bean |
| Suite/JVM singleton | Lower repeated startup | Large suites with strict data/schema reset strategies |

Do not pick a singleton purely for speed if test isolation breaks.

## 14. Parallel Tests and Shared Data

### 14.1. A Shared Container Does Not Mean Shared Test Data Is Safe

Multiple tests can run against one PostgreSQL container/database. If two tests both INSERT `test@example.com` into a unique index, one test can fail intermittently even though the code is correct.

Measures:
- Give each test unique fixture keys (UUID).
- Create separate schemas/databases per test worker if needed.
- Namespace tenant IDs.
- Use controlled cleanup.
- Disable parallelism for test groups using shared global state.
- Do not assume test transaction rollbacks cover all threads.

### 14.2. Truncate and Cleanup

PostgreSQL example:

~~~sql
TRUNCATE TABLE order_items, purchase_orders, customers
RESTART IDENTITY CASCADE;
~~~

Run only when the test owns that database/schema. `TRUNCATE ... CASCADE` can wipe related data unexpectedly if the schema is shared. Never run broad cleanups on a database shared across multiple suites.

### 14.3. Separate Databases/Schemas per Worker

A large suite can use:
- One PostgreSQL container.
- One schema per worker.
- Migrations run into each schema.
- Connection `search_path`/schema set per worker.
- Schema cleanup after the suite.

This is faster than one container per test, but requires explicit management of schemas, migration metadata, and connection settings.

### 14.4. Test Order Must Not Dictate Results

A test must never rely on "test A runs first to create the user fixture." Use separate test data builders/SQL fixtures, unique IDs, and cleanup. If a test passes when running the whole class but fails when run standalone, there is usually a shared state/lifecycle/data dependency.

## 15. CI: Running Testcontainers in Pipelines

### 15.1. CI Needs a Container Runtime

Testcontainers requires a Docker-compatible runtime. Many hosted CI runners include Docker; self-hosted runners must install it and grant socket/daemon permissions.

Pipelines need:
- Source checkout.
- JDK/build tool setup.
- Docker runtime availability.
- Pulling database images (or using an image cache).
- Running test tasks.
- Archiving logs/reports on failure.
- Cleaning up containers/volumes/networks after the job.

Never configure CI to point at a production/shared PostgreSQL database just to avoid Docker. Each job should have an ephemeral DB and independent test data.

### 15.2. When a Container Fails to Start

Check:
- Is the Docker daemon running?
- Does the runner have Docker socket permissions?
- Is `DOCKER_HOST`/Docker context pointing to the right endpoint?
- Is registry pull blocked or failing auth?
- Does the image architecture match the runner?
- Is there enough RAM/disk?
- Do ports/networks/firewalls allow it?
- Can Testcontainers Ryuk resource reaper run?

Container startup logs usually distinguish "database not ready yet" from "cannot connect to Docker."

### 15.3. Ryuk and Cleanup

Testcontainers typically uses a resource reaper (Ryuk) to clean up resources after the test process. If the CI environment blocks this container, leaked containers/volumes or startup failures may occur depending on config.

Do not disable Ryuk arbitrarily. If an environment requires custom cleanup, there must be a mechanism cleaning resources by labels/run ID with proper permissions; otherwise runners accumulate orphaned containers.

### 15.4. Do Not Silently Skip Critical Tests

Some JUnit/Testcontainers configurations can skip tests when Docker is unavailable, such as the `disabledWithoutDocker` option. This helps on developer laptops without Docker installed, but in project CI, critical integration suites should **fail fast if a Docker runtime is expected**.

Categorize clearly:
- Local optional integration profiles may skip with a clear message.
- CI release gates must confirm database integration tests actually executed.
- Never treat "0 tests executed because Docker unavailable" as a pass.

### 15.5. CI Image Caching

Large database images can slow pipelines when pulled on every job. Caching images on runners or registry mirrors helps, provided:
- Image versions/digests are pinned.
- Container state/database data is not cached as a shared test fixture.
- Image caching does not silently swap image versions.
- Containers/volumes are cleaned up after every job.

## 16. Testing Initial Data and Schemas

### 16.1. Migration Tests and Repository Tests Have Two Different Goals

A migration test answers: **can the schema be created properly from an empty database?**

A repository test answers: **do application queries/mappings work against that schema?**

A test using Hibernate auto-created schemas does not prove Flyway migrations are right. A test checking only the Flyway history table does not prove repository queries run.

### 16.2. Using Production Migrations

Spring Boot properties example:

~~~properties
spring.jpa.hibernate.ddl-auto=validate
spring.flyway.enabled=true
~~~

For Liquibase:

~~~properties
spring.jpa.hibernate.ddl-auto=validate
spring.liquibase.enabled=true
~~~

Enable only the migration tool the project actually uses. If the application uses a different profile/config for tests, verify it does not accidentally disable migrations or point to the wrong schema.

### 16.3. Seed Data: Migration or Fixture?

- Migrations hold **schema evolution** and reference data needed across all environments.
- Test fixtures hold **data serving a single test scenario**.
- Do not stuff random test users/orders into production migrations.
- Do not use test fixtures to silently patch missing schema pieces.

### 16.4. @Sql and Transactions

~~~java
@Sql(
    scripts = "/sql/users-fixture.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
@Test
void findsActiveUser() {
    // ...
}
~~~

`@Sql` runs under Spring TestContext; transaction behavior depends on `@SqlConfig`, the test transaction, and execution phase. If a script needs to commit so another thread can see it, design explicit transaction modes/boundaries rather than assuming fixtures committed.

### 16.5. Testing Schema via Migrations on an Empty Database

A useful pipeline:
- Start a clean DB container.
- Run migrations from the very first version.
- Check migration status.
- Run repository/integration tests.
- If supported by the project, test rollback/forward migrations or upgrades from a previous snapshot/schema version.
- Stop the container.

This detects migrations depending on local database state or objects created manually by a DBA outside version control.

## 17. Testing Real Hibernate Behavior

### 17.1. Dirty Checking and Flush

Use a DB container to prove:
1. Load a managed entity.
2. Change a field.
3. Flush.
4. Clear the persistence context.
5. Reload from the database.
6. Assert value/version.

~~~java
@Test
void dirtyCheckingUpdatesDatabase() {
    User user = entityManager.find(User.class, userId);

    user.rename("New name");
    entityManager.flush();
    entityManager.clear();

    User reloaded = entityManager.find(User.class, userId);
    assertEquals("New name", reloaded.getName());
}
~~~

If the test method has a transaction that rolls back at the end, the DB state is visible inside the test transaction. To confirm commits with another connection, end the transaction and query from a new context.

### 17.2. Lazy Loading and Fetch Plans

Against a real DB:
- Create multiple root entities and associations.
- Clear the persistence context before the measurement block.
- Access the association.
- Count JDBC statements or Hibernate fetch statistics.
- Try fetch join/EntityGraph/DTO/batch fetch.
- Verify no lazy SQL executes outside the service boundary.

A DB container does not automatically detect N+1; **instrumentation/query budgets are still required**.

### 17.3. Unique Constraints and Soft Delete

With active-only uniqueness:
- Insert an active row.
- Soft-delete that row.
- Insert a new active row with the same key.
- Try restoring the old row and assert a unique conflict.
- Create multiple deleted rows with the same key.
- Run an extra JDBC/native insert to confirm the DB constraint protects non-Hibernate paths too.

This is a case where a real DB shines, because partial/generated index semantics are database-specific.

### 17.4. Isolation and Visibility

A test can:
- T1 INSERTs without committing.
- T2 SELECTs the same key.
- T1 commits.
- T2 re-reads according to isolation semantics.

Do not assume every DB/isolation mode shares the same snapshot behavior. PostgreSQL READ COMMITTED, PostgreSQL REPEATABLE READ, and MySQL InnoDB isolation have different semantics. Tests must state the isolation mode and use separate transactions/connections.

### 17.5. Native SQL and Hibernate Persistence Context

When running a native UPDATE inside a transaction:
- Hibernate does not automatically update all managed object fields.
- Clear/refresh may be needed.
- Caches/query caches need separate policies.
- Constraints/triggers are still enforced by the database.

Testcontainers helps confirm the actual DB result, while L1/L2 state must still be tested using Hibernate APIs separately.

## 18. When to Use Testcontainers JDBC URL vs. Container Bean in Spring?

| Criterion | JDBC URL | Container field/bean |
|---|---|---|
| Basic setup | Very concise | Explicit container object |
| Getting mapped host/port | Less explicit | Directly from container |
| Spring Boot service connection | Not the primary path | Well supported with `@ServiceConnection` |
| Custom startup/wait/network | More limited | Flexible |
| Lifecycle across multiple Spring contexts | Requires understanding datasource lifecycle | Can bind container to context |
| Passing container to other tests | Harder | Easier |
| Suitable for | Simple JDBC/datasource tests | Spring integration/advanced config |

If a Spring Boot application uses Flyway, JPA, and many repository tests, a container bean/service connection is usually the clearer choice. If a simple JDBC test only needs a temporary database, the JDBC URL can suffice.

## 19. Common Setup Mistakes

| Symptom | Possible cause | Fix |
|---|---|---|
| Docker environment not detected | Daemon/endpoint/permissions | Check Docker context, socket, `DOCKER_HOST` |
| Container pull timeout | Registry/network/auth | Check image registry and credentials |
| Connection refused on startup | Database not ready yet or wrong guessed port | Use mapped JDBC URL and wait strategy |
| Test uses H2 instead of PostgreSQL | `@DataJpaTest` replaces datasource | Set `replace = NONE` and verify service connection |
| Spring Boot does not recognize container | Missing `spring-boot-testcontainers` or unsupported version | Check dependencies/versions |
| `@DynamicPropertySource` returns old port | Container lifecycle out of sync with Spring context | Align lifecycle with context/singleton properly |
| Class A passes, Class B connection refused | JUnit stops container while Spring context stays cached | Use container bean/context lifecycle or singleton |
| Test passes alone, fails in suite | Shared state/order/cache/parallel race | Separate fixtures, isolation, cleanup |
| Migrations do not run | Test profile disables Flyway/Liquibase or wrong datasource | Check config/property sources |
| Hibernate creates schema instead of migrations | `ddl-auto` create/create-drop | Use migration tool and validate when testing migrations |
| Migration passes on H2, fails in production | Dialect-specific SQL | Test against production DB engine |
| Unique constraint test does not fail | Embedded DB semantics differ / transaction not flushed | Test on real DB and flush/commit properly |
| Commit-time constraint not tested | `@DataJpaTest` rolls back, only flushes | Complete transaction intentionally |
| Concurrency test fails to reproduce race | Shared EntityManager or unsynchronized threads | Two separate transactions/contexts and barrier |
| Worker does not see fixture | Uncommitted fixture | Commit fixture before other transactions |
| Per-method container slows suite | Repeated startup cost | Static/context/suite container lifecycle |
| Container reuse makes tests interdependent | Old data remains | Cleanup/namespace/schema isolation |
| Orphaned containers after CI | Cleanup/Ryuk blocked | Fix runtime/permissions and cleanup policy |
| Test skipped without Docker yet CI stays green | `disabledWithoutDocker`/optional profile | CI release gate must run real suite |
| Excessive SQL logs exposing PII | Bind parameter TRACE | Disable/mask sensitive parameters |
| Test passes yet DB plan is slow | Only asserted correctness | EXPLAIN/ANALYZE and separate performance test |
| Test version differs from production | `latest` image tag | Pin DB image/version/digest |
| Unstable timezone test | Container timezone/session timezone differs | Set timezone explicitly and assert DB/JVM behavior |

## 20. A Complete Reference Setup for Spring Boot + PostgreSQL

### 20.1. Test Configuration

~~~java
@TestConfiguration(proxyBeanMethods = false)
class PostgreSqlTestConfiguration {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgresContainer() {
        return new PostgreSQLContainer<>("postgres:16.4-alpine")
            .withDatabaseName("app_test")
            .withUsername("test")
            .withPassword("test");
    }
}
~~~

### 20.2. Repository Integration Test

~~~java
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@Import(PostgreSqlTestConfiguration.class)
class UserRepositoryIntegrationTest {

    @Autowired
    UserRepository repository;

    @Autowired
    TestEntityManager entityManager;

    @Test
    void storesAndReloadsUser() {
        User user = new User(
            7L,
            "alice@example.com",
            "Alice"
        );

        repository.save(user);
        entityManager.flush();
        entityManager.clear();

        User reloaded = repository
            .findByTenantIdAndEmail(7L, "alice@example.com")
            .orElseThrow();

        assertEquals("Alice", reloaded.getDisplayName());
    }
}
~~~

Assumes `User`, the repository method, and migrations already exist. The test uses `@DataJpaTest` transaction/rollback defaults, the container bean, and DB connection details supplied by Spring Boot service connection.

### 20.3. application-test.properties

~~~properties
spring.jpa.hibernate.ddl-auto=validate

spring.flyway.enabled=true

logging.level.org.hibernate.SQL=DEBUG
~~~

Only enable SQL debug in test/local profiles when observing. Do not enable bind parameter TRACE if fixture data contains sensitive information.

### 20.4. Why Does the Example Not Let Hibernate Create Tables Automatically?

The purpose of the integration test is to verify production schema migrations and Hibernate mappings are compatible. If Hibernate generates the schema from annotations, tests may pass even when Flyway migrations are missing a partial index, trigger, or column.

## 21. Cost Decisions: When Should You Avoid Spinning Up a Container?

Testcontainers incurs startup cost and Docker dependency. You do not need one DB container per test method if safe reuse is possible.

A balanced strategy:

- Domain/unit tests: run fast, no DB.
- Basic JPA mapping tests: H2 if semantics are portable and production DB verification is unneeded.
- Repository integration: one container per Spring context or test suite.
- DB-specific tests: matching production engine/version.
- Migration/locking/concurrency tests: real container, isolated transactions/fixtures.
- Performance/load tests: production-like benchmark environment, do not extrapolate from small containers.

Container reuse only optimizes lifecycle; **it does not replace data isolation**. If a suite keeps one container running long-term, tests must strictly manage fixtures/schemas/transactions.

### 21.1. Testcontainers Reusable Mode

Some Testcontainers setups support reusing containers across local runs when opted in on developer environments. This is not a default to enable in CI:
- Stale state may linger.
- Changing versions/images/configs can cause mismatches.
- Resource cleanup is no longer as clean as ephemeral containers.
- Tests depending on leftover data can pass/fail inconsistently.

If using reusable mode, restrict it to local workflows with explicit database/schema resets; CI should use ephemeral lifecycles and deterministic cleanup.

### 21.2. Choosing Appropriate Sizing

A simple PostgreSQL container normally suffices for repository tests. However, performance benchmarks cannot extrapolate production capacity from containers with different CPU/RAM/network profiles.

Do not use Testcontainers to simulate:
- Replication clusters.
- Failover.
- Production connection pool contention.
- Distributed database topologies.
- Managed cloud database latency.

Those goals require dedicated environment/infrastructure testing.

## 22. Hands-On Exercises

### Exercise 1 — H2 or Testcontainers?

A service only sums monetary totals from Java objects without accessing the DB.

**Question:** Is a PostgreSQL container needed?

**Answer:** No. Pure Java unit tests suffice.

### Exercise 2 — Partial Unique Index

An application uses PostgreSQL `WHERE deleted_at IS NULL` in a unique index.

**Question:** Does an H2 test prove the PostgreSQL constraint is correct?

**Answer:** No. Use a PostgreSQL container of the right version and run real migrations.

### Exercise 3 — Docker Runtime

Tests report no Docker environment found.

**Question:** Is the Hibernate mapping broken?

**Answer:** Not necessarily. Check the Docker daemon, endpoint, socket/permissions, network, and image pull first.

### Exercise 4 — Port

A developer already runs local PostgreSQL on 5432, and Testcontainers starts too.

**Question:** Is a port conflict guaranteed?

**Answer:** No. Testcontainers typically maps the container port to an available host port; get the URL from the container instead of hard-coding 5432.

### Exercise 5 — Image Tag

A test uses `postgres:latest`.

**Question:** What is the risk?

**Answer:** A pull can change the engine version and semantics; pin a version/digest compatible with production.

### Exercise 6 — JUnit Static Container

What does `@Container static` on a class mean?

**Answer:** The container is reused across the test methods of the class and stopped after the class per the JUnit Testcontainers extension lifecycle.

### Exercise 7 — Instance Container

How does a non-static `@Container` field behave?

**Answer:** Usually starts/stops per test method; higher isolation but heavy startup cost.

### Exercise 8 — Spring Boot Service Connection

**Question:** Which dependency is needed besides the Testcontainers module to use `@ServiceConnection`?

**Answer:** With Spring Boot 3.1+, the `spring-boot-testcontainers` integration module in test scope, along with the appropriate Testcontainers module/driver.

### Exercise 9 — @DataJpaTest

Tests still use embedded H2 despite having a PostgreSQL container.

**Question:** Which setting needs checking?

**Answer:** `@AutoConfigureTestDatabase(replace = Replace.NONE)` and verifying the actual service connection/datasource.

### Exercise 10 — Dynamic Properties

**Question:** Why use `postgres.getJdbcUrl()` instead of `jdbc:postgresql://localhost:5432/app`?

**Answer:** Host ports are dynamically mapped; the URL from the container reflects the actual connection.

### Exercise 11 — Flyway

Production uses Flyway, yet tests only use Hibernate `create-drop`.

**Question:** Have tests verified the migrations?

**Answer:** Not yet. Use a clean container and let Flyway run production migrations; have Hibernate validate the schema.

### Exercise 12 — withInitScript

**Question:** Should the entire application schema be created in both an init script and Flyway at the same time?

**Answer:** No. That creates two schema sources prone to drifting apart. Use init scripts for specific bootstrap needs; let the migration tool create business schemas.

### Exercise 13 — flush vs commit

A test calls `entityManager.flush()` and asserts no constraint error occurred.

**Question:** Does that prove a deferred constraint commits cleanly?

**Answer:** No. Deferred constraints may only be checked at transaction commit; a real commit test is needed.

### Exercise 14 — Test Rollback

`@DataJpaTest` rolls back after each method.

**Question:** Is it suitable for testing after-commit events?

**Answer:** Not automatically. Intentionally complete a committed transaction and verify event handlers/outbox afterward.

### Exercise 15 — Concurrency

Two threads use the same EntityManager injected into a test to insert concurrently.

**Question:** Is this valid?

**Answer:** No. EntityManager/Session is not thread-safe; each thread must use its own transaction and persistence context.

### Exercise 16 — Fixture Visibility

Test setup inserts a user in an uncommitted transaction; another worker transaction cannot see the user.

**Question:** Why?

**Answer:** Other transactions do not see uncommitted data by default; commit the fixture beforehand or create it inside each worker transaction as the scenario requires.

### Exercise 17 — Spring Context Cache

Class A finishes and stops the container; Class B reuses the old Spring context.

**Question:** What error can occur?

**Answer:** DataSource points to a stopped container/port. Bind container lifecycle to a Spring context bean or use an appropriate suite singleton.

### Exercise 18 — Parallel Tests

Two tests both insert `test@example.com` on a shared database container.

**Question:** Why does one test occasionally fail?

**Answer:** Shared fixture keys and parallel execution cause unique conflicts. Use UUIDs/namespaces/schema isolation or disable parallelism for that group.

### Exercise 19 — Ryuk

CI blocks the resource reaper.

**Question:** What can happen?

**Answer:** Containers/networks/volumes may leak or startup may fail. Fix runtime/permissions/cleanup policies; do not disable cleanup without a replacement.

### Exercise 20 — Reusable Container

A developer enables reusable containers and a test passes on the second run despite failing on the first.

**Question:** What should be suspected?

**Answer:** Stale database state, unreset schema/data, or order-dependent tests. Reuse does not replace isolation.

### Exercise 21 — Optimistic Locking

Two transactions load version V; T1 commits an update, T2 commits an update.

**Question:** Should this be tested on a DB container?

**Answer:** Yes, to verify real Hibernate/DB/driver behavior; use separate EntityManagers and separate transactions.

### Exercise 22 — Native SQL

The application executes PostgreSQL `ON CONFLICT ... RETURNING`.

**Question:** Can it be tested only with H2?

**Answer:** No, if you want to verify PostgreSQL syntax/semantics. Use a PostgreSQL container.

### Exercise 23 — Testing Migrations

An index creation migration fails on a clean container yet passes on the local DB.

**Question:** What does that suggest?

**Answer:** The local DB may have pre-existing object/data state; a clean container catches non-reproducible migrations.

### Exercise 24 — Testcontainers and Performance

A query takes 20 ms inside a laptop container.

**Question:** Can you conclude production queries take under 20 ms?

**Answer:** No. Testcontainers primarily verifies behavior/compatibility; performance requires matching environments, datasets, hardware, networks, and load.

## 23. Project Adoption Checklist

Before adding Testcontainers to a module, determine:

1. Which real-DB-dependent behaviors does the test need to verify?
2. What is the production engine/version?
3. Are specific extensions, collations, timezones, or SQL modes required?
4. Are Testcontainers/JUnit/Spring Boot versions managed by a BOM?
5. Is a Docker runtime available locally and in CI?
6. Is container lifecycle bound to test classes or Spring ApplicationContexts?
7. Can Spring TestContext caching reuse a context after a container stops?
8. Does `@DataJpaTest` accidentally replace the datasource with an embedded DB?
9. Do production Flyway/Liquibase migrations run from an empty DB?
10. Does Hibernate `ddl-auto` mask migration failures?
11. Are fixtures isolated and parallel-safe?
12. Does the test need a real commit or two independent transactions?
13. Do database-specific assertions run on the right engine/version?
14. Do SQL/bind logs accidentally expose sensitive data?
15. Does CI actually run the integration suite, or skip when Docker is unavailable?
16. Does container/volume/network cleanup work?
17. Does container reuse create stale state?
18. Are performance claims measured in a suitable benchmark environment?

## 24. Summary

### 24.1. Quick Selection Guide

| Need | Choice |
|---|---|
| Testing pure Java domain | Unit test, no DB |
| Basic portable CRUD/JPQL | H2 may suffice |
| PostgreSQL partial indexes/JSONB/ON CONFLICT | PostgreSQL Testcontainer |
| MySQL generated columns/collation | MySQL Testcontainer |
| Flyway/Liquibase migrations | Clean DB container + real migrations |
| Locking/concurrency/transaction isolation | DB container + separate connections/transactions |
| Spring Boot integration | Container bean + `@ServiceConnection` or `@DynamicPropertySource` |
| Large test suites sharing Spring context | Context/suite-scoped container lifecycle |
| Production-like performance/load | Dedicated benchmark environment, do not extrapolate from small containers |

### 24.2. Five Principles

1. **Use a real DB when behavior depends on a real DB.** H2 cannot prove every PostgreSQL/MySQL semantic.
2. **Let production migrations create the schema.** Do not use Hibernate schema generation and accidentally miss DDL bugs.
3. **Manage lifecycle alongside the test context.** A stopped container with a cached Spring context is a common failure source.
4. **Separate transactions and persistence contexts in concurrency tests.** Never share an EntityManager/Session across threads.
5. **Container reuse does not mean data isolation.** Use fixtures, schema/tenant namespaces, and explicit cleanup.

### 24.3. Mnemonic Diagram

~~~text
Need a real DB?
        |
        +-- No: unit/H2 test fits
        |
        +-- Yes: pick production engine/version
                    |
                    v
              Testcontainers
                    |
                    v
         Start DB + wait strategy
                    |
                    v
          Spring DataSource connection
                    |
                    v
        Flyway/Liquibase migrations
                    |
                    v
        Hibernate validate + fixtures
                    |
                    v
       Test query/constraint/transaction
                    |
                    v
      Assertions + cleanup + CI reporting
~~~

A useful diagnostic question:

> "What does this test need to prove that mocks or H2 cannot prove, and which database/version is it running against?"

## Official Documentation

- [Testcontainers for Java](https://java.testcontainers.org/) — installation guide, modules, and lifecycle.
- [Testcontainers JUnit 5 Quickstart](https://java.testcontainers.org/test_framework_integration/junit_5/) — `@Testcontainers`, `@Container`, and JUnit Jupiter.
- [Testcontainers PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/) — PostgreSQL container, JDBC URL, and init scripts.
- [Testcontainers MySQL Module](https://java.testcontainers.org/modules/databases/mysql/) — MySQL container.
- [Testcontainers JDBC Support](https://java.testcontainers.org/modules/databases/jdbc/) — JDBC URL integration.
- [Testcontainers Lifecycle and Reusable Containers](https://java.testcontainers.org/features/reuse/) — resource lifecycle/reuse caveats.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html) — service connections and container integration.
- [Spring Boot — Data JPA](https://docs.spring.io/spring-boot/reference/data/sql.html#data.sql.jpa-and-spring-data) — JPA datasource/configuration.
- [Spring Framework — Testing](https://docs.spring.io/spring-framework/reference/testing.html) — Spring TestContext, transactions, and test utilities.
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/) — repository testing/mapping behavior.
- [Flyway Documentation](https://documentation.red-gate.com/fd) — migrations and schema versioning.
- [Liquibase Documentation](https://docs.liquibase.com/) — changelogs and database migrations.
- [Hibernate ORM Documentation](https://docs.hibernate.org/orm/) — dialects, schema validation, transactions, and provider behavior.

> Examples use common APIs from Testcontainers/JUnit Jupiter and Spring Boot 3.1+; package names, service connection support, lifecycle integration, and module coordinates may vary across major versions. Use a consistent dependency BOM and verify against your project's versions. Testcontainers provides a real database environment for testing; it does not guarantee test isolation, migration correctness, or production performance unless tests explicitly design for them.
