# Lock Conflicts, Deadlocks, and Progress Guarantees

When multiple requests or transactions access the same resource concurrently, the system needs coordination mechanisms to avoid overwriting data or producing invalid states. One transaction may hold a lock on a data row while another wants to read or update that row. If two operations are incompatible, one party must wait, be rejected, or be handled according to the system's concurrency control mechanism.

Waiting on locks is normal behavior in many systems. However, if transactions acquire resources in inconsistent orders, they can form a **deadlock**: each party waits for a resource held by another, and none can make forward progress on its own. Beyond deadlocks, systems can also encounter starvation (a request waits excessively long because other requests continually bypass it), livelock (parties continually react or retry without making useful progress), or severe lock contention that degrades completion capability.

Test design must verify both data correctness and forward progress. Tests need to construct controlled execution schedules, verify conflicts are handled per policy, detect deadlocks or timeouts, and prove the system can recover without leaving partial changes behind. This lesson explains how to distinguish these phenomena, model locks, and design reproducible concurrency tests.

After this lesson, learners can:

- Distinguish lock conflict, blocking, deadlock, starvation, and livelock.
- Explain basic lock types and compatibility principles.
- Read wait-for graphs to identify deadlock cycles.
- Pinpoint deadlock causes from resource acquisition order and transaction boundaries.
- Design tests for lock waits, lock timeouts, deadlock detection, and recovery.
- Test pessimistic locking, optimistic locking, and lost updates.
- Control execution schedules with barriers, latches, and independent connections.
- Verify safety, liveness, rollback, retry, and data integrity after contention.
- Trace results using transaction IDs, sessions, lock waits, and relevant logs.

## 1. Locks and lock conflicts

A lock is a mechanism that controls concurrent access to a shared resource. A resource can be a data row, page, table, file, in-memory object, key in a distributed lock service, or a business resource protected by a mutex/semaphore.

Example of two transactions concurrently updating an account balance:

1. T1 reads the balance.
2. T2 reads the same balance.
3. T1 computes and writes the new balance.
4. T2 writes based on the stale value.

Without locks or suitable version control, T2's update can overwrite T1's update. This is a lost update. Locks coordinate access or detect conflicts so the system handles them in a controlled way.

### 1.1. What is a lock conflict?

A lock conflict occurs when a transaction requests a lock that is incompatible with a lock currently held by another transaction. Depending on the system, the new request may:

- Wait until the lock is released.
- Be rejected immediately.
- Wait until a lock timeout and then fail.
- Cause a transaction to abort if a deadlock is detected.
- Be handled through optimistic concurrency rather than long lock waits.

A lock conflict is not synonymous with a deadlock. A transaction waiting on a lock can finish normally once the holding transaction commits or rolls back.

### 1.2. Simple lock conflict example

```text
T1: BEGIN
T1: UPDATE account A       -- holds write lock on A

T2: BEGIN
T2: UPDATE account A       -- must wait for T1

T1: COMMIT                 -- releases lock
T2: resumes UPDATE A
T2: COMMIT
```

Here T2 is blocked for a period of time, yet there is no wait cycle. Once T1 finishes, T2 proceeds. This is contention/blocking, not a deadlock.

### 1.3. Locks can apply at multiple levels

- **Row/key lock:** protects a single row or index key.
- **Page lock:** protects a data page containing multiple rows.
- **Table lock:** protects an entire table or most operations on it.
- **Range/predicate lock:** protects a key range or set of rows matching a predicate, depending on database and isolation.
- **Advisory/application lock:** logical lock provided by the application or database to guard business resources.
- **In-memory mutex/semaphore:** coordinates threads or tasks within a process.
- **Distributed lock:** coordinates across multiple instances via a shared service or store.

Scope and semantics vary by database, runtime, and configuration. Never assume a SQL statement always locks only one row; execution plans, indexes, isolation levels, and engines all influence lock scope.

## 2. Basic lock types and compatibility

Many databases support shared locks and exclusive locks. This is a generalized model; actual databases may include update locks, intention locks, key-range locks, or engine-specific modes.

### 2.1. Shared locks and exclusive locks

- **Shared lock (S):** allows multiple transactions to read a resource concurrently per that lock mode's semantics; typically incompatible with exclusive locks.
- **Exclusive lock (X):** grants exclusive write access; typically conflicts with both shared and other exclusive locks on the same scope.

Generalized compatibility matrix:

| Held lock \ Requested lock | Shared (S) | Exclusive (X) |
|---|---|---|
| Shared (S) | Usually compatible | Conflict |
| Exclusive (X) | Conflict | Conflict |

This matrix illustrates only two common modes. Consult the specific database's documentation for real behavior, especially regarding update locks, row versioning, and range locks.

### 2.2. Pessimistic locking

Pessimistic locking assumes conflicts may occur and locks the resource before or during the operation. For example, a database can use `SELECT ... FOR UPDATE` to lock a row before updating it.

```sql
BEGIN;

SELECT balance
FROM accounts
WHERE account_id = 'A-01'
FOR UPDATE;

UPDATE accounts
SET balance = balance - 100000
WHERE account_id = 'A-01';

COMMIT;
```

Tests must verify another transaction cannot perform a conflicting update in a way that breaks invariants before the lock is released. Also verify lock waits, timeouts, and completion once the first transaction ends.

### 2.3. Optimistic locking

Optimistic locking generally avoids holding exclusive locks for the entire processing duration. Instead, the system reads a version or timestamp and updates only if the version remains unchanged.

```sql
UPDATE accounts
SET balance = 900000,
    version = version + 1
WHERE account_id = 'A-01'
  AND version = 7;
```

If another transaction already updated the version, the statement updates 0 rows. The application must detect the conflict and return an error, re-read, or retry per contract.

Tests must verify two concurrent updates do not silently overwrite each other. Optimistic locking does not eliminate all locks; databases still acquire brief locks during writes.

### 2.4. Logical locks and distributed locks

Applications may lock by business key, such as `inventory:SKU-01`, so only one worker processes an item at a time. For distributed locks, consider:

- Lease/TTL and expiration timing.
- Owner tokens or fencing tokens.
- Network disconnects while holding the lock.
- Instances pausing longer than the lease duration.
- Two workers both believing they hold the lock.
- How locks are released if a process crashes.

TTL alone is insufficient to prove lock safety. If an old worker continues executing after lease expiration, fencing tokens or ownership checks at the write target may be necessary.

## 3. Blocking, deadlock, starvation, and livelock

These phenomena all relate to progress capability, yet have distinct causes and testing approaches.

| Phenomenon | Description | Progress made? | Test indicators |
|---|---|---|---|
| Blocking/lock wait | One operation waits for a lock held by another | Possible once lock is released | Request waits and finishes after holder commits/rolls back |
| Deadlock | Transactions form a cycle waiting for each other's resources | None in the cycle can progress independently | Database/runtime detects and aborts one side or breaks cycle |
| Starvation | One request is continually denied resources while others proceed | System progresses overall, but specific request may not | One waiter exceeds bounds while others keep getting served |
| Livelock | Parties continually change state, yield, or retry without completing work | Activity occurs without useful progress | Repeated retries/aborts without reaching terminal completion |

### 3.1. Blocking is not always a defect

A transaction waiting a few milliseconds on a lock may be normal behavior. It becomes a problem when:

- Wait duration exceeds the SLA or configured timeout.
- Locks are held long due to non-terminating transactions.
- Critical requests cannot complete.
- Waiter queues grow and exhaust connection/thread pools.
- Contention pushes throughput below acceptable levels.

Tests must evaluate against committed bounds or agreed thresholds rather than treating every wait as a failure.

### 3.2. Deadlock

A deadlock is a situation involving a set of transactions or threads where each waits for a resource held by another member in the set, forming a cycle that cannot break without external intervention.

Example:

- T1 holds lock A and waits for lock B.
- T2 holds lock B and waits for lock A.
- T1 cannot proceed until T2 releases B.
- T2 cannot proceed until T1 releases A.

Databases usually include deadlock detection that chooses one transaction as a victim to roll back. Applications must handle this error properly, potentially retrying the entire transaction if safe.

### 3.3. Starvation

Starvation can happen when a lock manager or scheduler does not guarantee fairness, allowing a request to be continually overtaken by new arrivals or repeatedly lose access under contention. Other requests still finish, making the system appear healthy overall while a specific request makes no progress.

Testing starvation requires observing wait times of individual waiters and fairness policies. You cannot conclude starvation from one slow request alone; you need evidence that the request is persistently delayed while resources are granted to others.

### 3.4. Livelock

Livelock occurs when parties continually react to each other without finishing work. For example, two workers detect a conflict, both roll back and immediately retry on the exact same schedule, colliding repeatedly.

Backoff with jitter, retry limits, order arbitration, or resource-based locking can mitigate livelock. Tests must verify retries eventually make progress or fail observably rather than looping indefinitely.

## 4. Wait-for graphs and identifying deadlocks

A wait-for graph represents relationships between transactions waiting for locks and transactions holding the needed locks.

- Each node represents a transaction or execution context.
- Edge `T1 → T2` means T1 is waiting for a resource held by T2.
- A cycle in the graph indicates a deadlock in the corresponding locking model.

### 4.1. Two-transaction example

```mermaid
flowchart LR
    T1[T1 holds A, waits for B] --> T2[T2 holds B, waits for A]
    T2 --> T1
```

The cycle `T1 → T2 → T1` shows neither side can continue unless one transaction is aborted or a lock is released externally.

### 4.2. Three-transaction deadlock

```mermaid
flowchart LR
    T1[T1 waits for T2's resource] --> T2[T2 waits for T3's resource]
    T2 --> T3[T3 waits for T1's resource]
    T3 --> T1
```

Deadlocks are not limited to two transactions. Any longer cycle is still a wait cycle.

### 4.3. Using the graph for investigation

When a deadlock occurs, collect:

- Transaction/session IDs.
- Locked resources or rows/keys.
- Held locks and requested locks.
- Statements or operations at each node.
- Wait start times.
- Which transaction was chosen as the victim.
- Isolation level and execution plans if relevant.

Not every database exposes a direct wait-for graph in the same format. You may need to inspect deadlock reports, lock tables, or engine diagnostic logs.

## 5. Common causes of deadlocks

### 5.1. Accessing resources in opposite orders

T1 updates A then B; T2 updates B then A. If both transactions interleave, each can acquire one lock and wait for the other.

### 5.2. Transactions holding locks too long

A transaction acquires a write lock and then calls an external API or runs expensive processing before committing. Other transactions wait longer, increasing contention and deadlock likelihood.

### 5.3. Wider lock scopes than expected

Missing indexes, query plans, or isolation levels can cause a database to lock more rows or wider ranges than intended. Two seemingly unrelated queries can still conflict.

### 5.4. Reading then upgrading locks

Two transactions read with shared locks and then both try to upgrade to exclusive locks, creating an upgrade conflict. Some engines use update locks or other mechanisms to reduce this pattern.

### 5.5. Locking across multiple systems

An application may hold a distributed lock while waiting for a database lock, while another worker holds the database lock and waits for the distributed lock. Inconsistent acquisition order across different resource types can cause cross-system deadlocks.

### 5.6. Callbacks or lock re-entry

A callback invoking back into a lock-holding component, or a thread re-acquiring a non-reentrant lock, can self-deadlock or form cycles across locks. Understand the reentrant/non-reentrant semantics of the primitives in use.

## 6. Rules for reducing deadlocks

Design measures reduce deadlock likelihood, though they do not replace testing.

### 6.1. Acquire locks in a consistent order

If an operation must lock multiple resources, define a global order—for example, ascending by ID. Every code path should acquire locks in the same order.

```text
sort(resourceIds)
for each resourceId:
    acquire lock(resourceId)
```

If both T1 and T2 acquire A before B, one transaction may wait on the other, yet cycles caused by reverse ordering are eliminated within that rule's scope.

### 6.2. Keep transactions short

- Avoid network API calls while holding a transaction when avoidable.
- Never wait for user input or manual actions inside a transaction.
- Prepare data before opening a transaction when safe.
- Commit/roll back promptly once atomic work finishes.

### 6.3. Choose appropriate lock granularity

Do not lock wider than necessary. Use proper indexes, conditional statements, and optimistic locking when contention is low and business rules permit.

### 6.4. Bounded timeouts and retries

Timeouts prevent requests from waiting forever. Retries can recover from transient deadlocks, provided you:

- Retry the entire rolled-back transaction, never resume mid-way with unclear state.
- Bound retry attempts.
- Use backoff and potentially jitter.
- Retry only errors classified as transient.
- Ensure external side effects are idempotent or reconciled.

### 6.5. Monitor lock waits

Track lock hold duration, wait times, waiter counts, deadlock counts, timeout counts, and abnormally long transactions. These metrics reveal contention before widespread impact occurs.

## 7. Designing lock conflict and lock wait tests

Lock wait tests require at least two independent sessions/connections and control over when locks are acquired and released.

### 7.1. Scenario where one transaction holds a lock

1. T1 begins a transaction.
2. T1 updates row A and holds the lock.
3. T2 begins an independent transaction.
4. T2 attempts to update the same row A.
5. Verify T2 waits or is handled per lock conflict policy.
6. T1 commits.
7. Verify T2 resumes and finishes.
8. Re-read data to verify invariants.

### 7.2. Expected result

- T2 must not overwrite data in violation of rules.
- T2 waits until T1 releases the lock or returns a configured timeout.
- When T1 commits, T2 proceeds according to engine isolation and semantics.
- Final data reflects both operations in a permitted order.
- No unintended transactions or connections remain held.

### 7.3. Testing lock wait timeouts

A variant holds the lock longer than the configured lock wait timeout:

- T1 holds a lock on the resource.
- T2 requests a conflicting lock.
- T2's lock wait timeout expires.
- T2 receives a timeout error per contract.
- Transaction T2 rolls back or is marked appropriately.
- T1 can still commit/roll back.
- Afterward, a new transaction can access the resource.

Do not confuse database lock wait timeout with HTTP client request timeout. A client request may time out before the database lock timeout triggers; distinguish both timeout layers.

## 8. Designing controlled deadlock tests

Deadlock tests must establish a wait cycle deterministically. Use multiple sessions and synchronization mechanisms such as barriers/latches to control order, avoiding arbitrary `sleep` calls.

### 8.1. Cross-locking two-transaction scenario

Suppose there are two rows A and B:

```text
T1: BEGIN
T1: lock A

T2: BEGIN
T2: lock B

Barrier: confirm both T1 and T2 hold their first lock

T1: request lock B  -> waits for T2
T2: request lock A  -> cycle formed

Database: detects deadlock and picks a victim
Victim: rolls back
Survivor: acquires remaining lock and finishes
```

### 8.2. Sequence diagram

```mermaid
sequenceDiagram
    participant T1
    participant DB
    participant T2
    T1->>DB: BEGIN; lock A
    T2->>DB: BEGIN; lock B
    T1->>T1: Barrier: holds A
    T2->>T2: Barrier: holds B
    T1->>DB: request lock B
    Note over T1,DB: T1 waits for T2
    T2->>DB: request lock A
    Note over T1,T2: Wait cycle formed
    DB-->>T1: or T2: deadlock victim error
    Note over DB: Victim rolls back, surviving transaction proceeds
```

The database may pick either T1 or T2 as the victim. Tests should not assume a fixed victim unless the engine and configuration guarantee it.

### 8.3. Assertions for deadlock tests

- Deadlock is detected within the test deadline.
- At least one transaction receives a deadlock error or engine-equivalent outcome.
- The victim transaction leaves no partial updates behind.
- The surviving transaction finishes once locks are released.
- Final data satisfies all invariants.
- No lingering lock waits or hung connections remain after cleanup.
- Configured retries are bounded and eventually succeed or return a clear error.

Do not assert merely that "an exception occurred." An exception could come from another SQL error or an environment timeout. Verify error types and data state.

## 9. Controlling execution schedules with barriers and latches

Concurrency tests easily become flaky when relying on machine speed or `sleep`. Barriers and latches synchronize threads/sessions at predefined points.

### 9.1. Barrier

A barrier lets multiple threads wait at one point until all arrive. For instance, T1 and T2 both hold their first locks before proceeding to request the second locks.

### 9.2. Latch

A latch is typically used for one thread to signal an event or wait until a condition occurs. Useful signals include:

- `lockAcquired`: signals a transaction acquired its first lock.
- `bothReady`: signals both transactions are ready.
- `secondLockRequested`: signals one side began waiting on the second lock.
- `testFinished`: signals all workers finished so test cleanup can run.

### 9.3. Deadlock test pseudocode

```java
CountDownLatch bothHaveFirstLock = new CountDownLatch(2);
CountDownLatch startSecondLock = new CountDownLatch(1);

Future<Result> t1 = pool.submit(() -> transaction(() -> {
    lockRow("A");
    bothHaveFirstLock.countDown();
    await(startSecondLock);
    lockRow("B");
    updateAandB();
}));

Future<Result> t2 = pool.submit(() -> transaction(() -> {
    lockRow("B");
    bothHaveFirstLock.countDown();
    await(startSecondLock);
    lockRow("A");
    updateAandB();
}));

assertTrue(bothHaveFirstLock.await(BOUND, MILLISECONDS));
startSecondLock.countDown();

Result r1 = getWithinDeadline(t1);
Result r2 = getWithinDeadline(t2);
assertOneDeadlockVictimAndOneCompletion(r1, r2);
```

This is illustrative pseudocode. Adapt transaction helpers, timeouts, exception mapping, and connection pooling to your actual framework. Never share one connection across two concurrent transactions.

### 9.4. Preventing infinite test deadlocks

Every barrier, latch, future, and lock wait needs a finite timeout. If a worker fails to reach a barrier, the test must fail diagnostically and release threads/resources. Use `finally` or teardown hooks to roll back open transactions and close connections.

## 10. Verifying recovery after deadlocks

Deadlock detection is only half the story. The system must keep serving other requests and maintain data consistency.

### 10.1. Victim transaction

Verify:

- The victim transaction rolls back completely per engine semantics.
- No partial updates remain.
- The connection is reusable or evicted from the pool if broken.
- The application returns an identifiable error or handles retries.

### 10.2. Surviving transaction

Verify:

- The surviving transaction acquires the lock after the victim rolls back.
- It completes or aborts cleanly under subsequent conditions, never hanging indefinitely.
- Final data obeys invariants and permitted orderings.

### 10.3. Retrying after deadlock

If the application retries:

- Retry the entire transaction from the start.
- Do not reuse state computed from stale data without re-reading.
- Bound retry attempts.
- Use backoff so transactions do not collide repeatedly on the same schedule.
- External side effects must be idempotent or deferred until after commit.

Tests must verify execution counts, actual committed transactions, and final state—not just that a retry method was invoked.

## 11. Testing optimistic locking and lost updates

Optimistic locking typically detects conflicts via versions or compare-and-swap.

### 11.1. Two updates on the same version

Suppose a record has `version = 7`:

1. T1 reads version 7.
2. T2 reads version 7.
3. T1 updates with `version = 7`, succeeds, and increments to 8.
4. T2 updates with `version = 7`, no longer matches.

Expected result:

- Only one update is accepted at version 7.
- The other transaction receives a conflict or updates 0 rows mapped to an error.
- No silent lost update occurs.
- The client can re-read the new version and decide whether to retry per contract.

### 11.2. Optimistic locking tests

| Test ID | Scenario | Expected result |
|---|---|---|
| OPT-01 | Single writer with current version | Update succeeds, version increments |
| OPT-02 | Two writers with same version | One succeeds, one conflicts or matches sequential order |
| OPT-03 | Writer using stale version | Update rejected; newer data not overwritten |
| OPT-04 | Retry after conflict with new version | May succeed if data and rules remain valid |
| OPT-05 | Two requests writing identical values | Handled per version/idempotency semantics, not guesswork |

### 11.3. Do not confuse optimistic conflicts with deadlocks

An optimistic conflict occurs when an update no longer matches the expected version or compare-and-swap condition. A deadlock is a resource wait cycle. A system using optimistic locking can still experience brief database lock waits, but the two outcomes must be classified separately.

## 12. Testing starvation and fairness

Starvation is difficult to prove with one short test because it requires observing multiple requests over time and knowing the locking policy.

### 12.1. Basic scenario

- Waiter W requests a lock and waits.
- Other requests continually acquire and release the lock.
- The system keeps completing new requests, yet W is not served within an acceptable deadline.

### 12.2. Things to determine

- Does the lock manager promise FIFO or fairness?
- Are new requests allowed to bypass older waiters?
- Do priorities or deadlines alter ordering?
- Is there a wait-time bound per request?
- Does the system cancel or boost priority for long-waiting requests?

Do not assert fairness if the database or lock primitive does not promise it. When no FIFO guarantee exists, focus tests on timeouts, progress bounds, and ensuring no request hangs indefinitely against policy.

### 12.3. Measuring wait time

Record when a request starts waiting, when it acquires the lock, and total elapsed time. Use a monotonic clock to measure elapsed time. Evaluating wait-time distributions under load requires multiple samples; one run is insufficient to judge system-wide fairness.

## 13. Testing livelock and retry storms

Livelock can emerge when multiple workers retry conflicts in lockstep. The system stays continuously active, yet work fails to finish.

### 13.1. Symptoms

- The same requests repeatedly abort/retry.
- Retry counts climb while successful transaction counts do not grow proportionally.
- Workers continually yield or flip states.
- CPU/network/logs spike without business state advancing.

### 13.2. Bounded retry test

- Inject conflicts for the first few attempts.
- Verify the application retries per policy.
- Verify backoff and retry limits exist.
- Once conflicts stop, the operation completes.
- When retries exceed the limit, return a clear error with no partial transaction left behind.
- Verify no duplicate effects occurred.

### 13.3. Backoff and jitter

Backoff increases wait duration between retries; jitter adds randomness so workers do not synchronize retries simultaneously. Tests can use a controlled random source or fake scheduler to verify wait intervals without waiting long real-time durations.

Do not assert a fixed jitter sequence if the seed is uncontrolled. Instead, verify values fall within configured bounds and total retries do not exceed limits.

## 14. Lock timeouts, deadlock timeouts, and request timeouts

Timeouts can fire at multiple layers and should not be lumped into a single generic failure.

| Timeout | Scope | Meaning |
|---|---|---|
| Lock wait timeout | Database or lock manager | Waiting for a lock exceeded limit |
| Deadlock detection/timeout | Database/runtime | Cycle detection or wait threshold per engine |
| Transaction timeout | Transaction framework/database | Transaction ran longer than permitted |
| Query timeout | Single query | Query failed to finish within deadline |
| HTTP/client timeout | Client or gateway | Client did not receive a response in time |
| Distributed lock lease | Lock service | Lock ownership expired |

### 14.1. Timeout ordering

If an HTTP client times out after 2 seconds while the database lock wait timeout is 5 seconds, the client may disconnect before the database finishes waiting. The server may still be processing, or the transaction may need cleanup. Test cancellation and rollback after client disconnect.

### 14.2. What timeout tests must verify

- The expected timeout layer triggers.
- Error codes/messages map accurately.
- Transactions roll back or cancel per semantics.
- Connections/threads/locks are released.
- Subsequent requests can use the resource.
- Retries create no duplicate effects.

## 15. Distributed locks and lease expiration

Distributed locks coordinate access across multiple instances. Because networks and processes can pause, "having acquired a lock" does not guarantee the worker retains the lock throughout execution.

### 15.1. Lease expiration risk

1. Worker A acquires a lock with a 5-second lease.
2. A pauses longer than 5 seconds.
3. The lease expires.
4. Worker B acquires a new lock and updates the resource.
5. A resumes with stale lock information and overwrites B's data.

If the system checks the lock only at start without protecting writes, two workers can execute the same work concurrently.

### 15.2. Fencing tokens

A fencing token is a monotonically increasing number issued on each ownership grant. The target resource accepts operations only if the token is newer than previously processed tokens. An old worker with a lower token is rejected even if it resumes after lease expiration.

Tests must:

- Acquire a token for A and delay A.
- Let A's lease expire and have B acquire a newer token.
- Have B write successfully.
- Have A resume and attempt to write with its old token.
- Verify the resource rejects A's write and preserves B's state.

### 15.3. Lock release tests

- Valid owner releases the lock.
- Another owner cannot release someone else's lock.
- Once a lease expires, the lock can be re-issued per policy.
- Process crashes do not leave locks held permanently when leases are promised.
- Repeated release calls do not corrupt a new owner's lock.

## 16. Isolation levels and lock behavior

Isolation levels affect how concurrent transactions read and write data. Level names may look similar while detailed behavior and enforcement differ across databases.

Commonly referenced levels:

- Read Uncommitted.
- Read Committed.
- Repeatable Read.
- Serializable.

Some databases use MVCC/row versioning to reduce read-write blocking; some scenarios still require write locks or range locks. Run tests on engines and configurations close to production.

### 16.1. Do not infer purely from isolation level names

Do not assume Repeatable Read prevents phantoms identically across every engine, or that Serializable exhibits identical timeout/deadlock behavior everywhere. Check actual engine semantics and settings.

### 16.2. Isolation test matrix

| Scenario | What to observe |
|---|---|
| T1 reads, T2 updates and commits, T1 reads again | Whether new value is visible per isolation |
| T1 queries range, T2 inserts matching row | Whether phantom or range conflict occurs per guarantee |
| Two transactions update the same row | Blocking, conflict, or serialization failure |
| Two transactions update different rows violating shared invariant | Whether write skew is prevented per configuration |
| Transaction reads uncommitted data | Whether dirty reads are permitted |

Tests must have concrete expected results tied to the selected database/version/configuration.

## 17. Progress capability and liveness

Correctness is not only about accurate final data; requests must also be able to complete under committed system conditions.

### 17.1. Safety and liveness

- **Safety:** bad things never happen—for instance, no overselling, no double debit, no two exclusive owners violating contract.
- **Liveness:** good things eventually happen—for instance, waiters acquire locks, transactions complete or fail cleanly within bounds.

A test checking only safety can miss indefinitely hung requests. A test checking only liveness can pass while data is corrupted. Test both.

### 17.2. Defining progress bounds

Example:

```text
When the blocking transaction commits within the configured window,
the waiting transaction must either complete or return a defined conflict
within the request deadline.
```

Actual time bounds must derive from SLAs, configured timeouts, or agreed test thresholds. Never pick an arbitrary number and treat it as a product commitment.

### 17.3. Never wait indefinitely in tests

Every future, barrier, latch, lock acquisition, and request needs a finite timeout. On timeout, collect thread dumps, session states, or lock diagnostics if supported, then clean up so the test suite does not stall.

## 18. Designing reproducible concurrency tests

Concurrency tests become flaky when relying on random timing or fixed sleeps.

### 18.1. Principles

- Use an independent connection per transaction.
- Use isolated data per test run.
- Control ordering with barriers/latches/semaphores.
- Set finite timeouts on every wait point.
- Confirm target state is reached before advancing steps.
- Log transaction IDs, session IDs, resource IDs, and timestamps.
- Clean up transactions and workers in `finally`.
- Run tests repeatedly to uncover instability, but never use repetition as a substitute for synchronization.

### 18.2. Avoid sleep as a synchronization mechanism

`sleep(100)` does not guarantee another thread acquired a lock; it merely delays the current thread. Faster machines behave differently from slower ones, causing tests to trigger deadlocks only sporadically.

Instead, use explicit signals:

- Worker signals it opened a transaction.
- Worker signals it acquired the first lock.
- Test awaits both workers ready.
- Test releases the second lock acquisition step.
- Test observes wait or deadlock states via diagnostics.

### 18.3. Test resource limits

- Connection pools must have enough connections for all concurrent transactions.
- Thread pools must not be so small that barrier-waiting tasks starve remaining tasks.
- Lock and transaction timeouts must be long enough to observe behavior without stalling the suite.
- Every test must clean up data and release locks even when assertions fail.

## 19. Comprehensive example: testing two money transfer transactions

Suppose accounts A and B have initial balances of 1,000,000 and 800,000 respectively. Two transfer requests go in opposite directions:

- T1: transfer 100,000 from A to B.
- T2: transfer 50,000 from B to A.

If code acquires locks in source-then-destination order, T1 locks A before B while T2 locks B before A. This creates deadlock conditions.

### 19.1. Invariants

- Neither account becomes negative if overdraft is forbidden.
- Each successful transfer has one matching debit and credit.
- Total balance across accounts is conserved if there are no fees.
- Aborted transactions leave no partial debits or credits.
- Retries do not create duplicate transfers.

### 19.2. Scenario

1. Create both accounts and snapshot balances.
2. Open two connections.
3. T1 locks A; T2 locks B.
4. Synchronize using a barrier.
5. T1 requests B; T2 requests A.
6. Wait for deadlock detection or lock manager outcome.
7. Verify one transaction may abort while the other completes.
8. If the application retries, verify bounded, safe retries.
9. Re-read both accounts and the transfer ledger.

### 19.3. Expected result

Both transfers do not necessarily have to succeed on the first attempt if the database aborts one due to deadlock. Expected results must follow retry policy:

- Without retry: one transfer succeeds, the other returns conflict/deadlock; balances and ledger reflect only committed transactions.
- With retry: after a successful retry, both complete; total balance remains conserved and each transfer appears once.
- In both cases: no partial changes from the victim transaction.

## 20. Failure matrix for lock conflicts and progress

| Test ID | Scenario | Outcomes to verify |
|---|---|---|
| LOCK-01 | Two shared locks on same resource | Both read if lock mode permits |
| LOCK-02 | Shared lock and exclusive lock | One waits or is rejected per engine |
| LOCK-03 | Two exclusive locks on same resource | Coordinated; no illegal overwrite |
| LOCK-04 | T1 holds lock then commits | T2 resumes within bounds |
| LOCK-05 | T1 holds lock then rolls back | T2 resumes and reads accurate state |
| LOCK-06 | T2 exceeds lock wait timeout | T2 gets proper error; connection cleaned up |
| DEAD-01 | T1 locks A waits B; T2 locks B waits A | Deadlock detected or handled per engine |
| DEAD-02 | Victim transaction aborted | No partial updates |
| DEAD-03 | Surviving transaction continues | Commits and releases locks |
| DEAD-04 | Retry after deadlock | Bounded retries, no duplicate side effects |
| OPT-01 | Two writers on same version | One conflict detected; no lost update |
| STARVE-01 | Waiter waiting under contention | Meets declared progress/fairness guarantees |
| LIVE-01 | Multiple workers retry after conflict | No infinite retries; finishes or fails clearly |
| DIST-01 | Lease expires, old worker resumes | Fencing token stops old worker from overwriting |

## 21. Concurrency test case template

```markdown
## Test ID: DEAD-01

- Requirement/Invariant ID:
- Component/database/version:
- Isolation level:
- Lock type and resource scope:
- Progress/deadline requirement:

### Preconditions
- Resource A and B initial state:
- Connection/session T1:
- Connection/session T2:
- Pool/thread capacity:

### Controlled schedule
1. T1 begins and acquires A.
2. T2 begins and acquires B.
3. Both signal first-lock-acquired.
4. Release barrier for second lock requests.
5. Capture lock wait/deadlock diagnostics.

### Expected result
- Deadlock victim behavior:
- Surviving transaction behavior:
- Rollback/commit state:
- Retry policy:
- Final data invariants:

### Evidence
- Transaction/session IDs:
- Lock wait graph/report:
- Error codes:
- Timing and deadline:
- Before/after data snapshot:
- Cleanup result:
```

## 22. Common mistakes

**Calling every lock wait a deadlock.** A single lock wait can finish when the holder commits or rolls back. A deadlock requires a wait cycle.

**Asserting only an exception in deadlock tests.** Exceptions may come from timeouts or unrelated SQL errors. Verify error codes, victim, rollback, and final state.

**Assuming a fixed transaction is always the victim.** Databases may choose victims by rollback cost or internal heuristics. Tests should verify one transaction aborts when the contract requires detection without pinning victim identity.

**Using sleep to construct concurrent schedules.** Sleeps do not guarantee lock acquisition order. Use barriers/latches and verify state step by step.

**Sharing one connection for two transactions.** That does not simulate two independent sessions and invalidates the test's nature.

**Not inspecting data after rollback.** A transaction might leave partial changes or out-of-transaction side effects. Re-read all related data.

**Retrying only part of an aborted transaction.** After a deadlock or serialization failure, you typically must re-run the whole unit of work from the beginning per contract.

**Unbounded retries.** Retry storms can turn conflicts into livelocks. Enforce limits, backoff, and clear final outcomes.

**Ignoring lock scope.** A query might lock multiple rows or ranges depending on indexes and isolation. Inspect plans/diagnostics on the real engine.

**Not checking fairness or progress bounds.** Tests might pass on data while requests hang indefinitely. Add deadlines and observe waiters.

**Treating lease-based distributed locks as automatically safe.** Old workers can resume after leases expire. Use fencing or write-time ownership checks when risk demands.

## 23. Review checklist for lock and progress tests

- Have shared resources and lock scopes been identified?
- Are lock modes and compatibility understood for the real engine?
- Does the test distinguish lock conflict/blocking from deadlock?
- Are normal lock waits, holder commit/rollback, and lock timeouts tested?
- Does the deadlock test deterministically create a wait cycle?
- Are barriers/latches used instead of arbitrary sleeps?
- Does each transaction have an independent connection/session?
- Does the test have finite deadlines and cleanup on failure?
- Does the deadlock victim roll back all changes inside the transaction?
- Can the surviving transaction proceed and finish?
- Do retries restart the full transaction with limits and backoff?
- Do external side effects have idempotency or compensation mechanisms?
- Does optimistic locking detect stale versions and prevent lost updates?
- Are starvation, livelock, or progress bounds tested when in scope?
- Do distributed locks check lease expiry, ownership, and fencing tokens?
- Are isolation level and database version recorded?
- Do before/after data snapshots prove invariants are preserved?
- Does evidence include transaction IDs, session IDs, lock reports, and timing?

## 24. Self-check questions

1. How does a lock conflict differ from a deadlock?
2. What does a `T1 → T2 → T1` cycle in a wait-for graph represent?
3. Why should a deadlock test not always expect T1 to be the victim?
4. How do you distinguish starvation from normal blocking?
5. By what mechanism does optimistic locking prevent lost updates?
6. Why are barriers/latches more reliable than sleep when driving concurrency tests?
7. After a transaction is chosen as a deadlock victim, what must be checked before retrying?
8. What situation can distributed lock lease expiration cause, and how do fencing tokens help?

**Answer hints:**

1. A lock conflict is an incompatible lock request; a deadlock is a wait cycle preventing participating transactions from progressing on their own.
2. T1 waits for a resource held by T2 and T2 waits for a resource held by T1; the cycle represents a deadlock in that model.
3. Databases may select victims by cost or internal algorithms; victim identity is not necessarily fixed.
4. Blocking ends once the holder releases the lock; starvation occurs when a waiter is persistently unserved while other requests keep progressing.
5. Conditional updates check the version; if the version changed, the update fails and the application handles the conflict.
6. Barriers/latches synchronize on actual execution events; sleep merely delays for a time duration without guaranteeing another thread reached the target state.
7. Verify the transaction rolled back, no partial changes remain, data is re-read, and retries start fresh from the beginning with current state.
8. An old worker may resume after its lease expires and overwrite a new worker's work; fencing tokens let target storage reject operations carrying older tokens.

## 25. Key takeaways on lock conflicts, deadlocks, and progress guarantees

- Lock conflicts may cause normal blocking; deadlocks require a wait cycle.
- Starvation is a request lacking opportunity to progress; livelock is continuous activity/retries without completion.
- Shared/exclusive locks are only a generalized model; verify semantics against the actual database/runtime.
- Wait-for graphs help spot cycles and investigate affected transactions/resources.
- Consistent lock ordering, short transactions, and timeouts reduce risk.
- Deadlock recovery requires rolling back the victim, releasing resources, and bounded retries if safe.
- Optimistic locking detects updates based on stale versions; tests must prove no lost updates occur.
- Barriers/latches and independent sessions create reproducible concurrency schedules; avoid arbitrary sleeps.
- Verify both safety and liveness: data stays accurate and requests complete or fail cleanly.
- For distributed locks, examine lease expiry, ownership, and fencing tokens.
- Save lock reports, transaction/session IDs, wait times, and snapshots to trace root causes.
