# Conservative Pre-Execution Locking and the Cost of Knowing the Data Set Upfront

In concurrency control, Two-Phase Locking (2PL) ensures that transactions can be ordered into an equivalent serial order. However, standard 2PL can still produce deadlocks: each transaction holds some locks while waiting for locks held by another transaction.

Conservative Two-Phase Locking (Conservative 2PL), also known as Static 2PL, changes when locks are acquired. A transaction must declare all data it will read or write and the lock modes required before beginning execution. The lock manager grants locks only when all of them can be granted simultaneously. If even a single lock is unavailable, the transaction waits without holding any locks.

In return, this protocol eliminates deadlocks caused by lock waiting within that mechanism itself. The price paid is that the application or system must know the target data set in advance. For dynamic queries, large data sets, or business logic where the target records can only be identified after reading other data, pre-declaration can be difficult and lead to over-locking.

## 1. Review of Two-Phase Locking

A transaction can request read and write locks on data:

- **Shared lock (S):** allows multiple transactions to read an object concurrently. An S lock is incompatible with an X lock on the same object.
- **Exclusive lock (X):** grants exclusive write access on an object. An X lock is incompatible with any other S or X lock on the same object.

Basic compatibility matrix:

| Held Lock | S Request | X Request |
|---|---:|---:|
| S | Granted | Must wait |
| X | Must wait | Must wait |

2PL divides the lock acquisition and release lifecycle into two phases:

1. **Growing phase:** the transaction can acquire additional locks or upgrade locks, but may not release any locks yet.
2. **Shrinking phase:** after releasing its first lock, the transaction must not acquire new locks or upgrade locks.

The key requirement is that a transaction must not return to the lock-acquisition phase once it has started releasing locks. Complying with 2PL guarantees conflict serializability, though standard 2PL itself does not eliminate deadlocks.

For example, transaction T1 acquires an X lock on row A and then waits for row B; T2 has already acquired an X lock on B and waits for A. T1 cannot proceed until T2 releases B, and T2 cannot proceed until T1 releases A. The two transactions form a wait cycle.

## 2. How Does Conservative 2PL Work?

Conservative 2PL requires a transaction to determine beforehand the complete set of objects to lock and the lock mode for each object. Before executing business statements, the transaction submits a combined lock acquisition request.

The lock manager processes the request according to these rules:

- If all locks in the requested set are compatible with currently held locks, grant all locks to the transaction.
- If at least one lock cannot be granted yet, grant none and make the transaction wait.
- Once all conditions are met, grant the entire lock set before the transaction begins reading or writing data.
- During execution, the transaction does not need to request any additional locks. It releases locks according to the chosen 2PL release rule.

Illustration:

```text
T1 declares: X(A), X(B)
       |
       v
Request simultaneous grant of both X(A) and X(B)
       |
       +---- Both available ----> Grant both -> Execute -> Release locks
       |
       +---- Any lock busy  ----> Wait, holding 0 locks
                                      |
                                      v
                              Wait until the entire set can be granted
```

The decisive point is that the transaction must not hold a partial lock set while waiting for the remainder. If it acquires A first, holds A, and then waits for B, the protocol falls back to incremental locking and no longer preserves Conservative 2PL's deadlock-avoidance guarantee.

## 3. Why Does the Protocol Avoid Deadlocks?

Lock-based deadlocks require a wait cycle: every transaction in the cycle must be holding at least one lock needed by the next transaction, while waiting for an additional lock held by another transaction.

In Conservative 2PL, a transaction waiting on its combined lock request holds no locks at all. A transaction that has been granted locks already holds every lock it needs and can execute without waiting for additional locks in its declared set. Therefore, a "hold one lock and wait for the next lock" cycle cannot form among transactions following the protocol.

Consider two money transfer transactions:

- T1 transfers funds from account A to B, needing X(A) and X(B).
- T2 transfers funds from B to A, also needing X(A) and X(B).

If T1 is granted both locks first, T2 waits without holding any lock. T1 finishes and releases its locks; only then is T2 granted its full lock set. The situation where T1 holds A waiting for B while T2 holds B waiting for A never occurs.

This condition applies to lock requests managed under the same protocol. It does not automatically eliminate deadlocks involving other resources such as application mutexes, file locks, external services, or a separate locking mechanism acquired in an inconsistent order. If a transaction holds database locks and waits on a resource outside the protocol, the system can still encounter application-level wait cycles.

## 4. Example: Transferring Funds Between Two Accounts

A transfer transaction needs to read and update the balances of two accounts. Because both rows are read and written, the transaction needs X locks on both rows from the outset.

Pseudocode describing a combined lock request:

```text
transfer(fromAccount, toAccount, amount):
    requiredLocks = {
        X(account[fromAccount]),
        X(account[toAccount])
    }

    lockManager.acquireAllOrWait(requiredLocks)

    try:
        source = read(account[fromAccount])
        target = read(account[toAccount])

        if source.balance < amount:
            rollback()
            return INSUFFICIENT_FUNDS

        source.balance = source.balance - amount
        target.balance = target.balance + amount

        commit()
        return SUCCESS
    finally:
        lockManager.releaseAccordingToProtocol(requiredLocks)
```

`acquireAllOrWait` is a hypothetical lock-manager operation: either grant the entire lock set, or make the transaction wait without granting any lock. This is pseudocode to explain the protocol, not the name of a standard SQL statement.

Once both locks are held, the transaction can check the balance and update both accounts without another transaction concurrently writing to those two rows. If another transaction transfers between the same two accounts in the reverse direction, it must wait until it is granted the full lock set before reading the balances.

In a real system, ensure the source and destination accounts are distinct or handle the case where they are identical so the same object is not declared twice with inconsistent handling. Also validate the transfer amount, record transfer history, and keep all updates within a single database transaction.

## 5. Why Must the Data Set Be Known Upfront?

Conservative 2PL needs two pieces of information before execution:

1. **Which objects will be accessed:** rows, pages, tables, lock ranges, or other objects depending on the DBMS's lock granularity.
2. **The final lock mode for each object:** S if read-only; X if it may be written. If a transaction will read and then update the same row, it must declare X upfront to avoid upgrading locks after starting.

This requirement fits workflows with small, predetermined lock sets, such as transferring between two known account IDs, updating a pre-selected batch of products, or processing a batch of records with an explicit key list.

It is harder to apply to queries whose targets depend on freshly read data. For example, a transaction finds all pending orders for a customer, and then based on each order's status decides which additional tables to update. Before running the query, the application may not know exactly which rows match the condition and which downstream rows will be involved.

The declared lock set must also cover the scope protecting query predicates, not merely rows that happen to exist at start time. If business logic depends on a condition such as "all enrollments for class X" or "all products in this price range", the transaction must also prevent another transaction from inserting new rows matching that condition during processing. Depending on the DBMS, this may require range locks (range/next-key locks), predicate locks, table locks, or a shared coordinator row.

Simply locking existing rows after running a `SELECT` does not necessarily protect against phantoms. Another transaction may insert a row matching the predicate if that range is not locked or if the isolation mechanism does not block insertion.

## 6. Costs of Pre-Declaration

### 6.1. Computing the Read and Write Sets

The application must know execution branches, data relationships, and possible operations in advance. For logic dependent on query results, determining the lock set may require additional analysis or redesigning the workflow.

If only a superset of the actual lock set is known, a safe covering set can be declared. However, rows not actually used remain locked throughout the transaction's runtime, reducing concurrent access for other transactions.

### 6.2. Early Locking and Holding Locks Longer Than Necessary

Once all locks are granted, a transaction may hold some locks from the very beginning even though it only uses them in its final step. For example, a transaction locks A, B, and C upfront, then reads A, processes B, and only updates C last. Meanwhile, another transaction needing C must wait even though the first transaction has not yet touched C.

If a transaction runs for a long time, holding many locks can increase wait times and lower throughput. Therefore, transactions should be kept short and declare only the data scope that genuinely needs protection.

### 6.3. Potentially Coarse-Grained Locking

When the exact rows cannot be known in advance, the system may have to lock a data range, a table, or a coordinator row to protect the business invariant. This makes the lock set deterministic, but many unrelated transactions may end up blocked by the same broad lock.

For example, if every class enrollment locks a single row representing the class, two students enrolling in the same class will be processed sequentially. This may be reasonable if each class has low concurrent enrollment; for a very high-traffic class, that coordinator row can become a bottleneck.

### 6.4. Long Waits and Starvation Risk

Conservative 2PL prevents lock-based deadlocks, but does not guarantee every transaction is served within bounded time. A transaction needing a large lock set can be continually delayed by other transactions. If the lock manager lacks a fairness policy, transactions can suffer starvation.

Lock request queues, priority policies, timeouts, and transaction duration limits still need to be designed. Deadlock-free does not mean wait-free or starvation-free.

## 7. Over-Locking and Scoping Strategies

When knowing the exact data set is difficult, several design strategies exist, each with its own trade-offs:

- **Declare the exact lock set:** efficient when the key list is known upfront, but requires deterministic business logic and data flow.
- **Declare a covering set:** lock every object that could possibly be accessed across execution branches. Easier to guarantee safety, but may lock more than necessary.
- **Range or predicate locking:** protects query predicates and prevents phantoms when supported by the DBMS. Requires understanding the exact range covered by the lock.
- **Lock a coordinator row:** transactions affecting the same data group must lock a representative row first. Simplifies the lock set, but serializes operations within the same group.
- **Separate discovery and update steps:** read a candidate list first using a snapshot, then acquire locks and re-verify the data once locked. Re-verification must protect the predicate or range where phantoms could arise; re-checking only previously seen IDs is insufficient if new rows can appear.

Never treat an unlocked discovery read as the final result. The data set can change between discovery and lock acquisition. After acquiring locks, the application must verify that business invariants still hold. If the query scope cannot be safely locked or verified, choose another mechanism such as `SERIALIZABLE`, an appropriate coordinator lock, or an atomic update design.

## 8. Differences Among Conservative, Strict, and Rigorous 2PL

These terms describe different aspects of the lock lifecycle:

| Protocol | Core Characteristic | Primary Goal |
|---|---|---|
| Basic 2PL | Has a lock-acquisition phase and a lock-release phase; no new locks after the first release. | Guarantees conflict serializability. |
| Conservative 2PL | Acquires all required locks before starting; waits without holding any locks if not all are available. | Avoids deadlocks caused by waiting for additional locks. |
| Strict 2PL | Holds X locks until commit or rollback; S locks may be released earlier per 2PL rules. | Prevents other transactions from reading or writing data updated by an uncommitted transaction, avoiding cascading rollbacks. |
| Rigorous 2PL | Holds both S and X locks until commit or rollback. | Retains all read/write permissions until the transaction ends. |

Conservative 2PL specifies **when locks are acquired**. Strict and Rigorous 2PL specify **when locks are released**. Both ideas can be combined: acquire all locks upfront to avoid deadlocks and hold X locks until commit for strict execution schedules.

If a Conservative 2PL protocol releases an X lock before the transaction commits, another transaction could read a value written by the first transaction that is not yet committed. If the first transaction rolls back, the subsequent reading transaction may have to roll back as well. Therefore, when cascading rollbacks must be avoided, combine Conservative 2PL with Strict 2PL or retain all locks until termination under Rigorous 2PL.

## 9. Applying Conservative 2PL in a DBMS

Conservative 2PL is a concurrency control protocol, not an isolation level that an application can enable by default with `SET TRANSACTION ISOLATION LEVEL`. Many relational DBMSs use locking, MVCC, or a combination of both; one should not assume they provide a standard SQL operation to request an all-or-none batch lock grant.

For instance, executing two consecutive `SELECT ... FOR UPDATE` statements can lock the first row and then wait on the second row. If another transaction does the reverse, a deadlock can still happen. Nor does a single multi-row locking query inherently guarantee that the DBMS acquires all locks atomically before returning results; lock order and timing depend on the product, execution plan, and DBMS documentation.

In production systems, consider the following approaches:

1. Use an API or lock manager that supports genuine atomic batch lock requests, if provided by the platform.
2. When the lock set is known, request locks in a consistent global order across all transactions to prevent wait cycles. This avoids deadlocks if all access paths follow that order, though it is not equivalent to atomic all-at-once lock acquisition.
3. Use a coordinator row or appropriate range lock to serialize conflicting operations under one ordering.
4. When using the DBMS's default locking mechanism, implement deadlock detection, timeouts, and full transaction retries as needed.

Do not rely on assumptions about lock order inferred solely from ID ordering in application code or `ORDER BY`. Verify product documentation and test across multiple concurrent connections. If an application requires deadlock freedom, every relevant write path must adhere to the same locking discipline.

## 10. When Should You Choose Conservative 2PL?

This protocol is better suited when:

- The set of rows or resources to access is known upfront, bounded, and relatively small.
- Each transaction requires multiple locks and deadlocks incur significant handling cost.
- Business logic can declare the S/X mode for each object upfront.
- Combined lock acquisition can be done reliably and transactions remain short.
- Contention levels allow locking the entire data set upfront without bottlenecking the system.

It is less suitable when:

- The data set is only discovered after multiple reads or depends on dynamic execution branches.
- Transactions access a large number of rows or a continuously changing range of data.
- Broad range locks force many unrelated operations to wait on each other.
- Transactions run long, call external services, or wait on user input while holding locks.
- The DBMS lacks an appropriate batch-locking mechanism and the application cannot enforce a global lock order.

In those cases, Basic/Strict 2PL combined with deadlock detection and retries, optimistic locking, atomic updates, or `SERIALIZABLE` may be more appropriate. The choice depends on the invariants to protect, data structure, and actual DBMS behavior.

## 11. Design and Verification Process

When considering Conservative 2PL for a workflow, follow these steps in order:

1. Identify invariants and all data that the transaction may read or write.
2. Determine the final lock mode for each object; if a row may be updated, declare X from the beginning.
3. Identify predicates or ranges that must be protected to prevent newly inserted rows from altering business outcomes.
4. Check whether the platform supports granting the entire lock set before execution. If acquiring locks individually, define a global ordering rule and ensure all access paths follow it.
5. Decide lock-release timing: Strict 2PL if X locks must be held until termination; Rigorous 2PL if both S and X must be held.
6. Set timeouts, fairness policies, and transaction duration limits to handle long waits and starvation.
7. Test overlapping concurrent transactions, including intersecting lock sets, reversed account orderings, predicates with concurrent inserts, and rollbacks.
8. Measure wait times, lock counts, delayed transaction rates, throughput, and latency under representative load.

A key test is having two transactions request overlapping lock sets. Verify that a transaction not granted its full set holds zero locks, and that a transaction granted its full set completes without waiting for additional locks in that set. Also verify whether other write paths adhere to the same protocol.

## 12. Checklist Before Using Conservative 2PL

- [ ] All rows, ranges, or resources a transaction may access are known upfront.
- [ ] Correct S/X modes are declared for each object; no unexpected lock upgrades occur after starting.
- [ ] Necessary predicates/ranges are protected to prevent phantoms.
- [ ] The lock manager grants the entire lock set atomically or grants zero locks while waiting.
- [ ] All related transactions follow the same protocol or the same lock ordering.
- [ ] Decided between Strict or Rigorous locking if cascading rollbacks must be avoided.
- [ ] Transactions are short enough and lock sets are no broader than necessary.
- [ ] Timeout, fairness, and starvation-handling policies are in place.
- [ ] Tested with multiple concurrent connections and measured impact on throughput and latency.

Conservative 2PL trades deadlock handling for the requirement to know the lock set upfront. When accessed data is clear and can be locked entirely before execution, it is a straightforward way to eliminate wait cycles from incremental locking. When the data set shifts based on query results or dynamic business rules, the cost of determining and holding the lock set may outweigh the benefits. Decisions should rest on the ability to declare accurate lock sets, required lock scope, and workload contention.
