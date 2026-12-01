# Deadlock Detection, Victim Selection, and Abort

A deadlock occurs when a group of transactions waits on one another in a dependency cycle, preventing any transaction in the group from proceeding without intervention. In a database, the common situation is that each transaction holds a lock needed by another transaction while simultaneously waiting for a lock held by the other.

A DBMS typically handles deadlocks in three steps: **detecting the wait cycle, choosing one transaction as the victim, and aborting/rolling back that transaction to release its locks**. The remaining transactions can proceed once the required locks are freed. Specific mechanisms and victim selection criteria vary across database engines, though the common goal is to break the wait cycle with a reasonable recovery cost.

## 1. How Does a Deadlock Form?

Suppose the system has two accounts `A` and `B`. Transaction `T1` transfers money from `A → B`; transaction `T2` transfers money from `B → A`.

An execution schedule may occur as follows:

1. `T1` acquires exclusive lock `X(A)` to update account A.
2. `T2` acquires exclusive lock `X(B)` to update account B.
3. `T1` requests `X(B)`, but B is locked by `T2`, so `T1` must wait.
4. `T2` requests `X(A)`, but A is locked by `T1`, so `T2` must also wait.

```text
T1 holds X(A)                        T2 holds X(B)
    │                                    │
    └── requests X(B)                    └── requests X(A)
             │                                    │
             └────────── waits for T2             └────────── waits for T1

T1 waits for T2 while T2 waits for T1 → neither transaction can proceed on its own.
```

This is a deadlock. Increasing wait timeouts alone cannot resolve the dependency cycle: if neither transaction is aborted or voluntarily releases its lock, both keep waiting.

### Distinguishing Deadlocks from Normal Lock Waits

Lock waiting is normal when a transaction requests a resource held by another transaction. If the lock-holding transaction finishes and commits, the lock is released and the waiting transaction can proceed.

A deadlock differs in that transactions form a wait cycle. For example, if `T2` waits for `T1` while `T1` is still running and not waiting on any resource held by `T2`, that is merely a lock wait, not a deadlock. A transaction can wait a very long time due to a slow query or an uncommitted transaction without forming a cycle.

## 2. Wait-For Graph Representing the Wait Cycle

A common way to model deadlocks is a **wait-for graph**. The graph has:

- Each node representing an active transaction.
- A directed edge `Ti → Tj` meaning `Ti` is waiting for a conflicting lock held by `Tj`.

In the two-account example:

```text
T1 ─────────▶ T2
 ▲             │
 └─────────────┘
```

`T1 → T2` because `T1` needs lock B held by `T2`. `T2 → T1` because `T2` needs lock A held by `T1`. The graph contains the cycle `T1 → T2 → T1`, so a deadlock exists in this lock-wait model.

### Multiple Participating Transactions

A deadlock does not involve only two transactions. Example:

```text
T1 → T2 → T3 → T1
```

`T1` waits for `T2`'s lock, `T2` waits for `T3`'s lock, and `T3` waits for `T1`'s lock. Each transaction holds a resource needed by the next transaction. Aborting one transaction in the cycle can break the wait cycle.

### What Does a Cycle Mean?

In a wait-for graph of transactions waiting on locks, a cycle indicates that every transaction on the cycle is waiting for another transaction in the same cycle to release a lock. Because locks are held until a transaction finishes or explicitly releases locks per protocol rules, the cycle cannot dissolve without external action.

The wait-for graph is a transaction-level interpretation. Internally inside the DBMS, the lock manager may track many lock types and more complex queue dependencies. If a request is waiting on multiple locks, there can be multiple edges from that transaction to transactions holding conflicting locks.

## 3. Deadlock Detection Mechanism

The DBMS needs to know which transaction is waiting and which transaction holds locks in order to determine whether a cycle exists. The mechanism typically consists of these steps:

1. **Record lock requests:** when a transaction cannot acquire a lock immediately, the lock manager records the waiting transaction, the requested resource, and the transactions holding conflicting locks.
2. **Build or update wait relationships:** those relationships form a wait-for graph or an equivalent structure.
3. **Search for cycles:** a graph traversal algorithm determines whether there is a path leading back to the starting node.
4. **Select a victim:** if a cycle is detected, the DBMS decides which transaction will be aborted to break the wait cycle.
5. **Recover:** the DBMS rolls back the victim, releases appropriate locks, and wakes waiting transactions.

### Finding Cycles in the Graph

For a graph with `V` nodes and `E` edges, depth-first search (DFS) or strongly connected components algorithms can detect cycles in time linear in graph size, commonly expressed as `O(V + E)`.

For example, DFS can mark nodes by state:

- Unvisited.
- Currently on the active traversal path.
- Finished traversing.

If an edge leads to a node currently on the active traversal path, a cycle is found. This is a conceptual algorithm description; real DBMSs may use specialized data structures and optimized algorithms.

### Event-Driven vs. Periodic Detection

There are several ways to trigger checks:

- **When a transaction must wait:** the DBMS may inspect the graph after a lock request is blocked.
- **Periodically:** the DBMS periodically inspects waiting transactions.
- **After a wait interval:** some systems only run deadlock detection after a transaction has waited long enough, reducing the overhead of continuous checks.

Not every DBMS checks immediately whenever a new wait edge appears. A delay before running the detector can avoid spending overhead on brief waits that normally resolve naturally.

For example, PostgreSQL has the `deadlock_timeout` parameter defining the wait time before performing a deadlock check. This parameter is a trigger threshold for detection, not synonymous with `lock_timeout`: the two settings serve different purposes.

## 4. Detection and Victim Selection Are Two Separate Decisions

Once a cycle is found, the DBMS knows a deadlock exists. However, it still must decide which transaction to roll back. The goal is not simply aborting the newest transaction or the transaction waiting the longest; the system needs to break the cycle with low recovery cost while avoiding repeatedly choosing the same transaction as the victim.

Example:

```text
T1: updated 1 row, holds 2 locks, waits for T2
T2: updated 100 rows, holds 8 locks, waits for T1

Cycle: T1 → T2 → T1
```

Considering only the amount of work to undo, aborting `T1` may be cheaper. Yet if `T1` has high business priority or has already been aborted multiple times previously, the DBMS may weigh additional factors.

## 5. Victim Selection Criteria

DBMSs have their own algorithms, but factors commonly considered may include:

### Rollback Cost

The more modifications a transaction has made, the more time and I/O rolling back can take. Number of modified records, amount of log to process, and recovery work are indicators that can be used to estimate cost.

If two transactions have comparable priority, picking the transaction with lower rollback cost usually reduces lost work.

### Number of Locks Held

A transaction holding many locks may be blocking many other transactions. Aborting that transaction can free many resources and help the system progress faster. However, lock count is only one factor; it does not directly reflect rollback cost or task importance.

### Transaction Priority

The application or DBMS may assign different priorities to transactions. A critical payment transaction might take precedence over a background job that can be retried later. Some DBMSs allow configuring deadlock priority or an equivalent priority level.

### Elapsed Runtime and Abort Count

A transaction that has run for a long time may have consumed substantial resources. If the DBMS always picks the newest transaction or the lowest-cost transaction, a specific transaction could be repeatedly aborted under high load. Transaction age and prior rollback count can be used to reduce starvation risk.

### Retryability

A background transaction with durable inputs and no external side effects is usually easier to re-run than a complex interactive workflow. However, the DBMS does not always understand application business semantics. Safe retrying still must be designed at the application layer.

### Summary Table

| Criterion | Question to Consider | Possible Effect |
|---|---|---|
| Rollback cost | How many changes must be undone? | Prefer aborting the lower-cost transaction |
| Number of locks held | How many locks does aborting this transaction free? | May allow many other transactions to proceed |
| Priority | Which transaction is more important? | Preserve the higher-priority transaction |
| Transaction age | How long has the transaction been running? | Avoid wasting too much already-completed work |
| Abort count | How many times has this transaction already been victimized? | Reduce starvation risk |
| Retryability | Can the application safely re-run it? | Favor selecting easier-to-recover tasks |

There is no single victim selection formula shared across all systems. Some DBMSs use estimated rollback cost; some support operator-configured priority levels; some use internal rules not directly controllable by applications.

## 6. Aborting the Victim Transaction and Releasing Locks

After selecting a victim, the DBMS must invalidate that transaction's uncommitted changes and release the associated locks to break the cycle.

In the two-account example, suppose the DBMS selects `T1` as the victim:

1. The DBMS instructs `T1` to abort.
2. `T1`'s uncommitted changes are rolled back via the recovery mechanism.
3. Locks held by `T1`, including `X(A)`, are released during the rollback process.
4. `T2` is woken up and can acquire `X(A)`.
5. `T2` proceeds if its transaction state and business conditions remain valid, and then commits.

```text
Before detection:

T1 holds X(A), waits for T2's X(B)
T2 holds X(B), waits for T1's X(A)

DBMS chooses T1 as victim:

T1: ABORT → rollback → releases X(A)
                         │
                         └── T2 acquires X(A)
                             proceeds and can COMMIT
```

The crucial point is that locks must not be released in a way that lets another transaction observe the victim's uncommitted changes. The DBMS must ensure rollback and consistent data recovery before letting other transactions proceed on the affected resources.

### Full or Partial Rollback?

Behavior when selected as a victim depends on the DBMS. Many systems abort the entire victim transaction; the application must catch the error, roll back or close the current transaction, and re-run from the beginning if retrying.

Some database engines can roll back to a savepoint or recover partially in certain situations. However, never assume a deadlock victim only rolls back its final statement. Consult the documentation of your DBMS and driver to know whether the transaction remains usable or has transitioned into an error state.

Notable differences to keep in mind:

- PostgreSQL typically aborts the victim transaction with a deadlock error; subsequent statements in that transaction will fail until the application rolls back.
- InnoDB typically rolls back the entire transaction selected as the deadlock victim.
- SQL Server chooses one transaction as the victim and rolls back that transaction; the application receives a deadlock error to handle.

These are typical behaviors, not a substitute for version-specific documentation. Applications must identify the exact error code and transaction state of the system in use.

## 7. What Should the Application Do After Receiving a Deadlock Error?

When the DBMS chooses a transaction as a victim, the application should not simply re-run the last SQL statement. Earlier reads and decisions may have relied on state that is no longer valid.

Common handling workflow:

1. Identify the deadlock error via the error code or exception type provided by the driver.
2. Finish/roll back the current transaction as required by the DBMS.
3. Wait briefly with backoff and jitter if retrying.
4. Start a new transaction.
5. Re-read data, re-validate business conditions, and re-execute the entire operation.
6. Bound retry attempts; if still failing, return a handleable error or enqueue the work for later retry.

Pseudocode:

```text
for attempt from 1 to MAX_RETRIES:
    begin transaction
    try:
        read current data
        validate business rules
        perform all database updates
        commit
        return success
    catch error:
        rollback if transaction is still active

        if error is a deadlock victim and attempt < MAX_RETRIES:
            wait with bounded backoff and jitter
            continue

        raise error
```

Retries must re-run the entire business unit inside a transaction. If the application re-runs only the final `UPDATE`, it may skip necessary reads and checks, corrupting data or causing new errors.

### Be Careful with External Side Effects

Database rollback does not automatically undo sent emails, published messages, uploaded files, or completed payment gateway calls. If a transaction deadlocks and the application retries, side effects can execute twice.

To retry safely, you should:

- Keep database changes inside the transaction.
- Use idempotency keys for requests that may be re-sent.
- Write events to be published into a transactional outbox within the same transaction, then have a worker deliver them after commit.
- Ensure consumers have deduplication protection when receiving the same event again.

## 8. Deadlock Victims and Starvation

**Starvation** occurs when a transaction is repeatedly denied the chance to complete because other transactions or system policies continually push it back. In deadlock handling, if the same transaction always has the lowest rollback cost, it may be chosen as the victim repeatedly.

Ways to reduce this risk:

- Incrementally increase a transaction's priority cost after each abort.
- Factor transaction age or prior victim count into victim selection.
- Use priorities aligned with business needs, avoiding starving background tasks that still must complete.
- Limit retry counts and route persistently failing jobs to a separate handling mechanism.
- Monitor deadlock counts, retry counts, and post-retry transaction success rates.

Do not retry indefinitely or immediately. Multiple transactions retrying simultaneously can create extra load and repeat the same lock order, prolonging contention. Randomized backoff spreads retries out over time.

## 9. How Does Deadlock Detection Differ from Lock Timeout?

Both mechanisms can cause a waiting statement to end with an error, but their meanings differ.

| Criterion | Deadlock Detection | Lock Timeout |
|---|---|---|
| Condition | Detects a circular wait dependency cycle | Wait duration exceeds configured threshold |
| Requires a cycle? | Yes, in the wait-for graph model | No |
| Goal | Break deadlock so other transactions progress | Bound how long a request is allowed to wait |
| Outcome | DBMS selects a victim and aborts transaction per policy | Statement or transaction times out per DBMS behavior |
| Can occur without deadlock? | Not a deadlock if no cycle exists | Yes, e.g. one transaction holds a lock long without waiting back |

For example, `T2` waits for `T1` holding a lock for 30 seconds. If `T1` is not waiting for any lock held by `T2`, there is no cycle. A 5-second `lock timeout` may stop `T2` after 5 seconds, but that is not a result of deadlock detection.

Conversely, a deadlock can be detected before any lock timeout expires. The deadlock detector looks for cycles; lock timeout only measures wait duration.

### PostgreSQL Example

PostgreSQL has two commonly referenced parameters:

- `deadlock_timeout`: the wait time before the system performs a deadlock check. This is a delay before running the detector, not a maximum duration for all lock waits.
- `lock_timeout`: the maximum time a statement waits to acquire a lock; once exceeded, the statement is canceled with a timeout error.

The two parameters can be configured independently. Setting values too low can introduce extra timeout errors or detection overhead; setting them too high can make applications respond slowly during incidents. Tune them according to workload characteristics and response-time requirements.

## 10. Reading an Example Deadlock Log

When investigating a deadlock, the DBMS log or diagnostic report typically shows:

- Participating transactions/sessions.
- Locked resources or rows.
- Which transaction holds the lock.
- Which transaction is waiting for the lock.
- Lock types and conflicting lock modes.
- Which transaction was selected as the victim.
- Related statements or execution locations, if recorded by the DBMS.

From that information, reconstruct the lock acquisition order. Example:

```text
Session 1:
  holds X on account A
  waits for X on account B

Session 2:
  holds X on account B
  waits for X on account A

Wait-for graph: S1 → S2 → S1
```

Then inspect application code to find two execution paths acquiring locks in different orders. In the transfer example, one flow locks A then B, while the other locks B then A. Standardizing lock acquisition order is a direct way to eliminate this cycle.

Do not look only at the last SQL statement appearing in the log and conclude it is the sole cause. A deadlock results from the combination of multiple transactions, the locks they hold, and the order of lock requests. Inspect the entire cycle.

## 11. Reducing Deadlock Likelihood Before Victim Selection Is Needed

Deadlock detection is a recovery mechanism once a deadlock has occurred. Applications should still design operations to lower the probability of forming cycles.

### Acquire Locks in a Consistent Order

If multiple transactions need to lock accounts A and B, sort them by a fixed rule, such as ascending `account_id`:

```text
Always lock the account with the smaller id first,
then lock the account with the larger id.
```

That way, one transaction will not lock A and wait for B while another locks B and waits for A.

### Keep Transactions Short

Do not hold locks while waiting for user input, calling external APIs, or performing large amounts of unrelated work. Prepare data before opening the transaction when possible; once the transaction begins, execute only the steps required to preserve atomicity and consistency.

### Use Appropriate Indexes and Query Predicates

A query missing an index can scan and lock a larger range than expected depending on the DBMS and isolation level. Appropriate indexes locate exact rows, reducing lock duration and the number of blocked transactions.

### Consider Atomic Updates

If a rule can be expressed in a conditional `UPDATE` statement, an atomic statement can shrink the window between read and write. However, if business logic spans multiple rows or tables, full protective mechanisms remain necessary.

### Avoid Unnecessary Lock Upgrades

Some schedules can deadlock when multiple transactions read with shared locks and concurrently upgrade to exclusive locks. If you already know an operation will update, using an appropriate write-locking strategy from the start can reduce contended upgrades. Specific behavior depends on the DBMS.

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| A transaction waiting long for a lock is definitely a deadlock. | A wait cycle is required; one-way waiting may simply be normal blocking. |
| The deadlock detector aborts every transaction in the cycle. | It typically selects one victim to roll back and break the cycle; the others can proceed. |
| The victim is always the newest transaction. | The DBMS may consider rollback cost, priority, and other factors. |
| A deadlock victim only rolls back the last statement. | Many DBMSs roll back the entire transaction; handle according to engine-specific behavior. |
| Lock timeout and deadlock detection are the same mechanism. | Timeout is based on wait duration; deadlock detection is based on dependency cycles. |
| You can retry only the failed SQL statement. | Typically you must roll back and re-run the entire transaction so reads, checks, and writes remain consistent. |
| Unlimited immediate retries will help the transaction succeed. | Retries must be bounded, use backoff, and guard against repeated side effects; otherwise they increase load. |

## 13. Self-Check

**Scenario 1:** `T1` holds `X(A)` and waits for `X(B)` held by `T2`. `T2` is not waiting for any other lock and is about to commit. Is this a deadlock yet?

**Answer:** Not yet. Only `T1` waits for `T2`; there is no edge from `T2` back to `T1`. Once `T2` commits and releases B, `T1` can proceed.

**Scenario 2:** `T1` waits for `T2`, `T2` waits for `T3`, and `T3` waits for `T1`. What shape does the wait-for graph take and what does it indicate?

**Answer:** The graph contains the cycle `T1 → T2 → T3 → T1`. This is a deadlock because each transaction on the cycle is waiting for another transaction in the same cycle to release a lock.

**Scenario 3:** The DBMS chooses `T1` as the victim. Why must `T1`'s changes be rolled back before `T2` continues using the affected data?

**Answer:** `T1`'s uncommitted changes must not remain as confirmed results. Rollback restores data state and releases locks, allowing `T2` to proceed on a valid state.

**Scenario 4:** A transaction waits 10 seconds for a lock and hits `lock timeout`. No transaction is waiting back on it. Can we conclude a deadlock?

**Answer:** No. This is a timeout caused by exceeding the wait limit. A deadlock requires a cycle in wait dependencies.

**Scenario 5:** An application receives a deadlock error and re-runs only the final `UPDATE` statement. What is the risk?

**Answer:** Prior reads and checks may have relied on stale data. You must roll back and re-run the entire transaction, including reads, validations, and writes.

**Scenario 6:** The same transaction is chosen as the victim multiple times. What phenomenon may be occurring and what should be considered?

**Answer:** The transaction may be experiencing starvation. Victim selection policies may factor in transaction age, prior abort count, or priority to reduce one transaction from always being aborted.

When handling deadlocks, build the wait-for graph from held locks and waiting requests, confirm the cycle, and inspect the criteria the DBMS uses to select a victim. After rollback, the application must re-run the entire transaction in a bounded and safe manner. Deadlock logs show the cycle that occurred; fixing lock acquisition order, shortening transactions, and tuning queries are what reduce the likelihood of the cycle recurring.
