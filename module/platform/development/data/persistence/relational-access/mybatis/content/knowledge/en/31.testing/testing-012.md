# Testing Concurrency with Controlled Execution Schedules

Concurrency bugs usually depend on the exact ordering of reads, writes, locks, and commits across multiple transactions. Spawning two threads with `Thread.sleep()` can trigger a bug on one machine and vanish on CI. The test then depends more on environment speed than on the contract under verification.

Testing with a controlled execution schedule uses synchronization points to enforce a meaningful ordering: both transactions read the same version, transaction A commits, and only then does transaction B attempt to write from stale data. Each worker must use its own `SqlSession` and connection, while final assertions read committed state from an independent boundary.

## 1. Synchronize on events, never guess with time

A schedule under test can be expressed as:

```text
A: read quantity=10, version=0 ──┐
                                 ├── both have read
B: read quantity=10, version=0 ──┘

A: update with version=0
A: commit
        |
        v
B: update using stale version=0
B: receives conflict outcome per contract
```

Never replace the event "A committed" with "wait 100 ms". After 100 ms, A might still be waiting for a connection or not have sent SQL yet.

Commonly used primitives:

| Tool | Suitable role |
|---|---|
| `CountDownLatch` | Signal that one or more events occurred |
| `CyclicBarrier` | Meet multiple workers at a phase boundary |
| `Phaser` | Coordinate more complex multi-phase schedules |
| `Future` | Capture results and propagate worker errors to main test |
| Database state inspection | Verify genuine lock/wait state when locking is the goal |

Every wait must have a timeout and a message describing which event failed to arrive.

## 2. One worker equals one transaction and one dedicated session

`SqlSession` is not thread-safe for sharing across threads. Never open one session on the main test thread and pass it to both workers.

```text
Worker A -> SqlSession A -> Connection A -> Transaction A
Worker B -> SqlSession B -> Connection B -> Transaction B
```

Both sessions can come from the same `SqlSessionFactory`; the factory is shared configuration. Mappers obtained from each session follow that session's lifecycle.

With mappers injected by MyBatis-Spring, establish proper transaction boundaries inside each worker. A transaction opened on the main test thread does not automatically propagate to tasks submitted to other threads.

Also ensure the connection pool has enough capacity for overlapping transactions. If A holds a connection while waiting for B to read, yet the pool size is 1, the test deadlocks on pool exhaustion before testing any business behavior.

## 3. State isolation level and expected outcomes explicitly

The same schedule can yield different outcomes depending on database and isolation level:

- A version mismatch update may return row count 0 in one setup.
- Another isolation level may abort the transaction with a serialization error.
- `NOWAIT` or lock timeout settings may raise a lock error instead of waiting.

Therefore, tests must state the database, driver, and isolation combination. Never write one generic assertion across all environments and treat every difference as a MyBatis bug.

The primary example here uses PostgreSQL with `READ_COMMITTED` and explicit optimistic locking. Both workers read version 0, A commits first, and B then updates matching version 0 and expects zero matched rows.

## 4. Illustrative schema and mapper

```sql
CREATE TABLE stock_item (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    version INTEGER NOT NULL DEFAULT 0
);
```

Fixture creates one test record:

```text
id=1001, tenant_id=10, quantity=10, version=0
```

The fixture must commit and return its setup connection before workers start. If the data still sits in the main test's open transaction, workers may not see it or may block on fixture locks.

`StockRow` has properties `long id`, `long tenantId`, `int quantity`, `int version` with corresponding getters/setters.

```java
public interface StockMapper {
    StockRow findById(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );

    int updateQuantity(
        @Param("tenantId") long tenantId,
        @Param("id") long id,
        @Param("quantity") int quantity,
        @Param("expectedVersion") int expectedVersion
    );
}
```

`@Param` is MyBatis's annotation. XML in the matching mapper namespace:

```xml
<resultMap id="stockMap" type="com.example.stock.persistence.StockRow">
    <id column="id" property="id"/>
    <result column="tenant_id" property="tenantId"/>
    <result column="quantity" property="quantity"/>
    <result column="version" property="version"/>
</resultMap>

<select id="findById" resultMap="stockMap" timeout="5">
    SELECT id, tenant_id, quantity, version
    FROM stock_item
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
</select>

<update id="updateQuantity" timeout="5">
    UPDATE stock_item
    SET quantity = #{quantity},
        version = version + 1
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
      AND version = #{expectedVersion}
</update>
```

Statement timeout is a supporting safeguard, not a substitute for connection-acquisition timeouts, event-wait timeouts, or overall test timeouts. Exact behavior still depends on driver/database.

## 5. Bounded event-wait helper

```java
static void awaitEvent(CountDownLatch latch, String event)
        throws InterruptedException {
    if (!latch.await(10, TimeUnit.SECONDS)) {
        throw new AssertionError("Timed out waiting for " + event);
    }
}
```

Concurrency classes belong to `java.util.concurrent`. The 10-second budget is illustrative; tune it to the environment and capture enough diagnostics on timeout.

Timeouts must never count as valid business outcomes. If B never reaches the read point, the test must fail naming the missing event rather than proceeding as if B had read.

## 6. Worker A: read, wait for B, update, and commit

```java
static int runFirstUpdate(
        SqlSessionFactory factory,
        CountDownLatch bothRead,
        CountDownLatch firstCommitted) throws Exception {

    try (SqlSession session = factory.openSession(
            TransactionIsolationLevel.READ_COMMITTED)) {
        try {
            StockMapper mapper = session.getMapper(StockMapper.class);
            StockRow snapshot = mapper.findById(10L, 1001L);

            assertNotNull(snapshot);
            assertEquals(10, snapshot.getQuantity());
            assertEquals(0, snapshot.getVersion());

            bothRead.countDown();
            awaitEvent(bothRead, "both transactions to read version 0");

            int affected = mapper.updateQuantity(
                10L,
                1001L,
                snapshot.getQuantity() - 1,
                snapshot.getVersion()
            );

            assertEquals(1, affected);
            session.commit();
            firstCommitted.countDown();
            return affected;
        } finally {
            session.rollback(true);
        }
    }
}
```

`SqlSessionFactory`, `SqlSession`, and `TransactionIsolationLevel` are in `org.apache.ibatis.session`; assertions use JUnit 5.

`firstCommitted` fires only after commit succeeds. If A errors beforehand, B must not assume data persisted. Timeouts and `Future` propagate failures back to the main test.

The `rollback` in `finally` cleans up uncommitted state; it does not undo a commit that already succeeded.

## 7. Worker B: hold stale snapshot and attempt write after A commits

```java
static int runSecondUpdate(
        SqlSessionFactory factory,
        CountDownLatch bothRead,
        CountDownLatch firstCommitted) throws Exception {

    try (SqlSession session = factory.openSession(
            TransactionIsolationLevel.READ_COMMITTED)) {
        try {
            StockMapper mapper = session.getMapper(StockMapper.class);
            StockRow snapshot = mapper.findById(10L, 1001L);

            assertNotNull(snapshot);
            assertEquals(10, snapshot.getQuantity());
            assertEquals(0, snapshot.getVersion());

            bothRead.countDown();
            awaitEvent(bothRead, "both transactions to read version 0");
            awaitEvent(firstCommitted, "first transaction to commit");

            int affected = mapper.updateQuantity(
                10L,
                1001L,
                snapshot.getQuantity() - 1,
                snapshot.getVersion()
            );

            assertEquals(0, affected);
            return affected;
        } finally {
            session.rollback(true);
        }
    }
}
```

B uses the snapshot it originally read rather than re-reading before updating. That ensures the test genuinely exercises a stale-version decision.

This schedule makes two transactions read before either writes, then orders the writes. It does not aim to prove a SQL statement is blocked on a row lock; testing lock waits requires additional observation.

## 8. Main test must collect results from both workers

```java
@Test
void staleVersionMustNotOverwriteCommittedChange() throws Exception {
    CountDownLatch bothRead = new CountDownLatch(2);
    CountDownLatch firstCommitted = new CountDownLatch(1);

    ExecutorService workers = Executors.newFixedThreadPool(2);
    Future<Integer> first = null;
    Future<Integer> second = null;

    try {
        first = workers.submit(() -> runFirstUpdate(
            factory,
            bothRead,
            firstCommitted
        ));
        second = workers.submit(() -> runSecondUpdate(
            factory,
            bothRead,
            firstCommitted
        ));

        assertEquals(1, first.get(20, TimeUnit.SECONDS).intValue());
        assertEquals(0, second.get(20, TimeUnit.SECONDS).intValue());

        assertFinalStock(factory, 9, 1);
    } finally {
        if (first != null) {
            first.cancel(true);
        }
        if (second != null) {
            second.cancel(true);
        }
        workers.shutdownNow();
        if (!workers.awaitTermination(5, TimeUnit.SECONDS)) {
            throw new AssertionError("workers did not terminate");
        }
    }
}
```

`factory` is created by the fixture on an isolated database with mappers loaded. Initial seeding happens before the test per the schedule above.

`Future.get()` is essential: assertions or exceptions inside workers must fail the main test. Submitting tasks and checking an untouched variable can silently miss worker errors.

Interruption via `cancel(true)` does not guarantee every driver aborts JDBC calls immediately. Configure timeouts at the relevant layers and close resources properly rather than relying solely on `cancel(true)`.

## 9. Read final state in a fresh session

```java
static void assertFinalStock(
        SqlSessionFactory factory,
        int quantity,
        int version) {

    try (SqlSession session = factory.openSession(
            TransactionIsolationLevel.READ_COMMITTED)) {
        try {
            StockMapper mapper = session.getMapper(StockMapper.class);
            StockRow stored = mapper.findById(10L, 1001L);

            assertNotNull(stored);
            assertEquals(quantity, stored.getQuantity());
            assertEquals(version, stored.getVersion());
        } finally {
            session.rollback(true);
        }
    }
}
```

The verification session is not either worker's session. This prevents reading a stale object from local cache to infer committed state.

If the mapper enables second-level caching, the fixture must control it or use an independent JDBC read matching the goal. Never let caching accidentally decide a concurrency test outcome.

Expected state here is quantity 9, version 1: A succeeded, and B's stale update was rejected. If business rules want both decrement requests to succeed, a retry policy or a different update strategy is required.

## 10. Retries must re-read in an appropriate transaction

After B hits a conflict, a proper retry does not merely resend quantity 9 and version 0. It must inspect current state and recompute the decision:

```text
New transaction
    read quantity=9, version=1
    verify stock sufficiency rule
    update quantity=8 with expectedVersion=1
    commit
```

A retry test can then verify final state quantity 8, version 2.

Prefer a fresh transaction/session for the retry in this case. Reusing the same session without managing transaction and cache state can make a select keep returning previously read data.

Never retry infinitely. Cap attempts, classify retryable errors, and make sure business actions do not create unintended duplicate effects. A validation or permission error does not become transient just because it happened in a concurrent flow.

## 11. Contrast with lost updates

If you omit the version predicate and write absolute values derived from snapshots:

```sql
UPDATE stock_item
SET quantity = ?
WHERE tenant_id = ? AND id = ?
```

both A and B can read 10 and both write 9. Both think they decremented by one, yet final state drops only once.

The controlled schedule reproduces this cleanly:

```text
Both read 10
A writes 9 and commits
B writes 9 and commits
Final result 9
```

Another design performs a relative update with the quantity check inline in SQL:

```sql
UPDATE stock_item
SET quantity = quantity - ?,
    version = version + 1
WHERE tenant_id = ?
  AND id = ?
  AND quantity >= ?
```

That is a different contract from snapshot-based optimistic locking. Test row counts, decrement amounts, insufficient-stock cases, and actual isolation levels. Never swap the SQL while keeping all assertions from the old strategy unchanged.

## 12. Pessimistic lock tests must prove the wait state

With `SELECT ... FOR UPDATE`, a test schedule can look like:

```text
A: locks the row
A: signals lock acquired
B: sends statement needing lock on same row
Observer: confirms B is waiting on A in the database
A: commits to release lock
B: completes per contract
```

A latch saying "B entered the mapper call" does not prove SQL reached the database and blocked. Likewise, `future.isDone() == false` only means the worker has not finished—it might be waiting on the pool or not scheduled yet.

On PostgreSQL, inspect sessions and blocking relationships via views/functions like `pg_stat_activity`, `pg_locks`, and `pg_blocking_pids`. Correlate the exact backend PIDs of connections A and B, with appropriate monitoring permissions.

Example query checking blocking relationships:

```sql
SELECT pg_blocking_pids(?)
```

The parameter is the PID of the session under inspection. Tests should confirm the expected blocker rather than merely seeing any session in a waiting state.

If the observer uses another connection while A and B both hold connections, the pool or observing datasource must support it. That scenario can need three simultaneous connections, unlike optimistic locking which needed only two workers.

## 13. Conditional polling differs from guesswork sleeps

Some states are observable only inside the database, requiring waiting until the condition appears. Poll with a deadline:

```text
Loop until deadline:
    read B's blocking state
    if B is blocked by A: proceed to next phase
    if B already errored or completed unexpectedly: fail fast
    if deadline expired: fail with last observed state
```

A short pause between polls merely avoids tight spinning; what makes the test sound is confirming the database condition, not sleeping a fixed number of milliseconds.

Never let a test hang forever when the condition fails to appear. Deadlines, SQL timeouts, and overall timeouts must ensure termination with diagnostic context.

## 14. Deadlocks and lock timeouts need dedicated scenarios

To test deadlocks, build a schedule with a cyclic lock dependency, such as A holding row X then requesting Y while B holds Y then requesting X. Barriers coordinate phases; the database chooses the victim and specific error.

Do not force a specific worker to always be the victim unless the database guarantees it. Assertions should follow the contract: one transaction aborts via the expected mechanism, the other finishes cleanly, and data preserves invariants.

For lock timeouts or `NOWAIT`, tests must use the right settings/dialect and classify the resulting error. Do not lump all exceptions into "conflict detected", since connection loss or a missing table can also fail a worker.

When retrying after a deadlock or serialization failure, verify the retry in a new transaction and check final state, not just mapper retry counts.

## 15. Sources of noise to eliminate

| Noise source | Effect |
|---|---|
| Uncommitted fixture | Workers cannot see data or block on unintended locks |
| Pool too small | Workers wait on pool instead of testing lock contention |
| Shared `SqlSession` | Cross-thread corruption of cache, transaction, and state |
| Outer test-framework transaction | Commit boundaries diverge from the documented schedule |
| Unspecified default isolation | Zero-row vs. serialization errors behave inconsistently |
| Uncontrolled cache | Re-reads may not reflect database state |
| Other jobs touching same table | Unexpected locks or mutated rows outside the scenario |
| Ignored worker errors | Main test can pass even if one worker failed |
| Fixed sleep | Depends on CPU, network, and CI speed |

Data should use dedicated namespaces or per-group databases/schemas. Never allow another test to reset tables while a concurrency scenario is running.

## 16. State assertions matter more than log order

Logs can be buffered, written across threads, or ordered differently at collection time. Never treat log line order as sole proof that A committed before B updated.

Evidence should consist of:

- Latches released right after the completed event.
- Results or exceptions returned by each `Future`.
- Lock state observed from the database when locking is under test.
- Final data state after all transactions finish.
- Business invariants, such as non-negative quantity and exact total delta.

Diagnostic logs remain useful when containing only worker labels, phase names, transactions, or error codes. Never dump full SQL and sensitive parameters just to trace schedules.

## 17. Test multiple schedules instead of repeating one random run

A scenario set can include:

| Schedule | Contract to protect |
|---|---|
| Both read before A writes | B does not overwrite from stale version |
| B reads only after A commits | B sees state matching isolation level |
| A rolls back instead of committing | Data and locks release cleanly |
| Two relative updates on same target | No lost updates, respects non-negative guard |
| Opposite lock ordering | Error/retry and invariants hold |
| Same ID in different tenants | Contention does not widen scope |
| One worker fails before sync point | Test terminates boundedly, never hangs |

Repeated stress tests can add confidence, yet do not replace a schedule explicitly driving failure-inducing events. A randomized test passing repeatedly may still never hit the exact interleaving under test.

## 18. How to diagnose a failure

When a test fails, check in order:

1. Did each worker acquire its own connection?
2. Was the fixture committed and visible under the chosen isolation level?
3. Which phase did each worker reach before waiting?
4. Is there an underlying exception inside any `Future`?
5. Is the database reporting a lock, serialization, constraint, or unrelated error?
6. Which transaction committed or rolled back?
7. Does final state violate any invariant?

Never start by lengthening sleeps or removing timeouts. Increase time budgets only when evidence shows the environment genuinely needs more time and the schedule remains event-driven.

## 19. Criteria for a trustworthy concurrency test

A reliable test has an explicit schedule, dedicated transactions per worker, bounded waits, error propagation to the main test, and independent final-state reads. When testing locks, it proves lock state; when testing stale reads, it proves both sides read the required snapshot.

With MyBatis, SQL remains where version checks, locks, and data invariants live. Concurrency tests should prove those exact mechanics rather than leaving schedule creation to random thread timing.