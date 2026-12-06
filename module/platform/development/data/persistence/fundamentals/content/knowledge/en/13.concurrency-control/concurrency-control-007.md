# Distinguishing Row Locks, Range Locks, and Higher-Level Locks

## Learning Objectives

After this lesson, learners can:

- Distinguish **row locks**, **range locks (range/gap/next-key locks)**, and broader locks such as table or metadata locks based on the protected resource and conflict scope.
- Explain why locking several existing rows **does not mean** locking an entire `WHERE` condition or future rows that may be inserted later.
- Identify differences between **PostgreSQL** and **MySQL/InnoDB** regarding range locking, snapshots, and phantom read control.
- Choose how to protect a business invariant when multiple Java transactions concurrently check and update data.
- Observe lock waits, reduce deadlock risks, and design JDBC/Spring transactions with clear boundaries.

## 1. Why Must We Distinguish Lock Scopes?

Suppose a Java application manages class registrations. Two requests simultaneously check available seats in class 42 and then add a student. If both read one seat left, both may decide registration succeeds and exceed capacity.

The solution lies not only in the `SELECT` statement, but in **which resource must be protected during the interval from check to write**. Locking a class row, locking existing registration rows, and locking a key range that could hold new registrations are different mechanisms.

A *lock* is how a DBMS coordinates incompatible operations on the same resource. When one transaction holds a lock, another may wait, fail immediately, or proceed depending on the lock type, lock mode, isolation level, and statement. DBMSs also use **MVCC** to let snapshot reads proceed without blocking every writer.

In the `DATA_PERSISTENCE_FUNDAMENTALS` module, understanding locks helps learners design Java persistence boundaries, protect transactions, pick isolation levels, and weigh performance costs. An overly broad lock can throttle concurrency; an overly narrow lock can fail to uphold the required business rule.

### Two Dimensions to Separate

**Lock scope (granularity/scope)** answers: *Which resource does the lock cover?* E.g., a single row, an index key range, a data page, an entire table, or object metadata.

**Lock mode** answers: *Which operations conflict with that lock?* E.g., a shared lock can coexist with other read locks while conflicting with write requests; an exclusive lock generally blocks more conflicting operations.

Therefore, saying "the transaction locked the table" is incomplete: you must know **in which mode** the table is locked. Similarly, `SELECT ... FOR UPDATE` locks rows to coordinate writes, yet typically **does not block normal `SELECT` queries** reading committed snapshots under MVCC.

## 2. Overview of Lock Levels

| Scope | Protected Resource | Typical Example | Benefit | Trade-off |
| --- | --- | --- | --- | --- |
| **Row / record** | One or more identified rows | `SELECT ... FOR UPDATE WHERE id = ?` | Keeps contention close to modified data | Does not automatically block new rows matching a condition |
| **Index key range (range/gap/next-key)** | Index records and/or gaps between index keys | InnoDB `SELECT ... FOR UPDATE` over a range at `REPEATABLE READ` | Can block inserts into the locked interval | Depends on DBMS, index, query plan, isolation; increases waits |
| **Page / table / partition** | Resource collection larger than one row | Table locks during DDL or explicit locking | Useful when broad coordination is needed | Can reduce concurrency for other transactions |
| **Schema / metadata** | Object structure and definitions | DDL altering columns, indexes, tables | Keeps structural changes consistent | Can block queries or DML during schema changes |
| **Logical / advisory lock** | Application-defined identifier | Locking by `job_id`, `tenant_id` | Synchronizes work not tied directly to one row | Works only when all actors adhere to the same convention |

These are **conceptual categories**, not a universal syntax catalog across every DBMS. PostgreSQL does not provide an "index gap lock" command equivalent to InnoDB's gap/next-key locks; SQL Server has key-range locks in certain modes; page-level locking and lock escalation also differ across engines.

```mermaid
flowchart TD
    A[What needs protection?] --> B{Resource or invariant}
    B -->|Specific row| C[Row lock / conditional UPDATE]
    B -->|Possibility of new rows in a set| D[Consider range locks, SERIALIZABLE, or redesign invariant]
    B -->|Whole table / schema change| E[Appropriate table or metadata lock]
    B -->|Cross-process logical task| F[Advisory lock by convention]
    C --> G[Evaluate transaction scope and contention]
    D --> G
    E --> G
    F --> G
```

## 3. Row Locks: Protecting Identified Records

### 3.1. `SELECT ... FOR UPDATE` in PostgreSQL

Consider an inventory table with one row per SKU:

```sql
-- PostgreSQL: run examples only on a test database.
CREATE TABLE warehouse_stock (
    sku TEXT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

INSERT INTO warehouse_stock (sku, available)
VALUES ('BOOK-01', 4), ('PEN-01', 20);
```

Transaction T1 wants to check `BOOK-01` quantity and hold it while deciding to deduct stock:

```sql
-- Session A / T1
BEGIN;
SELECT available
FROM warehouse_stock
WHERE sku = 'BOOK-01'
FOR UPDATE;
-- Receives 4 and holds row lock on BOOK-01 until transaction ends.

UPDATE warehouse_stock
SET available = available - 1
WHERE sku = 'BOOK-01';

-- Keep transaction open to test interaction with Session B,
-- then COMMIT once observation is done.
COMMIT;
```

If T2 requests an `UPDATE` on `BOOK-01` while T1 holds the lock, T2 must wait or fail per timeout policy. However, T2 can still modify **other rows**, such as `PEN-01`, barring other conflicts. A normal `SELECT` reading `BOOK-01` in PostgreSQL typically continues and sees the committed version matching its snapshot; it is not blocked simply by T1's row lock.

Hands-on example with two connections:

```sql
-- Session A / T1: run up to here and leave transaction open.
BEGIN;
SELECT available FROM warehouse_stock
WHERE sku = 'BOOK-01' FOR UPDATE;
-- Wait for Session B to try its operation, then COMMIT.
COMMIT;
```

```sql
-- Session B / T2: run AFTER A's SELECT FOR UPDATE,
-- but BEFORE A's COMMIT.
BEGIN;
SET LOCAL lock_timeout = '1500ms';
UPDATE warehouse_stock
SET available = available - 1
WHERE sku = 'BOOK-01';
-- If T1 has not released the lock, expect lock timeout (SQLSTATE 55P03).
-- After an error in PostgreSQL, the transaction is marked aborted:
ROLLBACK;
```

Both sessions must be **two independent connections**. Run blocks in the annotated order; do not run everything on a single connection. In a test environment, you can change T2's operation to update `PEN-01` to observe the non-conflicting case.

### 3.2. `FOR UPDATE` Is Not the Only Row Lock Mode

PostgreSQL provides key row lock modes:

| Mode | Intended Use, Simplified Description | Notes |
| --- | --- | --- |
| `FOR UPDATE` | Protects rows about to be modified/deleted; strongest mode in this row-lock group | Conflicts with other row-lock modes on the same row |
| `FOR NO KEY UPDATE` | Protects row updates not modifying key values important to FKs | Weaker than `FOR UPDATE`, compatible with `FOR KEY SHARE` |
| `FOR SHARE` | Shared lock on read rows | Can coexist with `FOR SHARE`/`FOR KEY SHARE`, yet blocks certain writers |
| `FOR KEY SHARE` | Protects referenced keys from deletion or key changes breaking references | Less restrictive than `FOR SHARE`; does not block `FOR NO KEY UPDATE` |

Regular updates in PostgreSQL automatically acquire the appropriate row lock for the update type; `SELECT ... FOR UPDATE` beforehand is not always needed. A conditional `UPDATE` can check and change data in **one atomic statement**, reducing the interval between read and write:

```sql
UPDATE warehouse_stock
SET available = available - 1
WHERE sku = 'BOOK-01' AND available > 0
RETURNING sku, available;
```

If one row is returned, the operation reserved one unit. If no row is returned, the product may be missing or out of stock; business logic should distinguish as required. `CHECK (available >= 0)` adds another database safeguard. With concurrent writers updating **one row** under `READ COMMITTED`, PostgreSQL coordinates conflicts on the row and re-evaluates the `UPDATE` condition after the prior transaction ends.

### 3.3. `NOWAIT` and `SKIP LOCKED` Are Contention Policies

```sql
SELECT sku, available
FROM warehouse_stock
WHERE sku = 'BOOK-01'
FOR UPDATE NOWAIT;
-- If lock cannot be acquired immediately, error instead of waiting.
```

```sql
-- Illustrative pattern for workers claiming queued jobs:
SELECT id
FROM job_queue
WHERE status = 'READY'
ORDER BY id
FOR UPDATE SKIP LOCKED
LIMIT 10;
```

`NOWAIT` fits when users need quick feedback that a record is busy. `SKIP LOCKED` suits multi-worker queues where items held by others can be skipped. The `job_queue` table in the second snippet is a hypothetical app table, **not** created in the inventory exercise above.

`SKIP LOCKED` returns a view that **intentionally omits locked rows**; do not use it to sum money, check stock availability, or assert business invariants. In PostgreSQL, `NOWAIT` and `SKIP LOCKED` on row-locking clauses govern **row lock** acquisition, while accompanying table-level lock requests may still wait.

### 3.4. Key Limitation of Row Locks

Suppose this query **returns zero rows**:

```sql
BEGIN;
SELECT id
FROM registration
WHERE class_id = 42 AND student_id = 9001
FOR UPDATE;
-- No matching row exists to acquire a row lock on.
```

PostgreSQL does not lock a "future row" carrying `(42, 9001)` because of that statement. Another transaction can still insert that row unless another constraint or coordination mechanism exists. If business rules require **each student registers at most once per class**, `UNIQUE (class_id, student_id)` is the reliable DB safeguard, paired with duplicate-key error handling on write.

## 4. Range Locks: Protecting Value Intervals Against New Records

### 4.1. Why Locking Only Existing Rows Can Be Insufficient

T1 runs:

```sql
SELECT id FROM ticket
WHERE event_id = 7 AND seat_no BETWEEN 100 AND 110;
```

Suppose tickets for seats 100 and 105 currently exist. Locking only **those two existing rows** without guarding empty slots allows T2 to insert seat 108. When T1 re-reads the same `WHERE` clause, the result set changes. That is why some DBMSs lock **index key ranges** when preventing new rows from entering a predicate.

### 4.2. MySQL/InnoDB Gap Locks and Next-Key Locks

In **MySQL/InnoDB**, certain *locking reads*, `UPDATE`, or `DELETE` range operations at **`REPEATABLE READ`** lock index records and adjacent gaps:

- **Record lock** protects an index record.
- **Gap lock** protects a gap between index records, or before the first / after the last index key, aiming to prevent inserts into that gap. Gap locks have special compatibility rules, so never assume they behave identically to exclusive row locks.
- **Next-key lock** combines a record lock and the preceding gap, helping prevent new rows from being inserted into the range covered by an index scan.

**MySQL/InnoDB-specific** example (do not run this `CREATE TABLE` syntax verbatim on PostgreSQL):

```sql
CREATE TABLE ticket (
    id BIGINT PRIMARY KEY,
    event_id BIGINT NOT NULL,
    seat_no INT NOT NULL,
    KEY idx_event_seat (event_id, seat_no)
) ENGINE = InnoDB;

INSERT INTO ticket (id, event_id, seat_no)
VALUES (1, 7, 100), (2, 7, 105), (3, 7, 120);
```

Session A:

```sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT id, seat_no FROM ticket
WHERE event_id = 7 AND seat_no BETWEEN 100 AND 110
FOR UPDATE;
-- Hold transaction open while Session B tries INSERT.
COMMIT;
```

Session B, executed while Session A holds its range locks:

```sql
START TRANSACTION;
INSERT INTO ticket (id, event_id, seat_no)
VALUES (4, 7, 108);
-- May wait on index gap locks held by Session A.
COMMIT;
```

With InnoDB at `REPEATABLE READ`, in a range locking read using an appropriate index, T2 may **wait** because seat 108 falls inside the locked interval. Exact coverage also depends on the index picked by the optimizer, scan method, and DBMS version/configuration. Never deduce exact locked gaps solely from `BETWEEN`; inspect the execution plan and measure on your target system.

Common misconceptions:

- A plain `SELECT` in InnoDB `REPEATABLE READ` is normally a **consistent nonlocking read** from a snapshot; it does not automatically take next-key locks like `SELECT ... FOR UPDATE`.
- Looking up **an exact full unique key** in suitable cases may require only a record lock; never assume every `FOR UPDATE` locks gaps.
- In InnoDB `READ COMMITTED`, gap locking for searches and index scans is generally disabled, yet still occurs for cases such as foreign-key checks or duplicate-key checks; never conclude "gap locks never exist."
- Without a suitable index, the optimizer may scan and lock far more records than expected. Indexes affect both **performance** and **lock contention scope** in index-locking DBMSs.

### 4.3. PostgreSQL Has No Equivalent Gap/Next-Key Locking

PostgreSQL `SELECT ... FOR UPDATE` locks **selected rows** without automatically blocking other transactions from inserting new rows matching a condition that currently has no rows to lock. Even filtering via a B-tree index does not turn the statement into an InnoDB-style gap lock.

In PostgreSQL:

- **`READ COMMITTED`**: each regular `SELECT` takes a fresh snapshot, so phantoms can be observed between two reads.
- **`REPEATABLE READ`**: reads within the same transaction see a consistent snapshot; re-reads do not observe phantoms, yet two read–write transactions can still produce **write skew**.
- **`SERIALIZABLE`**: uses **Serializable Snapshot Isolation (SSI)** and **SIREAD / predicate lock** tracking to detect schedules at risk of non-serializability. These predicate locks **do not act like gap locks blocking every `INSERT`**; instead, a transaction may be aborted with `SQLSTATE 40001`, requiring the application to retry the whole transaction.

Hence, saying "PostgreSQL has predicate locks so `SELECT` blocks `INSERT`s in that range" is wrong. Similar terminology describes predicate tracking, yet **enforcement and wait/abort behavior differ**.

### 4.4. Complex Aggregate Conditions

Conditions like `COUNT(*)`, `SUM(...)`, `NOT EXISTS`, `JOIN`, or checking "no unpaid orders exist" usually do not correspond to one neat row for `FOR UPDATE`. For invariants like **maximum count**, **no duplicate records**, or **sum within quota**, design the data model and write coordination explicitly; never treat row locks on existing results as locking all future values.

## 5. Higher-Level Locks: Table, Metadata, and Logical Locks

### 5.1. Table Lock Does Not Mean "Lock All Reads"

Many SQL statements in PostgreSQL take a **table-level lock** in an appropriate mode, even when modifying a single row. For example:

- `SELECT ... FOR UPDATE` typically takes **`ROW SHARE`** on the table while locking selected rows.
- `INSERT`, `UPDATE`, and `DELETE` typically take **`ROW EXCLUSIVE`** on the table alongside required row locks.
- Many `ALTER TABLE` operations require **`ACCESS EXCLUSIVE`**, a very strong mode that can block even plain `SELECT`s depending on the DDL.

Names like `ROW SHARE` or `ROW EXCLUSIVE` are **table lock mode names**, not claims that the lock lives only on a row. Table lock modes have a compatibility matrix; thus a table-level lock can coexist with many concurrent read/write queries.

When you genuinely need to prevent other transactions from modifying **an entire table's** data briefly, PostgreSQL supports `LOCK TABLE` with an explicit mode. For example:

```sql
-- PostgreSQL: run only in a test environment.
BEGIN;
LOCK TABLE warehouse_stock IN SHARE MODE;
-- Transactions needing INSERT/UPDATE/DELETE require ROW EXCLUSIVE,
-- which conflicts with SHARE and may have to wait.
SELECT SUM(available) FROM warehouse_stock;
COMMIT;
```

Here, `SHARE MODE` remains compatible with other readers. It is **not** the strongest table lock mode. Broad table locks can bottleneck the whole system if transactions stay open too long; never use them as a default shortcut just because a representative row has not been identified.

### 5.2. Metadata Locks During Schema Evolution

Renaming columns, changing data types, adding constraints, or creating/dropping indexes may require locks protecting table definitions and deployment state. These locks impact **schema evolution** and application query wait times:

```sql
-- PostgreSQL example that may require ACCESS EXCLUSIVE depending on ALTER action.
ALTER TABLE warehouse_stock
ADD COLUMN updated_at TIMESTAMPTZ;
```

Do not assume every DDL statement uses the same lock mode. Operations such as `CREATE INDEX CONCURRENTLY` in PostgreSQL are designed to minimize blocking DML, trading off operational constraints of their own. MySQL uses **metadata locks** across queries and DDL. Therefore, Flyway/Liquibase migrations must be evaluated not only for runtime duration, but also for **traffic blocking risk** and rollback plans.

### 5.3. Lock Escalation and DBMS Differences

Some DBMSs, notably **SQL Server**, can **escalate numerous fine-grained locks into a lock on a coarser resource** under certain thresholds to reduce lock-management overhead. PostgreSQL **has no automatic row-to-table lock escalation of that sort**. Scanning many rows in PostgreSQL still warrants analysis, but do not copy another engine's lock-escalation rules onto it.

In InnoDB, record/gap/next-key locks tie closely to indexes; in engines using page or partition locks, scopes and conflict matrices differ again. When an operation "touches one row yet blocks many requests," check **table lock modes, indexes used, long-running open transactions, or metadata locks** rather than immediately assuming the DB locked the entire table.

### 5.4. Advisory Locks: Coordinating by Application Convention

PostgreSQL offers advisory locks for applications to identify logical resources:

```sql
BEGIN;
SELECT pg_advisory_xact_lock(42);
-- Only one transaction using the same advisory key with an incompatible mode
-- runs the guarded work at a time.
COMMIT;
```

`pg_advisory_xact_lock` is a **transaction-scoped advisory lock**, released automatically when the transaction ends. It **does not lock rows** of tables with `class_id = 42`; all actors must follow the same lock convention. Session-scoped locks (`pg_advisory_lock`) have a different lifecycle and can remain held outside transactions if connection pools are mismanaged. For rules expressible via `UNIQUE`, `CHECK`, or conditional updates, database constraints usually offer a more direct, verifiable line of defense.

## 6. Real-World Problem: Choosing the Right Lock for Registration Limits

A class has a maximum of 3 seats, and 2 students are already approved. Two concurrent requests arrive:

```text
T1: SELECT COUNT(*) ... WHERE class_id = 42 AND status = 'APPROVED'  -> 2
T2: SELECT COUNT(*) ... WHERE class_id = 42 AND status = 'APPROVED'  -> 2
T1: sees seat open, INSERT new APPROVED
T2: sees seat open, INSERT new APPROVED
T1/T2: COMMIT -> can result in 4 students / 3 seats
```

This is a **check-then-act** bug. Two transactions can break the invariant even if each reads from a consistent snapshot. The bug does not require either transaction to re-read and observe a phantom; that is why **read stability** must be distinguished from **write-decision safety**.

### 6.1. Why Locking Existing Registrations Is Insufficient

If T1 locks the two existing `APPROVED` registration rows and counts them, T2 can still insert a **new registration row** if no locking rule covers that insert. PostgreSQL row locks do not turn `class_id = 42 AND status = 'APPROVED'` into a range lock blocking new inserts.

### 6.2. Designing a Representative Capacity Row

A straightforward design stores capacity and reserved seats on **the same row**; every approval flow must update that row in the same transaction as inserting the registration.

```sql
-- PostgreSQL, standalone example separate from section 3's test table.
CREATE TABLE class_capacity (
    class_id BIGINT PRIMARY KEY,
    capacity INTEGER NOT NULL CHECK (capacity >= 0),
    reserved INTEGER NOT NULL DEFAULT 0,
    CHECK (reserved >= 0 AND reserved <= capacity)
);

CREATE TABLE class_registration (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    class_id BIGINT NOT NULL REFERENCES class_capacity(class_id),
    student_id BIGINT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('APPROVED', 'CANCELLED')),
    UNIQUE (class_id, student_id)
);

INSERT INTO class_capacity (class_id, capacity, reserved)
VALUES (42, 3, 2);
```

Reserve a seat using **a conditional `UPDATE`**:

```sql
BEGIN;

UPDATE class_capacity
SET reserved = reserved + 1
WHERE class_id = 42 AND reserved < capacity
RETURNING reserved;
-- Row returned: seat reserved.
-- No row returned: full or class missing; do not INSERT.

-- INSERT only when UPDATE returned exactly one row.
INSERT INTO class_registration (class_id, student_id, status)
VALUES (42, 9001, 'APPROVED');

COMMIT;
```

**These statements model the happy path**: in real code, the `INSERT` **must be skipped if `UPDATE` returns no row**. If the insert fails (e.g., student already registered), roll back the whole transaction to revert incrementing `reserved`. When canceling or switching classes, business logic must adjust `reserved` accordingly; no other path may insert directly while bypassing this mechanism.

In PostgreSQL `READ COMMITTED`, requests updating the same `class_capacity` row coordinate via row locks and `reserved < capacity`. The second request evaluates against the state after the first commits, preventing increments past `capacity` through this defined write path. `CHECK` provides an extra safeguard, while `UNIQUE` enforces one registration per student per class.

### 6.3. Locking a Parent Row as a Serialization Point

Without a counter, another approach is **locking the class row** before running `COUNT(*)` and inserting the registration. Every write path must follow the same order: `SELECT ... FROM class WHERE id = ? FOR UPDATE` → count registrations → decide write → commit. This locks the **class representative row**, not index ranges. It holds only when every competing path follows the rule; snapshot reads and DBMS isolation still matter, particularly under isolation levels retaining older snapshots.

### 6.4. `SERIALIZABLE` and Retries

If a rule spans multiple tables and predicates hard to pack into one updated row, PostgreSQL `SERIALIZABLE` can detect non-serializable schedules and abort a transaction with `SQLSTATE 40001`. The application must retry **the entire transaction**, including condition reads and write decisions, with bounded retries and idempotency handling—never just rerun the failed `INSERT`.

`SERIALIZABLE` does not mean every writer blocks like a giant table lock. PostgreSQL lets them run over snapshots and aborts conflicting transactions. Row locks, range locks, and serializable isolation are **related mechanisms that cannot be swapped mechanically**.

## 7. Java/JDBC Example: Reservation Transaction Protecting Invariants

The example below uses the `class_capacity` / `class_registration` model defined above. It returns `false` when full or missing, and rolls back if the registration insert fails. **The same connection** must handle both capacity update and registration insert.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class RegistrationService {
    private final DataSource dataSource;

    public RegistrationService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean approve(long classId, long studentId) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
            connection.setAutoCommit(false);

            try {
                boolean slotReserved;
                try (PreparedStatement update = connection.prepareStatement(
                        "UPDATE class_capacity "
                        + "SET reserved = reserved + 1 "
                        + "WHERE class_id = ? AND reserved < capacity "
                        + "RETURNING reserved")) {
                    update.setLong(1, classId);
                    try (ResultSet rows = update.executeQuery()) {
                        slotReserved = rows.next();
                    }
                }

                if (!slotReserved) {
                    connection.rollback();
                    return false;
                }

                try (PreparedStatement insert = connection.prepareStatement(
                        "INSERT INTO class_registration "
                        + "(class_id, student_id, status) "
                        + "VALUES (?, ?, 'APPROVED')")) {
                    insert.setLong(1, classId);
                    insert.setLong(2, studentId);
                    insert.executeUpdate();
                }

                connection.commit();
                return true;
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

Technical notes:

- Change isolation **before the transaction starts**, per driver/DBMS capability. The code targets PostgreSQL; `RETURNING` and JDBC retrieval may differ on other DBMSs.
- `PreparedStatement` binds parameters safely, yet does not protect against write races on its own. Primary protection comes from the conditional `UPDATE`, row locks, and database constraints.
- Keep each transaction open only long enough to update capacity and insert. Never call external APIs, wait for user input, or send emails while holding locks.
- On `UNIQUE` violations or connection failures, the entire transaction rolls back; translating SQL errors into business responses (already registered, full, temporarily busy) belongs explicitly in the service layer.
- With connection pools, verify how the transaction manager restores isolation/autoCommit when returning connections. In Spring, place boundaries on the service with `@Transactional` so repositories share one transaction.

### When to Use Optimistic Locking Instead of Row Locks?

When contention is low, you can add a `version` column and run `UPDATE ... WHERE id = ? AND version = ?`, checking affected rows. This is **optimistic concurrency control**: detecting that another writer changed the row between read and write instead of holding locks during computation. Still, a version on **one row** does not stop two transactions from inserting **two different new rows** matching a predicate; multi-row invariants still need appropriate mechanisms.

## 8. Deadlocks, Wait Time, and Observability

### 8.1. Deadlocks from Reversed Lock Ordering

For example, T1 locks account A then wants B; T2 locks B then wants A:

```text
T1: lock A ---- needs lock B ---- waits for T2
T2: lock B ---- needs lock A ---- waits for T1
```

This is a **deadlock**: a wait cycle where neither can proceed. PostgreSQL detects it and aborts one transaction with `SQLSTATE 40P01` (`deadlock_detected`). The application must roll back the aborted transaction and can retry the entire unit of work if safe to repeat.

To reduce risk, similar transactions should **acquire locks in a consistent order** (e.g., smaller account ID first, then larger ID), keep transactions short, and avoid widening lock scopes unnecessarily. `lock_timeout` bounds wait times, yet **does not fix the root cause** of deadlocks or enforce invariants in place of constraints.

### 8.2. Observing Blocked Queries in PostgreSQL

```sql
SELECT
    a.pid,
    a.state,
    a.wait_event_type,
    a.wait_event,
    a.xact_start,
    pg_blocking_pids(a.pid) AS blocking_pids,
    left(a.query, 180) AS query_sample
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
  AND a.wait_event_type = 'Lock'
ORDER BY a.xact_start NULLS LAST;
```

This query helps spot **waiting sessions**, when their transactions started, and which PIDs are blocking them. Role permissions may limit visible details. You can also inspect `pg_locks` for modes/resource types (`relation`, `transactionid`, `tuple`, `advisory`, etc.), yet **never assume every row lock appears as an easy-to-read `tuple` row**: PostgreSQL stores much row-lock state inside tuples themselves; waiting can show up as waiting on a transaction ID lock.

To bound lock waits in a test transaction:

```sql
BEGIN;
SET LOCAL lock_timeout = '2s';
-- Run the query that might block here.
COMMIT;
```

`lock_timeout` limits waiting for a lock, while `statement_timeout` bounds broader statement execution time. A SQL error inside a PostgreSQL transaction typically requires a rollback before reusing that transaction. Tracking p95/p99 latency, timeout rates, deadlocks, retry counts, and transaction durations helps uncover lock-scope changes hurting throughput.

## 9. Choosing a Mechanism by Business Requirement

| Requirement | Protection Point to Consider | Why |
| --- | --- | --- |
| Deduct stock of **one SKU** | `UPDATE ... WHERE available > 0 RETURNING` or row lock on the SKU | Every writer contends on a single representative row |
| Update multiple accounts sequentially | Row locks with consistent lock acquisition order | Curbs deadlocks and clarifies transaction boundaries |
| One person gets **at most one ticket per event** | `UNIQUE (event_id, user_id)` | Blocks duplicates right at the database, even when two requests both see "no ticket" |
| Maximum N seats in a class | Capacity counter row + conditional `UPDATE`; or `SERIALIZABLE` with retry | Protects aggregate invariant instead of locking only existing rows |
| Repeatable reads over a stable set in PostgreSQL | `REPEATABLE READ` for a read-only transaction | Uses one snapshot across multiple `SELECT` statements |
| Block inserts into an **index range** on InnoDB | Consider `REPEATABLE READ` + locking read and next-key/gap locks | Mechanism ties to InnoDB indexes, isolation, and scan patterns |
| Schema changes | DDL/migration plan aligned with table/metadata lock modes | Minimizes app blocking and prepares rollback |
| Multiple workers claiming jobs | `FOR UPDATE SKIP LOCKED` when appropriate | Lets workers skip already-locked jobs; never use for consistent sums |

There is no "always grab a bigger lock to be safe" rule. Overly wide locks throttle traffic, while overly narrow locks miss data or predicates needing protection. Start from **the invariant**, design data to enforce invariants with constraints or atomic updates, then pick isolation/locking suited to your DBMS and workload.

## 10. Practice Exercises and Self-Check Questions

**Exercise 1 — Row locks:** T1 runs `SELECT ... FOR UPDATE WHERE sku = 'A'` and keeps the transaction open. T2 wants to update SKU `'B'`. Must T2 necessarily block on `'A'`'s row lock? What if T2 modifies `'A'`?

**Exercise 2 — Range locks:** T1 in PostgreSQL `READ COMMITTED` runs `SELECT ... WHERE price BETWEEN 100 AND 200 FOR UPDATE`. No product priced at 150 exists yet. Can T2 insert a product priced at 150? Does adding an index on `price` automatically block that insert?

**Exercise 3 — DBMS differences:** T1 uses InnoDB `REPEATABLE READ`, running `SELECT ... WHERE event_id = 7 AND seat_no BETWEEN 100 AND 110 FOR UPDATE` on a suitable index. Why might T2 inserting seat 108 have to wait even though that seat did not exist when T1 read?

**Exercise 4 — Table level:** In PostgreSQL, is `ROW SHARE` a row lock or a table lock mode name? Which write operations typically conflict with `LOCK TABLE ... IN SHARE MODE`?

**Exercise 5 — Invariant:** 2 of 3 seats are registered. Two transactions both read `COUNT(*) = 2` and insert a new row under PostgreSQL `REPEATABLE READ`. Can it become 4/3 even though neither observes a phantom read? Name a solution.

**Exercise 6 — Deadlock:** T1 locks A before B; T2 locks B before A. Describe how to reduce deadlock risk and handle errors when one still occurs.

### Answer Hints

1. **Not necessarily**: a row lock on A does not block independent operations on B unless another conflict exists. T2 modifying A will wait or fail per timeout/policy.
2. **Can insert**: PostgreSQL row locks protect selected rows without locking future rows matching the predicate. An index on `price` does not change lock semantics on its own.
3. InnoDB can use **next-key/gap locks** on the scanned index range, guarding positions of non-existent keys and making inserts into the range wait. Verify against actual indexes, query plan, and isolation.
4. `ROW SHARE` is a **table-level lock mode name**. PostgreSQL's `SHARE MODE` conflicts with `ROW EXCLUSIVE`, which `INSERT`, `UPDATE`, and `DELETE` typically acquire.
5. **Yes, it can**: reading the same earlier snapshot and writing different rows is a multi-row invariant / *write skew* issue. Use a capacity row with `UPDATE ... WHERE reserved < capacity`, an equivalent design, or consider `SERIALIZABLE` with full-transaction retries.
6. Lock all resources in a **fixed order** and keep transactions short; when a deadlock occurs, roll back the aborted transaction and retry the whole transaction if safe to repeat.

## 11. Checklist for Java Applications

- [ ] Identify the **rows, predicates, or invariants** needing protection before picking locks.
- [ ] Know the exact **DBMS, isolation level, and lock modes** your SQL actually uses.
- [ ] Distinguish locking existing rows from blocking **new inserts into a value range**.
- [ ] Prefer constraints or conditional `UPDATE`s for invariants expressible directly in the DB.
- [ ] Control transaction duration, lock acquisition order, timeouts, and retry policies.
- [ ] Inspect actual ORM/JDBC SQL, indexes, and query plans if the DBMS locks by index range.
- [ ] Have observability for lock waits, deadlocks, and migration/DDL impact in production.
- [ ] Test with at least **two concurrent connections** under controlled operation ordering.

**Key takeaway:** **Row locks** coordinate actions on identified records; **range locks** in supporting DBMSs can guard index intervals; **higher-level locks** coordinate tables, metadata, or logical resources at the cost of broader contention. Exact mechanics depend on the DBMS and isolation level. In Java persistence, protecting correctness starts from **business invariants and transaction boundaries**, before deciding which lock is narrow enough for performance and strong enough for data safety.
