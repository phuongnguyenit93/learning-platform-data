# Testing Repositories with Real Databases and Storage Mechanisms

A repository is the boundary that allows the application or domain layer to access data without knowing the details of SQL, ORM, or the database management system. Unit tests with fake repositories can verify how a use case coordinates components, but they do not prove that the real repository queries accurately, maps data properly, or complies with the target database engine's behavior. Therefore, repository integration tests against the application's real database and storage mechanisms are necessary.

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module — learning to organize software with a layered architecture — this lesson focuses on testing the persistence adapter at the proper boundary: using the appropriate engine, real schemas and migrations, testing mapping and queries, transactions, constraints, pagination, and concurrency behavior. The goal is to verify the persistence contract in an environment close to production while keeping test data isolated, results repeatable, and execution times reasonable.

## 1. Why test repositories with real storage?

A unit test might mock `OrderRepository` and verify that `PlaceOrderService` calls `save(order)`. That checks application orchestration, but it misses issues that only surface when the real repository interacts with a database:

- Table names, column names, or data types in mappings do not match the schema.
- JPA relationships, cascades, orphan removal, or fetch strategies do not work as expected.
- JPQL, native SQL, or derived queries have syntax errors or return unexpected results.
- Unique constraints, foreign keys, CHECK constraints, or NOT NULL rules are not enforced as designed.
- Enum values, timestamps, decimals, or identifier types are converted incorrectly.
- Transactions, flushing, locking, and concurrency behavior differ from application assumptions.
- Pagination or sorting yields unstable results when multiple records tie on the sort key.

An embedded database may run fast and work for some tests, but it is not always equivalent to PostgreSQL, MySQL, SQL Server, or the production engine. Differences in SQL dialect, data types, collation, constraints, isolation, and locking can make tests pass in an embedded environment while the application fails when deployed.

Therefore, choose the test level based on what needs verification. Unit tests use fakes/mocks to test application logic. Repository integration tests use a real engine to verify adapters and mappings. Application integration tests can boot Spring and verify transactions spanning multiple repositories. You do not need to turn every unit test into a database test; place storage tests at the boundaries where mocks cannot verify behavior.

## 2. Scope of a repository integration test

A repository integration test typically initializes the real repository, real persistence provider, and a real database engine. It should verify the behaviors published by the repository contract:

| Behavior | What to verify |
|---|---|
| Save and load | Records are written and read back with accurate values, types, and relationships. |
| Conditional queries | Results match filters, statuses, time ranges, and boundary conditions. |
| Update and delete | Changes persist; deletions behave properly with relationships and cascades. |
| Data constraints | Unique, foreign key, NOT NULL, and CHECK constraints are enforced. |
| ORM mapping | Enums, date/times, decimals, embedded/value types, and relationships map accurately. |
| Pagination and sorting | Page size, total count, ordering, and tie-breakers are accurate. |
| Transactions | Flush, rollback, and commit boundaries behave appropriately. |
| Concurrency | Optimistic/pessimistic locking or conditional updates prevent invalid states. |

Not every test needs to check all items. Focus on the actual repository contract and risks introduced by the engine, ORM, or schema. Complex business rules still belong in domain/application tests; repository tests only verify the related storage and querying behavior.

## 3. Choosing the right database engine for tests

If production runs PostgreSQL, critical tests for SQL, mapping, constraints, or locking should run on PostgreSQL. If production runs MySQL, test on MySQL. For MongoDB, Redis, or another storage mechanism, use a matching server type and compatible version whenever its behavior is what you need to verify.

You can use Testcontainers to spin up ephemeral containers for each test suite or test class. The example below uses PostgreSQL with Spring Boot 3.1+, where `@ServiceConnection` lets Spring Boot obtain connection details from the container:

~~~java
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@Testcontainers
class OrderRepositoryIntegrationTest {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    OrderJpaRepository orders;

    @Autowired
    EntityManager entityManager;

    @Test
    void savesAndLoadsOrder() {
        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        OrderJpaEntity order = OrderJpaEntity.pending(
            orderId, customerId, new BigDecimal("125.50"));

        orders.save(order);
        entityManager.flush();
        entityManager.clear();

        OrderJpaEntity loaded = orders.findById(orderId)
            .orElseThrow();

        assertEquals(customerId, loaded.getCustomerId());
        assertEquals(new BigDecimal("125.50"), loaded.getTotal());
        assertEquals(OrderStatus.PENDING, loaded.getStatus());
    }
}
~~~

Each annotation serves a distinct role:

- `@DataJpaTest` creates a JPA test slice, configuring repositories and the required `EntityManager`.
- `@Testcontainers` manages container lifecycles in JUnit.
- `@Container` declares the container used by the test.
- `@ServiceConnection` supplies connection configuration to Spring Boot from the container.
- `@AutoConfigureTestDatabase` with `Replace.NONE` prevents the test slice from replacing the datasource with an embedded database.

This code assumes the project declares test dependencies for Spring Boot, JUnit, and Testcontainers PostgreSQL, along with matching `OrderJpaEntity` and `OrderJpaRepository` classes. On Spring Boot versions prior to 3.1, configure URL, username, and password with `@DynamicPropertySource` instead of `@ServiceConnection`.

An illustrative Maven test dependency configuration (versions should be managed by the Spring Boot BOM or project version catalog):

~~~xml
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
~~~

Testcontainers requires an environment capable of running containers, typically Docker Engine or a compatible runtime. If CI lacks a container runtime, a dedicated managed test database can be used, provided each run maintains isolated schemas and data.

## 4. Testing save, load, and real mapping

A save/load test should not merely verify that the object returned by `save` matches the input object. With an ORM, the object may still sit in the persistence context and be returned from memory without ever being written to or read from the database.

In JPA tests, call `flush` to force Hibernate to send changes to the database, then `clear` the persistence context so the subsequent read must fetch from storage:

~~~java
@Test
void persistsOrderLinesAndReloadsThem() {
    OrderJpaEntity order = OrderJpaEntity.withLines(
        UUID.randomUUID(),
        UUID.randomUUID(),
        List.of(
            OrderLineJpaEntity.of(UUID.randomUUID(), 2),
            OrderLineJpaEntity.of(UUID.randomUUID(), 1)
        )
    );

    orders.save(order);
    entityManager.flush();
    entityManager.clear();

    OrderJpaEntity loaded = orders.findById(order.getId())
        .orElseThrow();

    assertEquals(2, loaded.getLines().size());
    assertEquals(2, loaded.getLines().get(0).getQuantity());
}
~~~

The example assumes `withLines` builds the entity and wires the bidirectional relationship according to mapping. If a JPA relationship uses `mappedBy`, the helper must also set the owning side so the ORM writes the foreign key properly.

Testing reloads catches mapping errors that checking in-memory objects would miss. For lazy relationships, access them within an active persistence context or intentionally use an appropriate fetch query. Do not accidentally turn tests into checks of lazy loading after `EntityManager` closes unless that is specifically the behavior under test.

Data types to inspect carefully include:

- `BigDecimal`: precision, scale, and monetary storage; avoid comparing money using `double`.
- `Instant`, `LocalDateTime`, `OffsetDateTime`: timezones, precision, and storage conventions.
- `Enum`: stored as string name or ordinal; `STRING` typically prevents enum reordering from corrupting existing data meaning.
- `UUID`: column type and driver conversion.
- Value objects/embedded types: component columns are written and read properly.
- Relationships: foreign keys, cascades, orphan removal, and fetch order.

## 5. Testing queries, filtering, sorting, and pagination

A repository does more than save and load by ID. Search queries are often a vital part of the data contract. For example:

~~~java
public interface OrderJpaRepository
        extends JpaRepository<OrderJpaEntity, UUID> {

    Page<OrderJpaEntity> findByCustomerIdAndStatusOrderByCreatedAtDesc(
        UUID customerId,
        OrderStatus status,
        Pageable pageable
    );
}
~~~

Tests should insert multiple records with differing customers, statuses, and timestamps, then verify both filter predicates and ordering:

~~~java
@Test
void filtersAndPagesOrdersInExpectedOrder() {
    UUID customerId = UUID.randomUUID();
    seedOrder(customerId, OrderStatus.PENDING, instant("2026-01-01T10:00:00Z"));
    seedOrder(customerId, OrderStatus.PENDING, instant("2026-01-02T10:00:00Z"));
    seedOrder(customerId, OrderStatus.CANCELLED, instant("2026-01-03T10:00:00Z"));
    entityManager.flush();
    entityManager.clear();

    Page<OrderJpaEntity> page = orders
        .findByCustomerIdAndStatusOrderByCreatedAtDesc(
            customerId,
            OrderStatus.PENDING,
            PageRequest.of(0, 1)
        );

    assertEquals(1, page.getContent().size());
    assertEquals(2, page.getTotalElements());
    assertEquals(instant("2026-01-02T10:00:00Z"),
        page.getContent().get(0).getCreatedAt());
}
~~~

`seedOrder` and `instant` are illustrative helpers. When multiple rows share the same `createdAt`, add a deterministic tie-breaker such as `id` so pagination does not shift randomly across queries. Verify first pages, last pages, empty pages, page sizes, and total element counts when required by the repository contract.

Do not insert only a single record when testing queries. An incorrect `WHERE` clause or missing filter can still appear to return the right answer on an overly simplistic dataset. Test datasets should contain both matching and non-matching records, boundary values, and tricky edge cases.

## 6. Testing constraints and storage failures

The database is an important safeguard for data integrity, especially when multiple processes or write paths exist. Tests should verify that the schema actively rejects data violating designed constraints.

For example, if email must be unique, test the unique constraint by flushing after saving a second record:

~~~java
@Test
void rejectsDuplicateEmail() {
    users.save(UserJpaEntity.active("a@example.test"));
    entityManager.flush();

    users.save(UserJpaEntity.active("a@example.test"));

    assertThrows(DataIntegrityViolationException.class,
        entityManager::flush);
}
~~~

In some configurations, the exception may occur immediately during `repository.save`; in others, it appears only upon `flush` or commit. Tests should explicitly flush to observe database errors at a predictable point. After a constraint violation, the current transaction is usually marked rollback-only; do not continue using that transaction to assert additional behaviors.

Constraints worth considering for tests:

- `UNIQUE`: prevents duplicate business keys.
- `NOT NULL`: required columns cannot be left null.
- `FOREIGN KEY`: child rows cannot reference non-existent parent rows.
- `CHECK`: values must fall within allowed storage ranges.
- Optimistic version: prevents overwriting newer updates.
- Cascade/orphan removal: adds or removes child records according to defined lifecycle rules.

Do not rely solely on JPA annotations to infer the production schema. If the application uses Flyway or Liquibase, run real migrations in tests and verify repositories against the migrated schema. Auto-generating schemas from entities can hide missing or broken migrations.

## 7. Transactions and rollback in tests

`@DataJpaTest` typically runs each test in a transaction and rolls back when the test finishes. This prevents test data from leaking into other tests, but it can hide certain issues if you do not understand how transactions are managed.

Points to keep in mind:

- Changes may stay only in the persistence context until `flush` is called.
- Flushing checks SQL statements and immediate constraints, whereas deferred constraints may only be checked on commit.
- A test running inside a transaction may not accurately reflect a fresh request using a separate transaction.
- Calling a `@Transactional` method on the same object bypasses the Spring proxy, just as in production.
- Async tasks or separate threads do not automatically join the current test's transaction.
- A test rolling back at method end does not prove successful commit behavior.

When you need to verify real commits or transaction boundaries, use a test without an outer wrapping transaction, or explicitly control the test transaction. For example, with Spring Test:

~~~java
@Test
void committedDataIsVisibleToANewTransaction() {
    TestTransaction.flagForCommit();
    TestTransaction.end();

    // Start a new transaction or query via a fresh context
    // to verify the data has been committed.
}
~~~

This example only illustrates how to control the test transaction; configure the test appropriately and ensure data is created inside the transaction under test. For rollback tests, verify data does not exist after rollback using a fresh transaction or `EntityManager`.

Do not force every repository test to verify commits. Use default rollback for isolation in regular tests; write dedicated commit/rollback tests only when that behavior is part of the contract to protect.

## 8. Testing locking and concurrent access

Sequential repository tests cannot detect data race bugs. If the application relies on optimistic locking, pessimistic locking, or conditional updates, write tests verifying those behaviors.

For optimistic locking, two transactions read the same version, the first updates and commits, and the second attempts to write using the stale version. The test must verify the second transaction receives a conflict error rather than overwriting newer data.

For pessimistic locking, verify the lock-acquiring query and behavior when another transaction tries to update the same row. Such tests typically need two independent transactions, two `EntityManager`s or threads, synchronized with latches/barriers rather than `Thread.sleep` guesses.

A concurrency test should:

1. Create committed initial data.
2. Launch two independent transactions reading or updating the resource.
3. Synchronize timing to deliberately induce contention.
4. Verify only valid outcomes commit or one transaction receives a conflict.
5. Re-read final state from the database and verify invariants.

Do not test concurrency by sharing a single `EntityManager` or transaction across two threads. JPA persistence contexts are not designed to be shared safely across threads. Concurrency tests should also be run selectively when needed, as they can be slower and sensitive to CI resources.

## 9. Managing test data for repeatable results

A good repository test is independent of execution order and data from other tests. Helpful practices include:

- Generate unique IDs and data per test; do not rely on pre-existing records in a shared database.
- Use transaction rollback for regular tests where appropriate for the test setup.
- If a test must commit, clean up data explicitly or isolate schemas/databases per test suite.
- Do not depend on test execution order or share mutable records across concurrent tests.
- Use a fixed clock or explicit timestamps when testing timestamp fields.
- Give data unique names to avoid constraint collisions.
- Avoid cleaning up by truncating all tables if tests run in parallel against the same database.
- Use static seed data only when created and managed explicitly within test scope.

If tests run in parallel, each worker or suite needs its own schema/database, or isolated keys with safe cleanup. Sharing a container can save startup time, provided tests do not delete or alter each other's data.

## 10. Migrations and production-like configuration

Repository tests are only trustworthy when the schema they run on reflects how the application is deployed. If production creates schemas with Flyway or Liquibase, integration tests should execute those migrations rather than letting Hibernate auto-generate tables from entities.

A common setup enables migrations in the test profile and sets Hibernate to validate mode or disables schema auto-generation. Specific configuration depends on Spring Boot, the database, and project conventions. Ensure:

- The database/container version matches the supported production version.
- Migrations run from a clean initial schema state.
- Tests catch broken migrations or missing indexes/constraints.
- Data types, collations, timezones, and required extensions match the target environment.
- Tests do not accidentally fall back to H2 when production uses PostgreSQL if PostgreSQL-specific behavior is under test.

You do not need to replicate all production settings or copy production data into tests. Only model the technical characteristics that affect the repository contract. Never use personal data or sensitive production records as test fixtures.

## 11. Selecting the right tools and test level

Spring provides several test slices and tools:

| Tool | Appropriate scope | When to use |
|---|---|---|
| `@DataJpaTest` | Entities, JPA repositories, `EntityManager`, and persistence configuration. | Testing mappings, queries, constraints, and JPA behavior. |
| `@JdbcTest` | JDBC components and `JdbcTemplate`. | Testing SQL, row mappers, and JDBC repositories. |
| `@SpringBootTest` | Full Spring application context. | Testing repository integration with transaction managers, services, events, or broader wiring. |
| Testcontainers | Runs real databases/brokers/storage in containers. | When a production-like engine is needed and tests can manage lifecycle. |
| Embedded database | In-memory database such as H2. | Fast tests for simple SQL/JPA logic independent of production-engine specifics. |

For MongoDB or Redis, use the corresponding Testcontainers module or a dedicated managed test instance. Always test the exact storage engine the repository uses; a PostgreSQL test does not verify MongoDB behavior, and vice versa.

Do not use `@SpringBootTest` for every repository test when `@DataJpaTest` suffices. Test slices usually start faster and clearly indicate when failures reside in mapping or repository code. Reserve full application contexts for verifying transaction configuration, security, events, or cross-layer wiring.

## 12. Common mistakes

- **Calling a test with a mocked repository a repository integration test:** mocks execute no SQL, ORM, or database engine.
- **Using an embedded database and concluding the production database works:** dialects and behavior can differ.
- **Skipping flush or clearing the persistence context:** tests may inspect in-memory objects instead of persisted data.
- **Using auto-generated schemas instead of production migrations:** tests miss missing or faulty migrations.
- **Inserting only one record to test queries:** faulty filters and sorting can go undetected.
- **Ignoring constraints:** the application may rely on invariants the database does not enforce.
- **Assuming rollback tests cover all cases:** commits, async flows, and independent transactions need separate tests.
- **Using sleep in concurrency tests:** outcomes depend on machine speed and become flaky.
- **Sharing a test database without isolated data:** tests become order-dependent and interfere with one another.

## 13. Workflow for building repository tests

When adding or modifying a repository:

1. Define the repository contract: save, load, filter, sort, paginate methods, and constraints it must preserve.
2. Select the right storage engine and version to verify; prefer containers or reproducible managed test environments.
3. Initialize the schema using production-matching migrations and configure the ORM properly.
4. Write tests for save/load, mapping, queries, constraints, and boundary cases.
5. Flush and clear the persistence context whenever you need proof data went through the database.
6. Test transactions, locking, and concurrency for risky behaviors.
7. Ensure test data is isolated, cleanup is safe, and tests can run independently.
8. Run tests in a CI environment with suitable storage and log engine versions for diagnostics.

Repository integration tests are a core part of a layered testing strategy. Unit tests verify domain rules and application orchestration; repository tests verify persistence adapters against real engines, schemas, and transactions; application integration tests verify layers coordinate through runtime wiring. When tests focus on the right contracts and use storage matching production, teams catch mapping, query, and consistency bugs early that mocks could never uncover.
