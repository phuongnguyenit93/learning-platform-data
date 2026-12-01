# Relationship Between 2PL, Lock Waiting, and Deadlocks

In a database with multiple transactions running concurrently, locks control reads and writes on the same data. When a transaction requests a lock incompatible with a lock held by another transaction, it must wait. If multiple transactions wait on each other in a cycle, the system enters a **deadlock**.

**Two-Phase Locking (2PL)** specifies the order in which a transaction may acquire and release locks. This rule guarantees that the execution schedule is **conflict-serializable**, but it does not by itself prevent deadlocks. In practice, transactions following 2PL and holding locks over overlapping intervals is one of the very conditions that allows them to block each other or form a wait cycle.

To understand this relationship, distinguish three separate concepts: 2PL governs the lock lifecycle within each transaction; blocking describes a transaction waiting for a lock held by another transaction; deadlock describes a group of transactions waiting in a cycle that cannot resolve itself.

## 1. Review of the Two-Phase Locking Rule

A transaction under 2PL has two consecutive phases:

1. **Growing phase:** the transaction may acquire additional locks and upgrade locks, but must not release any locks.
2. **Shrinking phase:** the transaction may release or downgrade locks, but must not acquire new locks or upgrade locks.

The transition point between the two phases is called the **lock point**: the moment the transaction acquires its final lock. After this point, the transaction can only release or downgrade the locks it already holds.

```text
Timeline of a 2PL transaction  -------------------------------------->

Growing phase                      Shrinking phase
Acquire S(A) -> Acquire X(B) -> Acquire S(C) -> Release S(A) -> Release X(B) -> COMMIT
                                     ^
                                     |
                                 Lock point

After releasing S(A), the transaction must not acquire new locks.
```

For example, transaction T1 can acquire S(A), then X(B), and only afterward begin releasing locks. If T1 releases S(A) first and later requests X(C), T1 violates 2PL because it acquired a new lock after entering the shrinking phase.

2PL governs the order of lock acquisition and release, not whether a transaction obtains a lock immediately. If a needed lock conflicts with another lock, the request still must wait according to the lock manager's compatibility matrix and queuing policy.

## 2. Why Does 2PL Cause Blocking?

Blocking occurs when a lock request cannot be granted yet. For instance, T1 holds X on row A. T2 wants to read or update A and thus needs S or X; neither mode is compatible with the held X lock. T2 must wait until T1 releases the lock or the system cancels the request.

Consider two transactions:

```text
T1                                      T2
-----------------------------------     -----------------------------------
BEGIN                                   BEGIN
UPDATE Account SET balance = ...
  WHERE id = 10;  -- holds X(A)
                                        SELECT balance
                                        FROM Account
                                        WHERE id = 10;
                                        -- needs S(A), must wait for X(A)
COMMIT                                  -- proceeds after T1 releases lock
```

In this example, T2 is blocked, but there is no deadlock yet. T2 merely depends on T1. When T1 commits and releases X(A), T2's request can be granted and T2 proceeds.

2PL affects blocking duration because a transaction cannot arbitrarily release and reacquire locks. While a transaction is in its growing phase, it can retain previously acquired locks while continuing to request others. Once it enters its shrinking phase, it cannot go back to acquire new locks. Consequently, a transaction can hold locks on one resource while waiting for locks on another resource.

In particular, variants such as Strict 2PL retain write locks until the end of the transaction. This rule protects uncommitted data, but a long-running write transaction can continue blocking other transactions throughout that entire duration.

## 3. Lock Queues Decide Who Proceeds

The lock manager tracks granted locks and waiting requests. When a transaction requests a lock, the system checks the requested mode against locks currently held on the same resource. If there is a conflict, the request is placed into a waiting state.

Example:

```text
Resource A

Held:
  T1: X(A) [GRANTED]

Waiting:
  T2: S(A) [WAITING]
  T3: X(A) [WAITING]
```

When T1 releases X(A), the lock manager inspects the queue and grants eligible requests according to the DBMS policy. Processing order can affect wait times. Some policies prioritize older requests to prevent starvation; in such cases, a new request may have to wait behind an already-waiting request even if it is compatible with the currently held lock.

Lock queues help explain blocking on a single resource. They are not sufficient on their own to determine whether a deadlock exists. To recognize a deadlock, you must examine who each transaction is waiting for and who those transactions are in turn waiting for.

## 4. Why Can 2PL-Compliant Transactions Still Deadlock?

2PL constrains lock acquisition and release within each individual transaction. It does not impose a global order that all transactions must follow when accessing multiple resources. Therefore, two transactions can acquire locks in opposite orders, with each holding a lock the other needs.

Suppose there are two resources A and B:

```text
T1                                      T2
-----------------------------------     -----------------------------------
BEGIN                                   BEGIN
UPDATE A;  -- acquires X(A)             UPDATE B;  -- acquires X(B)
UPDATE B;  -- requests X(B), waits      UPDATE A;  -- requests X(A), waits
```

Current state:

- T1 holds X(A), but needs X(B) currently held by T2.
- T2 holds X(B), but needs X(A) currently held by T1.
- T1 cannot proceed to commit and release A; T2 likewise cannot proceed to commit and release B.

Both transactions are still in the growing phase of 2PL: each has acquired a lock and released none. Thus, the schedule above complies with the two-phase rule yet still creates a deadlock.

This is the key point to remember: **2PL guarantees conflict-serializability, not deadlock freedom.** A deadlock is an issue of wait order and resource ownership, not evidence that a transaction violated 2PL.

## 5. Representing Deadlocks with a Wait-For Graph

A **wait-for graph** represents dependency relationships among transactions:

- Each node represents a transaction.
- An edge `Ti → Tj` means Ti is waiting for a resource or lock currently held by Tj.
- A cycle in the graph indicates a deadlock in the modeled locking system.

For the T1 and T2 example above:

```mermaid
flowchart LR
    T1[T1] -->|waits for B held by T2| T2[T2]
    T2 -->|waits for A held by T1| T1
```

The cycle `T1 → T2 → T1` shows the two transactions waiting on each other. If there were only an edge `T2 → T1` with no path back to T2, T2 would be blocked by T1 without forming a deadlock cycle.

With multiple transactions, cycles can span more than two nodes. For example, T1 waits for T2, T2 waits for T3, and T3 waits for T1. Therefore, finding a single waiting transaction is not enough; you must trace the full chain of transactions holding and requesting locks.

In real systems, how the graph is constructed and when detection runs depend on the DBMS. When lock queues enforce priority rules, monitoring tools may also show wait edges caused by queued requests ahead in line. Use the DBMS's deadlock graph or diagnostic tools to accurately confirm all participants.

## 6. Distinguishing Blocking, Deadlock, and Starvation

These three concepts are related but describe different conditions:

| Phenomenon | What Happens? | Can It Resolve on Its Own? |
|---|---|---|
| Blocking | A transaction waits for a lock because another transaction holds a conflicting lock. | Yes, when the lock-holding transaction releases the lock or the waiting request is canceled. |
| Deadlock | A group of transactions forms a mutual wait cycle. | No, unless a transaction is aborted or external intervention breaks the cycle. |
| Starvation | A transaction repeatedly fails to acquire a resource because other requests are always prioritized. | Can persist indefinitely if the scheduling policy lacks fairness. |

Blocking can be completely normal: T2 waits for T1 to commit and then proceeds. Deadlock requires detection or prevention mechanisms because transactions in the cycle cannot release their locks on their own. Starvation can occur when a request is continually bypassed by newer requests; fair queuing policies reduce this risk.

Even a long wait chain is not necessarily a deadlock. For example, T3 waits for T2, T2 waits for T1, but T1 is not waiting for any transaction and can complete. When T1 commits, the wait chain unwinds from the front.

## 7. 2PL Variants and Their Impact on Lock Waiting

2PL has several variants commonly used to improve recoverability or adjust when locks are released.

### 7.1. Basic 2PL

Basic 2PL only requires transactions to follow the two phases: no releases in the growing phase; no new lock acquisitions in the shrinking phase. Locks may be released before the transaction ends, provided the transaction acquires no more locks afterward.

Basic 2PL guarantees conflict serializability, though some schedules can incur cascading rollbacks if another transaction reads data written by an uncommitted transaction that later rolls back. It also does not prevent deadlocks.

### 7.2. Strict 2PL

Strict 2PL retains all exclusive (X) locks until the transaction commits or aborts. Shared locks may be released earlier depending on the implementation.

Holding X until the end of the transaction prevents other transactions from reading or writing uncommitted data modified by that transaction. As a result, schedules avoid cascading rollbacks caused by reading uncommitted data. In return, write locks are held longer and may increase blocking time.

Strict 2PL can still deadlock. For example, T1 holds X(A) until the end of the transaction and requests B; T2 holds X(B) until the end of the transaction and requests A. Both transactions can still wait on each other before reaching commit.

### 7.3. Rigorous 2PL

Rigorous 2PL retains both S and X locks until the transaction commits or aborts. Because every lock is held until transaction termination, transaction commit order corresponds to the serialization order in this model.

Holding both read and write locks until the end of the transaction can increase wait times compared to variants that release locks earlier. Rigorous 2PL also does not eliminate deadlocks on its own.

| Rule | Can Locks Be Released Before Transaction Ends? | Primary Goal |
|---|---|---|
| Basic 2PL | Yes, after entering shrinking phase; no new locks may be acquired afterward. | Conflict serializability. |
| Strict 2PL | X locks are held until commit/rollback; S locks depend on rules. | Avoid cascading rollbacks from reading uncommitted data. |
| Rigorous 2PL | No; holds both S and X until commit/rollback. | Strictly constrain release timing of all locks. |

Names and implementation details can differ across literature or DBMSs. Distinguish the theoretical rules of each variant from the isolation levels and MVCC mechanisms provided by a specific product.

## 8. Lock Upgrades Can Cause Deadlocks

A common case occurs when two transactions both read and then both want to update the same resource. Initially, both hold S so there is no conflict. Afterward, each requests an upgrade from S to X.

```text
T1                                      T2
-----------------------------------     -----------------------------------
Acquire S(A)                            Acquire S(A)
Read A                                  Read A
Request upgrade to X(A), waits          Request upgrade to X(A), waits
```

T1 cannot acquire X because T2 still holds S; T2 likewise cannot acquire X because T1 still holds S. If both keep holding S while waiting to upgrade, the system will encounter a deadlock.

Lock upgrades are typically performed in the growing phase. Once a transaction has released a lock and entered the shrinking phase, it cannot upgrade or acquire new locks while remaining compliant with Basic 2PL. Some DBMSs manage upgrade requests via separate queues or allow only one upgrade request to hold a conversion slot at a time.

Some systems provide a U (update lock) mode. A transaction acquires U when reading with the intent of possibly updating later. U is compatible with S but incompatible with another U, so only one transaction can hold U on the same resource in that model. This prevents two transactions from both holding S and simultaneously attempting to upgrade to X. It reduces one form of conversion deadlock, though it does not eliminate deadlocks across multiple resources.

## 9. How to Prevent Deadlocks When Using 2PL

Because 2PL does not guarantee deadlock freedom, systems and applications often combine it with the following strategies.

### 9.1. Lock Resources in a Consistent Order

If every transaction acquires locks in the same order, such as A before B and then C, a cycle where T1 holds A waiting for B while T2 holds B waiting for A cannot easily form.

For example, when transferring funds between two accounts, establish a stable account ordering (by ascending ID) and update in that order across all execution paths. A consistent order prevents a group of transactions from locking two accounts in opposite directions.

This rule must be applied consistently across every code path in the application, including stored procedures, triggers, and background jobs that may lock the same data.

### 9.2. Conservative (Static) 2PL

Conservative 2PL requires a transaction to declare or acquire all needed locks before beginning execution. If the full set cannot be acquired, the transaction waits without holding a partial set of locks.

Because a transaction does not hold a subset of resources while waiting for the remainder, conservative 2PL avoids lock-wait deadlocks under the model assuming all resources are declared accurately. In return, it is difficult to apply when all rows or resources a query will access are not known upfront, and it can reduce concurrency.

### 9.3. Use Timestamp-Based Policies

Some deadlock-prevention algorithms assign timestamps to transactions and use transaction age to decide which transaction may wait or must roll back. Two classic examples are:

- **Wait-die:** an older transaction is allowed to wait for a younger transaction; a younger transaction requesting a lock held by an older transaction is aborted (dies) and may retry.
- **Wound-wait:** an older transaction forces a younger transaction holding a lock to roll back (wounds it); a younger transaction requesting a lock held by an older transaction waits.

These rules impose a wait direction based on timestamps to prevent cycles. When a transaction retries, the system typically retains or reuses its original timestamp per the algorithm so it does not repeatedly suffer starvation/disadvantage. These are theoretical/well-known strategies; do not assume a DBMS uses them unless its product documentation confirms it.

### 9.4. Reduce Lock Hold Time

Short transactions generally reduce how long other transactions must wait. Applications should perform non-database work before opening a transaction, avoid waiting on users or network calls while holding locks, and commit/roll back as soon as database work finishes.

Proper indexes also help queries locate the target data range faster, thereby reducing both the number of locked resources and the lock duration. However, actual impact depends on the execution plan, isolation level, and how the DBMS acquires locks.

## 10. Deadlock Detection and Resolution

Deadlock prevention is not always practical. Systems typically use deadlock detection or timeouts to handle transactions that wait too long.

### 10.1. Cycle Detection

The DBMS can construct a wait-for graph from waiting transactions and transactions holding conflicting locks. When a cycle is detected, the system identifies one or more transactions involved in the deadlock.

Example:

```text
T1 holds A, waits for B
T2 holds B, waits for C
T3 holds C, waits for A

Wait-for graph: T1 -> T2 -> T3 -> T1
```

### 10.2. Victim Selection and Rollback

After detecting a deadlock, the DBMS typically selects one transaction as a **deadlock victim**, aborts or rolls back that transaction to release its locks. The remaining transactions can then proceed.

Victim selection may be based on rollback cost, work already done, priority, or DBMS-specific criteria. Applications must handle deadlock errors by rolling back the transaction properly and retrying the entire unit of work when appropriate. Retries should be bounded and operations must be safe to repeat, especially if the transaction has side effects outside the database.

### 10.3. Timeouts Differ from Deadlock Detection

A lock timeout limits how long a request is allowed to wait. When the timeout expires, the DBMS or application cancels the request or transaction according to configuration. Timeouts can terminate prolonged blocking, but do not prove a deadlock cycle exists.

Deadlock detection searches for wait cycles; lock timeouts merely check whether wait duration exceeds a threshold. A transaction can wait for a long time without a deadlock, and a deadlock can be detected before any timeout expires.

## 11. Complete Example: From 2PL to Deadlock Recovery

Suppose two transactions update two records in opposite orders:

```sql
-- T1
BEGIN;
UPDATE Account SET balance = balance - 100 WHERE id = 1;
-- T1 holds X(Account 1)

UPDATE Account SET balance = balance + 100 WHERE id = 2;
-- T1 needs X(Account 2)
```

```sql
-- T2
BEGIN;
UPDATE Account SET balance = balance - 50 WHERE id = 2;
-- T2 holds X(Account 2)

UPDATE Account SET balance = balance + 50 WHERE id = 1;
-- T2 needs X(Account 1)
```

If T1 locks account 1 and T2 locks account 2 before either requests the remaining lock, the state can be:

| Transaction | Held Lock | Waiting Request |
|---|---|---|
| T1 | X(Account 1) | X(Account 2), held by T2 |
| T2 | X(Account 2) | X(Account 1), held by T1 |

The wait-for graph has the cycle `T1 → T2 → T1`. Both transactions are still acquiring locks and have not released any, so both may comply with 2PL's growing phase. The DBMS detects the deadlock, chooses one transaction as the victim, and rolls it back. Once the victim's locks are released, the other transaction can proceed.

The application can reduce this risk by always updating accounts in ascending ID order. Then both T1 and T2 attempt to lock account 1 first and account 2 second. One transaction may have to wait right on the first lock, but it does not hold account 2's lock while waiting for account 1, so the reverse-order cycle in the example above never forms.

The SQL example illustrates the locking concept. Actual transaction syntax, lock granularity, timing of lock acquisition, and specific deadlock behavior depend on the DBMS, isolation level, indexes, and execution plan.

## 12. How to Investigate a Lock-Waiting Incident

When a request or statement runs slowly, answer the following questions in order:

1. **Which transaction is waiting?** Identify the session, transaction, and statement in a lock-wait state.
2. **Who is blocking it?** Find the transaction holding the conflicting lock on that resource.
3. **What are the resource and lock modes?** Identify the row, page, table, index key, or range; compare the held mode with the requested mode.
4. **How long has the lock-holding transaction been running?** Check for long-open transactions, slow statements, applications failing to commit/roll back, or waiting on external operations.
5. **Does the wait chain form a cycle?** Trace mutually blocking transactions or inspect the deadlock graph provided by the DBMS.
6. **Is this blocking, a deadlock, or a timeout?** Use wait states and diagnostic metadata to distinguish them rather than judging solely by statement duration.
7. **Can access order be changed or the transaction shortened?** Review application paths, indexes, update scope, and commit timing.

When fixing the issue, preserve data consistency requirements. Lowering the isolation level, skipping locks, or using a weaker read mode can alter the outcomes observed by the application. Choose such changes only when data semantics allow it and the consequences are well understood.

## 13. Key Relationships to Remember

- **2PL** requires transactions to acquire locks in the growing phase and release locks in the shrinking phase. It guarantees conflict serializability.
- **Blocking** occurs when a lock request conflicts with a granted lock or must wait due to queue policy. Blocking can end normally once the lock is released.
- **Deadlock** occurs when transactions form a wait cycle. 2PL does not eliminate deadlocks because it does not enforce a global resource ordering across all transactions.
- **Strict 2PL** holds X locks until the end of the transaction, avoiding cascading rollbacks at the cost of potentially longer blocking. **Rigorous 2PL** holds both S and X until the end of the transaction.
- **Lock upgrades** can cause deadlocks if multiple transactions hold S concurrently and all request X.
- Deadlocks can be mitigated through consistent lock ordering, conservative 2PL, timestamp policies, and short transactions.
- The DBMS can detect cycles, select a victim, and roll it back. Timeouts limit wait time and are not equivalent to deadlock detection.

When analyzing a transaction schedule, examine two separate layers: whether each transaction complies with 2PL rules, and whether wait relationships between transactions form a cycle. A schedule can comply with 2PL and still deadlock; understanding this distinction enables more accurate data access ordering and concurrency error handling.
