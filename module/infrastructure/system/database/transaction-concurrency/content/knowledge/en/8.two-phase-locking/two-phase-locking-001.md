# Two-Phase Locking Protocol (2PL): Growing and Shrinking Phases

When multiple transactions read and update data concurrently, the database needs a coordination mechanism so conflicting operations do not leave the final result inconsistent. A common approach is using **locks**: before reading or writing a data item, a transaction must request the appropriate lock type from the lock manager.

The **Two-Phase Locking protocol** (**2PL**) governs the order in which locks are acquired and released within a transaction. A transaction has two phases: the growing phase, during which it may acquire locks but not release any; and the shrinking phase, during which it may release locks but may not acquire any new ones. This rule ensures that the execution schedule of transactions is **conflict-serializable**.

2PL is a lock-management protocol during transaction execution. It is not the Two-Phase Commit (**2PC**) protocol, which is used to coordinate commits across multiple participants in a distributed transaction.

## 1. Why Is the Two-Phase Rule Needed?

Suppose two transactions concurrently access account `A`. `T1` wants to read and then update the balance; `T2` also wants to update that balance. If the system allows both to write concurrently without coordination, one transaction may overwrite the other's result or read an inconsistent intermediate state.

Locks control access:

- A shared lock (denoted `S`) allows multiple transactions to read a data item concurrently. A transaction holding `S` is not allowed to arbitrarily write to that data item.
- An exclusive lock (denoted `X`) allows a transaction to read and write a data item while preventing other transactions from acquiring conflicting `S` or `X` locks on the same data item.

If locks were only requested before each operation without restricting when locks can be released and reacquired, a transaction could release locks on data it has finished using and later acquire locks on other data. Such arbitrary interleaving can produce non-serializable execution schedules. 2PL establishes a clear boundary: once a transaction begins releasing locks, it may not go back to acquiring additional locks.

## 2. The Two Phases of 2PL

The boundary between the two phases is the point at which a transaction releases its first lock.

### 2.1. Growing Phase

During the growing phase, a transaction is allowed to:

- Request and acquire additional `S` or `X` locks.
- Upgrade an existing lock, such as converting `S` to `X`, if the lock manager permits it and there is no conflict.
- Continue holding previously acquired locks.

During this phase, the transaction **must not release any locks** or downgrade a lock in a way that gives up part of its lock privileges. Once the transaction releases its first lock, the growing phase ends.

### 2.2. Shrinking Phase

After its first lock release, the transaction enters the shrinking phase. During this phase, the transaction is allowed to:

- Release held locks.
- Downgrade locks, for example from `X` to `S`; this operation releases part of the lock privilege and is considered starting or continuing the shrinking phase.
- End the transaction via commit or rollback, thereby releasing remaining locks according to the DBMS mechanism.

The transaction **must not request new locks or upgrade locks** once it has started shrinking. If it discovers it needs additional data access after this point, the transaction must reorganize its operations or end and start another appropriate transaction.

### 2.3. Progression Diagram

```text
Time       ───────────────────────────────────────────────────────────►

       GROWING PHASE                 SHRINKING PHASE
       (Growing phase)               (Shrinking phase)

       acquire S(A)                  release S(A)
       acquire X(B)                  release X(B)
       upgrade S(C) to X(C)          release X(C)
              │                            │
              │                            └─ No new locks allowed
              └─ No locks released yet

                         ▲
                         └─ First lock release: phase boundary
```

For example, a transaction may acquire locks on `A`, then `B`, then `C`; and afterward release `A`, `B`, and `C`. However, it cannot acquire a lock on `D` after having released `A`, even if `B` and `C` are still held.

## 3. Lock Types and Compatibility

2PL governs when locks are acquired and released; which lock type is required depends on the data operation. For common shared and exclusive locks, compatibility is represented as follows:

| Held Lock | New `S` Request | New `X` Request |
|---|---:|---:|
| `S` | Compatible | Conflict |
| `X` | Conflict | Conflict |

Multiple transactions can hold `S` concurrently on a data item for reading. When a transaction needs to update it, it must hold `X`. If another transaction still holds `S`, an upgrade request to `X` may have to wait until the conflicting lock is released.

Example:

```text
T1: LOCK-S(A)  ── read A ───────────────── UNLOCK(A)
T2:       LOCK-S(A) ── read A ──────────── UNLOCK(A)
T3:       LOCK-X(A) ── must wait for T1 and T2 to release locks
```

When a transaction requests a lock incompatible with a currently held lock, the lock manager typically places the request in a waiting state. The transaction only proceeds once the lock can be granted according to the DBMS scheduling policy.

## 4. Example of a 2PL-Compliant Transaction

Suppose `T1` needs to update two accounts `A` and `B`. The transaction acquires exclusive locks on both accounts before releasing any lock.

```text
T1:
    LOCK-X(A)          -- Acquire lock on A: growing
    READ(A)
    WRITE(A)

    LOCK-X(B)          -- Acquire lock on B: still growing
    READ(B)
    WRITE(B)

    UNLOCK(A)          -- Begin shrinking
    UNLOCK(B)          -- Continue shrinking
    COMMIT
```

This schedule complies with 2PL because all lock requests occur before the first lock release. After `UNLOCK(A)`, `T1` does not request any further locks. Still holding `X(B)` does not allow the transaction to return to the growing phase.

A transaction may release a lock as soon as it no longer needs that data item, provided it does not need to acquire any more locks later. If it wants to maintain consistent access across multiple data items, the transaction typically must acquire all needed locks before starting to release any.

## 5. Examples Violating 2PL

Consider the following sequence:

```text
T1:
    LOCK-X(A)
    WRITE(A)
    UNLOCK(A)          -- Already entered shrinking phase

    LOCK-S(B)          -- Violation: acquiring a new lock after releasing a lock
    READ(B)
    UNLOCK(B)
    COMMIT
```

The `LOCK-S(B)` request is invalid under the 2PL protocol because `T1` has already released `A`. Even though the new lock is only a shared lock for reading, the rule applies to all lock types: after the first release, no additional locks may be acquired or upgraded.

Similarly, the following sequence also violates 2PL:

```text
LOCK-S(A)
READ(A)
UNLOCK(A)
LOCK-X(A)             -- Cannot upgrade after releasing a lock
WRITE(A)
```

If a transaction needs to convert `S(A)` to `X(A)`, it must perform the upgrade while still holding `S(A)` and before releasing any other lock. The upgrade may have to wait for other transactions holding shared locks to finish.

## 6. Lock Upgrades and Downgrades

In practice, a transaction may not know upfront whether it only needs to read or will need to update a data item.

### Lock Upgrade

An upgrade typically converts `S` to `X`:

```text
LOCK-S(A)
READ(A)

LOCK-X(A)             -- Request upgrade while still holding S(A)
WRITE(A)

UNLOCK(A)
```

The upgrade request must occur during the growing phase. If the transaction has already released another lock earlier, it is no longer allowed to upgrade under 2PL. The lock manager may have to wait for other shared locks on `A` to be released before granting `X(A)`.

### Lock Downgrade

A downgrade typically converts `X` to `S`, meaning the transaction gives up exclusive write access while retaining read access:

```text
LOCK-X(A)
WRITE(A)
LOCK-S(A)             -- Downgrade X(A) to S(A)
READ(A)
UNLOCK(A)
```

Downgrading releases part of the lock privilege and is therefore treated as a lock release operation. Consequently, it is only valid during the shrinking phase. After downgrading, the transaction cannot upgrade back to `X` or acquire any other locks.

## 7. Why Does 2PL Guarantee Conflict-Serializability?

An execution schedule is **conflict-serializable** if the transactions can be arranged into a serial order while preserving the order of every pair of conflicting operations.

Under 2PL, we can define the **lock point** of a transaction as the moment it acquires its final lock. By the two-phase rule, after its lock point, a transaction can only continue releasing locks; it cannot acquire any more. The ordering of lock points induces a corresponding serial order for the transactions in the schedule, ensuring that any 2PL-compliant schedule is conflict-serializable.

This can be visualized as follows:

```text
T1: acquire A ── acquire B ── LOCK POINT ── release A ── release B
T2:       wait A ─────────────── acquire A ── LOCK POINT ── release A
                                      │
                                      └─ T1's lock point precedes T2's

Equivalent serial order: T1 → T2
```

The lock point is a theoretical concept used to prove serializability order, not an SQL command that an application must invoke. In actual implementations, the lock manager coordinates requests and wait durations to enforce the locking rules.

## 8. Common Variants of 2PL

Basic 2PL specifies the two phases of lock acquisition and release. Its variants add constraints on when locks are released to improve recoverability or avoid certain operational issues.

| Variant | Core Rule | Characteristics |
|---|---|---|
| **Basic 2PL** | Has growing and shrinking phases; after releasing the first lock, no new locks may be acquired | Guarantees conflict-serializability, but may release write locks before commit |
| **Strict 2PL** | Holds all `X` locks until commit or rollback | Prevents other transactions from reading or writing data modified by an uncommitted transaction; simplifies recovery and avoids cascading rollbacks caused by reading uncommitted data |
| **Rigorous 2PL** | Holds both `S` and `X` locks until commit or rollback | All locks are only released when the transaction ends; commit order also reflects lock-based serialization order |
| **Conservative (Static) 2PL** | Acquires all needed locks upfront before starting operations | If not all locks can be acquired, waits without holding any partial locks; prevents deadlocks caused by lock waiting, but requires knowing the lock set in advance and may reduce concurrency |

### 8.1. How Do Basic 2PL and Strict 2PL Differ?

Basic 2PL allows a transaction to release exclusive locks before commit, provided it acquires no more locks afterward. This still satisfies the two-phase rule and guarantees conflict-serializability, but another transaction may read the newly written value before the first transaction completes. If the first transaction rolls back, the reading transaction may have acted on unconfirmed data.

Strict 2PL holds exclusive locks until the transaction commits or rolls back. Other transactions therefore cannot read or write a data item that has uncommitted changes. This rule makes the execution schedule **strict** and simplifies recovery.

Rigorous 2PL goes further by also holding shared locks until the end of the transaction. Thus, it constrains the release time of all locks, making it stricter than Strict 2PL.

### 8.2. What Is the Purpose of Conservative 2PL?

Conservative 2PL requires a transaction to declare and acquire all required locks before beginning execution. If any lock is unavailable, the transaction waits without holding a partial lock set. Because it does not hold one lock while waiting for another, the transaction cannot form wait cycles through that locking mechanism. In return, the application or system must know the required data items in advance, and transactions may have to wait longer before starting.

## 9. Does 2PL Prevent Deadlocks?

No. 2PL guarantees conflict-serializability, but it **does not eliminate deadlocks**. Two transactions can still hold different locks and wait for a lock held by the other.

Example:

```text
T1: LOCK-X(A) succeeds
T2: LOCK-X(B) succeeds

T1: requests LOCK-X(B) ── waits for T2
T2: requests LOCK-X(A) ── waits for T1
```

The wait relationships form a cycle:

```text
T1 ── waits for B held by T2 ──► T2
 ▲                                │
 └───── waits for A held by T1 ───┘
```

Neither transaction can proceed without an action to break the cycle. The DBMS can detect cycles in the **wait-for graph** and choose a victim transaction to roll back; it can also apply timeouts or deadlock-prevention strategies.

One way to reduce the risk is to require transactions to acquire locks in the same consistent order, such as always locking accounts in ascending ID order. This reduces wait cycles across workflows following the same convention, though it does not replace the DBMS's deadlock detection and resolution mechanisms.

In addition to deadlocks, systems must guard against **starvation**: a transaction may repeatedly wait or be chosen as a victim, preventing it from completing within a reasonable time. Priority policies, fair lock granting, and retry limits help control this issue.

## 10. Costs and Limitations of Using 2PL

Locks protect consistency, but they come with costs:

- **Lock waiting:** a transaction may be blocked when requesting a lock incompatible with a currently held lock.
- **Reduced concurrency:** the longer locks are held, the more other transactions may have to wait.
- **Deadlocks:** transactions can wait on each other in a cycle.
- **Lock management overhead:** the DBMS must track locks, request queues, wait times, and lock releases.
- **Lock granularity:** table-level, page-level, and row-level locks have different trade-offs in overhead and concurrency. Some DBMSs also use **intention locks** when coordinating across multiple lock granularities.

Holding locks for too long—such as while waiting for user input or calling an external service—can increase wait times and deadlock risk. Transactions should be designed to be short, holding locks only for as long as necessary and avoiding slow, unrelated work while still holding locks.

## 11. How to Observe and Inspect Locking Behavior

When investigating a blocked transaction or deadlock, you need to identify both the transaction holding the lock and the transaction requesting the lock. Diagnostic view names and commands depend on the DBMS, but the key information to look for typically includes:

1. Which transaction is holding a lock on the contended data item?
2. Are the held lock and requested lock `S`, `X`, or another lock mode?
3. Is the request waiting due to two incompatible lock modes or due to a higher-level lock constraint?
4. Has the transaction entered the shrinking phase? Is it still requesting new locks after its first lock release?
5. Is there a wait cycle among the active transactions?
6. Are locks being held for a long time because the transaction is performing work outside the database?

Do not assume a deadlock simply upon seeing a single waiting statement. A single waiting transaction can proceed normally once the lock-holding transaction commits or rolls back. A deadlock requires a wait cycle; whereas 2PL compliance is identified through the sequence of lock acquisitions and releases within each transaction.

## 12. Key Takeaways

- 2PL divides a transaction into a **growing phase** (acquiring locks only) and a **shrinking phase** (releasing locks only).
- The first lock release marks the boundary between the two phases. After that point, the transaction must not acquire new locks or upgrade locks.
- Upgrading `S` to `X` must occur while the transaction is still in the growing phase; downgrading `X` to `S` is a lock-privilege release and belongs to the shrinking phase.
- A 2PL-compliant execution schedule is conflict-serializable; the lock point is the moment a transaction acquires its final lock.
- Basic 2PL does not by itself prevent deadlocks or guarantee strictness. Strict 2PL holds exclusive locks until commit or rollback; Rigorous 2PL holds all locks until the end of the transaction.
- Conservative 2PL acquires all needed locks upfront, thereby avoiding deadlocks from lock waiting, but requires knowing the lock set beforehand.

When reading a transaction schedule, look for the point where each transaction releases its first lock. If it requests a new lock or upgrades a lock after that point, the schedule violates the two-phase locking protocol.
