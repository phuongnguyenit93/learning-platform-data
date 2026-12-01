# Minimizing a Failing Execution Schedule into a Minimal Test Case

When a concurrency bug appears, logs typically show numerous interleaved requests, threads, SQL statements, and transactions. One run may fail while the next passes simply because thread scheduling shifted. To understand and prevent the bug, you must reduce that noisy schedule into a **minimal reproducible concurrency test**.

Schedule minimization is the process of stripping away unnecessary operations, transactions, rows, and environmental factors while preserving the ordering relationships that trigger the bug. The desired outcome is a compact test running over multiple real connections, controlling key intersection points, and failing under the same meaningful condition.

Most importantly, preserve the **concurrency root cause**. If the bug happens because `T1` read before `T2` wrote and then `T1` wrote based on the stale read, the minimized test must preserve that exact ordering. Blindly deleting SQL lines until the test "looks simple" can accidentally eliminate the race condition or introduce a completely different bug.

## 1. What Is an Execution Schedule?

An execution schedule describes the ordering of operations across multiple transactions. Operations within a single transaction keep their program order, while operations across distinct transactions can interleave.

Suppose two transactions concurrently read and update a balance:

```text
T1: BEGIN
T1: READ balance = 100
T1: compute newBalance = 110
T1: WRITE balance = 110
T1: COMMIT

T2: BEGIN
T2: READ balance = 100
T2: compute newBalance = 80
T2: WRITE balance = 80
T2: COMMIT
```

If executed sequentially as shown, `T2` might read `T1`'s committed value and compute from `110`. Yet a buggy schedule can interleave them:

```text
T1: BEGIN
T1: READ balance = 100

T2: BEGIN
T2: READ balance = 100

T1: WRITE balance = 110
T1: COMMIT

T2: WRITE balance = 80
T2: COMMIT
```

Both transactions compute from `100`; `T1`'s update gets overwritten. If the two intents were `+10` and `-20`, the right combined balance is `90`, yet the buggy schedule leaves `80`.

In compact notation:

```text
T1: R(x) ---------------- W(x=110) -- C
T2:       R(x) ---------------------- W(x=80) -- C
```

Here `R` is read, `W` is write, and `C` is commit. An execution schedule represents actual runtime order; it is not necessarily the order intended by test code lacking explicit synchronization.

## 2. Distinguish the Failing Schedule from Failure Symptoms

A minimized test needs an exact definition of what counts as failure. Symptoms can include:

- Final state violates an invariant, such as final balance not reflecting both accepted updates.
- Two transactions update the same version and both report success.
- Two workers claim the same job or process the same order simultaneously.
- A transaction reads uncommitted data from another transaction.
- A transaction blocks beyond the configured timeout.
- The database detects a deadlock or serialization failure.
- A read schedule produces a data combination that never existed consistently.
- A transaction is rejected, yet the application still triggers side effects.

Never define the oracle naively as "the test throws an exception". An exception can be an expected outcome, such as an optimistic lock conflict or deadlock victim. Define the exact contract:

| Scenario | What the Oracle Should Check |
|---|---|
| Lost update | Final value must reflect all accepted updates. |
| Optimistic locking | For the same expected version, at most one transaction updates successfully. |
| Pessimistic locking | Second transaction must wait or time out per config until the lock releases. |
| Deadlock | One transaction is chosen as victim, the surviving transaction proceeds, and final data remains valid. |
| Unique constraint race | Only one row with that unique key commits. |
| Write skew | Final state must not violate cross-row invariants. |
| Retry | Entire transaction re-runs per policy without duplicating side effects. |

The oracle should verify each worker's outcome, exceptions or row counts, final database state, and critical side effects like history/outbox tables. Checking thread states or wait durations alone does not prove correctness.

## 3. Start from Evidence of a Failing Run

Before minimizing, capture enough evidence to know which schedule actually occurred. A vague report like "occasionally deadlocks" lacks enough detail for targeted reproduction.

Collect the following details:

1. **Database and version:** engine, version, storage engine/table type, row versioning settings, and relevant options.
2. **Transaction context:** isolation level, autocommit, transaction boundaries, and timeouts.
3. **Session identity:** each worker's connection/session ID.
4. **Statements:** exact SQL, bind values, call sequence, and row counts.
5. **Timestamps:** transaction begin, reads, write/lock requests, commit/rollback, and error arrival.
6. **Lock/wait evidence:** lock modes, resources, owners, waiters, blocking sessions, or deadlock graphs if available.
7. **Input data:** initial rows and values involved in the failure.
8. **Outcomes:** final state, per-transaction errors, and emitted side effects.

You do not need to log sensitive payloads. Use synthetic IDs, anonymized values, and keep only columns affecting concurrency behavior. However, never drop fields involved in predicates, indexes, constraints, or business decisions if doing so alters the lock footprint.

### Use Trace IDs and Transaction Labels

Give every worker a clear name such as `worker-A`, `worker-B`, a request ID, or correlation ID. Attach labels to logs and test output so SQL statements map cleanly to each transaction.

Example schedule table:

| Observed Order | Worker | Session | Transaction | Operation | Result |
|---:|---|---|---|---|---|
| 1 | A | 81 | T1 | `BEGIN` | OK |
| 2 | A | 81 | T1 | Read account 10 | `100` |
| 3 | B | 94 | T2 | `BEGIN` | OK |
| 4 | B | 94 | T2 | Read account 10 | `100` |
| 5 | A | 81 | T1 | Write `110` | OK |
| 6 | B | 94 | T2 | Write `80` | OK |
| 7 | A/B | ... | ... | Commit | Both succeeded |

This table is illustrative. For deadlocks, also record held and waited-for resources; log order across threads may not reflect the exact lock-grant order inside the database. Use database wait metadata or deadlock graphs to verify.

## 4. Preserve Happens-Before Relationships

When minimizing a schedule, preserve required ordering edges and the intersection points that trigger the bug.

**Happens-before** means one operation must occur before another. In tests, this relationship comes from:

- Statement order inside a single transaction.
- One worker signaling it finished reading before another worker may write.
- One transaction acquiring a lock before another transaction requests it.
- One commit completing before another transaction reads committed state.
- A message persisting to the database before a consumer ACKs.

For example, a lost-update test must preserve two intra-transaction edges:

```text
T1: READ(x)  happens-before  T1: WRITE(x)
T2: READ(x)  happens-before  T2: WRITE(x)
```

and enforce overlap so that:

```text
T1: READ(x)  happens-before  T2: WRITE(x)
T2: READ(x)  happens-before  T1: WRITE(x)
```

Both transactions read before either writes. A barrier placed after both reads directly encodes this relationship.

Conversely, if a deadlock test needs `T1` holding lock A and `T2` holding lock B before requesting the remaining lock, the barrier must sit after both first lock acquisitions. Placing a barrier after the second lock request is wrong: one worker will block and never reach the barrier.

## 5. Decouple the Execution Schedule from Random Timing

A failing run may happen simply because the OS scheduler chanced upon the right thread interleaving. Good minimization replaces timing luck with explicit synchronization checkpoints.

Never use:

```java
Thread.sleep(100);
```

to assume the other transaction finished reading or acquired a lock. Sleep durations do not establish happens-before relationships between two operations. Fast/slow CI machines, CPU load, and schedulers alter outcomes.

Instead, use:

- `CountDownLatch` to signal a worker reached a specific milestone.
- `CyclicBarrier` to force a group of workers to cross a checkpoint together.
- `Phaser` for multi-phase schedules.
- `Semaphore` to cap how many workers proceed.
- `Future.get(timeout, unit)` to wait for outcomes with a bounded deadline.

Minimized lost-update example:

```java
CyclicBarrier bothRead = new CyclicBarrier(2);

// Inside each worker, after SELECT and closing ResultSet:
BigDecimal oldValue = readBalance(connection);
bothRead.await(5, TimeUnit.SECONDS);
writeAbsoluteBalance(connection, oldValue.add(delta));
```

A barrier only works when each worker uses its own connection and keeps its transaction open. If `readBalance` runs in autocommit mode and returns the connection to the pool before writing, the test no longer preserves the transaction boundaries of the described schedule.

## 6. Minimize One Dimension at a Time

Never delete multiple transactions, tables, and statements all at once—if the bug stops reproducing, you will not know which removal eliminated the root cause. Shrink one dimension at a time and re-run the oracle after each step.

### Reduce Transaction Count

Start with all transactions involved in the failure. Try removing transactions not participating in the wait cycle or not touching the invariant. If the bug still reproduces, those transactions are unnecessary for the minimal test.

For instance, a deadlock graph may involve five transactions while the cycle consists only of `T1`, `T2`, and `T3`. Try removing `T4` and `T5` first. If the bug persists, keep three transactions in the test. Never assume every deadlock requires only two transactions; cycles can involve three or more.

### Reduce Statement Count

Inside each transaction, remove one statement at a time and re-run the test. Keep statements that acquire or hold locks, read decision inputs, write data, or end transactions. Logging queries, display reads, and unrelated operations can be dropped.

For every statement considered for removal, ask:

- Does it acquire or release a lock?
- Does it touch an index entry or fire a constraint/trigger?
- Does it affect the snapshot or transaction state?
- Does it produce a value used in later calculations?
- Does it change table/row access ordering?

Even an innocent-looking `SELECT` meant for logging can establish a snapshot or alter lock ordering in some engines. Never delete based on naming alone; verify its actual role.

### Reduce Row Count and Fixture Data

Shrink fixtures to the minimal rows needed to trigger the bug. A two-row deadlock may need only rows A and B. A unique conflict may need only one unique key and two transactions inserting the same value. Write skew needs enough rows to express the cross-row invariant.

Preserve:

- Values referenced in `WHERE` predicates.
- Columns belonging to used indexes.
- Relevant primary keys, unique keys, and foreign keys.
- Source statuses and business preconditions.
- Data types, collations, or `NULL` values when they affect semantics.

You can replace complex domain data with simple values like `id = 1`, `balance = 100`, yet never drop schemas or indexes that contribute to the cause.

### Reduce Auxiliary Threads and Workers

A 20-worker test can often shrink to 2 or 3 workers if only that many participate in the failure cycle. Distinguish business workers from observer workers, however. An observer may require a third connection to query lock metadata; removing it might still reproduce the bug while robbing you of proof the database blocked.

### Reduce Delays and Timeouts

Long timeouts can be shortened so tests run faster, provided they are not so tight that they abort a valid schedule before the database detects the conflict. Separate clearly:

- Barrier timeout: time waiting for other workers to reach the sync point.
- Pool acquisition timeout: time waiting to borrow a connection.
- Lock timeout: time waiting on a locked resource.
- Statement/query timeout: SQL execution bound.
- Test deadline: overall limit for the entire test case.

A test timing out on pool exhaustion does not prove a database deadlock. A test timing out at a barrier missing a participant is not a transaction bug either.

## 7. Delta Debugging: Controlled Binary Elimination

Delta debugging splits an input or operation sequence into chunks, tries removing a chunk, and checks whether the bug still reproduces.

Simple workflow:

1. Save a reproducible failing schedule.
2. Partition the operation list into groups.
3. Drop one group and re-run the test.
4. If the bug still reproduces, keep the smaller version.
5. If the bug disappears, restore that group and try another group or split smaller.
6. Repeat until no further operations can be dropped while preserving the failure.

For example, suppose a transaction has 16 statements. Try dropping the second half, then the first half, then smaller slices. In concurrency, however, both inputs and ordering relations matter. When dropping an operation, check whether doing so shifts the relative order of remaining operations.

A schedule can be modeled as a sequence of events:

```text
e1 = T1 BEGIN
e2 = T1 READ(A)
e3 = T2 BEGIN
e4 = T2 READ(A)
e5 = T1 WRITE(A)
e6 = T1 COMMIT
e7 = T2 WRITE(A)
e8 = T2 COMMIT
```

Delta debugging removes optional events while preserving intra-transaction order. If removing `e2` stops `T1` from computing off the stale snapshot, the test no longer reproduces the same bug.

### Do Not Confuse "Minimal" with "Fewest Lines"

A minimal test does not necessarily have the fewest lines of code. It is a test from which no component can be removed while keeping the exact failure condition and oracle intact. A few extra lines of setup or barriers may be essential to make the schedule repeatable even though they never appeared in production.

## 8. Keep the Database Environment Constant While Minimizing

Concurrency bugs often depend on database implementation details. Simplifying a test by changing the engine, isolation level, or indexes can make the bug vanish simply because you changed the system under test.

Preserve or record:

- Database engine and version.
- Per-transaction isolation levels.
- Autocommit and transaction boundaries.
- Relevant schemas, indexes, constraints, and triggers.
- Data types and collations of predicate columns.
- Driver and connection pool settings affecting behavior.
- Row versioning, gap locks, predicate locks, or relevant engine flags.

For instance, an InnoDB deadlock involving gap locks may disappear if you change isolation level or add an index. That is useful when designing a fix, not a neutral minimization step. The minimal reproducer must keep the conditions producing those gap locks.

Similarly, an H2 test cannot substitute for PostgreSQL, MySQL InnoDB, or SQL Server when validating exact lock semantics. Minimize the harness code, not the DBMS behaviors contributing to the bug.

## 9. Example: Minimizing a Lost Update Bug

Suppose a real system has many tables, audits, caches, messages, and 8 workers. Logs show two requests updating the same account. Minimize step by step.

### Step 1: Define the Invariant

Two commands are `+10` and `-20`. If both are accepted, final balance must be `90` given initial `100`.

### Step 2: Keep Only the Two Involved Transactions

Drop workers not touching this account. Keep `T1` and `T2`, each on its own connection.

### Step 3: Keep the Read and Write Causing the Race

Reduce SQL to:

```sql
SELECT balance FROM accounts WHERE id = 1;
UPDATE accounts SET balance = :computedValue WHERE id = 1;
```

Keep the application logic computing `computedValue` from the read value. Do not replace it with `balance = balance + :delta`, because that eliminates the very read-modify-write pattern causing the lost update.

### Step 4: Control the Schedule with a Barrier

```text
T1 reads 100 ----+
                 +---- barrier ---- both allowed to write
T2 reads 100 ----+
```

After the barrier, T1 writes `110` and T2 writes `80`. No `sleep` or heavy load is needed to trigger the race.

### Step 5: Keep the Oracle

Read via a fresh connection after both transactions finish. The test fails if both updates were accepted yet the final value does not equal `90`.

### Step 6: Build a Verification Test for the Fix

Replace the absolute update with:

```sql
UPDATE accounts
SET balance = balance + :delta
WHERE id = 1;
```

Keep the exact same two connections and barrier. Expected outcome is `90`. The verification test proves changing the SQL fixes the lost-update pattern in this case.

## 10. Example: Minimizing a Deadlock

Suppose a production deadlock occurs in a multi-table use case, and the deadlock graph reveals a cycle involving only two transactions and two rows `A` and `B`.

The minimal schedule can be:

```text
T1: BEGIN
T1: UPDATE row A        -- holds X(A)

T2: BEGIN
T2: UPDATE row B        -- holds X(B)

T1: UPDATE row B        -- waits for T2
T2: UPDATE row A        -- waits for T1
```

Test harness:

1. Use two independent connections.
2. T1 locks row A; T2 locks row B.
3. Each worker signals a latch after acquiring its first lock.
4. Test runner waits for both latches.
5. Let T1 and T2 request the remaining lock.
6. Wait for the database to select a victim within a finite timeout.
7. Verify the surviving transaction completes after the victim rolls back.

Do not assert a specific worker is always the victim. Never place a barrier after the second UPDATE because one worker will block and never reach it. When minimizing from a deadlock graph, keep indexes or foreign keys if the contended resource is actually an index key rather than solely a row lock.

## 11. Example: Minimizing Write Skew

Suppose the rule is keeping at least one doctor on call. Two transactions both read two on-call rows, then each turns off a different row.

```text
Initial: doctor A = on_call, doctor B = on_call

T1: reads COUNT(on_call) = 2
T2: reads COUNT(on_call) = 2
             barrier
T1: UPDATE doctor A -> off_call
T2: UPDATE doctor B -> off_call
T1: COMMIT
T2: COMMIT

Result: nobody on call
```

To minimize, you can strip unrelated tables and keep only two doctor rows. Yet you cannot drop either row or drop the aggregate check query, because doing so removes the cross-row invariant and read-write dependency causing write skew.

The oracle must verify `COUNT(*) WHERE on_call = TRUE >= 1` after both transactions finish. If the goal is proving Serializable prevents write skew, run the identical schedule under the engine's Serializable level and confirm at least one transaction aborts or final state preserves the invariant.

## 12. Minimizing a Blocking or Timeout Bug

If the bug is requests waiting too long, first classify where they are waiting:

- Waiting to borrow a connection from the pool.
- Waiting on a database lock.
- Waiting on an application barrier/latch.
- Waiting on I/O or network.
- Waiting in a thread scheduler or executor queue.

Never reduce pool exhaustion into a "database lock timeout". The two have different causes and different fixes.

To build a minimal blocking test:

1. Transaction A acquires a lock on the target row or range.
2. A holds its transaction open using a controlled latch.
3. Transaction B on another connection requests a conflicting lock.
4. Observer confirms B is waiting on A's exact resource.
5. A commits or rolls back.
6. B proceeds or times out per policy.

If the test checks only that B's `Future` has not completed, add proof that B actually entered the database and is waiting on a lock. If B hasn't even acquired a connection yet, the test is testing the pool rather than database blocking.

## 13. Keeping Minimal Environment Conditions

A minimal test still needs enough environment fidelity to reproduce the same semantics:

| Component | What to Keep | What Can Be Removed |
|---|---|---|
| Database | Exact engine/version under test | Unrelated auxiliary services |
| Schema | Tables, columns, indexes, constraints, and triggers involved in the bug | Tables outside the access path or invariant |
| Data | Minimal row count and values triggering the predicate | Unrelated historical data |
| Transaction | Isolation, autocommit, begin/commit/rollback | Steps unrelated to the failing schedule |
| Connection | One connection per independent transaction | Connections from uninvolved workers |
| Synchronization | Barriers/latches enforcing exact ordering edges | Unnecessary sleeps and random load |
| Oracle | Meaningful database outcomes and errors | Logs/metrics unnecessary for pass/fail (can keep for diagnostics) |
| App infra | Pool with enough connections and required transaction manager | Caches, UI, gateways if unrelated to the bug |

If an index or constraint contributes to the cause, it is part of the minimal schema and must not be dropped just to simplify the table. If the connection pool is not the cause, you can replace the production pool with a small test pool as long as it grants enough concurrent connections.

## 14. Distinguish Test Minimization from Bug Fixing

While minimizing a schedule, you may test hypotheses to confirm the root cause: adding a conditional update, reordering locks, enabling Serializable, or adding a unique constraint. Keep two versions separate:

- **Reproducer:** the minimal test case still demonstrating the original bug.
- **Regression test:** a test running the same schedule or checking the same invariant to verify the new fix prevents the bug.

Never edit a reproducer until it stops reproducing the bug and conclude you understood the root cause. Keep a test that fails against the old implementation and passes against the fixed implementation whenever both versions can be tested.

Lost-update example:

| Version | Update Statement | Expected Outcome |
|---|---|---|
| Old reproducer | `SET balance = :computedFromOldRead` | Loses an update under the synchronized schedule. |
| New regression | `SET balance = balance + :delta` or optimistic version | Both updates apply, or one transaction is cleanly rejected. |

For deadlocks, a regression test can verify the new lock order eliminates the reproduced cycle while still handling deadlocks that could arise from other schedules.

## 15. Making Tests Stable in CI

A test that only passes on a developer's laptop is not enough. To eliminate flakiness:

- Use barriers/latches instead of sleep.
- Put timeouts on barriers, pool acquisition, queries, locks, and the overall test.
- Give workers and sessions clear names.
- Use isolated fixture IDs per test.
- Commit fixtures before workers open transactions.
- Size the pool with enough connections for all workers and observers.
- Run on a database engine/version matching the target environment.
- Clean up transactions and connections on all paths, including assertion failures.
- Capture lock graphs or wait metadata when a test times out or deadlocks.
- Never assert winner/victim ordering unless the engine guarantees that ordering.
- Run the test repeatedly to expose any remaining scheduler-dependent races.

You can run stress tests repeatedly once you have a minimal reproducer. Stress tests discover new failing schedules, while deterministic tests explain and lock them down. A small reproducer should clearly specify its sync points and oracle so every failure is explainable.

## 16. Schedule Minimization Checklist

When given a concurrency bug, follow this sequence:

1. **Pin down the symptom:** which invariant broke, which transaction failed, or which request blocked?
2. **Capture the schedule:** session IDs, SQL, transaction boundaries, isolation levels, lock/wait graphs, and initial data.
3. **Identify the cycle or race:** which read/write operations create dependencies, and which resources are contended?
4. **Build a multi-connection harness:** give each worker its own connection and transaction.
5. **Replace random timing with sync primitives:** place barriers/latches right at reads, lock acquisitions, or write requests.
6. **Define the oracle:** verify row counts, exceptions, final state, and side effects.
7. **Reduce transactions:** drop uninvolved workers while keeping every transaction in the cycle.
8. **Reduce statements:** remove unnecessary statements one by one, re-running after each change.
9. **Reduce fixtures/schema:** drop irrelevant rows/tables while keeping relevant indexes/constraints/predicates.
10. **Preserve environment:** keep the required engine, version, isolation, and settings.
11. **Verify repeatability:** run multiple times and confirm the identical error/failure condition.
12. **Create a regression test:** keep the old reproducer and verify the fix protects the invariant.

After each minimization step, keep the change only if the exact same bug still appears. If the bug disappears, restore what you removed and split smaller. Document environmental assumptions and constraints so others can reproduce it.

## 17. Common Mistakes

- **Deleting operations without checking ordering edges:** the test stops reproducing the original race.
- **Using sleep to force a schedule:** sleep never guarantees a worker finished reading or acquired a lock.
- **Sharing one connection across threads:** eliminates independent transactions.
- **Minimizing by switching database engines:** lock semantics change, making the bug vanish due to a different environment.
- **Dropping relevant indexes or constraints:** alters lock footprint and check order.
- **Using exceptions alone as the oracle:** risks mistaking expected errors for real bugs or vice versa.
- **Hardcoding deadlock victim identity:** victim selection is rarely a stable contract.
- **Omitting timeouts:** tests hang when a barrier lacks a participant or a transaction blocks on locks.
- **Dropping the observer and guessing database waits:** the worker might be waiting on the pool or executor.
- **Over-minimizing fixtures:** dropping a second row or predicate can eliminate write skew or range conflicts.
- **Fixing the reproducer while minimizing:** obscures which change actually made the bug disappear.
- **Running only once:** one lucky pass does not prove stability.

## 18. Conclusion

Minimizing a failing execution schedule means finding the smallest set of operations that preserves the concurrency dependencies and failure condition. Start by recording sessions, transactions, SQL, isolation levels, lock/wait evidence, and data state. Then convert random timing into a controllable schedule using barriers/latches with one real connection per transaction.

Shrink one dimension at a time: transaction count, statement count, fixture rows, and unrelated infrastructure. After each edit, re-run the same oracle and keep the reduction only if the failure still reproduces. Keep the engine, isolation level, indexes, constraints, and relevant happens-before edges intact. A strong minimal test case is repeatable, proves independent sessions participated, checks final state, and serves as a regression test once fixed. The goal is turning an elusive incident into a short, explainable schedule that runs automatically in CI.
