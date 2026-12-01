# Integration Testing on Real DBMSs to Verify Plans and JDBC Behavior

## Why Test Against a Real Database Management System?

Java applications are typically built with JDBC, connection pools, ORMs, or data access libraries. Unit tests can verify data mapping logic and how the application invokes a repository, yet a mock or substitute database does not necessarily reproduce the behavior of the DBMS running in production.

DBMSs differ in data types, NULL rules, collations, transaction handling, isolation, locking, generated keys, SQL syntax, optimizers, and how JDBC drivers implement the wire protocol. Even two versions of the same DBMS can differ in execution plans, statistics, data types, or supported features. Therefore, a query passing against H2 in tests does not prove it will produce the same results or performance on PostgreSQL, MySQL, or SQL Server.

Real database integration testing spins up a database instance matching the target environment, applies real schemas/migrations, loads representative data, and exercises the application through the real JDBC driver. This uncovers defects at the boundary between application, driver, transaction manager, and database engine.

In database performance optimization, integration testing also validates hypotheses grounded in execution plans and statistics: whether indexes are used, whether filter predicates prune/seek properly, whether actual rows stay close to estimates, whether transactions hold locks too long, and whether JDBC binds parameter types correctly. This lesson focuses on building reliable tests, verifying JDBC behavior, and checking execution plans without turning tests into uncontrolled benchmarks.

## How Does Integration Testing Differ from Unit and Performance Testing?

| Test Type | Primary Scope | Example | What Cannot Be Concluded From This Test Alone |
|---|---|---|---|
| Unit test | Small logic units with dependencies mocked or isolated | DTO mapping, business rule validation | Whether SQL runs accurately on the real engine |
| Repository test with real database | SQL, mappings, transactions, and constraints on target engine | INSERT/UPDATE, JOIN, generated keys | Whether the system sustains production load |
| Multi-component integration test | Connecting app, pool, migrations, database, and related components | Booting service and calling query API | Maximum throughput across all environments |
| Performance/load test | Latency, throughput, and resources under controlled load | Concurrent multi-session load measuring p95/p99 | Business correctness of every edge case without proper assertions |

An integration test can record timings and inspect execution plans, yet a single run cannot certify that a query meets production SLOs. Performance depends on CPU, RAM, storage, data, statistics, concurrency, caching, and configuration. Integration tests primarily verify behavioral correctness on the real engine and catch clear regressions.

## Choosing the DBMS and Test Environment

### Use the Exact Target Engine and Version

If production runs PostgreSQL, critical integration tests should run PostgreSQL. If production runs MySQL/InnoDB or SQL Server, use that exact engine. Match factors that affect outcomes:

- Major/minor version or designated compatible version.
- Storage engine, extensions, and features used by the application.
- Collation, character set, and time zone.
- Default isolation and key transaction settings.
- Data types, precision/scale, and conversion rules.
- Optimizer-related settings or compatibility levels when relevant.
- JDBC driver and exact driver version used by the application.

You do not have to replicate every production setting in every test. However, if a behavior depends on configuration—such as isolation, collation, time zone, or an optimizer feature—the test environment must mirror those settings.

### Containers Provide Reproducible Environments

Testcontainers can launch a database in a container when tests run and tear it down afterward. Each run can pin an exact image version, run migrations, and load fixture data.

The example below uses PostgreSQL and JUnit 5. A similar structure applies to Testcontainers modules for MySQL or SQL Server with appropriate images, ports, and configuration.

~~~java
@Testcontainers
class OrderRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> database =
        new PostgreSQLContainer<>("postgres:16.4")
            .withDatabaseName("app_test")
            .withUsername("app")
            .withPassword("test");

    private HikariDataSource dataSource;

    @BeforeEach
    void setUp() {
        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(database.getJdbcUrl());
        config.setUsername(database.getUsername());
        config.setPassword(database.getPassword());
        dataSource = new HikariDataSource(config);

        // Run the application's real migrations before tests.
        runMigrations(dataSource);
    }

    @AfterEach
    void tearDown() {
        if (dataSource != null) {
            dataSource.close();
        }
    }
}
~~~

This example illustrates initialization, not a drop-in class for every project. Add appropriate dependencies, package declarations, migration runners, and schema management for your framework.

You can share a container across a test class or suite to cut startup overhead. However, isolate data and schemas between tests. When running tests in parallel, never let multiple tests write to the same table with colliding keys or shared state.

### Pin Images and Avoid `latest`

Never use the `latest` tag for databases in pipelines. That tag can shift to a newer version and alter test outcomes without any source code change. Pin vetted versions or digests, and update deliberately during engine upgrades.

When upgrading production major versions, run integration tests against both old and new versions during the transition if the application must support rolling upgrades or rollbacks. That is also the right moment to check execution plan and optimizer shifts.

### Migrations Must Match Production

Build schemas using the exact migration tool and migration order used by the application. Never hand-write a simplified test schema and assume equivalence with production. Real migrations create indexes, constraints, generated columns, triggers, sequences, or partitions that queries depend on.

If tests skip migrations and create minimal tables manually, they can miss defects:
- Missing indexes or indexes with different column order.
- Mismatched data types or precision/scale.
- Missing unique constraints or foreign keys.
- Different default values, identities/sequences, or generated columns.
- Different collations and time zones.
- Uncreated partitions or extensions.

Tests should fail early if migrations fail to run on the target engine and version.

## Designing Meaningful Test Data

### Small Datasets Must Still Represent Rules

Integration tests do not need a full copy of production data. However, fixtures must be rich enough to exercise the business branches and SQL behaviors under test.

Example for an `orders` table:
- One customer with multiple orders.
- Two orders sharing the same `created_at` to verify deterministic ordering.
- One order with no child records to test `LEFT JOIN`.
- One order with many line items to test cardinality.
- Distinct statuses to verify filters.
- NULL values in nullable columns.
- Boundary values for dates/times, quantities, and precision.
- Two tenants sharing the same business identifier when keys are only unique per tenant.

Data should reflect real relationships and constraints. If every fixture has one row per key, tests will miss fan-out bugs that occur under one-to-many data in production.

### Performance Data Needs Realistic Distributions

To verify execution plans or index behavior, a handful of fixture rows is rarely enough. The optimizer may pick a sequential scan on a tiny table even when production uses an index seek. That is not necessarily wrong; for a few rows, a scan can be cheaper.

To test performance hypotheses, build a test dataset large enough with representative distributions:
- Row counts per tenant or status.
- Common vs. rare values (skew).
- Hot and cold time ranges.
- NULL ratios.
- Row width and payload sizes.
- Join match ratios across tables.
- Duplicate rates in filter and join columns.

Keep small fixtures for logic tests and larger datasets for plan/performance test suites. The two groups serve different purposes; do not slow down the entire test suite just to maintain one huge dataset.

### Test Data Must Be Deterministic and Repeatable

Use fixed keys or deterministic seeded generation. Avoid relying on natural table scan order. Whenever a test asserts result ordering, the SQL must specify a complete `ORDER BY`.

For time, set an explicit time zone and use fixed timestamps instead of uncontrolled `NOW()` or `CURRENT_TIMESTAMP`. When testing current-time behavior, inject a `Clock` or pass the timestamp as a parameter so tests stay repeatable.

## Verifying JDBC Behavior on a Real Engine

### Parameter Binding and Data Types

JDBC drivers map Java types to SQL types per driver and database rules. Use `PreparedStatement` and bind exact types; avoid string concatenation.

~~~java
String sql = """
    SELECT order_id, total_amount
    FROM orders
    WHERE tenant_id = ?
      AND created_at >= ?
      AND created_at < ?
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    statement.setLong(1, tenantId);
    statement.setTimestamp(2, Timestamp.from(fromInstant));
    statement.setTimestamp(3, Timestamp.from(toInstant));

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            long orderId = resultSet.getLong("order_id");
            BigDecimal total = resultSet.getBigDecimal("total_amount");
        }
    }
}
~~~

Tests should verify:
- Java types and SQL types bind properly.
- NULLs are bound with `setNull` and the proper SQL type when needed.
- `BigDecimal` preserves exact precision and scale.
- Timestamps are interpreted under the agreed time zone.
- UUID, binary, enum, or JSON types map cleanly via the driver for that engine.
- Parameters do not trigger unwanted implicit conversions on indexed columns.

Never assume `setObject` behaves identically across all drivers and data types. Whenever the application relies on a specific type, test against the real driver and real schema.

### NULLs and Distinguishing NULL from Default Values

JDBC has special rules when reading NULLs from a `ResultSet`. For example, `getLong` returns `0` when the SQL column is NULL; you must call `wasNull()` to tell them apart.

~~~java
long customerId = resultSet.getLong("customer_id");
if (resultSet.wasNull()) {
    // The customer_id column was actually SQL NULL
}
~~~

For nullable columns, you can use `getObject` with the appropriate Java class if supported by the driver and cleanly mapped. Integration tests need rows with NULL values to catch code that silently turns NULL into `0`, `false`, or an empty string.

### Generated Keys, Identities, and Sequences

Retrieving generated keys can differ by engine and driver. JDBC supports requesting generated keys:

~~~java
String sql = """
    INSERT INTO orders (tenant_id, status, total_amount)
    VALUES (?, ?, ?)
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
         sql, Statement.RETURN_GENERATED_KEYS)) {

    statement.setLong(1, tenantId);
    statement.setString(2, "NEW");
    statement.setBigDecimal(3, new BigDecimal("125.50"));

    int affected = statement.executeUpdate();
    if (affected != 1) {
        throw new SQLException("Unexpected affected row count: " + affected);
    }

    try (ResultSet keys = statement.getGeneratedKeys()) {
        if (!keys.next()) {
            throw new SQLException("Database did not return a generated key");
        }
        long orderId = keys.getLong(1);
    }
}
~~~

Tests must run on the real engine because identity, sequence, trigger, and generated-key behaviors differ. Test single-row inserts, batch inserts, and constraint failures. With batches, drivers may return update counts or generated keys differently; do not assume every driver returns the same structure.

### Batch Updates

JDBC batching can reduce round trips and overhead when writing many rows:

~~~java
String sql = """
    INSERT INTO order_items (order_id, product_id, quantity)
    VALUES (?, ?, ?)
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    connection.setAutoCommit(false);

    for (OrderItem item : items) {
        statement.setLong(1, item.orderId());
        statement.setLong(2, item.productId());
        statement.setInt(3, item.quantity());
        statement.addBatch();
    }

    try {
        int[] counts = statement.executeBatch();
        connection.commit();
    } catch (SQLException exception) {
        connection.rollback();
        throw exception;
    }
}
~~~

Tests should verify:
- The batch executes with the expected row count.
- Update counts are interpreted properly, including `SUCCESS_NO_INFO` or `EXECUTE_FAILED` if returned by the driver.
- How a mid-batch failure affects the transaction.
- Whether rollback undoes all changes within the transaction boundary.
- Batch size stays within packet, parameter, and memory limits.
- Whether the driver rewrites batches into multi-row inserts or sends individual statements if performance depends on it.

Never verify a batch merely by asserting no exception was thrown. Query the data back to verify row counts and stored values.

## Testing Transactions and Isolation

### Auto-Commit and Commit/Rollback

JDBC Connections normally default to auto-commit enabled, meaning each statement commits individually on completion. Applications needing multi-statement transactions must disable auto-commit and explicitly commit or roll back.

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        debit(connection, fromAccount, amount);
        credit(connection, toAccount, amount);
        connection.commit();
    } catch (Exception exception) {
        connection.rollback();
        throw exception;
    }
}
~~~

Integration tests should verify:
- Both operations in the same transaction commit together.
- If the second operation fails, rollback leaves none of the first change behind.
- The connection returns to the pool with the transaction closed.
- Auto-commit and isolation state do not leak to the next borrower.
- Exception paths never skip rollback or close.

Pools normally reset some connection state on return, yet do not rely blindly on that behavior. Test with the application's real pool when session or transaction state could leak across requests.

### Isolation Levels and Read/Write Behavior

JDBC provides standard isolation levels via `setTransactionIsolation`, yet database engines implement and support them differently. For example, `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` do not necessarily share identical semantics across PostgreSQL, MySQL/InnoDB, and SQL Server.

Phenomena to test:
- Dirty reads if allowed by engine/isolation.
- Non-repeatable reads.
- Phantom rows.
- Lost updates.
- Write skew.
- Deadlocks and lock timeouts.
- Snapshot visibility and transaction timestamps.

Never write a test that merely checks `getTransactionIsolation()` and concludes the engine enforces that isolation properly. Open two concurrent transactions and verify actual outcomes against the engine's documented guarantees.

### Testing Locking with Two Real Connections

Conceptual steps for testing blocking:
1. Connection A begins a transaction and updates a row.
2. Connection A has not committed yet.
3. Connection B attempts to update the same row.
4. Test asserts B blocks or receives the configured timeout error.
5. Connection A commits or rolls back.
6. Test asserts B proceeds or fails as expected.

Use `CountDownLatch`, barriers, or deterministic Java synchronization primitives to coordinate the timing of the two transactions. Never use `Thread.sleep` to assume transaction A already holds the lock; sleeps make tests flaky under varying machine speeds.

Every concurrency test must enforce timeouts and clean up in `finally`. If an assertion fails, roll back and close both connections so lingering locks do not break subsequent tests.

### Deadlocks and Retries

Deadlocks depend on lock order, concurrency, and execution scheduling. You can write a controlled test with two transactions updating two rows in opposite order, provided synchronization is exact and it runs only on the target engine.

If the application retries deadlocks or serialization failures, verify:
- Only transient classified errors are retried.
- The transaction is rolled back before retrying.
- The entire operation replays inside a fresh transaction.
- Retries use caps, backoff, and jitter.
- Logic is idempotent or guarded against duplicate processing.
- Constraint errors or permanent data errors are never retried.

Error codes and SQLStates vary by engine and driver. Match SQLState or vendor error codes per driver documentation rather than comparing error message strings.

## Verifying Execution Plans on a Real Database

### Why Testing Plans on a Substitute Database Misleads

Optimizers rely on schemas, indexes, statistics, data, engine version, settings, and parameters to pick plans. H2 or mock databases do not reproduce the production engine's optimizer or access paths. Tests may pass functionally while missing:
- Unused indexes.
- Implicit conversions preventing index seeks.
- Wrong cardinality estimates from skewed data.
- Different join orders or join algorithms.
- Sort/hash spills or inadequate memory grants.
- Missing partition pruning.
- Plan regressions after engine upgrades.

Integration testing against the real engine is necessary for verification, though tiny test data can still lead the optimizer to choose a different plan than production.

### Using EXPLAIN and Actual Execution Plans

Inspection methods depend on the DBMS:

- PostgreSQL: `EXPLAIN` shows estimated plans; `EXPLAIN ANALYZE` executes the statement and reports actual numbers. `BUFFERS` reveals buffer activity.
- MySQL: `EXPLAIN` and `EXPLAIN ANALYZE` in supported versions expose plan structure and actual timings.
- SQL Server: Actual Execution Plans, Query Store, `STATISTICS IO/TIME`, and monitoring tools report estimated/actual rows, reads, and elapsed/CPU time.

Be especially careful with `EXPLAIN ANALYZE` on INSERT, UPDATE, or DELETE because the command actually executes. A subsequent transaction rollback undoes transactional changes, yet not all side effects revert—such as sequence advancements, extension side effects, or external calls. Run only on isolated test data with full awareness of side effects.

PostgreSQL SELECT example:

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND status = 'READY'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

When reading plans, focus on:
- Access path: Seq Scan, Index Scan, Index Only Scan, Bitmap Scan, or equivalent operators.
- Estimated Rows vs. Actual Rows.
- Rows Removed by Filter.
- Loop counts and rows per loop.
- Sort method, memory usage, and disk spills.
- Shared/local/temp buffers or logical reads depending on engine.
- Join algorithms and cardinality at each step.
- Partition pruning and accessed partitions.
- Wait events or I/O timings if exposed by tooling.

Never conclude a query is good merely because the plan says Index Scan. An index scan can still read huge row counts or perform repeated lookups. Conversely, a sequential scan can be optimal when a query needs most of the table.

### What Should Plan Tests Assert?

Avoid brittle assertions on full plan text or exact operator names if the engine can shift plans across versions and statistics. More resilient tests verify:
- The query returns the exact expected result set.
- Required indexes exist after migrations.
- Partition pruning occurs when required.
- Rows read or logical reads stay within relative bounds on a fixed dataset.
- No unexpected sort spills or full scans occur in dedicated plan tests.
- Estimated vs. actual rows stay within defined tolerance for the fixture.
- Plans use an acceptable access path in a pinned environment.

If asserting against plan text or JSON, write a parser for that exact engine/version's plan format and check only stable required properties. Never diff full raw plan output verbatim; minor cost shifts or node renames will fail tests even when performance has not regressed.

### Statistics Must Suffice for Meaningful Optimizer Choices

After loading large fixtures, refresh statistics using the engine's mechanism when needed. For example, PostgreSQL uses `ANALYZE`; MySQL and SQL Server have their own statistics commands. Running plan tests on a table with a handful of rows will not reflect production index usage.

For skewed data, construct distributions with both common and rare values. Test multiple parameter groups because a single plan can be great for a small tenant yet terrible for a large tenant. Where production faces parameter sniffing or parameter sensitivity, integration/performance tests should cover differing cardinality groups.

## Testing Connection Pools and Drivers

### Use the Real Driver and Pool

If production uses HikariCP and the PostgreSQL JDBC driver, key integration tests should use those same components or compatible versions. A test using `DriverManager` directly cannot catch pool misconfigurations, connection leaks, or session-state reset bugs.

Behaviors to verify:
- Connections return to the pool after both success and exceptions.
- Transactions roll back on errors.
- Auto-commit and isolation never leak to subsequent borrowers.
- Statements and ResultSets are closed.
- Mid-operation connection drops are handled properly.
- Validation and lifetimes do not trigger connection storms.
- Pool max, acquisition timeout, and database session limits align.

Never intentionally break production connections to test this. Use containers or dedicated test environments and simulate network/database restarts in a controlled manner when needed.

### Prepared Statements and Statement Caches

Drivers may support server-side prepared statements, client-side emulation, or statement caches. This affects parse/plan reuse and sometimes interacts with parameter-sensitive plans.

Tests should exercise queries with parameters spanning different selectivities. Never assume a prepared statement always yields one optimal plan for all parameters. When signs of plan regression appear, cross-check driver settings, server prepare thresholds, query stats, and the engine's plan cache.

### Fetch Size and Streaming

For large results, JDBC fetch size affects round trips, client memory, and connection hold duration. Implementation varies by driver and engine. Some drivers require specific transaction or cursor modes for streaming to actually work.

Integration tests can:
- Query enough rows to span multiple fetch batches.
- Measure rows and bytes read.
- Verify the application does not load the entire result into memory when streaming is required.
- Check that the connection remains held while the ResultSet is open.
- Verify ResultSet and Statement close cleanly after full consumption or early cancellation.

Never call `setFetchSize` and simply assume the driver streams. Read driver documentation and observe runtime behavior.

## Data Isolation and Test Ordering

### Every Test Must Prepare Its Own Data

Tests must never depend on another test having run beforehand. Common approaches:
- Create an isolated schema per test or test class.
- Use unique tenant or test keys.
- Delete fixture data in foreign-key dependency order.
- Spin up a fresh database/container per suite when cost permits.
- Use transaction rollback for simple tests if all changes sit in one transaction and need no visibility from separate connections.

Transaction rollback does not fit every test. Concurrency tests need multiple independent connections, each with its own transaction. DDL, sequences, and certain database operations may not roll back like regular DML. Know your engine's semantics.

### Controlled Parallel Execution

Parallel test suites can become flaky if:
- Multiple tests share tables or locks.
- One test alters statistics while another inspects plans.
- Tests contend for CPU/I/O inside the same container.
- A test mutates database-wide settings or time zones.
- A shared container or schema is dropped while another test is still running.

If plan or latency tests are resource-sensitive, run them in a dedicated group, cap concurrency, and use a stable environment. Functional integration tests can run in parallel if data is cleanly isolated.

### Cleanup and Repeatability

Use try-with-resources, transaction rollbacks, schema cleanup, or container lifecycles. Cleanup must execute even when assertions fail. Never leave connections open or transactions unfinished, as lingering locks can hang subsequent tests.

## Workflow for Building Database Performance Integration Tests

1. **Identify behaviors to verify:** JDBC type binding, transactions, constraints, locking, access paths, partition pruning, or plan regressions.
2. **Match engine/version/driver:** align relevant characteristics with the target environment.
3. **Launch an isolated database:** use a container or dedicated test instance with pinned image/version.
4. **Apply real migrations:** create exact schemas, indexes, constraints, extensions, and partitions.
5. **Load representative fixtures:** cover boundary values, NULLs, valid duplicates, skew, and required cardinality.
6. **Exercise the application's real access path:** repositories, JDBC templates, ORMs, drivers, and pools within test scope.
7. **Assert correctness:** results, update counts, generated keys, rollbacks, isolation, and constraint errors.
8. **Capture telemetry:** query fingerprints, execution plans, reads, CPU, waits, rows, fetches, and pool metrics.
9. **Check plans on sizable data:** update statistics and test multiple parameter groups.
10. **Run synchronized concurrency tests:** verify blocking, deadlocks, timeouts, and retries.
11. **Clean up data and resources:** close ResultSets/Statements/Connections, finish transactions, and stop containers.
12. **Re-run after changes:** compare across identical engine, data, driver, config, and workload.

Split tests into groups:
- Repository correctness tests run frequently.
- Transaction/concurrency tests run in an appropriate pipeline stage because they take longer.
- Plan/performance regression tests run on controlled datasets and environments.
- Separate load tests evaluate throughput, latency, and resources under heavy traffic.

## Complete Example: Verifying an Order List Query

Suppose an API fetches the 50 newest orders for a tenant by status. Query:

~~~sql
SELECT order_id, status, created_at, total_amount
FROM orders
WHERE tenant_id = ?
  AND status = ?
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

Tests should verify:
1. Results belong strictly to the requested tenant.
2. Status is filtered accurately.
3. Ordering stays deterministic when multiple orders share `created_at`.
4. No duplicate or missing rows occur due to unnecessary JOINs.
5. JDBC binds `tenant_id` and `status` with the right types.
6. Migrations create the expected composite index.
7. With a sufficiently large dataset and fresh statistics, the plan does not read rows beyond the design threshold.
8. The query still returns accurate results across tenants of varying data sizes.

A candidate index might be `(tenant_id, status, created_at DESC, order_id DESC)`, yet do not assert that the optimizer must always choose an index scan across every dataset. If a table holds only a few rows, a sequential scan can be optimal. Plan tests must use sufficiently large fixtures and a pinned environment to test meaningful hypotheses.

You can separate:
- Logic tests with small fixtures verifying results and ordering.
- Plan tests with large fixtures, updated statistics, and representative parameters.
- Concurrency tests verifying multiple concurrent page requests do not cause transaction or pool errors.
- Dedicated benchmarks measuring p95/p99 and throughput.

Index examples and metrics must be verified on a real database; never treat an illustrative number as a production threshold.

## Common Mistakes

- **Using H2 instead of the production engine for all integration tests:** dialect, type, isolation, locking, and optimizer differences hide bugs.
- **Using the `latest` image tag:** results shift across versions without intentional code changes.
- **Hand-rolling a stripped-down schema:** misses indexes, constraints, triggers, partitions, or broken migrations.
- **Dataset too small for plan checks:** optimizer picks scans on tiny tables and tests fail to represent production.
- **Asserting execution plans verbatim:** tests break on benign cost or node shifts even when performance is solid.
- **Asserting only that no exception was thrown:** misses update counts, generated keys, NULLs, rollbacks, and actual stored data.
- **Assuming uniform JDBC type binding:** drivers convert types differently and can trigger implicit conversions.
- **Using `Thread.sleep` in concurrency tests:** execution order is nondeterministic and tests become flaky.
- **Failing to roll back or clean up on test failure:** leaves locks, open transactions, and stale data that poison later tests.
- **Sharing one transaction for multi-connection tests:** fails to test genuine concurrent behavior.
- **Running `EXPLAIN ANALYZE` on DML without considering side effects:** the statement actually executes.
- **Treating an integration test as a benchmark:** a single run does not represent p95/p99 and throughput under load.
- **Comparing plans across differing environments:** differences in CPU, statistics, config, and versions invalidate comparisons.

## Database Integration Testing Checklist for Java Apps

- [ ] Target engine, version, driver, and relevant settings match production.
- [ ] Container/image is pinned to an exact version or digest.
- [ ] Real migrations execute cleanly.
- [ ] Schema includes exact types, indexes, constraints, triggers, and partitions.
- [ ] Fixtures cover NULLs, boundary values, one-to-many relationships, and skewed data.
- [ ] JDBC binds proper types and handles NULL/BigDecimal/timestamp/UUID accurately.
- [ ] Generated keys and batch updates are verified on the real driver.
- [ ] Commit, rollback, auto-commit, and connection cleanup are tested.
- [ ] Isolation, blocking, deadlocks, and retries are tested with independent connections.
- [ ] Execution plans are checked on sizable datasets with updated statistics.
- [ ] Plan tests assert stable properties rather than full raw plan text.
- [ ] `EXPLAIN ANALYZE` runs only on isolated test data with side effects accounted for.
- [ ] Pool, fetch size, timeouts, and prepared statements are tested when in scope.
- [ ] Tests are independent, enforce timeouts, and clean up even on failure.
- [ ] Performance/load tests are separated from logic tests in controlled measurement environments.

## Conclusion

Integration testing on a real DBMS verifies that your Java application, JDBC driver, and database engine work together properly across schemas, data types, transactions, isolation, constraints, and the target optimizer. Substitute databases are useful for fast unit feedback, yet they cannot prove production behavior or execution plans.

Pin the engine, version, and driver, run real migrations, craft representative data, and test through the exact access path your application uses. When verifying execution plans, use large enough datasets, up-to-date statistics, and assertions on key properties rather than raw plan text. Separating correctness tests, concurrency tests, and performance tests catches JDBC bugs, engine discrepancies, and access-path regressions before release while keeping measurements repeatable and interpretable.
