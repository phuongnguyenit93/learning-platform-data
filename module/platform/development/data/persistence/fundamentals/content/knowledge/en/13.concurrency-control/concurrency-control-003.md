# Pessimistic Locking and Scope of Locked Resources

**Pessimistic locking** is a concurrency control approach in which a transaction asks the database to hold one or more locks so that conflicting operations must **wait, fail, or skip busy resources**, depending on the lock type and query. Its purpose is to protect a read–check–write workflow when multiple actors can modify the same data.

The most important question is not merely "to lock or not to lock," but **which resources are locked, under what lock mode, for how long, and which operations are blocked**. Locking an existing row is not equivalent to locking every future row that might match the same predicate. Locking a row also does not mean blocking every `SELECT` from other sessions.

This lesson belongs to the **Concurrency Control** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module aims to build a solid foundation in application persistence—from data modeling, schemas, queries, and indexes to transactions, isolation levels, and concurrency control—while designing safe persistence boundaries in Java, handling connection failures, schema evolution, security, backups, and performance. This lesson focuses on **choosing the right lock scope for a business invariant**, implementing it safely in Java, and evaluating how locking affects concurrency.

The primary SQL examples use **PostgreSQL**. Other DBMSs such as MySQL/InnoDB and SQL Server have locking semantics, lock scopes, and syntax that are not identical; key differences are noted separately.

## 1. When Is Pessimistic Locking Needed?

Suppose two customers concurrently place orders for a product with only **5 units** remaining. Each customer wants to buy **4 units**:

```text
T1: SELECT available = 5
T2: SELECT available = 5
T1: sees sufficient stock, prepares to deduct 4
T2: also sees sufficient stock, prepares to deduct 4
```

If the application checks stock from a read and then updates without concurrency conditions, one or both decisions may rely on **stale information**. The issue is that the business flow must observe a meaningful state when deciding to write and must preserve the invariant `available >= 0`.

Pessimistic locking can serialize the contested portion of work:

```text
T1: BEGIN
T1: SELECT product 10 FOR UPDATE  -> holds row lock
T1: checks available = 5
T2: BEGIN
T2: SELECT product 10 FOR UPDATE  -> must wait for T1
T1: deducts 4; COMMIT
T2: resumes, sees available = 1; rejects buying 4
```

In PostgreSQL `READ COMMITTED`, T2's locking read after waiting for a concurrent update is typically evaluated against the appropriate committed row version. In other engines or isolation levels, the transaction may receive a conflict error and need to retry. **Locks are a means to protect invariants, not a replacement for condition checks at write time.**

Pessimistic locking is especially useful when:

- Many requests frequently contend on the same object, such as a balance, inventory item, or status record.
- A transaction must **read the current state, evaluate multiple conditions, and then update** related rows.
- The cost of a write decision failing late is higher than the cost of controlled lock waits.
- Transactions can be kept short, the number of locked resources is small, and lock acquisition order is clear.

When you only need a single conditional update on one row, an **atomic `UPDATE`** can sometimes protect the business rule without a separate `SELECT ... FOR UPDATE`. This is examined closely in section 9.

## 2. Core Concepts: Resource, Lock Mode, and Lock Lifetime

A lock has at least four properties to define:

| Component | Design Question | Example |
|---|---|---|
| **Resource** | Which piece of data or structure is protected? | One `inventory` row, multiple `accounts` rows, a table, an index key range |
| **Lock mode** | Which operations can run concurrently and which conflict? | Shared read lock, update/exclusive lock, `FOR UPDATE`, `FOR SHARE` |
| **Lock scope / granularity** | A single row, set of rows, index range, or entire table? | Row with `product_id = 10` vs. all products in the warehouse |
| **Duration** | When is the lock released? | Typically upon `COMMIT`/`ROLLBACK` of the transaction holding the lock |

**Granularity** is the level of detail of the locked resource. Locking too broadly forces unrelated transactions to wait on each other; locking too narrowly can leave required data unprotected. Both are design flaws if they mismatch the business invariant.

In PostgreSQL, distinguish **row-level locks** from the accompanying **table-level lock**: `SELECT ... FOR UPDATE` acquires row-level locks on the target rows while also acquiring a `ROW SHARE` table-level lock mode on the table being read for locking. Here, `ROW SHARE` is the **name of a table-level lock mode**, not a shared lock on individual rows. An `UPDATE` statement also acquires a `ROW EXCLUSIVE` table-level lock alongside row-level locks based on the update type.

Locks are normally held until the transaction ends; timeouts, `NOWAIT`, `SKIP LOCKED`, savepoints, and connection failures can alter how statements conclude or release certain locks. Never assume a lock has been released simply because Java returned from a method while the transaction remains open.

## 3. Levels of Locked Resources

### 3.1. Row-Level Locks

This is the standard level for read–modify–write on a specific entity. In PostgreSQL:

```sql
BEGIN;

SELECT product_id, available
FROM inventory
WHERE product_id = 10
FOR UPDATE;

-- Evaluate business logic, then UPDATE and COMMIT/ROLLBACK.
```

holds an update lock on the **found row** until the transaction ends. Another transaction attempting to `UPDATE`, `DELETE`, or `SELECT ... FOR UPDATE` the same row must coordinate with that lock: wait, fail, or skip depending on the query. However, a normal `SELECT` in PostgreSQL under MVCC **usually still reads the visible committed version** of the row without necessarily waiting for the update lock to be released.

If `WHERE product_id = 10` **finds no rows**, the query creates no row-level lock for product `10`. It does not stop another transaction from inserting `product_id = 10` afterward. This is a critical limitation when trying to guarantee "no row satisfies the condition."

If the query returns 500 rows and locks all of them, the effective scope is a **500-row set**, not just one row simply because the statement says `FOR UPDATE`. `WHERE` predicates, joins, execution plans, and DBMS behavior all affect how many rows and resources are locked. In PostgreSQL, `FOR UPDATE` normally locks the selected rows; when `LIMIT` is present, ordering and lock placement can affect the number of locked rows, so verify the actual plan and behavior.

### 3.2. Table-Level Locks

Table-level locks coordinate DML, DDL, and other operations on table structures. In PostgreSQL, table lock *modes* go beyond just two "read"/"write" labels; for example:

| PostgreSQL Statement | Commonly Associated Table Lock | Meaning |
|---|---|---|
| Normal `SELECT` | `ACCESS SHARE` | Compatible with many other activities; conflicts with `ACCESS EXCLUSIVE` |
| `SELECT ... FOR UPDATE` | `ROW SHARE` | Accompanies locks on selected rows |
| `INSERT` / `UPDATE` / `DELETE` | `ROW EXCLUSIVE` | Coordinates writes, still generally allowing DML on other rows in parallel |
| `LOCK TABLE ... IN ACCESS EXCLUSIVE MODE` | `ACCESS EXCLUSIVE` | Blocks many other read/write operations until the transaction ends |

An `UPDATE` holding **table-level `ROW EXCLUSIVE`** does not seize the entire table to ban every other `UPDATE`; such table modes generally remain compatible with other `ROW EXCLUSIVE` locks. Specific conflicts on modified rows are controlled via row-level locks. By contrast, some DDL operations require strong table-level locks and must wait for active reading/writing transactions. That is why schema migrations must evaluate lock hold times and concurrent workload.

Use strong table-level locks only when business or administrative tasks truly demand them. Avoid turning a single-record check into a full-table lock, as it easily degrades throughput and increases system latency.

### 3.3. Range, Gap, and Predicate Locks

Conditional queries often need to protect **the set of rows that could appear**, not just existing rows. For example:

```sql
SELECT id FROM reservations
WHERE room_id = 7
  AND start_at < :requested_end
  AND end_at > :requested_start;
```

If the current result is empty, another transaction can still insert an overlapping reservation. A row lock on "zero rows" cannot protect non-overlap.

DBMSs use different mechanisms:

- **MySQL/InnoDB:** *locking reads* and writes may use **record locks**, **gap locks**, or **next-key locks** on indexes depending on predicates, indexes, isolation level, and operation type. Under `REPEATABLE READ`, range queries often lock a scope wider than a single row; exact lookups on a unique index with all columns covered may lock only the corresponding record. Indexes and query plans have significant impact.
- **SQL Server:** may use **key-range** locks under suitable conditions/isolation levels such as `SERIALIZABLE` with an appropriate index; the engine can also lock pages, tables, or perform *lock escalation*. Hints like `ROWLOCK`, `UPDLOCK`, and `HOLDLOCK` must be understood in SQL Server terms rather than translated directly to PostgreSQL syntax.
- **PostgreSQL:** `SELECT ... FOR UPDATE` does not automatically create gap locks to block future inserts matching the condition. `SERIALIZABLE` uses **Serializable Snapshot Isolation (SSI)** with *predicate locks / SIREAD* to track read–write dependencies and detect non-serializable schedules; these locks **do not behave like instant insert-blocking locks**, instead aborting a transaction with a serialization error when needed.

Thus, **"locking a query" is not a uniform concept across DBMSs**. You must specify whether you mean locking existing rows, an index range, or a dataset-wide invariant—never deduce behavior merely from similar-looking SQL.

### 3.4. Application-Level Locks and Advisory Locks

PostgreSQL supports **advisory locks** keyed by application-defined identifiers (for instance, an integer representing a logical resource). This coordinates work that does not map neatly to a single row, yet the DB **does not automatically force `INSERT`/`UPDATE` statements to respect advisory locks**. Every involved code path must adhere to the same convention.

Distinguish **session-scoped** from **transaction-scoped** advisory locks: session locks can outlive a commit, which is especially hazardous if a connection returns to a pool without releasing them. When using transaction-scoped advisory locks, verify that locks are acquired and released within appropriate transaction boundaries. Whenever uniqueness or data rules can be protected directly, prefer **DB constraints** over relying purely on an application-level lock convention.

## 4. Common Row Lock Modes in PostgreSQL

PostgreSQL provides several row-lock levels for different scenarios:

| Syntax | Practical Meaning | Typical Use Case |
|---|---|---|
| `FOR UPDATE` | Strong lock protecting rows before update/delete; conflicts with other row lock modes | Read–check–write on a row about to be modified |
| `FOR NO KEY UPDATE` | Lock for updates that do not alter key columns referenced by FKs; weaker than `FOR UPDATE` | Updating ordinary attributes while cooperating with writers |
| `FOR SHARE` | Shared read lock preventing conflicting row changes within the transaction | Requiring stable reference data before another step |
| `FOR KEY SHARE` | Lighter shared lock, mainly protecting key values from deletion or changes affecting references | Foreign-key reference checks and identifier integrity |

These modes have their **own compatibility matrix**. For example, `FOR KEY SHARE` on a row can coexist with an update not touching key columns (`FOR NO KEY UPDATE`), whereas `FOR UPDATE` is stronger and conflicts with `FOR KEY SHARE`. Do not generalize every `FOR ...` clause as "exclusive."

For instance, when updating a row in PostgreSQL, the DB chooses a row lock strength depending on whether columns used by eligible unique indexes are modified; `DELETE` takes a stronger mode. Foreign-key constraints can also induce locks on **referenced tables or rows** that are not obvious from the application's SQL query. When analyzing contention, account for locks the DB acquires automatically to maintain integrity.

## 5. Locked Scope Does Not Automatically Equal Business Scope

### 5.1. Selecting the Right Rows in a `JOIN` Query

Suppose you need to lock an inventory row while also reading the product name:

```sql
SELECT i.product_id, i.available, p.name
FROM inventory AS i
JOIN products AS p ON p.id = i.product_id
WHERE i.product_id = 10
FOR UPDATE OF i;
```

In PostgreSQL, `FOR UPDATE OF i` restricts **which tables' rows are requested for update locking** to the alias `i`; it does not add row-level `FOR UPDATE` locks on `products p`. Using bare `FOR UPDATE` without naming the target table allows PostgreSQL to acquire row locks on all lockable tables in the query. Specifying `OF` avoids unnecessary locking when a `JOIN` only fetches reference details.

Do not assume `OF i` means only a single lock exists system-wide: **table-level locks**, constraint locks, and other plan-related locks still apply. If the business rule also requires locking `products`, model and lock it explicitly.

### 5.2. No Rows Found to Lock

A check-then-create pattern can suffer race conditions:

```sql
BEGIN;

SELECT id
FROM customer_profiles
WHERE customer_id = 42
FOR UPDATE;
-- No row found -> cannot lock a non-existent profile row.

INSERT INTO customer_profiles(customer_id, display_name)
VALUES (42, 'Lan');

COMMIT;
```

Two transactions can both observe no profile and then both insert. The core fix is adding `UNIQUE (customer_id)` and using `INSERT ... ON CONFLICT ...` per the business contract. If multi-step coordination is needed prior to creation, you can lock **an existing parent row** (such as `customers.id = 42`) by shared convention, or use `SERIALIZABLE` with retries. Never treat `SELECT ... FOR UPDATE` on an empty result as proof of uniqueness protection.

### 5.3. Multi-Row Invariants

Recall the rule that at least one of two doctors must remain on call. Each transaction locks **only its own doctor row** after reading the whole list:

```text
T1: sees A and B both on call -> locks A -> sets A off call
T2: sees A and B both on call -> locks B -> sets B off call
```

If reads and writes occur under a snapshot permitting *write skew*, both transactions can commit and leave **nobody on call**, even though each individual row was locked properly. What must be protected here is the **group invariant**, not a single row. Remedies include locking a representative row for the group, enforcing suitable DB constraints if the model allows, or using `SERIALIZABLE` transactions with proper retry handling. When locking multiple rows, ensure all write paths follow the same convention.

A helpful design question is: **"If another transaction modifies or inserts which resource would my current transaction's decision become wrong?"** The answer identifies the set of resources or constraints that must actually be protected.

## 6. Complete Example: Placing an Order with Pessimistic Locking

Create the inventory table:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    available  INTEGER NOT NULL CHECK (available >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO inventory(product_id, available) VALUES (10, 5);
INSERT INTO inventory(product_id, available) VALUES (11, 7);
```

**Transaction T1, Connection A:**

```sql
BEGIN;

SELECT available
FROM inventory
WHERE product_id = 10
FOR UPDATE;
-- Returns 5, holds row lock until transaction ends.

UPDATE inventory
SET available = available - 4,
    updated_at = now()
WHERE product_id = 10 AND available >= 4;
-- Verify updated row count is 1.

-- Keep transaction open while running T2's step.
```

**Transaction T2, Connection B:**

```sql
BEGIN;

SELECT available
FROM inventory
WHERE product_id = 10
FOR UPDATE;
-- Waits for T1 because this row holds a conflicting lock.
```

**Back on Connection A:**

```sql
COMMIT;
```

Once T1 commits, Connection B resumes and receives `available = 1` under the PostgreSQL `READ COMMITTED` illustration. T2 cannot buy 4 units and must end its transaction, for example:

```sql
ROLLBACK;
```

Timeline diagram:

```mermaid
sequenceDiagram
    participant A as T1 / Connection A
    participant DB as PostgreSQL
    participant B as T2 / Connection B
    A->>DB: BEGIN; SELECT inventory(10) FOR UPDATE
    DB-->>A: available=5; holds lock
    A->>DB: UPDATE available = 1
    B->>DB: BEGIN; SELECT inventory(10) FOR UPDATE
    Note over B,DB: T2 waits for row lock
    A->>DB: COMMIT
    Note over DB: Releases T1's lock
    DB-->>B: available=1
    B->>DB: ROLLBACK
```

**What is protected?** Row `inventory.product_id = 10` during A's transaction, and subsequently during B's transaction. There is no default reason to lock other products. A transaction updating `product_id = 11` can run in parallel unless other locks or constraints conflict.

**What is not protected?** Side effects outside the DB such as payment gateway calls, sending emails, publishing messages, or invariants spanning a group of products not covered by the locked rows. API design must coordinate transactions with idempotency/outbox when external operations are involved.

## 7. Multiple Resources: Lock in a Fixed Order

For example, transferring money between accounts 101 and 202 requires checking the source balance and updating both accounts. To reduce deadlocks, every transfer path should lock rows **in ascending identifier order** regardless of transfer direction:

```text
Before transferring 101 -> 202: lock 101, then 202
Before transferring 202 -> 101: still lock 101, then 202
```

A simple, easy-to-verify approach is acquiring each lock in sorted ID order within the same transaction:

```sql
BEGIN;

SELECT balance FROM accounts WHERE id = 101 FOR UPDATE;
SELECT balance FROM accounts WHERE id = 202 FOR UPDATE;

-- Verify both rows exist, balance is sufficient, and all other invariants hold.
-- Execute source/target UPDATEs then COMMIT.
```

If two parties transfer in opposite directions while following the same order, one waits on account 101 before attempting to lock 202—avoiding each holding one account while waiting for the other. **Consistent ordering reduces deadlock risk, though it does not eliminate all deadlocks**: locks from foreign keys, triggers, DDL, or other write paths can still form wait cycles.

Do not extend a transaction to make network calls while holding balance locks. Separate the DB decision phase from external side effects using suitable transaction coordination; if multi-step work is unavoidable, set timeouts and design explicit recovery.

## 8. Lock Waits, `NOWAIT`, `SKIP LOCKED`, and Timeouts

When encountering a conflicting lock, many statements **wait** by default until the lock is released or an error occurs. This wait causes *lock contention* and increases response latency. PostgreSQL provides three common controls.

### 8.1. `NOWAIT`: Failing Fast When a Resource Is Busy

```sql
BEGIN;

SELECT available
FROM inventory
WHERE product_id = 10
FOR UPDATE NOWAIT;

-- If row lock cannot be acquired immediately, PostgreSQL errors instead of waiting.
```

Useful when an API needs to return "busy, try again later" or route the request to a queue. In PostgreSQL, `NOWAIT` on a locking clause applies to **row-level** locks; required table-level locks are still acquired normally and may wait. Thus `NOWAIT` does not guarantee every phase of the SQL statement is wait-free.

### 8.2. `SKIP LOCKED`: Skipping Busy Rows When Processing Queues

Example of a worker claiming a batch of pending jobs:

```sql
BEGIN;

SELECT id, payload
FROM jobs
WHERE state = 'PENDING'
ORDER BY created_at, id
LIMIT 10
FOR UPDATE SKIP LOCKED;

-- Mark these exact selected jobs as PROCESSING in the same transaction.
-- Then COMMIT quickly so other workers can claim different jobs.
```

`SKIP LOCKED` lets multiple workers pick different rows without waiting on an already-locked row. However, it deliberately provides an **incomplete view omitting busy rows**, making it unsuitable for aggregate reports, exact counts, or workflows requiring strict global ordering. Job dispatching still needs explicit states, leases/timeouts to recover abandoned jobs, and idempotent handlers; row locks release upon commit and do not replace job recovery mechanisms.

With multiple workers, `ORDER BY` clarifies priority as best effort, yet an older locked job can be skipped repeatedly. Monitor for starvation and retry failed jobs; never assume `SKIP LOCKED` guarantees fairness.

### 8.3. Bounding Wait Time

PostgreSQL supports `lock_timeout` to cancel a statement waiting too long for a lock and `statement_timeout` to limit total statement execution time. Inside a transaction, these can be set temporarily:

```sql
BEGIN;

SET LOCAL lock_timeout = '500ms';
SET LOCAL statement_timeout = '3s';

SELECT available
FROM inventory
WHERE product_id = 10
FOR UPDATE;

-- Check result, proceed, and COMMIT or ROLLBACK.
```

If a statement times out inside a PostgreSQL transaction, the transaction typically enters an aborted state until rolled back or handled via an appropriate savepoint. Do not treat a timeout as proof that a business action never took effect if the timeout happened near the commit boundary or involved external side effects; classify by phase and verify actual state.

## 9. Pessimistic Locking or Atomic `UPDATE`?

Not every contention case warrants adding `SELECT ... FOR UPDATE`. For a single row and simple condition, the invariant can go straight into SQL:

```sql
UPDATE inventory
SET available = available - :quantity,
    updated_at = now()
WHERE product_id = :product_id
  AND available >= :quantity
RETURNING available;
```

In PostgreSQL inside a `READ COMMITTED` transaction, the `UPDATE` coordinates row locks and evaluates the predicate against the appropriate version under concurrent writes. Once `quantity > 0` has been validated and the statement returns `0` rows, the business operation must not be considered a successful stock deduction. This pattern eliminates a separate read round trip and closes the gap between reading and writing.

| Approach | When Suitable | Limitations to Remember |
|---|---|---|
| Atomic `UPDATE ... WHERE` | Invariant expressible in a single write on a row or suitable resource set | Must inspect affected rows; multi-row/multi-table flows may need transactions and extra constraints |
| `SELECT ... FOR UPDATE` then write | Must read current state to execute multiple related business steps before writing | Increases lock hold time; can cause waits and deadlocks |
| Optimistic locking (`version`) | Low contention, need to detect edits between read and write | On version mismatch, must re-read and recompute decision—never overwrite blindly |
| `SERIALIZABLE` + retry | Multi-row/range invariants hard to express with local locks | Can raise serialization errors; must retry the entire transaction |

Optimistic locking example:

```sql
UPDATE documents
SET content = :new_content,
    version = version + 1
WHERE id = :document_id
  AND version = :version_read_before;
```

If no row is updated, the caller must handle the version conflict. Pessimistic locking and optimistic locking are not strictly mutually exclusive: systems can combine atomic conditional writes, transaction locks, and version columns at different boundaries. Choose based on **the invariant, contention rate, transaction length, and retry cost**.

## 10. How Indexes and Query Predicates Affect Actual Lock Scope

Indexes typically speed up locating resources to lock, yet their impact also depends on the DBMS:

1. **PostgreSQL:** a `SELECT ... FOR UPDATE` query can use an index to locate rows faster and shorten processing time. However, **row locks** primarily pertain to rows locked by the query—one cannot conclude merely from a `Seq Scan` that PostgreSQL holds update locks on **every scanned row**. Table-level locks and constraints can still have separate effects.
2. **InnoDB:** because locks are typically attached to **index records**, lacking a suitable index for a locking read or range `UPDATE` can cause the engine to lock many more records/gaps than expected. A query looking up one business object while scanning wide index ranges can severely reduce concurrency. That is why checking indexes and execution plans on MySQL is essential when diagnosing lock contention.
3. **SQL Server:** access plans, hints, key-range locks, and lock escalation can broaden lock scope to page or table granularity. This differs from PostgreSQL's typical model, which does not automatically escalate row locks to table locks in the same manner.

Even with good indexes, a transaction holding `FOR UPDATE` on an inventory row during a 10-second external API call still creates a bottleneck. **Shortening lock duration** is often far more effective than tweaking query syntax alone.

For range queries and preventing new rows (such as non-overlapping bookings), never treat "has an index and `FOR UPDATE`" as sufficient proof. Identify **phantom/insert races** and add constraints or select an appropriate isolation level. PostgreSQL supports `EXCLUDE` constraints for certain interval-overlap rules when the data model and operators fit.

## 11. Using Pessimistic Locking in Java/JDBC

In JDBC, transaction boundaries must be explicit. With `autoCommit=true`, `SELECT ... FOR UPDATE` can end the transaction and release the lock immediately after that statement, **before the application runs the next `UPDATE`**. Therefore, to protect the full read–check–write sequence, use the same connection with `autoCommit=false`.

Example transaction placing a purchase order, validating positive quantity before writing:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class InventoryService {
    private final DataSource dataSource;

    public InventoryService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean reserve(long productId, int quantity) throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int available;
                String select = "SELECT available FROM inventory " +
                        "WHERE product_id = ? FOR UPDATE";
                try (PreparedStatement statement = connection.prepareStatement(select)) {
                    statement.setLong(1, productId);
                    try (ResultSet result = statement.executeQuery()) {
                        if (!result.next()) {
                            connection.rollback();
                            return false;
                        }
                        available = result.getInt("available");
                    }
                }

                if (available < quantity) {
                    connection.rollback();
                    return false;
                }

                String update = "UPDATE inventory SET available = available - ? " +
                        "WHERE product_id = ? AND available >= ?";
                try (PreparedStatement statement = connection.prepareStatement(update)) {
                    statement.setInt(1, quantity);
                    statement.setLong(2, productId);
                    statement.setInt(3, quantity);
                    if (statement.executeUpdate() != 1) {
                        throw new SQLException("Inventory update did not affect one row");
                    }
                }

                connection.commit();
                return true;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

This example illustrates locking **a single row** alongside a conditional update guarding the invariant. Production code needs a clear policy for **errors thrown during `commit()`**: if the connection drops at commit, `rollback()` or an exception does not prove the DB failed to commit. For operations whose effects must not repeat, attach an operation/idempotency ID to the data and reconcile the outcome before retrying. Also configure timeouts, handle deadlocks, and return connections to the pool per contract; never hold a transaction across external calls.

The code sample uses standard Java and PostgreSQL JDBC; `FOR UPDATE` syntax and locking mechanisms must be adapted for other DBMSs. Set `lock_timeout`/statement timeouts appropriately when latency budgets are tight.

## 12. Spring/JPA: `PESSIMISTIC_WRITE` and Transaction Scope

JPA provides `LockModeType.PESSIMISTIC_WRITE` to request a pessimistic lock when loading an entity:

```java
public interface InventoryRepository extends JpaRepository<Inventory, Long> {
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select i from Inventory i where i.productId = :id")
    Optional<Inventory> findLockedById(@Param("id") Long id);
}

@Service
public class InventoryApplicationService {
    private final InventoryRepository repository;

    public InventoryApplicationService(InventoryRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void reserve(long productId, int quantity) {
        if (quantity <= 0) throw new IllegalArgumentException("invalid quantity");
        Inventory item = repository.findLockedById(productId).orElseThrow();
        if (item.getAvailable() < quantity) {
            throw new IllegalStateException("insufficient inventory");
        }
        item.setAvailable(item.getAvailable() - quantity);
    }
}
```

This snippet assumes types `Inventory`, `JpaRepository`, `Lock`, `Query`, `Param`, `Service`, and `Transactional` are imported/declared properly in the project. With Hibernate on PostgreSQL, pessimistic write locks typically translate to `SELECT ... FOR UPDATE` or a corresponding variant, yet **the actual SQL and lock scope** depend on the provider, dialect, join/fetch queries, and configuration. Inspect the generated SQL whenever locking behavior affects correctness.

Points to verify:

- **A transaction must be active** when acquiring the lock and stay open until write decisions finish. Calling the repository without an active transaction can cause JPA errors or leave subsequent work unprotected.
- **Do not assume every `@Transactional` call starts a new transaction**: propagation can cause a method to join an outer transaction, making lock duration longer than the inner method alone.
- **Self-invocation and proxies:** calling a `@Transactional` method via `this.method()` within the same bean can bypass the interceptor under Spring's default proxy configuration; design service boundaries clearly.
- **Avoid overly broad locks from joins/fetches:** ORM queries can lock rows across multiple tables or emit multiple SQL statements. If only `inventory` needs locking, a dedicated lookup by primary key is easier to control.
- **Timeouts and retries:** `PESSIMISTIC_WRITE` does not eliminate deadlocks, dropped connections, or serialization failures. Handle failures in a fresh transaction; never retry endlessly inside a broken transaction.

Note that `PESSIMISTIC_WRITE` is **different** from optimistic locking's `@Version`. `@Version` typically guards updates via a version check; it does not hold a row lock from read time. Both mechanisms can complement each other, though their guarantees should not be confused.

## 13. Deadlocks: When Each Transaction Holds a Lock the Other Needs

A deadlock occurs when a wait cycle exists among locks. For example:

```text
T1: locks account 101
T2: locks account 202
T1: waits for lock on account 202  (held by T2)
T2: waits for lock on account 101  (held by T1)

T1 waits for T2, T2 waits for T1 -> deadlock
```

PostgreSQL typically detects deadlocks after a check interval and aborts one transaction, reporting SQLSTATE `40P01`. That does not mean the business request completed automatically. The application must roll back the aborted transaction and, if the operation allows, retry **the entire read–decide–write unit of work** in a new transaction with bounded attempts and backoff.

Ways to reduce deadlocks and lock contention:

1. **Lock in a fixed order** across all related write paths.
2. **Keep transactions short**; perform heavy computation or external service calls outside lock hold times whenever possible.
3. **Lock only the right resources**; avoid extra locks from joins, overly broad range queries, or missing DBMS-appropriate indexes.
4. **Use timeouts and controlled retries**; distinguish transient contention errors from bad input or invalid data.
5. **Enforce DB constraints** for uniqueness, foreign keys, and directly expressible invariants rather than relying solely on lock conventions in code.

Never fix deadlocks by setting massive timeouts. Huge timeouts keep requests and connections tied up, increase pool pressure, and trigger cascading failures across other requests.

## 14. Observing and Verifying Lock Scope

With PostgreSQL, start with **two independent connections** in a test environment using a controlled schedule to reproduce lock waits. Key tools:

```sql
-- Inspect session and transaction locks (visibility depends on role permissions).
SELECT pid, locktype, mode, granted, relation::regclass AS relation_name
FROM pg_locks
WHERE relation IS NOT NULL
ORDER BY pid, relation_name, mode;

-- Inspect who is blocked and by which session.
SELECT pid, state, wait_event_type, wait_event,
       pg_blocking_pids(pid) AS blocking_pids,
       query
FROM pg_stat_activity
WHERE wait_event_type = 'Lock';
```

**Caveat when reading `pg_locks`:** PostgreSQL row-level locks are typically stored inside tuples, so not every locked row appears as a `tuple` row in `pg_locks`. A transaction waiting for a row lock may appear as waiting on `transactionid`. Therefore, never conclude "no tuple lock shown means no row lock exists." Combine `pg_stat_activity`, `pg_blocking_pids`, lock wait logs, and reproduction tests to pinpoint root causes.

In production systems, monitor **lock wait time**, timed-out requests, deadlocks, long transactions, waiting connections, throughput, and impact on p95/p99 latency. PostgreSQL can log lock waits when `log_lock_waits` is enabled alongside a suitable `deadlock_timeout`; configure per environment and beware of sensitive values appearing in SQL text.

When using `EXPLAIN (ANALYZE, BUFFERS)` to inspect queries, remember `ANALYZE` **actually executes the query**. Execution plans help analyze data access paths, yet **are not a complete map of every lock**. To verify contention scope, hold a lock in one transaction while another attempts operations on the same/other rows and observe waits/timeouts; looking at `Index Scan` alone is not enough.

### Minimum Experiments Worth Running

| Run | Connection A | Connection B | Expected (PostgreSQL `READ COMMITTED`) |
|---|---|---|---|
| 1 | `BEGIN; SELECT ... WHERE product_id=10 FOR UPDATE` | `BEGIN; UPDATE` row 10 | B waits for A or times out; after A's `COMMIT`, B proceeds against updated state |
| 2 | Open a new transaction and re-lock row 10 | Regular `SELECT` of row 10 on a new connection | B normally reads the appropriate committed version without waiting on A's row lock |
| 3 | Open a new transaction and re-lock row 10 | `UPDATE` existing row 11 on a new connection | B normally updates row 11 unless other conflicts exist |

**Each row is an independent test run**: close transactions on both connections, reset fixtures if needed, then start the next run. In particular, do not attempt to send new commands on a connection currently blocked waiting on a lock. Run 3 requires row `product_id = 11` in the fixture as shown in section 6.

To test `SKIP LOCKED`, use a `jobs` table and two workers in separate transactions. To test a **missing-row** race, have two transactions concurrently check for a missing profile and attempt insertion, verifying `UNIQUE` and `ON CONFLICT` handling. Experiments must explicitly synchronize statement order; never rely on `sleep` to infer correctness.

## 15. Common Misconceptions

- **"`SELECT ... FOR UPDATE` locks the whole table."** Not by default. It acquires row locks on selected rows and an accompanying table-level lock mode; many rows can be locked if the query returns many rows, and DDL may be affected by the table lock.
- **"Locking a row means nobody else can read it."** False for standard MVCC `SELECT` in PostgreSQL; readers can observe an appropriate committed snapshot.
- **"When no row is found, `FOR UPDATE` locks the ability to insert a new row."** False for standard PostgreSQL row locks; you need constraints, locking a representative resource, or predicate-level protection.
- **"Locking individual rows keeps all multi-row invariants safe."** False if relevant rows or datasets are left out of the invariant; write skew and insert races demand broader solutions.
- **"`NOWAIT` or `SKIP LOCKED` guarantees operations are instant or fair."** False; table locks, I/O, job availability, and starvation risks still apply.
- **"Having an index means the DB locks only one record."** Cannot be assumed across DBMSs; InnoDB in particular can lock ranges or multiple index records.
- **"With `@Transactional`, it is fine to hold locks during external service calls."** You technically can, but it typically creates long waits and still provides no atomicity for the external service.
- **"Rolling back after an exception always proves no effect happened."** Distinguish pre-commit errors from lost responses during commit; idempotency and reconciliation remain vital.

## 16. Choosing Lock Scope from Business Rules

When designing contended persistence operations, answer these questions in order:

1. **What invariant must hold?** E.g., `available >= 0`, "no two profiles per customer," or "at least one doctor on call."
2. **Which actors could violate the invariant?** An `UPDATE` on an existing row, an `INSERT` of a new row, a `DELETE`, multi-row changes, or external services?
3. **Which resource set must be protected?** A single existing row, multiple rows with known IDs, a group representative row, or a range/predicate result set.
4. **What do your actual DBMS and isolation level provide?** Row locks, key-range locks, predicate/SSI tracking, constraints, `SERIALIZABLE`, `NOWAIT`, `SKIP LOCKED`?
5. **How long must locks be held, and what if acquisition fails?** Choose short transactions, lock ordering, timeouts, backoff, retries, and business error responses.
6. **How do you prove it works?** Test with at least two independent connections, controlled concurrent schedules, post-commit invariant checks, and lock observation tools.

Pessimistic locking is effective when **each transaction locks only the resources it needs, at the right level, for the shortest reasonable duration**. In Java, that must be reflected consistently across transaction boundaries, SQL or ORM usage, DB constraints, and error handling. Picking the wrong lock scope can both bottleneck the system and **fail to protect the invariant**; picking the right one safely coordinates related transactions while preserving parallel execution for uncontended data.
