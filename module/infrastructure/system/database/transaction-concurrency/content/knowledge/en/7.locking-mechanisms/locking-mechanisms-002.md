# Compatibility Matrix and Lock Wait Queues

When multiple transactions access the same data simultaneously, the database management system (DBMS) must decide which transaction can proceed and which must wait. The lock manager makes that decision based on the **lock mode**, the **locked resource**, the currently granted locks, and the pending requests.

Two concepts are closely tied together:

- **Lock compatibility matrix:** indicates whether two lock modes can coexist on the same resource.
- **Lock wait queue:** stores requests that cannot be granted immediately and helps the DBMS process them when held locks are released.

Understanding these two mechanisms explains why a statement has to wait, why a read transaction can still block a write transaction, and why sometimes a lock request that is compatible with the currently held lock still has to wait.

## 1. A Lock Consists of a Resource and a Mode

A lock request is always associated with a **lock resource** and a **lock mode**.

The resource can be a row, an index key, a data page, or an entire table. A DBMS may use different levels of granularity depending on the operation type, storage structure, and locking strategy. The lock mode describes the privilege that the transaction wants on that resource.

For example, when a transaction reads a row, the DBMS may request a shared lock on the row. When a transaction modifies a row, the DBMS needs an exclusive lock to ensure that other transactions do not simultaneously modify the same resource in a conflicting manner.

At any moment, a lock request is typically in one of two primary states:

- **Granted:** the transaction holds the lock and is permitted to proceed with operations within the scope of that lock's privileges.
- **Waiting/pending:** the request has not yet been granted because it conflicts with another lock or because of the DBMS's queuing policy.

The compatibility matrix answers whether a new request can be granted concurrently with the locks currently held on the same resource. It does not by itself determine the entire execution schedule of transactions; queues and lock scheduling policies also participate in the final decision.

## 2. Basic Compatibility Matrix: S and X

The two most common modes are:

- **S (Shared lock):** used for reading. Multiple transactions can simultaneously hold S on the same resource because read operations do not modify data.
- **X (Exclusive lock):** used for modifying data or performing operations that require exclusive access. When one transaction holds X, another transaction cannot obtain S or X on the same resource under the basic matrix.

Basic compatibility matrix:

| Currently Held Lock | New S Request | New X Request |
|---|---:|---:|
| S | Yes | No |
| X | No | No |

Reading the matrix row by row:

- If the resource currently has S, another S request is compatible and can be granted. An X request conflicts and must wait.
- If the resource currently has X, both S and X requests conflict and must wait.
- If there are no conflicting locks, the DBMS can grant the lock immediately, provided the request also satisfies other scheduling conditions and locking policies.

For example, transaction T1 reads row `Account(42)` and holds S. T2 wants to update that same row and therefore requests X. T2 must wait for T1 to finish or release S. Conversely, if T2 only reads that row and requests S, both transactions can read concurrently.

The key point is that the matrix applies to **the same lock resource**. An S lock on row A does not automatically conflict with an X lock on row B. However, locks at different granularities such as table and row can interact with each other through intention locks in a hierarchical locking system.

## 3. Intention Locks and Update Locks

In systems supporting multiple-granularity locking, S and X alone are usually insufficient to fully describe how the DBMS coordinates table locks with row locks. Many DBMSs add intention locks (intent locks) and update locks.

The names below are common in SQL Server-style locking models. Exact details and matrices can differ across DBMSs; when working with a specific DBMS, consult that system's documentation.

| Mode | Full Name | Meaning |
|---|---|---|
| IS | Intent Shared | The transaction intends to acquire S locks at a lower level, such as row locks within a table. |
| IX | Intent Exclusive | The transaction intends to acquire X locks at a lower level. |
| SIX | Shared with Intent Exclusive | The transaction holds S on the current resource and intends to acquire X on lower-level resources. |
| U | Update | The transaction reads a resource with the intent of possibly updating it later; this lock facilitates conversion to X. |
| S | Shared | Allows concurrent reading with compatible locks. |
| X | Exclusive | Grants exclusive access to the resource. |

### 3.1. Why Are Intention Locks Needed?

Suppose T1 wants to update a row in the `Orders` table. T1 can hold IX on the table and X on the row to be modified. IX on the table informs the DBMS that there is an exclusive lock underneath the table.

Meanwhile, T2 wants to exclusively lock the entire table. The DBMS can check the lock at the table level and detect that IX exists. T2 does not need to scan every row to detect the conflict. Intention locks help coordinate lock levels and prevent a situation where one transaction locks a table while another transaction holds locks on rows inside that table.

IS and IX are called intention locks because they express a plan to lock at a lower level. IS or IX by itself does not mean the transaction has locked all rows in the table.

### 3.2. Common Extended Matrix

The following table shows the typical compatibility relationships for the six modes IS, S, U, IX, SIX, and X. Rows represent the currently held lock; columns represent the mode requested by a new transaction. A ✓ indicates compatible; an ✗ indicates conflict.

| Held \ Requested | IS | S | U | IX | SIX | X |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| IS | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ |
| S | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| U | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| IX | ✓ | ✗ | ✗ | ✓ | ✗ | ✗ |
| SIX | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| X | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |

This matrix can be read through several representative cases:

- IS is compatible with many modes because it only signals an intention to lock at a lower level. IS is incompatible with X on the same resource.
- S is compatible with IS, S, and U. S is incompatible with IX, SIX, or X on the same resource.
- IX is compatible with IS and IX. Two transactions can simultaneously signal that they will exclusively lock lower-level parts, as long as the actual lower-level locks do not conflict.
- SIX is compatible only with IS in this matrix. It combines read access on the current resource with the intent to update lower-level parts.
- X is incompatible with every other mode on the same resource.

Do not apply this extended matrix mechanically to every DBMS or every lock type. A system may add range lock modes, index key locks, or specialized modes for a specific data structure. The general principle remains checking compatibility on the exact resource type and locking model implemented by the DBMS.

### 3.3. Locks at Different Granularities

Intention locks explain why two locks need not be on the exact same resource yet still be coordinated. For example:

1. T1 holds IX on the `Orders` table and X on the row with `order_id = 42`.
2. T2 wants to read the entire table and requests S on the table.
3. S on the table is incompatible with IX held on the table, so T2 must wait.

If T2 only reads a specific row, the DBMS may request IS at the table level and S at the row level. IS is compatible with IX at the table level; the actual conflict is checked next at the row level. If T1 holds X on the exact row T2 wants to read, T2 must wait on that row resource. If T2 reads a different row, both transactions can proceed concurrently.

Therefore, when analyzing a locking scenario, you must identify both the **resource level** and the **lock mode**. Seeing only S or X while ignoring the lock level can lead to wrong conclusions about conflicts.

## 4. How Does the DBMS Grant Locks?

A lock request typically goes through the following high-level steps:

1. A transaction requests a lock mode on a resource.
2. The lock manager looks up the locks already granted on that resource.
3. The lock manager checks the new request against each held lock using the compatibility matrix.
4. If the request is compatible and allowed by the queuing policy, the DBMS grants the lock and the transaction continues.
5. If the request conflicts or must wait behind a pending request according to the DBMS policy, the request is placed into a waiting state.
6. When a lock is released or an earlier request is processed, the lock manager re-evaluates waiting requests and grants eligible locks.

The state of a resource can be visualized as follows:

```text
Resource: Account(42)

Granted locks:
  T1: S  [GRANTED]

Wait queue:
  T2: X  [WAITING]
```

T2 requests X while T1 holds S, so T2 has not been granted the lock yet. When T1 commits or rolls back and S is released, the lock manager can grant X to T2 if no other requests or constraints prevent it.

A transaction waiting for a lock usually cannot proceed with the statement that needs that resource. Other independent operations in the system can still run; one transaction waiting does not mean the entire DBMS stops.

## 5. Lock Wait Queues and Processing Order

The lock wait queue stores requests that have not yet been granted. Each request may be associated with a transaction, a resource, a lock mode, and a waiting state. The DBMS uses this information to decide which request can be granted after the lock state changes.

### 5.1. A Compatible Request May Still Have to Wait

Suppose T1 holds S on resource R. T2 requests X and therefore must wait. Then T3 requests S. Looking solely at the compatibility matrix against the currently granted lock, T3's S is compatible with T1's S.

However, if the DBMS always lets new requests bypass an older waiting X request, a continuous stream of read requests could force T2 to wait for a very long time. To mitigate writer starvation, the DBMS may preserve priority order for older requests and make T3 wait behind T2.

```text
Resource R

Held:
  T1: S  [GRANTED]

Illustrative wait queue:
  T2: X  [WAITING - arrived first]
  T3: S  [WAITING - arrived later]
```

This is an example of a queuing policy that prioritizes by arrival order. Actual policies differ across DBMSs: some systems allow a compatible request to bypass waiting requests under certain conditions, while others prioritize older requests to ensure fairness. Thus, you cannot deduce a strict FIFO rule solely from the compatibility matrix.

### 5.2. Head-of-Line Blocking

When the request at the head of the queue cannot yet be granted, requests behind it may be held back even if they are compatible with the currently granted locks. This phenomenon is commonly called **head-of-line blocking**.

Head-of-line blocking represents a trade-off between throughput and fairness. Allowing new requests to jump ahead can increase short-term completed operations, but an older conflicting request risks waiting indefinitely. Prioritizing older requests helps prevent starvation, but can force compatible requests behind them to wait longer.

### 5.3. There Is No Single Global Queue for All Locks

Normally, requests are managed per resource or within internal structures of the lock manager. Two requests on two independent rows do not necessarily queue behind each other. A table-lock request can interact with lower-level locks through intention locks, but that does not turn every lock request in the database into a single queue.

## 6. Lock Conversion and Conversion Queues

A transaction may hold one lock mode and then request a stronger mode on the same resource. This is called **lock conversion** (or **lock upgrade**).

For example, T1 reads a row and holds S. After checking the value, T1 wants to update that row and requests conversion from S to X. The DBMS can complete the conversion only when X is compatible with all remaining locks on the resource.

If another transaction also holds S and also wants to convert to X, the two transactions can create a deadlock:

```text
T1 holds S(R)                       T2 holds S(R)
T1 requests upgrade to X            T2 requests upgrade to X
T1 must wait for T2 to release S    T2 must wait for T1 to release S
```

Neither transaction can resolve this wait on its own because each holds a lock that the other needs. The DBMS can detect the wait cycle and choose one transaction as a victim to roll back.

Some DBMSs have the U (update lock) mode to reduce a common type of conversion deadlock. A transaction acquires U when reading data with the intent to possibly update it later. U is compatible with S, so other transactions can still read; however, only one transaction can hold U on the same resource under the matrix shown above. When the transaction decides to modify the data, it converts U to X. This approach reduces the chance of multiple transactions holding S and simultaneously upgrading to X.

U locks do not eliminate all deadlocks. Transactions can still deadlock when locking multiple resources in different orders or when combining multiple lock types.

## 7. Distinguishing Blocking and Deadlock

Both phenomena cause transactions to wait, but their causes differ.

**Blocking:** a transaction must wait for a lock because another transaction holds a conflicting lock. Once the lock-holding transaction completes and releases the lock, the waiting transaction can proceed.

**Deadlock:** a group of transactions forms a wait cycle. Each transaction holds a resource needed by another transaction in the cycle, so none can proceed without intervention.

Classic deadlock example:

```text
T1: holds X(A), then requests X(B)
T2: holds X(B), then requests X(A)

T1 waits for T2 to release B
T2 waits for T1 to release A
```

Wait relationships can be represented with a wait-for graph: each node is a transaction; an edge `T1 → T2` means T1 is waiting for a resource held by T2. If the graph contains a cycle, the system has a deadlock.

The lock queue shows which requests are waiting on a resource. The wait-for graph helps the DBMS or monitoring tools identify deadlock cycles. These two structures are related, but they are not the same thing.

## 8. When Are Locks Released?

Release timing depends on the lock mode, transaction isolation level, resource type, and DBMS rules.

- X locks used to protect modifications are typically held until the transaction commits or rolls back.
- S locks may be released earlier or held until the end of the transaction depending on the isolation level and DBMS mechanism.
- Locks used to protect ranges or query predicates may have their own retention periods and rules to prevent changes that violate the isolation level.

When a lock is released, the lock manager evaluates waiting requests. A granted request can wake up the corresponding transaction to resume its statement.

If a transaction holds locks for too long, other transactions can be blocked for a long time as well. Common causes include long-running transactions, applications keeping a transaction open while waiting on external operations, queries updating many rows, or read statements requiring strong locks due to the active isolation level.

DBMSs typically provide timeout mechanisms or request cancellation for waiting requests. Timeouts bound wait duration, but do not automatically fix the root cause of contention. Deadlocks are usually handled by detection mechanisms that select a transaction to roll back; this is a different mechanism from ordinary lock timeouts.

## 9. Locking Many Rows and Lock Escalation

When a transaction locks many rows, the DBMS must manage many lock entries. This consumes memory and management overhead. Some DBMSs may perform **lock escalation**: replacing many fine-grained locks with a single coarser-grained lock, such as converting many row locks into a table lock.

Escalation can reduce lock management overhead, but a coarser-grained lock often reduces the ability of other transactions to concurrently access independent rows in the table. For example, T1 updates only a subset of rows, yet after escalation holds X at the table level; T2 wanting to read a different row in the table may have to wait.

Not all DBMSs escalate in the same way, and escalation thresholds or conditions can depend on configuration, memory pressure, and lock type. When investigating blocking, check the actual locked resource rather than assuming a statement locks only the specific rows it mentions.

## 10. Example of Tracing a Lock Wait Queue

Suppose two transactions operate on `Inventory(item_id = 7)`.

```sql
-- Transaction T1
BEGIN;
SELECT quantity
FROM Inventory
WHERE item_id = 7;
-- In the locking model under consideration, T1 holds S on the row.
```

While T1 has not yet ended, T2 executes an update:

```sql
-- Transaction T2
BEGIN;
UPDATE Inventory
SET quantity = quantity - 1
WHERE item_id = 7;
-- T2 needs write access, so it requests X on the row.
-- X conflicts with T1's S; T2 must wait.
```

Conceptual state:

| Transaction | Resource | Mode | Status |
|---|---|---|---|
| T1 | Inventory(7) | S | Granted |
| T2 | Inventory(7) | X | Waiting |

When T1 completes:

```sql
-- Transaction T1
COMMIT;
```

The DBMS releases T1's S lock. If there are no other conflicting requests or constraints, T2's X is granted and the UPDATE statement proceeds. After T2 completes, the DBMS releases the X lock:

```sql
-- Transaction T2
COMMIT;
```

This example illustrates the general principle. Exact SQL syntax, when read locks are acquired, and when locks are released can differ by DBMS and isolation level. Some systems use MVCC to serve many read operations using data versions; in those cases, an ordinary read query may not acquire S in the manner illustrated. Write operations still must coordinate to avoid conflicting updates.

## 11. How to Analyze a Blocking Scenario in Practice

When a statement slows down due to lock waits, identify each item in order:

1. **Which transaction is waiting?** Find the session or transaction in a lock-wait state.
2. **Which transaction is blocking?** Identify the session holding the conflicting lock and when its transaction started.
3. **Which resource is contended?** Is it a row, index key, page, table, or data range?
4. **Which modes are held and requested?** Compare the two modes against the DBMS's compatibility matrix.
5. **Why hasn't the lock been released?** Check for long-open transactions, long-running statements, uncommitted/un-rolled-back application flows, or queries waiting on another operation.
6. **Is there a wait cycle?** If yes, this may be a deadlock; if not, it is more likely ordinary blocking.

When resolving blocking, it is usually good practice to shorten transaction lifetimes, update resources in a consistent order, create appropriate indexes to reduce the number of rows scanned, and keep transactions scoped strictly to necessary database work. Changing isolation levels or locking mechanisms should be guided by the application's data consistency requirements.

Skipping read locks should not be treated as a default fix. For instance, an option to read uncommitted data may avoid waits in some scenarios, but in return the application may read unconfirmed values, inconsistent data, or non-repeatable results. Choose a solution based on the data semantics the application requires.

## 12. Key Takeaways

- Compatibility is determined by **lock modes on the same resource**; lock granting is also influenced by queue order and DBMS policy.
- S generally allows multiple transactions to read concurrently; X requires exclusive access and conflicts with other modes on the same resource.
- IS and IX signal intent to lock at lower levels, helping coordinate table, page, and row locks.
- The wait queue holds ungranted requests. Priority policies can force a new request that is compatible with held locks to still wait behind an older request.
- Converting S to X can cause deadlocks if multiple transactions upgrade simultaneously; U is one mechanism that mitigates some such cases.
- Blocking ends when the lock is released. Deadlocks involve a wait cycle and require detection and cycle-breaking mechanisms.
- Exact matrices, queuing policies, release timing, and lock escalation depend on the DBMS. When diagnosing issues, use the documentation and monitoring tools of the DBMS you are operating.
