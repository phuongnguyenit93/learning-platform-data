# Setting Isolation Levels and Read-Only Mode

An SQL transaction may read and modify many rows while other transactions are running concurrently. When two users inspect balances, inventory, or revenue at the same time, the results they observe depend on the transaction's **isolation level**. Additionally, when running reports or audits, we often want the transaction to be **read-only** to avoid accidentally modifying data.

These two choices answer **two distinct questions**:

- **Isolation level:** Which changes from other transactions is this transaction allowed to observe? Which concurrent operations can affect consistency?
- **Read-only mode:** Is this transaction permitted to perform data-modification operations?

A transaction can be both `REPEATABLE READ` and `READ ONLY`, or `SERIALIZABLE` yet `READ WRITE`. **Read-only does not automatically imply high isolation**, and **high isolation does not automatically make a transaction read-only**.

This lesson belongs to the **SQL Transactions** chapter of Database SQL. Hands-on examples use **PostgreSQL**; differences with MySQL/InnoDB, SQL Server, Oracle, and SQLite are explained separately. To observe concurrency phenomena, you need **two genuinely separate connection sessions** to the same test database.

## 1. Reviewing Transactions and ACID Properties

A transaction is commonly described by four **ACID** properties:

| Property | Meaning |
| --- | --- |
| **Atomicity** | A transaction's changes succeed together or are undone together |
| **Consistency** | Valid transactions preserve the data constraints actually defined and enforced by the system |
| **Isolation** | Concurrent transactions observe and interact according to the chosen isolation level |
| **Durability** | Committed changes persist according to DBMS guarantees and configuration |

Here, **Isolation** is the focus. A database can accept many concurrent transactions to utilize resources efficiently, yet each transaction does not necessarily see the exact same view of data.

A simple PostgreSQL lifecycle:

```sql
BEGIN;

SELECT account_id, balance
FROM accounts
WHERE account_id = 10;

UPDATE accounts
SET balance = balance - 50
WHERE account_id = 10;

COMMIT;
```

`BEGIN` starts the transaction; `COMMIT` confirms changes. To cancel, use `ROLLBACK`.

The snippet above is merely structural; the hands-on section creates dedicated tables. In real transfer logic, you must check sufficient balance, update conditions, and other constraints—not just deduct and commit.

### 1.1. A Transaction Does Not Mean Every SELECT Sees One Snapshot

Someone might assume:

> I ran `BEGIN`, so every `SELECT` in this transaction must return results from the exact same point in time.

That is **not true at every isolation level**. In PostgreSQL, under `READ COMMITTED`, each ordinary read statement can acquire a fresh snapshot. Two `SELECT`s inside the same transaction can observe two different committed states.

By contrast, `REPEATABLE READ` in PostgreSQL uses a consistent snapshot for ordinary reads across the transaction, established when the transaction executes its first query or data-modifying statement—not necessarily right at `BEGIN`.

### 1.2. MVCC Is an Implementation Mechanism, Not an Isolation Level Name

PostgreSQL uses *multi-version concurrency control* (**MVCC**): multiple row versions can coexist so a transaction reads an appropriate snapshot without necessarily blocking all writers.

```text
Timeline:
T0: stock = 10 committed
T1: Session A reads stock
T2: Session B updates stock = 7 and COMMITs
T3: Session A reads stock again
```

At T3, whether A sees 10 or 7 depends on its isolation level and when its snapshot was taken. MVCC is the **implementation mechanism**, whereas `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` are the **observability and concurrency-safety contracts** exposed to applications.

## 2. Anomalies to Understand Before Choosing an Isolation Level

### 2.1. Dirty Read — Reading Uncommitted Data

Suppose B updates inventory from 10 to 7 without **committing**. A reads 7; B later rolls back, so 7 never became a confirmed state.

```text
Session B                   Session A
-------------------------   ------------------------
BEGIN
UPDATE stock = 7
                            SELECT stock → 7 (if dirty reads were allowed)
ROLLBACK
                            A already trusted discarded data
```

This is a **dirty read**. PostgreSQL **does not allow dirty reads**, even when requesting `READ UNCOMMITTED`; in PostgreSQL that level behaves like `READ COMMITTED`.

### 2.2. Non-Repeatable Read — Same Row, Two Different Values

```text
A: BEGIN
A: SELECT stock → 10
B: UPDATE stock = 7; COMMIT
A: SELECT stock → 7
A: COMMIT
```

Two reads of the **same row** in transaction A return two different values because B's change committed in between. This can happen under `READ COMMITTED`.

If an application reads a value first to make a decision and reuses it across later steps, you must account for the risk of mid-transaction changes.

### 2.3. Phantom Read — The Set of Rows Matching a Predicate Changes

```text
A: SELECT COUNT(*) FROM orders WHERE status = 'new' → 1
B: INSERT another order status='new'; COMMIT
A: SELECT COUNT(*) FROM orders WHERE status = 'new' → 2
```

A executes the **same search condition**, yet a new row appears after B commits. This is a *phantom read*.

Distinguish:

- *Non-repeatable read*: a previously read row changes its value.
- *Phantom*: the set of rows matching a filter predicate changes because rows appear, vanish, or enter/leave the predicate.

### 2.4. Lost Update — One Update Overwrites Another Change

A dangerous application-level example:

```text
A reads balance 100
B reads balance 100
A computes 100 - 10 = 90 and writes 90
B computes 100 - 20 = 80 and writes 80
```

If both writes are accepted this way, the final result of 80 **loses** A's -10 deduction. This is a stale *read–modify–write* bug.

Not every `UPDATE` suffers from this. An atomic command like:

```sql
UPDATE accounts
SET balance = balance - 20
WHERE account_id = 10;
```

is normally handled by the DBMS with appropriate write locking, unlike an app reading 100 and sending `UPDATE ... SET balance = 80`. However, an atomic single-row update **does not automatically protect multi-row invariants**. You may still need `WHERE` guards, row locks, version checks, or stronger isolation depending on business rules.

### 2.5. Write Skew — Each Transaction Writes a Different Row Yet Together They Break an Invariant

Suppose the rule is: "Between two on-call doctors A and B, **at least one must always remain on call**."

Both transactions read **2 doctors on call**. A takes doctor A off call; B takes doctor B off call. Because each writes **a different row**, certain snapshot-isolation implementations allow both to commit, leaving zero doctors on call.

```text
Before: A = TRUE, B = TRUE

Transaction 1 reads COUNT(on_call) = 2
Transaction 2 reads COUNT(on_call) = 2
Transaction 1 sets A = FALSE
Transaction 2 sets B = FALSE

After: A = FALSE, B = FALSE  ← violates the set-wide invariant
```

A per-row `CHECK` cannot express "at least one row has `on_call=TRUE`." In PostgreSQL `REPEATABLE READ`, write skew across two distinct rows can occur. `SERIALIZABLE` detects non-serializable dependency cycles and aborts one transaction to preserve serial semantics.

**Key takeaway:** "Same stable snapshot" does not mean "all multi-row business invariants are safe."

## 3. The Four Standard SQL Isolation Levels

Standard isolation level names:

1. `READ UNCOMMITTED`
2. `READ COMMITTED`
3. `REPEATABLE READ`
4. `SERIALIZABLE`

Stronger isolation levels generally restrict more concurrency anomalies, yet may increase locking, version retention, waits, or retries. Never default to one level as optimal for every query.

### 3.1. Anomaly Table Under the Classic SQL Model

| Isolation Level | Dirty Read | Non-Repeatable Read | Phantom Read |
| --- | --- | --- | --- |
| `READ UNCOMMITTED` | Possible | Possible | Possible |
| `READ COMMITTED` | Not allowed | Possible | Possible |
| `REPEATABLE READ` | Not allowed | Not allowed | Possible per classic standard taxonomy |
| `SERIALIZABLE` | Not allowed | Not allowed | Not allowed |

This is the **anomaly table in the traditional SQL model**, not a complete specification of every DBMS's behavior. Engines using MVCC, snapshot isolation, and locking may prevent more anomalies while still permitting others such as write skew.

### 3.2. How Does PostgreSQL Differ in Practice?

| Requested Level in PostgreSQL | Key Behavior to Remember |
| --- | --- |
| `READ UNCOMMITTED` | Behaves like `READ COMMITTED`; never reads uncommitted data |
| `READ COMMITTED` | Snapshot per ordinary read statement; one transaction can see new commits on the next SELECT |
| `REPEATABLE READ` | Stable transaction snapshot; PostgreSQL also prevents classic phantom reads on ordinary snapshot reads; write skew is possible |
| `SERIALIZABLE` | Guarantees outcomes equivalent to some serial execution order of committed transactions; may abort a transaction on serialization conflict |

PostgreSQL's `REPEATABLE READ` is stronger than the standard minimum regarding phantoms, yet **does not replace `SERIALIZABLE`** for multi-row invariants.

### 3.3. SERIALIZABLE Does Not Mean Transactions Queue Up One by One

PostgreSQL implements **Serializable Snapshot Isolation (SSI)**. Many transactions still execute concurrently. Whenever read/write dependencies risk an outcome that cannot map to a valid serial schedule, one transaction is aborted with a serialization failure, typically SQLSTATE `40001`.

The application must **retry the entire transaction** when appropriate. A system that merely enables `SERIALIZABLE` without handling failures and retries may not meet operational goals.

## 4. Choosing READ ONLY vs. READ WRITE Mode

Isolation level and write mode are two independent axes:

| | `READ WRITE` | `READ ONLY` |
| --- | --- | --- |
| `READ COMMITTED` | Everyday read/write transactions | Report reads; can still see new commits between SELECTs |
| `REPEATABLE READ` | Reads stable snapshot and can write per DBMS rules | Multi-SELECT reports over one consistent snapshot |
| `SERIALIZABLE` | Business transactions preventing non-serializable anomalies | Reads requiring serializable semantics; can use `DEFERRABLE` in PostgreSQL |

**`READ ONLY` controls which operations are allowed in the transaction**, not whether the snapshot stays fixed. A `READ COMMITTED, READ ONLY` transaction can still read two different values across two SELECTs if another writer commits in between.

Conversely, `REPEATABLE READ, READ WRITE` can modify data even though its reads use a stable snapshot per PostgreSQL mechanics.

## 5. Setting Isolation Level When Starting a PostgreSQL Transaction

The shortest form declares it right on `BEGIN`:

```sql
BEGIN TRANSACTION
    ISOLATION LEVEL REPEATABLE READ,
    READ ONLY;

SELECT *
FROM some_existing_table;

COMMIT;
```

In this example, `some_existing_table` is an illustrative placeholder table. The hands-on section provides concrete tables.

Other combinations:

```sql
-- Read/write transaction, each ordinary SELECT gets a fresh snapshot:
BEGIN TRANSACTION
    ISOLATION LEVEL READ COMMITTED,
    READ WRITE;

-- Business SQL here.
COMMIT;
```

```sql
-- Read/write transaction with serializable semantics:
BEGIN TRANSACTION
    ISOLATION LEVEL SERIALIZABLE,
    READ WRITE;

-- Valid SELECT and DML here.
COMMIT;
```

```sql
-- Read-only transaction needing a safe serializable snapshot:
BEGIN TRANSACTION
    ISOLATION LEVEL SERIALIZABLE,
    READ ONLY,
    DEFERRABLE;

SELECT ...;
COMMIT;
```

Blocks with `...` are **illustrative templates**, not runnable verbatim. Replace them with real queries.

### 5.1. Using SET TRANSACTION Right After BEGIN

You can split it into two commands:

```sql
BEGIN;

SET TRANSACTION
    ISOLATION LEVEL REPEATABLE READ,
    READ ONLY;

SELECT current_setting('transaction_isolation') AS isolation,
       current_setting('transaction_read_only') AS read_only;

COMMIT;
```

In PostgreSQL, the output is `repeatable read` and `on`.

`SET TRANSACTION` modifies **the current transaction**; it does not change defaults for subsequent transactions.

### 5.2. Timing of SET TRANSACTION Matters

In PostgreSQL, changing isolation level via `SET TRANSACTION` must occur **before the first query or data-modifying statement of the transaction**. Do not do:

```sql
-- Invalid workflow example: do not run as a working script.
BEGIN;

SELECT COUNT(*)
FROM demo_tx_inventory_302;

SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;

COMMIT;
```

After `SELECT`, you cannot assume isolation can be upgraded for the same transaction. Choose the transaction mode **before reading or writing**. If you already started work under the wrong level, roll back and start a new transaction with the right mode.

### 5.3. Inspecting Current Isolation and Read-Only State

PostgreSQL:

```sql
SHOW transaction_isolation;
SHOW transaction_read_only;
```

Or:

```sql
SELECT
    current_setting('transaction_isolation') AS isolation_level,
    current_setting('transaction_read_only') AS is_read_only;
```

Note: inspect **inside the transaction of interest**. Running `SHOW` after `COMMIT` observes another transaction or the session default, not the finished transaction.

## 6. Configuration Scope: Transaction, Session, and Database

There are several configuration layers that are easy to confuse.

### 6.1. Current Transaction Only

```sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE, READ ONLY;
SELECT ...;
COMMIT;
```

The mode applies only to the current transaction.

### 6.2. Default for Subsequent Transactions on the Same Connection

In PostgreSQL:

```sql
SET SESSION CHARACTERISTICS AS TRANSACTION
    ISOLATION LEVEL REPEATABLE READ,
    READ ONLY;
```

**Subsequent transactions on the same session** default to `REPEATABLE READ, READ ONLY`, unless overridden by an explicit mode.

To return to standard settings:

```sql
SET SESSION CHARACTERISTICS AS TRANSACTION
    ISOLATION LEVEL READ COMMITTED,
    READ WRITE;
```

These commands have **session scope** and do not change settings for other users or connections.

### 6.3. `default_transaction_*` Parameters

PostgreSQL exposes parameters such as:

```sql
SHOW default_transaction_isolation;
SHOW default_transaction_read_only;
```

They describe the **defaults** applied to new transactions in that configuration scope. Do not confuse:

- `default_transaction_isolation`: default level.
- `transaction_isolation`: currently active level.
- `default_transaction_read_only`: default read/write mode.
- `transaction_read_only`: current transaction mode.

In a connection pool, changing session defaults without resetting them can cause **the next user's request on the same connection** to accidentally run read-only or at higher isolation. Therefore, reporting paths must define clean connection configuration/reset policies when using pools.

### 6.4. Autocommit and Multi-Statement Transactions

If the driver or SQL tool runs in autocommit mode, each statement executes in its own transaction. Consequently, two back-to-back `SELECT`s **do not share a transaction**, even if the session default is `REPEATABLE READ`.

When multiple queries must share one snapshot, group them inside **an explicit transaction** on the same connection.

## 7. Setting Up Data for Two-Session PostgreSQL Experiments

So two connections can see the same data, use **regular tables in a test database**, not `TEMP TABLE`s (PostgreSQL temp tables are visible only inside the owning session).

Run this DDL only in a **practice/sandbox database**, never directly in production with colliding names.

```sql
CREATE TABLE demo_tx_inventory_302 (
    product_id INTEGER PRIMARY KEY,
    stock INTEGER NOT NULL CHECK (stock >= 0)
);

INSERT INTO demo_tx_inventory_302 (product_id, stock)
VALUES (1, 10);

CREATE TABLE demo_tx_orders_302 (
    order_id INTEGER PRIMARY KEY,
    status TEXT NOT NULL
);

INSERT INTO demo_tx_orders_302 (order_id, status)
VALUES (1, 'new');

CREATE TABLE demo_tx_oncall_302 (
    doctor_id INTEGER PRIMARY KEY,
    on_call BOOLEAN NOT NULL
);

INSERT INTO demo_tx_oncall_302 (doctor_id, on_call)
VALUES (10, TRUE), (20, TRUE);
```

The three tables support:

- `demo_tx_inventory_302`: non-repeatable read and snapshot behavior.
- `demo_tx_orders_302`: phantom read.
- `demo_tx_oncall_302`: write skew and serializable.

Use **two psql/SQL client windows**, called **Session A** and **Session B**, both connected to the database containing these tables. Before each scenario, reset the data to the stated baseline; do not run A's and B's statements sequentially in **one** window expecting them to act as concurrent transactions.

## 8. Hands-On READ COMMITTED: Same Transaction Sees New Commits

PostgreSQL typically uses `READ COMMITTED` as its default isolation level.

Before starting, run outside A/B transactions:

```sql
UPDATE demo_tx_inventory_302
SET stock = 10
WHERE product_id = 1;
```

### 8.1. Session A — Open Transaction and Read

```sql
BEGIN TRANSACTION
    ISOLATION LEVEL READ COMMITTED,
    READ ONLY;

SELECT stock
FROM demo_tx_inventory_302
WHERE product_id = 1;
-- Sees 10.
```

Leave A **uncommitted**.

### 8.2. Session B — Update and Commit

```sql
BEGIN;

UPDATE demo_tx_inventory_302
SET stock = 7
WHERE product_id = 1;

COMMIT;
```

### 8.3. Session A — Read Again

```sql
SELECT stock
FROM demo_tx_inventory_302
WHERE product_id = 1;
-- Sees 7.

COMMIT;
```

Session A was `READ ONLY` so it made no writes itself, yet still observed **B's new commit** on its next `SELECT`. This clearly illustrates:

> **READ ONLY does not guarantee repeatable reads of the same value.**

In PostgreSQL `READ COMMITTED`, each ordinary query receives a snapshot reflecting transactions committed as of when that query starts.

### 8.4. What If B Has Not Committed Yet?

If B updates stock to 7 yet **does not commit**, A does not read B's 7 in PostgreSQL. A continues reading the committed version matching its statement snapshot. If B rolls back, A never sees the discarded dirty value.

## 9. Hands-On REPEATABLE READ: Same Snapshot Across Multiple SELECTs

Reset stock to 10 before restarting:

```sql
UPDATE demo_tx_inventory_302
SET stock = 10
WHERE product_id = 1;
```

### 9.1. Session A

```sql
BEGIN TRANSACTION
    ISOLATION LEVEL REPEATABLE READ,
    READ ONLY;

SELECT stock
FROM demo_tx_inventory_302
WHERE product_id = 1;
-- 10; transaction snapshot is established.
```

Keep transaction A open.

### 9.2. Session B

```sql
BEGIN;

UPDATE demo_tx_inventory_302
SET stock = 7
WHERE product_id = 1;

COMMIT;
```

### 9.3. Session A

```sql
SELECT stock
FROM demo_tx_inventory_302
WHERE product_id = 1;
-- Still 10 per A's snapshot.

COMMIT;
```

After A's `COMMIT`, a new transaction reads 7. `REPEATABLE READ` does not "freeze data forever"; it preserves a consistent snapshot **for the duration of that transaction**.

### 9.4. When Is the Snapshot Taken?

In PostgreSQL, `BEGIN` does not immediately take the `REPEATABLE READ` snapshot. The snapshot is normally established at the first query or data-modifying statement that requires a snapshot.

Thus, if A runs `BEGIN` and pauses, B commits, and only then A runs its first `SELECT`, A can see B's committed state. Never assume the snapshot timestamp is the moment `BEGIN` was typed without considering the first read statement.

## 10. Hands-On Phantom Read with Conditional COUNT

Reset the orders table to a single row:

```sql
DELETE FROM demo_tx_orders_302
WHERE order_id <> 1;

UPDATE demo_tx_orders_302
SET status = 'new'
WHERE order_id = 1;
```

### 10.1. READ COMMITTED

**Session A:**

```sql
BEGIN ISOLATION LEVEL READ COMMITTED, READ ONLY;

SELECT COUNT(*) AS new_orders
FROM demo_tx_orders_302
WHERE status = 'new';
-- 1
```

**Session B:**

```sql
INSERT INTO demo_tx_orders_302 (order_id, status)
VALUES (2, 'new');
-- If client autocommits, this is already committed.
-- If inside a manual transaction, issue COMMIT.
```

**Session A:**

```sql
SELECT COUNT(*) AS new_orders
FROM demo_tx_orders_302
WHERE status = 'new';
-- 2 once B has committed.

COMMIT;
```

The set of rows matching `status = 'new'` changed inside A's transaction: a phantom read occurred.

### 10.2. REPEATABLE READ

Before retrying, delete order 2 outside open transactions:

```sql
DELETE FROM demo_tx_orders_302 WHERE order_id = 2;
```

**Session A:**

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ, READ ONLY;

SELECT COUNT(*)
FROM demo_tx_orders_302
WHERE status = 'new';
-- 1
```

**Session B:**

```sql
INSERT INTO demo_tx_orders_302 (order_id, status)
VALUES (2, 'new');
-- COMMIT if not using autocommit.
```

**Session A:**

```sql
SELECT COUNT(*)
FROM demo_tx_orders_302
WHERE status = 'new';
-- Still 1 per snapshot.

COMMIT;
```

In PostgreSQL, `REPEATABLE READ` prevents phantoms for ordinary snapshot reads, even though classic minimum SQL isolation tables permit phantoms at this level.

## 11. Hands-On READ UNCOMMITTED in PostgreSQL

PostgreSQL accepts the level name `READ UNCOMMITTED`, yet its read behavior is identical to `READ COMMITTED`.

Set stock = 10 outside transactions, then:

**Session B:**

```sql
BEGIN;

UPDATE demo_tx_inventory_302
SET stock = 4
WHERE product_id = 1;

-- Not yet COMMITted.
```

**Session A:**

```sql
BEGIN ISOLATION LEVEL READ UNCOMMITTED, READ ONLY;

SHOW transaction_isolation;

SELECT stock
FROM demo_tx_inventory_302
WHERE product_id = 1;
-- Does not see uncommitted 4; sees the eligible committed version.
COMMIT;
```

**Session B:**

```sql
ROLLBACK;
```

Never mistake syntactic acceptance of `READ UNCOMMITTED` for a guarantee of observing dirty reads. Consult your specific DBMS documentation instead of inferring behavior from level names.

## 12. SERIALIZABLE Protects Multi-Row Invariants

Consider two doctors eligible for on-call duty:

```sql
SELECT * FROM demo_tx_oncall_302 ORDER BY doctor_id;
```

Initially both `doctor_id=10` and `doctor_id=20` have `on_call=TRUE`. Requirement: **never leave both doctors off call simultaneously**.

Reset data before testing:

```sql
UPDATE demo_tx_oncall_302
SET on_call = TRUE;
```

### 12.1. Write Skew Can Happen Under REPEATABLE READ

**Session A:**

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ, READ WRITE;

SELECT COUNT(*) AS doctors_on_call
FROM demo_tx_oncall_302
WHERE on_call;
-- 2
```

**Session B:**

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ, READ WRITE;

SELECT COUNT(*) AS doctors_on_call
FROM demo_tx_oncall_302
WHERE on_call;
-- 2
```

**Session A:**

```sql
UPDATE demo_tx_oncall_302
SET on_call = FALSE
WHERE doctor_id = 10;

COMMIT;
```

**Session B:**

```sql
UPDATE demo_tx_oncall_302
SET on_call = FALSE
WHERE doctor_id = 20;

COMMIT;
```

Because each transaction writes a different row, PostgreSQL `REPEATABLE READ` allows both to commit. The outcome is **0 doctors on call**, violating the set-level invariant.

### 12.2. Retry Using SERIALIZABLE

Reset both to TRUE outside transactions:

```sql
UPDATE demo_tx_oncall_302
SET on_call = TRUE;
```

Repeat the exact same read and update order, using in **both sessions**:

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE, READ WRITE;
```

With the concurrent schedule where both read 2 on-call doctors and then update two different rows, PostgreSQL detects an unserializable conflict; **at least one transaction cannot commit successfully** under that schedule and raises SQLSTATE `40001`.

Do not assume the error always occurs on the exact same statement across every run: depending on timing, it may surface on UPDATE or COMMIT.

### 12.3. Retries Must Re-Read, Not Merely Re-Run UPDATE

After a serialization error:

1. `ROLLBACK` the failed transaction if needed.
2. Start a **new transaction** at `SERIALIZABLE`.
3. **Re-read** the number of on-call doctors.
4. Only take a doctor off call if at least two remain on call.
5. Commit, or perform bounded retries if another serialization conflict occurs.

Once one transaction takes doctor 10 off call, the retrying transaction sees only doctor 20 left and **must not take the last doctor off call**.

`SERIALIZABLE` ensures committed transactions match some serial order, yet the application must still enforce the **business rule** inside each transaction. Isolation does not invent the "at least one doctor" condition on its own.

## 13. Syntax and Scope of READ ONLY Mode in PostgreSQL

Read-only mode can be specified:

```sql
BEGIN TRANSACTION READ ONLY;

SELECT product_id, stock
FROM demo_tx_inventory_302;

COMMIT;
```

Or combined with an isolation level:

```sql
BEGIN TRANSACTION
    ISOLATION LEVEL REPEATABLE READ,
    READ ONLY;

SELECT COUNT(*) FROM demo_tx_orders_302;
SELECT SUM(stock) FROM demo_tx_inventory_302;

COMMIT;
```

When a transaction is read-only in PostgreSQL, modifications on **regular non-temporary tables** such as `INSERT`, `UPDATE`, `DELETE`, and `MERGE` are blocked; many DDLs such as `CREATE`, `ALTER`, and `DROP` are also blocked.

### 13.1. Example of Rejected UPDATE

```sql
-- Run separately to observe the error; do not chain with other demo queries.
BEGIN READ ONLY;

UPDATE demo_tx_inventory_302
SET stock = 999
WHERE product_id = 1;
-- PostgreSQL raises an error: cannot execute UPDATE in a read-only transaction.

ROLLBACK;
```

After an SQL error inside a PostgreSQL transaction, the transaction is in an aborted state and requires `ROLLBACK`. Never send more queries assuming the transaction is still healthy.

### 13.2. READ ONLY Is Not an Authorization Boundary

Read-only transaction mode **does not replace**:

- Role-based `GRANT SELECT` and `REVOKE`.
- Schema and table permissions.
- Row-level security (RLS) when restricting visible rows.
- Separating reporting accounts from write accounts.
- Controlling functions with side effects or calls to external systems.

In PostgreSQL, certain operations on **existing temporary tables** may still be permitted even when the transaction is `READ ONLY`; it is not an absolute promise that "zero bytes are written to disk." A `SELECT` invoking a function or external service must also be audited separately for side effects and privileges.

If the goal is preventing reporting users from modifying production data, enforce **read-only database accounts** and access policies—not merely `BEGIN READ ONLY`.

### 13.3. Is `SELECT ... FOR UPDATE` Allowed with READ ONLY?

`SELECT ... FOR UPDATE` requests row locks with the intent to modify rows. PostgreSQL disallows this row-locking mode inside a `READ ONLY` transaction.

If an application needs row locking for a write workflow, use a `READ WRITE` transaction with appropriate isolation and permissions; never use `READ ONLY` expecting write locks to work.

### 13.4. READ ONLY Can Still Consume Resources and Locks

A long-running read-only transaction can:

- Retain old snapshots for a long time, impeding cleanup of dead row versions.
- Hold relation/metadata read locks that can block DDL needing strong locks.
- Consume CPU, memory, I/O, and temp work files on large queries.
- Slow down reporting queries or create heavy system load.

**READ ONLY blocks many data-mutation commands; it does not guarantee zero cost or zero operational impact.**

## 14. SERIALIZABLE READ ONLY DEFERRABLE: Safe Snapshots for Reports

PostgreSQL supports a special combination:

```sql
BEGIN TRANSACTION
    ISOLATION LEVEL SERIALIZABLE,
    READ ONLY,
    DEFERRABLE;

SELECT COUNT(*) AS orders_count
FROM demo_tx_orders_302;

SELECT SUM(stock) AS stock_total
FROM demo_tx_inventory_302;

COMMIT;
```

### 14.1. What Does DEFERRABLE Mean Here?

With a **`SERIALIZABLE READ ONLY DEFERRABLE`** transaction, PostgreSQL can **wait before acquiring its initial snapshot** until a snapshot deemed safe under SSI rules becomes available.

In return, once that safe snapshot is acquired and execution begins, the read-only reporting transaction avoids ordinary serializable conflict-tracking overhead and will not be aborted by serialization failures under this mode's guarantee.

This is a trade-off:

| Report Mode | Benefit | Caveat |
| --- | --- | --- |
| `READ COMMITTED READ ONLY` | Simple, sees latest commits per statement | Multiple SELECTs may see different points in time |
| `REPEATABLE READ READ ONLY` | Multiple SELECTs share one stable snapshot | Not guaranteed equivalent to a serial schedule with concurrent read–write transactions in every scenario |
| `SERIALIZABLE READ ONLY` | Enforces serializable semantics | Can encounter conflicts and require retries |
| `SERIALIZABLE READ ONLY DEFERRABLE` | Waits for a safe snapshot then runs stably | May experience **startup delay** under concurrent write transactions |

`DEFERRABLE` **only takes practical effect in PostgreSQL when the transaction is both `SERIALIZABLE` and `READ ONLY`**. Writing `DEFERRABLE` alongside other levels or `READ WRITE` does not cause the DBMS to defer statements arbitrarily.

### 14.2. DEFERRABLE Does Not Make Every Query Fast

If the report performs a massive `JOIN`, sorts millions of rows, or scans unindexed tables, it still consumes CPU, RAM, and I/O. `DEFERRABLE` governs **acquiring a safe serializable snapshot**, not SQL execution speed.

Moreover, waiting for the safe snapshot can increase total response latency. For low-latency dashboards, weigh startup wait time against the consistency actually required.

## 15. Which Reports Fit Read-Only Mode?

### 15.1. A Single Simple SELECT

```sql
SELECT COUNT(*) AS paid_orders
FROM orders
WHERE status = 'paid';
```

In PostgreSQL `READ COMMITTED`, a normal single SELECT runs on one consistent snapshot for that statement. For a single query, the overhead of wrapping multiple statements in a read-only transaction is often unnecessary.

Still, clarify what "consistent" means: when data comes from asynchronous external systems, a database snapshot cannot guarantee those external sources are aligned at the exact same business instant.

### 15.2. Multi-SELECT Reports That Must Reconcile with Each Other

Suppose an API runs three queries:

```sql
SELECT COUNT(*) FROM orders WHERE status = 'paid';

SELECT SUM(total_amount) FROM orders WHERE status = 'paid';

SELECT COUNT(DISTINCT customer_id)
FROM orders
WHERE status = 'paid';
```

If these run under separate snapshots, a newly paid order can appear in query 2 while missing from query 1. The report contradicts itself even though each query was individually accurate at its own instant.

If the business rule requires **all three metrics to reflect one point in time**, wrap them in a `REPEATABLE READ READ ONLY` transaction in PostgreSQL:

```sql
BEGIN TRANSACTION
    ISOLATION LEVEL REPEATABLE READ,
    READ ONLY;

SELECT COUNT(*) FROM orders WHERE status = 'paid';
SELECT SUM(total_amount) FROM orders WHERE status = 'paid';
SELECT COUNT(DISTINCT customer_id)
FROM orders
WHERE status = 'paid';

COMMIT;
```

This structural example uses an application `orders` table, separate from the three demo tables created earlier. Verify table names and privileges on a real database.

### 15.3. Computing Multiple Metrics in One SELECT

If metrics share the same granularity and do not require separate round trips, use **one aggregate query**:

```sql
SELECT
    COUNT(*) AS paid_orders,
    SUM(total_amount) AS paid_revenue,
    COUNT(DISTINCT customer_id) AS paid_customers
FROM orders
WHERE status = 'paid';
```

A single query naturally maintains snapshot consistency and cuts network round trips. Whether to use one or multiple queries still depends on query structure, performance, and application design.

### 15.4. Paginated Reports

An API often runs `COUNT(*)` for total records followed by `SELECT ... LIMIT ... OFFSET ...` to fetch one page. Under `READ COMMITTED`, data can change between the two queries so the total count no longer matches the fetched page.

To share a snapshot within one request, use `REPEATABLE READ READ ONLY`. When users browse across pages over **separate HTTP requests**, holding a transaction open for minutes is unsuitable. Use strategies like keyset pagination, materialized reporting tables, versioned snapshots, or accepting live drift.

**Transaction isolation does not automatically extend consistency across multiple connections or HTTP requests.**

## 16. Choosing Isolation Level by Business Need

There is no rule that "every transaction must be SERIALIZABLE."

| Context | Recommended Starting Point | Additional Conditions |
| --- | --- | --- |
| Simple single read query | `READ COMMITTED` | Proper read privileges and indexes |
| Multi-SELECT report needing shared snapshot | `REPEATABLE READ READ ONLY` in PostgreSQL | Short transaction, never left idle |
| Read-only report needing serializable guarantees | `SERIALIZABLE READ ONLY` | Retry handling if needed |
| Long serializable report able to wait at startup | `SERIALIZABLE READ ONLY DEFERRABLE` | Tolerates snapshot acquisition delay |
| Conditional single-row modification | `READ COMMITTED` often suffices | Atomic predicate UPDATE, version/lock as needed |
| Multi-row business invariants | `SERIALIZABLE` or explicit locking/constraints | Whole-transaction retries, invariant design |
| Very short, low-latency transactions | Lowest level meeting requirements | Never sacrifice correctness |
| Protecting production from reporting accounts | `SELECT`-only roles / RLS | `READ ONLY` is defense-in-depth, not authorization |

A lower isolation level is not a flaw if the problem **tolerates** its anomalies or uses other guards. Conversely, cranking isolation up "to be safer" without understanding costs can raise retry rates or wait times.

### 16.1. When Isolation Does Not Replace Constraints

For example, inventory must never go negative:

```sql
UPDATE inventory
SET stock = stock - 1
WHERE product_id = 1
  AND stock >= 1;
```

Then check the affected row count. This **conditional atomic single-row update** prevents overselling in many designs without raising the whole transaction to serializable.

When business rules span multiple rows, tables, or allocation steps, further analysis is needed. `CHECK (stock >= 0)` blocks negative stock yet does not explain why zero rows were updated.

### 16.2. Read-Only Does Not Guarantee Freshness

A `REPEATABLE READ READ ONLY` transaction holds an older snapshot throughout its lifetime. That is **good for consistency**, yet **unhelpful** if the app needs every statement to see the very latest commits.

Distinguish:

- **Consistency:** do all metrics come from the same snapshot?
- **Freshness:** is the snapshot as recent as required?
- **Latency:** how fast does the system respond?

These three goals do not always align.

## 17. Managing Read-Only Transactions in PostgreSQL

### 17.1. Never Leave Transactions Idle for Long

An anti-pattern to avoid:

```text
BEGIN REPEATABLE READ READ ONLY
SELECT report
Leave connection open while user interacts with UI for 15 minutes
SELECT another report
COMMIT
```

An overly long transaction retains old snapshots, delays dead-tuple cleanup, and can interact poorly with DDL/locks.

Open the transaction **right when the consistent work block begins**, run the needed queries, and `COMMIT` or `ROLLBACK` promptly.

### 17.2. `SET LOCAL` for Resource Limits

In PostgreSQL, limits can be scoped to the current transaction:

```sql
BEGIN TRANSACTION
    ISOLATION LEVEL REPEATABLE READ,
    READ ONLY;

SET LOCAL statement_timeout = '30s';
SET LOCAL lock_timeout = '5s';

SELECT COUNT(*)
FROM demo_tx_orders_302;

COMMIT;
```

`SET LOCAL` applies only inside the transaction and reverts when the transaction ends. Example durations illustrate syntax only; pick real thresholds from workload metrics.

- `statement_timeout` caps query execution duration.
- `lock_timeout` caps lock wait duration.
- `idle_in_transaction_session_timeout` targets sessions **sitting idle inside an open transaction**.

Timeouts do not replace indexes, good query plans, tight predicates, and short transactions.

### 17.3. Roll Back After Errors

In PostgreSQL, if an SQL statement errors inside a transaction (such as violating read-only mode), subsequent statements are rejected because the transaction is aborted:

```text
BEGIN
UPDATE ...   → ERROR
SELECT ...   → ERROR: current transaction is aborted
ROLLBACK     → returns session to usable state
```

Never keep running report queries inside an errored transaction believing everything worked.

### 17.4. Can Read-Only Run on a Replica?

A read replica or standby can serve read queries, yet **replicas can lag behind the primary** due to replication delay.

`READ ONLY` is a transaction mode or connection property; it **neither guarantees freshest data** nor implies the backend is a replica.

If a report requires "having seen all commits up to a specific point," verify replication lag and watermarking. Increasing isolation on a lagging replica cannot materialize commits not yet replicated there.

## 18. Java JDBC: Configuring Isolation and Read-Only via Connection

In Java JDBC, relevant methods include:

- `Connection.setTransactionIsolation(...)`
- `Connection.setReadOnly(true)`
- `Connection.setAutoCommit(false)`
- `commit()` or `rollback()`

### 18.1. Example Reading a Report in One Transaction

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public class ReportRepository {
    private final DataSource dataSource;

    public ReportRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long readCountAndInspectStock() throws SQLException {
        try (Connection conn = dataSource.getConnection()) {
            // Configure before executing SQL queries.
            conn.setReadOnly(true);
            conn.setTransactionIsolation(
                Connection.TRANSACTION_REPEATABLE_READ
            );
            conn.setAutoCommit(false);

            try {
                long count;
                try (PreparedStatement ps = conn.prepareStatement(
                        "SELECT COUNT(*) FROM demo_tx_orders_302");
                     ResultSet rs = ps.executeQuery()) {
                    rs.next();
                    count = rs.getLong(1);
                }

                try (PreparedStatement ps = conn.prepareStatement(
                        "SELECT stock FROM demo_tx_inventory_302 " +
                        "WHERE product_id = ?");
                ) {
                    ps.setInt(1, 1);
                    try (ResultSet rs = ps.executeQuery()) {
                        if (rs.next()) {
                            int stock = rs.getInt(1);
                            System.out.println("Observed stock: " + stock);
                        }
                    }
                }

                conn.commit();
                return count;
            } catch (SQLException e) {
                try {
                    conn.rollback();
                } catch (SQLException rollbackError) {
                    e.addSuppressed(rollbackError);
                }
                throw e;
            }
        }
    }
}
```

The sequence shown is:

1. Obtain a `Connection`.
2. Set read-only and isolation **before running queries/transactions**.
3. Disable autocommit so SQL commands share **one transaction**.
4. Execute queries on **the same connection**.
5. Commit when finished or roll back on error.
6. Close/return the connection.

In JDBC, `setReadOnly(true)` is a **driver/database-dependent hint/request** per the JDBC spec; never assume the server always enforces it to block every DML. On PostgreSQL, verify connection settings and actual mode with `SHOW transaction_read_only` if write prevention is critical.

### 18.2. Do Not Change Isolation Mid-Transaction

Some drivers alter the active transaction, implicitly commit, or throw an error if `setTransactionIsolation` is called while a transaction is active. Never read data first and change isolation afterward.

The safe sequence is: **configure connection → start transaction work → run queries → commit/rollback**. Exact behavior follows your driver and framework.

### 18.3. Connection Pools Must Restore State

In a pool, `close()` normally **returns the connection to the pool** rather than closing the physical TCP socket. If one request sets:

```java
conn.setReadOnly(true);
conn.setTransactionIsolation(
    Connection.TRANSACTION_SERIALIZABLE
);
```

and the pool/framework fails to reset it, the next request can unintentionally inherit `READ ONLY` or `SERIALIZABLE`.

Prefer framework-level transaction configuration or ensure the pool **resets/isolates** autocommit, read-only, isolation, and session variables upon return. Never assume `close()` automatically resets every session setting in every pool implementation.

### 18.4. Spring Transactions Are Another Configuration Layer

In Spring, annotations like:

```java
@Transactional(
    readOnly = true,
    isolation = Isolation.REPEATABLE_READ
)
public ReportDto loadReport() {
    // Queries join the same transaction when configured properly.
}
```

communicate **transaction intent** via the framework. Actual enforcement depends on the transaction manager, driver, invocation path (proxy/self-invocation), pool settings, and DBMS.

Never assume `readOnly=true` blocks every `UPDATE` without verifying the path from framework to database; on some setups it acts purely as an optimization/hint.

### 18.5. Retrying Serialization Failures in Applications

PostgreSQL typically reports SQLSTATE `40001` when a transaction cannot serialize. In JDBC, check:

```java
boolean isSerializationFailure(SQLException ex) {
    return "40001".equals(ex.getSQLState());
}
```

When this happens, the application can start a **new transaction**, re-read data, and re-run **the entire business logic** with bounded attempts and suitable backoff.

Never retry just the final `COMMIT` or `UPDATE` using data read from the failed transaction: decisions made on the old snapshot must be recomputed.

In PostgreSQL, deadlocks normally return SQLSTATE `40P01` and may follow a dedicated retry policy.

## 19. Syntax Comparison Across DBMSs

### 19.1. PostgreSQL

Default is usually `READ COMMITTED`. `READ UNCOMMITTED` behaves like `READ COMMITTED`; `REPEATABLE READ` uses a stable snapshot; `SERIALIZABLE` uses SSI.

```sql
BEGIN TRANSACTION
    ISOLATION LEVEL REPEATABLE READ,
    READ ONLY;

SELECT * FROM demo_tx_inventory_302;

COMMIT;
```

Besides declaring directly on `BEGIN`, PostgreSQL offers `SET TRANSACTION` and `SET SESSION CHARACTERISTICS AS TRANSACTION`.

### 19.2. MySQL / InnoDB

InnoDB commonly defaults to `REPEATABLE READ`.

Set isolation for the **next** transaction in MySQL syntax:

```sql
-- MySQL:
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

START TRANSACTION READ ONLY;

SELECT *
FROM products;

COMMIT;
```

Set session default:

```sql
-- MySQL:
SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ;
```

Note: in MySQL, `SET TRANSACTION ISOLATION LEVEL ...` without `SESSION` sets characteristics for the **next transaction**, rather than functioning identically to `SET TRANSACTION` inside an already-started PostgreSQL transaction.

InnoDB `REPEATABLE READ` has **consistent reads** and **locking reads** with distinct behaviors; `SELECT ... FOR UPDATE` can see/lock rows differently from an ordinary snapshot `SELECT`. Never port PostgreSQL assumptions directly to MySQL when using locking reads or concurrent writes.

### 19.3. SQL Server

SQL Server supports:

```sql
-- SQL Server:
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;

BEGIN TRANSACTION;

SELECT * FROM dbo.products;

COMMIT TRANSACTION;

SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
```

Default is typically `READ COMMITTED`, though read mechanics depend on **locking** vs. **row versioning** if `READ_COMMITTED_SNAPSHOT` is enabled. SQL Server also offers `SNAPSHOT` isolation, requiring database-level configuration.

**There is no direct SQL Server equivalent to PostgreSQL/Oracle `SET TRANSACTION READ ONLY` for ordinary transactions.** To protect read queries, use `SELECT`-only roles, read-only databases/replicas where suitable, and application rules.

Never mistake `READ UNCOMMITTED` or `WITH (NOLOCK)` for "safe read-only"; they permit dirty reads and other anomalies.

### 19.4. Oracle Database

Oracle supports read-only transactions with a consistent snapshot:

```sql
-- Oracle:
SET TRANSACTION READ ONLY;

SELECT * FROM products;
SELECT * FROM categories;

COMMIT;
```

Oracle typically defaults to `READ COMMITTED` and also supports `SERIALIZABLE`. It does not provide the exact same four levels as PostgreSQL for every transaction. `SET TRANSACTION` normally must be the first statement of the transaction before managed SQL commands.

Oracle serializable example:

```sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
```

Oracle raises an error when a transaction cannot execute under expected serializable semantics; applications need engine-appropriate error handling/retries.

### 19.5. SQLite

SQLite uses a different transaction and locking model. Example:

```sql
-- SQLite:
PRAGMA query_only = ON;

BEGIN;
SELECT * FROM products;
COMMIT;

PRAGMA query_only = OFF;
```

`PRAGMA query_only` is a **connection setting** blocking certain database modifications, not a PostgreSQL-style transaction isolation level. For genuinely read-only connections, SQLite also supports opening databases with `mode=ro`.

SQLite provides strong isolation across independent connections by default; `PRAGMA read_uncommitted` enables dirty reads only in specific shared-cache scenarios. In WAL mode, snapshot reads and upgrading a read transaction to a write transaction follow specific rules.

`BEGIN DEFERRED`, `BEGIN IMMEDIATE`, and `BEGIN EXCLUSIVE` control SQLite lock timing/mode; never treat them as aliases for `READ COMMITTED` or `SERIALIZABLE`.

### 19.6. Comparison Table

| DBMS | Selecting Isolation | Read-Only Transaction Mode | Special Notes |
| --- | --- | --- | --- |
| PostgreSQL | `BEGIN ISOLATION LEVEL ...`, `SET TRANSACTION` | `READ ONLY` in `BEGIN`/`SET TRANSACTION` | `READ UNCOMMITTED` ≈ `READ COMMITTED`; `SERIALIZABLE READ ONLY DEFERRABLE` |
| MySQL/InnoDB | `SET TRANSACTION ISOLATION LEVEL ...` | `START TRANSACTION READ ONLY` | Snapshot reads and locking reads differ |
| SQL Server | `SET TRANSACTION ISOLATION LEVEL ...` | Typically via permissions/read-only target instead of equivalent mode | `READ_COMMITTED_SNAPSHOT` and `SNAPSHOT` have dedicated configs |
| Oracle | `SET TRANSACTION ISOLATION LEVEL ...` | `SET TRANSACTION READ ONLY` | Read consistency per Oracle semantics |
| SQLite | Custom BEGIN/locking mechanics | `PRAGMA query_only` or read-only connection | Not the same four-level taxonomy as classic SQL servers |

**Verify against your exact DBMS version, driver, and configuration**: identical isolation names do not guarantee identical concurrency behavior.

## 20. Common Mistakes

| Mistake | Why It Is Wrong | Proper Practice |
| --- | --- | --- |
| Treating `READ ONLY` as an isolation level | It is a transaction access mode | Configure isolation and READ ONLY/WRITE separately |
| Treating `READ ONLY` as a frozen snapshot | `READ COMMITTED READ ONLY` still sees new commits | Use `REPEATABLE READ` for a shared snapshot in PostgreSQL |
| Placing `SET TRANSACTION` after a SELECT | Mode can no longer be changed for the current transaction | Set it before the first query |
| Using two different connections for two parts of a report | Cannot automatically share one snapshot | Use one connection/transaction when needed |
| Using autocommit for multiple SELECTs claiming one transaction | Each query may run in its own transaction | Disable autocommit and manage BEGIN/COMMIT properly |
| Treating `REPEATABLE READ` as absolute serializable | Write skew can still happen in PostgreSQL | Use `SERIALIZABLE` or explicit locks/constraints |
| Expecting dirty reads from PostgreSQL `READ UNCOMMITTED` | PostgreSQL executes it as `READ COMMITTED` | Understand exact engine behavior |
| Not retrying when `SERIALIZABLE` throws 40001 | Valid business transactions may fail needlessly | Implement bounded whole-transaction retries |
| Retrying only the UPDATE after serialization failure | Earlier decisions relied on a stale snapshot | Re-read data and re-run entire logic |
| Keeping read-only transactions open during user breaks | Retains snapshots/locks and consumes resources | End transactions promptly |
| Setting session defaults without resetting in pool | Next request inherits read-only/isolation | Manage and reset connection state |
| Treating JDBC `setReadOnly(true)` as authorization | Driver/framework-dependent, often just a hint | Enforce `SELECT` privileges/RLS and verify server mode |
| Assuming a read replica is always up to date | Replication lag may exist | Track freshness/watermark policies |
| Trying a failing `UPDATE` then continuing in the same transaction | PostgreSQL puts transaction in aborted state | ROLLBACK and start a new transaction |
| Thinking `DEFERRABLE` makes all isolation levels safe | Only meaningful for PG `SERIALIZABLE READ ONLY` | Use the right combination and account for startup wait |
| Using `NOLOCK` to "optimize reports safely" | Permits dirty reads and other anomalies | Pick proper isolation and optimize queries/indexes |
| Thinking read-only takes no locks or temp files | Still uses locks, I/O, and temp disk | Monitor runtime/resources and enforce permissions |
| Assuming statement snapshots cover external systems | Does not span other DBs or APIs | Design cross-system synchronization points |

## 21. Hands-On Exercises and Answers

Exercises use Section 7's demo tables in a test database unless marked conceptual. When using two sessions, always reset to the stated baseline before each exercise.

### Exercise 1 — Distinguish the Two Configuration Axes

```sql
BEGIN TRANSACTION
    ISOLATION LEVEL READ COMMITTED,
    READ ONLY;
```

Can this transaction modify regular tables? Do two SELECTs always see the same snapshot?

**Answer:** Regular-table DML is disallowed in a PostgreSQL read-only transaction. Two `SELECT`s under `READ COMMITTED` can see new commits in between, so they do not necessarily share the same snapshot.

### Exercise 2 — Set Isolation Before Reading

Complete a read-only transaction with a stable snapshot:

```sql
BEGIN;

SET TRANSACTION
    ISOLATION LEVEL REPEATABLE READ,
    READ ONLY;

SELECT COUNT(*)
FROM demo_tx_orders_302;

COMMIT;
```

**Answer:** Structurally correct. `SET TRANSACTION` is placed before the first `SELECT`.

### Exercise 3 — Same Row Changes Between Two Reads

A opens `READ COMMITTED` and reads `stock=10`; B updates `stock=7` and commits; A reads again. What does A see?

**Answer:** A sees 7 on the second read because PostgreSQL `READ COMMITTED` acquires a fresh snapshot for each ordinary `SELECT`.

### Exercise 4 — Same Scenario Under REPEATABLE READ

A reads `stock=10` inside a `REPEATABLE READ` transaction; B commits `stock=7`; A reads again before committing.

**Answer:** A still sees 10 from its stable snapshot; a new transaction after A commits will see 7.

### Exercise 5 — READ UNCOMMITTED in PostgreSQL

B writes `stock=4` without committing; A opens `READ UNCOMMITTED` and reads. Does A see the uncommitted 4?

**Answer:** No. PostgreSQL implements `READ UNCOMMITTED` identically to `READ COMMITTED`, so dirty reads do not occur.

### Exercise 6 — Phantom Read in Orders Table

A counts `status='new'` orders and gets 1; B inserts another `'new'` order and commits; A counts again. How do `READ COMMITTED` and `REPEATABLE READ` differ?

**Answer:** `READ COMMITTED` can return 2; PostgreSQL `REPEATABLE READ` continues returning 1 on its established snapshot.

### Exercise 7 — Why Is Write Skew Dangerous?

Two doctors are on call; two `REPEATABLE READ` transactions both read count=2 and each takes a different doctor off call. Can 0 doctors end up on call?

**Answer:** Yes, because the two transactions write different rows and PostgreSQL `REPEATABLE READ` does not prevent all write skew. `SERIALIZABLE` can abort one transaction to prevent non-serializable schedules.

### Exercise 8 — READ ONLY Yet SERIALIZABLE

Write a read-only transaction with serializable semantics permitted to wait for a safe snapshot in PostgreSQL.

**Answer:**

```sql
BEGIN TRANSACTION
    ISOLATION LEVEL SERIALIZABLE,
    READ ONLY,
    DEFERRABLE;

SELECT SUM(stock)
FROM demo_tx_inventory_302;

COMMIT;
```

### Exercise 9 — Does DEFERRABLE Help Every Transaction Type?

Does `BEGIN ISOLATION LEVEL READ COMMITTED, READ ONLY, DEFERRABLE;` provide the same safe-snapshot behavior as `SERIALIZABLE READ ONLY DEFERRABLE`?

**Answer:** No. In PostgreSQL, `DEFERRABLE`'s special effect applies only when the transaction is simultaneously `SERIALIZABLE` and `READ ONLY`.

### Exercise 10 — Distinguish Session and Transaction

Which connections are affected by `SET SESSION CHARACTERISTICS AS TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY;`?

**Answer:** It changes defaults for subsequent transactions **within the same session**, not other sessions. In a connection pool, reset it unless subsequent requests should inherit it.

### Exercise 11 — Error After UPDATE in a Read-Only Transaction

A executes:

```sql
BEGIN READ ONLY;
UPDATE demo_tx_inventory_302 SET stock = 20 WHERE product_id = 1;
```

What must be done to return Session A to normal?

**Answer:** DML on a regular table is rejected; run `ROLLBACK` to close the aborted transaction and start a new transaction if needed.

### Exercise 12 — Is JDBC `setReadOnly` Enough to Block Writes?

An app calls `connection.setReadOnly(true)`, yet the DB account still holds `UPDATE` permission. Is the data fully protected?

**Answer:** No. It is a driver/DBMS-dependent API request/hint; enforce proper database permissions and verify server mode. Never use it in place of a read-only account.

### Exercise 13 — Changing Isolation Mid-Transaction

A opens a transaction, reads a row, then calls `SET TRANSACTION ISOLATION LEVEL SERIALIZABLE`. Should you trust that all prior/later work is serializable?

**Answer:** No. In PostgreSQL, isolation must be set before the first read/write statement. If run with the wrong level, roll back and redo in a properly configured new transaction.

### Exercise 14 — COUNT and SUM Report in Two Statements

A runs COUNT under `READ COMMITTED`, B inserts an order and commits, A runs SUM. Can the metrics disagree?

**Answer:** Yes. The two statements can read two different snapshots. If a shared snapshot is needed, group them in `REPEATABLE READ READ ONLY` or compute both in one aggregate query when suitable.

### Exercise 15 — Transactions in a Connection Pool

A request sets `SERIALIZABLE` and `READ ONLY` and returns the connection to the pool without resetting. What can happen to the next request?

**Answer:** It may inherit unwanted isolation or read-only mode, causing write errors or extra overhead/retries. Frameworks/pools must manage and restore connection state.

### Exercise 16 — SERIALIZABLE Errors and Retries

PostgreSQL returns SQLSTATE `40001` in a money-transfer transaction. Should you simply resend `COMMIT`?

**Answer:** No. The failed transaction must be restarted, **re-reading data and re-running the entire logic** under a bounded retry policy.

### Exercise 17 — Lagging Replica

A report runs on a read replica at `SERIALIZABLE READ ONLY`, yet the replica lags 30 seconds behind the primary. Does isolation let the report see the primary's latest commits?

**Answer:** No. Isolation governs visibility and conflicts on data present on the connected DBMS instance; it does not eliminate replication lag.

### Exercise 18 — App Needing Fresh Data on Every View

A user refreshes a dashboard every 10 seconds. Should you keep one `REPEATABLE READ` transaction open from when the tab opens until it closes?

**Answer:** Usually no. It holds an old snapshot, serving stale data and causing operational overhead. Each refresh should use a short transaction—`READ COMMITTED` if queries within one refresh need not share a snapshot, or `REPEATABLE READ READ ONLY` per multi-query refresh.

### Exercise 19 — Isolation in SQL Server

A team uses SQL Server with `READ_COMMITTED_SNAPSHOT` enabled. Can they assume all `READ COMMITTED` behaviors match PostgreSQL identically?

**Answer:** No. SQL Server uses row versioning or locking depending on configuration; transactions, locks, and reads differ in details. Check your exact DBMS and settings.

### Exercise 20 — Choosing the Right Configuration

An end-of-day report runs three SELECTs on the same PostgreSQL database requiring point-in-time consistency, no writes, and no serializable invariants against concurrent read–write anomalies. What starting configuration should you choose?

**Suggested answer:**

```sql
BEGIN TRANSACTION
    ISOLATION LEVEL REPEATABLE READ,
    READ ONLY;

-- Three report SELECT queries.

COMMIT;
```

If only a single SELECT is needed, `READ COMMITTED` suffices; if serializable guarantees against read–write interactions are needed and startup delay is acceptable, consider `SERIALIZABLE READ ONLY DEFERRABLE`.

## 22. Checklist for Configuring Isolation Levels and Read-Only Mode

1. **Identify which statements belong in the transaction.** One SELECT, or multiple queries needing one snapshot?
2. **Separate the two goals:** what read consistency is needed, and should writes be disallowed?
3. **Verify DBMS, version, and configuration.** `READ COMMITTED`, `REPEATABLE READ`, and snapshots vary across engines.
4. **Set modes before the first SQL statement.** Never change isolation after reading/writing expecting earlier queries to upgrade.
5. **Know when the snapshot is taken.** In PostgreSQL `REPEATABLE READ`, this is not necessarily at `BEGIN`.
6. **Understand concurrency anomalies:** dirty read, non-repeatable read, phantom, lost update, write skew.
7. **For multi-row invariants, evaluate `SERIALIZABLE` or explicit locking/constraints.**
8. **Prepare whole-transaction retries** for serialization/deadlock failures, with bounded attempts and backoff.
9. **Never replace authorization with `READ ONLY`.** Use read-only roles, RLS, and proper access policies.
10. **If choosing `SERIALIZABLE READ ONLY DEFERRABLE`, accept potential startup wait for a safe snapshot.**
11. **Do not keep transactions open longer than needed.** Avoid holding snapshots/locks across user think time.
12. **Check driver/tool autocommit behavior.** Multiple SELECTs could be running in separate transactions.
13. **Reset session state in connection pools.** Isolation/read-only/session settings must not leak across requests.
14. **Distinguish consistent snapshots from latest data.** Replicas may lag; old snapshots do not auto-refresh from primary.
15. **Control query cost.** `READ ONLY` does not prevent heavy load, read locks, or memory usage.
16. **Test with two genuinely separate sessions.** Observe `BEGIN`, `SELECT`, `COMMIT`, and `ROLLBACK` milestones.
17. **Cleanly end transactions after errors.** PostgreSQL requires `ROLLBACK` before continuing.
18. **Verify results against business rules.** High isolation does not fix flawed checks or inconsistent source data.

## 23. Summary

**Isolation level governs how a transaction observes and interacts with other transactions; `READ ONLY` mode governs which write operations are allowed—it neither freezes a snapshot by itself nor replaces database permissions.**

In PostgreSQL, `READ COMMITTED` suits short operations needing fresh commits per statement; `REPEATABLE READ READ ONLY` is a practical choice for multi-query reports over one snapshot; `SERIALIZABLE` fits workflows preventing non-serializable read/write schedules when the app supports retries; and `SERIALIZABLE READ ONLY DEFERRABLE` helps reports that can wait initially for a safe snapshot.

Good design sets transaction modes **before querying**, keeps transactions short, handles errors and retries carefully, enforces real access permissions, and verifies actual behavior on the target DBMS.
