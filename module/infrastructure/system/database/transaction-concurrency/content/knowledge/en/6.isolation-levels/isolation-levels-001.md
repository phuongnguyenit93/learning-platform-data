# Purpose and Guarantee Expression of Isolation Levels

When multiple transactions concurrently read and write data, the database management system (DBMS) must decide which changes each transaction is allowed to observe and how concurrent operations can affect one another. An **isolation level** is a way of expressing a contract about which execution schedules the DBMS allows, or which phenomena it guarantees to prevent.

The goal of isolation is not always to force every transaction to run sequentially one by one. A good system usually wants to allow high concurrency to increase throughput, while still preserving the guarantees required by the business logic. Therefore, when stating what isolation level a transaction runs at, it is necessary to understand clearly:

- What the transaction is **allowed to see** from other transactions.
- What kinds of concurrent changes can cause read results to differ.
- Which execution schedules the DBMS must prevent, detect, or abort.
- Whether that guarantee applies to a single statement, a transaction, or an entire application workflow.
- How the isolation level name is implemented in a specific DBMS.

**An isolation level is a contract about observability and interaction between transactions.** It does not define business rules by itself, does not replace constraints, and does not automatically turn a sequence of calls across multiple services into an atomic transaction.

## 1. Why Are Isolation Levels Needed?

Suppose an inventory table has a product with `quantity = 5`. In another scenario, two transactions both want to sell the last item when inventory is only `1`.

Each request performs three steps:

1. Read the current quantity.
2. Check whether the quantity is greater than 0.
3. Subtract one and write the value back.

If both transactions read `1` before either writes, both can conclude "in stock". If the update mechanism allows both to write a result calculated from the old value, the system may oversell inventory or lose one of the updates.

A transaction running in isolation may always be correct. However, when operations of multiple transactions interleave, the final result may differ from expectations. Isolation levels help the DBMS control these interactions.

### 1.1. Execution Schedule Example

A simple schedule:

```text
Time          T1 (purchase)                T2 (purchase)
---------------------------------------------------------------
t1            BEGIN
t2            SELECT quantity -> 1
t3                                         BEGIN
t4                                         SELECT quantity -> 1
t5            UPDATE quantity = 0
t6                                         UPDATE quantity = 0
t7            COMMIT
t8                                         COMMIT
```

Looking only at the final state `quantity = 0` might not reveal the discrepancy. Yet two orders were accepted when only one item was available. Therefore, evaluating correctness is not just checking the final value of a column; we must examine **how transactions read, decided, and wrote**.

An appropriate isolation level can prevent invalid schedules, but the application still must use proper update statements and check the affected row count. For example, an atomic operation:

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 42
  AND quantity > 0;
```

Only consider the purchase request successful when the updated row count is `1`. If `0` rows are affected, the product may not exist or there may be insufficient stock. This conditional statement protects a single row better than a separate read–compute–write pattern, though creating the order and reserving items still require appropriate transaction boundaries.

## 2. What Do Isolation Levels Protect?

The goals can be divided into three groups.

### 2.1. Controlling Visible Data

A transaction should not rely on an uncommitted change from another transaction if the isolation level forbids dirty reads. For example, T1 modifies a balance to 0 without committing; T2 reads that value and decides to reject a subsequent transaction. If T1 rolls back, T2 has made a decision based on data that never became official state.

The isolation level also specifies whether a transaction sees new commits occurring between its queries. Some DBMSs create a new snapshot per statement; some isolation levels keep a stable snapshot for the entire transaction.

### 2.2. Controlling Write Interactions

Two transactions may modify the same row or modify different rows that depend on a shared condition. The DBMS may:

- Make the second transaction wait for a lock.
- Detect an update based on an older version and return an error.
- Choose one transaction as a deadlock victim.
- Detect a schedule at risk of non-serializability and abort a transaction.
- Allow both to commit if the schedule conforms to the isolation level's guarantees.

Not every isolation level is enforced solely with locks. A DBMS may use MVCC (Multi-Version Concurrency Control), conflict detection, predicate/range locking, or a combination of mechanisms.

### 2.3. Protecting Reasoning About Transaction Outcomes

A stronger isolation level can help an application reason that the outcome of transactions is equivalent to a valid serial order. However, "serial equivalence" and "preserving real-time ordering across requests" are two different promises. SQL `SERIALIZABLE` in the isolation model should not automatically be interpreted as strict serializability or linearizability for every endpoint.

## 3. Phenomena Used to Describe Isolation

The following phenomena are commonly used to explain isolation levels. They describe **what a transaction can observe**, not the entirety of all possible logic errors.

### 3.1. Dirty Read — Reading Uncommitted Data

T1 writes a new value without committing; T2 reads that value. Afterwards, T1 rolls back.

```text
T1: BEGIN
T1: UPDATE account SET balance = 0
                         |
T2:                     READ balance -> 0
                         |
T1: ROLLBACK
                         |
T2: uses the read value 0
```

T2 read a value that never became committed data. This can cause reports, decisions, or business logic to be wrong.

### 3.2. Non-Repeatable Read — Reading the Same Row and Seeing a Different Value

T1 reads a row. T2 modifies that row and commits. T1 reads the same row again and sees the new value.

```text
T1: BEGIN
T1: SELECT balance -> 100
T2:                 UPDATE balance = 80
T2:                 COMMIT
T1: SELECT balance -> 80
```

Two reads of the same primary key can return two different values within the same transaction. For some use cases, this is acceptable; for transactions that need to compute based on a consistent snapshot, it may not be.

### 3.3. Phantom Read — The Set of Rows Matching a Condition Changes

T1 queries all orders of a customer with status `PENDING` and receives three rows. T2 inserts a new row matching the condition and commits. When T1 runs the same condition again, the query may return four rows.

```sql
-- T1, first read
SELECT *
FROM orders
WHERE customer_id = 7
  AND status = 'PENDING';

-- T2
INSERT INTO orders(id, customer_id, status)
VALUES (900, 7, 'PENDING');
COMMIT;

-- T1, second read
SELECT *
FROM orders
WHERE customer_id = 7
  AND status = 'PENDING';
```

A phantom is not necessarily the same row being modified; it can be a newly inserted row, a deleted row, or a row that becomes or ceases to satisfy the search condition.

### 3.4. Lost Update — An Update Is Overwritten

Two transactions read the same value `10`, each increments or decrements based on the read value, and then writes back the result. One change can overwrite the other change.

Lost update is a common phenomenon at the application layer when reading a value, computing, and overwriting; how DBMSs handle it at each isolation level can vary. The list of three anomalies (dirty/non-repeatable/phantom) in the SQL table should not be treated as a complete list of all update hazards.

### 3.5. Write Skew — Modifying Different Rows While Breaking a Shared Condition

Suppose there must always be at least one doctor on call. Two transactions both read that doctors A and B are on call; T1 takes A off call, and T2 takes B off call. Because the two transactions update different rows, snapshot isolation may allow both to commit in some DBMSs, leaving no one on call.

Write skew illustrates that **a stable snapshot does not automatically mean serializable**. To protect rules spanning multiple rows, appropriate constraints or coordination mechanisms are needed, such as serializable with retries or locking a shared coordinating row.

### 3.6. Summary Table

| Phenomenon | Core Scenario | Question to Ask |
|---|---|---|
| Dirty read | Reading uncommitted changes | Can the value be rolled back after I read it? |
| Non-repeatable read | The same row changes between two reads | Does the transaction need to see the same value on every read? |
| Phantom read | The set of rows matching a condition changes | Does the transaction need to keep the same result set for a predicate? |
| Lost update | One write overwrites the effect of another write | Are updates accumulated or are conflicts detected? |
| Write skew | Writing different rows breaks a shared rule | Is a multi-row condition protected as a single unit? |

## 4. The Four Familiar Isolation Levels in SQL

SQL defines four common levels: `READ UNCOMMITTED`, `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE`. The table below shows the classic anomaly model often used to express the guarantees.

| Isolation level | Dirty read | Non-repeatable read | Phantom read | General Characteristics |
|---|---|---|---|---|
| `READ UNCOMMITTED` | Possible | Possible | Possible | Allows observing uncommitted data in the standard model. |
| `READ COMMITTED` | Prevented | Possible | Possible | Reads only committed data at the statement's snapshot/point in time. |
| `REPEATABLE READ` | Prevented | Prevented | Possible in standard model | Preserves stable repeatable reads for rows already read. |
| `SERIALIZABLE` | Prevented | Prevented | Prevented | Transaction outcomes must be equivalent to a valid serial order. |

This table should be understood as **a conceptual contract of the standard**, not a complete description of every DBMS. A DBMS may provide stronger guarantees than the minimum; the same isolation level name across products also does not guarantee identical implementations.

### 4.1. READ UNCOMMITTED

This is the lowest guarantee level among the four. In the standard model, a transaction can read changes not yet committed by another transaction, thus risking dirty reads.

An application using this level must accept that a read value may disappear after the source transaction rolls back. For financial data, inventory, reservations, or order states, relying on dirty reads is usually inappropriate.

Some DBMSs do not actually provide dirty reads even when given the name `READ UNCOMMITTED`. For example, PostgreSQL treats this request as equivalent to `READ COMMITTED`; InnoDB also has its own differences and specific conditions. Therefore, one should not deduce "setting READ UNCOMMITTED definitely reads uncommitted data" without checking the DBMS.

### 4.2. READ COMMITTED

A transaction sees only committed data according to this level's snapshot rules. However, two queries within the same transaction may observe two different states if another transaction commits in between.

For example, in PostgreSQL, `READ COMMITTED` typically creates a snapshot per statement. If T1 reads a balance of 100, and T2 updates it to 80 and commits, T1's next read can see 80.

This level is often the default in many DBMSs (though this must be verified), balancing concurrency and per-query consistency. It does not maintain a fixed snapshot for the entire transaction.

### 4.3. REPEATABLE READ

The idea is that if a transaction has read a row, a subsequent read of the same row will not see it changed by another transaction in ways forbidden by this level. Many implementations use a transaction-level stable snapshot.

However, **one must not assume that every DBMS handles phantoms identically at REPEATABLE READ**. In the classic SQL model, phantoms can still occur. PostgreSQL's `REPEATABLE READ` is based on snapshot isolation and prevents phantoms in normal queries, yet write skew can still occur and it is not synonymous with serializable.

InnoDB may use next-key/gap locks for certain locking reads and indexed queries depending on configuration; ordinary consistent reads have different snapshot semantics. One must check the exact query type, indexes, and DBMS.

### 4.4. SERIALIZABLE

The goal is that the effect of committed transactions must be equivalent to a valid serial execution order. The DBMS may make transactions wait on locks, detect dangerous dependencies and abort a transaction, or use other strategies.

The application must handle serialization/deadlock errors appropriately and may need to retry the **entire transaction** with fresh data. `SERIALIZABLE` does not mean every request runs physically one after another from start to finish.

Nor does it automatically enforce rules not expressed in logic. A serializable transaction can still write a negative balance if that is the result of valid logic under existing constraints.

## 5. Isolation Level Is a Contract, Not Just a Configuration Name

When reading a statement like "the transaction runs at REPEATABLE READ", translate it into observable questions:

- Can a transaction see uncommitted data from another transaction?
- Must two identical reads in the same transaction return the same value?
- Can the set of rows matching a condition change due to another transaction's insert/delete/update?
- If two transactions write the same row, which one waits, errors, or succeeds?
- Can a transaction reading multiple rows and writing different rows cause write skew?
- On conflict, does the DBMS block, return an error, roll back a transaction, or allow both to commit?
- Does the guarantee apply to reads on replicas, caches, or stale-read endpoints?

This is a way of expressing guarantees via **verifiable behavior**. It helps avoid misunderstanding isolation levels based solely on their names, especially when a system supports multiple snapshot modes, replica reads, or specialized configurations.

### 5.1. Distinguishing Statement-Level Snapshots and Transaction-Level Snapshots

Two common models:

```text
READ COMMITTED (e.g., PostgreSQL):
  T1 starts
  SELECT #1 -> snapshot S1
  T2 updates and COMMITs
  SELECT #2 -> snapshot S2, can see the new version

Transaction snapshot (e.g., PostgreSQL REPEATABLE READ):
  T1 starts
  SELECT #1 -> snapshot S
  T2 updates and COMMITs
  SELECT #2 -> still reads from snapshot S
```

In the example, the transaction snapshot may be established at the first query, not necessarily right at `BEGIN`. The exact timing of snapshot creation depends on the DBMS.

A stable snapshot allows multi-query reports to share a single consistent view of the data. However, it does not mean the snapshot reflects the latest data at every moment, nor does it automatically protect all multi-row rules.

### 5.2. "Consistent Read" and "Latest Read" Are Two Different Requirements

A snapshot can be consistent yet stale. For instance, transaction T1 starts reading before T2 commits; T1 holds the old snapshot until the end of the transaction. This can be completely valid behavior under the isolation level.

If the business requirement is "after receiving payment confirmation, a newly started read request must see PAID", the read path must have appropriate consistency. Choosing a long-running transaction snapshot does not satisfy this requirement on its own.

In distributed systems, distinguish between:

- Reading from the primary vs. a replica.
- Synchronous vs. asynchronous replicas.
- Whether the endpoint allows stale reads.
- Whether the cache provides invalidation / read-your-writes.
- Whether the isolation promise applies to a single transaction or across multiple requests.

## 6. Goals of Isolation Levels and Trade-offs

No single isolation level is optimal for every query. Higher guarantees typically reduce the set of allowed schedules, which can reduce concurrency or increase the number of transactions that must wait or abort.

| Goal | Benefit | Potential Cost or Limitation |
|---|---|---|
| Allow fast reads, minimize write blocking | Increases concurrency with MVCC | May observe stale snapshots or different queries may see different states. |
| Prevent dirty reads | Avoids relying on uncommitted data | Does not automatically prevent non-repeatable reads, phantoms, or write skew. |
| Maintain a stable snapshot | Multiple queries see one consistent state | Old versions may be retained longer; long transactions put pressure on cleanup/vacuum. |
| Guarantee serializability | Eliminates non-serializable schedules | May block or abort transactions; requires retries and performance measurement. |
| Preserve real-time order | After receiving confirmation, clients can rely on prior results within the guarantee scope | Distributed multi-node setups often need stronger coordination, potentially increasing latency and reducing availability during network issues. |

One should measure real workloads instead of assuming "SERIALIZABLE is always slow" or "READ COMMITTED is always fast". A low-contention workload can run serializable efficiently; a workload that locks tables under read committed can still be very slow.

### 6.1. Isolation Is Not Just Picking the Highest Level

Choosing the highest level without proper error handling and retry design can cause applications to fail under rising contention. Conversely, choosing a low level solely for throughput can allow multi-row business rules to be violated.

A sound process is:

1. State the business invariants clearly.
2. Identify which transactions concurrently read/write related data.
3. Choose the minimum guarantee sufficient to preserve the invariants.
4. Use constraints, atomic SQL, locks, or version checks to narrow contention.
5. Measure lock waits, deadlocks, serialization failures, and latency.
6. Adjust when workload evidence calls for it.

## 7. Distinguishing Isolation from Consistency, Durability, and Related Concepts

### 7.1. Isolation and Consistency in ACID

**Consistency** states that a valid transaction must transition the database from one state satisfying all constraints to another state that continues to satisfy all constraints. **Isolation** concerns interactions among concurrent transactions.

For example, `CHECK (balance >= 0)` protects a single-row constraint. However, two transactions can simultaneously check a multi-row condition and then perform separate updates. In that case, appropriate isolation may be needed in addition to single-row constraints.

"Consistency in ACID" should not be misunderstood as an isolation level or an algorithm that automatically checks every business rule.

### 7.2. Isolation and Durability

Durability protects committed changes according to the DBMS's storage/recovery guarantees. Isolation protects how transactions interact before and during commit. Business-wise invalid data that has been committed can still be durably persisted; durability does not turn a wrong result into a right one.

### 7.3. Isolation and Serializability

Serializability is a strong theoretical goal: a transaction schedule is equivalent to some serial order. SQL `SERIALIZABLE` is an isolation level aimed at that guarantee, though specific implementations may have additional details regarding real-time ordering, snapshots, read-only transactions, and replica read paths.

### 7.4. Isolation and Strict Serializability

Strict serializability additionally requires the serial order to preserve the real-time order between non-overlapping transactions. A system promising only serializability does not automatically promise that a read request started after a commit response will see the newly written version. This is a critical point to verify in a distributed system's API.

### 7.5. Isolation and Locking/MVCC

Locks and MVCC are **implementation mechanisms**, whereas an isolation level is a **behavioral contract**. The same contract can be enforced by different mechanisms. A DBMS using MVCC still uses locks for updates, locking reads, and DDL; "MVCC" does not mean "lock-free".

## 8. Choosing an Isolation Level by Business Scenario

| Business Scenario | Requirement to Protect | Design Direction |
|---|---|---|
| Viewing a list page where data may update while browsing | Read committed data, accepting each query may be newer | `READ COMMITTED` is usually a reasonable starting point, depending on the DBMS. |
| Aggregate reporting requiring consistency across multiple queries | A shared snapshot so calculations do not mix states from different times | Transaction snapshot/`REPEATABLE READ` or an appropriate snapshot mechanism. |
| Decrementing inventory for a product | Do not sell when quantity is insufficient | Conditional atomic update and constraints; check affected row count. |
| Transferring money between two accounts | Both updates succeed or fail together, balance checked | One transaction for both, condition on source account, locking/conflict control, and proper constraints. |
| Booking seats with no duplicates | Do not let two requests claim the same seat | UNIQUE constraint on seat identifier/appropriate status, transaction, and conflict handling. |
| Enforcing "at least one person on call" across rows | Prevent write skew | `SERIALIZABLE` with retries or a shared lock, plus constraints if expressible. |
| Decisions based on history of multiple sensitive operations | Outcome equivalent to a serial order | `SERIALIZABLE`; clearly define data scope and retry strategy. |
| Client reading right after receiving write confirmation | Read path must respect happens-before order | Appropriate strong/linearizable or strict-serializable guarantee; check replicas/caches. |

These directions do not replace analyzing the schema, transaction boundaries, and DBMS. For example, UNIQUE can prevent two records from duplicating a key, but does not automatically protect an arbitrary aggregate constraint.

## 9. SQL Examples Expressing Isolation Levels

Syntax for setting isolation levels differs across DBMSs. The examples below use syntax familiar in PostgreSQL and closely compatible SQL dialects; adjust for your specific product and version.

### 9.1. Declaring READ COMMITTED

```sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM accounts
WHERE id = 10;

COMMIT;
```

The transaction reads committed data using per-statement snapshots in PostgreSQL. If another transaction commits between two reads, the next statement can see that change.

### 9.2. Declaring REPEATABLE READ

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT SUM(amount)
FROM account_entries
WHERE account_id = 10;

-- Other transactions may commit changes after the snapshot.
-- T1 continues reading from its own snapshot.

SELECT SUM(amount)
FROM account_entries
WHERE account_id = 10;

COMMIT;
```

In PostgreSQL, ordinary reads use a transaction-stable snapshot. This is useful for multi-query reports. If the transaction needs to write and conflicts with concurrent changes, it may receive a serialization error depending on the schedule.

### 9.3. Declaring SERIALIZABLE

```sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*)
FROM doctors
WHERE on_call = TRUE;

-- Business logic checks the number of doctors on call.
UPDATE doctors
SET on_call = FALSE
WHERE id = 'A';

COMMIT;
```

If another transaction creates a dependency that makes the schedule non-serializable, the DBMS may abort one transaction. The application must catch the appropriate error and retry the entire logic with fresh data, not merely re-run the last statement.

### 9.4. Notes When Using Spring

Spring can specify the isolation level on an annotation:

```java
@Transactional(isolation = Isolation.SERIALIZABLE)
public void updateBusinessState() {
    // Read business condition.
    // Update related data.
}
```

The annotation is only a request sent to the transaction manager/connection within the configured scope. Verify:

- Whether the transaction is actually opened via a proxy.
- Which DataSource/transaction manager manages the connection.
- Whether the DBMS supports the requested isolation level and how the driver passes it.
- Whether propagation joins an existing transaction at a different level or creates a new one.
- Whether serialization/deadlock errors are translated into exceptions for the application to handle.

If a method joins an existing transaction, the existing transaction's isolation level may govern the actual behavior; do not look solely at the called method's annotation.

## 10. Error Handling Is Part of the Isolation Contract

At stronger guarantee levels, the DBMS may abort a transaction when it cannot allow a concurrent schedule to proceed while preserving the contract. This is not necessarily a DBMS bug; it is how correctness is protected.

Common situations:

| Error Type | Meaning | How to Handle |
|---|---|---|
| Deadlock victim | A transaction was chosen to abort to break a lock wait cycle | Retry the entire transaction if the operation can be safely repeated. |
| Serialization failure | The executed schedule cannot be accepted at serializable level | Roll back and re-run the entire transaction with a new snapshot. |
| Lock timeout | Failed to acquire a lock within the time limit | Review contention levels, access ordering, timeouts, and retry behavior. |
| Optimistic version conflict | Data changed since the application read it | Re-read, report conflict, or apply a new decision. |
| Business constraint violation | Change violates a declared rule | Return a business error; do not retry blindly. |

Retries must have bounds, reasonable backoff, and ensure external side effects are not unintentionally duplicated. If a transaction sends an email or calls a payment gateway before committing, re-running the whole method can cause duplicate side effects; use an outbox/idempotency or move side effects outside the transaction.

## 11. Isolation Levels Only Apply Within Their Protected Scope

An application typically has multiple layers:

```text
HTTP client
    |
    v
Application service
    |
    +---- Transaction manager / DB connection
    |            |
    |            v
    |        Primary database
    |
    +---- Cache
    |
    +---- Read replica
    |
    +---- Message broker / external API
```

A serializable transaction on the primary **does not automatically make** a cache, asynchronous replica, broker, or payment system part of that transaction.

For example:

- A write commits on the primary, but an immediate read from an unsynchronized replica may see stale data.
- A cache still returns old values if invalidation has not completed.
- A message broker processes events later than the database transaction.
- A payment API returns its own response and does not commit atomically with the database transaction.

When specifying a system, clearly state the isolation level for **which data objects and which access paths**. Avoid a blanket claim like "the system is SERIALIZABLE" while some endpoints intentionally accept stale reads.

## 12. Expressing Isolation Guarantees Clearly in Design

A good specification turns an isolation level name into observable behavior. For example:

**Insufficiently clear description:**

> Checkout operations run at READ COMMITTED.

This sentence lacks information about invariants, how inventory is handled, duplicate updates, and which transactions are covered.

**More verifiable description:**

> Each checkout performs a conditional inventory decrement and order creation within the same transaction. Checkout succeeds only when exactly one inventory row is updated and the order is written successfully. A unique idempotency key prevents the same request from creating two orders. Regular queries read only committed data under the chosen DBMS's READ COMMITTED semantics. Inventory contention is returned as a business outcome or handled with bounded retries.

Another specification for reporting:

> All queries composing the report must use the same transaction snapshot. The report reflects a consistent data state at the time the snapshot was established, but does not guarantee it is the latest state at the moment the response is returned.

For an API that requires reading after write confirmation:

> If an update transaction returns a commit confirmation before a new read transaction is invoked, the read transaction must observe that update within the data scope and endpoints committed to strong consistency. Read paths from replicas/caches must uphold the same guarantee or be clearly marked as stale-read.

These statements specify **conditions, scope, and expected outcomes**, rather than merely naming an isolation level.

### 12.1. Template for Technical Documentation

An isolation contract can be documented using the following template:

| Field | Content to Document |
|---|---|
| Protected unit | One SQL statement, one transaction, or multiple endpoints? |
| Data in scope | Which tables, rows, tenants, databases, or services? |
| Snapshot/visibility | Per statement or one snapshot for the entire transaction? |
| Prevented anomalies | Dirty read, non-repeatable, phantom, lost update, write skew... |
| Ordering requirement | Is serializable or strict serializable/real-time required? |
| Mechanism/implementation | Locks, MVCC, SSI, constraints, optimistic versioning... |
| On conflict | Block, timeout, rollback, retry, or return business error? |
| External endpoints outside DB | How do cache, replicas, brokers, and other services participate in guarantees? |
| Testing | Which two- or three-transaction schedules prove the behavior? |

Not every problem requires filling in every cell. This template helps uncover ambiguities before implementation or review.

## 13. Methods for Verifying Isolation Levels

An isolation claim should be tested using deliberate transaction schedules.

### 13.1. Using Two Independent Sessions

Create two connections A and B. Do not run an entire example in a single SQL window relying on sequential command order, because that does not simulate concurrent interaction.

For dirty read:

1. A starts a transaction and updates a row without committing.
2. B starts a transaction and reads the same row.
3. Observe whether B reads the uncommitted value.
4. A rolls back; check what data B observed.

For non-repeatable read:

1. A reads a row.
2. B updates the same row and commits.
3. A reads again.
4. Compare the two results within transaction A.

For phantom:

1. A runs a query with a predicate.
2. B inserts or updates a row so that it satisfies the predicate, then commits.
3. A re-runs the predicate.
4. Compare the row sets.

For write skew:

1. A and B both read an aggregate condition across multiple rows.
2. Each transaction updates a different row.
3. Let both commit if the DBMS allows, or record which transaction was aborted.
4. Check the invariant in the final state.

### 13.2. Testing Under the Exact Configuration

Record the DBMS and version, storage engine, actual isolation level, autocommit, driver, transaction manager, queries, and indexes. Even with the same isolation name, results can vary across products.

If the application uses a connection pool, ensure A and B are truly two independent connections. If testing an endpoint, note whether routing may send reads to a replica or cache.

### 13.3. Distinguishing Observation from Proof

One test run not showing a dirty read does not prove no schedule can produce a dirty read. Concurrency testing helps find counterexamples, confirm configuration, and reproduce bugs. Formal guarantees also require the DBMS's documented semantics and deployment scope.

Conversely, an observed schedule that violates a promised condition is strong evidence that the configuration/path does not meet the intended contract.

## 14. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| `SERIALIZABLE` means the database runs each transaction one at a time. | It requires effects equivalent to a serial order; transactions can still run physically concurrently. |
| READ COMMITTED prevents all concurrency bugs. | It prevents dirty reads in the model, but non-repeatable reads, phantoms, and other business hazards can still occur. |
| REPEATABLE READ handles phantoms identically in all DBMSs. | You must check the implementation and query type; PostgreSQL and InnoDB have different detailed semantics. |
| MVCC means no locks are used. | MVCC manages read versions; writes, locking reads, and DDL can still use locks. |
| A stable snapshot is always the latest data. | A snapshot can be consistent yet older than commits occurring after the snapshot point. |
| Isolation automatically protects all business constraints. | Logic and constraints must still express the rules, especially when constraints span multiple rows. |
| You only need to retry the failed SQL statement. | A serialization failure usually requires rolling back and re-running the entire transaction with fresh data. |
| Every endpoint has the same isolation because the primary uses SERIALIZABLE. | Replicas, caches, brokers, and external services may have their own consistency models. |
| A higher isolation level is always better. | You must balance guarantees, latency, contention, rollback rate, and business requirements. |

## 15. Key Takeaways

**The purpose of isolation is to control what transactions can observe and which interaction schedules are allowed to occur.** Isolation levels express the strength of this contract; anomalies such as dirty read, non-repeatable read, phantom, lost update, and write skew help clarify the limits of each mechanism.

When choosing an isolation level, start from the business invariants and transaction schedules that need protection. Then determine the snapshots, locks, constraints, and error behaviors suited to the actual DBMS. Finally, express the contract in verifiable statements: which transactions, reading which data, what changes may be seen, which errors are permitted, and which endpoints fall within the guarantee scope.
