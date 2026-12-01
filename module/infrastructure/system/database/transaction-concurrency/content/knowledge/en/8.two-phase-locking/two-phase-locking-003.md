# Strict 2PL and When Write Locks Are Released

In a database with multiple transactions running concurrently, one transaction may be modifying data while another wants to read or modify the same data. The database management system (DBMS) needs a rule to decide which transaction proceeds and which must wait. Locks are a common mechanism for coordinating these conflicting accesses.

**Strict Two-Phase Locking (Strict 2PL)** specifies that a transaction must follow the two phases of 2PL and must hold all exclusive locks (X locks) until the transaction ends via `COMMIT` or `ROLLBACK`. Consequently, another transaction cannot read or overwrite data that the earlier transaction might still have to undo.

The most important takeaway from this lesson is: **write locks (X locks) are released after the transaction has completed committing or rolling back, not immediately after the final write statement.**

## 1. Review of S Locks, X Locks, and the Two-Phase Rule

A DBMS typically uses two basic lock types:

- **Shared lock (S lock):** allows a transaction to read data. Multiple transactions can hold S locks on the same data item concurrently because read operations do not conflict with each other.
- **Exclusive lock (X lock):** used when a transaction needs to write or update data. When a transaction holds an X lock on a data item, no other transaction can acquire an S or X lock on that same item until the X lock is released.

Basic compatibility matrix:

| Held Lock | New S Request | New X Request |
|---|---:|---:|
| S | Granted | Must wait |
| X | Must wait | Must wait |

For example, if `T1` holds `X(A)`, `T2` wanting to read `A` must also wait to acquire `S(A)`. Reading might seem not to change data, but if reading were permitted while `T1` had not finished, `T2` could observe an uncommitted value.

### The Two Phases of 2PL

The Two-Phase Locking rule divides the lifecycle of lock acquisition and release into two phases:

1. **Growing phase:** the transaction may acquire additional locks and upgrade locks, such as from S to X. The transaction may not release any locks yet.
2. **Shrinking phase:** begins when the transaction releases its first lock. From this point onward, the transaction may continue releasing locks, but must not acquire new locks or upgrade locks.

Example of a valid 2PL sequence:

```text
Acquire S(A)
Acquire X(B)
Upgrade S(C) to X(C)
        ↓ end of growing phase
Release S(A)
Release X(B)
Release X(C)
```

If the transaction releases `S(A)` and then acquires `X(D)`, that sequence violates 2PL because the transaction has already entered the shrinking phase yet went back to acquire a lock.

2PL governs **the order of acquiring and releasing locks**. That rule does not automatically require a transaction to hold all locks until commit. That is what Strict 2PL adds.

## 2. What Does Strict 2PL Add?

Strict 2PL inherits the two phases of 2PL and adds a constraint on when write locks are released:

- Every X lock acquired by the transaction must be held until the transaction finishes committing or rolling back.
- S locks may be released during the shrinking phase before the transaction ends, provided the transaction acquires no additional locks after starting to release locks.

This means a transaction may release some read locks (S) earlier, but cannot release an X lock and let another transaction access the value it just wrote before the transaction ends.

### Distinguishing 2PL, Strict 2PL, and Rigorous 2PL

These three terms are often used interchangeably, so it is essential to look at the exact lock-retention rule:

| Mechanism | When Can Locks Be Released? | Retention Until End |
|---|---|---|
| Basic 2PL | Can release locks during shrinking phase | No new locks after first release |
| Strict 2PL | Can release S during shrinking phase; holds all X until end of transaction | All X locks held until commit/rollback |
| Rigorous 2PL (called strong strict 2PL in some texts) | Holds both S and X until end of transaction | All locks held until commit/rollback |

Some textbooks or systems use the term Strict 2PL in a broader sense, meaning holding both S and X until the end of the transaction. When reading documentation, always verify the definition being used. In this lesson, Strict 2PL is used in the standard distinguishing sense: **holding all X locks until the end of the transaction; S locks may be released earlier following 2PL rules.**

## 3. Exactly When Is an X Write Lock Released?

The release timing of an X lock depends on the final outcome of the transaction.

### When the Transaction Commits Successfully

Suppose `T1` holds `X(A)` and has updated `A` from `100` to `120`. `T1` must continue holding `X(A)` while the write result still belongs to an unfinished transaction.

Conceptual processing flow:

1. `T1` finishes the required operations and requests commit.
2. The DBMS completes the commit process, including recording the commit in the log and ensuring durability guarantees according to the system's recovery mechanism.
3. Once the transaction has committed, the DBMS releases `X(A)`.
4. The lock manager can grant waiting locks to other transactions, depending on lock modes and queue order.

```text
T1: acquire X(A)
T1: write A = 120
T1: request COMMIT
T1: commit completes
T1: release X(A)
                 └── T2 can be granted an appropriate lock on A
```

In actual implementations, internal ordering and commit confirmation timing may vary by DBMS. The meaning of Strict 2PL remains unchanged: other transactions cannot use `T1`'s X lock before `T1` completes successfully.

### When the Transaction Rolls Back or Aborts

If `T1` cannot commit, the DBMS must undo `T1`'s changes. Throughout the undo process, `T1` continues to hold X locks on the affected data.

Conceptual processing flow:

1. `T1` is requested to roll back or the DBMS determines the transaction must abort.
2. The DBMS uses recovery information to undo uncommitted changes.
3. After the rollback completes, the DBMS releases `T1`'s X locks.
4. Waiting transactions can then be granted locks and proceed.

```text
T1: acquire X(A)
T1: write A = 120
T1: error occurs / request ROLLBACK
T1: undo A back to 100
T1: rollback completes
T1: release X(A)
                 └── T2 can read the restored value
```

If the DBMS released `X(A)` before finishing the undo, `T2` could read or write the intermediate value `120` while `T1` is still about to restore `A` to `100`. That creates a risk of reading uncommitted data or overwriting data under recovery.

### Times When an X Lock Must NOT Be Released

Under Strict 2PL, the following moments are NOT valid for releasing an X lock:

- Immediately after the last `UPDATE` statement.
- Immediately after the final access or write to a record.
- Immediately when the transaction begins its shrinking phase.
- Immediately when the application sends a `COMMIT` request before the DBMS has finished completing the transaction.
- While the DBMS is still undoing an aborted transaction.

In other words, finishing operations on a data item does not mean the transaction has ended. The X lock protects the data throughout the entire period during which the write result could still be rolled back.

## 4. Example: A Reading Transaction Must Wait for a Writing Transaction to Commit

Suppose account `A` currently has balance `100`. `T1` adds `20`; concurrently, `T2` wants to read the balance.

| Order | Transaction T1 | Transaction T2 | Lock State on A |
|---:|---|---|---|
| 1 | Acquire `X(A)` | | `T1` holds X |
| 2 | Write `A = 120` | | `T1` still holds X |
| 3 | | Request `S(A)` | `T2` must wait because X and S are incompatible |
| 4 | Complete `COMMIT` | Waiting | `T1` still holds X until commit completes |
| 5 | Release `X(A)` | | Lock manager can grant S(A) to T2 |
| 6 | | Granted `S(A)`, read `120` | `T2` holds S |

`T2` only reads the value `120` after `T1` commits. Therefore, `T2` does not depend on an unconfirmed change.

If at step 4 `T1` rolls back, the DBMS restores `A = 100` before releasing `X(A)`. When `T2` is granted `S(A)`, it reads the value `100`. `T2` never sees the intermediate value `120` from the failed transaction.

### Comparison with Basic 2PL

Suppose `T1` acquires `X(A)`, writes `A = 120`, and then releases `X(A)` before committing. `T2` can acquire `S(A)` and read `120`. If `T1` subsequently rolls back, `A` reverts to `100`, yet `T2` has already read uncommitted data.

```text
T1: X(A) → write A = 120 → release X(A) ─────────→ ROLLBACK
                                       T2: S(A) → read 120
```

This execution schedule may comply with Basic 2PL if `T1` acquires no more locks after its first release, but it violates Strict 2PL because `T1` released an X lock before ending. If `T2` uses that data to update other data, the error can propagate to subsequent transactions and cause a **cascading rollback**.

Strict 2PL prevents this scenario by holding `X(A)` until `T1` completes commit or rollback.

## 5. What Does Strict 2PL Guarantee?

### Prevents Dirty Reads and Dirty Writes

- **Dirty read:** a transaction reads a value written by another transaction that has not yet committed. Because X conflicts with S, the reading transaction must wait until the writing transaction ends.
- **Dirty write:** a transaction overwrites an uncommitted change made by another transaction. Because X conflicts with X, the second writing transaction must wait.

These guarantees assume that conflicting accesses go through the locking mechanism and that the data items needing protection are locked at the appropriate granularity.

### Avoids Cascading Rollbacks

When a transaction only reads committed data, a rollback by an earlier writing transaction does not force the reading transaction to roll back as well due to using uncommitted data. Strict 2PL produces strict and cascadeless schedules under the standard locking model.

### Preserves Conflict-Serializability

Strict 2PL inherits 2PL's conflict-serializability guarantee. A concurrent execution schedule can be viewed as conflict-equivalent to some serial order, even though operations from multiple transactions interleave in real time.

However, Strict 2PL **does not eliminate all concurrency issues**. It does not automatically prevent deadlocks, does not automatically decide what lock scope is sufficient, and does not replace proper isolation design for complex queries.

## 6. Trade-offs: Wait Times and Deadlocks

Holding X locks until the end of the transaction makes data safer, but it also causes locks to be held longer than the duration of the write statement itself. Other transactions wanting to read or write the same data must wait.

Deadlock example:

```text
T1 holds X(A), then requests X(B)
T2 holds X(B), then requests X(A)

T1 waits for T2 to release B
T2 waits for T1 to release A
```

The two transactions wait on each other. Strict 2PL requires holding X locks until the transaction ends, so a transaction cannot arbitrarily release a held lock to break the wait cycle. The DBMS typically must detect deadlocks or use prevention/timeout policies, choose a victim transaction, roll it back, and only then release its locks.

Ways to reduce wait times:

- Keep transactions short and avoid performing unrelated work while holding locks.
- Access resources in a consistent order to reduce the chance of forming wait cycles.
- Lock only the necessary data scope, while ensuring the lock scope still protects the business invariant.
- Handle errors and retry transactions in a controlled manner when the DBMS reports a deadlock or timeout.

## 7. Locks Must Cover the Exact Data the Query Needs to Protect

Strict 2PL only retains the exact locks a transaction has acquired. If a query evaluates a condition over a range of data, locking only existing rows may not suffice to prevent another transaction from inserting a new row matching that condition. This issue is commonly called a **phantom**.

For example, `T1` counts the number of orders with status `PENDING`, while `T2` inserts a new order also with status `PENDING`. If the locking mechanism only protects existing rows, repeated query results in `T1` may change.

To protect query predicates, a DBMS may require predicate locks, range locks, gap locks, or an equivalent mechanism depending on the system and isolation level. Locking existing rows and locking an entire predicate range are two distinct problems.

Additionally, many modern DBMSs combine MVCC with write locks. In that model, regular read queries can read a consistent snapshot version without waiting for X locks, while write operations still require conflict coordination. Therefore, one should not assume every `SELECT` in every DBMS waits for an X lock as in the pure locking examples above. Always verify the specific concurrency control mechanism and isolation level of the DBMS in use.

## 8. Illustrative SQL Example

The following example illustrates the idea of a transaction locking an account record to update its balance. The exact syntax and locking behavior of `SELECT ... FOR UPDATE` depend on the DBMS.

```sql
BEGIN;

-- Request a lock on the record for updating.
SELECT balance
FROM account
WHERE account_id = 1
FOR UPDATE;

UPDATE account
SET balance = balance + 20
WHERE account_id = 1;

COMMIT;
```

While the transaction has not ended, another transaction wanting to update the same record typically has to wait for the corresponding lock. Once commit finishes, the DBMS releases the lock and the waiting transaction can proceed. If the first transaction rolls back, the DBMS undoes the change before allowing the waiting transaction to proceed.

The SQL snippet above only illustrates the intent of record locking. It does not prove that every DBMS implements its entire internal engine using Strict 2PL; some systems use MVCC or hybrid mechanisms.

## 9. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Once a row is written, the X lock can be released immediately. | Strict 2PL holds X until the transaction completes commit or rollback. |
| Entering the shrinking phase means all locks can be released. | X locks must still be held; S locks may be released per 2PL rules. |
| Strict 2PL always means holding all S and X locks until the end. | That describes Rigorous 2PL; always check the terminology convention in the text. |
| Strict 2PL eliminates deadlocks. | Strict 2PL can still create deadlocks; the DBMS needs detection or prevention mechanisms. |
| Issuing `COMMIT` means locks are released instantaneously. | X locks are only released after the transaction truly finishes per the DBMS commit protocol. |
| Locking existing rows always prevents phantoms. | Range queries may need predicate/range/gap locks or equivalent mechanisms. |

## 10. Self-Check

**Scenario 1:** `T1` acquires `X(A)`, updates `A`, and then performs several more operations on `B`. `T2` requests `S(A)` right after `T1` updates `A`. Can `T2` read `A` before `T1` commits?

**Answer:** No. `T1` continues to hold `X(A)` until commit or rollback completes. `T2`'s request for `S(A)` must wait.

**Scenario 2:** `T1` updates `A` and then aborts. When can `T2` be granted a lock to read `A`?

**Answer:** After the DBMS finishes rolling back `T1`'s changes and releases `X(A)`. Then `T2` reads the restored value.

**Scenario 3:** `T1` releases `S(A)` in its shrinking phase, and then requests `X(B)`. Is this sequence valid under 2PL?

**Answer:** No. After releasing its first lock, `T1` has entered the shrinking phase and may not acquire any more locks. This rule applies to both Basic 2PL and Strict 2PL.

**Scenario 4:** `T1` and `T2` hold X locks on two different rows and wait for each other's lock. Does Strict 2PL resolve this situation on its own?

**Answer:** No. This is a deadlock. The DBMS must detect or prevent deadlocks; if a victim transaction is chosen, that transaction must roll back before the associated locks are released.

When analyzing an execution schedule, identify step by step which locks each transaction holds, which locks other transactions request, when each transaction enters its shrinking phase, and when commit/rollback actually completes. Under Strict 2PL, the decisive point for releasing write locks is always **transaction termination**, not when the write statement finishes.
