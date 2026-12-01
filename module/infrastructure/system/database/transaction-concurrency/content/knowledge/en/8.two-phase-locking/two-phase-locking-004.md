# Rigorous 2PL and Holding Both Read and Write Locks

In a database management system, two transactions may access the same data while running. If one transaction is reading an account while another updates that account's balance, the system must decide which transaction proceeds and which must wait. Locking resolves this problem by requiring transactions to request access permissions on data before reading or writing.

Rigorous Two-Phase Locking (Rigorous 2PL) is a variant of the two-phase locking protocol. Its distinguishing feature lies in when locks are released: a transaction holds **both read locks and write locks until it commits or aborts**. Therefore, another transaction cannot overwrite data that the current transaction is reading, nor can it read or write data that the current transaction is modifying, until the current transaction ends.

## 1. Review of Read Locks and Write Locks

A lock represents a transaction's access right to a data object, such as a row, a data page, or an entire table. The two commonly used basic lock modes are:

- **Shared lock (S-lock, shared/read lock):** a transaction needing to read data requests an S-lock. Multiple transactions can hold S-locks on the same object simultaneously because read operations do not alter data.
- **Exclusive lock (X-lock, exclusive/write lock):** a transaction needing to write or update data requests an X-lock. When a transaction holds an X-lock, no other transaction may hold an S-lock or X-lock on the same object.

> Lock compatibility table for a data object:

| Held Lock | S-lock Request | X-lock Request |
| --- | --- | --- |
| S-lock | Granted | Must wait |
| X-lock | Must wait | Must wait |

You can read the table as follows:

- S-lock is compatible with S-lock: multiple transactions can read the same data.
- S-lock conflicts with X-lock: a transaction reading under the locking protocol blocks another transaction from writing that data.
- X-lock conflicts with both S-lock and X-lock: while a transaction is writing, other transactions must wait before reading or writing the same data.

Locks do not necessarily operate on individual columns. Depending on the DBMS and lock granularity, locks may apply to rows, pages, tables, or data ranges. Locking larger objects can simplify lock management, but may cause unrelated transactions to wait on each other.

## 2. The Two-Phase Principle (Two-Phase Locking)

The Two-Phase Locking (2PL) protocol divides a transaction's locking lifecycle into two phases:

1. **Growing phase:** the transaction may request additional locks and upgrade an S-lock to an X-lock. During this phase, the transaction must not release any locks.
2. **Shrinking phase:** the transaction begins releasing locks. Once it has released its first lock, the transaction must not request any new locks or upgrade locks.

The boundary between the two phases is the moment the transaction releases its first lock. A transaction may hold multiple locks during the growing phase; once it enters the shrinking phase, the set of locks it holds can only shrink.

Example of a transaction reading A and then updating B:

```text
BEGIN
  S-lock(A)
  read(A)

  X-lock(B)
  write(B)

  COMMIT
  unlock(A)
  unlock(B)
```

The transaction acquires locks on A and B before releasing any lock, so lock acquisition follows the growing phase. At commit, the transaction releases its locks and finishes. This is also the lock-retention pattern used by Rigorous 2PL: all locks are held until the end of the transaction.

2PL is significant for correctness: if every transaction follows the protocol, the resulting execution schedule is **conflict-serializable**. In other words, the outcome of read/write operations can be viewed as equivalent to some serial execution order, even though the actual system may interleave operations across transactions.

However, the basic two-phase rule only constrains the order of lock acquisition and release. It does not mandate holding every lock until commit. A transaction may begin releasing locks before commit, provided it acquires no further locks after releasing one. The differences among 2PL variants lie primarily in which lock types they retain until termination.

## 3. How Does Rigorous 2PL Work?

Rigorous 2PL requires a transaction to hold **every S-lock and X-lock** it has acquired until the transaction commits or aborts. Before that point, the transaction releases neither read locks nor write locks.

General workflow:

1. When needing to read an object, the transaction requests an S-lock on that object.
2. When needing to write, the transaction requests an X-lock. If it already holds an S-lock and later needs to write the same object, it may request an upgrade from S-lock to X-lock.
3. If the requested lock is incompatible with a lock held by another transaction, the request is placed in a waiting state.
4. Only when the transaction commits or aborts does the system release all locks held by the transaction.

Because S-locks are also held until the end of the transaction, a reading transaction can make a writing transaction wait. This is the primary characteristic distinguishing Rigorous 2PL from Strict 2PL under the common textbook definition.

### Example: A Read Lock Blocks a Writing Transaction

Suppose A is the inventory count of a product. T1 needs to read the count for calculation, while T2 wants to update that count.

| Time | Transaction T1 | Transaction T2 |
| --- | --- | --- |
| 1 | Request S-lock(A), granted | |
| 2 | Read A = 10 | |
| 3 | Continue processing, still holding S-lock(A) | Request X-lock(A), must wait because T1 holds S-lock |
| 4 | COMMIT, release S-lock(A) | Still waiting until lock is released |
| 5 | | Granted X-lock(A), update A = 9 |
| 6 | | COMMIT, release X-lock(A) |

At time 3, T2 cannot update A even though T1 has already finished reading A. T1 might still be performing other steps based on the value it read. Rigorous 2PL keeps the S-lock until T1 terminates to prevent another transaction from modifying A during that interval.

If T1 aborts instead of committing, T1 releases its locks after the transaction cancellation is processed. T2 proceeds only after the locks are released; T2 cannot update A while T1 still holds the S-lock.

### Example: A Write Lock Blocks Both Reads and Writes

Suppose T1 is modifying the balance of account A. T1 needs an X-lock because a write operation must execute exclusively.

```text
T1: X-lock(A)       -> granted
T1: write(A, 900)

T2: S-lock(A)       -> must wait
T3: X-lock(A)       -> must wait

T1: COMMIT
T1: unlock(A)

T2: S-lock(A)       -> granted, reads committed value
T3: X-lock(A)       -> granted only when no conflicting locks remain
```

While T1 holds X-lock(A), both T2's read request and T3's write request must wait. As a result, T2 cannot read the uncommitted value T1 just wrote. Only after T1 finishes and releases its locks can waiting transactions be granted locks according to compatibility rules and the DBMS's queuing policy.

## 4. How Does Rigorous 2PL Differ from Strict 2PL and Basic 2PL?

These three names frequently appear together because all rely on the two-phase rule, yet they differ in lock-retention requirements.

| Protocol | When S-locks Can Be Released | When X-locks Can Be Released | Key Characteristics |
| --- | --- | --- | --- |
| Basic 2PL | Can be released during shrinking phase, before transaction ends | Can be released during shrinking phase, before transaction ends | Guarantees conflict serializability, but can produce non-strict schedules and lead to cascading rollbacks |
| Strict 2PL | Can be released before transaction ends, after entering shrinking phase | Held until commit or abort | Prevents other transactions from reading/writing data written by an unfinished transaction; supports simpler recovery |
| Rigorous 2PL | Held until commit or abort | Held until commit or abort | Holds all locks until the end of the transaction; other transactions must wait even when writing data that the current transaction only read |

Key points to remember:

- **Basic 2PL** only requires following the two phases. It does not require write locks to be held until commit.
- **Strict 2PL** holds X-locks until the transaction terminates. Under the standard definition, S-locks may be released earlier.
- **Rigorous 2PL** holds both S-locks and X-locks until the transaction terminates.

Example illustrating the difference between Strict 2PL and Rigorous 2PL: T1 reads A using an S-lock and no longer needs to read A. Under Strict 2PL, T1 can release S-lock(A) during its shrinking phase; T2 can then request X-lock(A) and update A even though T1 has not yet committed. Under Rigorous 2PL, T1 retains S-lock(A), so T2 must wait until T1 commits or aborts.

Terminology can vary slightly across textbooks or database engines. When reading technical documentation, check the exact retention rules for S-locks and X-locks rather than relying solely on the label "strict". In this lesson, Strict 2PL means holding X-locks until the end of the transaction, whereas Rigorous 2PL holds both lock types.

## 5. Why Hold Read Locks Until the End of the Transaction?

Holding S-locks longer reduces concurrency, but it provides stronger guarantees about transaction ordering.

### Preventing Data Modification While the Transaction Still Uses Read Results

When T1 reads A, S-lock(A) prevents T2 from acquiring X-lock(A). Hence, the value of A cannot be altered by T2 until T1 finishes. T1 can continue processing based on the data it read without facing another transaction overwriting that same object mid-execution.

### Commit Order Matches the Equivalent Serial Order

Rigorous 2PL still satisfies 2PL and thus guarantees conflict serializability. Because a transaction holds all locks until termination, any conflicting transaction must wait for it to finish before acquiring the corresponding lock. For committed transactions, the commit order therefore aligns with their equivalent serial order.

For example, if T1 holds S-lock(A) first and T2 needs X-lock(A), T2 can only proceed after T1 terminates. T1 terminates before T2 on this conflict, so the execution schedule can be ordered as T1 followed by T2. Similarly, if T1 holds X-lock(A), T2 must wait before reading or writing A.

### Avoiding Dirty Reads and Limiting Cascading Rollback Errors

When a transaction writes data using an X-lock, it holds that lock until commit or abort. Other transactions cannot read or write the same object while the new value remains unconfirmed. This prevents dirty reads and dirty writes on the locked object.

If the writing transaction aborts, the system does not have to deal with another transaction having read its uncommitted value and needing to roll back as well. This property makes transaction recovery easier to manage. Holding S-locks until transaction end adds the ability to prevent writers from intervening while a reader is still active.

## 6. Costs and Limitations of Rigorous 2PL

Rigorous 2PL trades higher protection for longer wait times. Holding locks longer means more requests can be blocked.

### Reduced Concurrency

Two transactions that only read the same row can still run concurrently because S-lock is compatible with S-lock. However, if a transaction holds an S-lock, every transaction wanting to write that row must wait until the reading transaction finishes. A long-running read query can queue up updating transactions even after the read query has already fetched the data it needed.

### Deadlocks Can Still Occur

Rigorous 2PL does not eliminate deadlocks. A common scenario occurs when two transactions both hold S-locks and both attempt to upgrade to X-locks:

```text
T1: S-lock(A)          -> granted
T2: S-lock(A)          -> granted because S/S are compatible

T1: request X-lock(A)  -> waits for T2 to release S-lock(A)
T2: request X-lock(A)  -> waits for T1 to release S-lock(A)
```

T1 waits for T2 while T2 waits for T1. Neither can proceed on its own, creating a deadlock. Because Rigorous 2PL does not allow releasing locks before transaction termination, the DBMS typically must detect the wait cycle and choose a victim transaction to roll back. Once that transaction terminates and releases its locks, the remaining transaction can proceed.

Ways to reduce deadlock risk include:

- Acquiring locks in a consistent order across transactions, such as always locking accounts with smaller IDs first.
- If you know upfront that data will be modified, consider requesting an X-lock from the outset rather than having multiple transactions acquire S-locks and attempt simultaneous upgrades.
- Keep transactions short; avoid waiting for user input or calling external services while holding locks.
- Lock only the necessary data scope and ensure queries have appropriate indexes to avoid locking excessive rows.
- Monitor deadlocks, configure reasonable timeout policies, and design applications to retry transactions chosen as deadlock victims.

### Potential Long Waits or Starvation

A long-running read transaction can hold an S-lock and force many write transactions to wait. If the system continually prioritizes incoming requests or uses an unfair queuing policy, a transaction may wait for an excessively long time. DBMSs typically combine lock-granting policies, timeouts, and lock-wait monitoring to mitigate this issue.

### Does Not Automatically Solve All Query-Scope Issues

Locking existing rows does not always stop another transaction from inserting a new row that satisfies a query predicate. For example, T1 reads all orders with `status = 'OPEN'`. If T1 only holds S-locks on existing rows, T2 can insert a new OPEN order unless the system locks the corresponding range or predicate.

To prevent phantoms, the DBMS requires range locks, gap locks, or predicate locks suited to how the query executes. Thus, 2PL guarantees depend on both the locked objects and whether the protocol locks the full relevant data scope.

## 7. At What Granularity Are Locks Granted?

Rigorous 2PL specifies **when locks are acquired and released**, whereas lock granularity specifies **the scope of data protected by a lock**. These two concepts are related but distinct.

- **Row-level locking:** locks a specific row. This level typically allows multiple transactions to update different rows concurrently.
- **Page-level locking:** locks a page containing multiple rows. One transaction may inadvertently block another transaction needing a different row on the same page.
- **Table-level locking:** locks the entire table. Management can be simpler, but the blocking scope is broad.
- **Range or predicate locking:** protects a set defined by a condition, useful when phantoms must be prevented.

Some DBMSs also use intention locks to indicate an intent to lock at a finer level when managing multi-granularity locks. These details depend on the DBMS; Rigorous 2PL's principle remains that all locks acquired by a transaction must be held until it terminates.

## 8. Rigorous 2PL in Practice

Rigorous 2PL is a clear locking model, useful when an application requires transactions with strong serial ordering and can accept reads blocking writes. Even so, do not assume every `SELECT` statement in every database acquires an S-lock and holds it until commit.

Many DBMSs use Multi-Version Concurrency Control (MVCC). With MVCC, a reading transaction can view a data version consistent with a snapshot without blocking other transactions from writing new versions. This approach often improves concurrency between readers and writers, though exact isolation levels and guarantees vary by DBMS. MVCC, snapshot isolation, and Rigorous 2PL are distinct concepts; they cannot be treated as equivalent merely because all help transactions read consistent data.

When working with a specific DBMS, check its documentation on isolation levels, locking behavior, lock timeouts, and deadlock handling. If an application requires Rigorous 2PL-like behavior, verify that the DBMS actually holds both read and write locks until the end of the transaction, and locks the exact data scope the query depends on.

Several habits help transactions use locks more effectively:

1. Start transactions close to when reads/writes are needed and commit as soon as database work finishes.
2. Avoid keeping transactions open while calling APIs, sending emails, waiting on users, or performing time-consuming work outside the database.
3. Lock objects in a consistent order across processing flows.
4. Use appropriate indexes to narrow the number of rows read and locked.
5. Track lock wait times, deadlocks, and long-running transactions to identify bottlenecks.
6. Design error handling so transactions can roll back and retry when chosen as deadlock victims by the DBMS.

## 9. Comprehensive Scenario

Suppose an e-commerce system has two transactions:

- T1 reads inventory counts A and B to check whether there is sufficient stock for an order.
- T2 updates inventory count A after another order is confirmed.

Under Rigorous 2PL, T1 acquires S-lock(A) and S-lock(B). When T2 requests X-lock(A), T2 must wait because T1 still holds S-lock(A), even if T1 has finished reading A without yet committing. If T1 commits, the locks are released and T2 can update A. If T1 aborts, the locks are likewise released after the transaction is rolled back.

This ensures T1's check result cannot be altered on A or B by another transaction while T1 is still running. In return, a long-running order-reading transaction can delay inventory-updating transactions. If the system has heavy read traffic and requires readers not to block writers, an MVCC-based mechanism may be more suitable, depending on required isolation and consistency guarantees.

When choosing Rigorous 2PL, weigh both sides: it provides easy-to-reason-about locking rules and clear commit ordering, yet holding S-locks can reduce throughput and increase lock contention. The decision must consider consistency requirements, transaction duration, contention levels, and the application's deadlock-handling capability.

## 10. Key Points to Remember

- 2PL has a growing phase for acquiring locks and a shrinking phase for releasing locks; once a lock is released, no more locks may be acquired.
- An S-lock allows multiple transactions to read concurrently; an X-lock is exclusive against both other read and write requests on the same object.
- Strict 2PL holds X-locks until commit/abort; Rigorous 2PL holds both S-locks and X-locks until commit/abort.
- Holding S-locks until the end of the transaction allows readers to block writers, even after the read operation itself has finished.
- Rigorous 2PL guarantees conflict serializability and keeps commit order aligned with the equivalent serial order; it also prevents other transactions from accessing data locked with an X-lock by an unfinished writer.
- In exchange, the protocol can reduce concurrency, increase wait times, and remain susceptible to deadlocks.
- Lock scope, phantoms, MVCC, and DBMS-specific behavior must be evaluated separately when applying it to real-world systems.
