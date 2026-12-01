# Using Multiple Real Connections Instead of Simulating Multiple Threads on One Transaction

Database concurrency testing must produce independent transactions accessing the database over overlapping time windows. Merely spawning multiple Java threads while having them share a single JDBC `Connection` does not simulate multiple independent transactions. The database sees a single session with a single transaction context; statements may get mixed inside the same transaction or serialized by the driver.

To test blocking, lost updates, optimistic locking, deadlocks, or isolation levels, use **multiple independent connections/sessions**, each owning its own transaction. Threads help create overlap, while independent sessions and transactions create real contention in the database.

A typical test setup:

```text
Test runner
   |
   +---- Worker A ---- Connection A ---- Transaction A ----+
   |                                                       |
   +---- Worker B ---- Connection B ---- Transaction B ----+--> Database
   |                                                       |
   +---- Worker C ---- Connection C ---- Transaction C ----+
```

Each worker borrows its own connection from `DataSource`, opens its own transaction, executes steps synchronized via a barrier/latch, and then commits or rolls back. The pool must allow enough concurrent connections; if the pool only has one connection, workers may queue before ever reaching the database and the test will fail to create the intended concurrency.

## 1. Threads Are Not Synonymous with Transactions

A thread is an execution unit in the application. A connection is a communication session with the database. A transaction is a unit of work managed by the database. These three concepts are related, not interchangeable.

| Execution Setup | What Does the Database See? | Suitable for Testing Two Competing Transactions? |
|---|---|---|
| Two threads sharing one `Connection` | One session/connection; operations may belong to the same transaction | No. Does not create two independent transactions. |
| One thread opening two connections sequentially, running one transaction at a time | Two distinct sessions, but not necessarily overlapping execution | Can check session state, but insufficient to reproduce true concurrency unless transactions stay open and scheduled together. |
| Two threads, each borrowing a connection and opening its own transaction | Two independent sessions and transactions that can run simultaneously | Yes. This is the standard approach for testing contention. |
| Two separate SQL clients, each holding its own transaction | Two independent sessions controlled by the tester | Yes. Very useful for manually observing blocking and locks. |
| Multiple threads calling a repository while joining the same transaction context | Still potentially a single transaction or an unsafe context | Cannot assume multiple transactions; must verify how the framework manages context. |

Incorrect example:

```java
Connection shared = dataSource.getConnection();
shared.setAutoCommit(false);

executor.submit(() -> updateAccount(shared, 10));
executor.submit(() -> updateAccount(shared, 20));
```

Both tasks share one connection. A JDBC `Connection` is generally not designed for multiple threads concurrently manipulating the same transaction state. One task may commit or roll back the other's work; statements can interleave unexpectedly. The driver might also serialize operations on the connection, preventing the test from creating the scenario the author thinks is being tested.

The right design is to share a thread-safe `DataSource` or connection pool, and let each task borrow and close its own connection:

```java
executor.submit(() -> {
    try (Connection connection = dataSource.getConnection()) {
        // This worker's own transaction.
    }
});
```

## 2. Verify Each Worker Actually Has a Separate Session

Do not infer session isolation from thread count alone. Query the session/connection ID from the database right after borrowing a connection.

| DBMS | Query to Inspect Session ID |
|---|---|
| PostgreSQL | `SELECT pg_backend_pid();` |
| MySQL | `SELECT CONNECTION_ID();` |
| SQL Server | `SELECT @@SPID;` |

PostgreSQL example:

```sql
SELECT pg_backend_pid();
```

If Worker A and Worker B hold connections concurrently, they must see two distinct backend PIDs. On MySQL, compare `CONNECTION_ID()`; on SQL Server, compare `@@SPID`.

A pool may reuse the same physical connection for sequential requests. That is normal. The test requirement is that while workers hold concurrent transactions, each worker holds a separately allocated connection and sees a different session ID.

Log the session ID along with the worker name, transaction ID if exposed by the engine, isolation level, start time, and active SQL statement. This helps distinguish "two threads in the application" from "two sessions genuinely waiting on each other inside the database".

## 3. Prepare the Test Environment Correctly

Before generating concurrency, ensure the environment can genuinely run multiple transactions at once.

### Ensure the Pool Has Enough Connections

If two workers need to hold transactions concurrently, the pool must allow at least two connections to be borrowed simultaneously. If four workers wait at a barrier after opening transactions, the pool needs at least four connections plus extra connections for the test runner/observer if needed.

For example, with pool size `1`:

```text
Worker A borrows the only connection and waits at barrier
Worker B waits to borrow a connection
Worker C waits to borrow a connection

Barrier waits for A, B, C to all become ready
But B and C cannot acquire connections to reach the barrier
=> Test hangs or times out before the database sees any concurrency.
```

This is a pool-layer failure, not a database deadlock. When investigating hung tests, inspect active/idle connection counts and threads waiting on the pool.

### Use the Right DBMS and Engine

Transaction behavior depends on the engine, version, isolation level, MVCC/row-versioning settings, indexes, and driver. H2 or a mock database may fail to reproduce locks, deadlocks, gap locks, or serialization failures of PostgreSQL, MySQL InnoDB, or SQL Server.

For concurrency integration tests, run against the same DBMS and version close to production. You can use Testcontainers to spin up a real database in CI, or a dedicated managed test database. If you use H2 for fast unit tests, do not treat those results as proof that production locking behavior is verified.

### Set the Isolation Level Explicitly

Do not rely on driver or database defaults. Each worker should explicitly set the isolation level under test or verify it is configured properly.

With JDBC:

```java
connection.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
connection.setAutoCommit(false);
```

Configuration order and whether changing isolation level on a connection with an active transaction is allowed depend on the driver/database. Configure it before the transaction's first SQL statement and check for errors if the engine does not support the requested level.

### Commit Fixtures Before Workers Start

Create initial data in a separate transaction and commit before workers execute. If test setup holds uncommitted data inside the test thread's transaction, worker connections may not see the fixture.

For shared test environments, use per-test keys or unique IDs so parallel tests do not overwrite each other's fixtures.

## 4. Coordinate Concurrency with Barriers and Latches

A concurrency test must control when workers cross critical points. Never use `Thread.sleep(100)` to assume another worker finished reading or acquired a lock.

Useful Java synchronization primitives:

- `CountDownLatch`: one or more workers signal they reached a point; a coordinator thread waits for the required signals.
- `CyclicBarrier`: a group of workers wait for each other at the same point before proceeding together.
- `Phaser`: coordinates multi-phase execution across multiple workers when a test has several stages.
- `Semaphore`: limits how many workers enter a test section.
- `Future.get(timeout, unit)`: waits for results with a time bound and detects non-terminating tasks.

Place barriers at the business boundary you want to test. For example, to reproduce a lost update, both transactions must read the old value before either writes. Placing a barrier after `SELECT` ensures both observe the data before either executes `UPDATE`.

Conversely, when testing `SELECT ... FOR UPDATE`, the second worker will block right inside the SELECT statement. Do not place a barrier requiring both workers to pass the locking read; the second worker cannot reach the barrier until the first releases the lock. Instead, use a latch so worker A signals after acquiring the lock, then let B request the lock and observe its waiting state.

## 5. Two-Connection Experiment: Reproducing a Lost Update

Assume a test table:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    balance DECIMAL(12, 2) NOT NULL
);

INSERT INTO accounts (id, balance)
VALUES (1, 100.00);
```

Two transactions both read `balance = 100`. Worker A adds `10`; Worker B subtracts `20`. If both compute absolute values in the application and write them back, one update can overwrite the other.

Desired schedule:

```text
Worker A / Connection A             Worker B / Connection B
-----------------------             -----------------------
BEGIN                               BEGIN
SELECT balance -> 100               SELECT balance -> 100
          \                         /
           \---- barrier ----------/
UPDATE balance = 110                UPDATE balance = 80
COMMIT                              COMMIT
```

Because both reads occur before both writes, the final value is typically `110` or `80` depending on which transaction writes last; the correct value if both operations applied is `90`. This test demonstrates why multiple threads sharing one connection cannot reproduce two independent transactions.

### Illustrative Java Integration Test

The code below shows a JDBC test skeleton. Each task borrows its own connection and runs its own transaction:

```java
ExecutorService workers = Executors.newFixedThreadPool(2);
CyclicBarrier bothRead = new CyclicBarrier(2);

Callable<Void> addTen = () -> {
    updateFromSnapshot(dataSource, bothRead, new BigDecimal("10.00"));
    return null;
};

Callable<Void> subtractTwenty = () -> {
    updateFromSnapshot(dataSource, bothRead, new BigDecimal("-20.00"));
    return null;
};

try {
    Future<Void> a = workers.submit(addTen);
    Future<Void> b = workers.submit(subtractTwenty);

    a.get(10, TimeUnit.SECONDS);
    b.get(10, TimeUnit.SECONDS);
} finally {
    workers.shutdownNow();
}
```

Worker function:

```java
static void updateFromSnapshot(
        DataSource dataSource,
        CyclicBarrier bothRead,
        BigDecimal delta) throws Exception {

    try (Connection connection = dataSource.getConnection()) {
        connection.setTransactionIsolation(
            Connection.TRANSACTION_READ_COMMITTED);
        connection.setAutoCommit(false);

        try {
            BigDecimal observed;
            try (PreparedStatement select = connection.prepareStatement(
                    "SELECT balance FROM accounts WHERE id = 1")) {
                try (ResultSet rs = select.executeQuery()) {
                    if (!rs.next()) {
                        throw new IllegalStateException("Missing test account");
                    }
                    observed = rs.getBigDecimal(1);
                }
            }

            // Both transactions must finish reading before either writes.
            bothRead.await(5, TimeUnit.SECONDS);

            BigDecimal newBalance = observed.add(delta);
            try (PreparedStatement update = connection.prepareStatement(
                    "UPDATE accounts SET balance = ? WHERE id = 1")) {
                update.setBigDecimal(1, newBalance);
                if (update.executeUpdate() != 1) {
                    throw new IllegalStateException("Account was not updated");
                }
            }

            connection.commit();
        } catch (Exception ex) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                ex.addSuppressed(rollbackError);
            }
            throw ex;
        }
    }
}
```

This illustrates a database supporting `READ COMMITTED` with standard row-update behavior. Add imports, fixture setup/cleanup, and pool configuration in real tests. If one worker fails before the barrier, the barrier timeout ensures the other task does not hang forever; the test must fail rather than ignoring that worker.

After both finish, read the balance using a new connection. If the result is `110` or `80`, the test successfully reproduced a lost update under a controlled schedule. Do not assert a specific winner because the execution order of the two UPDATEs after the barrier is not fixed.

## 6. Comparison with Atomic Updates Across Multiple Connections

Instead of reading a value into the application and writing an absolute value, express the intent as a relative update:

```sql
UPDATE accounts
SET balance = balance + :delta
WHERE id = 1;
```

Two transactions execute with `delta = +10` and `delta = -20`. The database serializes write updates on the same row and applies each addition/subtraction to the latest committed value. The final result is `90.00` if both commit.

A comparison test should run the same synchronized schedule but replace the update statement with:

```java
try (PreparedStatement update = connection.prepareStatement(
        "UPDATE accounts SET balance = balance + ? WHERE id = 1")) {
    update.setBigDecimal(1, delta);
    update.executeUpdate();
}
```

The expected result is that both operations apply regardless of which worker writes first. If business rules forbid a negative balance, add an atomic guard condition:

```sql
UPDATE accounts
SET balance = balance - :amount
WHERE id = :id
  AND balance >= :amount;
```

Check the row count to determine whether the deduction succeeded. An atomic statement may still wait for a lock; the difference is that the calculation uses the current value inside the database instead of a stale value precomputed in the application.

## 7. Optimistic Locking Experiment with Two Independent Transactions

Prepare a versioned table:

```sql
CREATE TABLE documents (
    id BIGINT PRIMARY KEY,
    content VARCHAR(200) NOT NULL,
    version BIGINT NOT NULL
);

INSERT INTO documents (id, content, version)
VALUES (1, 'original', 1);
```

Both workers read `version = 1`, then synchronize at a barrier. Each updates with the version predicate:

```sql
UPDATE documents
SET content = :newContent,
    version = version + 1
WHERE id = 1
  AND version = 1;
```

Expected results:

- One worker updates exactly one row and commits.
- The other worker updates `0` rows because `version` is no longer `1`.
- Final version is `2`, not `3`.
- The winning worker's content is preserved.

This test properly confirms that optimistic locking is actually enforced at the database. If both workers shared one connection/transaction, version checks could execute sequentially in one context and fail to reproduce two clients reading the old version concurrently.

## 8. Blocking Experiment with SELECT FOR UPDATE

To test pessimistic locking, you do not want both workers passing the locking read together. The goal is to prove transaction B must wait while A holds the lock.

Test schedule:

```text
Worker A / Connection A             Worker B / Connection B
-----------------------             -----------------------
BEGIN                               (not started yet)
SELECT ... FOR UPDATE
lock acquired, signal latch
                                    BEGIN
                                    UPDATE same row
                                    -> waits on A's lock
Test observes B waiting
COMMIT
                                    B proceeds and commits
```

Coordination pattern:

1. Worker A opens a transaction, runs `SELECT ... FOR UPDATE`, and signals `lockAcquired` once the statement returns.
2. Test runner waits on that latch with a timeout.
3. Test runner starts worker B on its own connection; B runs `UPDATE` on the same row.
4. Test runner verifies B has not finished and the database reports B is waiting on A's resource.
5. Test runner instructs A to commit or roll back.
6. Verify B proceeds within a bounded time.

Do not rely solely on `Future.isDone() == false` to conclude B is waiting on a lock. B could be waiting on the connection pool, thread scheduler, or another barrier. Cross-check session IDs, wait events, or lock metadata in the database.

When testing blocking with timeouts, ensure the test runner always releases A in a `finally` block. If an assertion fails while A still holds the transaction, subsequent tests may get blocked and leak connections.

## 9. Deadlock Experiment with Two Connections

A deadlock requires a wait cycle. A controllable schedule can use two rows A and B:

```text
Worker A / Connection A             Worker B / Connection B
-----------------------             -----------------------
BEGIN                               BEGIN
lock row A                          lock row B
signal firstLockA                   signal firstLockB
wait until both hold first lock     wait until both hold first lock
request lock row B                  request lock row A
               \                   /
                \---- cycle ------/
```

Both transactions hold their first lock and then both request the second lock. The database detects the deadlock and rolls back a victim. The victim worker must receive an error; the surviving worker can proceed once locks are released.

When writing this test, place the barrier after each worker acquires its first lock. After the barrier, both request the second lock. Never place the barrier after requesting the second lock because one worker may already be blocked and never reach the barrier.

The deadlock victim is not guaranteed to always be Worker A or Worker B. Do not hardcode an assertion on victim identity unless the engine guarantees a deterministic selection contract. Assert that one transaction fails due to deadlock, the other completes, and final data preserves invariants.

## 10. Manual Testing with Two SQL Clients

For learning or investigating a specific scenario, two separate SQL clients are often easier to observe than test code.

### Snapshot Read Exercise

**Session A:**

```sql
BEGIN;
UPDATE accounts SET balance = 900 WHERE id = 1;
-- Pause here, do not commit yet.
```

**Session B:**

```sql
BEGIN;
SELECT balance FROM accounts WHERE id = 1;
```

Note whether B returns the old version, blocks, or errors. Then commit or roll back A and observe B again under the active isolation level.

### Locking Read Exercise

Reset data, then run:

**Session A:**

```sql
BEGIN;
SELECT balance FROM accounts WHERE id = 1 FOR UPDATE;
-- Keep transaction open.
```

**Session B:**

```sql
BEGIN;
UPDATE accounts SET balance = balance - 10 WHERE id = 1;
-- Observe whether it waits.
```

Switch back to A and commit. B will proceed if the engine supports the syntax and locking as expected.

The statements above use PostgreSQL/MySQL-style syntax; SQL Server uses locking hints like `UPDLOCK` instead of `FOR UPDATE`. Always use syntax and semantics matching the DBMS under test.

## 11. Spring Tests: Each Worker Needs Its Own Transaction Context

In imperative Spring, transactions are typically bound to the current thread via the transaction manager and proxies. If two workers run on two threads and call a `@Transactional` service through its proxy, each worker gets its own transaction.

Example structure:

```java
@Service
public class AccountWorker {
    private final AccountRepository repository;

    public AccountWorker(AccountRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public BigDecimal readBalance(long accountId) {
        return repository.findBalance(accountId);
    }
}
```

In an integration test, call the `AccountWorker` bean from each executor task. Every call must pass through the Spring proxy so transaction advice applies.

Key precautions:

- Do not call a `@Transactional` method via self-invocation and assume the proxy created a transaction.
- Do not pass a JDBC `Connection` or `EntityManager` from the test thread to another worker.
- Do not assume the test thread's transaction automatically propagates into an `ExecutorService`.
- If the test method itself is `@Transactional`, uncommitted fixture data may be invisible to worker connections.
- If workers commit real transactions, automatic rollback of the test method will not undo those independent commits; explicit cleanup is required.
- If a worker waits at a barrier while holding a transaction open, do so only in controlled tests with short timeouts; never use that pattern in production flows.

A safe structure is to create and commit fixtures upfront, run workers with independent transactions, wait for all `Future`s, and then use a separate cleanup transaction to delete test data.

### Do Not Wrap the Entire Test in One Transaction When Multiple Sessions Are Needed

A `@Transactional` test on the main thread can mislead authors into thinking all operations belong to one transaction. Worker threads do not automatically join that transaction. This causes two kinds of bugs:

1. Workers cannot see uncommitted fixture data created by the test thread.
2. Workers commit their own data while the test framework only rolls back the main thread's transaction, leaving test data behind in the database.

For concurrency tests, explicitly manage fixtures and cleanup instead of relying on automatic rollback of an enclosing test transaction.

## 12. Avoiding False Positives Caused by Connection Pools

A test can "pass" without generating any real concurrency if the pool only grants one connection or if connections are returned before the transaction ends.

Situations to avoid:

- Pool maximum size is `1` while the test requires two concurrent transactions.
- Each worker closes its connection right after `SELECT`, then opens a new connection for `UPDATE`; the transaction boundary is split.
- A repository acquires a separate connection instead of participating in the active transaction's connection.
- The main thread holds a connection while workers wait on the pool.
- The test uses a mock DataSource or fake repository, so no real database sessions exist.
- Two threads invoke the same connection and the driver serializes statements.

To detect these issues, log the connection/session ID inside the transaction. You can add an assertion that both workers held two distinct connections simultaneously before passing the barrier. Monitor pool metrics to confirm `active` rises to at least the number of concurrent workers and `pending` does not grow due to an undersized pool.

If the test uses an observer connection to read lock metadata, account for that connection in the pool size. The observer must never share a blocked connection to query its own wait state.

## 13. Timeouts and Cleanup in Concurrency Tests

Concurrency tests can hang if a barrier lacks participants, a worker blocks indefinitely, or a transaction never finishes. Every wait step must have a timeout.

Useful bounds:

- Timeout waiting on barriers/latches.
- Timeout acquiring a connection from the pool.
- Lock timeout or statement timeout in the test database.
- Timeout on `Future.get`.
- Overall timeout for the entire test.

When a timeout or assertion failure occurs:

1. Cancel tasks if possible.
2. Roll back any open transactions in each worker.
3. Close statements/result sets/connections in `finally` or try-with-resources.
4. Reset barriers if using a `CyclicBarrier` that may become broken.
5. Collect session IDs, SQL, lock waits, and pool metrics before teardown if possible.
6. Clean up fixtures after all workers finish or are confirmed stopped.

Do not simply call `shutdownNow()` and assume database transactions rolled back immediately. Not all JDBC drivers handle interrupts identically. Configure driver-appropriate query/statement timeouts, connection closing, and transaction cleanup.

## 14. Verifying the Database Actually Sees Two Transactions

In addition to application logs, use database tools to inspect sessions and locks.

| DBMS | Useful Diagnostics |
|---|---|
| PostgreSQL | `pg_stat_activity`, `pg_locks`, `pg_blocking_pids(pid)`, `wait_event_type`, backend PID. |
| MySQL InnoDB | `performance_schema.threads`, `data_locks`, `data_lock_waits`, `SHOW ENGINE INNODB STATUS`, `CONNECTION_ID()`. |
| SQL Server | `sys.dm_exec_sessions`, `sys.dm_exec_requests`, `sys.dm_tran_locks`, `blocking_session_id`, `@@SPID`, Extended Events deadlock graph. |

PostgreSQL example:

```sql
SELECT pid,
       state,
       wait_event_type,
       wait_event,
       pg_blocking_pids(pid) AS blocking_pids,
       xact_start,
       query
FROM pg_stat_activity
WHERE datname = current_database();
```

During the test, you should see two different PIDs. If testing blocking, one PID may show active state with `wait_event_type = 'Lock'`, and `pg_blocking_pids` identifies the lock-holding PID.

Do not assume every wait event is a lock. A worker may wait on I/O, CPU, the connection pool, or the network. Combine database diagnostics with thread dumps, pool metrics, and application traces to pinpoint the layer causing the wait.

## 15. Choosing Synchronization Primitives by Scenario

| Test Goal | Suitable Sync Point | Notes |
|---|---|---|
| Two transactions reading the same version before writing | `CyclicBarrier` after SELECT | Ensures both read the same stale state. |
| Testing one transaction holding a lock while another blocks | `CountDownLatch` after A acquires lock | Do not wait for B to pass the blocking statement. |
| Creating a two-row deadlock | Barrier after each worker acquires its first lock | After the barrier, each requests the other lock. |
| Running N workers claiming N jobs | `CountDownLatch` or `Phaser` before claim | Pool must have enough connections; verify each job is claimed once. |
| Testing pool limits | Semaphore/latch and pool metrics | Distinguish pool waits from database lock waits. |
| Testing timeouts | Future timeout and DB lock/query timeout | Ensure transaction cleanup upon expiration. |

Barriers/latches only coordinate threads inside the test process. They do not prove the database granted a lock or started executing a statement. When database-side conditions must be verified, combine wait metadata, session state, or a signal written by the transaction itself.

## 16. Essential Tests in a Concurrency Suite

A practical test suite should verify diverse scenarios using real connections:

### Lost Update

Two transactions read the same value and write absolute values. Confirm the test reproduces the lost update; then test fixes such as atomic updates or optimistic versioning.

### Optimistic Locking

Two transactions read the same version. After the barrier, both update with `WHERE version = expected`. Confirm only one update succeeds and the other receives a conflict.

### Pessimistic Blocking

Transaction A acquires `FOR UPDATE` or an equivalent locking hint. Transaction B updates the same row. Confirm B waits until A commits/rolls back or hits the configured timeout.

### Deadlock

Two transactions lock two rows in opposite orders. Confirm the database selects a victim, the surviving transaction completes, the application handles the error, and final data preserves invariants.

### Unique Constraint Race

Two connections insert the same unique key simultaneously. Confirm only one insert commits and the other handles the duplicate according to business rules.

### Write Skew or Cross-Row Invariants

Two transactions read the same dataset and write different rows. Confirm constraints, guard locks, or Serializable isolation prevent states violating business rules.

### Pool Saturation

Hold multiple connections in controlled transactions and verify acquisition timeout/queuing behavior. The test must release every connection even if an assertion fails.

Each test should verify SQL outcomes, final data state, and observed errors. Merely asserting an exception was thrown without inspecting final data is insufficient.

## 17. Common Mistakes When Simulating Concurrency

- **Multiple threads sharing one connection:** does not create independent transactions and can mix statements across transactions.
- **One pool connection shared across multiple workers:** other workers cannot reach the database; barriers hang before concurrency begins.
- **Spawning multiple threads with no overlap:** transactions may run sequentially, so race conditions never manifest.
- **Using `sleep` to guess ordering:** outcomes depend on the scheduler and test machine, creating flaky tests.
- **Placing a barrier after a locking read that may block:** the second worker never reaches the barrier.
- **Omitting timeouts:** a deadlock or missing barrier participant can hang CI forever.
- **Testing on H2 and extrapolating to the production engine:** locking and MVCC semantics differ.
- **Leaving fixtures uncommitted in the test transaction:** worker connections cannot see setup data.
- **Assuming test-thread rollback erases worker commits:** independently committed worker transactions are not rolled back with the test transaction.
- **Not logging session IDs:** makes it hard to prove how many database sessions actually participated.
- **Checking only thread state:** a thread in WAITING may be waiting on the pool or a latch, not necessarily a database lock.
- **Skipping cleanup after timeouts:** lingering open connections/transactions can break subsequent tests.

## 18. Process for Designing a Reliable Concurrency Test

Before writing a test, clarify:

1. Which anomaly or behavior is being reproduced: lost update, blocking, deadlock, version conflict, phantom, or write skew?
2. How many independent transactions are needed and which rows, indexes, or predicates do they touch?
3. Where does each worker borrow its connection and does it hold that connection until the transaction ends?
4. Does the pool have enough connections for all workers and observers?
5. Are isolation level and autocommit explicitly set and verified?
6. Where are barriers/latches placed to enforce the desired schedule?
7. Are timeouts configured on every wait, query, and future?
8. How will you verify distinct session IDs and real blocking/lock conflicts in the database?
9. Is correctness defined via row count, exception, final state, or invariant?
10. Are transactions committed/rolled back and connections returned to the pool on all branches?
11. Are fixtures committed before workers start and cleaned up after all workers finish?
12. Does the test run on the exact database engine/version used by the application?

A good concurrency test reliably repeats critical schedules, proves the database received independent transactions, and verifies final state. It does not merely prove multiple threads were spawned.

## 19. Conclusion

Database concurrency testing requires multiple independent sessions and transactions. Each worker should borrow its own connection from a `DataSource`/pool, open its own transaction, follow a controlled synchronization schedule, and finish its transaction before returning the connection. Sharing one JDBC connection across multiple threads only creates application-level contention around a single session; it does not simulate two independent database clients.

Use barriers/latches to make transactions meet at the exact point under test, such as right after reading the same version or after one transaction acquires a lock. Use timeouts to prevent hangs, verify database session IDs and wait metadata, size pools sufficiently, commit fixtures upfront, and clean up all transactions/connections afterward. Run against the real system's engine and isolation level so results remain meaningful. Only when these conditions are met can tests provide trustworthy evidence regarding lost updates, optimistic/pessimistic locking, deadlocks, and concurrency anomalies.
