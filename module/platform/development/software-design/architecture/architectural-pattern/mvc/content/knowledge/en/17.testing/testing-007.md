# Integration Testing for Transactions and the Persistence Layer

In an MVC application, Controllers receive requests, application services orchestrate use cases, Models guard business rules, and repositories/DAOs interact with the database. Unit tests can check individual components with mocks, yet they cannot prove that queries execute accurately, entity mappings match the schema, transactions commit or roll back as expected, or the database enforces constraints under concurrent requests.

**Integration testing for transactions and the persistence layer** verifies how components collaborate with a real database or an environment equivalent to production. Tests must cross the persistence boundary, inspect data after flush/commit/rollback, and verify constraints, transaction propagation, isolation, and concurrent behavior. For MVC web apps, you can add tests spanning from an HTTP request through the Controller and application service down to the database to verify full use cases.

This lesson belongs to the **MODEL_VIEW_CONTROLLER** module: structuring applications into Model–View–Controller to separate state/business logic, presentation, and request handling. The focus here is validating the transaction and persistence boundaries where data across multiple requests must stay consistent.

## 1. Why integration testing is needed

A repository can pass mocked unit tests while still failing against a real database:

- JPQL or native SQL syntax errors under the real dialect.
- Data type, enum, relationship, or column-name mismatches against the schema.
- Queries missing tenant filters or filtering the wrong status.
- Lazy relationships accessed after the persistence context closes.
- Unique constraints triggered only upon flush or commit.
- Database defaults bypassed because the application explicitly sends `NULL`.
- Two concurrent transactions overwriting each other's updates.
- A service invoking multiple repositories where an early write commits before a later step fails.
- Migrations producing a different schema from the one used in tests.

Mocking a repository only checks that a service calls the expected mock method and reacts to a canned return value. It executes no SQL, enforces no constraints, opens no database transactions, and reproduces no locking behavior.

Integration tests provide evidence that persistence configuration, queries, mappings, and transactions work together properly.

### 1.1. Related testing levels

| Test type | Real components | What it verifies |
|---|---|---|
| Model/service unit test | Business logic; repositories typically mocked | Rules, branches, and database-independent outcomes |
| Repository integration test | Repository, ORM/JDBC, and database | SQL/JPQL, mappings, queries, constraints |
| Transaction integration test | Application service, transaction manager, repository, and database | Commit, rollback, propagation, isolation |
| MVC integration test | HTTP pipeline, Controller, service, persistence, and database | HTTP contract together with real data side effects |
| System/end-to-end test | Multiple components and near-production infrastructure | Cross-system business flows |

Do not turn every unit test into an integration test. Fast unit tests cover rule permutations; integration tests focus on boundaries that mocks cannot prove.

## 2. Clarify what to prove before writing a test

A good integration test starts with a concrete hypothesis. For example:

- Saving a Task and reloading it yields the expected title, status, and owner.
- Two tasks in the same tenant cannot share the same code due to a unique constraint.
- If saving a task succeeds but writing the audit log fails in the same use case, both changes roll back.
- When two requests update the same version, one must receive a conflict instead of silently overwriting.
- Users in tenant A cannot query data belonging to tenant B.
- A new database migration creates all required indexes, foreign keys, and defaults.

Every test needs clear inputs, actions, and observable assertions. Avoid writing tests that only verify no exception was thrown; an operation can succeed silently while storing corrupt state.

A useful mental template:

1. Seed initial state in the database.
2. Invoke the repository or use case across the target boundary.
3. Force ORM synchronization when needed.
4. Read back from the database in a way that bypasses stale cache state.
5. Assert data, constraints, and transaction state.

## 3. Choosing a database for integration tests

Database choice directly determines test value. An embedded database like H2 starts fast, yet its SQL syntax, data types, collation, locking, isolation, and constraint behavior can diverge from PostgreSQL, MySQL, or SQL Server in production.

If the application targets a specific DBMS, prefer testing against the same engine and a compatible version.

### 3.1. Embedded databases

Embedded databases suit scenarios where:
- Queries use standard SQL features.
- Mappings are straightforward.
- Tests focus on basic ORM flows.
- Startup speed is prioritized and dialect differences do not affect what is being tested.

Limitations:
- May accept syntax rejected in production or vice versa.
- Data types, JSON handling, sequences, collation, and functions can differ.
- Locking and isolation do not accurately represent production.
- Migrations may contain engine-specific branches.

Never rely solely on H2 to conclude that native queries, migrations, or concurrency behavior will work properly on the real database.

### 3.2. Testcontainers

Testcontainers spins up databases in containers for tests and manages container lifecycles automatically. This lets teams test against a near-production engine without manually installing databases on every developer machine.

Example using PostgreSQL:

~~~java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class TaskRepositoryIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("mvc_test")
            .withUsername("test")
            .withPassword("test");

    @DynamicPropertySource
    static void configureDatasource(
        DynamicPropertyRegistry registry
    ) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("spring.datasource.driver-class-name",
            postgres::getDriverClassName);
    }

    @Autowired
    TaskRepository tasks;

    @Autowired
    TestEntityManager entityManager;

    // Tests go here
}
~~~

This illustrates JUnit 5, Testcontainers, and Spring Boot configuration. Projects must declare the required dependencies and select an image/version matching production. **@AutoConfigureTestDatabase(replace = NONE)** prevents Spring from swapping the container datasource for an embedded database.

Newer Spring Boot versions support service connections for Testcontainers; projects may use that mechanism instead of `DynamicPropertySource`. What matters is verifying the test connects to the intended container.

### 3.3. Do not treat a database container like a mock

A container still runs a real database within the test scope: it executes SQL, transactions, and constraints. Keep container configuration aligned with production where relevant: engine version, extensions, collation, time zone, isolation, schema, and migrations.

Testcontainers does not automatically make test data independent. You still need strategies for creating, cleaning up, and avoiding order-dependent test data.

## 4. Testing repositories with Spring Data JPA

Spring Boot provides **@DataJpaTest** for JPA-focused tests. This annotation configures entity scanning, repositories, and persistence components; tests run inside a transaction that rolls back by default after each test method.

Example:

~~~java
@DataJpaTest
class TaskRepositoryTest {

    @Autowired
    TaskRepository tasks;

    @Autowired
    TestEntityManager entityManager;

    @Test
    void savesAndFindsTask() {
        Task task = Task.create(
            "Prepare report",
            tenantId
        );

        tasks.save(task);
        entityManager.flush();
        entityManager.clear();

        Task loaded = tasks.findById(task.getId())
            .orElseThrow();

        assertThat(loaded.getTitle())
            .isEqualTo("Prepare report");
        assertThat(loaded.getTenantId())
            .isEqualTo(tenantId);
    }
}
~~~

The test verifies the entity is persisted and reloaded from the database. **flush()** tells the persistence context to synchronize pending changes to the database; **clear()** evicts managed entities from the persistence context. Subsequent queries must reload data from the database instead of returning an object sitting in the first-level cache.

### 4.1. Why flush and clear?

JPA tracks entities inside a persistence context. After calling `save`, changes may stay in memory within the persistence context without any SQL reaching the database yet. If a test reads the object back from the same context, it can pass even when mappings or SQL are broken.

- **flush():** forces the ORM to send pending changes to the database within the active transaction.
- **clear():** detaches managed entities so subsequent reads cannot reuse instances already in the context.
- **re-querying:** verifies data is actually loaded back from the database through ORM mappings.

Flushing is not committing. A transaction can still roll back after a flush. Tests must be clear on whether they are verifying executed SQL or data committed and visible to a separate transaction.

### 4.2. Using TestEntityManager or EntityManager

`TestEntityManager` is a helper in Spring Boot's JPA test slice offering persist, flush, clear, and entity utilities. Direct `EntityManager` can be used for finer control.

Avoid relying on slice-specific helpers if tests must run outside `@DataJpaTest`. In broader integration setups, inject `EntityManager`, `JdbcTemplate`, or repositories directly.

## 5. Testing queries and mappings

A repository test should verify query semantics, not merely total row counts.

Example filtering tasks by tenant and status:

~~~java
@Test
void filtersTasksByTenantAndStatus() {
    Task openA = tasks.save(
        Task.create("Task A", tenantA, TaskStatus.OPEN)
    );
    tasks.save(
        Task.create("Task B", tenantA, TaskStatus.DONE)
    );
    tasks.save(
        Task.create("Task C", tenantB, TaskStatus.OPEN)
    );

    entityManager.flush();
    entityManager.clear();

    List<Task> result = tasks.findByTenantIdAndStatus(
        tenantA,
        TaskStatus.OPEN
    );

    assertThat(result)
        .extracting(Task::getId)
        .containsExactly(openA.getId());
}
~~~

This test verifies both the tenant filter and status filter. Without the tenant filter, task C would appear. A test checking only that the result is non-empty would miss a cross-tenant data leak.

### 5.1. Testing entity relationships

For one-to-many or many-to-one associations, verify:
- Foreign keys are written accurately.
- Cascades behave as designed.
- Orphan removal behaves properly if configured.
- Lazy/eager associations behave within the expected persistence context boundary.
- Deleting parent entities respects constraints and business rules.
- Critical use cases do not trigger unexpected N+1 queries.

Example:

~~~java
@Test
void loadsTaskWithAssignedUser() {
    User user = users.save(User.create("An"));
    Task task = tasks.save(
        Task.create("Prepare report", tenantId, user)
    );

    entityManager.flush();
    entityManager.clear();

    Task loaded = tasks.findWithAssigneeById(task.getId())
        .orElseThrow();

    assertThat(loaded.getAssignee().getDisplayName())
        .isEqualTo("An");
}
~~~

Repository method and model names are illustrative. When a use case needs the assignee, write an explicit fetch query or projection; never let Views accidentally trigger lazy queries after a transaction has closed.

### 5.2. Testing projections and DTOs

When a repository returns a projection for list views, verify the exact fields selected and their types. Projections avoid loading large entity graphs and reduce the risk of leaking internal columns into ViewModels.

Do not assert only element counts. Verify key fields and filter predicates, especially tenant, owner, status, and permissions.

## 6. Testing database constraints

Certain rules must be enforced right inside the database to prevent race conditions and invalid data. Integration tests should verify constraints actually exist and are enforced.

Common constraints:

| Constraint | What to verify |
|---|---|
| NOT NULL | Null values cannot be stored in required columns |
| UNIQUE | Two rows cannot share the same unique key |
| FOREIGN KEY | Cannot reference a nonexistent row |
| CHECK | Values must satisfy database-level conditions |
| DEFAULT | Default values apply when columns are omitted |
| INDEX | Key queries have schema indexes; performance belongs in dedicated tests |

Example testing a unique constraint:

~~~java
@Test
void rejectsDuplicateTaskCode() {
    tasks.saveAndFlush(
        Task.createWithCode("TASK-100", tenantId)
    );

    assertThatThrownBy(() ->
        tasks.saveAndFlush(
            Task.createWithCode("TASK-100", tenantId)
        )
    ).isInstanceOf(DataIntegrityViolationException.class);
}
~~~

Exact exception types can vary by layer and flush timing; Spring generally translates persistence failures into `DataAccessException`. Avoid asserting exact SQL error strings because messages depend on database engine and driver.

After a constraint violation occurs, the transaction may be marked rollback-only and the persistence context is no longer safe for further operations. Let the test transaction end or roll back instead of continuing operations on the same context.

### 6.1. Testing defaults and nulls

Distinguish between:
- Column omitted from the `INSERT` statement.
- Column inserted with `NULL`.
- Column inserted with an explicit value.

Database defaults typically apply only when the column is omitted or the `DEFAULT` keyword is used. If the ORM explicitly sends `NULL`, defaults may not trigger.

You can use `JdbcTemplate` in integration tests to verify both omitted-column inserts and explicit-NULL inserts directly. For ORMs, verify actual generated SQL or entity mapping settings such as `insertable`/`updatable`/defaults. Never infer from Java annotations or field initializers that a database default is active.

## 7. Testing migrations and schemas

Applications often use Flyway or Liquibase for versioned schema management. Integration tests should start from an empty database, execute real migrations, and then exercise repositories and use cases.

This catches:
- Migrations missing columns or indexes.
- Column types differing from entity mappings.
- Missing foreign keys or unique constraints.
- New migrations failing against the target database version.
- Legacy data failing transformation.
- Native queries incompatible with post-migration schemas.

Do not let Hibernate auto-generate the test schema when the goal is verifying migrations. Relying on `create-drop` leaves migrations untested and lets deployment failures slip through.

Integration setups can configure Hibernate to validate mode or disable auto-DDL, letting Flyway/Liquibase create the schema. Exact settings depend on Spring Boot and your migration strategy.

### 7.1. Testing upgrades from older schema versions

For schema changes involving data migration, test upgrading from an earlier schema version:
1. Initialize the database using older migrations.
2. Seed representative legacy data.
3. Run the new migration.
4. Read data back and verify mappings/transformations.
5. Verify constraints and indexes after migration.

Testing migrations only from an empty database proves the full chain runs on a blank slate; it does not prove existing data upgrades safely.

## 8. Testing transaction commits and rollbacks

A single use case may update multiple repositories inside one transaction. Tests must verify that if a later step fails, earlier writes do not partially commit.

Example service:

~~~java
@Service
class RegisterTaskService {
    private final TaskRepository tasks;
    private final AuditRepository audits;

    RegisterTaskService(
        TaskRepository tasks,
        AuditRepository audits
    ) {
        this.tasks = tasks;
        this.audits = audits;
    }

    @Transactional
    public UUID register(RegisterTaskCommand command) {
        Task task = tasks.save(
            Task.create(command.title(), command.tenantId())
        );

        audits.save(
            AuditEntry.forTask(task.getId(), "TASK_CREATED")
        );

        return task.getId();
    }
}
~~~

If writing the audit entry throws a runtime error and both repositories share the transaction manager, the task write must roll back under default rules. Tests should verify this from an independent transaction after the service method returns.

### 8.1. The test-transaction trap

**@DataJpaTest** runs test methods inside a transaction and rolls back afterward by default. While great for data isolation, this can mask an application service's real commit behavior.

When a test method already has an active transaction, a service using `REQUIRED` propagation joins that existing transaction. When the service returns, nothing has committed yet because the outer test transaction is still open. Thus, a test cannot conclude a service committed simply because the method returned.

To verify a service's transaction boundary:
- Run the test without an enclosing outer transaction.
- Call the service so its own transaction commits or rolls back upon completion.
- Read back via an independent transaction or `JdbcTemplate` afterward.
- When verifying visibility between concurrent transactions, use two separate connections/transactions.

`TransactionTemplate` gives explicit boundary control. **@Commit** or **@Rollback(false)** can help in select tests, provided data is cleaned up reliably; avoid using them as a default because tests easily pollute one another.

### 8.2. Testing rollback when a later step fails

You can configure a test collaborator to throw an exception or trigger a database constraint error. Example:

~~~java
@Test
void rollsBackTaskWhenAuditWriteFails() {
    assertThatThrownBy(() ->
        registerTaskService.register(command)
    ).isInstanceOf(AuditWriteException.class);

    assertThat(taskRepository.countByTenantId(command.tenantId()))
        .isZero();
}
~~~

This test must execute without an enclosing transaction on the test method. When the service transaction rolls back as the exception leaves the proxy, querying from a fresh transaction afterward must find no created task.

When using a mock to make the audit step throw, the test still verifies database rollback for the task repository, though it does not test real audit repository persistence. Supplement with an integration test triggering a real constraint if both repositories must be exercised.

### 8.3. Testing checked exceptions and rollback rules

Spring transactions roll back by default on `RuntimeException` and `Error`; checked exceptions do not roll back automatically unless `rollbackFor` or an explicit transaction rule is configured.

If a use case throws a checked exception after writing data, tests should verify the intended policy:
- If checked exceptions must roll back, configure `rollbackFor` and assert data is absent.
- If committing on checked exceptions is intentional, verify and document that behavior.

Never assert only the exception type; inspect database state after the transaction finishes.

## 9. Testing propagation

Propagation determines whether a nested service joins the active transaction or starts its own. Test observable data outcomes rather than checking whether annotations exist.

| Propagation | Behavior to verify |
|---|---|
| `REQUIRED` | Inner service joins active transaction; errors can roll back everything |
| `REQUIRES_NEW` | Inner transaction commits/rolls back independently of the outer transaction |
| `MANDATORY` | Calling without an active transaction must fail |
| `SUPPORTS` | Executes with or without a transaction depending on the caller |
| `NOT_SUPPORTED` | Suspends any active transaction for the duration of the method |
| `NESTED` | Partial savepoint/rollback when supported by the transaction manager |

Example with `REQUIRES_NEW`: an outer service updates a record and invokes an inner audit service that writes independently. If the outer service rolls back after the inner transaction committed, the audit row remains. That may be intended if audits record attempted operations, yet misleading if audits imply the business action succeeded.

Tests must verify the exact semantics desired using a transaction manager and database supporting the chosen propagation. Never assume `NESTED` works like a distributed transaction; it typically relies on savepoints and varies by transaction manager.

## 10. Testing isolation and concurrent access

Sequential tests cannot prove two concurrent requests will not overwrite each other. For critical use cases, spawn two separate transactions—typically on two threads with two connections—and coordinate read/write timing.

Scenarios to verify:
- Two transactions read the same version and attempt updates.
- Two requests insert the same unique key.
- Two transactions decrement inventory simultaneously.
- One transaction holds a lock while another attempts to read or write.
- Isolation levels prevent or permit read phenomena per database semantics.

### 10.1. Optimistic locking

With JPA, entities carry a `@Version` field. When two transactions update an outdated version, one fails with an optimistic lock conflict.

~~~java
@Entity
class InventoryItem {
    @Id
    private UUID id;

    @Version
    private long version;

    private int available;
}
~~~

Steps for the test:
1. Create the entity with an initial version.
2. Open two independent transactions.
3. Have both read the same version.
4. Coordinate so transaction A updates and commits.
5. Have transaction B update using the stale version.
6. Verify B receives an optimistic locking failure or the mapped domain error per contract.
7. Read back from the database to verify the final quantity suffered no lost updates.

Synchronize workers using `CountDownLatch`, `CyclicBarrier`, or equivalent tools; avoid arbitrary sleeps, which cannot guarantee ordering.

### 10.2. Unique constraints under concurrent load

Checking "does not exist yet" in Java will not stop two concurrent requests from inserting the same value. A database unique constraint is the final line of defense.

Tests can run two transactions inserting the same email or order code simultaneously. Exactly one transaction should commit; the other receives a constraint violation that the application service maps to an appropriate conflict result.

Never assert that a specific thread always wins. Assert the final invariant: exactly one row exists, and the outcomes show one success and one failure.

### 10.3. Database-dependent isolation

`READ_COMMITTED`, `REPEATABLE_READ`, and `SERIALIZABLE` behave differently across DBMS engines. Run concurrency tests against a near-production engine. Do not write an H2 test and assume PostgreSQL or MySQL shares identical locking behavior.

Enforce wait timeouts and clean up transactions/threads inside `finally` blocks so deadlocks or synchronization errors never hang the suite.

## 11. Testing the persistence layer through MVC flows

Repository tests verify persistence; MVC integration tests verify requests actually pass through binding, security, Controllers, services, and the database.

With Spring Boot, combine `@SpringBootTest` and `@AutoConfigureMockMvc`:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class TaskFlowIntegrationTest {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    TaskRepository tasks;

    @Test
    void createsTaskThroughHttpRequest() throws Exception {
        mockMvc.perform(post("/api/tasks")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "title": "Prepare report"
                    }
                    """))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.title")
                .value("Prepare report"));

        assertThat(tasks.findAll())
            .extracting(Task::getTitle)
            .contains("Prepare report");
    }
}
~~~

Adapt authentication, tenant context, and request DTOs to your real application. If an endpoint returns 202 for a background job, verify the job record is persisted and its status URL is queryable rather than waiting for background workers in every Controller test.

### 11.1. Testing transactions at the HTTP boundary

If a test method is annotated with `@Transactional`, MockMvc requests may execute in a different thread/request transaction than the test's transaction. Never assume a test transaction wraps server transactions like a plain Java method call.

To verify data commits through an endpoint:
- Omit `@Transactional` from the test method when observing commits.
- Send the HTTP request.
- After the response, query via repository or JDBC in a separate transaction.
- Verify both stored data and durable side effects.

When using rollback tests for cleanup, be clear about which transaction is rolling back. MockMvc HTTP requests pass through the server pipeline and may open separate transactions in application services.

## 12. Testing tenant isolation and data authorization

A repository method may bind parameters safely yet still leak data if it omits a tenant predicate. Tests should create at least two tenants and verify queries never cross boundaries.

Example:
- Create task A belonging to tenant A.
- Create task B belonging to tenant B.
- Invoke the use case as a principal in tenant A.
- Assert only task A appears.
- Attempt requesting task B's ID and verify it is rejected or not found per policy.

Do not assert only the status code. Confirm the response contains no titles, IDs, or fields from tenant B. Test list, detail, update, delete, and download endpoints if they touch the same resources.

If the database uses Row-Level Security, run tests under the application's database role, set the tenant context on the connection, and verify the context resets cleanly when the connection pool reuses connections.

## 13. Testing outbox and post-commit side effects

When a use case writes business data and an outbox event in the same transaction, integration tests must verify:

- When the transaction commits, both the business row and outbox row exist.
- When the transaction rolls back, neither row exists.
- The dispatcher publishes only committed events.
- Failed publishes can be retried.
- Consumers handle duplicate messages without triggering unintended duplicate side effects.

Do not test an outbox by mocking the publisher and verifying a method call. Use database tests to prove the job/event record shares the transaction with business data.

For `AFTER_COMMIT` listeners, verify events run only after commit. Remember that in-memory listeners do not guarantee durable delivery if the process crashes right after commit; outbox tests verify durable reliability for critical workflows.

## 14. Testing query performance and N+1 queries

Integration tests mainly verify correctness, though they can include query checks on critical paths:
- Count SQL statements executed during a read flow.
- Verify fetch joins or entity graphs eliminate N+1 queries.
- Check pagination and deterministic ordering.
- Inspect indexes via execution plans in dedicated performance suites.
- Use representative datasets to detect queries scaling linearly with row count.

Never claim a query is fast simply because a test finishes in a few milliseconds on a developer laptop. Timings vary with hardware, caches, containers, and dataset size. Performance tests belong in controlled environments with proper datasets, warm-up, and thresholds.

Hibernate statistics or datasource proxies can count queries in tests. However, avoid locking every test to an exact SQL statement count if harmless ORM changes do not break contracts; focus on catching N+1 patterns or unintended full-graph loads.

## 15. Data cleanup and test isolation

Integration tests must run independently and support parallel execution. Common cleanup strategies:

| Cleanup strategy | Best suited for | Notes |
|---|---|---|
| Test transaction rollback | Simple repository tests | Cannot prove real commits |
| Delete by test ID | Tests without an enclosing transaction | Must clean up even when tests fail |
| Isolated schema/database | Parallel suites or multi-module setups | Higher resource cost, strong isolation |
| Table truncation | Large datasets needing fast resets | Watch foreign keys and transactions |
| Fresh container/schema | Migration tests or strict isolation | Slower, requires lifecycle management |

Avoid depending on execution order or auto-increment IDs starting at a fixed number. Use UUIDs or per-test isolated records where appropriate. Never share mutable fixtures across test methods.

Use `@DirtiesContext` only when a test genuinely mutates unrecoverable context state; adding it to every test slows down the suite dramatically.

## 16. Testing transaction timeouts, deadlocks, and retries

Operational hazards such as lock timeouts, deadlocks, and serialization failures require deliberate handling.

Tests can:
- Run two transactions acquiring locks in opposite orders to verify the database detects deadlocks.
- Verify the application translates the failure into an appropriate error code.
- Verify retries run only for retryable errors.
- Enforce bounded waits so the suite never hangs.
- Verify failed transactions roll back and return connections to the pool.

Avoid relying on fragile timing to reproduce deadlocks on every build. Dedicate a specialized concurrency integration suite running against a real database with explicit synchronization. Regular suites should focus on invariants and stable error paths.

## 17. Common mistakes when writing integration tests

| Mistake | Consequence | Fix |
|---|---|---|
| Mocking repositories and calling it an integration test | No real SQL or transactions executed | Use a real test database |
| Using only H2 for dialect-dependent systems | Misses production schema, query, and locking bugs | Use Testcontainers with a compatible engine |
| Skipping flush before checking constraints | Broken SQL has not run yet, producing false passes | Call `flush` or `saveAndFlush` |
| Re-reading entities inside the same persistence context | May return cached in-memory objects | Flush, clear, then reload |
| Annotating commit-verification tests with `@Transactional` | Service joins test transaction and never commits | Remove outer transaction or manage transactions explicitly |
| Asserting exceptions without checking the database | Unknown whether partial writes rolled back | Query again from an independent transaction |
| Using sleep for concurrency tests | Flaky, timing-dependent tests | Use barriers/latches and timeouts |
| Asserting only non-empty query results | Misses tenant or authorization leaks | Seed multiple tenants and assert exact IDs |
| Generating schema via Hibernate instead of migrations | Broken migrations go undetected | Run Flyway/Liquibase in tests |
| Sharing test data across methods | Order-dependent tests fail in parallel runs | Isolated fixtures, rollbacks, or explicit cleanup |
| Asserting verbatim SQL error strings | Tests break across drivers/dialects | Assert exception types, app error codes, and final state |

## 18. Workflow for building an integration test suite

When adding a use case involving persistence, follow these steps:

1. Identify invariants and transaction boundaries for the use case.
2. List queries, entity relationships, constraints, and related migrations.
3. Choose a production-compatible test database.
4. Write repository integration tests for critical queries and mappings.
5. Verify constraints by flushing and reloading data.
6. Write service integration tests for commit, rollback, and propagation.
7. Write concurrency tests for critical unique keys, versions, or locks.
8. Test tenant scoping and access control across endpoints.
9. Test migrations on an empty database and upgrades from legacy schemas when needed.
10. Add MVC integration tests for high-risk HTTP flows.
11. Verify outbox, retries, and side effects if the use case emits events.
12. Ensure data isolation, explicit timeouts, and independent test execution.

Not every use case needs every kind of test. Prioritize by risk: simple CRUD may need repository tests and a few MVC tests, whereas fund transfers, bookings, or multi-table updates require thorough transaction, concurrency, and constraint testing.

## 19. Key takeaways

Mocked unit tests verify individual component logic, yet cannot prove the database executes queries, mappings, and transactions accurately. Repository integration tests should run against a production-compatible database with explicit data, asserting state after flush and clear.

To test commits and rollbacks, understand how test transactions behave. `@DataJpaTest` opens a transaction and rolls back per test by default—convenient for isolation, yet capable of hiding service commit boundaries. When proving a use case commits or rolls back, invoke the service without an enclosing transaction and inspect the database from an independent transaction.

Use Testcontainers when verifying dialect behavior, constraints, migrations, isolation, and locking on a real engine. Protect invariants with constraints, optimistic locking, tenant scoping, outbox patterns, and concurrency tests—never relying on sleeps or raw SQL error strings. Combining repository, service, and MVC integration tests confirms data flows reliably across MVC layers under success, failure, and concurrent load.
