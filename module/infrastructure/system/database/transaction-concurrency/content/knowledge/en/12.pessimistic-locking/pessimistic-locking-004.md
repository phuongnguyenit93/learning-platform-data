# Row Selection, Lock Ordering, and Actual Lock Footprint

When a transaction needs to read or update data concurrently used by another transaction, the DBMS can use locks to coordinate access. Effective lock design must answer three questions: which rows or data conditions must the transaction protect, in what order will transactions acquire locks, and which resources does the DBMS actually lock when running the statements.

These three questions are tightly coupled. Under-locking can let race conditions or phantoms slip through; over-locking forces unrelated operations to wait; inconsistent lock ordering can cause deadlocks. Moreover, a SQL statement that looks like it only locks one row does not necessarily create just a single row lock: access paths via indexes, range locks, table locks, constraint checks, or triggers can make the lock footprint larger than expected.

Therefore, design locking from the business invariant and the actual dataset accessed, and then verify execution plans and runtime locks on the specific DBMS.

## 1. Identify What Needs Protection Before Choosing Rows

Do not start by asking "which table should I lock?". First write down the business invariant that must always hold after a transaction commits. For example:

- An account balance must not be negative.
- A seat has at most one active booking.
- A class must not have enrollments exceeding its capacity.
- Two updates to the same order must not overwrite each other's state.
- A shift must always have at least one employee on duty.

Next, determine which data governs that condition. An invariant can depend on:

1. **A single row:** e.g., an account's balance.
2. **A known group of rows:** e.g., two accounts in a transfer.
3. **A set of rows matching a predicate:** e.g., all seat bookings on a flight or all enrollments in a class.
4. **An aggregate relationship:** e.g., total enrollment count, total credit limit, or number of staff on duty.

Locking the right scope means protecting all data that can change the decision's outcome, including rows that do not yet exist but could be inserted into a result set. Locking only currently visible rows is insufficient if business logic also depends on a query predicate that can receive new rows.

## 2. Objects That Can Be Locked

Depending on the DBMS and locking mechanism, locks can apply at multiple levels:

| Scope | Meaning | Common impact |
|---|---|---|
| Row or record | Protects a specific record. | Allows transactions operating on different rows to run concurrently. |
| Key/index record | Protects a key entry in an index. | May lock the index entry and corresponding data row; details depend on the engine. |
| Key range (range/gap) | Protects a range of values or predicate. | Can prevent inserting new matching rows within the protected range. |
| Page | Protects a page containing multiple rows or index entries. | One locked row can cause operations on other rows on the same page to wait. |
| Table | Protects an entire table or a table access mode. | Simple, but reduces concurrency on large tables. |
| Logical predicate | Protects a read predicate, including non-existent rows. | Used in Serializable mechanisms; not necessarily a physical lock immediately blocking writes. |

Terminology and implementation differ across products. A "row lock" is not always an independent physical lock attached directly to a tuple; some engines lock an index entry representing the row, while others manage row locks and table locks in different layers.

What matters is understanding the **actual unit of contention**: when accessing which exact resource must another transaction wait? You cannot deduce the answer solely from an ORM method name or `FOR UPDATE` syntax.

## 3. Selecting Rows to Lock

### 3.1. Directly Locking the Row Representing the Invariant

If an invariant is tied to one row, locking that row before reading and deciding to update is usually straightforward. For example, an account has an `account` row holding its balance:

```sql
BEGIN;

-- Illustrative syntax; row-locking syntax differs by DBMS.
SELECT account_id, balance
FROM account
WHERE account_id = :account_id
FOR UPDATE;

-- Check balance and update within the same transaction.
UPDATE account
SET balance = balance - :amount
WHERE account_id = :account_id;

COMMIT;
```

The lock must be acquired before reading the balance used for the decision. If the application reads first and acquires the lock afterward, the read value may already be stale. After acquiring the lock, re-read or confirm that the read is protected by the DBMS's proper semantics.

If you only need to enforce `balance >= amount`, a single conditional atomic update can be simpler than separating read and write:

```sql
UPDATE account
SET balance = balance - :amount
WHERE account_id = :account_id
  AND balance >= :amount;
```

The application checks the number of affected rows. This protects the condition on the updated row itself; it does not automatically solve aggregate invariants spanning multiple accounts or tables.

### 3.2. Locking All Rows Involved in an Operation

Transferring money between two accounts requires protecting both source and destination accounts. If only the source account is locked, another transaction can update the destination account in a way that alters the decision or yields unintended results.

List every row the transaction might read or write, including rows tied to business rules. If an operation has multiple branches, the lock set must cover the branches that can run or be safely re-determined before updating.

### 3.3. Locking a Coordinator Row

For invariants depending on multiple rows, you can create a row representing the shared resource, such as `class_capacity` for a class or `inventory_control` for a warehouse. Every transaction modifying the invariant must lock the coordinator row before reading and writing detail rows.

This simplifies coordination rules because transactions affecting the same invariant contend on a single shared lock. However, the coordinator row becomes a serialization point: operations on the same resource must wait for one another. Every relevant write path must follow the protocol; a path bypassing the coordinator row breaks the guarantee.

## 4. Using Consistent Lock Ordering to Reduce Deadlocks

Deadlocks commonly arise when transactions acquire the same locks in different orders. For example:

```text
T1: acquire X(A) ---- wait for X(B)
T2: acquire X(B) ---- wait for X(A)
```

T1 holds A and waits for B; T2 holds B and waits for A. Each transaction needs a lock held by the other, forming a wait cycle.

A common rule is to sort resources according to a global order and have every transaction acquire locks in that order. For example, always lock the account with the smaller `account_id` first:

```text
transfer(A, B):
    ids = sort([A.account_id, B.account_id])

    BEGIN
    lock account[ids[0]]
    lock account[ids[1]]

    validate balances
    update both accounts
    COMMIT
```

If T1 transfers A to B and T2 transfers B to A, both still attempt to acquire the smaller-ID account first. One transaction may wait on the first lock, but cannot hold the larger lock and wait on the smaller lock in reverse order. This eliminates the wait cycle caused by these two transactions locking in opposite orders.

The ordering rule must be applied consistently across all code paths, not just one service. Payment flows, refunds, balance adjustments, background jobs, and admin actions that access those rows must all adhere to the same order.

## 5. Defining Lock Ordering Across Multiple Resource Types

For transactions involving multiple tables or resource types, sorting IDs within each table may not be enough. You need an ordering across resource types, for example:

```text
1. Tenant
2. Account (by ascending account_id)
3. Order (by ascending order_id)
4. Inventory item (by ascending product_id)
```

A transaction always acquires locks in this order, even if the workflow starts from an order and then looks up the account. If one transaction locks Order before Account while another locks Account before Order, a deadlock can still form.

The global order must also account for locks acquired implicitly by:

- Triggers firing on insert, update, or delete.
- Foreign key and unique constraint checks.
- Cascade updates/deletes.
- ORMs flushing changes in their own order.
- Stored procedures or functions called inside the transaction.
- Indexes and table locks acquired automatically by the DBMS.

If all implicit lock orders cannot be controlled, application-level ordering reduces some deadlocks without guaranteeing elimination of all deadlocks. The system must still handle deadlock errors detected by the engine.

## 6. Does `ORDER BY` Guarantee Lock Acquisition Order?

Do not assume that sorting query results with `ORDER BY` guarantees the DBMS acquires locks in that exact order. `ORDER BY` defines the order of rows returned to the client; lock acquisition timing can depend on the execution plan, index access order, join strategy, parallel execution, and the engine's locking mechanism.

Example:

```sql
SELECT account_id, balance
FROM account
WHERE account_id IN (:id1, :id2)
ORDER BY account_id
FOR UPDATE;
```

This statement specifies output order, but should not be treated as a portable guarantee that every DBMS will lock rows in ascending `account_id` order. Check product documentation and test on the exact version, execution plan, and configuration.

When strict ordering is needed, a sequential locking flow in normalized ID order can be used if performance and semantics permit. Keep in mind that fetching an ID list first and then locking rows one by one leaves a gap between discovery and locking; data can change in between. After locking, re-verify business conditions. If new rows can appear in the result set, protect the predicate/range or use an appropriate Serializable mechanism.

## 7. Predicates and Lock Scope: Protecting Non-Existent Rows Too

Suppose the system needs to lock all `PENDING` orders for a customer:

```sql
SELECT order_id, status
FROM orders
WHERE customer_id = :customer_id
  AND status = 'PENDING';
```

If a transaction locks only existing rows, another transaction can insert a new `PENDING` order after the read. The set of rows matching the predicate has then changed even though no existing row was modified.

This is the phantom problem. To protect a rule depending on a result set, the DBMS needs a mechanism to prevent predicate changes within the relevant scope, such as:

- Index range locks (range/next-key locks) over a key range.
- Predicate locks or dependency tracking under Serializable.
- Locking a shared coordinator row before querying and modifying data.
- Representing the rule via an atomically updated summary row.

Not every DBMS uses the same mechanism. Some engines lock index ranges at certain isolation levels or statements; others may use Serializable Snapshot Isolation to track logical conflicts without blocking every insert upfront. Verify clearly whether the isolation level and syntax in use protect the predicate or only lock already-found rows.

## 8. How Do Indexes Affect Lock Footprint?

Indexes do not only affect query speed. They also affect access paths and which resources get locked.

Consider the query:

```sql
SELECT order_id
FROM orders
WHERE customer_id = :customer_id
  AND status = 'PENDING'
FOR UPDATE;
```

If there is a suitable index on `(customer_id, status)`, the DBMS can target a narrower index region. Depending on the engine, locks may be placed on index records, index gaps, and/or corresponding rows. Without a suitable index, the engine may have to scan more rows, resulting in more locks or a wider lock scope.

Key points to consider:

- **Index matching the predicate:** reduces entries read and can narrow the lock scope.
- **Unselective index:** the query may touch more index entries and rows than expected.
- **Secondary indexes:** updating a row may modify multiple indexes; the engine may lock related entries in those indexes.
- **Unique indexes:** uniqueness checks may require locking or waiting on the key value being inserted/updated.
- **No index:** a full scan can increase I/O, transaction duration, and conflict scope; some engines may choose broader locks.

Do not conclude that adding an index always reduces lock count. A new index creates another structure that must be updated or may alter the execution plan. Inspect query plans and runtime locks after adding an index.

## 9. Joins and Multi-Table Queries

A join query may access multiple tables in an order chosen by the optimizer. When using a locking read, which rows are locked can depend on which table is accessed first, the join algorithm, and how the engine implements locks per table.

Example:

```sql
SELECT o.order_id, i.available_quantity
FROM orders o
JOIN inventory i ON i.product_id = o.product_id
WHERE o.order_id = :order_id
FOR UPDATE;
```

Do not assume the statement locks every row of both tables in a fixed order across all DBMSs. Locking syntax may allow specifying which table to lock; some products have special rules for views, joins, outer joins, and locking clauses.

When designing multi-table transactions:

1. Identify which tables and rows actually need protection to preserve the invariant.
2. Define a global ordering across tables and among rows within each table.
3. Verify which rows the engine locks in a join and whether read-only rows are also locked.
4. Check whether triggers, foreign keys, and cascades expand the lock footprint.
5. Run multiple contending transactions to confirm actual locking order and wait times.

If the optimizer changes plans after statistics or index changes, access order and lock footprint can change too. Do not let protocol correctness depend solely on an accidental plan if the system does not guarantee plan stability.

## 10. Lock Escalation and Unexpected Broad Locks

Some DBMSs can convert many fine-grained locks into a single coarser lock to reduce lock management overhead. This phenomenon is typically called lock escalation. For instance, many row or page locks can be replaced by a table lock, depending on the engine and trigger thresholds.

When escalation occurs, another transaction can be blocked even if it only needs an unrelated row. This makes the actual lock footprint larger than the statement's logical scope.

Factors that can influence escalation or broad locking include:

- Number of locks held by the transaction.
- Memory pressure or lock manager configuration.
- Statement type and execution plan.
- Each engine's locking architecture.

Not every DBMS performs lock escalation the same way. Some engines primarily use row/index-record locks alongside table-level intention locks; others have explicit escalation mechanisms. Read the product-specific documentation and observe wait events and lock metadata under realistic load.

## 11. Example: Money Transfer and Unified Lock Ordering

Suppose two concurrent requests occur:

- T1 transfers 100 from account 10 to 20.
- T2 transfers 50 from account 20 to 10.

If each request locks the source account first and then the destination account, T1 can lock 10 and T2 can lock 20. Each then waits for the remaining row, causing a deadlock.

Standardized ordering design by `account_id`:

```text
transfer(sourceId, targetId, amount):
    lockIds = unique([sourceId, targetId])
    lockIds.sortAscending()

    BEGIN
    for id in lockIds:
        acquire exclusive lock for account[id]

    source = read account[sourceId]
    target = read account[targetId]

    if source.balance < amount:
        ROLLBACK
        return INSUFFICIENT_FUNDS

    source.balance -= amount
    target.balance += amount
    write both rows
    COMMIT
```

Both requests lock 10 and then 20. One request may wait right at account 10 without holding account 20, so a wait cycle from reversed ordering cannot form.

In real code, `acquire exclusive lock` must be replaced by the API or statement appropriate for the DBMS. If two separate locking statements are used, ensure each lock acquisition truly executes in the sorted order. After acquiring locks, read the latest values according to engine semantics; do not use a stale snapshot created before waiting on the lock if it is invalid for the write decision.

## 12. Differences Across Several DBMSs

Relational databases share the general concept of read/write locks, but physical locking mechanisms and protection scope differ:

| DBMS | Characteristics to verify |
|---|---|
| PostgreSQL | Row-level locking such as `FOR UPDATE` locks selected rows; table-level locks still exist for coordination. Predicate locks in Serializable Snapshot Isolation detect dependencies and may not block like ordinary row locks. PostgreSQL does not use general gap locks like InnoDB for every locking read. |
| MySQL InnoDB | Locking reads and updates typically lock the index records used by the access path; at certain isolation levels and range queries, gap/next-key locks may be used to prevent phantoms. Indexes and query predicates strongly impact lock scope. |
| SQL Server | Locks can be at key, row, page, or table level; the engine may perform lock escalation. Execution plans, indexes, isolation levels, and lock hints influence which resources are locked. `ORDER BY` should not be treated as a standalone guarantee of physical lock acquisition order. |
| Oracle Database | DML typically locks modified rows and uses table locks for coordination; `SELECT ... FOR UPDATE` locks selected rows per Oracle semantics. Check locking clause restrictions and complex query cases. |

This table only highlights points to verify and does not replace documentation for the deployed version. Even within the same product, changing isolation level, indexes, execution plan, or query text can alter the lock footprint.

## 13. How to Observe the Actual Lock Footprint

To know what a statement actually locks, combine multiple sources:

1. **Execution plan:** identify index scans/seeks, table scans, join order, and estimated/actual rows. The plan helps explain the access path, though it is not an exhaustive list of every runtime lock.
2. **Lock metadata or lock views:** observe lock type, resource, mode, owner, and transaction wait states. View and column names differ across DBMSs.
3. **Wait events and deadlock graphs:** identify which resource a transaction is waiting on, who holds the lock, and where wait cycles originate.
4. **Multi-connection experiments:** run transactions with overlapping and non-overlapping datasets to verify blocking scope.
5. **Before/after comparisons on index or query changes:** measure lock counts, wait times, deadlocks, throughput, and latency.

When testing, record the connection's actual isolation level and transaction start time. A standalone test query outside a transaction or under a different configuration may yield results that do not reflect the real workload.

## 14. Principles for Reducing Lock Scope and Lock Hold Duration

- Create indexes matching common filter predicates and access orders; verify with execution plans.
- Lock only the rows needed to protect the invariant, but include predicates/ranges if new rows could change the decision.
- Acquire locks in a consistent global order across all code paths.
- Keep transactions short; never wait on users or make network calls while holding locks.
- Avoid unnecessary row or index updates since every modification can create additional contention.
- Split large batches into reasonable units when business correctness can be preserved.
- Monitor lock escalation, lock waits, deadlocks, and plan regressions after deployment.
- Handle deadlocks and serialization failures by retrying the entire transaction when business rules allow.

Retries need bounds, backoff, and proper idempotency. If a transaction sends emails, emits events, or calls a payment service, avoid executing non-idempotent side effects before commit. You can record events in the same transaction and dispatch them after commit via a transactional outbox.

## 15. Lock Design Process for an Operation

When designing a transaction touching multiple rows or tables, follow these steps:

1. Write down the invariant to protect and identify data that changes its outcome.
2. List known rows, potentially newly inserted rows, and relevant predicates/ranges.
3. Choose the appropriate lock target: row, index range, table, or coordinator row.
4. Determine S/X modes and acquisition timing; acquire locks before performing decision reads.
5. Define a global ordering across resource types and per-resource IDs.
6. Check implicit locks from indexes, constraints, foreign keys, triggers, cascades, and ORM flushing.
7. Inspect execution plans and observe runtime locks on the exact DBMS.
8. Test two or more transactions with overlapping lock sets, including reversed resource orders and newly inserted rows matching predicates.
9. Measure wait times, deadlocks, lock counts, lock scope, and throughput under representative load.
10. Design retry, timeout, and business responses when locks cannot be acquired or a transaction is aborted.

## 16. Production Readiness Checklist for Locking

- [ ] Clearly documented the business invariant to protect.
- [ ] Identified all rows and predicates affecting the decision.
- [ ] Chosen a lock scope sufficient to protect newly appearing rows as well.
- [ ] Verified that locking statements protect the intended rows and tables on the target DBMS.
- [ ] Defined a consistent lock acquisition order across all code paths.
- [ ] Reviewed implicit locks from indexes, joins, foreign keys, constraints, triggers, and cascades.
- [ ] Checked for broad locking or lock escalation risks.
- [ ] Inspected execution plans and lock metadata under a representative workload.
- [ ] Tested deadlocks, lock waits, phantoms, and rollback scenarios.
- [ ] Implemented timeouts, full-transaction retries, and safe side-effect handling.

Row selection and lock ordering are part of correctness design, while the lock footprint is the result of how the DBMS executes statements across indexes, predicates, and real data relationships. A sound design protects the exact invariant, maintains a unified lock order, and is validated through execution plans and runtime lock observation. Done properly, the system reduces both deadlocks and unnecessary blocking while preserving correct business behavior under concurrent load.
