# Barriers and Latches for Test Synchronization Instead of Relying on Sleep

Concurrency testing needs to produce a specific interleaving order between transactions. Simply spawning two threads and calling `Thread.sleep()` in hopes they run at the right moment causes tests to pass or fail unpredictably depending on machine speed, CI load, connection pools, and database latency. Sleep duration does not prove a thread has read data, acquired a lock, or reached the right point inside a transaction.

Barriers and latches let threads signal when they reach a milestone and wait until coordination conditions are satisfied. This lets a test force two transactions to both read before writing, or force each transaction to hold one lock before requesting the other lock. Tests become intentional and far more reproducible.

In Java, common tools are `CountDownLatch`, `CyclicBarrier`, and `Phaser`. They coordinate threads within the test process; each worker still needs its own database connection so transactions truly run concurrently.

## 1. Why Is Thread.sleep Not a Synchronization Tool?

A test often begins by launching two tasks:

```java
executor.submit(() -> transactionA());
executor.submit(() -> transactionB());
Thread.sleep(100);
```

The test may assume that after 100 ms, both transactions have started or finished reading. Yet `sleep()` only asks the current thread to pause for at least the specified duration. It does not guarantee:

- Thread A was scheduled to run.
- Thread B obtained a connection from the pool.
- The SQL statement reached the database and finished.
- The transaction holds the required lock.
- Both transactions read the same snapshot.

On a developer machine, 100 ms might suffice. Under heavy CI load, one worker may not even have run yet. Increasing sleep to several seconds only slows tests down without proving the required state was reached.

`Thread.sleep()` can still be used for retry backoff or simulating processing time when that is the goal of an experiment. But to synchronize threads on a condition, use an appropriate latch, barrier, semaphore, or completion signal.

## 2. Three Common Coordination Primitives

| Primitive | How It Works | Best Suited For |
|---|---|---|
| `CountDownLatch` | One or more threads wait until a counter reaches 0; other threads call `countDown()` to decrement it. Cannot be reset. | Waiting for all workers to be ready, opening a start gate, waiting for tasks to finish. |
| `CyclicBarrier` | A fixed group of threads meet at a point; once all parties arrive, all proceed. Reusable across subsequent phases. | Forcing multiple transactions to finish reading before any transaction writes. |
| `Phaser` | Synchronizes across multiple phases and allows dynamic party counts. | Multi-stage tests or tests where workers dynamically join or leave. |

These primitives synchronize threads inside the JVM. They do not lock database rows, do not commit transactions, and do not replace the DBMS's concurrency control. Tests must place signals at the exact point in the JDBC flow that proves the condition under test has occurred.

## 3. CountDownLatch: Waiting Until Workers Are Ready Before Proceeding

`CountDownLatch` has an initialized counter. Each worker calls `countDown()` upon reaching its milestone. The coordinator thread calls `await()` to wait until the counter reaches 0.

Simple example:

```java
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);

Callable<Void> worker = () -> {
    ready.countDown();       // Signal that the worker is ready
    start.await();           // Wait for the shared start signal
    performWork();
    return null;
};

executor.submit(worker);
executor.submit(worker);

if (!ready.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Workers did not become ready in time");
}

start.countDown();           // Open the gate for both workers
```

`ready` waits for two workers to reach the ready checkpoint; `start` is a one-shot gate. Once `start.countDown()` is called, all threads waiting on that latch proceed. A latch that reaches 0 cannot be reset; if you need multiple synchronization rounds, use `CyclicBarrier` or create a new latch per round.

Always use `await(timeout, unit)` in tests instead of waiting indefinitely. If a worker fails before calling `countDown()`, the coordinator thread times out and reports a clear error rather than hanging the whole suite.

## 4. Using Latches to Reproduce a Deadlock with Two Transactions

Suppose the test table has two rows with IDs 1 and 2. The goal is to build this schedule:

1. Transaction A locks row 1.
2. Transaction B locks row 2.
3. Only after both hold their first lock, let A request row 2 and B request row 1.

We use two latches:

- `bothHaveFirstLock`: count 2; each worker decrements it after its first `UPDATE` completes.
- `requestSecondLock`: initially closed; both workers wait here. The test opens the gate only after confirming both hold their first locks.

Java JDBC example (datasource setup omitted):

```java
CountDownLatch bothHaveFirstLock = new CountDownLatch(2);
CountDownLatch requestSecondLock = new CountDownLatch(1);

Callable<Void> transaction(int firstId, int secondId) {
    return () -> {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                updateRow(connection, firstId);

                // First UPDATE completed; transaction now holds the lock.
                bothHaveFirstLock.countDown();

                if (!requestSecondLock.await(5, TimeUnit.SECONDS)) {
                    throw new TimeoutException("Second-lock gate was not opened");
                }

                // Both transactions will request locks in reverse order.
                updateRow(connection, secondId);
                // If no deadlock occurred, roll back anyway to keep lab data clean.
                connection.rollback();
                return null;
            } catch (Exception error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    };
}

Future<Void> a = executor.submit(transaction(1, 2));
Future<Void> b = executor.submit(transaction(2, 1));

try {
    if (!bothHaveFirstLock.await(5, TimeUnit.SECONDS)) {
        throw new AssertionError("Both transactions did not acquire first locks");
    }

    requestSecondLock.countDown();

    // Collect outcomes with timeout; expect the DBMS to detect a deadlock.
    observeDeadlockOutcome(a, b);
} finally {
    // Open the gate even if checks above fail,
    // so workers do not remain stuck at the latch.
    requestSecondLock.countDown();
}
```

`updateRow` is a helper running `UPDATE deadlock_lab SET touch_count = touch_count + 1 WHERE id = ?`. `observeDeadlockOutcome` should inspect exceptions from `Future`, identify which transaction was chosen as victim, and enforce timeouts. Specific error codes depend on the DBMS and driver.

The decisive detail is that the latch is decremented only after the first `UPDATE` completes. When the test opens the gate, both A and B already hold their respective locks. Thus A cannot acquire row 2 before B releases its lock, and B cannot acquire row 1 before A releases its lock. The DBMS detects the wait cycle and selects a victim.

In real tests, ensure the executor has at least two threads and the connection pool has at least two connections. If the pool only grants one connection, the second worker may block waiting for a connection while the first waits at the latch; the test then hangs before creating database concurrency.

## 5. CyclicBarrier: Synchronizing Multiple Transactions After Reading

`CyclicBarrier` fits when multiple workers must finish one phase together before advancing to the next. A classic example is write skew:

- T1 reads the status of both doctors A and B.
- T2 also reads the status of both A and B.
- Only after both finish reading, allow T1 to update A and T2 to update B.

Placing a barrier right after the reads guarantees neither transaction writes before the other finishes reading.

```java
CyclicBarrier afterRead = new CyclicBarrier(2);

Callable<Void> turnOffDoctor(String doctorId) {
    return () -> {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int onCallCount = readOnCallCount(connection);

                // Both transactions must finish reading before writing.
                afterRead.await(5, TimeUnit.SECONDS);

                if (onCallCount > 1) {
                    updateDoctor(connection, doctorId, false);
                }

                connection.commit();
                return null;
            } catch (Exception error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    };
}
```

Two tasks are submitted with different `doctorId` values. Under Snapshot Isolation, both can read the same snapshot and update two distinct rows. Under Serializable, the DBMS may reject one transaction upon detecting the read-write dependency.

If you need both updates to complete before either transaction commits, add a second barrier after `updateDoctor`. Account for the case where one transaction fails before reaching the barrier: the remaining thread will wait until timeout or receive `BrokenBarrierException`. That is useful behavior so tests fail fast and clean up.

## 6. How Do CountDownLatch and CyclicBarrier Differ?

| Criterion | CountDownLatch | CyclicBarrier |
|---|---|---|
| Participants | Counter can be decremented by any threads; waiting thread count need not equal counter. | Fixed number of parties specified when creating the barrier. |
| Who opens the gate? | Any thread(s) calling `countDown()` enough times. | Parties calling `await()`; the last arriving party trips the barrier. |
| Reusability | No; latch reaches 0 only once. | Yes; automatically advances to the next phase once all parties pass. |
| Timeout / interruption | A waiting thread can time out or be interrupted; latch remains intact. | A timeout or interruption breaks the barrier and waiting parties receive an error. |
| Barrier action | None. | Can run an action when the last party arrives, before releasing all parties. |
| Typical usage | Waiting for all workers to be ready, start gate, waiting for completion. | Synchronizing repeated phases among the same worker group. |

Choose a latch when you need a one-time signal from a worker group or test controller. Choose a barrier when workers need to meet at the same point and continue across multiple rounds.

## 7. Barrier Actions and Memory Visibility Ordering in the JVM

`CyclicBarrier` can accept a `Runnable` executed by the last thread arriving at the barrier. This action is useful for recording milestones or preparing in-memory data before all workers resume:

```java
CyclicBarrier barrier = new CyclicBarrier(2, () -> {
    System.out.println("Both workers reached the checkpoint");
});
```

A barrier action should not perform long database operations or wait on another worker. It runs on the last arriving thread; if the action blocks, every party stays blocked.

Java's synchronization primitives also establish memory visibility relationships. With `CountDownLatch`, actions before `countDown()` happen-before actions following a corresponding successful `await()`. With `CyclicBarrier`, actions before `await()` in a phase happen-before the barrier action, and the barrier action happens-before actions after parties pass the barrier. This ensures in-memory test data is visible cleanly across threads.

JVM happens-before guarantees do not replace database commits or visibility. One thread seeing another thread's Java variable does not prove another transaction committed. To inspect database state, query via an appropriate connection while accounting for the active isolation level.

## 8. Phaser for Multi-Phase Tests or Dynamic Worker Counts

`Phaser` is helpful when tests have multiple synchronization rounds and workers may register or leave along the way:

```java
Phaser phaser = new Phaser(3); // Test controller + two workers

// Workers A and B:
readInitialState();
phaser.arriveAndAwaitAdvance(); // Phase 0: all finished reading

performFirstUpdate();
phaser.arriveAndAwaitAdvance(); // Phase 1: all finished updating

verifyOrCommit();
phaser.arriveAndDeregister();
```

`Phaser` supports registering additional parties, deregistering parties, and advancing across multiple phases. It suits tests with worker pools that change between rounds or have more synchronization checkpoints than a fixed barrier.

When timeouts or interruption handling are needed, use interruptible/timed await methods such as `awaitAdvanceInterruptibly`. As with barriers, if one party never reaches the required phase, other parties can wait forever unless tests set time limits.

## 9. Placing Checkpoints at the Right Point in a Transaction

A barrier is only useful when placed at a point proving the condition under test has occurred. Examples:

| Test Goal | Signal Placement |
|---|---|
| Two transactions reading the same snapshot before writing | After each transaction completes all relevant `SELECT`s, before the first `UPDATE`. |
| Causing a deadlock via reversed lock order | After each transaction acquires its first lock, before requesting the second lock. |
| Testing lost updates | After both transactions read the same value, before computing and writing results. |
| Testing unique/FK races | After concurrent read or preparation steps, before the coordinated `INSERT`/`DELETE`. |
| Testing retries | After the test establishes the conflict condition, before letting the transaction proceed to the statement that may be rejected. |

Placing a barrier too early, such as immediately after thread startup, only proves the thread reached the barrier. It does not prove SQL completed or the database granted a lock.

Placing a barrier too late, such as after `COMMIT`, fails to control the read-write schedule under test because changes are already finalized. Place signals immediately after the database operation that creates the state requiring synchronization.

## 10. Using Timeouts to Prevent Hung Tests

Every wait point in a concurrency test requires a finite deadline:

```java
boolean readyInTime = ready.await(5, TimeUnit.SECONDS);
if (!readyInTime) {
    throw new AssertionError("Worker did not reach ready checkpoint");
}

afterRead.await(5, TimeUnit.SECONDS);
```

With `CyclicBarrier`, a timeout breaks the barrier. Other waiting threads receive `BrokenBarrierException`; test code should treat this as a coordination failure and stop related tasks.

Latch/barrier timeouts differ from database timeouts:

- Barrier/latch timeout indicates a thread did not reach the checkpoint on time.
- Query timeout limits SQL statement execution time.
- Lock timeout limits lock wait time.
- Test timeout limits total duration for a scenario.

Do not rely on a single timeout across all layers. Set per-step timeouts shorter than the overall test timeout so the test has time to roll back, close connections, and gather diagnostics.

## 11. Handling Interruptions and Errors in One Worker

One worker may throw `SQLException` before reaching the barrier. Without propagating the error to the test controller, the other worker may wait until timeout and the test reports only a secondary failure.

Handling principles:

- Preserve the original exception from the worker and surface it to the test thread via `Future.get()` or an error collector.
- When one worker fails, open gate latches so other workers are not stuck forever.
- With barriers, treat `BrokenBarrierException` as a signal that another party failed to complete the phase.
- Upon catching `InterruptedException`, clean up the transaction and restore interrupt status via `Thread.currentThread().interrupt()` if not rethrowing.
- Never swallow exceptions and let the test continue as though the checkpoint passed.

Interruption handling example:

```java
try {
    gate.await(5, TimeUnit.SECONDS);
} catch (InterruptedException error) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Worker was interrupted", error);
}
```

If a worker is interrupted while waiting on a barrier, the barrier may break and other workers will fail too. The test harness must stop the entire scenario, roll back active transactions, and shut down the executor.

## 12. Managing Connections and Transactions in Tests

To test genuine database concurrency:

1. Each worker uses an independent JDBC `Connection`.
2. Disable auto-commit if the scenario must hold locks across multiple statements.
3. Begin the transaction and execute the SQL statement establishing the required state.
4. Signal `ready` only after that SQL statement completes successfully.
5. Wait on the latch/barrier at the chosen checkpoint.
6. Execute the competing SQL statement and collect results.
7. Explicitly commit or roll back on every branch.
8. Close the connection; if protocol or transaction state is uncertain, evict/discard the connection according to pool rules.

Never share a `Connection`, `Statement`, or `ResultSet` between two workers. JDBC connections are generally not designed for concurrent threads driving the same transaction. Sharing a connection makes the test stop representing two independent sessions and can cause harness-induced failures.

The connection pool capacity must be at least the number of workers holding connections concurrently. If a test uses three transactions while the pool only allows two connections, the third worker waits on the pool while the other two wait on a barrier requiring all three. That is a test/pool-layer deadlock, not the database deadlock the test meant to reproduce.

## 13. Combining Future to Wait and Collect Outcomes

`Future` lets the test controller wait for each worker's outcome and retrieve any thrown exception:

```java
Future<Result> futureA = executor.submit(taskA);
Future<Result> futureB = executor.submit(taskB);

try {
    Result resultA = futureA.get(10, TimeUnit.SECONDS);
    Result resultB = futureB.get(10, TimeUnit.SECONDS);
    assertExpectedResults(resultA, resultB);
} catch (ExecutionException error) {
    Throwable cause = error.getCause();
    assertExpectedConcurrencyError(cause);
} catch (TimeoutException error) {
    futureA.cancel(true);
    futureB.cancel(true);
    throw new AssertionError("Concurrency scenario timed out", error);
}
```

In a deadlock test, one future may fail with an exception because the DBMS selected it as victim; the other may complete once locks are released. Do not assume future A always fails and future B always succeeds. Collect both outcomes and verify the overall scenario.

If using `ExecutorService.invokeAll(tasks, timeout, unit)`, inspect futures cancelled due to expiration. `cancel(true)` only interrupts the thread; the driver/database may need a separate cancellation mechanism to abort running SQL. The test must still roll back and close connections in `finally`.

## 14. Complete Structured Test Example

The pseudocode below illustrates combining an executor, latches, separate transactions, and cleanup:

```java
@Test
void reversedLockOrderProducesDeadlock() throws Exception {
    CountDownLatch firstLocksAcquired = new CountDownLatch(2);
    CountDownLatch continueToSecondLock = new CountDownLatch(1);
    ExecutorService executor = Executors.newFixedThreadPool(2);

    Future<?> a = executor.submit(
        runTransaction(1, 2, firstLocksAcquired, continueToSecondLock));
    Future<?> b = executor.submit(
        runTransaction(2, 1, firstLocksAcquired, continueToSecondLock));

    try {
        assertTrue(firstLocksAcquired.await(5, TimeUnit.SECONDS));
        continueToSecondLock.countDown();

        Outcome outcomeA = getOutcome(a, 10, TimeUnit.SECONDS);
        Outcome outcomeB = getOutcome(b, 10, TimeUnit.SECONDS);

        assertExactlyOneDeadlockVictim(outcomeA, outcomeB);
    } finally {
        continueToSecondLock.countDown();
        a.cancel(true);
        b.cancel(true);
        executor.shutdownNow();
        assertTrue(executor.awaitTermination(5, TimeUnit.SECONDS));
    }

    assertRowsRestoredToInitialValues();
}
```

This is an illustrative skeleton; `runTransaction`, `getOutcome`, and error code classification must be implemented for the specific driver/DBMS. In the deadlock example, the surviving transaction proactively rolls back after the second step to keep lab data intact. In a real test, merely cancelling futures does not guarantee SQL stops; tasks need `finally` blocks to roll back, close connections, and optionally call `Statement.cancel()` when cancellation is required.

Tests should also collect outcomes before tearing down the executor abruptly. If `finally` cancels futures right after results are read, there is no issue; if a timeout occurs, cancellation must be paired with connection cleanup and checking that no transaction still holds locks in the database.

## 15. Common Synchronization Mistakes

### 15.1. Placing a Latch in the Wrong Position

If a worker calls `countDown()` before the `UPDATE`, the test only knows the worker started, not that the lock was acquired. Place the signal after the SQL statement completes.

### 15.2. Failing to Open Gates in finally

If the test fails before calling `start.countDown()`, workers can remain stuck in `await()`. Always open latches in `finally` or cancel tasks with explicit cleanup.

### 15.3. Using CyclicBarrier When One Party Fails to Arrive

A worker throwing an exception before the barrier leaves the other waiting. Use timeouts, handle `BrokenBarrierException`, and propagate the original exception to the test controller.

### 15.4. Connection Pool Smaller Than Worker Count

Workers waiting on the pool cannot reach the checkpoint. Provide enough connections or increase pool size for the test profile.

### 15.5. Holding Locks Across a Barrier for Too Long

A barrier may intentionally hold a transaction in a waiting state to build a schedule. Only do this in tests with timeouts and isolated data; never adopt arbitrary thread waits while holding locks in production code.

### 15.6. Confusing Thread Synchronization with Database Synchronization

A barrier only shows that threads reached a call site. If placed before SQL finishes or before the DB grants locks, the test does not prove database conditions. Place checkpoints after successful JDBC results and supplement with database logs/metadata when needed.

## 16. When to Use Semaphore or Other Tools?

`Semaphore` is useful when limiting how many workers enter a section concurrently—for example, allowing at most three transactions to run a heavy operation. It does not inherently align all workers to the same phase.

`Phaser` fits multi-phase tests with dynamic worker counts. `CompletableFuture` helps compose asynchronous tasks, though it does not replace a barrier when a test must ensure all transactions reach the same checkpoint before continuing.

Pick the primitive matching the condition to express:

- "Wait until all workers are ready": `CountDownLatch`.
- "Open the start gate for everyone": `CountDownLatch`.
- "All transactions must finish reading before writing": `CyclicBarrier` or a latch counting completed reads.
- "Multiple repeated phases with a fixed worker group": `CyclicBarrier`.
- "Multiple phases, changing worker count": `Phaser`.
- "Limit at most N concurrent workers": `Semaphore`.
- "Wait for a task to finish and retrieve its result/error": `Future` or `CompletableFuture`.

## 17. Process for Building a Stable Concurrency Test

1. Write down the exact transaction schedule to reproduce: which transaction reads or locks what first, and what happens next.
2. Identify checkpoints corresponding to completed database events.
3. Select latches/barriers matching the number of phases and workers.
4. Give each worker its own connection and transaction.
5. Set timeouts on all `await`, `Future.get`, queries, and the overall test.
6. Open gates in `finally`, collect exceptions from all workers, and never ignore secondary errors.
7. Roll back open transactions, close/discard connections, and shut down executors.
8. Verify final data state via database queries.
9. Run repeatedly in CI and against real supported DBMS engines to verify stability.

For write skew tests, a barrier placed after reads is the key checkpoint. For deadlock tests, two latches ensure each transaction holds its first lock before both request the second. For retry tests, latches can hold one transaction at a specific moment while another creates a conflict before releasing the first to proceed.

## 18. Checklist Before Using Barriers/Latches in Database Tests

- [ ] Documented the exact read-write schedule or lock order to reproduce.
- [ ] Signals are placed after required SQL statements complete, not just after thread startup.
- [ ] Each transaction runs on its own separate JDBC connection.
- [ ] Connection pool and executor have sufficient capacity for all concurrent workers.
- [ ] Used `CountDownLatch` for one-shot signals and `CyclicBarrier` for repeatable shared phases.
- [ ] Used `Phaser` when worker count or phase count varies.
- [ ] Every `await()` and `Future.get()` has a timeout.
- [ ] Latches are released or tasks cancelled in cleanup so workers never hang.
- [ ] Handled `InterruptedException`, `BrokenBarrierException`, and original worker exceptions.
- [ ] Transactions are explicitly committed/rolled back; dirty connections are evicted from the pool.
- [ ] Verified final state in the database, not just JVM variables.
- [ ] Tests run reliably across repeats without relying on `Thread.sleep()` for ordering.

Barriers and latches turn timing in concurrency tests into verifiable checkpoints. They help tests reproduce two transactions reading together, holding locks together, or advancing to a write step in the exact desired order. By placing signals after real database operations complete, using independent connections, bounding wait times, and cleaning up transactions on all branches, tests become far more reliable than guessing schedules with `Thread.sleep()`.
