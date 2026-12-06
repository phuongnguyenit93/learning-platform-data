# Reproducing a Lost Update and Applying Conditional Updates

Two employees simultaneously place orders from a warehouse that has 10 units of a product. Employee A orders 3 units, and employee B orders 4 units. Both read `available_qty = 10`; A computes 7 remaining, and B computes 6 remaining. If both operations successively write **values computed from stale reads**, the inventory can end up at 6 instead of 3: A's change was **overwritten** by B. This is a **lost update caused by application-level read–modify–write**, often overlooked when every individual `SELECT` and `UPDATE` succeeds on its own.

This lesson belongs to the **Integrated Persistence Practice** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module covers durable persistence principles: data modeling, schemas, queries, indexes, transactions, isolation, concurrency control, and Java persistence boundaries, as well as handling connection errors, schema evolution, security, backups, and performance tuning. In this lesson, learners practice **reproducing a race condition, measuring the broken invariant, fixing it with conditional updates, and proving the fix under real contention**.

The commands are designed for **PostgreSQL and two independent `psql` sessions**, accompanied by Spring JDBC/JPA examples. Run them only on an **authorized test database or schema**, never resetting data in production. `READ COMMITTED` in PostgreSQL has specific semantics; never assume every DBMS or isolation level behaves identically.

## 1. Learning Objectives and Completion Criteria

After this lesson, learners should be able to:

1. **Reproduce** a lost update with two connections, recording the exact read/write/commit sequence and observing the wrong final value.
2. **Explain the root cause accurately:** both sides read the same version and use stale data to overwrite; a successful transaction/statement **does not** serialize Java read–modify–write logic.
3. **Fix with optimistic concurrency control:** check `version` in `WHERE`, inspect `rows affected`, detect stale reads, and retry the entire read–compute–write cycle according to policy.
4. **Fix with atomic conditional operations:** let PostgreSQL compute `available_qty = available_qty - :qty` and check `available_qty >= :qty` **in a single `UPDATE`**.
5. **Compare** against pessimistic locking (`SELECT ... FOR UPDATE`) and `SERIALIZABLE` isolation, knowing when each fits.
6. **Test contention and failures:** at minimum two concurrent tasks, out-of-stock handling, retries, duplicate writes, unknown commit outcomes, and failures when side effects lie outside the database.

### 1.1. Business Invariant to Verify

Suppose an inventory row corresponds to one SKU and **no restocking occurs** during the test:

\[
\text{available}_{\mathrm{final}} = \text{available}_{\mathrm{initial}} - \sum\text{qty of successfully accepted orders}
\]

And simultaneously:

\[
\text{available}_{\mathrm{final}}\ge 0
\]

If initial stock is 10 and two orders of 3 and 4 both genuinely succeed, **the right result is 3**. If both order 7, only **one** can be accepted, leaving **3**, while the other must be rejected or wait per contract. Checking `available_qty >= 0` **alone is not enough**: buggy logic could accept both orders of 7 while storing `available_qty = 3`, promising 14 units out of 10.

In real systems, the invariant must cover **order/reservation records** and request idempotency; fixing only the stock balance while still inserting two duplicate orders on client retry is not business-correct.

## 2. Preparing the Environment and Reproducible Data

Requirements: PostgreSQL capable of opening at least **two independent connections**, an account permitted to create tables in a test schema, and a tool like `psql`. Examples use SKU `BOOK-001` as a unique key, `INTEGER` `available_qty`, and `version` for optimistic locking.

Run **once** in a setup connection (not connection A or B holding lab transactions):

```sql
-- Create ONLY in a test database/schema, never in production.
CREATE TABLE IF NOT EXISTS practice_inventory (
    sku TEXT PRIMARY KEY,
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0),
    version BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0)
);

INSERT INTO practice_inventory (sku, available_qty, version)
VALUES ('BOOK-001', 10, 0)
ON CONFLICT (sku) DO UPDATE
SET available_qty = EXCLUDED.available_qty,
    version = EXCLUDED.version;

SELECT sku, available_qty, version
FROM practice_inventory WHERE sku = 'BOOK-001';
-- BOOK-001 | 10 | 0
```

In production, an `ON CONFLICT ... DO UPDATE` like this **can overwrite real data**. This is a **lab-only reset step** to be run only when no practice transactions remain open. Never share one connection between two `psql` users if you want to reproduce a real race.

### 2.1. Two Terminals, Two Transactions

Open Terminal A and Terminal B, each connected to the test database via an independent `psql` session. You can run `SELECT pg_backend_pid();` to verify the two sessions have distinct `pid`s:

```sql
SELECT pg_backend_pid(), current_setting('transaction_isolation');
-- Record each session's pid to distinguish A and B.
```

PostgreSQL's default is typically `READ COMMITTED`; this lesson sets the isolation level explicitly. **Never use a test framework's default transaction wrapping all operations** without checking, as it can alter commit timing and invalidate the scenario.

## 3. Reproducing the Bug with a Controlled A/B Schedule

Goal: both clients read stock 10 before either completes an update. Each client computes the new stock **in the application** from that read.

**Step A1 — Terminal A:**

```sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
SELECT available_qty, version
FROM practice_inventory WHERE sku = 'BOOK-001';
-- A sees qty=10, version=0; A wants to reserve 3, so computes new_qty=7.
-- Keep transaction A open; do not UPDATE yet.
```

**Step B1 — Terminal B (before A writes):**

```sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
SELECT available_qty, version
FROM practice_inventory WHERE sku = 'BOOK-001';
-- B also sees qty=10, version=0; B wants to reserve 4, so computes new_qty=6.
-- Keep transaction B open; do not UPDATE yet.
```

**Step A2 — Terminal A writes its computed value and commits:**

```sql
UPDATE practice_inventory
SET available_qty = 7
WHERE sku = 'BOOK-001';
-- UPDATE 1
COMMIT;
```

**Step B2 — Terminal B still uses its stale read of 10:**

```sql
UPDATE practice_inventory
SET available_qty = 6
WHERE sku = 'BOOK-001';
-- UPDATE 1
COMMIT;
```

**Verification step — Setup or new connection:**

```sql
SELECT sku, available_qty, version
FROM practice_inventory WHERE sku = 'BOOK-001';
-- Typical output: BOOK-001 | 6 | 0
-- Business-correct value should be 10 - 3 - 4 = 3.
```

`version` did not change because the two buggy `UPDATE` statements **neither checked nor incremented** the version column. This is a symptom of missing optimistic concurrency control. Never assume `version` protects data automatically just because the column exists in the schema.

### 3.1. Why Doesn't `READ COMMITTED` Prevent This Schedule?

In PostgreSQL `READ COMMITTED`, each statement obtains a snapshot at statement start. When A and B read, both see 10. After A commits, B executes `UPDATE ... SET available_qty = 6` with a **constant calculated from the stale snapshot**, so it overwrites A's result. PostgreSQL executes row updates with proper locking and version visibility; **the DB does not know 6 came from `10 - 4` in Java** and cannot deduce it should subtract from 7 instead.

The bug does not require A and B to execute `UPDATE` in the exact same microsecond. It only requires **two stale reads preceding the writes**, followed by writing precomputed values. If both updates hit the same row simultaneously, one waits for the other's row lock; waiting on a lock does not magically turn the constant `6` into `3`.

### 3.2. Results to Record in Your Lab Notes

| Time | A | B | Committed DB Value |
|---|---|---|---:|
| T0 | — | — | 10 |
| T1 | Reads 10, intends to deduct 3 | — | 10 |
| T2 | — | Reads 10, intends to deduct 4 | 10 |
| T3 | `UPDATE qty=7; COMMIT` | — | 7 |
| T4 | — | `UPDATE qty=6; COMMIT` | 6 |
| T5 | Both requests reported success | — | **6 (wrong; should be 3)** |

**Required output:** record `UPDATE` row counts, the final value, and why both transactions succeeded while breaking the business invariant. Explain it in terms of **reusing a stale read to overwrite**, never falsely concluding that PostgreSQL “lacks row locking.”

## 4. Distinguishing Similar-Looking `UPDATE`s with Different Semantics

| Statement | Which Value Is Used to Compute? | Under Contention |
|---|---|---|
| `UPDATE ... SET available_qty = 6 WHERE sku = ...` | Fixed value computed in Java from an earlier read | Can overwrite concurrent changes, **lost update** |
| `UPDATE ... SET available_qty = available_qty - 4 WHERE sku = ...` | PostgreSQL computes from the latest row value when updating | Avoids this example's read–modify–write overwrite, **yet can go negative** without conditions/constraints |
| `UPDATE ... SET available_qty = available_qty - 4 WHERE sku = ... AND available_qty >= 4` | Current value checked and decremented in one DB statement | Can guard **against overselling** under PostgreSQL `READ COMMITTED` |
| `UPDATE ... SET available_qty = 6, version = version+1 WHERE sku=... AND version=0` | Still precomputed, but guarded by a **version precondition** | Detects stale reads; the second write updates 0 rows |
| `SELECT ... FOR UPDATE` then compute and write in the **same transaction** | Reads row after acquiring the appropriate row lock | Serializes writers that obey locking on that row |

Do not equate `UPDATE ... SET column = column + 1` with `SELECT column; UPDATE SET column = old + 1`. Column-relative updates inside one SQL statement have different concurrency semantics from precomputing in Java. And `CHECK (available_qty >= 0)` blocks negative values—it **does not prove two reservations were both accounted for** in the buggy read–modify–write of section 3.

## 5. Fix One: Optimistic Locking with `version`

When business logic must read an entity, perform complex Java computations, and write back, use **compare-and-set (CAS)**: *update only if the current version still equals the version that was read*. If another writer changed the row, `UPDATE` must return **0 rows** and the caller handles the conflict.

### 5.1. Reset Data in the Setup Connection

Ensure terminals A and B have both run `COMMIT` or `ROLLBACK`, then run:

```sql
UPDATE practice_inventory
SET available_qty = 10, version = 0
WHERE sku = 'BOOK-001';
```

### 5.2. Both Sessions Read Version 0

**Terminal A:**

```sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
SELECT available_qty, version
FROM practice_inventory WHERE sku = 'BOOK-001';
-- A: 10, 0. Reserves 3; new_qty = 7, expected_version = 0.
```

**Terminal B:**

```sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
SELECT available_qty, version
FROM practice_inventory WHERE sku = 'BOOK-001';
-- B: 10, 0. Reserves 4; new_qty = 6, expected_version = 0.
```

**Terminal A updates conditionally and commits:**

```sql
UPDATE practice_inventory
SET available_qty = 7,
    version = version + 1
WHERE sku = 'BOOK-001'
  AND version = 0
  AND available_qty >= 3
RETURNING sku, available_qty, version;
-- A receives 1 row: BOOK-001 | 7 | 1.
COMMIT;
```

**Terminal B attempts to write from its stale read:**

```sql
UPDATE practice_inventory
SET available_qty = 6,
    version = version + 1
WHERE sku = 'BOOK-001'
  AND version = 0
  AND available_qty >= 4
RETURNING sku, available_qty, version;
-- B receives 0 rows because DB is now at version=1.
ROLLBACK; -- End the failed attempt transaction.
```

**Verify:**

```sql
SELECT sku, available_qty, version
FROM practice_inventory WHERE sku = 'BOOK-001';
-- BOOK-001 | 7 | 1 (only A succeeded).
```

Key point: **0 updated rows is not success**. With `UPDATE ... WHERE version = :expectedVersion`, 0 rows can mean **the row was deleted, does not exist, or the version changed**; when the SQL also includes business predicates like `available_qty >= :qty`, it can also mean **insufficient stock**. Return an error matching your contract or re-read state in a fresh transaction; never immediately assume every 0-row result is a deadlock or infrastructure failure.

### 5.3. B Re-Reads and Recomputes from the Fresh State

After `ROLLBACK`, in **Terminal B**, start a new transaction, read **qty 7, version 1**, and recompute `7 - 4 = 3`:

```sql
BEGIN;
SELECT available_qty, version
FROM practice_inventory WHERE sku = 'BOOK-001';
-- 7, 1

UPDATE practice_inventory
SET available_qty = 3,
    version = version + 1
WHERE sku = 'BOOK-001'
  AND version = 1
  AND available_qty >= 4
RETURNING sku, available_qty, version;
-- BOOK-001 | 3 | 2
COMMIT;
```

**Result:**

```sql
SELECT available_qty, version
FROM practice_inventory WHERE sku = 'BOOK-001';
-- 3 | 2
```

**Never retry by resending `SET available_qty = 6` with the new version**. That bypasses conflict detection while still relying on the stale value 10. Retries must repeat **re-read → re-evaluate business rules → recompute → conditional update**. Cap retry attempts, add appropriate backoff/jitter, and never hold an old transaction open while waiting.

### 5.4. Why Must `version` Be Incremented by Every Writer?

`version` detects conflicts only if every write path capable of modifying protected state **consistently increments `version`**. If a batch script runs:

```sql
-- Counter-example: changing stock WITHOUT incrementing version.
UPDATE practice_inventory
SET available_qty = 1
WHERE sku = 'BOOK-001';
```

Another writer that previously read `version=2` can still succeed with `WHERE version=2` and accidentally overwrite `1`. In real systems, audit **application instances, scripts, jobs, importers, ORM bulk updates, and triggers**. Enforce a unified API/SQL contract for all writers or protect via DB mechanisms where appropriate; merely adding a `version` column without governing all write paths is insufficient.

## 6. Fix Two: A Single Atomic Conditional `UPDATE`

For simple inventory deduction, it is often more direct to **let PostgreSQL check current stock and subtract the quantity in the same statement**:

```sql
UPDATE practice_inventory
SET available_qty = available_qty - 3,
    version = version + 1
WHERE sku = 'BOOK-001'
  AND available_qty >= 3
RETURNING sku, available_qty, version;
```

There is no need to read stock into Java first to compute the new value. PostgreSQL locks the row during the update; under concurrent `UPDATE`s on the same row in `READ COMMITTED`, the later statement waits for the earlier transaction and then **re-evaluates the `WHERE` clause against the newly committed row version** per PostgreSQL semantics. That is what enables `available_qty >= :qty` to protect the invariant.

### 6.1. Experiment: Reserving 3 and 4 from Stock 10

Reset in the setup connection:

```sql
UPDATE practice_inventory
SET available_qty = 10, version = 0
WHERE sku = 'BOOK-001';
```

**Terminal A:**

```sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

UPDATE practice_inventory
SET available_qty = available_qty - 3,
    version = version + 1
WHERE sku = 'BOOK-001' AND available_qty >= 3
RETURNING available_qty, version;
-- 7 | 1; keep transaction A open, do not COMMIT yet.
```

**Terminal B (run while A holds the row lock):**

```sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

UPDATE practice_inventory
SET available_qty = available_qty - 4,
    version = version + 1
WHERE sku = 'BOOK-001' AND available_qty >= 4
RETURNING available_qty, version;
-- B may BLOCK waiting on the row lock; do not assume an immediate result.
```

**Terminal A:**

```sql
COMMIT;
```

Once A commits, Terminal B proceeds, evaluates the predicate against the updated row, and returns `3 | 2`; **Terminal B** then runs `COMMIT`. Check from a third connection:

```sql
SELECT available_qty, version
FROM practice_inventory WHERE sku = 'BOOK-001';
-- 3 | 2
```

If A rolls back instead of committing, B computes from the row state prior to A's change and returns the matching result; this is right because A was never a successful reservation. **Even B's `UPDATE` succeeding is not final business success before `COMMIT`**.

### 6.2. Experiment: Preventing Overselling with Two Orders of 7

Reset `qty=10, version=0`. Each session runs the same statement:

```sql
UPDATE practice_inventory
SET available_qty = available_qty - 7,
    version = version + 1
WHERE sku = 'BOOK-001' AND available_qty >= 7
RETURNING available_qty, version;
```

In a schedule where both transactions complete sequentially without restocking, **exactly one update returns 1 row**, reducing stock to 3; the other returns **0 rows** because 3 no longer satisfies `>= 7`. If the first transaction rolls back, the second can still be accepted; hence conclusions must inspect **actually committed transactions**.

At the API layer, 0 rows may map to `OUT_OF_STOCK` or `NOT_FOUND` depending on whether the row exists; distinguish them via an appropriate read or document a combined error contract. Never return success simply because the SQL ran without throwing an exception.

### 6.3. Distinguishing Preconditions from Constraints

`CHECK (available_qty >= 0)` is the **final safeguard** at the database. Yet if you only run:

```sql
UPDATE practice_inventory
SET available_qty = available_qty - 7
WHERE sku = 'BOOK-001';
```

The second call fails with a `CHECK` violation and rolls back the statement/transaction, rather than returning **0 rows** as an expected insufficient-stock branch. Using `WHERE available_qty >= :qty` **expresses the precondition explicitly** and classifies outcomes cleanly; still keep `CHECK` to guard against code bugs or rogue write paths.

## 7. Fix Three: Pessimistic Locking with `SELECT ... FOR UPDATE`

When a business rule must read multiple attributes and decide a complex change, lock the row before reading:

```sql
BEGIN;

SELECT available_qty, version
FROM practice_inventory
WHERE sku = 'BOOK-001'
FOR UPDATE;
-- Read values after acquiring the appropriate row lock.

-- Application checks available_qty >= requested_qty,
-- then executes UPDATE inside the same transaction.

COMMIT;
```

When A holds the lock via `SELECT ... FOR UPDATE` before committing, B running `SELECT ... FOR UPDATE` on the same row **blocks**. After A commits, B reads the updated version under `READ COMMITTED` and computes against the new stock. To remain safe, **hold the lock until the write transaction ends**; `SELECT FOR UPDATE` in one transaction followed by `UPDATE` in another does not protect the gap.

### 7.1. When to Use Pessimistic Locking?

| Criterion | CAS with `version` | Atomic Conditional `UPDATE` | `SELECT FOR UPDATE` |
|---|---|---|---|
| Business logic | Compute in Java, check version at write time | Great for math/conditions expressible in one SQL statement | Useful when reading multiple fields before deciding inside a transaction |
| Under contention | Some writers hit conflicts and retry | Writers wait briefly on lock then re-evaluate condition | Writers wait starting from `SELECT FOR UPDATE` |
| Lock duration | Usually during write/commit phase | Usually short if statement and transaction are short | Can be longer if multi-step processing happens inside |
| Prevents lost updates | Yes, when all writers increment version properly | Yes, for invariants expressed directly in SQL | Yes, if all writers follow the locking protocol |
| Risks | Heavy retries; external writers skipping version | Incomplete SQL predicates; complex multi-row rules | Deadlocks, timeouts, holding locks across HTTP, lower throughput |

Never call slow HTTP services, wait for user input, or perform multi-second work **while holding DB locks**. For multiple rows, lock in a consistent order to reduce deadlocks; still enforce timeouts and bounded retries. `FOR UPDATE SKIP LOCKED` works well for certain job queues, yet it is **not a default substitute** for inventory checks: skipping locked rows can make an in-stock SKU appear absent.

## 8. Isolation Levels Do Not Replace Defining Invariants

PostgreSQL offers multiple isolation levels and concurrency behaviors. Under `READ COMMITTED`, two separate `SELECT`s can see different snapshots; read–modify–write computed in Java and written back as constants (section 3) easily loses updates. Under PostgreSQL `REPEATABLE READ`/`SERIALIZABLE`, conflicting updates after reading an older snapshot can raise `serialization_failure` (`40001`) instead of silently overwriting.

Yet raising isolation **is not a substitute for proper design**:

- `SERIALIZABLE` transactions must **retry the entire transaction** upon `40001`, not merely retry the `UPDATE` with data from the stale snapshot.
- You cannot simply raise isolation and drop `available_qty >= :qty` checks if other write paths exist or invariants span multiple tables.
- For deducting a single SKU, an atomic conditional `UPDATE` is usually simpler and avoids unnecessary retries.
- Local database transaction isolation does not ensure atomicity with brokers, HTTP services, or other databases.
- External events emitted before transaction commit **are not rolled back by the DB**; use an outbox/idempotency and proper business state machines.

On `40P01` (deadlock) or `40001` (serialization failure), inspect exact `SQLSTATE` and data paths, limit retries, and apply jittered backoff; never retry infinitely while overloaded. `23505` (unique violation) might signal an idempotent replay or a different business error; never classify every exception as transient.

## 9. Java/Spring JDBC: Implementing Conditional Updates

When the operation only reserves quantity for one SKU, `JdbcTemplate.update(...)` with an atomic SQL statement is easier to verify than reading stock and computing in Java. The service example below **makes no HTTP calls, never reads from replicas**, and bases its return value strictly on the updated row count:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class StockReservationService {
    private final JdbcTemplate jdbc;

    public StockReservationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean tryReserve(String sku, int requestedQty) {
        if (sku == null || sku.isBlank() || requestedQty <= 0) {
            throw new IllegalArgumentException("Invalid SKU or quantity");
        }

        int updated = jdbc.update("""
                UPDATE practice_inventory
                   SET available_qty = available_qty - ?,
                       version = version + 1
                 WHERE sku = ? AND available_qty >= ?
                """, requestedQty, sku, requestedQty);

        if (updated == 0) {
            return false; // SKU missing or insufficient stock at UPDATE time.
        }
        if (updated != 1) {
            throw new IllegalStateException("Expected exactly one inventory row");
        }
        return true;
    }
}
```

**Conditions required for this code to be safe:**

- `sku` has a **unique/primary key**. Otherwise one `UPDATE` could affect multiple rows and `updated != 1` would not be anomalous.
- `@Transactional` is invoked through the **Spring proxy**, and `JdbcTemplate` uses the datasource governed by that transaction manager. For a single SQL statement, statement atomicity already covers the row update; a transaction becomes essential once you also insert reservations/orders in the same DB.
- If `tryReserve` is invoked through the proxy without joining an existing **outer transaction**, the caller receives `true` only after the transaction interceptor commits. If an outer transaction exists, returning `true` from the inner method is **not** final commit; callers must not emit durable confirmations based solely on it.
- `false` **does not distinguish** a missing SKU from insufficient stock. If the API contract must distinguish them, perform an appropriate read and account for races in reporting; avoid relying on an unlocked `SELECT` before `UPDATE` as the primary guard.
- SQL success alone does not guarantee durability across region loss, failover, or external side effects; apply proper commit/replication policies and reconciliation.

### 9.1. What If You Must Deduct Stock and Record a Reservation?

**Both stock deduction and reservation insertion must belong in one local transaction** when the business requires both to succeed together. Never write:

```text
UPDATE inventory and commit
process crash
INSERT reservation never executed
```

That design leaves stock reduced with no record explaining which order holds the units. A same-transaction protocol looks like:

```sql
BEGIN;

UPDATE practice_inventory
SET available_qty = available_qty - 4,
    version = version + 1
WHERE sku = 'BOOK-001' AND available_qty >= 4
RETURNING sku, available_qty;

-- Only when UPDATE returns exactly 1 row, INSERT the reservation/order.
-- If UPDATE returns 0, roll back or finish the valid rejection branch.
-- If INSERT reservation fails, roll back the whole transaction to restore stock.

COMMIT;
```

This is an **orchestration outline**, not a complete standalone script since no reservation table schema is shown here. Check the `UPDATE` row count in the **application** before deciding to run `INSERT`. You can write an outbox event **in the same transaction** for a dispatcher to notify later; never send emails or broker messages before commit solely because `UPDATE` returned one row.

## 10. Java/JPA: `@Version` Prevents Stale-Entity Updates

JPA supports optimistic locking via `@Version`. With the `practice_inventory` table created earlier, an entity maps as:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "practice_inventory")
public class InventoryItem {
    @Id
    private String sku;

    @Column(name = "available_qty", nullable = false)
    private int availableQty;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected InventoryItem() {} // JPA

    public void reserve(int requestedQty) {
        if (requestedQty <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (availableQty < requestedQty) {
            throw new IllegalStateException("Out of stock");
        }
        availableQty -= requestedQty;
    }
}
```

And an application service using the persistence context inside a transaction:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class JpaInventoryService {
    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void reserveOnce(String sku, int quantity) {
        InventoryItem item = em.find(InventoryItem.class, sku);
        if (item == null) {
            throw new IllegalArgumentException("SKU not found");
        }
        item.reserve(quantity);
        // Provider executes UPDATE with version check on flush/commit.
        // Do not call em.flush() thinking it commits the transaction.
    }
}
```

With Hibernate and providers compliant with optimistic locking, the generated SQL update includes **the read `version` in its predicate** and increments `version`; if another writer modified the row/version, the update affects 0 rows and the provider throws an optimistic locking exception (at flush or commit). Exception types include JPA's `OptimisticLockException` or Spring's translated `ObjectOptimisticLockingFailureException`.

### 10.1. Handling Optimistic Conflicts Outside the Failed Transaction

Reading, computing, and writing must **rerun inside a new transaction**—never reuse the same `EntityManager` and stale entities after an optimistic locking failure. An orchestrator outside the transaction proxy can attempt up to N retries per policy:

```text
reserveWithRetry(sku, qty, operationId):
  repeat up to N attempts:
    call transactional bean reserveOnce(...) in a fresh transaction
    if commit succeeds: return SUCCESS
    if optimistic conflict: brief jittered backoff, re-read on next attempt
    if OUT_OF_STOCK: return business outcome, do not blindly retry
    if commit outcome unknown: stop retrying and reconcile operationId
  retry budget exhausted: return contention/deadline error per contract
```

Placing `@Transactional` on a method and calling `this.reserveOnce()` **does not apply the transaction proxy** under self-invocation. Separate the orchestrator and transactional bean or use a transaction manager directly, ensuring no outer transaction wraps retries inside a single failed transaction.

### 10.2. Watch Out for Bulk/Native Updates Bypassing `@Version`

A JPQL bulk update or native SQL query may **not automatically check or increment `@Version`** via the entity manager. If another path updates `practice_inventory.available_qty` without incrementing `version`, JPA writers may miss concurrent modifications. All writers must obey the same versioning contract and transaction boundaries. When mixing managed JPA entities with direct native `UPDATE`s, account for stale persistence contexts: reload, clear, or refresh explicitly instead of assuming managed objects immediately reflect DB changes.

### 10.3. `saveAndFlush()` Is Not `COMMIT`

An optimistic conflict may surface during provider flush, yet a transaction **can still fail at commit** due to deferred constraints, I/O errors, or rollback-only flags. Spring `@Transactional` usually commits **after the service method body returns**; timers or `try/catch` blocks inside the method body miss commit-time exceptions thrown by the interceptor. When an API guarantees confirmed persistence, observe outcomes **outside the owned transaction boundary**.

## 11. From Concurrency-Safe to Retry-Safe: Idempotency Keys

A conditional `UPDATE` prevents two writers from deducting stock based on stale data; it **does not prevent the same request from being applied twice**. Suppose a client sends `reserve 3`, the DB commits, and the response is lost on the network. If the client retries with a new operation ID, another `UPDATE qty = qty - 3 WHERE qty >= 3` succeeds and deducts 3 more. Correct at the statement level, yet **wrong at the business level**.

Therefore, generate a **stable operation ID** per ordering intent and persist the business outcome in the same local transaction. Example reservation table:

```sql
CREATE TABLE practice_reservations (
    operation_id UUID PRIMARY KEY,
    sku TEXT NOT NULL REFERENCES practice_inventory(sku),
    reserved_qty INTEGER NOT NULL CHECK (reserved_qty > 0),
    request_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

A simple same-transaction protocol on the primary:

```text
Receive (operationId, sku, qty, requestHash):
  BEGIN;
  INSERT practice_reservations(...) ON CONFLICT (operation_id) DO NOTHING;
  if INSERT returned 0 rows:
    read committed reservation for operationId
    if payload/hash differs: reject reusing ID for a different request
    if matches: return stored result, DO NOT deduct stock again
  if INSERT returned 1 row:
    UPDATE practice_inventory
      SET available_qty=available_qty-qty, version=version+1
      WHERE sku=? AND available_qty>=qty
    if UPDATE returned 0: ROLLBACK inserted reservation too; return OUT_OF_STOCK
    if UPDATE returned 1: COMMIT; return RESERVED
```

`INSERT ... ON CONFLICT` deduplicates via a unique key; when two transactions race on the same operation ID, PostgreSQL waits on the other transaction's outcome to resolve conflict. **Never treat an inserted `reservation` row as succeeded before the inventory update and transaction commit succeed.** If business rejections must also replay consistently on retries, store an explicit `REJECTED` state in a dedicated contract-compliant transaction rather than rolling back and forgetting the outcome; the minimal model above protects accepted reservations.

Production designs also need policies for timeouts/disconnects right at `COMMIT`, versioned payload hashes, event deduplication, auditing, and retry limits. Never put raw personal request data in metric labels or logs just to debug idempotency.

## 12. Controlled Concurrency Testing with Two Java Connections

The two-terminal exercise in section 3 demonstrates the bug, while integration tests need repeatable concurrency with two threads **both reading the same value before either writes**. Using `CyclicBarrier` synchronizes execution schedules rather than relying on arbitrary `Thread.sleep` calls. The examples below require a **`DataSource` pointing to a test database**, a pool with at least 2 connections, PostgreSQL, and the `practice_inventory` table prepared.

### 12.1. Running Two Buggy Writers with a Post-Read Barrier

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.TimeUnit;
import javax.sql.DataSource;

public final class LostUpdateProbe {
    private LostUpdateProbe() {}

    static void unsafeReserve(DataSource ds, int amount, CyclicBarrier bothRead)
            throws Exception {
        try (Connection c = ds.getConnection()) {
            c.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
            c.setAutoCommit(false);
            try {
                int seen;
                try (PreparedStatement s = c.prepareStatement("""
                        SELECT available_qty
                        FROM practice_inventory WHERE sku = ?
                        """)) {
                    s.setString(1, "BOOK-001");
                    try (ResultSet r = s.executeQuery()) {
                        if (!r.next()) throw new IllegalStateException("Missing SKU");
                        seen = r.getInt(1);
                    }
                }

                // Both threads finished reading before either runs UPDATE.
                bothRead.await(10, TimeUnit.SECONDS);

                if (seen < amount) throw new IllegalStateException("Out of stock");
                int desired = seen - amount; // Value computed from stale read.
                try (PreparedStatement s = c.prepareStatement("""
                        UPDATE practice_inventory
                        SET available_qty = ?
                        WHERE sku = ?
                        """)) {
                    s.setInt(1, desired);
                    s.setString(2, "BOOK-001");
                    if (s.executeUpdate() != 1) {
                        throw new IllegalStateException("Missing row");
                    }
                }
                c.commit();
            } catch (Exception e) {
                try { c.rollback(); }
                catch (SQLException rollbackError) { e.addSuppressed(rollbackError); }
                throw e;
            }
        }
    }
}
```

Two threads pass `amount=3` and `amount=4` sharing **one** `CyclicBarrier(2)`. Both read 10 before executing `UPDATE`; the final result will be **6 or 7** depending on which commits last, **never 3** even though both succeeded. This test proves the buggy read–modify–write under contention—never use this pattern in production.

### 12.2. Replacing with a Safe Writer That Does Not Use Pre-Read Values

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.TimeUnit;
import javax.sql.DataSource;

public final class ConditionalUpdateProbe {
    private ConditionalUpdateProbe() {}

    static int reserve(DataSource ds, int amount, CyclicBarrier sameStart)
            throws Exception {
        try (Connection c = ds.getConnection()) {
            c.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
            c.setAutoCommit(false);
            try {
                sameStart.await(10, TimeUnit.SECONDS);
                int changed;
                try (PreparedStatement s = c.prepareStatement("""
                        UPDATE practice_inventory
                           SET available_qty = available_qty - ?,
                               version = version + 1
                         WHERE sku = ? AND available_qty >= ?
                        """)) {
                    s.setInt(1, amount);
                    s.setString(2, "BOOK-001");
                    s.setInt(3, amount);
                    changed = s.executeUpdate();
                }
                c.commit();
                return changed;
            } catch (Exception e) {
                try { c.rollback(); }
                catch (SQLException rollbackError) { e.addSuppressed(rollbackError); }
                throw e;
            }
        }
    }
}
```

`CyclicBarrier` here only aligns the two requests closely in time; **correctness comes from the conditional SQL**, not the barrier. Test both `amount=(3, 4)` and `(7, 7)`. With `ExecutorService`, coordination code can look like:

```java
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import javax.sql.DataSource;

// Method invoked by an integration test after resetting qty=10, version=0.
static void verifyTwoSevenRequests(DataSource ds) throws Exception {
    ExecutorService pool = Executors.newFixedThreadPool(2);
    CyclicBarrier start = new CyclicBarrier(2);
    try {
        Future<Integer> a = pool.submit(() -> ConditionalUpdateProbe.reserve(ds, 7, start));
        Future<Integer> b = pool.submit(() -> ConditionalUpdateProbe.reserve(ds, 7, start));
        int changed = a.get(20, java.util.concurrent.TimeUnit.SECONDS)
                    + b.get(20, java.util.concurrent.TimeUnit.SECONDS);
        if (changed != 1) throw new AssertionError("Expected exactly one reservation");
        // Use an independent connection to read back qty=3 and version=1.
    } finally {
        pool.shutdownNow();
    }
}
```

This coordination snippet illustrates a **method inside a test class** with `DataSource` injected. To make it a complete integration test, add a setup helper in its own test transaction, read stock back via an independent connection, and assert results; never wrap the entire test method in `@Transactional` if it masks the actual commit boundaries of the two workers. `Future.get()` waits for both tasks; enforce an overall test deadline so failures or undersized pools never hang forever.

### 12.3. What a `sleep`-Based Test Can Miss

- If the OS scheduler runs thread A to completion before B runs `SELECT`, the lost update **does not occur** even though the code is broken; passing a single non-synchronized run is weak evidence.
- Asserting only `available_qty >= 0` lets two orders of 7 both report success while stock ends at 3. Assert **accepted request count and final stock**.
- Wrapping tasks in one large test `@Transactional` that rolls back at test end can hide commit errors or distort readbacks.
- If both threads share one `Connection` or a pool of size 1, the test accidentally serializes operations.
- If the DB runs `SERIALIZABLE` instead of `READ COMMITTED`, a worker may hit `40001` and behave differently; always document the actual isolation level tested.

## 13. Handling Rollbacks, Unknown Commits, and External Side Effects

**Distinguish three outcome levels:**

1. **SQL update returns 0 rows:** the precondition was false at update time; no reservation succeeded from that statement.
2. **SQL update returns 1 row, then the transaction rolls back:** final stock was not deducted by that transaction; the caller must not report order success.
3. **Connection lost during `COMMIT`:** the caller **does not know** whether the DB committed; never assume an exception guarantees rollback.

In the third case, an idempotent transaction tied to `operation_id` and a reservation record serves as the **authoritative source for reconciliation**. For instance, if the primary database is reachable and lookup shows the operation ID exists with matching payload, return the stored result; if failover is in progress or a replica lags, never conclude failure from an untrusted `SELECT`.

### 13.1. Never Call HTTP or Emit Messages Before Commit Based on `UPDATE` Row Count

Counter-example:

```text
BEGIN
UPDATE inventory ... WHERE qty>=requested  -> returns 1 row
Publish OrderReserved event to broker      -> succeeds
INSERT order/reservation                   -> unique/FK failure
ROLLBACK database

Broker reported reserved, yet the database never committed the reservation.
```

Publishing to a broker post-commit via an in-memory callback introduces another **crash window**: the DB commits successfully, then the process dies before publishing. For critical events, use a **transactional outbox**: write inventory, reservation, and outbox row in one transaction; a worker dispatcher later emits the event with a stable `event_id`, while consumers deduplicate because delivery is at-least-once. An outbox makes **event intent atomic with DB state**—it does not make HTTP or brokers part of a local SQL transaction.

### 13.2. Retries Must Know Error Classes and Boundaries

| Outcome | Should You Retry? | Conditions |
|---|---|---|
| Optimistic version mismatch | Possibly | Re-read/recompute in a fresh transaction; cap attempts |
| `40001` serialization failure | Usually yes | Retry the **entire transaction**; keep side effects idempotent |
| `40P01` deadlock | Usually yes | Retry with backoff; investigate lock order/hotspots |
| Insufficient stock (`UPDATE` returned 0) | Do not auto-retry infinitely | Depends on restock policy; return business rejection |
| `23505` unique violation | Do not retry blindly | May be duplicate `operation_id` or another data error; inspect payload |
| Connection loss before/around commit | Cannot assume safe blindly | Reconcile via operation ID before re-executing |

A bad retry loop causes **retry amplification**: many clients contend on one SKU, fail, and retry endlessly until pools and DB saturate. Set max attempts, deadlines, jitter, and a `retry_exhausted` metric; under extreme contention, apply admission control or redesign away the hotspot.

## 14. Reconciling and Observing Correctness Under Load

Without a reservation ledger, the experiment in section 3 only observes **final stock**, while tracking accepted requests in the client/test. With `practice_reservations` and a controlled **initial stock = 10**, you can cross-check total reserved quantity against remaining stock:

```sql
SELECT i.sku,
       i.available_qty,
       COALESCE(SUM(r.reserved_qty), 0) AS reserved_total,
       10 - COALESCE(SUM(r.reserved_qty), 0) AS expected_qty
FROM practice_inventory AS i
LEFT JOIN practice_reservations AS r ON r.sku = i.sku
WHERE i.sku = 'BOOK-001'
GROUP BY i.sku, i.available_qty;
```

Use this formula only when the lab has **no restocking, cancellations, returns, or leftover reservations from earlier runs**. Before each run, perform a controlled reset of **both inventory and the test reservations table** after all other connections close their transactions. Production systems need a full inventory movement ledger (`+ restock`, `- reserve`, `+ return`, `- ship`, ...), never a hardcoded constant `10`.

### 14.1. Metrics Tied to Business Outcomes and Contention Points

| Metric | Meaning | Anomaly Signal |
|---|---|---|
| `reservation_attempts_total` | Requests/attempts entering the service per definition | Far exceeds business operations due to retries |
| `reservation_success_total` | Reservations committed and confirmed per contract | Success counter diverges from SQL updates |
| `reservation_rejected_total{reason="out_of_stock"}` | Valid business rejections | Spikes when hot SKU sells out, not necessarily a DB outage |
| `reservation_conflict_total{strategy="version"}` | Updates affecting 0 rows due to confirmed version mismatch | Sudden spike signals hotspot/retry pressure |
| `reservation_retry_total` / `retry_exhausted` | Retry rate and exhausted budgets | Retry storm degrading pool/DB |
| `db_pool_pending` / acquire latency | Waiting for connections | Pool choked by long lock-holding transactions |
| DB lock waits / deadlocks | Transaction contention on rows | Hot row, lock ordering, or long transactions |
| `commit_unknown_pending` | Commits sent whose outcomes remain unknown | Needs reconciliation, never blind re-execution |
| `outbox_backlog_age` | Delay emitting post-commit events | DB state right, downstream lagging |

Never put millions of `sku`s, `operation_id`s, `customer_id`s, or raw SQL parameters in **metric labels**, as doing so causes cardinality explosion and leaks data. When investigating a specific order, put protected correlation IDs in logs/traces instead of per-ID metric series.

### 14.2. PostgreSQL Shows Writers Waiting on Locks

While Terminal A holds its open transaction and Terminal B blocks on `UPDATE`, run from a monitoring connection (with suitable privileges):

```sql
SELECT pid,
       application_name,
       state,
       wait_event_type,
       wait_event,
       now() - xact_start AS transaction_age
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
```

If `wait_event_type = 'Lock'`, a session is waiting on a lock at snapshot time. Combine this with lock owners, statement/transaction durations, and error rates; **a single snapshot** is not a full historical profile. Never kill sessions or enlarge the connection pool just because you see locks: proper atomic updates **naturally serialize on the updated row**; the operational issue is locks held beyond budget and resulting tail latency.

### 14.3. Performance Testing Must Never Break Correctness

On a hot SKU, CAS, row locks, and atomic `UPDATE`s all cap throughput when many writers contend on **the exact same row**. When benchmarking capacity, document client count, hot-SKU ratio, requested quantities, timeouts, p95/p99, and aborted/retried transactions. Never declare one approach faster based on throughput if it **under-deducts stock** or returns success prior to commit.

Under high load, never disable locking, drop `WHERE available_qty >= qty`, relax commit durability, or enable infinite retries to chase higher QPS. That trades data correctness for a benchmark number that no longer satisfies business requirements.

## 15. Expected Outcomes Table and Common Design Mistakes

This is the **acceptance table** assuming clean state resets between cases. `version` increments once per **successful update** in versioned examples; the initial buggy scenario deliberately omits `version` increments.

| Approach | Order Schedule | Expected State After Committed Transactions | PASS/FAIL |
|---|---|---|---|
| Buggy read–modify–write, `SET qty = old - amount` | A=3, B=4, both read 10 | Final stock 6 or 7; both calls return success | **FAIL**, lost update |
| CAS `WHERE version=0`, without retry | A=3, B=4 both read version 0 | A succeeds: 7/version 1; B affects 0 rows | PASS on conflict detection, **B incomplete** |
| CAS, B re-reads and retries in fresh transaction | A=3, B=4 | Final 3/version 2, both achieve valid outcomes | **PASS** |
| Atomic conditional `UPDATE` | A=3, B=4 | Both update 1 row; final 3/version 2 | **PASS** |
| Atomic conditional `UPDATE` | A=7, B=7 | One updates 1 row, one updates 0 rows; final 3/version 1 | **PASS** |
| `SELECT FOR UPDATE` in proper transaction | A=3, B=4 | Both writers serialized, final 3 | **PASS**, if computation runs after lock |
| JPA `@Version`, both read stale entity | A=3, B=4 | One hits optimistic failure; after proper retry, final 3 | **PASS** when caller retries/reconciles properly |
| Retry same committed `operation_id` | Two requests for same reservation of 3 | Only one reservation, final stock 7 | **PASS** when idempotency genuinely works |

### 15.1. Misconceptions to Catch in Code Reviews

- **“Two SQL statements inside `@Transactional` cannot lose updates.”** False: transactions ensure atomicity, yet a value computed from a stale read can still be overwritten under the default isolation level.
- **“Having `CHECK (stock >= 0)` stops overselling.”** False if two reservations are both accepted while only one deduction is reflected in the final stock balance.
- **“`SELECT` followed by `UPDATE` in one transaction is atomic.”** They are two separate statements inside a transaction, **not automatically an atomic read–check–write** under `READ COMMITTED`.
- **“Having a `version` column means JPA/JDBC automatically blocks lost updates.”** False if `WHERE` omits `version` or another write path fails to increment it.
- **“Just retry the `UPDATE` with the new `version`.”** False if the new quantity was computed from the stale read; you must re-read and re-evaluate business rules from scratch.
- **“Updating 0 rows without throwing an exception means success.”** False: affected row count is part of a conditional SQL contract.
- **“`UPDATE stock = stock - qty` is always business-safe.”** Insufficient without sufficient-stock conditions, ledger/order atomicity, and idempotency.
- **“All optimistic errors should retry infinitely.”** False: bounded retries, deadlines, cancellation, and business fallbacks are mandatory.
- **“`saveAndFlush()` means committed.”** False: JPA flush sends SQL within the transaction, which can still fail at commit.
- **“An exception at commit means the DB definitely didn't write.”** False: losing the response during commit yields an unknown outcome.
- **“Wrapping HTTP/email inside a DB transaction makes them commit together.”** False: a local transaction cannot roll back external side effects.
- **“A concurrency test passing once is proof enough.”** False if it failed to synchronize reads to trigger the race or only asserted non-negative stock.

## 16. Full Practice Workflow and Acceptance Checklist

### 16.1. Recommended Practice Sequence

1. **Setup:** create `practice_inventory` on a test database; open two independent `psql` sessions and note `pg_backend_pid()` and isolation level.
2. **Trigger bug:** reset to 10/version 0, have A and B both `SELECT` before either updates; A writes 7, B writes 6. Record final stock and explain why **one deduction was lost**.
3. **Test CAS:** reset, A/B both read version 0, A updates to version 1, B gets 0 rows; B starts a new transaction, reads 7/version 1, and updates to 3/version 2.
4. **Test atomic `UPDATE`:** reset, A deducts 3 holding the lock, B deducts 4 and blocks, A commits; B proceeds and commits. Verify final 3/version 2.
5. **Test out-of-stock:** reset, run two requests deducting 7; verify **only one** succeeds and final stock is 3/version 1.
6. **Test JPA/JDBC:** implement `@Version` or `JdbcTemplate.update` properly, verify `@Transactional` boundaries apply, and handle row counts/optimistic exceptions.
7. **Test automated concurrency:** use two connections and a barrier in an integration test; never use mocked repositories to claim row-lock race coverage.
8. **Test idempotency:** add `operation_id`; replay the same request after commit and verify it returns the stored outcome without deducting twice.
9. **Test rollback and unknown outcome:** intentionally fail a transaction after `UPDATE` and verify stock reverts; on lost commit connections, reconcile against the authoritative source instead of retrying blindly.
10. **Measure operations:** observe row-lock waits, optimistic conflicts, retry counts, pool acquisition, and p95/p99; report throughput alongside **correct reservation counts**.

### 16.2. Checklist Before Applying to Real Production Workflows

1. **Are invariants expressed as verifiable conditions?** Not just `stock >= 0`, but reconciling stock against all committed reservations/ledgers?
2. **Where do read–modify–write patterns exist?** Does any Java code call `setStock(oldStock - qty)` without versioning, locking, or atomic SQL?
3. **Do conditional updates check current state accurately?** Are `WHERE available_qty >= :qty` or `WHERE version = :expected` predicates paired with row-count verification?
4. **Do all writers obey the same protocol?** Do APIs, jobs, bulk JPQL, native SQL, migrations, and batch scripts share the same version-increment rules?
5. **Do reservation/order rows commit together with stock changes?** If one fails, do both roll back together?
6. **Are client retries deduplicated?** Do operation IDs, unique keys, request hashes, and stored outcomes exist at the authoritative source?
7. **Do optimistic/serialization errors retry in a fresh transaction?** Are jittered backoff, deadlines, max attempts, and non-retryable business rejections enforced?
8. **Are unknown `COMMIT` outcomes handled?** Never inferring rollback solely from connection errors or replica lag?
9. **Were two real connections tested?** With barriers, final row readbacks, accepted counts, rollbacks/commits, and out-of-stock cases?
10. **Are resources bounded under high contention?** No holding row locks across HTTP calls, no blindly enlarging pools or infinite retries?
11. **Does telemetry avoid leaking sensitive data?** Tracking conflicts, retries, errors, lock waits, and idempotency without per-ID metric labels?
12. **Did you pick the right mechanism for the job?** Atomic SQL updates for simple deductions; version checks for read–modify–write; row locks or higher isolation for more complex workflows?

**Conclusion:** Lost updates rarely happen because the database ignored transactions; they happen because **an application reads state, computes on stale data, and overwrites with a fixed value**. Under PostgreSQL `READ COMMITTED`, two transactions can both commit cleanly while breaking the business invariant. To fix it, **embed the current-state condition directly into the `UPDATE`** or enforce `version` checks and retry the entire read–compute–write cycle on conflict; where needed, use properly scoped row locks inside transactions. Verify with two real connections, order/ledger atomicity, and idempotency—because **correctness under contention** is the true standard of reliable persistence.
