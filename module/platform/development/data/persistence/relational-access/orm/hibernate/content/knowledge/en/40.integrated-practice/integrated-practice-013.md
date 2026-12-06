# Completing the Verification Suite for SQL Count, Persisted Data, Locks, and Recovery

A persistence test that only asserts that a service returns success is not enough to prove that Hibernate behaved correctly. An entity may still reside only in the persistence context; a query may silently emit dozens of additional SELECTs; two concurrent requests may overwrite each other's data; a constraint violation may fail a transaction while code continues using the Session; and a retry may create duplicates if the previous commit had an uncertain outcome.

A practical verification suite must answer four questions with repeatable evidence:

1. **Which SQL statements ran, how many times, and did they exceed the budget?**
2. **What data did the database actually persist after flush and commit?**
3. **Do locks and transactions protect invariants when multiple requests execute concurrently?**
4. **When errors occur, do rollback, retry, and recovery preserve data correctness?**

This lesson combines SQL observation, Hibernate Statistics, JDBC assertions, database constraints, optimistic/pessimistic locking, concurrency tests, and failure recovery into a unified verification suite. Examples use Jakarta Persistence, Hibernate ORM, JUnit 5, Spring, and PostgreSQL/Testcontainers for illustration. Specific APIs must be adjusted to match the project's framework, Hibernate version, and DBMS.

## 1. The Verification Suite Must Confirm Behavior Across Multiple Layers

An entity persistence operation passes through multiple layers:

```text
Application service
      |
      v
EntityManager / Hibernate Session
      |
      +--> Persistence context (L1)
      |
      +--> Hibernate action queue / flush
      |
      v
JDBC driver
      |
      v
Database transaction
      |
      +--> constraints
      +--> locks / isolation
      +--> indexes
      +--> triggers
      |
      v
Committed rows
```

Each layer requires its own kind of evidence:

| Layer | Question | Appropriate Evidence |
|---|---|---|
| Application | What result did the use case return? | Service/API result, domain assertions |
| Hibernate | How were entities/associations loaded and flushed? | Hibernate Statistics, SQL logs, persistence-context behavior |
| JDBC | How many statements/batches were actually sent? | DataSource proxy, JDBC instrumentation |
| Database | What are the final rows/columns/FKs/constraints? | JDBC queries, DB catalog, committed transaction |
| Concurrency | How do two transactions interact? | Two connections/EntityManagers, barriers, lock outcomes |
| Recovery | Are rollback/retry safe? | Transaction outcome, fresh-session reads, idempotency records |

No single metric proves total correctness. For example, Hibernate Statistics can report the number of prepared statements, but it does not by itself prove that data was committed properly; a query returning the expected entity within the same Session also does not prove that the database row was written.

## 2. Define Invariants Before Counting SQL

Before writing tests, describe the business invariants that must hold.

Inventory management system example:

```text
InventoryItem
  id
  sku (unique)
  available
  version

Reservation
  id
  inventory_item_id (FK)
  quantity
  request_key (unique)
```

A reservation request may require:

- Reservation quantity must be greater than 0.
- The SKU must exist.
- Reservations must not exceed `available`.
- Each request key can be recorded only once.
- `available` must not become negative.
- Every reservation must reference a valid `InventoryItem`.
- Two competing requests must not consume the last unit of stock together.
- If the transaction fails, no partial reservation may remain.
- If retried after a timeout, no duplicate reservation may be created.

Writing invariants first helps determine whether tests need to verify SQL, database state, locking, or recovery. If you do not yet know what must always remain true, counting queries only produces meaningless numbers.

## 3. Separate Unit Tests and Database Integration Tests

Unit tests are suitable for pure-Java business rules:

- Negative quantities are rejected.
- Invalid Order state transitions are disallowed.
- Totals are calculated accurately.
- A command produces the required domain events.

Database integration tests are necessary for:

- SQL shape and statement counts.
- Flush/auto-flush.
- Mapping and FKs.
- Unique/check/not-null constraints.
- Optimistic/pessimistic locks.
- Isolation and concurrent transactions.
- Rollback, deadlock, and retry.
- Hibernate cache, Envers, or database-specific features.

Do not mock `EntityManager`/`Session` and use that result to conclude that Hibernate SQL or database locking works correctly. Mocks can verify service orchestration, but they cannot simulate a database engine.

## 4. Choose a Production-Compatible Database

Transaction behavior, locks, constraints, SQL dialect, and query plans depend on the DBMS.

H2 can be useful for fast feedback tests, but it does not replace integration tests on PostgreSQL, MySQL, Oracle, or SQL Server running in production. For example:

- PostgreSQL marks a transaction as aborted after many statement errors.
- Lock timeouts and deadlock reporting differ across DBMSs.
- Partial/filtered unique indexes have specific syntax and semantics.
- `FOR UPDATE`, `SKIP LOCKED`, and isolation behavior have differences.
- Generated keys, sequences, and batch update counts depend on the driver.

Use Testcontainers to run the same DBMS type and a version close to production. If production uses special extensions, collations, timezones, or isolation configurations, include them in the test setup.

## 5. Initialize the Schema Using Migrations

A reliable test should run Flyway/Liquibase or the project's actual migration tool.

Process:

1. Start an empty database.
2. Run migrations in production order.
3. Initialize Hibernate with appropriate schema validation.
4. Run integration tests.
5. Verify that constraints and indexes are genuinely created.
6. Clean up data/test containers when finished.

Do not let Hibernate auto-generate the schema in tests and then conclude that production migrations are correct. A `create-drop` configuration can hide missing migrations or mismatches between mapping and DDL.

## 6. Illustrative Testcontainers Structure

PostgreSQL container example with JUnit 5:

```java
@Testcontainers
@SpringBootTest
class InventoryPersistenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }
}
```

This is a skeleton; dependencies, container lifecycle, and property names must follow the project's Spring Boot/Testcontainers versions.

If the test suite runs in parallel, avoid sharing a single schema where tests truncate or reset each other's data. Use separate databases/schemas, appropriate transaction isolation, or serialized execution for groups of tests that need shared state.

## 7. Create Repeatable Test Data

Fixtures must be explicit and independent:

```java
InventoryItem createInventory(String sku, int available) {
    InventoryItem item = new InventoryItem(sku, available);
    entityManager.persist(item);
    entityManager.flush();
    return item;
}
```

For tests that require an actual commit, the factory should run in a separate setup transaction and return the ID rather than returning a managed entity:

```java
Long createInventoryAndCommit(String sku, int available) {
    return transactionTemplate.execute(status -> {
        InventoryItem item =
            new InventoryItem(sku, available);
        entityManager.persist(item);
        entityManager.flush();
        return item.getId();
    });
}
```

Each test must know:

- Which transaction created the fixture?
- Has the fixture committed yet?
- Is the ID generated via identity or sequence?
- Are L2/query caches currently enabled?
- Does the test run in parallel with other tests?
- Does cleanup trigger audit events or other side effects?

Do not use hardcoded IDs or shared mutable fixtures in concurrent tests.

## 8. Counting SQL: Distinguish Different Count Types

"SQL count" can mean multiple things:

| Metric | Meaning | Limitation |
|---|---|---|
| SQL strings observed | Number of SQL strings seen by instrumentation | May be recorded before execution |
| Prepared statements | Number of JDBC statements prepared | Does not always equal round trips |
| Execute calls | Number of `execute`/`executeUpdate` calls | Batches have distinct semantics |
| Batch executions | Number of JDBC batch submissions | One batch contains multiple rows/statements |
| Database statements | Number of statements recorded by the DBMS | Requires DB telemetry/logging |
| Queries per request | Total query count tied to a request | Requires correlation/context instrumentation |

Do not call all of these numbers "database round trips" when the tool is measuring at a different layer.

A test can measure SQL count at the JDBC layer and cross-check it against Hibernate Statistics. The two numbers may differ due to prepares, batches, retries, or instrumentation boundaries.

## 9. Use Hibernate Statistics to Observe the ORM

Enable statistics in the test profile:

```properties
hibernate.generate_statistics=true
```

In Spring Boot:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

Obtain Statistics:

```java
SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics statistics =
    sessionFactory.getStatistics();

statistics.setStatisticsEnabled(true);
```

Useful counters:

```java
long prepared =
    statistics.getPrepareStatementCount();

long entityLoads =
    statistics.getEntityLoadCount();

long entityFetches =
    statistics.getEntityFetchCount();

long queryExecutions =
    statistics.getQueryExecutionCount();
```

Exact API names and availability depend on the Hibernate version. Statistics are typically aggregated counters scoped to the `SessionFactory`; concurrent tests or requests can interleave metrics.

In isolated tests, snapshot counters before and after an operation to compute the delta. Avoid calling `clear()` on `Statistics` during production traffic because it resets shared counters.

## 10. Snapshots and Counter Deltas

Example:

```java
record OrmSnapshot(
    long preparedStatements,
    long entityLoads,
    long entityFetches,
    long queryExecutions
) {}

static OrmSnapshot snapshot(Statistics s) {
    return new OrmSnapshot(
        s.getPrepareStatementCount(),
        s.getEntityLoadCount(),
        s.getEntityFetchCount(),
        s.getQueryExecutionCount()
    );
}
```

Usage:

```java
OrmSnapshot before = snapshot(statistics);

runOneUseCase();

OrmSnapshot after = snapshot(statistics);

long statementDelta =
    after.preparedStatements()
        - before.preparedStatements();

long entityLoadDelta =
    after.entityLoads() - before.entityLoads();
```

Deltas accurately represent a use case only if no other ORM activity intervenes in the counters during the measurement window. Run tests sequentially/in isolation or use JDBC instrumentation tied to a specific execution context.

## 11. Use StatementInspector to Record Hibernate-Generated SQL

Hibernate provides `StatementInspector` to observe SQL strings before Hibernate sends statements through JDBC.

Example:

```java
public final class RecordingStatementInspector
        implements StatementInspector {

    private final List<String> statements =
        new CopyOnWriteArrayList<>();

    @Override
    public String inspect(String sql) {
        statements.add(sql);
        return sql;
    }

    public List<String> snapshot() {
        return List.copyOf(statements);
    }

    public void clear() {
        statements.clear();
    }
}
```

Configure the inspector during test bootstrap according to the corresponding API/version.

Advantages:

- Observes SQL generated by Hibernate.
- Allows categorizing SELECT/INSERT/UPDATE/DELETE.
- Useful for detecting N+1 and verifying query shape.
- Requires no modifications to business code.

Limitations:

- Does not necessarily indicate whether the statement executed successfully.
- Does not capture bind parameter values.
- Does not accurately reflect the number of batch executions.
- May capture SQL from bootstrap or activity outside the test if the inspector is shared.
- A singleton inspector requires thread safety/concurrency handling.

Use it to observe SQL emitted by Hibernate, not as a replacement for JDBC/database-level execution metrics.

## 12. Count Execute Calls at the JDBC Layer

If the goal is to measure how many times JDBC actually calls `execute`/`executeUpdate`/`executeBatch`, use a `DataSource` proxy or JDBC instrumentation.

Conceptual example with `datasource-proxy`:

```java
ProxyDataSource proxy =
    ProxyDataSourceBuilder
        .create(realDataSource)
        .name("integration-test")
        .listener(queryExecutionListener)
        .build();
```

The listener can record:

- SQL.
- Execution method.
- Elapsed time.
- Batch size/update counts.
- Success/failure.
- Connection identity.
- Correlation/test context.

Exact configuration depends on the library and version. If the project uses P6Spy or `datasource-proxy`, use one consistent tool instead of stacking multiple proxies that make counts hard to interpret.

Do not log sensitive raw bind parameters in production. In integration tests with synthetic data, parameter capture can be useful for diagnostics.

## 13. Tie SQL Counts to a Specific Test or Request

Do not reset a global SQL counter between two concurrently running requests. You can use:

- A dedicated `DataSource`/test context per test.
- A `ThreadLocal` execution context if all DB calls run synchronously on the same thread.
- An explicit correlation ID propagated through context by instrumentation.
- A request-scoped metrics collector.
- Sequential test execution when using a global counter.

`ThreadLocal` does not automatically follow asynchronous tasks, executor threads, or reactive contexts. If a request switches threads, proper context propagation is required.

For simple integration tests, the lowest-risk approach is running a single operation within the measurement window and avoiding parallel execution of tests that share the same `SessionFactory`/counter.

## 14. Write SQL Budgets Instead of Only Logging Numbers

An assertion can enforce a budget:

```java
assertThat(statementCount)
    .isLessThanOrEqualTo(5);
```

The budget must be tied to a specific use case and fixture. For example:

- Loading an `Order` with its customer: at most 2 SELECTs.
- Loading a page of 20 orders and required associations: at most 3 SELECTs.
- Persisting a small aggregate: expected INSERT count according to mapping.
- Looking up the same entity within a Session: no second SELECT emitted thanks to L1.
- Looking up in a new Session with L2 enabled: expected cache behavior applies.

Do not impose a blanket threshold like "every request under 3 queries" across the entire application. A legitimate report may require multiple queries; what matters is that the query count fits the use case and does not grow unexpectedly with row count.

## 15. Test for N+1 Using Growing Fixtures

One way to detect N+1:

1. Create 1 Order with multiple Lines, where each Line references a Product.
2. Clear the persistence context.
3. Start SQL capture.
4. Load the list of Orders using the actual query.
5. Traverse the data exactly as the service/serializer does.
6. Stop capture.
7. Assert that the SELECT count does not grow linearly with the number of Orders/Lines unexpectedly.

Example:

```java
List<PurchaseOrder> orders =
    repository.findRecentOrders(pageable);

List<String> productNames = orders.stream()
    .flatMap(order -> order.getLines().stream())
    .map(line -> line.getProduct().getName())
    .toList();
```

If each Order or Line triggers a separate SELECT, the SQL count grows with the dataset. Testing with 1, 10, and 50 parents reveals the trend.

Do not test with only a single parent; N+1 may not stand out with a tiny fixture.

## 16. Distinguish L1 Hits, L2 Hits, and Database SELECTs

Within the same Session:

```java
InventoryItem first =
    session.find(InventoryItem.class, id);

InventoryItem second =
    session.find(InventoryItem.class, id);

assertSame(first, second);
```

The second read may be an L1 hit. It does not prove that L2 cache is working.

To test L2:

1. Session A loads the entity and finishes.
2. A new Session B loads the same ID.
3. Observe L2 statistics/provider metrics.
4. Check the JDBC SELECT count.
5. Re-run with L2 disabled to establish a baseline.

To measure SQL queries independently, control the query cache and cache regions. Do not merge L1/L2/query cache hits into a single generic cache hit count.

## 17. Control Caching in SQL-Count Tests

Caching can cause a query-count test to pass because the database is never hit, even when the test intends to measure the fetch plan/SQL.

Depending on the goal:

- Disable L2/query cache in query-shape baseline tests.
- Evict the region/entity before each isolated test.
- Use a new Session to eliminate L1.
- Separate cache behavior tests into their own suite.
- Do not clear a shared production cache just to measure.

Record the cache mode explicitly in the test report. A "3 SELECTs" test result is meaningless without knowing the cache state.

## 18. SQL Counts When Using JDBC Batching

When Hibernate JDBC batching is enabled, multiple INSERTs/UPDATEs may be grouped into `executeBatch()`.

Distinguish between:

- Number of SQL statements generated by Hibernate.
- Number of `PreparedStatement`s.
- Number of `executeBatch` calls.
- Number of rows updated by the DBMS.
- Number of actual network round trips.

For example, 100 inserts may produce 100 logical INSERTs but only a few batch executions depending on `hibernate.jdbc.batch_size`, ordering, and driver capabilities.

Do not assert round-trip counts solely from `StatementInspector`. If batching is the target, use a JDBC proxy/driver metrics and verify the final database rows.

## 19. SQL Shape Matters More Than Whitespace

SQL may differ in aliases, quoting, whitespace, and parameter markers across Hibernate versions/Dialects.

Instead of verbatim string matching, assert more stable properties:

- Statement category (SELECT/INSERT/UPDATE/DELETE).
- Tables accessed.
- Presence/absence of required joins.
- Statement count.
- Presence of pagination predicates/limits.
- Presence of tenant/soft-delete predicates.
- Presence of optimistic version predicates.
- Presence of `FOR UPDATE` if locking is required.
- Final database state.

If the SQL shape itself is a performance contract, normalize the SQL or use DB execution plan tests for the specific DBMS; still avoid hardcoding meaningless generated aliases.

## 20. Verify Persisted State: Flush Is Not Commit

After `persist`, an entity may only be managed in the persistence context:

```java
entityManager.persist(order);

assertNotNull(order.getId());
```

A generated ID does not prove that the transaction has committed. Some ID strategies assign IDs early, and the transaction can still roll back afterward.

Test pattern:

```java
entityManager.persist(order);
entityManager.flush();
entityManager.clear();

PurchaseOrder reloaded =
    entityManager.find(PurchaseOrder.class, orderId);

assertNotNull(reloaded);
```

- `flush` sends pending SQL to the database within the transaction.
- `clear` removes managed state from L1.
- A subsequent `find` uses a fresh context within the same `EntityManager` after `clear`, though the transaction may still not be committed yet.
- To prove committed state, complete the transaction successfully and read in a new transaction.

## 21. Flush, Clear, Commit, and Fresh Transaction Are Different

| Step | What It Proves | What It Does Not Prove |
|---|---|---|
| Persist | Entity was added to the persistence context | SQL has executed |
| Flush | Pending SQL was sent within the transaction | Transaction has committed |
| Clear | L1 managed state was detached | L2/query cache was cleared |
| Commit | Transaction committed successfully | External side effects completed |
| Fresh transaction read | A new transaction observes committed state per isolation | All other replicas/caches are synchronized in distributed systems |

Tests must choose the appropriate assertion level. Do not use `flush` as proof of durability.

## 22. Read the Database Directly to Verify Rows

Example using `JdbcTemplate`:

```java
Integer count = jdbcTemplate.queryForObject(
    "select count(*) from inventory_items where sku = ?",
    Integer.class,
    "SKU-100"
);

assertEquals(1, count);
```

Check field values:

```java
Integer available = jdbcTemplate.queryForObject(
    "select available from inventory_items where id = ?",
    Integer.class,
    itemId
);

assertEquals(7, available);
```

JDBC assertions verify physical database state rather than just an ORM-filtered view. For post-commit assertions, execute inside a new transaction/connection. If reading within the current transaction, understand isolation and visibility.

## 23. Persistence Context and L2 Cache Can Mask Database State

After `clear`, L1 is cleared, but L2 may still hold the entity. Therefore, a `find` after `clear` is not guaranteed to emit a SELECT.

When you need to verify the database row:

- Use an independent JDBC query.
- Or evict L2 in an isolated test.
- Or disable L2/query cache for that suite.
- Open a new transaction after commit.
- Record the cache mode.

For cache tests, conversely, enable the cache and verify invalidation separately. Do not let a single test try to measure SQL while relying on uncontrolled cache state.

## 24. Verify Foreign Keys Through the Database

A bidirectional mapping may look right in memory while the FK is wrong. Use JDBC:

```java
Long storedItemId = jdbcTemplate.queryForObject(
    "select inventory_item_id from reservations where id = ?",
    Long.class,
    reservationId
);

assertEquals(expectedItemId, storedItemId);
```

Also verify:

- The FK actually exists in the schema.
- The FK is non-nullable if the domain requires it.
- Delete behavior (`RESTRICT`/`CASCADE`/`SET NULL`) matches policy.
- The tenant key is included in a composite FK if the schema requires it.
- The migration created the constraint, not just the mapping annotation.

Do not assert only collection size or `reservation.getItem()`. Check the actual row and constraint.

## 25. Test Unique Constraints Using Two Transactions

A pre-insert check does not protect against race conditions:

```java
if (!repository.existsBySku(sku)) {
    repository.save(new Product(sku));
}
```

Two requests can both observe that the SKU does not exist yet and both attempt to insert. The database unique constraint is the final line of defense.

Test:

1. Open two independent transactions.
2. Both check that the same SKU does not exist.
3. Synchronize with a barrier.
4. Both attempt to insert.
5. One transaction commits; the other receives a unique violation.
6. Roll back the failed transaction.
7. A fresh query confirms only one row exists.

Which exact transaction wins does not matter. The invariant is that only one row exists.

## 26. Verify NOT NULL and CHECK Constraints

Mappings with `nullable = false` or Bean Validation do not replace database constraints.

DDL example:

```sql
create table inventory_items (
    id bigint primary key,
    sku varchar(80) not null unique,
    available integer not null check (available >= 0),
    version bigint not null
);
```

Negative tests should attempt to write violating data via JDBC/native SQL if the goal is to prove DB constraints. Calling only service validation proves application validation, not database constraints.

You can have both validation and database constraints; they protect at different layers.

## 27. Optimistic Locking with `@Version`

Mapping:

```java
@Entity
public class InventoryItem {

    @Id
    private Long id;

    @Version
    private long version;

    private int available;
}
```

Hibernate typically emits a version-conditioned UPDATE, conceptually:

```sql
update inventory_items
set available = ?, version = ?
where id = ? and version = ?
```

If one transaction has already updated the row and incremented the version, another transaction using the stale version will fail to update the expected row count. Hibernate reports an optimistic locking failure according to its exception hierarchy/version.

Tests must use two independent persistence contexts and transactions. Two objects in the same Session do not create real optimistic locking contention.

## 28. Test Optimistic Locking with Two EntityManagers

A test pattern can be organized using two transactions:

```text
Transaction A                  Transaction B
-------------                  -------------
Load item version 4            Load item version 4
Change available               Change available
Flush/commit
                               Flush/commit
                               -> version conflict
Rollback/close B
New transaction reads version 5
```

Assertions:

- A commits successfully.
- B fails due to stale version.
- B rolls back and its Session is discarded.
- The database retains state from A.
- Version incremented accurately according to the mapping.
- B's retry (if business logic permits) must reload the fresh state in a new transaction.

Do not assert the exact wrapper exception across every layer if Spring translation/Hibernate versions vary; assert the root cause and database outcome.

## 29. Concurrent Optimistic-Lock Test Example

This is a skeleton that must be adapted to the project's transaction manager and test executor:

```java
CountDownLatch bothLoaded = new CountDownLatch(2);
CountDownLatch allowUpdates = new CountDownLatch(1);

Callable<Void> worker = () ->
    transactionTemplate.execute(status -> {
        InventoryItem item =
            entityManager.find(InventoryItem.class, itemId);

        bothLoaded.countDown();
        await(allowUpdates);

        item.decreaseAvailable(1);
        entityManager.flush();
        return null;
    });

Future<Void> first = executor.submit(worker);
Future<Void> second = executor.submit(worker);

bothLoaded.await();
allowUpdates.countDown();
```

In real code, the two workers must have separate transaction-scoped `EntityManager`s. Do not share an injected `EntityManager` proxy in a way that causes both threads to share the same persistence context. The `await` helper must handle interrupts/timeouts; the executor must be shut down in `finally`.

Verify that one attempt succeeds and one conflicts, without relying on a fixed winner order.

## 30. Pessimistic Locking with `PESSIMISTIC_WRITE`

When row access must be serialized, JPA provides lock modes such as `PESSIMISTIC_READ` and `PESSIMISTIC_WRITE`.

Example:

```java
InventoryItem item = entityManager.find(
    InventoryItem.class,
    itemId,
    LockModeType.PESSIMISTIC_WRITE
);
```

Hibernate can generate dialect-appropriate locking SQL, such as `SELECT ... FOR UPDATE` on PostgreSQL. Specific SQL depends on the DBMS.

Tests must verify:

- Transaction A acquires the lock.
- Transaction B requests a lock on the same row.
- B waits or times out per configuration.
- A commits/rolls back and releases the lock.
- B proceeds or receives a lock timeout.
- Final data preserves invariants.

Do not merely assert that an annotation or lock mode was passed; verify concurrency behavior on a real database.

## 31. Test Pessimistic Locking with Two Connections

A more deterministic test uses barriers:

```text
Connection / Tx A                 Connection / Tx B
-----------------                 -----------------
BEGIN                             BEGIN
SELECT ... FOR UPDATE
                                  SELECT ... FOR UPDATE
                                  waits or times out
UPDATE row
COMMIT
                                  lock becomes available
                                  continue or timeout
COMMIT / ROLLBACK
```

Do not share the same JDBC connection between two transactions. Do not share the same `EntityManager`. Use latches to confirm that A holds the lock before B requests it.

To test timeouts, configure a short timeout along with an overall test time limit. Lock timeout hints/settings may be interpreted differently depending on the Hibernate dialect and DBMS; verify actual SQL/driver behavior.

## 32. Do Not Test Locks Using Arbitrary Sleeps

Concurrency tests using `Thread.sleep(500)` to "wait for the lock to be held" are flaky. Slow or fast CI machines can alter outcomes.

Prefer:

- `CountDownLatch`.
- `CyclicBarrier`.
- Phased synchronization with timeouts.
- Transaction callbacks.
- Explicit signals after the first statement completes.
- DBMS lock introspection when diagnostics are needed.

Use timeouts as safety limits, not as the primary synchronization mechanism. Every test must release locks/executors in `finally` to avoid affecting subsequent tests.

## 33. Lock Timeout and Query Timeout Are Not the Same Concept

- **Lock timeout:** limits how long to wait to acquire a lock.
- **Query timeout:** limits how long a statement/query may execute.
- **Transaction timeout:** limits transaction duration per the transaction manager/provider.
- **Connection acquisition timeout:** limits how long to wait for a connection from the pool.

They may raise different exceptions and affect the transaction differently. Tests must confirm the exact expected failure mode.

Do not configure a single timeout and label every failure a lock timeout. Log SQLState/vendor codes and the exception chain.

## 34. Deadlocks Should Be Tested as a Possible Outcome

Two transactions locking multiple rows in different orders can cause a deadlock:

```text
T1: lock row A
T2: lock row B
T1: request lock row B
T2: request lock row A
       |
       v
Database detects deadlock
       |
       v
One transaction becomes victim
```

Tests on a real DBMS can deterministically reproduce deadlocks using two transactions and barriers. Which transaction the DBMS chooses as victim may be non-deterministic.

Assertions should check:

- One transaction is aborted/chosen as victim.
- The remaining transaction can complete.
- The failed transaction is rolled back/discarded.
- The final database state preserves invariants.
- Any retry uses a new transaction.
- No duplicate/partial writes occurred.

Do not assert that T1 is always the victim or T2 is always the victim.

## 35. Maintain Consistent Lock Ordering

One way to reduce deadlocks is acquiring locks in a stable order, such as sorting IDs ascending before locking multiple `InventoryItem`s:

```java
List<Long> ids = requestedIds.stream()
    .sorted()
    .toList();

for (Long id : ids) {
    entityManager.find(
        InventoryItem.class,
        id,
        LockModeType.PESSIMISTIC_WRITE
    );
}
```

This does not eliminate all deadlocks, because the database also locks indexes/foreign keys and other code paths exist. However, it reduces a common source of cycles.

Test two requests locking the same set of IDs in opposite input orders, confirming that the service normalizes lock order and preserves invariants.

## 36. Isolation Levels and Anomalies

Transaction isolation affects concurrent reads and writes:

| Isolation | Phenomenon to Watch |
|---|---|
| READ COMMITTED | Each statement may see newer committed state |
| REPEATABLE READ | Snapshot/locking semantics depend on DBMS |
| SERIALIZABLE | May abort transactions due to serialization conflicts |
| READ UNCOMMITTED | Some DBMSs do not fully support it or map it differently |

Do not infer isolation behavior solely from the level name; PostgreSQL and MySQL/InnoDB differ in semantics in several cases.

Tests should be tied to business invariants, for example:

- Never oversell inventory.
- Never create two active reservations for the same request key.
- Total allocation does not exceed capacity.
- Never read half-finished state.
- Retry the entire transaction on serialization failure.

## 37. Check for Lost Updates and Write Skew

Optimistic locking with `@Version` can protect updates to the same entity row. However, an invariant spanning multiple rows may require a different locking or query strategy.

For example, when two doctors are on call and the rule requires at least one doctor to remain `ON_CALL`, two concurrent transactions reading both rows and each switching themselves to `OFF_CALL` can produce write skew without appropriate constraints or locking.

Tests must simulate two transactions reading the same snapshot and then updating different rows. If the invariant is not protected by per-row `@Version`, consider:

- Locking an aggregate/root row.
- Pessimistic locks.
- Serializable isolation with retries.
- Database constraints/triggers.
- Schema redesign so the invariant becomes an enforceable constraint.

Do not assume that having `@Version` on every entity makes all multi-row invariants safe.

## 38. Constraints Remain the Final Line of Defense

An application-level check such as:

```java
if (item.getAvailable() >= requested) {
    item.decreaseAvailable(requested);
}
```

is vulnerable to races when two requests read the same value simultaneously. An atomic update may be required:

```sql
update inventory_items
set available = available - :quantity,
    version = version + 1
where id = :id
  and available >= :quantity;
```

Then check the affected row count. However, native/bulk updates can bypass the persistence context, callbacks, Envers, and cache invalidation; clear/refresh/evict appropriately and verify transaction semantics.

Proper unique/check/FK constraints protect invariants even when another code path bypasses service validation.

## 39. Verify Atomic Updates and Affected Row Counts

Example repository native update:

```java
@Modifying
@Query(value = """
    update inventory_items
       set available = available - :quantity
     where id = :id
       and available >= :quantity
    """, nativeQuery = true)
int reserve(@Param("id") Long id,
            @Param("quantity") int quantity);
```

Service:

```java
int updated = repository.reserve(itemId, quantity);

if (updated != 1) {
    throw new InsufficientInventoryException();
}
```

If `updated = 0`, either the row does not exist or quantity is insufficient; the domain must distinguish between these if needed using a read in a new transaction or an appropriate query.

After a native update, do not treat an old managed entity as current state. Clear/refresh the context according to transaction design and handle L2/query cache invalidation. If the statement errors, roll back and discard the context.

## 40. Verify Transaction Rollback After SQL Failure

A test should deliberately induce a constraint violation:

```java
@Test
void failedInsertDoesNotLeavePartialRows() {
    assertThrows(
        DataIntegrityViolationException.class,
        () -> writer.insertDuplicateSku()
    );

    Integer count = jdbcTemplate.queryForObject(
        "select count(*) from products where sku = ?",
        Integer.class,
        "SKU-DUP"
    );

    assertEquals(0, count);
}
```

Conditions:

- The `writer` method executes through the Spring transaction proxy.
- The exception escapes the transactional boundary to trigger rollback.
- The verification query runs in a new transaction.
- The test does not have an outer test transaction masking commit/rollback.
- The real database has the unique constraint.

Do not assert only the exception; check the resulting rows.

## 41. Discard the Session After a Persistence Exception

When a Hibernate Session throws an exception during a persistence operation, roll back the transaction and close/discard the Session. Do not continue using that Session.

Do not use the following as recovery mechanisms:

- Calling `clear()` and continuing.
- Running diagnostic queries on the same Session.
- Calling `flush` again.
- Catching the exception and persisting the next row.
- Using `noRollbackFor` to force a commit.
- Retrying the last SQL statement on the same connection.

The persistence context may hold state inconsistent with the database, and the database transaction may already be aborted or marked rollback-only.

## 42. Retries Must Create a New Transaction and Persistence Context

Structural pattern:

```java
public ReservationResult reserveWithRetry(Command command) {
    for (int attempt = 1; attempt <= 3; attempt++) {
        try {
            return reservationWriter.reserveInNewTransaction(
                command
            );
        } catch (TransientDataAccessException ex) {
            if (attempt == 3) {
                throw ex;
            }
            backoff(attempt);
        }
    }

    throw new IllegalStateException("Unreachable");
}
```

```java
@Service
public class ReservationWriter {

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public ReservationResult reserveInNewTransaction(
            Command command) {
        // Each invocation is a brand-new unit of work.
        return performReservation(command);
    }
}
```

A separate writer bean ensures calls pass through the Spring proxy. `TransactionTemplate` can be used as an alternative. Do not retry every exception; unique/FK/validation errors do not resolve themselves on retry.

## 43. Do Not Retry Inside the Same `@Transactional` Method

A loop inside the same transaction:

```java
@Transactional
public void saveWithRetry(Product product) {
    for (int attempt = 0; attempt < 3; attempt++) {
        try {
            entityManager.persist(product);
            entityManager.flush();
            return;
        } catch (PersistenceException ex) {
            // Wrong: the old transaction/session may already be broken.
        }
    }
}
```

This does not create independent attempts. The transaction may be rollback-only, and the Session is no longer safe.

Place retry orchestration outside the transactional method. Each attempt reloads fresh data, recalculates business rules, and executes the entire unit of work from scratch.

## 44. Classify Transient and Permanent Failures

| Failure | Retry? | Handling Approach |
|---|---|---|
| Deadlock victim | Possibly | Rollback, backoff, new transaction |
| Serialization failure | Possibly | Re-run entire transaction with fresh snapshot |
| Temporary connection error | Conditionally | New connection, bounded retries |
| Lock timeout | Conditionally | Backoff and contention control |
| Optimistic conflict | Conditionally | Reload and resolve business conflict |
| Unique constraint | Usually no | Return conflict or handle idempotency |
| FK/NOT NULL/CHECK | No automatic retry | Fix data/operation |
| Mapping/SQL syntax | No | Fix code/configuration |
| Authentication/permission | No automatic retry | Fix credentials/permissions |

Use SQLState/vendor error codes and exception translation for classification. Do not retry every `RuntimeException` or `PersistenceException`.

## 45. Idempotency and Uncertain Commit Outcomes

A network failure around commit can leave the client uncertain whether the transaction committed. Retrying a creation command without an idempotency key can create duplicates.

Example request ledger table:

```sql
create table request_deduplication (
    request_key varchar(100) primary key,
    result_id bigint,
    created_at timestamp not null
);
```

Within the same transaction:

1. Insert the request key.
2. Perform the operation.
3. Record the result ID in the ledger.
4. Commit.

When retrying with the same key, the application reads the ledger in a new transaction and returns the committed result instead of executing the operation again.

Tests should simulate retrying with the same key and verify that only one reservation/order exists. The database unique key acts as the final guard when two requests arrive concurrently.

## 46. Side Effects Must Align with Transaction Outcomes

Do not send messages/emails/HTTP requests before database commit if the side effect must reflect committed data.

A dangerous flow:

```text
Persist order
    |
Publish message
    |
Flush fails
    |
Database transaction rolls back
    |
Consumer already received message
```

Use a transactional outbox or appropriate after-commit event handling. The outbox row is written in the same DB transaction as the domain change; the publisher reads and dispatches it after commit.

Tests:

- Transaction rollback leaves no outbox row.
- Commit creates exactly one outbox row.
- Publisher retries do not emit duplicates per the idempotency policy.
- Consumers process messages idempotently.
- No event is emitted for an uncommitted transaction.

## 47. Test Recovery with Batch Imports

If partial success is required, define transaction boundaries per record or per chunk.

One-record-per-transaction example:

```java
for (ProductInput input : inputs) {
    try {
        transactionTemplate.executeWithoutResult(status -> {
            repository.save(map(input));
            repository.flush();
        });
        results.add(ImportResult.success(input.sku()));
    } catch (DataIntegrityViolationException ex) {
        results.add(ImportResult.failure(input.sku()));
    }
}
```

The exception is caught outside the callback, after `TransactionTemplate` has rolled back the failed transaction. The next iteration uses a new transaction.

For large chunks, if one record causes a chunk to fail, you can retry a fresh chunk or subdivide to isolate the failing row. Never continue using the Session of a chunk that threw a persistence exception.

## 48. JDBC Batches and Partial Failures

Hibernate may group statements into JDBC batches. When batch execution fails, the driver may report partial update counts, `SUCCESS_NO_INFO`, or `EXECUTE_FAILED` depending on the driver.

Do not deduce that every row in the batch rolled back solely from the exception message. Transaction rollback determines the outcome of the transaction according to DBMS semantics.

Test with a production-equivalent JDBC driver:

- Batch insert succeeds.
- One row violates a unique constraint.
- Batch flush throws an exception.
- Transaction rolls back.
- A fresh connection confirms no rows from the failed transaction remain.
- Retry with corrected input in a new transaction.
- Verify no duplicates exist.

## 49. Test Lock Recovery After Timeout/Deadlock

A recovery test should also inspect the state after an error:

1. Transaction A holds a lock.
2. Transaction B requests the lock and times out.
3. B rolls back/closes.
4. A commits or rolls back and releases the lock.
5. A new Transaction C reads the row.
6. C can acquire the lock and update normally.
7. Database invariants still hold.

If Session B remained open after a lock timeout, the test must verify that the application does not reuse it. Open a fresh `EntityManager`/Session for the next attempt.

## 50. Test Bounded Deadlock Retries

A deadlock victim can be retried if the operation is idempotent and logic is recomputed.

Example policy:

- At most 3 attempts.
- Short exponential backoff with jitter.
- Retry only SQLStates/vendor codes classified as deadlock/serialization.
- Each attempt uses a fresh transaction.
- Log attempt number and correlation ID.
- Do not hold a database connection during backoff.
- After the final failure, return an observable error and alert.

Tests should inject/induce a deadlock in the DBMS test container, verify one transaction rolls back, verify a new attempt can finish, and confirm no duplicate rows exist. Do not rely on the DBMS always choosing the same transaction as victim.

## 51. Test Isolation with Two Transactions Instead of a Single Test Transaction

Many test frameworks wrap each test in a single transaction and roll it back at the end. While convenient for cleanup, this does not prove two independent transactions committed properly.

To test locking/concurrency:

- Use two `EntityManager`s/connections.
- Each worker has its own transaction.
- Do not let an outer test transaction hold locks or keep fixtures uncommitted.
- Commit fixtures before workers read.
- Synchronize with latches/barriers.
- After workers finish, read state in a new transaction.
- Clean up in a separate transaction or via container teardown.

Never share an injected `EntityManager` across threads.

## 52. Test Real Transaction Commits

Spring's `TransactionTemplate` can explicitly control transaction boundaries:

```java
Long id = transactionTemplate.execute(status -> {
    InventoryItem item = new InventoryItem("SKU-1", 10);
    entityManager.persist(item);
    entityManager.flush();
    return item.getId();
});

// Callback completes normally; transaction commits.
```

Then read in a new transaction:

```java
transactionTemplate.executeWithoutResult(status -> {
    entityManager.clear();

    InventoryItem reloaded =
        entityManager.find(InventoryItem.class, id);

    assertEquals(10, reloaded.getAvailable());
});
```

If `TransactionTemplate` is invoked from code without an outer transaction, the callback creates an independent boundary per configuration. If an outer transaction exists, the template's propagation determines whether it joins or starts a new one; verify propagation in tests.

## 53. Do Not Use L1 Cache to Prove Persisted State

Consider a test:

```java
entityManager.persist(item);
entityManager.flush();

assertEquals(10, item.getAvailable());
```

This assertion only reads back the managed object in memory. It does not prove the database stored the right value.

Refresh the context:

```java
entityManager.clear();

InventoryItem reloaded =
    entityManager.find(InventoryItem.class, item.getId());

assertEquals(10, reloaded.getAvailable());
```

To be certain the database committed, commit first and read in a new transaction. To ensure L2 is not hiding SQL, use JDBC assertions or explicitly control caching.

## 54. Verify Use-Case SQL Counts After Commit

SQL capture often observes statements sent during the active transaction body. Some SQL may be emitted at commit/flush after the service method returns.

For complete measurement:

- Start capture before calling the service.
- Keep capture active across the transaction interceptor commit.
- Stop capture after the call returns or throws.
- Include statements from callbacks/listeners if they execute within the same execution context.
- Exclude fixture/setup SQL from the measurement window.
- Clearly document transaction boundaries.

If capture starts and stops strictly inside the service method before interceptor commit, final flush SQL may be missed.

## 55. Verify SQL Counts Alongside Data Results

A low query count that returns wrong data is still a bug. A high query count returning right data may be a performance regression.

Each test should combine:

- SQL count/shape assertions.
- Returned result assertions.
- Persisted database state assertions.
- Constraint/lock outcome assertions where applicable.
- Transaction outcome assertions.

Fetch plan example:

1. Create 20 Orders with Lines.
2. Load a page.
3. Access the fields the API actually needs.
4. Assert SELECT count stays within budget.
5. Assert 20 Orders and exact total Lines.
6. Check FK/soft-delete/tenant predicates if required.

Do not reduce query count by dropping rows or distorting filters.

## 56. Check Query Plans Even When SQL Counts Look Reasonable

A single SELECT can still be very slow due to a full table scan or join explosion.

When SQL count meets the budget but latency is high, inspect:

- DBMS-appropriate `EXPLAIN`/`EXPLAIN ANALYZE`.
- Index usage.
- Estimated vs actual rows.
- Join order/cardinality.
- Sort/hash spills.
- Lock waits.
- Buffer/cache reads.
- Parameter selectivity.

Do not hardcode absolute cost estimates in CI if the environment is unstable. You can test index existence/schema and maintain a dedicated performance suite for query plans/latency.

## 57. Test Indexes and Uniqueness

An index can serve both query performance and uniqueness. Tests should verify that migrations created the right indexes, not only entity annotations.

Check:

- Unique indexes on business keys.
- Composite indexes by tenant + key where needed.
- Indexes supporting FK joins.
- Indexes by status/time for pagination.
- Partial indexes for active rows if supported by the DBMS.
- Index columns/order matching query predicates.

If using a PostgreSQL partial unique index for active rows, test key reuse after soft delete and restore conflicts. If using a composite tenant key, test using the same business key across two tenants and uniqueness within each tenant.

## 58. Verify Multi-Tenant Predicates and Locks

If the application uses shared tables, every query/update must enforce the correct tenant scope.

An SQL count test can assert that the SELECT/UPDATE contains the tenant predicate, while database-state verification confirms:

- Tenants A and B hold rows with the same business ID/key per policy.
- Request A cannot read/update/delete Tenant B's row.
- Tenant A's lock does not mistakenly lock Tenant B's row when key design permits separation.
- Unique constraints are properly scoped per tenant.
- Retries never lose tenant context.
- Cache keys do not mix tenant state.

If tenant context is stored in `ThreadLocal`, concurrency tests require explicit context propagation and cleanup. Never let a thread pool reuse stale tenant context.

## 59. Verify Soft Delete Within SQL Budgets

Soft delete can add a predicate to every SELECT:

```sql
select ...
from purchase_orders
where deleted = false
  and tenant_id = ?
```

Tests should verify:

- Standard queries filter out deleted rows.
- Admin/history queries can read deleted rows per policy.
- Count queries and page content queries share the same filter.
- Association loads respect visibility.
- Unique/index policies match.
- Soft delete emits the UPDATE or provider behavior expected.
- Restore makes the entity visible again per contract.

Do not check only the returned service list; query counts and SQL predicates can reveal a repository path missing the filter.

## 60. Verify Cache Invalidation After Writes

When L2/query cache is enabled:

1. Session A loads the entity and warms the cache.
2. Transaction B updates/deletes/soft-deletes it.
3. B commits.
4. A new Session C loads/queries.
5. Assert fresh data and proper visibility.
6. Check L2/query cache metrics and SQL count.
7. Repeat with native SQL/bulk updates if the application has those paths.

Native/bulk paths can bypass Hibernate invalidation. Explicit eviction/refresh is needed, or avoid caching entities subject to external writes.

SQL-count tests must document cache state to avoid misleading conclusions.

## 61. Failure Injection for Database Integration

A recovery verification suite should cover failure scenarios:

| Failure Injection | What to Verify |
|---|---|
| Unique constraint violation | Transaction rolls back, no partial rows |
| FK violation | No orphan/inconsistent references |
| Optimistic conflict | One writer wins; loser reloads/retries cleanly |
| Lock timeout | Failed transaction terminates, lock released |
| Deadlock | Victim rolls back; retry uses fresh transaction |
| Serialization failure | Entire transaction retries |
| Connection loss | Session/connection discarded |
| Query timeout | Broken unit of work is not continued |
| Batch failure | Transaction rolls back; final rows remain clean |
| External side-effect failure | Outbox/retry produces no duplicates |

Inject failures only in test environments. Never kill a production database or disrupt a shared environment to test recovery.

## 62. Verify Rollback and Absence of Partial Writes

A use case writing multiple tables:

```text
Create Order
  +-- insert purchase_order
  +-- insert order_lines
  +-- update inventory
  +-- insert outbox_event
```

If updating inventory fails, the transaction must roll back all writes in the same transaction.

Test:

1. Create and commit fixtures.
2. Invoke the use case causing a failure after some SQL has executed.
3. Confirm the exception propagates/triggers rollback.
4. Open a new transaction.
5. Verify no new Order exists.
6. Verify no new OrderLines exist.
7. Verify inventory is unchanged.
8. Verify no outbox row exists.
9. Confirm pre-transaction data remains intact.

This atomicity test is more important than only asserting the exception type.

## 63. Verify Transaction State After Errors

After a failure, verify:

- The old transaction rolled back or was finalized by the transaction manager.
- The old Session closed/was discarded or terminated by the framework.
- No subsequent queries run on the broken persistence context.
- A new attempt uses a new transaction/persistence context.
- No connection remains held by application code.
- Locks are released.
- The connection pool is not exhausted.
- Error responses/reports reflect the true outcome.

A recovery test should inspect database state with a fresh connection and may check pool metrics when errors risk leaks.

## 64. Connection Pool and Resource Recovery

After an exception or network failure, a connection may become invalid. The connection pool/driver must detect and evict broken connections per configuration.

Check:

- Connection acquisition timeout.
- Appropriate validation/keepalive settings.
- Leak detection.
- Active/idle/pending connection metrics.
- Pool behavior during DB restart/failover.
- Transaction timeout.
- Connection closure after rollback failures.
- Never holding connections during backoff/retry.

Do not retain a JDBC connection manually to retry after a Hibernate Session fails. Open a new transaction so the pool supplies a valid connection.

## 65. Test Uncertain Commit Outcomes

If a client loses connectivity right at commit, the application may not know whether the database committed. Tests cannot assume every network error implies a rollback.

Design:

- Every command carries an idempotency key.
- Persist the key and business result in the same transaction.
- Retries reuse the original key.
- If the key exists, return the committed result.
- If the key does not exist, execute the new operation per policy.
- A unique constraint protects when two retries run concurrently.

Failure injection tests around commit must verify no duplicates are created and outcomes can be reconciled. This is a distinct recovery requirement, not just SQL retry.

## 66. Do Not Use a Rollback-Only Test Transaction to Test After-Commit Behavior

Many Spring test slices open a transaction and roll it back at the end of the test. This simplifies cleanup, but it does not prove:

- The transaction truly committed.
- After-commit listeners executed.
- The outbox publisher sees the committed row.
- Deferred constraints were checked.
- A new transaction can read the data.

Use `TransactionTemplate`/programmatic transactions to genuinely commit and read in a new transaction when needed. Clean up via a separate transaction or container teardown.

## 67. Test Envers/Auditing When Persistence Fails

If entities use Envers or audit listeners:

- Successful persist/update creates revisions per policy.
- Failed transactions leave no committed audit rows.
- Rollback after flush removes audit writes from the same transaction.
- Native/bulk paths are explicitly recognized as potentially bypassing Envers.
- Revision metadata actor/correlation IDs are accurate.
- Multiple entity changes in one transaction follow proper revision semantics.

Do not assert revision counts inside the same uncommitted transaction. Read audit history after commit/rollback in a fresh context.

## 68. Test Locking with Database Constraints and Affected Rows

Some use cases use atomic SQL updates rather than load-modify-save. In these cases, the affected row count is critical evidence:

```java
int changed = jdbcTemplate.update(
    """
    update inventory_items
       set available = available - ?
     where id = ?
       and available >= ?
    """,
    quantity,
    itemId,
    quantity
);

assertEquals(1, changed);
```

If `changed = 0`, either the row does not exist or quantity is insufficient; the domain must distinguish these if necessary with a read in a new transaction or suitable query.

Under concurrency, when two requests update together, total affected rows and the final database value must preserve invariants. Use a clearly defined constraint/locking strategy.

## 69. Do Not Let Query-Count Tests Depend on Execution Order

SQL counts can vary due to:

- Parallel test execution.
- Shared `SessionFactory` Statistics.
- Warm caches from earlier tests.
- Different fixture dataset sizes.
- Auto-flush.
- Lazy loading triggered by assertions/`toString`/JSON serialization.
- Logging or listeners issuing extra queries.
- Different ORM versions/Dialects.

For stability:

- Each test creates its own fixtures.
- Reset/isolate the collector; do not reset global production counters arbitrarily.
- Open a fresh Session.
- Control L2/query caches.
- Start capture after setup.
- Stop capture after commit.
- Do not run tests sharing the same counter concurrently.
- Assert meaningful budgets and SQL behavior; avoid overly brittle exact counts.

## 70. Watch for Lazy Loading During SQL Measurement

An assertion reading a Customer name across an association can trigger a lazy SELECT. Logging entity `toString()` can also trigger associations if `toString` dereferences fields.

When testing query counts:

- Traverse only the fields the endpoint/service requires.
- Do not let test assertions accidentally load a different graph than production.
- Do not serialize the entire entity if the API uses a DTO.
- Capture SQL before accessing associations during assertion setup if verifying lazy behavior.
- Assert both SELECT counts and final DTO data.

Measure the realistic end-to-end use case, not only an isolated repository method if the bottleneck occurs at the service or serialization layer.

## 71. Verify Pagination and Count Queries

A paged endpoint typically executes a content SELECT and a count SELECT. Fetch-joining a collection alongside pagination can trigger Hibernate warnings, force in-memory pagination, or alter queries depending on mapping and version.

Test:

- Content rows match the requested page and ordering.
- Total count is accurate.
- SQL executes pagination in the DB if required.
- Unneeded full collections are not loaded.
- No N+1 occurs during DTO mapping.
- SELECT count stays stable regardless of page size.
- The query plan uses appropriate indexes.

Do not merely assert that the response has 20 items; inspect the SQL to confirm the database performs pagination properly.

## 72. Verify Batch Fetching and N+1 Tradeoffs

Hibernate can use batch fetching or subselect fetching to mitigate N+1. However, a given batch size may still issue more queries when datasets grow or cache state differs.

Test across multiple sizes:

| Parents | Expected Behavior |
|---:|---|
| 1 | Baseline |
| 10 | Does not grow linearly by one SELECT per parent |
| 50 | Query count remains within budget |
| 200 | No memory/query regression |

Do not force a single rigid exact count across Hibernate versions if fetch strategies can evolve. Use a well-grounded upper bound and verify full query shape and returned data.

## 73. Verify SQL Counts for Writes

Persisting an aggregate may emit:

- Parent INSERT.
- Children INSERTs.
- Join table row INSERTs.
- Foreign key UPDATEs if mapping/action ordering requires them.
- Audit table writes.
- Outbox rows.
- Sequence fetches.

Define expected statement budgets based on the mapping and generator strategy. Sequence-based IDs may emit additional sequence statements; identity generation can force early INSERTs and impact batching.

When upgrading Hibernate or changing ID generators, update expectations based on verified behavior rather than blindly editing test numbers to pass without understanding the new SQL.

## 74. Measure Batch Inserts/Updates and Flush Boundaries

For large datasets, flushing and clearing per chunk bounds the persistence context size:

```java
for (int i = 0; i < items.size(); i++) {
    entityManager.persist(items.get(i));

    if ((i + 1) % 50 == 0) {
        entityManager.flush();
        entityManager.clear();
    }
}
```

This optimizes large batches, yet if one `flush` throws a persistence exception, the current transaction fails. Never catch it and continue looping within the same transaction/Session.

If partial success is required, each chunk needs its own transaction boundary. If the whole batch is atomic, one failure must roll back the entire batch per policy.

## 75. Verify Locking on Deletes and Updates

Locking does not apply solely to reads:

- Updating an entity with `@Version` checks the version.
- Pessimistic locks can serialize read-modify-write.
- Deletes may require version predicates.
- FK constraints can create lock interactions.
- Soft deletes are usually UPDATEs and may need version checks.
- Bulk updates/deletes can bypass entity-level version semantics unless predicates/increments are written explicitly.

Test concurrent updates/deletes with two transactions and verify one operation conflicts per policy. Do not assume soft delete is "just flipping a boolean" and therefore needs no locking.

## 76. Verify Lock Scope and Query Behavior

A query using a pessimistic lock may lock selected rows and affect joined tables depending on dialect and lock scope.

Tests must establish:

- Which rows are locked.
- Are associations/joined tables locked too?
- Is pagination compatible with the lock?
- Are query/lock timeouts enforced?
- Are locks released on commit/rollback?
- Is an unlocked reading transaction blocked?
- Does the DBMS support the chosen lock mode/hint?

Do not infer lock scope solely from `LockModeType` in source code. Use SQL capture and two-connection integration tests.

## 77. Verify Tenants, Caching, and SQL Counts Together

A query can stay within its SQL budget yet miss a tenant predicate, returning wrong data. A cache hit can reduce SQL yet return another tenant's entity if cache keys or isolation are broken.

Test identical IDs across two tenants:

1. Tenant A creates a row.
2. Tenant B creates a row with a matching ID/business key per schema strategy.
3. Open new Sessions in each tenant.
4. Warm A's cache, then read B.
5. Update/delete in A.
6. Confirm B is unaffected.
7. Capture SQL and verify tenant scope.
8. Inspect database rows and cache metrics.

Correctness and security must take priority over query counts. Never accept a favorable SQL budget if predicates or cache isolation are wrong.

## 78. Verification Report Template per Use Case

A report can follow this template:

```text
Use case:
  reserve inventory

Environment:
  Hibernate:
  JDK:
  Database:
  JDBC driver:
  Cache:
  Isolation:

Fixture:
  inventory available:
  concurrent requests:
  tenant count:

SQL:
  Hibernate prepared statement delta:
  JDBC execute count:
  batch executions:
  SELECT / INSERT / UPDATE / DELETE:
  query shape notes:

Persisted state:
  rows inserted:
  rows updated:
  FK/unique/check constraints:
  committed values:

Locks:
  lock mode:
  version before/after:
  lock wait/timeout:
  conflict outcome:

Recovery:
  failure injected:
  rollback result:
  retry attempts:
  idempotency result:
  outbox/audit rows:

Decision:
  pass/fail:
  regression:
  follow-up:
```

The report must specify the instrumentation layer. Never compare JDBC execute counts with Hibernate prepared statement counts as if they shared the same definition.

## 79. Recommended Integration Test Matrix

| Group | Scenario | Key Assertion |
|---|---|---|
| SQL count | Load page with associations | SELECTs within budget, no N+1 |
| SQL shape | Tenant/soft-delete query | Correct predicates present |
| Writes | Persist aggregate | Accurate INSERT/FK/rows |
| Flush | Constraint violation | Exception occurs at flush/commit as expected |
| Commit | Fresh transaction read | Committed data accurate |
| Rollback | Failure mid-aggregate writes | No partial rows |
| Unique | Two requests, same key | Only one row committed |
| Optimistic lock | Two writers, same version | One writer conflicts |
| Pessimistic lock | Two transactions, same row | Wait/timeout per policy |
| Deadlock | Reversed lock order | Victim rolls back, invariant preserved |
| Retry | Transient failure | Fresh transaction/session, bounded attempts |
| Idempotency | Retry with same request key | No duplicates |
| Batch | One failing row | Partial/all-or-nothing per policy |
| Cache | Warm then update/delete | No stale reads |
| Envers | Commit/rollback | History reflects committed changes only |
| Multi-tenant | Same IDs | No data mixing |
| Migration | Empty database | Accurate schema/constraints |

You do not need every combination for every entity. Select high-risk use cases and the most critical invariants.

## 80. CI Pipeline for the Verification Suite

A pipeline can be divided into layers:

```text
Compile + static checks
        |
        v
Unit tests (domain rules)
        |
        v
Database integration tests
  - migrations
  - SQL budgets
  - persisted state
  - constraints
        |
        v
Concurrency/recovery tests
  - optimistic/pessimistic locks
  - deadlock/timeout
  - retry/idempotency
        |
        v
Performance suite
  - query plans
  - latency percentiles
  - batch throughput
        |
        v
Artifact/report
```

SQL-count and persisted-state tests can run frequently in CI. Deadlock/network failure tests can run in a separate integration profile if they need heavy resources or DBMS-specific setup.

Do not let timing-sensitive performance tests make the unit test suite flaky. Separate correctness assertions from benchmark thresholds.

## 81. Distinguish Correctness Gates and Performance Gates

**Correctness gates** should yield deterministic outcomes:

- No duplicate business keys.
- `available` is never negative.
- Valid FKs.
- Failed transactions leave no partial rows.
- Optimistic conflicts are detected.
- Retries create no duplicates.
- Tenant isolation holds.
- Audit/outbox semantics hold.

**Performance gates** typically require tolerances:

- SQL count stays within budget.
- No N+1 emerges.
- p95/p99 stays within target on a stable benchmark environment.
- Reasonable batch size/throughput.
- Lock wait stays within policy.
- DB connection pool is not exhausted.

Never lower a correctness gate in exchange for performance. A fast use case that writes bad data is a failure.

## 82. When SQL Counts Increase After a Hibernate Upgrade

Investigate in order:

1. Compare Hibernate core/Dialect/JDBC driver versions.
2. Compare SQL captures before and after.
3. Identify whether new statements are SELECTs, sequences, audits, or batches.
4. Check fetch plans, eager associations, and auto-flush.
5. Check L1/L2/query cache states.
6. Check bytecode enhancement/proxy/lazy-loading behavior.
7. Check ID generators and batching.
8. Check framework listeners/callbacks.
9. Confirm fixtures and transaction boundaries match.
10. Adjust the budget only after understanding the root cause.

Never delete a query-count assertion simply because an upgrade caused the test to fail. Query budgets serve as signals for behavioral changes.

## 83. When Persisted State Differs from In-Memory Objects

If the returned object looks correct while the database row is wrong:

- Check whether the transaction actually committed.
- Check whether `merge` returned a managed instance distinct from the input object.
- Check owning side and FKs.
- Check flush/clear/reload.
- Check triggers/generated columns.
- Check whether bulk/native updates bypassed the persistence context.
- Check for stale L2 cache entries.
- Check transaction isolation and read replicas.
- Check tenant/schema routing.
- Check rollback-only status or commit failures.

Read the row with JDBC in a new transaction to separate ORM view from physical state.

## 84. When Lock Tests Become Flaky

Common causes:

- The two workers are not actually using two separate transactions/connections.
- One transaction committed before the other worker loaded.
- Latches placed in the wrong spots.
- Timeouts too short relative to CI speed.
- Connection pool lacks enough connections.
- An outer test transaction holds unexpected locks.
- The DBMS picks varying deadlock victims.
- The test relies on sleeps or OS thread scheduling order.

Place barriers after both transactions have loaded state or after A confirms lock acquisition. Log transaction IDs, thread IDs, and DB lock diagnostics when needed. Always enforce timeouts and clean up resources in `finally`.

## 85. When Retries Create Duplicates or Lose Data

Check:

- Did the retry run inside the same Session/transaction?
- Did the first attempt commit while its response was lost?
- Does the idempotency key have a unique constraint?
- Did the retry inadvertently generate a new key?
- Was a detached entity from the failed attempt merged back in?
- Was business state reloaded and recomputed?
- Was an external side effect fired before commit?
- Is the outbox consumer idempotent?
- Is transaction propagation genuinely `REQUIRES_NEW`?
- Did self-invocation bypass the Spring proxy?

Retries are safe only when transaction boundaries, idempotency, and uncertain commit handling are designed together.

## 86. Principles for Maintaining the Verification Suite

- Keep SQL collectors decoupled from business code.
- Scope metrics to individual tests/requests; avoid resetting global counters arbitrarily.
- Document instrumentation layer and cache state clearly.
- Use a production-equivalent DBMS for constraints and locks.
- Create explicitly committed fixtures when testing concurrency.
- Never share an `EntityManager`/Session across threads.
- Flush/clear/reload when inspecting ORM state; use a fresh transaction when verifying commits.
- Read database rows with JDBC for physical-state assertions.
- Assert meaningful invariants and SQL budgets; avoid brittle exact SQL formatting checks.
- Roll back and discard the Session after any persistence exception.
- Retry the entire transaction using a fresh persistence context.
- Use idempotency keys for uncertain commit outcomes.
- Verify side effects via outbox/after-commit semantics.
- Keep correctness gates independent of performance gates.
- Record environment/versions so CI results can be compared cleanly against production-like tests.

## 87. Conclusion

A complete persistence verification suite connects executed SQL to actually committed data, concurrency outcomes, and recovery capability under failure.

1. **SQL count:** measure at the proper layer using Hibernate Statistics for ORM metrics and JDBC instrumentation for execute/batch counts; test N+1, fetch plans, and SQL budgets.
2. **Persisted data:** distinguish persist, flush, and commit; clear L1, read in a new transaction, and use JDBC to verify rows, columns, foreign keys, and constraints.
3. **Locks:** use two independent transactions/`EntityManager`s to test optimistic version conflicts, pessimistic locks, timeouts, and deadlocks; synchronize tests with barriers/latches.
4. **Recovery:** inject constraint/lock/connection failures, confirm rollback leaves no partial writes, discard the Session after a persistence exception, and retry the entire unit of work with a fresh transaction.
5. **Idempotency:** handle uncertain commit outcomes with request keys/unique constraints and verify retries produce no duplicates.
6. **Consistency:** test cache invalidation, Envers, outbox, tenant isolation, and migrations wherever they participate in the persistence path.
7. **CI:** separate correctness gates from performance gates, use a production-equivalent DBMS, and record environment/instrumentation details so results are reproducible.

When a test merely says "the method did not throw," it reveals nothing about what the database actually did. Once a verification suite captures SQL, confirms committed rows, simulates competing transactions, and proves rollback/retry preserve invariants, the engineering team gains strong enough evidence to change mappings, fetch plans, locking, or Hibernate versions while staying in control of data integrity.
