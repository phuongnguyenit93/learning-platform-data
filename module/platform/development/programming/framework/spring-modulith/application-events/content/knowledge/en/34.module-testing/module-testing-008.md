# Database isolation

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events help Spring Modulith modules communicate via business events, reducing direct coupling and protecting business boundaries. When testing modules, the database is part of shared state: data, sequences, transactions, inboxes, outboxes, and the Event Publication Registry can all affect the outcome of other tests. **Database isolation** gives each test or test group a deterministic data state, avoids execution-order dependencies, and accurately uncovers a module's persistence behavior.

A test can pass when run alone yet fail inside a suite due to leftover data, asynchronous listeners that have not finished processing, or two tests modifying the same record. Conversely, a test can pass on an embedded database yet fail on a production database due to differences in SQL, constraints, locking, or transactions. You need an isolation strategy aligned with the test goal and module boundaries.

## 1. What is database isolation in module testing?

In this lesson, database isolation means controlling the storage state a test uses so tests do not accidentally read or write another test's data. It includes:

- A database or schema created specifically for a test or suite.
- Intentionally initialized and reproducible fixture data.
- Transactions and cleanup that leave no unexpected state behind.
- Ensuring asynchronous listeners do not continue writing data after a test finishes.
- Ensuring parallel tests do not contend for the same records or cleanup operations.
- Migrations, sequences, indexes, constraints, and data types compatible with the target environment.

Do not confuse **database isolation between tests** with **transaction isolation levels**. Isolation between tests prevents test A from altering data visible to test B. Transaction isolation levels such as READ COMMITTED, REPEATABLE READ, or SERIALIZABLE define how one transaction observes changes from another transaction. The two concepts are related but solve different problems.

## 2. Why do module tests need isolated databases?

Suppose the Order module receives OrderConfirmed, updates a read model, and records the eventId in an inbox. If test A creates order ORD-1 and fails to clean up, test B may hit a unique constraint error or read state from the previous run. If a listener runs asynchronously and completes after test A deletes its data, it may recreate records while test B is running.

Common sources of state contamination:

| State source | Risk when shared |
| --- | --- |
| Business tables | Tests accidentally read or modify data created by another test. |
| Sequences/identities | Auto-generated values shift with execution order; never assume IDs always start at a fixed number. |
| Inbox/deduplication | An eventId already marked processed by a prior test causes a later test to skip the event. |
| Outbox | A background publisher resends stale messages from another test. |
| Event Publication Registry | Incomplete publications may be recovered while another test is running. |
| Read models/projections | Async listeners update data after assertions or cleanup have finished. |
| Database migrations | Schema or seed data changes between tests. |

An isolated database makes tests repeatable, independent, and able to run in parallel with fewer dependencies. It also clarifies which module owns which data and which modules interact solely through events or public APIs.

## 3. Isolation levels

Not every test requires its own dedicated database container. You can choose among these levels:

| Strategy | Sharing scope | Advantages | Limitations |
| --- | --- | --- | --- |
| Shared database, transaction rollback | Tests share a database; each test opens its own transaction. | Fast, minimal configuration. | Does not isolate side effects on other threads/transactions; sequences and background jobs can retain state. |
| Shared database, separate schemas | Each test or class gets its own schema. | Separates tables and migrations by schema. | Requires schema/search-path setup; connection pools and migration tools must target the right schema. |
| Dedicated database per test class | Each class gets its own database or container. | Strong isolation between classes, easy fixture control. | Higher startup time and resource cost. |
| Dedicated database per test | Each test gets a completely separate database. | Strongest isolation, easy parallel execution. | High cost of creating databases and running migrations. |
| Shared container for suite, separate schema/database per test | Shared container engine with separated data namespaces. | Balances speed and isolation. | Requires precise schema/database lifecycle and cleanup management. |

Choose the lowest level that guarantees correctness. Unit tests do not need a real database; integration tests verifying repositories, transactions, or event publication should use a production-compatible database whenever possible.

## 4. Isolation via transaction rollback

Spring Test supports @Transactional on test methods or test classes. Transactions roll back after a test by default, preventing synchronous writes inside that transaction from persisting after the test ends:

~~~java
@SpringBootTest
@Transactional
class OrderRepositoryTest {

    @Autowired
    OrderRepository orders;

    @Test
    void persistsOrderWithinTestTransaction() {
        orders.save(new Order("ORD-TEST-1"));

        assertThat(orders.findByBusinessId("ORD-TEST-1"))
            .isPresent();
    }
}
~~~

This strategy works well for synchronous operations participating in the test transaction. It is not a complete isolation mechanism:

- REQUIRES_NEW can open a separate transaction and commit outside the test transaction.
- @Async or @ApplicationModuleListener listeners run on different threads and do not join the test transaction.
- @TransactionalEventListener(AFTER_COMMIT) does not run when the test transaction rolls back.
- Data written via HTTP, brokers, or external services is not rolled back with the database transaction.
- Sequences/identities may advance even when a transaction rolls back, depending on the database.

Therefore, rolling back a test transaction does not guarantee all side effects are cleaned up. In event-driven tests, identify the transaction boundaries of publisher and listener, wait for asynchronous processing to finish, and clean up data written outside the test transaction.

## 5. Isolation via Testcontainers

Testcontainers provides real databases inside containers so integration tests run on an engine close to production. Example with PostgreSQL and Spring Boot:

~~~java
@TestConfiguration(proxyBeanMethods = false)
class DatabaseTestConfiguration {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgresContainer() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

~~~java
@ApplicationModuleTest
@Import(DatabaseTestConfiguration.class)
class OrderModuleDatabaseTest {

    @Autowired
    OrderRepository orders;

    @Test
    void savesOrderUsingIsolatedPostgresContainer() {
        orders.save(new Order("ORD-TEST-2"));

        assertThat(orders.findByBusinessId("ORD-TEST-2"))
            .isPresent();
    }
}
~~~

This example uses Spring Boot's @ServiceConnection support (Spring Boot 3.1 and later), the Testcontainers PostgreSQL module, and Spring Modulith test. @ApplicationModuleTest initializes a module-scoped context; the database container is wired to the context's datasource. Replace class, entity, and repository names with the actual components of the module under test.

Declaring the container as a Spring-managed bean ties the container lifecycle to the ApplicationContext. This helps when Spring Test caches contexts across classes; it avoids situations where a static container from one class stops while a cached context still holds connection details pointing to that container.

If your Spring Boot version does not yet support @ServiceConnection, you can use @DynamicPropertySource to register the JDBC URL, username, and password from the container. Either way, ensure the container stays alive for the entire duration the context uses it.

## 6. Dedicated database/schema per test

If tests run in parallel or require fully independent data, you can create a separate database or schema per test. A common pattern uses one PostgreSQL container for the suite while creating a separate schema per test class or test case.

General workflow:

1. Generate a unique schema name, such as test_order_8f31.
2. Create the schema using an administrative connection.
3. Configure the test's datasource or connection pool to use that schema.
4. Run Flyway/Liquibase migrations against the new schema.
5. Create fixtures, execute the test, and wait for listeners to complete.
6. Close the connection pool before dropping the schema.
7. Drop the schema and related data after the test.

Schema names must be generated from safe internal values, never by concatenating user input into SQL identifiers. Some databases do not support bind parameters for schema/table names; validate and quote identifiers properly for your database.

Dedicated databases per test class are usually simpler to implement than per method. If creating schemas per method, ensure every connection in the pool targets the right schema; otherwise some queries may accidentally write to the default schema.

## 7. Running migrations in test databases

Test databases need a schema matching the real application. If production uses Flyway or Liquibase, run the same migrations on the test database rather than creating a few minimal tables with a custom script.

This helps catch:

- Missing or out-of-order migrations.
- Incompatible data types, indexes, and unique constraints.
- Missing foreign keys or check constraints.
- Schema changes that break repositories or event inboxes/outboxes.
- Seed data no longer compatible with the new schema.

Example Flyway configuration:

~~~yaml
spring:
  flyway:
    enabled: true
    locations: classpath:db/migration
  jpa:
    hibernate:
      ddl-auto: validate
~~~

With a fresh empty test database, migrations run when the context initializes. ddl-auto: validate makes Hibernate verify mappings against the created schema. Avoid using ddl-auto: create-drop in all integration tests if production relies on migrations; that can hide migration bugs and schema drift.

When seed data is needed, use versioned, clearly scoped fixtures or test scripts. Avoid depending on leftover data from prior runs or on the migration order of another module outside the test scope.

## 8. Database isolation in Spring Modulith module tests

@ApplicationModuleTest initializes a Spring context for the module under test and allowed dependencies per the bootstrap mode. The test database should serve that module so tests stay focused on its public APIs, repositories, and event contracts.

A module test can verify:

- The module owns its data and migrations.
- Repositories operate only against the provisioned test schema.
- Events are published when the module's transaction commits.
- Listeners update inboxes/read models in separate transactions.
- Tests do not directly access internal tables of other modules merely to build fixtures.

If a test needs data from another module, prefer public APIs or published event contracts. If multiple modules must be integrated in one test, choose the right bootstrap mode while keeping data ownership clear. Do not use a shared test database as an excuse for modules to access each other's internal tables.

## 9. Isolating transactions and asynchronous listeners

With application events, publishers and listeners may run in different transactions. For example, @ApplicationModuleListener processes asynchronously after commit; the listener's transaction is not the test method's transaction.

The test flow must be controlled explicitly:

~~~mermaid
sequenceDiagram
    participant T as Test
    participant P as Publisher transaction
    participant R as Publication Registry
    participant L as Async listener transaction
    participant D as Test database

    T->>P: Call module public API
    P->>D: Write business data
    P->>R: Register publication
    P->>P: Commit
    P-->>L: Deliver event after commit
    L->>D: Update projection/inbox
    L->>L: Commit
    L-->>R: Mark publication completed
    T->>D: Wait and assert result
~~~

Tests need to wait for the final condition—such as a projection appearing or a publication being marked completed—with a finite timeout. Once assertions finish, wait for all related listeners to exit before dropping the schema or database.

Never rely on test method rollback to clean up data committed by async listeners. Use a unique test ID to scope records, then clean up in a separate transaction once you are sure listeners have finished.

## 10. Isolating Event Publication Registry, inbox, and outbox

An event-driven module's database may include additional operational tables:

| Component | Data to isolate |
| --- | --- |
| Event Publication Registry | Publication records and completed/incomplete listener status. |
| Inbox/deduplication | Processed event IDs and application outcomes. |
| Outbox | Events waiting to be dispatched to a broker or external adapter. |
| Projection/read model | Aggregated data updated by listeners. |
| Saga/process manager | Workflow state and pending steps. |

If these tables are shared across tests, an incomplete publication may be recovered unexpectedly while another test runs. A background outbox publisher may send events from an older test. An eventId in the inbox may cause a subsequent test to treat a new event as a duplicate.

Prefer separate databases/schemas. If sharing a database, tag test records with a unique namespace or ID and disable/control background schedulers during tests. Never wipe the entire registry or outbox while other tests are running.

## 11. Repeatable fixtures and cleanup

Fixtures should create the minimal data needed for the use case. Each test should use its own recognizable business keys and eventIds that cannot collide with other tests' data.

Example:

~~~java
UUID testRunId = UUID.randomUUID();
String orderId = "ORD-" + testRunId;
UUID eventId = UUID.randomUUID();
~~~

Never assume sequence IDs always start at 1. Query by business key or by the ID stored in your fixture. If sequence behavior needs verification, write a dedicated test for it instead of coupling every test to sequence values.

Cleanup strategies:

- Transaction rollback for synchronous changes inside the same transaction.
- Deleting records by testRunId after listeners and background tasks complete.
- Dropping dedicated schemas/databases at the end of a test class or suite.
- Using a fresh container for tests requiring a completely clean state.

Cleanup must follow dependency order: stop or await workers, delete child tables before parent tables where needed, delete related inbox/outbox/registry entries, and only then close the database. Never run TRUNCATE across shared tables during parallel test execution.

## 12. Running parallel tests without data contamination

Parallel tests shorten suite runtimes but expose isolation bugs. Two tests might reuse fixed business keys, truncate tables concurrently, or contend over a singleton container.

To support parallel execution:

- Each test generates unique IDs for orders, events, sagas, and tenants.
- Separate databases/schemas per class or worker where needed.
- Never share mutable static fixtures.
- Prevent background schedulers from processing data belonging to other tests.
- Avoid global cleanup on a shared database.
- Use locking/constraints in concurrency tests to verify invariants instead of relying on thread timing.
- Size connection pools and container counts to match CI resources.

If a test cannot yet run safely in parallel, mark that constraint explicitly and serialize only that narrow scope. Do not disable parallel execution globally just to hide a test depending on shared state without finding the root cause.

## 13. H2 or a production-like database?

H2 is helpful for fast tests and can work for simple repositories. However, H2 is not an exact replica of PostgreSQL, MySQL, or SQL Server. Differences appear in:

- Data types, JSON, UUIDs, enums, and timestamps.
- Vendor-specific SQL syntax, functions, and collations.
- Unique constraints, foreign keys, and indexes.
- Locking, deadlocks, isolation, and concurrent updates.
- Sequences/identities and rollback behavior.
- Database migrations and extensions.

If a module depends on database-specific features, integration tests should run on a production-compatible engine using Testcontainers or an equivalent test environment. You can keep H2 for quick repository checks, but do not treat H2 results as sole proof of correctness for production transactions or migrations.

## 14. Distinguishing test isolation from SQL transaction isolation

SQL transaction isolation levels define how one transaction sees changes from other transactions. Common levels:

| Isolation level | General characteristics |
| --- | --- |
| READ UNCOMMITTED | Can read uncommitted data if supported by the database. |
| READ COMMITTED | Reads only committed data; each statement may observe a fresh snapshot. |
| REPEATABLE READ | Data read within the transaction usually remains snapshot-stable; specifics depend on the database. |
| SERIALIZABLE | Database attempts to guarantee equivalence to serial execution; may raise serialization failures requiring retries. |

Database defaults vary. If module logic depends on a specific isolation level, test on a production-like engine with real transaction configuration. Sequential tests on a clean database cannot replace concurrency tests for catching lost updates or write skew.

## 15. Testing failures and recovery with an isolated database

An isolated database lets you verify scenarios that are hard to reproduce on shared data:

| Scenario | What to verify |
| --- | --- |
| Publisher transaction commits | Business data and publication record commit properly. |
| Publisher rolls back | No data or publication from the rolled-back transaction remains. |
| Listener rolls back | Listener side effects do not commit; publication stays ready for recovery. |
| Async listener completes | Projection/inbox is written to the database and the test awaits the right condition. |
| Duplicate event | Unique constraints/inbox prevent repeated side effects. |
| Outbox delivery fails | Pending outbox record remains for retry per policy. |
| Migration from empty database | Full schema is created and mappings validate. |
| Two parallel tests | Neither reads nor deletes the other's data. |
| Database restart | Application reconnects and durable state remains intact. |
| Database-specific SQL/locking | Behavior on the test database matches the production-like engine. |

When testing failures/recovery, use a fresh database or isolated namespace per scenario. That way, incomplete publications or inbox records from a previous test cannot skew the current scenario's outcome.

## 16. Managing container lifecycle and Spring context

Spring Test caches ApplicationContexts to speed up test suites. Database containers must have a lifecycle compatible with cached contexts. If a container stops before the context is closed, subsequent test classes may use a datasource pointing to a dead port.

Principles:

- Align container lifecycle with the suite/context rather than accidentally mixing static containers with cached contexts.
- Use Spring-managed container beans when tying lifecycle to the context.
- Avoid spinning up a new container per method if startup cost is too high and that level of isolation is unnecessary.
- When sharing a container, separate schemas/databases or clean up by namespace.
- Close pools and contexts before dropping databases/schemas.
- Ensure CI can pull images and start containers; document environment prerequisites for tests.

When using reusable containers locally, never assume the data inside is clean. Reuse only reuses infrastructure; tests must still establish deterministic namespaces and fixtures.

## 17. Common pitfalls

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Test passes alone, fails in suite | Leftover data or sequence state. | Use isolated databases/schemas or unique fixture IDs. |
| Listener writes data after cleanup | Async listener has not finished. | Wait for completion before cleanup; bound wait times. |
| Test rolls back yet data persists | Listener or REQUIRES_NEW commits its own transaction. | Clean up separately or use an isolated database namespace. |
| Stale publications get resubmitted | Shared registry with an active recovery scheduler. | Separate registries/databases or control recovery in tests. |
| H2 test passes but production fails | Engine differences in SQL/locking/migrations. | Run integration tests with a production-like database. |
| Parallel tests hit unique constraint errors | Hardcoded business keys or colliding cleanup. | Use unique IDs and per-worker/test namespaces. |
| Context uses a stopped datasource | Container lifecycle mismatches context cache. | Bind the container to the Spring context or align cache/lifecycle. |
| Migrations run repeatedly or target wrong schema | Inconsistent datasource/search path. | Configure schema explicitly and run migrations on the right database. |

## 18. Database isolation checklist

- Explicitly choose database, schema, or transaction scope for each test type.
- Do not confuse test isolation with SQL transaction isolation levels.
- Use a production-like database for testing migrations, locking, and engine-specific SQL.
- Run real Flyway/Liquibase migrations against test databases.
- Do not rely on test rollback to clean up async or REQUIRES_NEW side effects.
- Wait for listeners and background tasks to complete before cleanup.
- Isolate Event Publication Registry, inbox, outbox, projections, and saga state.
- Use unique business keys/eventIds; do not assume fixed sequences.
- Clean up by namespace and in dependency order.
- Support parallel execution via separate databases/schemas or non-colliding data.
- Keep container lifecycle compatible with the Spring ApplicationContext cache.
- Verify transactions, constraints, and migrations on a production-matching engine.
- Cover commit, rollback, duplicate, retry, listener failure, and recovery tests.
- Never use a shared database as an excuse for modules to access another module's internal tables.

Database isolation gives module tests deterministic input state and repeatable results. When test databases/schemas, transactions, event registries, and background data are managed across the test lifecycle, Spring Modulith tests accurately verify module boundaries, commit/rollback behavior, and asynchronous event handling without data contamination from other runs.
