# Preventing Flaky Tests with Timeouts, Data Cleanup, and Clear Transaction Boundaries

## Why Are Concurrency Tests Prone to Flakiness?

A concurrency test typically launches multiple threads, connections, and transactions accessing data simultaneously. Outcomes depend on thread scheduling, database speed, connection pools, CI machine load, and when transactions acquire or release locks. A test that passes on a personal laptop can fail intermittently in CI if it relies on timing assumptions or shared state.

Common causes include:

- Using `Thread.sleep()` to guess when another thread has reached a step.
- Waiting on a `Future`, latch, barrier, or HTTP request without a timeout.
- Creating fixtures inside an uncommitted transaction so workers on other threads cannot see them.
- Having Spring open a transaction automatically on the test method while asynchronous work commits in separate transactions.
- Tests sharing IDs, emails, accounts, or tables and deleting each other's data.
- Running cleanup while workers are still executing or failing to clean up dependent records.
- Using H2 to infer MySQL/PostgreSQL locking and isolation behavior in production.
- Holding transactions and connections open while the test waits on another thread or service.

A stable concurrency test needs three explicit boundaries: **thread synchronization points, bounded timeouts on every operation that can hang, and isolated transaction/data boundaries per test**.

## Coordinate Threads with Signals, Not Guessed Timing

`Thread.sleep()` merely pauses the current thread. It does not prove another thread reached a specific state. On slow CI, the other thread may not have run yet; on fast CI, it may have already passed the state you wanted to observe. Thus, sleeps create machine-speed-dependent tests.

Use synchronization primitives to express the exact event being awaited:

| Primitive | When to Use |
| --- | --- |
| `CountDownLatch` | One or more threads signal readiness, or the main thread waits for a set of events to complete. |
| `CyclicBarrier` | A group of threads must meet at a checkpoint before continuing. Reusable across rounds. |
| `Phaser` | Participant count or phase count changes during the test. |
| `Semaphore` | Limiting how many threads enter a section or modeling a resource with finite slots. |
| `Future.get(timeout, unit)` | Waiting for a background task's result within a bounded deadline. |

### Example: Starting Two Workers Simultaneously

A start gate prevents the first worker from finishing before the second worker is even scheduled:

```java
ExecutorService executor = Executors.newFixedThreadPool(2);
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);

Callable<Result> worker = () -> {
    ready.countDown();
    await(start, Duration.ofSeconds(5));
    return service.performConcurrentOperation();
};

Future<Result> first = executor.submit(worker);
Future<Result> second = executor.submit(worker);

try {
    assertTrue(ready.await(5, TimeUnit.SECONDS),
            "Both workers should become ready");
    start.countDown();

    Result firstResult = first.get(5, TimeUnit.SECONDS);
    Result secondResult = second.get(5, TimeUnit.SECONDS);
    assertResults(firstResult, secondResult);
} finally {
    start.countDown(); // Prevent workers from hanging at the gate if an assertion fails.
    executor.shutdownNow();
    assertTrue(executor.awaitTermination(5, TimeUnit.SECONDS),
            "Executor should terminate");
}
```

The `await` method above is a bounded helper:

```java
private static void await(CountDownLatch latch, Duration timeout) {
    try {
        if (!latch.await(timeout.toMillis(), TimeUnit.MILLISECONDS)) {
            throw new AssertionError("Timed out waiting for synchronization");
        }
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new AssertionError("Worker was interrupted", e);
    }
}
```

A start gate aligns start timing, yet does not by itself guarantee two threads read the same value or contended on the same lock. To reproduce a specific interleaving, place additional latches/barriers at the exact step in the flow—for example, after both transactions finish reading and before they write.

### Forcing a Specific Interleaving

Suppose you want to demonstrate that an unlocked read-then-write algorithm loses updates. Both workers must read the same value before either writes:

```java
CountDownLatch bothRead = new CountDownLatch(2);
CountDownLatch allowWrite = new CountDownLatch(1);

Callable<Void> unsafeWorker = () -> transactionTemplate.execute(status -> {
    Integer current = jdbcTemplate.queryForObject(
            "SELECT quantity FROM inventory WHERE product_id = ?",
            Integer.class,
            productId);

    bothRead.countDown();
    await(allowWrite, Duration.ofSeconds(5));

    jdbcTemplate.update(
            "UPDATE inventory SET quantity = ? WHERE product_id = ?",
            current - 1,
            productId);
    return null;
});
```

The test submits two workers, waits for `bothRead` to reach 0, and then opens `allowWrite`. Both read the same stale value; when each writes `current - 1`, one update overwrites the other. This synchronizes on actual state rather than sleep durations.

Always open the gate inside `finally` so workers never hang if an assertion or setup step fails:

```java
try {
    Future<Void> first = executor.submit(unsafeWorker);
    Future<Void> second = executor.submit(unsafeWorker);

    assertTrue(bothRead.await(5, TimeUnit.SECONDS));
    allowWrite.countDown();

    first.get(5, TimeUnit.SECONDS);
    second.get(5, TimeUnit.SECONDS);
} finally {
    allowWrite.countDown();
    executor.shutdownNow();
    assertTrue(executor.awaitTermination(5, TimeUnit.SECONDS));
}
```

For `SELECT ... FOR UPDATE`, never place a barrier after both workers' locking read: the second worker waits for the first to release the lock, so it cannot reach the barrier together with the first. Instead, synchronize prior to acquiring the lock or use a latch to hold the first transaction open while launching the second. If the test must prove the second transaction actually waited on a lock, query the target database's lock diagnostics; never infer lock blocking from a sleep duration.

## Configure Timeouts Across Multiple Layers

A concurrency test can hang in many places: waiting on threads, waiting for connections, waiting on locks, waiting on SQL, waiting on HTTP, or waiting for asynchronous state. Setting a timeout solely on the test method is insufficient if background tasks still hold connections or threads after the test fails.

Configure timeouts across these layers:

| Layer | Mechanism | Purpose |
| --- | --- | --- |
| Test method | JUnit `@Timeout` | Prevents the overall test from running forever. |
| Thread synchronization | `CountDownLatch.await(timeout)` or `CyclicBarrier.await(timeout)` | Detects a participant failing to reach the sync point. |
| Background tasks | `Future.get(timeout, unit)` | Detects a worker failing to return on time. |
| Database lock | `lock_timeout`, `innodb_lock_wait_timeout`, or equivalent | Bounds server-side lock wait duration. |
| SQL statement | JDBC query timeout or database statement timeout | Bounds runaway queries. |
| HTTP | Connect, response/read, and overall request timeouts | Bounds waiting on external services. |
| Eventual state | Awaitility or bounded polling | Waits for asynchronous state within an allowed window. |

### Outer Timeouts Must Exceed Inner Timeouts

Layer timeouts in ascending order so the test has headroom to observe errors and clean up:

```text
Database lock timeout       2 seconds
Future.get                  4 seconds
JUnit test timeout         10 seconds
```

These numbers are illustrative. Tune actual values for CI load, dataset size, container startup, and expected response times. Test timeouts should exceed subtask timeouts so the test can collect errors, roll back, and close resources before being killed.

Never set timeouts excessively tight just to make tests run fast. A timeout hugging normal response times turns minor CI jitter into false failures. The goal is preventing infinite hangs and catching deadlocks, not forcing unrealistic speed.

### JUnit 5

Configure a test-level timeout:

```java
@Test
@Timeout(value = 10, unit = TimeUnit.SECONDS)
void concurrentRequestsShouldPreserveInventory() {
    // Arrange, coordinate workers, assert and clean up.
}
```

In tests relying on thread-bound transactions, be careful with timeout APIs that run test code on a different thread. `assertTimeoutPreemptively` executes the lambda on a separate thread; Spring transactions are normally bound to the current thread via `ThreadLocal`, so the test transaction would no longer wrap the executed work. Check JUnit's thread mode and prefer same-thread timeouts for transaction-bound tests.

### Database Timeouts

In PostgreSQL, set limits per transaction:

```sql
BEGIN;
SET LOCAL lock_timeout = '2s';
SET LOCAL statement_timeout = '4s';

SELECT *
FROM inventory
WHERE product_id = 42
FOR UPDATE;

COMMIT;
```

`lock_timeout` limits lock wait time; `statement_timeout` limits total statement execution time. Using `SET LOCAL` inside a transaction scopes the setting strictly to that transaction.

In MySQL, `innodb_lock_wait_timeout` limits InnoDB row-lock wait time per session. Set it at the session level on test connections:

```sql
SET SESSION innodb_lock_wait_timeout = 2;
```

Do not confuse lock wait timeouts with query timeouts: a SQL statement can run slowly due to scans or heavy processing without waiting on any lock. Pair with JDBC `Statement.setQueryTimeout(...)` or database statement timeouts when bounding execution time.

### Timeouts for Asynchronous Work

If a service writes a job to an outbox for a background worker, the test should not call `Thread.sleep(1000)` and assume the job finished. Use Awaitility:

```java
await()
    .atMost(Duration.ofSeconds(5))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        Job job = jobRepository.findById(jobId).orElseThrow();
        assertEquals(JobStatus.COMPLETED, job.getStatus());
    });
```

Polling still waits over a window, yet it checks the actual condition and exits immediately once satisfied. Enforce a finite deadline and ensure workers stop cleanly when the test ends. If the system offers reliable callbacks or event test hooks, direct signals are even better than polling.

## Transaction Boundaries in Concurrency Tests

A concurrency test normally needs at least three separate transaction phases:

1. **Setup:** create fixture data and commit so all workers can see it.
2. **Execution:** each worker runs an independent transaction on its own connection, contending on data per scenario.
3. **Assertion and cleanup:** read committed outcomes, then delete only the data created by this test.

Never let a test-method transaction accidentally wrap all three phases when workers execute on separate threads.

### Why Can `@Transactional` on a Test Cause Bugs?

Spring Test normally starts a transaction for the test method and rolls it back when the test ends. That transaction is bound to the test execution thread. A worker running in an `ExecutorService` runs on a different thread, so it uses a different connection and transaction.

This creates two problems:

- **Uncommitted fixtures:** the test inserts an account or job inside the main thread's transaction, then workers query on other connections. Workers cannot see uncommitted setup data.
- **Independent worker commits:** workers commit their own changes. When the test method ends, Spring rolls back the main thread's transaction without rolling back committed worker transactions. Leftover worker data breaks subsequent tests.

Therefore, concurrency integration tests should manage setup and cleanup transactions explicitly. Typically, omit `@Transactional` on the test method; use `TransactionTemplate` or explicit connections to commit fixtures and run each worker.

### Each Worker Needs Its Own Transaction and Connection

Example with Spring `TransactionTemplate` and `JdbcTemplate`:

```java
Callable<Void> worker = () -> transactionTemplate.execute(status -> {
    jdbcTemplate.update(
            "UPDATE inventory SET quantity = quantity - 1 " +
            "WHERE product_id = ? AND quantity > 0",
            productId);
    return null;
});
```

`TransactionTemplate` uses the configured transaction manager and begins a transaction bound to the calling thread. When two tasks run concurrently, each thread runs its own transaction. Ensure the connection pool holds enough connections for all concurrent workers plus any connections used by the test thread or auxiliary observers.

If a pool has only one connection while the test thread holds a connection waiting for workers, workers cannot borrow a connection and the test hangs. Timeouts detect the hang; properly sized pools and avoiding unnecessary connection holds prevent it.

### Setup Must Commit Before Workers Run

Create fixtures in a short transaction and commit before opening the start gate:

```java
UUID testRunId = UUID.randomUUID();

transactionTemplate.executeWithoutResult(status -> {
    jdbcTemplate.update(
            "INSERT INTO inventory_test_data(test_run_id, product_id, quantity) " +
            "VALUES (?, ?, ?)",
            testRunId.toString(),
            productId,
            10);
}); // Transaction commits when executeWithoutResult finishes.

// Only after this point submit and release the workers.
```

If fixtures have not committed, workers in other transactions will not see them. Never treat ORM `flush()` as proof data committed; flushing only sends SQL within the current transaction.

## Example: Testing Two Concurrent Updates with Atomic SQL

A clean way to test inventory updates is embedding the guard condition right inside `UPDATE` rather than reading and writing back from the application. Starting with quantity `10`, two workers each decrement by one:

```java
@Test
@Timeout(value = 10, unit = TimeUnit.SECONDS)
void twoConcurrentDecrementsShouldNotLoseAnUpdate() throws Exception {
    UUID testRunId = UUID.randomUUID();
    int productId = createCommittedInventory(testRunId, 10);
    ExecutorService executor = Executors.newFixedThreadPool(2);
    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);

    Callable<Integer> decrement = () -> {
        ready.countDown();
        await(start, Duration.ofSeconds(4));

        return transactionTemplate.execute(status ->
                jdbcTemplate.update(
                        "UPDATE inventory_test_data " +
                        "SET quantity = quantity - 1 " +
                        "WHERE test_run_id = ? " +
                        "AND product_id = ? " +
                        "AND quantity > 0",
                        testRunId.toString(),
                        productId));
    };

    try {
        Future<Integer> first = executor.submit(decrement);
        Future<Integer> second = executor.submit(decrement);

        assertTrue(ready.await(4, TimeUnit.SECONDS),
                "Workers did not become ready");
        start.countDown();

        assertEquals(1, first.get(4, TimeUnit.SECONDS));
        assertEquals(1, second.get(4, TimeUnit.SECONDS));
        assertEquals(8, readCommittedQuantity(testRunId, productId));
    } finally {
        start.countDown();
        executor.shutdownNow();
        boolean terminated = executor.awaitTermination(4, TimeUnit.SECONDS);
        if (terminated) {
            deleteTestData(testRunId);
        } else {
            throw new AssertionError(
                    "Workers did not terminate; defer cleanup to the test-data janitor");
        }
    }
}
```

Helpers `createCommittedInventory`, `readCommittedQuantity`, and `deleteTestData` must use explicit transactions. Each worker decrements `quantity = quantity - 1` directly inside the database. InnoDB or PostgreSQL coordinates write locks so both updates apply; final quantity is `8`.

This is a structural example for an integration test; adapt ID types, schemas, and transaction APIs to your project. If an assertion or `Future.get` throws, preserve the original exception while still opening gates, shutting down the executor, and cleaning up data.

## Testing Locking Reads with Controlled Ordering

When testing `SELECT ... FOR UPDATE`, make explicit which transaction holds the lock and when it releases. Example sequence:

```text
Test thread                     Worker A                 Worker B
-----------                     --------                 --------
Create fixture & COMMIT
                                BEGIN
                                SELECT ... FOR UPDATE
                                (holds lock)
Wait for A's lock signal
                                                        Begin transaction
                                                        SELECT ... FOR UPDATE
                                                        (waits for A's lock)
Allow A to proceed
                                UPDATE quantity - 1
                                COMMIT
                                                        Acquires lock
                                                        Reads current value
                                                        UPDATE quantity - 1
                                                        COMMIT
Read final result & cleanup
```

The test uses one latch for A to signal after acquiring the lock and another latch to pause A inside the transaction. Worker B starts its locking read while A still holds the lock. Once A commits, B proceeds. Set lock timeouts long enough for B to wait reliably in CI while remaining finite.

When verifying outcomes, check both final state and business invariants. For instance, starting from `2` with two workers decrementing by one, final quantity must be `0`; starting from `1`, only one worker may decrement successfully while the other gets insufficient stock.

If the goal is proving B genuinely blocked on the lock, observe lock state directly in the database (e.g., PostgreSQL `pg_stat_activity`/`pg_locks` or MySQL Performance Schema). A latch placed before the SQL statement only proves B is about to call the query, not that the server began waiting on a lock.

## Scoped Test Data Cleanup

Cleanup is part of concurrency test design. Test data must carry a unique identifier so each test deletes only what it created.

### Namespace Each Test Run

Generate `testRunId` via UUID and attach it to fixture rows or join tables:

```sql
CREATE TABLE inventory_test_data (
    test_run_id CHAR(36) NOT NULL,
    product_id  BIGINT NOT NULL,
    quantity    INTEGER NOT NULL,
    PRIMARY KEY (test_run_id, product_id)
);
```

In application schemas, use the test entity's primary ID or a dedicated `correlation_id` instead of creating special test tables. The goal is running cleanup queries scoped accurately to the current test run's ID.

Never hardcode shared IDs like `product_id = 1` or email `test@example.com` when tests can run in parallel or share a database. UUIDs or namespaced keys prevent collisions across workers, test classes, and CI jobs.

### Cleanup in `finally` After Workers Finish

Follow this cleanup order:

1. Prevent new work submission or open start gates so waiting workers can exit.
2. Wait for workers to finish within a finite deadline; cancel lingering tasks if needed.
3. Close or roll back open transactions and return connections to the pool.
4. Delete dependent rows in foreign-key order: child tables first, parent tables last.
5. Delete only rows matching the current test's `testRunId`.

Example:

```java
private void deleteTestData(UUID testRunId) {
    transactionTemplate.executeWithoutResult(status -> {
        jdbcTemplate.update(
                "DELETE FROM order_items WHERE test_run_id = ?",
                testRunId.toString());
        jdbcTemplate.update(
                "DELETE FROM orders WHERE test_run_id = ?",
                testRunId.toString());
        jdbcTemplate.update(
                "DELETE FROM inventory_test_data WHERE test_run_id = ?",
                testRunId.toString());
    });
}
```

Statements and deletion order must match your schema. If workers have not stopped yet, cleanup can race with workers and cause hard-to-reproduce errors. Wait for workers to terminate before deleting fixtures.

### Why Avoid TRUNCATE in Cleanup Transactions?

`TRUNCATE` has different semantics across databases. On MySQL, `TRUNCATE TABLE` is DDL and triggers an implicit commit; it does not behave like `DELETE` that rolls back with a transaction. On PostgreSQL, `TRUNCATE` is transactionally rollbackable yet acquires strong locks that affect concurrent tests. On shared databases, `TRUNCATE` easily wipes data belonging to parallel tests.

Prefer `DELETE ... WHERE test_run_id = ?` inside a cleanup transaction. When each test suite owns a dedicated database/container, tear down the whole schema or container when the suite finishes.

### Handling Cleanup on Crashes or Process Termination

`finally` runs during normal control flow, yet is not guaranteed to run if the JVM is killed or a CI runner loses power. For long-lived shared databases, run a periodic janitor job sweeping stale fixtures by `test_run_id`, creation timestamp, and environment tag. With Testcontainers, suite-scoped databases/containers are normally destroyed upon suite completion.

Never delete data matching broad prefixes like `test_%` when multiple jobs share a database. Scheduled cleanup must stay scoped to CI run namespaces and explicit environment bounds.

## Spring Test Transactions and Asynchronous Work

Spring's test-managed transaction starts before the test method and rolls back afterward. That is convenient for sequential repository tests, yet does not automatically span threads spawned by executors or message listeners.

### Avoid Letting Workers Read Uncommitted Fixtures

Error-prone example:

```java
@Test
@Transactional
void workerShouldProcessJob() throws Exception {
    Job job = jobRepository.save(new Job("READY"));

    workerExecutor.submit(() -> jobService.process(job.getId())).get();
}
```

If `jobRepository.save` only flushes inside the test's transaction without committing, the worker thread running in a separate transaction cannot see the job. The test fails even though production commits the job before signaling workers.

A sounder approach omits test-managed transactions in concurrency tests. Commit the job first, invoke the worker, and verify committed state:

```java
@Test
@Timeout(value = 10, unit = TimeUnit.SECONDS)
void workerProcessesCommittedJob() throws Exception {
    UUID testRunId = UUID.randomUUID();
    Long jobId = transactionTemplate.execute(status ->
            jobRepository.save(new Job(testRunId, "READY")).getId());

    try {
        Future<?> future = workerExecutor.submit(() -> jobService.process(jobId));
        future.get(5, TimeUnit.SECONDS);

        assertEquals("COMPLETED", readCommittedJobStatus(jobId));
    } finally {
        deleteJobsByTestRunId(testRunId);
    }
}
```

Here, the job-creation transaction finishes before submitting the worker. The worker reads committed data over its own connection. Cleanup deletes only jobs from this test run.

### Worker Commits Are Not Rolled Back with the Test Method

If a worker commits successfully, rolling back the main thread's test transaction cannot undo the worker's commit. Never rely on `@Transactional` automatic rollback to clean up worker-written data. Delete by `testRunId` in cleanup or use disposable per-test databases.

### Async Tests Should Await Business Conditions

When production uses a message broker or scheduler, tests must await the job's final state or a completion signal. Never wait only for the message-publishing thread to finish: the message may merely be published while the consumer has not finished processing.

For example, after publishing an event, use bounded polling to wait for the projection or job status update. Ensure the worker genuinely committed changes before assertions query from another connection.

## Run Tests Against the Real Database Engine

Concurrency semantics depend on engine and version. H2 works for basic repository tests, yet cannot substitute for MySQL InnoDB or PostgreSQL when testing:

- `SELECT ... FOR UPDATE`, `NOWAIT`, `SKIP LOCKED`, and lock scopes.
- Gap locks, next-key locks, and phantom behavior.
- Deadlock detection, lock wait timeouts, and post-error rollback scope.
- Default isolation levels and snapshot creation timing.
- Implicit commits of DDL and migration behavior.
- Upsert syntax, unique constraints, and foreign keys.

If production runs MySQL, run integration tests against the same major/minor version or declared compatible version via Testcontainers. If production runs PostgreSQL, use a PostgreSQL container. Never conclude a passing H2 test proves InnoDB behavior.

Example spinning up MySQL with Testcontainers:

```java
@Testcontainers
class InventoryConcurrencyIT {
    @Container
    static final MySQLContainer<?> mysql =
            new MySQLContainer<>("mysql:8.4")
                    .withDatabaseName("concurrency_test")
                    .withUsername("test")
                    .withPassword("test");

    // Configure DataSource using the JDBC URL, username, and password
    // supplied by the container; run migrations before tests.
}
```

Pin image tags to your chosen production version instead of `latest`. Run real migrations so test schemas, indexes, and constraints match the application environment.

## Controlling Parallel Test Execution

Running tests in parallel can expose genuine races, yet raises the risk of tests colliding when sharing fixtures.

Useful guidelines:

- Give every test a unique UUID or namespace for all potentially conflicting data.
- Never let all tests update one shared singleton row unless the test's goal is contention on that exact row.
- Never share a single account across tests with independent cleanup.
- Size the connection pool for all concurrent workers and coordination operations.
- Cap parallel concurrency test execution to avoid starving CI databases.
- When provisioning per-class or per-CI-worker schemas/databases, manage their lifecycle explicitly.
- Never disable parallel test execution globally just to hide shared-data bugs; identify and isolate resources first.

A single test requiring two transactions to contend on one row can intentionally share a `product_id` within that test. Just keep that ID scoped inside the test's namespace so no other test touches it.

## Testing Retries and Indeterminate Failures

In systems using HTTP or message queues, timeouts can occur after the target service already processed the request. Tests must simulate that exact scenario rather than only making the server fail from the start.

An HTTP stub can:

1. Receive a request and record the idempotency key.
2. Mark the operation processed in stub state.
3. Deliberately time out the client or drop the connection before sending the response.
4. When the client retries with the same key, return the saved result without incrementing the effect counter.

Tests should assert business effect counts via a counter or record in the stub, not merely the retry's HTTP status. When using WireMock or MockWebServer, configure explicit timeouts and fault scenarios; never rely on random delays.

For message queues, simulate a consumer committing database updates and stopping before ACK. The broker redelivers the message, and the consumer skips duplicate effects via an inbox/dedup record. Another test injects a failure prior to commit to verify both dedup marker and business updates roll back.

## Diagnosing Hung or Intermittently Failing Tests

When a concurrency test fails, logs must capture enough facts to reconstruct execution order:

- `testRunId`, test method, worker name, and thread ID.
- Transaction or connection IDs if exposed by driver/framework.
- Record IDs, before/after states, and affected row counts.
- Isolation level, timeout settings, and start/end timestamps per step.
- SQLState, vendor error codes, and deadlock/lock wait details.
- Original errors from every `Future`, not just the main thread's timeout.

Never log sensitive data or full payloads just for debugging. Log correlation IDs and the minimal fields needed to reconstruct interleavings.

If `Future.get` times out, collect worker and database state before cancelling tasks when the environment allows. `Future.cancel(true)` interrupts threads without guaranteeing the JDBC driver aborts a waiting SQL statement. Database lock timeouts, query timeouts, and controlled connection closing clean up resources far more reliably.

## Template for Structuring a Concurrency Integration Test

Structure tests cleanly with this layout:

```text
Arrange
  Generate unique testRunId.
  Create fixture in a separate transaction and COMMIT.
  Initialize executor, latches, and timeouts.

Act
  Submit workers using independent connections/transactions.
  Wait for all workers to become ready via bounded latch.
  Open start gate or force desired interleaving.
  Await each Future with a finite timeout.

Assert
  Read committed state using a fresh connection.
  Verify outcomes, affected row counts, and business invariants.

Finally
  Open all gates to release workers.
  Cancel remaining tasks and shut down executor.
  Await executor termination within timeout.
  Close resources and roll back open transactions.
  Delete data scoped by testRunId in foreign-key order.
```

You can encapsulate executor management and cleanup inside a JUnit extension or shared helper, provided the helper upholds every principle: bounded timeouts, unmasked root exceptions, and cleanup scoped strictly to the current test's data.

## Checklist Before Merging Concurrency Tests into CI

- [ ] Threads synchronize via latches/barriers or observable conditions, never arbitrary `Thread.sleep()`.
- [ ] Every `await`, `Future.get`, HTTP call, and state wait has a timeout.
- [ ] Subtask timeouts are shorter than overall test timeout to leave room for cleanup.
- [ ] Each worker uses an independent transaction/connection when testing database contention.
- [ ] Fixtures commit before workers need to read them.
- [ ] Tests do not rely on test-managed transaction rollback to undo worker commits.
- [ ] Test data is namespaced and cleaned up by explicit IDs.
- [ ] Workers terminate before fixture cleanup runs.
- [ ] Executors, latches, connections, and containers are closed in `finally` or lifecycle hooks.
- [ ] Tests run on the exact target database engine and version.
- [ ] Connection pool has enough capacity for the test's concurrency level.
- [ ] Assertions verify business invariants and committed data, not just that threads ran.
- [ ] Logs include correlation IDs, thread info, and error details for diagnosis.

## Practice Exercise

An integration test initializes an inventory row with `quantity = 1`, then submits two workers to order the same product concurrently. The test occasionally hangs in CI and occasionally leaves leftover data causing the next test to fail.

1. Why does `Thread.sleep(500)` after submitting both workers fail to guarantee both reached the inventory read?
2. Where can `CountDownLatch` or `CyclicBarrier` coordinate the two workers?
3. What timeouts are needed on the test method, latches, futures, and database locks?
4. Why must fixtures commit before workers start if each worker uses its own connection?
5. Why does `@Transactional` on the test method fail to automatically roll back worker-committed changes?
6. How should `testRunId` and cleanup be designed so two parallel tests never delete each other's data?
7. If the test must prove the second worker actually waited on `SELECT ... FOR UPDATE`, what should it observe beyond the thread having started?

A stable design creates fixtures in a committed transaction, uses two workers with independent transactions, synchronizes with latches at controlled points, sets finite timeouts on every wait, and reads outcomes once both transactions finish. Each run uses its own `testRunId`; cleanup waits for workers to stop before deleting dependent records in proper order. When proving a lock wait actually happened, inspect locks via the target database's metadata instead of relying on sleep or guessing from thread scheduling.
