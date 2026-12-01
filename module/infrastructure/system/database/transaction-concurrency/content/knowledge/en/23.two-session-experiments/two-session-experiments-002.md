# Controlling Two-Session Execution Order with Synchronization Points

When studying concurrency control, simply opening two connections and running a series of SQL statements is usually not enough to reproduce a specific transaction schedule. Operating system scheduling, database speed, connection pooling, and background load can alter statement ordering across runs. A test might trigger a race condition by chance today and fail to reproduce it tomorrow.

To control the experiment, you must place **synchronization points** at key moments. Each session pauses at a point until the other session completes its required step. This lets the tester deliberately construct schedules such as "both read before either writes", "A holds a lock and then B requests the same row", or "A and B hold two different rows and then request each other's locks".

Synchronization points belong to the test harness or the experiment control mechanism. They do not change the isolation level, nor do they replace DBMS locks. Their purpose is to make execution ordering repeatable, observable, and explainable.

## 1. Two Sessions, Two Transactions, and One Execution Schedule

A session is typically an independent connection to the database. Each session can open its own transaction, execute statements, and commit or roll back independently.

For example:

- Session A uses connection A and transaction A.
- Session B uses connection B and transaction B.
- Both access the same table or the same group of data.

An execution schedule describes the ordering of operations across two transactions. For example:

~~~text
A: BEGIN
A: SELECT balance
B: BEGIN
B: SELECT balance
A: UPDATE balance
A: COMMIT
B: UPDATE balance
B: COMMIT
~~~

This schedule differs from:

~~~text
A: BEGIN
A: SELECT balance
A: UPDATE balance
A: COMMIT
B: BEGIN
B: SELECT balance
B: UPDATE balance
B: COMMIT
~~~

In the first schedule, both transactions read the state before either writes. In the second schedule, B reads after A has committed. The outcomes can differ, especially if the application reads a value and computes the next value on the client side.

To test a concurrency issue, first write down the desired operation schedule. Then place synchronization points to guarantee that steps execute in that order.

## 2. What Is a Synchronization Point?

A synchronization point is a point in a test where one thread must wait for a signal before proceeding. The signal may come from the other thread, a test controller, or an external coordination action.

A two-session test may require points such as:

| Point | Meaning |
|---|---|
| **A_READ_DONE** | Session A has finished reading the target data |
| **B_READ_DONE** | Session B has finished reading the target data |
| **BOTH_READ** | Both have finished reading; allow write steps to begin |
| **A_COMMITTED** | Transaction A has committed successfully |
| **A_HOLDS_LOCK** | A has executed the lock-acquiring operation and is holding the lock |
| **B_WAITING** | B has submitted its operation and is waiting on the lock |
| **RELEASE_B** | Test controller allows B to proceed after a specific step |

The names above are logical labels in the test, not standard SQL commands. Each point should be tied to a verifiable event, such as a `CountDownLatch` opening, a `Future` completing, or a lock-wait state observed in the DBMS.

### Synchronization Points vs. Sleep

Using `sleep(500)` only pauses a thread for an estimated duration. It does not prove that the other session has finished reading, acquired a lock, or committed.

For example:

~~~java
Thread.sleep(500);
executeUpdate();
~~~

A fast machine may finish the step before 500 ms; a slow machine may not have started yet. Tests that depend on speed and environment load become flaky.

A synchronization point waits on a specific condition:

~~~java
bothSessionsRead.await(timeout, unit);
executeUpdate();
~~~

When `await` completes, the test knows both threads have reached the designated point. A timeout is still required so the test does not hang indefinitely if one session fails or never sends its signal.

## 3. Three Common Ways to Control Execution Order

### Manual Control Using Two SQL Windows

Open two independent sessions in two tabs or SQL client windows. The tester runs each group of statements according to numbered checkpoints and only advances to the next step once the other session has reached its corresponding checkpoint.

This approach is well suited for learning and direct observation:

1. Run the data preparation steps.
2. Run Session A up to `A_READ_DONE`, then pause.
3. Run Session B up to `B_READ_DONE`, then pause.
4. Resume Session A or B according to the schedule.
5. Record which statement waited, which committed, or which threw an error.
6. Read the final state using a third session or after both transactions have finished.

The advantage is high visibility into transactions and results. The disadvantage is that manual execution is hard to repeat hundreds of times and cannot be integrated into CI.

### Synchronization in a Test Harness

When writing automated tests, use primitives such as:

- **CountDownLatch**: one or more threads signal reaching a checkpoint; another thread waits for the required signals.
- **CyclicBarrier**: multiple threads wait together and are released at a common point.
- **Phaser**: coordinates multiple phases when a test has many synchronization steps.
- **Semaphore**: limits the number of threads permitted past a region.
- **CompletableFuture**: signals an asynchronous result or failure to a dependent thread.

For a multi-phase two-session schedule, `CountDownLatch` combined with `CompletableFuture` is usually clear enough. A barrier only guarantees that threads arrived at the same point; it does not determine which thread runs first after the barrier opens. If a specific ordering is needed, add a separate gate for the next phase.

### Synchronization via Database or Coordinator Service

If two sessions run in two separate processes or on different machines, the test harness can use a control table, advisory lock, message channel, or coordinator service to exchange signals.

This is useful when test workers cannot share memory. However, the coordination mechanism must not accidentally become the resource under test. If using the same database, separate control tables from business data and avoid letting coordination locks alter the target lock schedule.

Do not use a shared control row inside the very transaction under test if that operation introduces unintended lock contention.

## 4. Manual Experiment: Two Sessions Reading the Same Stale Value

Suppose an account table has one row with an initial balance of 100:

~~~sql
CREATE TABLE IF NOT EXISTS concurrency_demo_accounts (
    account_id BIGINT PRIMARY KEY,
    balance INT NOT NULL
);

INSERT INTO concurrency_demo_accounts (account_id, balance)
VALUES (1, 100)
ON CONFLICT (account_id) DO UPDATE
SET balance = EXCLUDED.balance;
~~~

This example uses PostgreSQL syntax for data setup. The goal is to create a schedule where A and B both read `balance = 100` before either performs an update.

### Session A — Checkpoint A_READ_DONE

~~~sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM concurrency_demo_accounts
WHERE account_id = 1;

-- Checkpoint A_READ_DONE: record value 100.
-- Pause, do not UPDATE or COMMIT yet.
~~~

### Session B — Checkpoint B_READ_DONE

~~~sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM concurrency_demo_accounts
WHERE account_id = 1;

-- Checkpoint B_READ_DONE: also record value 100.
-- Pause, do not UPDATE or COMMIT yet.
~~~

Once both sessions have finished reading, resume Session A:

~~~sql
UPDATE concurrency_demo_accounts
SET balance = 110
WHERE account_id = 1;

COMMIT;
~~~

After A commits, resume Session B:

~~~sql
UPDATE concurrency_demo_accounts
SET balance = 120
WHERE account_id = 1;

COMMIT;
~~~

Read the result:

~~~sql
SELECT balance
FROM concurrency_demo_accounts
WHERE account_id = 1;
~~~

The result is 120. B wrote an absolute value computed from a stale read. A's change was overwritten. This is a lost update at the application logic layer.

Key observation: the DBMS cannot automatically know that B's value 120 meant "add 20 to the current balance". The SQL statement explicitly requested setting it to 120.

### Repeat with an Atomic Update

Reset `balance` back to 100, then have both sessions read before writing as above. Replace the UPDATE statements of A and B with:

~~~sql
-- Session A
UPDATE concurrency_demo_accounts
SET balance = balance + 10
WHERE account_id = 1;
COMMIT;
~~~

~~~sql
-- Session B, run only after A commits
UPDATE concurrency_demo_accounts
SET balance = balance + 20
WHERE account_id = 1;
COMMIT;
~~~

The result is 130. Each statement expresses the intent to add to the current value inside the DBMS, rather than sending back an absolute result computed from a stale snapshot.

The `BOTH_READ` checkpoint is crucial: if B only reads after A commits, the test no longer proves that both operated on the same initial input state.

## 5. Experiment: Controlling a Lock Wait

Another schedule tests how the DBMS coordinates two writers updating the same row.

Reset the balance:

~~~sql
UPDATE concurrency_demo_accounts
SET balance = 100
WHERE account_id = 1;
~~~

### Session A — Checkpoint A_HOLDS_LOCK

~~~sql
BEGIN;

UPDATE concurrency_demo_accounts
SET balance = balance + 10
WHERE account_id = 1;

-- A has updated the row and holds the write lock.
-- Do not COMMIT yet.
~~~

### Session B — Checkpoint B_WAITING

Run in Session B:

~~~sql
BEGIN;

UPDATE concurrency_demo_accounts
SET balance = balance + 20
WHERE account_id = 1;

-- The statement must wait for A to release the lock in this scenario.
~~~

While B is waiting, switch back to A:

~~~sql
COMMIT;
~~~

B proceeds after A commits. Then commit B:

~~~sql
COMMIT;
~~~

The final result is 130.

To confirm B is actually waiting, do not guess by waiting for a fixed duration. With PostgreSQL, you can inspect sessions waiting on locks using a diagnostic query:

~~~sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    pg_blocking_pids(pid) AS blocking_pids
FROM pg_stat_activity
WHERE datname = current_database()
  AND wait_event_type = 'Lock';
~~~

Visibility depends on role permissions and configuration. You may need to filter by `application_name` or the test session's PID. For MySQL, SQL Server, and Oracle, use the corresponding lock-monitoring views or tools.

The `B_WAITING` checkpoint is only considered reached once the DBMS confirms the statement is waiting on the expected resource. The fact that thread B has called JDBC does not prove the request has reached the DBMS or entered a lock wait.

## 6. Two-Session Snapshot Conflict Experiment

At certain isolation levels, a transaction reading a stable snapshot may be aborted if it attempts to write a row modified by another transaction after its snapshot was taken.

The following example illustrates PostgreSQL `REPEATABLE READ`.

Reset `balance` to 100.

### Session A — Establish Snapshot

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT balance
FROM concurrency_demo_accounts
WHERE account_id = 1;

-- A's snapshot has been established.
-- Keep the transaction open.
~~~

### Session B — Update and Commit

~~~sql
BEGIN;

UPDATE concurrency_demo_accounts
SET balance = balance + 10
WHERE account_id = 1;

COMMIT;
~~~

### Session A — Attempt to Write the Modified Row

~~~sql
UPDATE concurrency_demo_accounts
SET balance = balance + 20
WHERE account_id = 1;
~~~

In PostgreSQL, A receives a serialization failure (typically SQLSTATE 40001) because the row was modified by transaction B after A's snapshot. A must roll back:

~~~sql
ROLLBACK;
~~~

The synchronization point must be placed after A's first SELECT, because that operation establishes the snapshot in this scenario. Merely sending BEGIN and letting B update may not create the intended schedule if A's snapshot has not yet been taken.

Snapshot syntax and acquisition timing differ across DBMSs. When reproducing on another engine, identify which statement actually creates the read view or snapshot under the isolation level in use.

## 7. Deliberate Deadlock Schedule Experiment

To create a deadlock, two sessions must hold two different resources and then request each other's locks in reverse order.

Prepare two rows:

~~~sql
CREATE TABLE IF NOT EXISTS concurrency_demo_rows (
    id INT PRIMARY KEY,
    value INT NOT NULL
);

INSERT INTO concurrency_demo_rows (id, value)
VALUES (1, 100), (2, 200)
ON CONFLICT (id) DO UPDATE
SET value = EXCLUDED.value;
~~~

### Session A — Hold Row 1

~~~sql
BEGIN;

UPDATE concurrency_demo_rows
SET value = value + 1
WHERE id = 1;

-- Checkpoint A_HOLDS_ROW_1.
-- Do not COMMIT yet.
~~~

### Session B — Hold Row 2

~~~sql
BEGIN;

UPDATE concurrency_demo_rows
SET value = value + 1
WHERE id = 2;

-- Checkpoint B_HOLDS_ROW_2.
-- Do not COMMIT yet.
~~~

After both hold their locks:

Session A requests row 2:

~~~sql
UPDATE concurrency_demo_rows
SET value = value + 1
WHERE id = 2;

-- A waits on B.
~~~

Confirm A is waiting using lock-monitoring tools. Then Session B requests row 1:

~~~sql
UPDATE concurrency_demo_rows
SET value = value + 1
WHERE id = 1;

-- B creates the wait cycle A -> B -> A.
~~~

The DBMS detects the deadlock and selects one transaction as the victim. The aborted transaction receives an error; the surviving transaction can proceed once the locks are released.

Do not use `sleep` to assume A has started waiting before B requests the cross lock. Use the DBMS lock state as the confirmation checkpoint. After the experiment, roll back the surviving session if its transaction is still open and restore the initial data.

## 8. Using CountDownLatch to Coordinate Two Sessions in Java

In automated tests, each task must obtain its own JDBC connection. Do not share a single `Connection` across two threads because a JDBC connection is not a thread synchronization tool and the two threads would no longer represent two independent sessions.

The following example is an illustrative skeleton for a lost update schedule. Both tasks read first, A commits first, and then B writes an absolute value computed from its stale read.

~~~java
CountDownLatch bothRead = new CountDownLatch(2);
CompletableFuture<Void> aCommitted = new CompletableFuture<>();

ExecutorService pool = Executors.newFixedThreadPool(2);

Future<?> taskA = pool.submit(() -> {
    try (Connection a = dataSource.getConnection()) {
        a.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
        a.setAutoCommit(false);

        int oldValue = readBalance(a, 1);

        bothRead.countDown();
        awaitWithTimeout(bothRead);

        updateBalance(a, 1, oldValue + 10);
        a.commit();

        aCommitted.complete(null);
    } catch (Throwable error) {
        aCommitted.completeExceptionally(error);
        throw new RuntimeException(error);
    }
});

Future<?> taskB = pool.submit(() -> {
    try (Connection b = dataSource.getConnection()) {
        b.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
        b.setAutoCommit(false);

        int oldValue = readBalance(b, 1);

        bothRead.countDown();
        awaitWithTimeout(bothRead);

        aCommitted.join();

        updateBalance(b, 1, oldValue + 20);
        b.commit();
    } catch (Throwable error) {
        throw new RuntimeException(error);
    }
});
~~~

This is an illustrative skeleton; helper methods `readBalance`, `updateBalance`, and `awaitWithTimeout` must be implemented for the test. In production-grade test code, declare the connection variable outside the error-handling scope so the `catch`/`finally` block can roll back before closing the connection. Each task must roll back uncommitted transactions when an error occurs.

Synchronization points:

- `bothRead` ensures A and B have both finished reading before A updates.
- `aCommitted` ensures B writes only after A commits successfully.
- If A fails, the future completes exceptionally so B does not proceed under a false assumption.
- Every `await` and `Future.get` needs a finite timeout.
- After the test, wait for both tasks to finish, read the result using a fresh connection, and shut down the executor.

With this schedule, both can read the same initial value while the writes are deliberately ordered. The test can verify the lost update and then re-run with an atomic increment for comparison.

### When to Use CyclicBarrier?

`CyclicBarrier` is suitable when multiple threads must arrive at a phase together before continuing. For example, both sessions finish their SELECT and wait at the barrier before the UPDATE step.

However, after the barrier opens, the scheduler decides which thread runs first. If the test requires A to commit before B, you must add another gate such as `CountDownLatch` or `CompletableFuture`. A barrier synchronizes the start of a phase; it does not enforce the completion order within that phase.

### When to Use Phaser?

`Phaser` is useful when a test has multiple phases and the number of participants may vary:

1. Both sessions have started their transactions.
2. Both have read the data.
3. A has updated.
4. B has submitted the competing operation.
5. A has committed.
6. B has completed.

Each phase is a checkpoint. Still, keep the number of phases to the minimum necessary; a test with too many gates becomes hard to read and prone to deadlocking the test harness itself.

## 9. Avoiding False Deadlocks Created by the Test Harness

A concurrency test can hang itself if one thread waits on a latch while the other thread fails before signaling.

For example:

~~~text
Thread A:
  reads data
  fails before countDown()

Thread B:
  await() forever
~~~

To avoid this situation:

- Put timeouts on every `await`, `Future.get`, barrier, and wait operation.
- If a task fails, complete its corresponding future/gate exceptionally.
- On timeout, cancel the remaining task and close connections.
- In `finally`, roll back any unfinished transactions.
- Call `ExecutorService.shutdownNow()` after collecting results.
- Preserve the original exception and attach rollback/cleanup errors as suppressed exceptions if needed.
- Do not swallow `InterruptedException`; restore the interrupt flag or propagate the error per test conventions.

A timeout in the test harness is a safety bound to detect a stuck test. It is not a mechanism for establishing order. Never use a short timeout hoping a query has entered a lock wait; verify the state via the DBMS.

## 10. Independent Connections Are Mandatory

A two-session experiment requires two truly independent database sessions. If two threads share one connection:

- Transactions may be shared unintentionally.
- One thread may commit the other thread's transaction.
- The JDBC driver may not support concurrent operations on the same connection.
- The test no longer represents two independent transactions.

With a connection pool, verify that the pool can issue at least two connections simultaneously. If the pool only has one connection, the second task may block waiting for a connection and the test will never achieve the intended concurrency.

Record the session identifiers to verify independence:

- PostgreSQL: `pg_backend_pid()`.
- MySQL: `CONNECTION_ID()`.
- SQL Server: `@@SPID`.
- Oracle: `SYS_CONTEXT('USERENV', 'SID')`.

A query fetching the session ID can be run in each connection before starting the experiment. Log the ID alongside task name A/B for easy cross-referencing.

## 11. When Is the Snapshot Established?

A common mistake in two-session tests is placing the barrier in the wrong spot. A transaction that has called BEGIN has not necessarily acquired the snapshot the test intends to examine.

Snapshot timing depends on the DBMS and isolation level:

- PostgreSQL `READ COMMITTED` takes a new snapshot per statement. `REPEATABLE READ` and `SERIALIZABLE` use a transaction-wide snapshot established when the transaction executes its first statement that requires a snapshot.
- MySQL InnoDB `REPEATABLE READ` creates a read view for consistent reads according to engine rules; locking reads and DML have separate current-read semantics.
- SQL Server `SNAPSHOT` uses transaction-level snapshots; RCSI uses statement-level row versioning under `READ COMMITTED`.
- Oracle `READ COMMITTED` provides statement-level consistency; `SERIALIZABLE` uses a transaction-level snapshot.

Therefore, when testing write skew or snapshot conflicts, place the checkpoint after the SELECT that actually establishes the snapshot. Synchronizing only after BEGIN may mean the two transactions have not yet observed the same state.

Do not infer snapshot behavior solely from the isolation level name. Run on the exact DBMS, version, and configuration in use.

## 12. Scenarios Best Controlled with Synchronization Points

| Scenario | Key checkpoint | Outcome to observe |
|---|---|---|
| Lost update | Both finish reading before A writes | B's absolute value can overwrite A |
| Atomic increment | Both are ready, then execute two expression UPDATEs | Both increments are applied |
| Lock wait | A holds the lock; B has entered wait state | B resumes after A commits/rolls back |
| Snapshot conflict | B commits after A's snapshot; then A tries to write | DBMS may abort A depending on isolation |
| Write skew | Both read the same predicate before writing two different rows | Isolation level may allow or prevent invariant violation |
| Deadlock | A holds row 1, B holds row 2, then both cross-request | DBMS detects cycle and picks a victim |
| Phantom | A has read predicate; B inserts row matching predicate | Behavior varies by range/predicate locking and isolation |
| Commit/rollback race | One session holds a transaction while the other reads/writes | Confirm observed state and timing of visibility change |

Each scenario should vary only one factor at a time: isolation level, UPDATE form, operation ordering, or index. If multiple factors change simultaneously, it is hard to tell which one changed the outcome.

## 13. Recording the Execution Schedule as a Trace

After each run, record a trace table:

| Order | Session | Transaction | Checkpoint | Operation | Result |
|---:|---|---|---|---|---|
| 1 | A | TA | A_BEGIN | BEGIN | Success |
| 2 | A | TA | A_READ_DONE | SELECT balance | 100 |
| 3 | B | TB | B_BEGIN | BEGIN | Success |
| 4 | B | TB | B_READ_DONE | SELECT balance | 100 |
| 5 | A | TA | A_WRITE | UPDATE balance = 110 | Success |
| 6 | A | TA | A_COMMITTED | COMMIT | Success |
| 7 | B | TB | B_WRITE | UPDATE balance = 120 | Success |
| 8 | B | TB | B_COMMITTED | COMMIT | Success |

A trace helps explain outcomes and reproduce the exact schedule. Record:

- Log timestamps for diagnostic support, but do not use them as a synchronization mechanism.
- Session ID and transaction/test ID.
- Synchronization point name.
- SQL operation or step name.
- Isolation level.
- Values read and affected row counts.
- Lock wait duration, if any.
- Commit, rollback, or error code.
- Final data state.

Event ordering in the trace should be recorded by the test controller or a test-local sequence number. Wall clocks can drift across machines and are insufficient to prove causal order.

## 14. Resetting Data and Isolating Test Runs

Concurrency tests must start from deterministic initial data. If a prior run left `balance = 130`, the next run cannot assume it starts at 100.

A standard test workflow:

1. Create data with a distinct test ID or reset target rows.
2. Confirm the initial state using a fresh connection.
3. Open two independent connections.
4. Execute the planned schedule.
5. Collect commit/abort outcomes and errors.
6. Wait for all transactions to terminate.
7. Read the final state using a fresh connection.
8. Verify invariants and expected outcomes.
9. Clean up test data once no transaction still holds locks.

Do not run cleanup while a session still has an open transaction. `DELETE` or `TRUNCATE` may be blocked, or cleanup may alter the schedule under test.

In CI, use a dedicated schema/database or rows keyed by a unique test ID so parallel tests do not contend on each other's data.

## 15. Isolation Levels Must Be Explicitly Set per Session

Do not rely on default connection pool settings. Two connections might receive different isolation levels from session settings or framework defaults.

Before the experiment, record each session's isolation level. When using JDBC:

~~~java
connection.setTransactionIsolation(
    Connection.TRANSACTION_READ_COMMITTED
);
connection.setAutoCommit(false);
~~~

If changing isolation levels via SQL, do so before statements that require a snapshot and follow DBMS syntax. Some DBMSs disallow changing isolation after a transaction has started or executed a query.

When testing multiple isolation levels, run the same schedule at each level and reset data between runs. Record DBMS/version/configuration alongside results because identical isolation level names do not imply identical behavior across engines.

## 16. Common Mistakes When Controlling Ordering

### Using Sleep Instead of Checkpoints

A sleep duration does not prove the other session reached the intended step. Use a latch/barrier or verify lock/snapshot state via the DBMS.

### Sharing One Connection

Two threads cease to be two independent sessions. Each transaction needs its own connection.

### Placing the Barrier After BEGIN but Before the First Read

The snapshot may not be established yet. Place the checkpoint after the necessary read statement.

### Assuming a Barrier Determines Which Thread Runs First

A barrier only releases participants simultaneously. Use an additional gate if A must commit before B.

### Omitting Timeouts

If one task errors before signaling, the remaining task may wait forever. Every wait point must have a timeout and a cleanup path.

### Not Rolling Back After Errors

A transaction may remain open or marked aborted. Roll back and close connections before resetting data.

### Not Confirming B Is Truly Waiting on a Lock

Calling `executeUpdate` in a thread does not prove the DBMS has received it and placed it into a lock wait. Inspect session/lock views to confirm.

### Using a Test Database Different from Production

Different DBMSs or versions may differ in snapshot timing, locking semantics, deadlock detection, and error codes. Critical concurrency tests must run on the target engine and configuration.

### Checking Only Exceptions Without Checking Final Data

An aborted transaction alone does not prove the invariant was protected. Read the final state and verify the business outcome.

## 17. Two-Session Experiment Design Process

1. **Define the question**: do we need to demonstrate lost update, lock wait, snapshot conflict, write skew, phantom, or deadlock?
2. **Prepare initial data**: put relevant rows and values into a known state.
3. **Write the target schedule**: specify the order of `BEGIN`, `SELECT`, `UPDATE`, and `COMMIT`/`ROLLBACK` for A and B.
4. **Mark checkpoints**: identify after which operations one session must wait for the other.
5. **Choose the synchronization mechanism**: manual stepping, latch/barrier/phaser, or control-plane signaling.
6. **Open independent connections**: verify session IDs and isolation levels.
7. **Execute phase by phase**: open gates only after checkpoint conditions are confirmed.
8. **Observe the DBMS**: lock waits, blocking sessions, snapshot errors, and deadlock graphs if any.
9. **Collect results**: commit/abort outcomes, affected row counts, error codes, and trace.
10. **Verify final state**: read with a fresh connection and check the invariant.
11. **Cleanup**: roll back open transactions, close connections, and reset the fixture.
12. **Iterate under control**: change one variable at a time to compare isolation levels or update strategies.

## 18. Checklist for a Reproducible Concurrency Test

- [ ] Two independent connections/database sessions exist.
- [ ] Initial data is deterministically created or reset.
- [ ] Isolation level of each session is explicitly set and recorded.
- [ ] Snapshot is established prior to the read checkpoint when required by the scenario.
- [ ] Each synchronization point corresponds to a verifiable event.
- [ ] Fixed sleeps are never used as proof of execution order.
- [ ] Timeouts exist on all latches, barriers, and wait operations.
- [ ] Error propagation exists between tasks to avoid infinite waits.
- [ ] Lock waits are confirmed via DBMS diagnostic tools when needed.
- [ ] A trace is recorded by session and transaction.
- [ ] Commit/rollback outcomes and final data state are checked.
- [ ] Open transactions are rolled back, connections closed, and fixtures cleaned after the test.
- [ ] Executed on the exact DBMS/version/configuration being validated.

Controlling execution order with synchronization points turns an unpredictable race condition into a reproducible transaction schedule. When both sessions are paused at the right moments, testers can prove that both read the same state, that one writer holds a lock, or that one transaction established its snapshot before another committed. Use latches/barriers for the test harness, DBMS lock views to verify true state, and traces to capture causal ordering. Results are trustworthy only when verified across two independent sessions, transactions are properly cleaned up, and final state is checked against the business invariant.
