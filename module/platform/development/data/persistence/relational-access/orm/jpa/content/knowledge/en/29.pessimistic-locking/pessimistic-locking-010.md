# Verifying Locking Behavior on the Target Database Management System

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** Pessimistic Locking

When programming with the Java Persistence API (JPA), you can request pessimistic locking via `LockModeType.PESSIMISTIC_READ`, `PESSIMISTIC_WRITE`, or `PESSIMISTIC_FORCE_INCREMENT`. Those APIs express **the intent to synchronize competing transactions**, yet they do not mean every database management system (DBMS), JDBC driver, and JPA provider will emit the exact same SQL, wait for locks for the same duration, lock the exact same scope, or throw the exact same exception.

For example, locking a row with `SELECT ... FOR UPDATE` in PostgreSQL differs from executing locking hints in SQL Server. MySQL/InnoDB can lock entire index ranges in certain range queries; on a database using MVCC, a normal `SELECT` can read a committed version while another transaction holds an update lock **without** blocking. On one provider, `PESSIMISTIC_READ` may use a shared lock; on another, it may escalate to a stronger lock when the database lacks the required shared-lock type.

Therefore, the engineering question should not only be:

> "In JPA, what does `PESSIMISTIC_WRITE` mean?"

It must also be:

> "On the application's **actual DBMS, version, isolation level, JDBC driver, JPA provider, and SQL dialect**, which operations block, for how long, how do they terminate, and how can we measure it with evidence?"

This lesson presents a repeatable verification method: prepare data and transactions, create controlled contention, observe SQL and waiting sessions, classify outcomes, and record design decisions. Examples use **Jakarta Persistence** (`jakarta.persistence.*`). In legacy JPA projects using `javax.persistence.*`, package/hint prefixes differ; stay consistent with the deployed version.

---

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish the standard JPA meanings of `PESSIMISTIC_READ`, `PESSIMISTIC_WRITE`, and `PESSIMISTIC_FORCE_INCREMENT`.
2. Identify environmental factors determining lock behavior: DBMS, engine, isolation, driver, provider, dialect, transaction manager, pool, and versions.
3. Write concrete verification hypotheses instead of relying on annotation names.
4. Set up **two real transactions on two separate connections/EntityManagers** to create contention.
5. Identify start time, lock acquisition time, commit/rollback time, and lock release time.
6. Distinguish blocking, lock timeouts, statement timeouts, connection timeouts, and deadlocks.
7. Inspect provider-generated SQL and cross-check with the DBMS.
8. Perform manual SQL session experiments with `SELECT ... FOR UPDATE`/shared locking when appropriate.
9. Use diagnostic tools for PostgreSQL, MySQL/InnoDB, SQL Server, and Oracle appropriately.
10. Understand the effects of `READ COMMITTED`, `REPEATABLE READ`, `SERIALIZABLE`, and MVCC.
11. Verify transaction boundary behavior: `flush` does not release locks; `commit`/`rollback` typically end transaction-held locks.
12. Test the reliability of the `jakarta.persistence.lock.timeout` hint and distinguish it from `jakarta.persistence.query.timeout`.
13. Classify `LockTimeoutException`, `PessimisticLockException`, deadlock errors, and provider/framework wrappers.
14. Verify `PESSIMISTIC_FORCE_INCREMENT` with `@Version` entities.
15. Recognize that locking **an existing row** does not automatically protect **every conditional result set** from phantom inserts.
16. Test the effects of indexes, query ranges, joins, foreign keys, provider follow-on locking, and lock escalation.
17. Design concurrency tests with two `EntityManager`s, latches, and DB observation methods.
18. Record a **verification report** thorough enough for the team to reproduce on a production-target database.

## 2. What does "verifying locking behavior" actually verify?

Lock verification does not merely confirm a Java call runs without error.

At least six questions must be answered:

1. **Who holds the lock?** Which transaction/connection locked the row or key?
2. **Who is competing?** Is the second transaction running a plain `SELECT`, `SELECT FOR UPDATE`, `UPDATE`, `DELETE`, or `INSERT`?
3. **What is protected?** One primary-key row, multiple rows, an index range/gap, or another object?
4. **Does it wait?** If waiting, what wait reason does the DBMS report and for how long?
5. **How does it finish?** Acquires lock after A commits, timeout, deadlock victim, exception, or succeeds immediately?
6. **What does the application see?** SQL, Java exceptions, transaction state, affected row counts, and entity state.

A result like "B took 1.5 seconds" is **not enough** to conclude B waited on a row lock. Delay can come from thread scheduling, pool exhaustion, network, GC, query plans, I/O, or server load. Always cross-check against **database blocking session/lock wait diagnostics**.

### 2.1. Inspect layer by layer

```text
Java business service
        |
        v
JPA API / EntityManager
        |
        v
Provider (Hibernate, EclipseLink, ...)
        |
        v
SQL dialect / JDBC driver
        |
        v
Database transaction / isolation
        |
        v
Lock manager / MVCC / index structures
        |
        v
Blocking, timeout, deadlock, commit/rollback
```

Even if Java code stays identical, changing only dialect/provider or isolation can change generated SQL and outcomes.

### 2.2. "Target DBMS" is a specific configuration

Document clearly:

| Component | Example details to record |
|---|---|
| Database | PostgreSQL / MySQL / SQL Server / Oracle |
| Database version | Major/minor version tested |
| Storage engine | E.g., InnoDB for MySQL |
| Isolation level | `READ COMMITTED`, `REPEATABLE READ`, ... |
| JDBC driver | Name and version |
| JPA provider | Hibernate ORM/EclipseLink + version |
| SQL dialect | Exact dialect selected |
| Connection pool | HikariCP or equivalent + size |
| Transaction model | `RESOURCE_LOCAL` / JTA / Spring-managed |
| Lock mode | `PESSIMISTIC_READ` / `WRITE` / `FORCE_INCREMENT` |
| Lock timeout | JPA hint and DB/session settings |
| Query path | `find`, JPQL `setLockMode`, Criteria, or native SQL |
| Cache/enhancement | First-level/second-level cache, bytecode enhancement |
| Schema/index | PK, foreign keys, indexes, filter predicates |
| Test environment | Data size, resource limits, topology |

Do not document "verified on PostgreSQL" if you only ran H2 in PostgreSQL compatibility mode. H2 helps for lightweight tests, yet **never replaces integration tests on the target DBMS**.

---

## 3. LockModeType under the Jakarta Persistence standard

Imports:

```java
import jakarta.persistence.LockModeType;
```

Relevant modes:

| LockModeType | JPA-level intent | What to measure on DBMS |
|---|---|---|
| `PESSIMISTIC_READ` | Use pessimistic locking to protect read data, preventing dirty/non-repeatable reads per contract; may use shared lock or stronger | Does it block other writers? Other locking readers? What is the SQL? |
| `PESSIMISTIC_WRITE` | Request pessimistic lock for updates, preventing conflicting writes | How do competing UPDATE/DELETE/locking writers wait? |
| `PESSIMISTIC_FORCE_INCREMENT` | Pessimistic lock and increment version on `@Version` entities per standard semantics | Is there a version UPDATE SQL? At which stage does version change? |
| `OPTIMISTIC` | Check version at transaction completion, unlike locking rows on read | Do not use for `PESSIMISTIC` conclusions |
| `OPTIMISTIC_FORCE_INCREMENT` | Optimistic version increment | Distinguish from pessimistic locking |
| `NONE` | No special lock requested via that API | Database still takes transaction/statement locks per operation |

### 3.1. PESSIMISTIC_READ does not always emit "FOR SHARE" SQL

If the DBMS/provider does not support the corresponding shared lock type, the provider may use an exclusive/stronger lock to satisfy the standard intent. Therefore:

- Do not claim every DBMS lets two `PESSIMISTIC_READ` transactions read concurrently.
- Do not infer SQL from the enum name.
- Test **read–read**, **read–write**, and **write–read locking** on the real stack.

### 3.2. PESSIMISTIC_WRITE does not always block plain SELECTs

With MVCC, an ordinary `SELECT` can typically read the committed version while another transaction holds a row lock to update. A competing `SELECT ... FOR UPDATE` or `UPDATE` is the scenario where waiting is readily observable.

Do not treat "plain SELECT did not block" as proof that `PESSIMISTIC_WRITE` failed. Use a **competing transaction suited to the lock type**.

### 3.3. PESSIMISTIC_FORCE_INCREMENT requires @Version

For example, an entity with `@Version Long version`. The provider may increment the version via SQL update during lock acquisition/flush/transaction; the exact timing should be observed. This lock type is useful when marking an entity as touched and forcing older optimistic transactions to fail revalidation.

Do not test on an unversioned entity expecting identical behavior across providers. Check mapping and standard/provider support.

---

## 4. Designing a reproducible experiment

Instead of starting with a large business graph, use a simple table.

### 4.1. The wallets table

Illustrative SQL; auto-generated key syntax depends on the DBMS:

```sql
CREATE TABLE wallets (
    id BIGINT PRIMARY KEY,
    owner_name VARCHAR(120) NOT NULL,
    balance DECIMAL(19, 2) NOT NULL,
    version BIGINT NOT NULL
);

INSERT INTO wallets (id, owner_name, balance, version)
VALUES
    (1, 'Alice', 100.00, 0),
    (2, 'Bob',   200.00, 0);
```

Fixed IDs are used because the lesson's focus is **locking**, not primary-key generation. The table must be created on the **target database**, not tested solely on an in-memory database.

### 4.2. Jakarta Persistence entity

```java
package demo.locklab;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "wallets")
public class Wallet {

    @Id
    private Long id;

    @Column(name = "owner_name", nullable = false)
    private String ownerName;

    @Column(name = "balance", nullable = false, precision = 19, scale = 2)
    private BigDecimal balance;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected Wallet() {
        // JPA
    }

    public Long getId() {
        return id;
    }

    public BigDecimal getBalance() {
        return balance;
    }

    public Long getVersion() {
        return version;
    }

    public void credit(BigDecimal amount) {
        Objects.requireNonNull(amount, "amount");
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException(
                "amount must be positive");
        }
        balance = balance.add(amount);
    }
}
```

`version` helps verify `PESSIMISTIC_FORCE_INCREMENT` or optimistic version conflicts, yet is not required to illustrate every `PESSIMISTIC_WRITE` case.

### 4.3. Test data must be reset

Each scenario should start with:

```text
wallet#1: balance=100.00, version=0
wallet#2: balance=200.00, version=0
```

If scenarios continuously mutate balance/version without resetting, final conclusions can drift. Reset in a separate transaction before tests, **never reset while a transaction still holds locks**, and record expected post-commit/post-rollback states.

### 4.4. Do not test long blocking in production

These examples intentionally keep transactions open. Run them on authorized test/staging databases using a dedicated table and safe timeouts. In production, holding locks or inducing deadlocks impacts live users; to investigate production, use metrics, log analysis, and approved observation plans.

---

## 5. Experiment matrix to prepare

A thorough verification covers multiple A/B pairs, not just one trial:

| Scenario | Transaction A | Transaction B | What to observe |
|---|---|---|---|
| W/W | Lock `wallet#1` `WRITE`, hold transaction | Lock `wallet#1` `WRITE` | Does B wait, time out, or fail? |
| W/UPDATE | `WRITE` `wallet#1` | `UPDATE wallets SET ... WHERE id=1` | Does B's UPDATE wait for A? |
| W/plain SELECT | `WRITE` `wallet#1` then uncommitted update | Unlocked `SELECT` | Does it read committed data? Does it block? |
| R/R | `READ` `wallet#1` | `READ` `wallet#1` | Do shared locks coexist? |
| R/W | `READ` `wallet#1` | `WRITE` `wallet#1` | Does writer wait for reader? |
| W/R | `WRITE` `wallet#1` | `READ` `wallet#1` | Does locking reader wait? |
| W/different row | `WRITE` `wallet#1` | `WRITE` `wallet#2` | Any unexpected contention? |
| Rollback | `WRITE` + `UPDATE` `wallet#1` | Wait on `WRITE` `wallet#1` | After rollback, what does B see? |
| Force version | `FORCE_INCREMENT` `wallet#1` | Read version after commit | Did version increment? |
| Deadlock | Lock `#1` then `#2` | Lock `#2` then `#1` | How does DB detect and handle it? |
| Range | Lock wallets matching condition | `INSERT` a new matching wallet | Any gap/range/phantom behavior? |
| No-wait | `WRITE` `wallet#1` held long | Lock with wait=0/nowait | Fast fail or hint ignored? |

**Do not treat all expected outcomes in the table as fixed across every DBMS.** Actual results must be recorded for your target environment.

---

## 6. Test protocol: two sessions, two transactions

The easiest manual experiment to verify consists of:

```text
SQL Session A / Connection A         SQL Session B / Connection B
-----------------------------        ----------------------------
BEGIN                                BEGIN
SELECT ... FOR UPDATE wallet#1       SELECT ... FOR UPDATE wallet#1
(keep transaction open)              (waits or times out)
       |
       +-- [Third observer reads lock state]
       |
COMMIT / ROLLBACK                    B proceeds or throws exception
                                     COMMIT / ROLLBACK
```

### 6.1. Why must there be two real connections?

If you use **the same `EntityManager`** for two sequential operations, you run in the same persistence context/transaction in a way that fails to create real contention. If a connection pool has size 1 and request B fails to borrow a connection, B waits on the **pool**, not a row lock.

To verify row lock contention, you need:

- Two independent transactions.
- Two concurrent physical database connections (or two DB sessions).
- A separate observer if querying blocker state while B waits.
- Never access one `EntityManager` from multiple threads concurrently, as `EntityManager` is not thread-safe.

### 6.2. Why must A hold the transaction open?

Many transaction-level locks are held until `COMMIT` or `ROLLBACK`. If A commits immediately after `SELECT FOR UPDATE` before B starts, B acquires the lock instantaneously and the test fails to reproduce contention.

In tests, A should pause at a **barrier/latch** after acquiring the lock and before committing, waiting for the observer/B to attempt the lock.

### 6.3. Timeline timestamps

Record at least:

```text
T0: A begins transaction
T1: A reports lock acquired
T2: B begins transaction
T3: B attempts competing operation
T4: DB observer confirms waiting/blocker
T5: A commits or rolls back
T6: B acquires lock or throws exception
T7: B commits or rolls back
```

Do not equate **"thread B started"** with **"B reached the database and is waiting on a row lock."** DB/session evidence is required to confirm T4.

---

## 7. Manual verification on PostgreSQL

PostgreSQL provides `SELECT ... FOR UPDATE` for row-level locking while a transaction stays open. Examples below assume the `wallets` table exists.

### 7.1. Session A holds a WRITE lock

Open SQL window A:

```sql
BEGIN;

SELECT id, balance, version
FROM wallets
WHERE id = 1
FOR UPDATE;

UPDATE wallets
SET balance = balance + 10,
    version = version + 1
WHERE id = 1;

-- Keep transaction open: no COMMIT/ROLLBACK yet.
```

Row #1 is locked by transaction A for updating. The uncommitted new balance is not what other sessions will see.

### 7.2. Session B attempts a WRITE lock

Open a separate SQL window B:

```sql
BEGIN;

SELECT id, balance, version
FROM wallets
WHERE id = 1
FOR UPDATE;

-- Observe: statement may wait for A to release lock.
```

Before A commits/rolls back, B stays in a waiting state.

### 7.3. Letting B proceed

Return to session A:

```sql
COMMIT;
```

B can acquire the lock after A commits and, under appropriate isolation (such as `READ COMMITTED`), observe the updated record. Then finish B:

```sql
COMMIT;
```

Do not accidentally leave B holding the lock afterward.

### 7.4. Testing rollback

Reset test data on the DB. Repeat A's lock and UPDATE, replacing `COMMIT` with:

```sql
ROLLBACK;
```

A's uncommitted write is undone; B can proceed per current visibility/isolation. Record final balance/version in a new session.

### 7.5. Do not assume plain SELECT must block

In a session C:

```sql
SELECT id, balance, version
FROM wallets
WHERE id = 1;
```

In common MVCC environments, plain SELECT reads previously committed data without waiting like a locking read (`FOR UPDATE`). If it does not wait, that is **not proof A failed to lock**. A competing locking query or UPDATE is the proper control test.

---

## 8. Observing waiting sessions on PostgreSQL

Use `pg_stat_activity` and `pg_blocking_pids` (requires appropriate privileges):

```sql
SELECT
    a.pid,
    a.usename,
    a.state,
    a.wait_event_type,
    a.wait_event,
    pg_blocking_pids(a.pid) AS blocking_pids,
    left(a.query, 160) AS query_preview
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
ORDER BY a.pid;
```

Goals:

- Identify waiting session B's PID.
- Identify blocker A's PID via `pg_blocking_pids`.
- Inspect `wait_event_type` and `wait_event`.
- Correlate with the executing query.

### 8.1. pg_locks is a helper tool, not a simple map of every row

```sql
SELECT
    pid,
    locktype,
    mode,
    granted,
    relation::regclass AS relation_name,
    transactionid
FROM pg_locks
WHERE pid IN (:pid_a, :pid_b)
ORDER BY pid, granted, locktype, mode;
```

Replace `:pid_a`/`:pid_b` with actual PIDs or bind parameters in your SQL client. In PostgreSQL, row-level contention can manifest as waiting on a transaction ID and other lock entries, rather than **every row lock appearing directly as one human-readable row in `pg_locks`**.

Therefore, combine `pg_blocking_pids`, `pg_stat_activity`, `pg_locks`, and actual SQL. Do not draw conclusions merely because you don't see a "tuple lock" row.

### 8.2. Timeout defined by PostgreSQL session

In session B, test:

```sql
BEGIN;
SET LOCAL lock_timeout = '2s';

SELECT *
FROM wallets
WHERE id = 1
FOR UPDATE;

-- If A holds lock past limit, receives lock timeout.
```

After a statement error inside a PostgreSQL transaction, the transaction enters an aborted state and normally needs:

```sql
ROLLBACK;
```

This is a **database-level** timeout via PostgreSQL commands; it does not mean a JPA lock timeout hint is translated by every provider into `SET LOCAL lock_timeout`.

### 8.3. NOWAIT and SKIP LOCKED

PostgreSQL has vendor SQL syntax:

```sql
SELECT *
FROM wallets
WHERE id = 1
FOR UPDATE NOWAIT;
```

or:

```sql
SELECT *
FROM wallets
WHERE id = 1
FOR UPDATE SKIP LOCKED;
```

Distinct meanings:

- `NOWAIT`: do not wait on incompatible locks; can error immediately.
- `SKIP LOCKED`: skip rows whose locks cannot be immediately acquired; useful for certain queue-consumer patterns, though it does not represent a complete snapshot of all matching rows.

This is a DBMS-supported SQL feature, **not standard JPQL syntax applying identically across all providers**.

---

## 9. PESSIMISTIC_READ on PostgreSQL

An additional experiment using `FOR SHARE`:

Session A:

```sql
BEGIN;

SELECT *
FROM wallets
WHERE id = 1
FOR SHARE;

-- Hold transaction.
```

Session B:

```sql
BEGIN;

SELECT *
FROM wallets
WHERE id = 1
FOR SHARE;
```

Multiple shared row locks can be compatible with each other. Yet if B runs `FOR UPDATE` or `UPDATE` on the same row, it may have to wait.

### 9.1. Does JPA READ necessarily emit FOR SHARE?

No. Enable SQL logging and run:

```java
em.find(
    Wallet.class,
    1L,
    LockModeType.PESSIMISTIC_READ
);
```

to inspect whether the provider/dialect actually emits `FOR SHARE` or another mechanism. Manual SQL experiments establish **database characteristics**; they do not prove how a JPA provider maps enums.

### 9.2. PostgreSQL has additional row-lock strengths

PostgreSQL also has `FOR NO KEY UPDATE` and `FOR KEY SHARE` in certain contexts. They do not map one-to-one to every JPA `LockModeType`. In particular, UPDATEs not modifying key columns can use different lock strengths at the DB level. When verifying foreign-key and key/non-key update locks in detail, read actual SQL and understand the compatibility matrix of your PostgreSQL version.

---

## 10. MySQL/InnoDB: testing locking reads in real transactions

In MySQL using InnoDB, row locks are bound to transactions. **Autocommit** is especially critical: if each statement runs in its own transaction and commits immediately, locks are released too quickly to observe contention.

### 10.1. Session A

```sql
START TRANSACTION;

SELECT id, balance, version
FROM wallets
WHERE id = 1
FOR UPDATE;

UPDATE wallets
SET balance = balance + 10,
    version = version + 1
WHERE id = 1;

-- Not COMMITted yet.
```

### 10.2. Session B

```sql
START TRANSACTION;

SELECT id, balance, version
FROM wallets
WHERE id = 1
FOR UPDATE;

-- Observe lock wait state.
```

Finish A with `COMMIT` or `ROLLBACK` so B proceeds or fails per session settings.

### 10.3. Lock wait timeout

A test session can use:

```sql
SET SESSION innodb_lock_wait_timeout = 3;

START TRANSACTION;

SELECT *
FROM wallets
WHERE id = 1
FOR UPDATE;
```

On timeout, InnoDB reports a lock wait timeout error (with an engine/driver-specific error code). Do not assume the entire transaction automatically rolled back under every configuration: **statement timeout and transaction rollback are not synonymous**. For clean test teardown:

```sql
ROLLBACK;
```

### 10.4. PESSIMISTIC_READ on MySQL

MySQL/InnoDB has shared locking reads, such as `FOR SHARE` syntax on supporting versions (older versions used different syntax). Providers may emit matching SQL or stronger locks; verify the generated SQL.

### 10.5. REPEATABLE READ and gap/next-key locking

In MySQL/InnoDB, under certain isolation levels, **range/index** search predicates can acquire **next-key/gap locks**, blocking not only updates to existing rows but also inserts into the index gap.

Conceptual example:

```sql
START TRANSACTION;

SELECT *
FROM wallets
WHERE id BETWEEN 10 AND 20
FOR UPDATE;
```

Transaction B attempting to INSERT an ID in that range may be affected depending on:

- Isolation level.
- Index used.
- Query plan.
- Range predicate.
- Exact locks InnoDB acquires.
- Whether it is a unique lookup of one specific row.

Do not take the behavior of `WHERE id = 1` and assume the same for `WHERE id BETWEEN 10 AND 20`. That is **a distinct scenario** requiring independent measurement.

---

## 11. Observing locks on MySQL/InnoDB

On suitable MySQL 8 versions, Performance Schema tables are useful:

```sql
SELECT *
FROM performance_schema.data_lock_waits;
```

```sql
SELECT
    ENGINE,
    ENGINE_LOCK_ID,
    ENGINE_TRANSACTION_ID,
    OBJECT_SCHEMA,
    OBJECT_NAME,
    INDEX_NAME,
    LOCK_TYPE,
    LOCK_MODE,
    LOCK_STATUS,
    LOCK_DATA
FROM performance_schema.data_locks
WHERE OBJECT_NAME = 'wallets';
```

Correlate requesting/blocking lock IDs in `data_lock_waits` with `data_locks`. Some MySQL-compatible systems have different diagnostic views or schemas; do not assume these queries work verbatim on every MariaDB version.

### 11.1. Inspecting InnoDB transactions

You can use InnoDB diagnostic views and `SHOW ENGINE INNODB STATUS` to analyze lock waits/deadlocks:

```sql
SHOW ENGINE INNODB STATUS;
```

Output can be large and privileges restricted. For deadlocks, InnoDB typically retains only the most recent deadlock; do not treat it as an unlimited log of all deadlocks.

### 11.2. Do not blame JPA when the connection pool lacks connections

If thread B lacks a JDBC connection because `poolSize = 1`, MySQL will **not** show B as a DB session waiting on a row lock. Check pool active/pending/timeout metrics before diagnosing lock contention.

### 11.3. Isolation level must be measured

A common InnoDB default is `REPEATABLE READ`, yet never assume that holds in every environment. Record the actual session value and check whether code/frameworks override isolation. Changing isolation alters lock scope and range-scan behavior.

---

## 12. SQL Server: do not assume FOR UPDATE syntax

SQL Server uses a different locking model and table hints from PostgreSQL/MySQL. Do not copy:

```sql
SELECT ... FOR UPDATE;
```

into SQL Server as universal syntax.

In a test, use appropriate SQL Server table hints, e.g.:

Session A:

```sql
BEGIN TRANSACTION;

SELECT id, balance, version
FROM dbo.wallets WITH (UPDLOCK, ROWLOCK)
WHERE id = 1;

-- Hold transaction open.
```

Session B:

```sql
BEGIN TRANSACTION;

SELECT id, balance, version
FROM dbo.wallets WITH (UPDLOCK, ROWLOCK)
WHERE id = 1;

-- Observe blocking/wait.
```

Afterward, remember:

```sql
COMMIT TRANSACTION;
```

or:

```sql
ROLLBACK TRANSACTION;
```

### 12.1. Hints do not guarantee a single row lock

`ROWLOCK` is a hint, not a promise the database locks strictly one row in every situation. SQL Server can take key/page/table locks depending on plan, index, memory, lock escalation, isolation, and constraints. `UPDLOCK` carries update-oriented locking semantics; it is not a "1:1 translation" for every JPA `PESSIMISTIC_WRITE` request.

### 12.2. READ_COMMITTED_SNAPSHOT affects plain SELECTs

When SQL Server enables row-versioning options like `READ_COMMITTED_SNAPSHOT`, a plain SELECT under `READ COMMITTED` can read row versions instead of waiting on exclusive row locks as in classic locking `READ COMMITTED`. This affects conclusions from `W/plain SELECT` tests.

### 12.3. Observing waiting sessions

Diagnostic examples:

```sql
SELECT
    session_id,
    blocking_session_id,
    wait_type,
    wait_time,
    wait_resource
FROM sys.dm_exec_requests
WHERE blocking_session_id <> 0;
```

```sql
SELECT
    request_session_id,
    resource_type,
    request_mode,
    request_status,
    resource_associated_entity_id
FROM sys.dm_tran_locks
ORDER BY request_session_id;
```

DMVs require permissions and often show unrelated server activity. Filter further by session IDs or database to avoid misidentifying blockers.

### 12.4. SQL Server deadlocks/timeouts

SQL Server detects deadlocks and chooses a victim; JDBC/JPA exceptions may be wrapped. Lock timeouts can also be configured at session level via vendor-specific statements, distinct from query/connection timeouts. Record the actual SQL Server/JDBC error code instead of guessing the JPA exception from the error name.

---

## 13. Oracle Database: FOR UPDATE, WAIT, and NOWAIT

Oracle supports locking clauses with its own variants.

Session A:

```sql
-- Transaction begins per Oracle session mechanism.
SELECT id, balance, version
FROM wallets
WHERE id = 1
FOR UPDATE;

UPDATE wallets
SET balance = balance + 10,
    version = version + 1
WHERE id = 1;

-- Hold transaction until COMMIT/ROLLBACK.
```

Session B:

```sql
SELECT id, balance, version
FROM wallets
WHERE id = 1
FOR UPDATE WAIT 3;
```

Or without waiting:

```sql
SELECT id, balance, version
FROM wallets
WHERE id = 1
FOR UPDATE NOWAIT;
```

After testing, commit/roll back each session.

### 13.1. Checking wait/blocking in Oracle

Depending on privileges:

```sql
SELECT
    sid,
    serial#,
    username,
    blocking_session,
    event,
    seconds_in_wait
FROM v$session
WHERE blocking_session IS NOT NULL;
```

Views like `v$locked_object` help analyze locked objects, though one view should not be treated as a full list of row locks with specific primary keys.

### 13.2. Do not confuse raw SQL with JPA mapping

Oracle has multiple syntax variants: `FOR UPDATE`, `WAIT`, `NOWAIT`, `SKIP LOCKED`. The JPA provider/dialect decides which SQL to emit when the app uses `PESSIMISTIC_WRITE` and hints. Native SQL succeeding **is not enough** to prove `EntityManager.find(..., PESSIMISTIC_WRITE)` emits the exact same clause.

### 13.3. Classifying Oracle errors

Lock busy, timeout, and deadlock errors have distinct Oracle error codes that Hibernate/frameworks may map to different exceptions. Record at least DB error code, SQLState if present, root cause, and transaction disposition.

---

## 14. DBMS difference matrix: at what level should you conclude?

| Aspect | PostgreSQL | MySQL/InnoDB | SQL Server | Oracle |
|---|---|---|---|---|
| Write-locking SQL example | `FOR UPDATE` | `FOR UPDATE` | Hints like `UPDLOCK` | `FOR UPDATE` |
| Read/shared locking example | `FOR SHARE` | `FOR SHARE` on supporting versions | Specific hints/lock modes | Specific mechanisms, no 1:1 assumption |
| MVCC/row versioning | Yes | Yes | Depends on isolation/RCSI | Consistent-read mechanism |
| Range/gap effects | Check isolation/predicate | Next-key/gap per isolation/index | Key-range per isolation/hints | Depends on isolation/SQL |
| Common diagnostics | `pg_stat_activity`, `pg_locks` | Performance Schema | DMVs | `v$session`/views |
| Statement lock timeout | Dedicated setting | Dedicated InnoDB setting | Dedicated session setting | Dedicated `WAIT`/`NOWAIT` clauses |
| SQL generated by JPA | Must observe | Must observe | Must observe | Must observe |

This table is only a **map of what to test**. Never use it to claim all versions behave identically. Saying "verified on PostgreSQL 16, READ COMMITTED, Hibernate 6.x, JDBC driver Y" is a properly scoped conclusion; changing any component requires re-evaluation.

---

## 15. JPA: acquiring locks with EntityManager.find

Example using `RESOURCE_LOCAL` with application-managed transactions:

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();
    tx.begin();

    try {
        Wallet wallet = em.find(
            Wallet.class,
            1L,
            LockModeType.PESSIMISTIC_WRITE
        );

        if (wallet == null) {
            throw new IllegalStateException("Wallet not found");
        }

        wallet.credit(new BigDecimal("10.00"));

        // Can flush to observe UPDATE SQL;
        // still not COMMIT.
        em.flush();

        tx.commit();
    } catch (RuntimeException failure) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw failure;
    }
} finally {
    em.close();
}
```

Imports:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.LockModeType;
import java.math.BigDecimal;
```

### 15.1. Locks must be requested inside a valid transaction

`PESSIMISTIC_WRITE` normally requires an active transaction. Calling it outside a valid transaction context can cause the provider to throw `TransactionRequiredException` or another exception per API contract.

Never omit transactions in a test and interpret the result as meaningful DB row-lock behavior.

### 15.2. find may emit SELECT + lock, or another strategy

The provider may emit SQL like:

```sql
SELECT ...
FROM wallets
WHERE id = ?
FOR UPDATE;
```

yet exact generation depends on provider/dialect and database. Enable logging to see whether `FOR UPDATE`, locking hints, follow-on lock SQL, or other adjustments are emitted.

### 15.3. Do not trust already-cached entity state

If `Wallet#1` is already in the persistence context before calling `find` with a lock mode, the provider may not need a regular initial SELECT, yet must still satisfy the lock request per semantics. For clean SQL experiments, use a **fresh `EntityManager` per transaction** to avoid first-level cache interference during observation.

### 15.4. flush does not release row locks

`em.flush()` syncs pending changes to the DB inside the transaction. It is **not commit** and does not automatically release transaction-held locks. To verify, keep A open after flush and have B try to lock/UPDATE the same row.

---

## 16. JPQL query.setLockMode

Not just `find`—you can attach lock modes to queries:

```java
List<Wallet> wallets = em.createQuery(
    """
    SELECT w
    FROM Wallet w
    WHERE w.id IN :ids
    ORDER BY w.id
    """,
    Wallet.class)
    .setParameter("ids", List.of(1L, 2L))
    .setLockMode(LockModeType.PESSIMISTIC_WRITE)
    .getResultList();
```

### 16.1. SQL may differ with JOIN, DISTINCT, or pagination

If a JPQL query is complex—using `DISTINCT`, `JOIN FETCH`, `GROUP BY`, or pagination—some providers/dialects use **follow-on locking**: querying roots first and emitting separate locking SQL afterward. Some databases forbid applying `FOR UPDATE` directly to certain query shapes.

Inspect **all SQL statements**, not just the first one. Do not assume "the first query lacks `FOR UPDATE`, so no lock was acquired" when the provider emitted a subsequent locking step.

### 16.2. Query locking does not arbitrarily lock all related data

Locking `Wallet` entities in a query does not lock an unbounded object graph of related entities. Lock scope depends on locked roots, mappings, provider/dialect, lock scope hints, and actual SQL.

### 16.3. Do not put PESSIMISTIC_WRITE on a scalar count to "lock the whole table"

`SELECT COUNT(w)` returns a scalar; query lock modes mainly have semantics for selected entities. Requesting row locks on an aggregate-only query may be invalid or provider-dependent. If business logic must serialize a set of records, identify the **specific rows** needing locks and use a matching transaction strategy.

---

## 17. Verifying with two EntityManagers and two threads

A meaningful JPA test must use two independent `EntityManager`s, ideally on two active JDBC connections. The following is a **controlled illustrative harness** for `RESOURCE_LOCAL`. It does not concurrently mutate the same `EntityManager` from multiple threads.

```java
package demo.locklab;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.LockModeType;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class PessimisticLockProbe {

    private final EntityManagerFactory emf;

    public PessimisticLockProbe(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public void run(long walletId) throws Exception {
        CountDownLatch aLocked = new CountDownLatch(1);
        CountDownLatch releaseA = new CountDownLatch(1);
        CountDownLatch bAboutToLock = new CountDownLatch(1);

        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Future<?> a = pool.submit(() -> {
                EntityManager em = emf.createEntityManager();
                EntityTransaction tx = em.getTransaction();

                try {
                    tx.begin();

                    Wallet w = em.find(
                        Wallet.class, walletId,
                        LockModeType.PESSIMISTIC_WRITE
                    );
                    if (w == null) {
                        throw new IllegalStateException("No wallet");
                    }

                    System.out.println("A acquired lock");
                    aLocked.countDown();

                    if (!releaseA.await(30, TimeUnit.SECONDS)) {
                        throw new IllegalStateException(
                            "A release not signaled");
                    }

                    tx.commit();
                    System.out.println("A committed");
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new RuntimeException(e);
                } finally {
                    if (tx.isActive()) {
                        tx.rollback();
                    }
                    em.close();
                }
            });

            Future<Long> b = pool.submit(() -> {
                if (!aLocked.await(10, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "A did not acquire lock");
                }

                EntityManager em = emf.createEntityManager();
                EntityTransaction tx = em.getTransaction();

                try {
                    tx.begin();

                    bAboutToLock.countDown();

                    long started = System.nanoTime();

                    Wallet w = em.find(
                        Wallet.class, walletId,
                        LockModeType.PESSIMISTIC_WRITE
                    );
                    if (w == null) {
                        throw new IllegalStateException("No wallet");
                    }

                    long elapsedNanos =
                        System.nanoTime() - started;

                    tx.commit();

                    return TimeUnit.NANOSECONDS
                        .toMillis(elapsedNanos);
                } finally {
                    if (tx.isActive()) {
                        tx.rollback();
                    }
                    em.close();
                }
            });

            try {
                if (!aLocked.await(10, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "A failed to obtain lock");
                }

                if (!bAboutToLock.await(10, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "B did not start attempt");
                }

                // B is right before calling find(..., WRITE).
                // Does not yet prove B is actually waiting on DB row lock.
                try {
                    Long millis = b.get(300, TimeUnit.MILLISECONDS);
                    System.out.println(
                        "B completed before release: " + millis);
                } catch (TimeoutException expected) {
                    System.out.println(
                        "B still running; inspect DB wait view now");
                }

                // Can place a breakpoint here to
                // inspect blocking sessions via a third connection.
            } finally {
                // Even if observer throws, never forget to release A.
                releaseA.countDown();
            }

            // Collect exceptions from A/B if any.
            a.get(30, TimeUnit.SECONDS);
            Long bMillis = b.get(30, TimeUnit.SECONDS);

            System.out.println("B lock elapsed ms: " + bMillis);
        } finally {
            releaseA.countDown();
            pool.shutdownNow();
        }
    }
}
```

### 17.1. Limitations of the harness

The code intentionally uses timeouts so it **never holds A forever**. However, `b.get(300 ms)` timing out only proves B has not finished within the observation window—**not that the cause was a row lock**. B might be waiting for a connection, thread scheduling, or a different SQL statement.

To record accurately, while B is waiting inspect the DB:

- PostgreSQL: `pg_blocking_pids`/`pg_stat_activity`.
- MySQL/InnoDB: `performance_schema.data_lock_waits`.
- SQL Server: `sys.dm_exec_requests`.
- Oracle: `v$session`.

### 17.2. Ensure the pool has enough connections

If the pool has only one connection, A holds it and B waits on the pool. Before running the harness, make sure the pool permits at least **two concurrent connections**, and if running an observer in the same pool, have a third connection or use a separate SQL client.

### 17.3. Harness timeouts are not lock timeouts

`b.get(300, MILLISECONDS)` only times out the Java caller's **`Future` thread wait**. It does not cancel the SQL statement, configure DB lock wait, or roll back B. Do not confuse it with `jakarta.persistence.lock.timeout` or DB `lock_timeout`.

### 17.4. Cleanup capability

In a production-grade harness, log lifecycle events, use `finally`, bounded waits, transaction rollbacks, task cancellation on test failures, close `EntityManager`s, and kill stuck sessions. If a thread blocks inside the JDBC driver longer than Java timeouts, `shutdownNow` may not interrupt the driver call immediately. DB-side timeouts and session-kill capability in the test environment are needed.

---

## 18. Use latches to coordinate, not solely Thread.sleep

An unreliable test approach:

```java
Thread.sleep(1000);
startTransactionB();
```

does not guarantee A already acquired the lock: A can be delayed by scheduling, network, or pool contention.

Instead:

```text
A:
  begin
  lock row
  signal aLocked
  wait releaseA
  commit

B:
  wait aLocked
  begin
  attempt lock same row
  finish/throw

Observer:
  wait aLocked
  let B attempt
  inspect database
  releaseA
```

`CountDownLatch` orders **application-controlled checkpoints**. Yet a latch saying "B is about to call find" still does not prove the driver sent SQL; DB monitoring is needed to confirm actual blocked state.

### 18.1. Do not share EntityManager

Wrong:

```java
EntityManager em = emf.createEntityManager();

executor.submit(() -> em.find(Wallet.class, 1L));
executor.submit(() -> em.find(Wallet.class, 1L));
```

`EntityManager` must not be accessed concurrently as a thread-safe service. Such tests cause persistence context errors instead of verifying transaction locks.

### 18.2. Do not use the same transaction to simulate two users

Two operations in the same transaction can read/write data already locked by that transaction without creating two-transaction contention. Two real transactions are required.

---

## 19. Verifying timeout via the Jakarta Persistence hint

Hints can be passed as a map to `find`:

```java
Map<String, Object> hints = new HashMap<>();

hints.put("jakarta.persistence.lock.timeout", 2_000);

Wallet wallet = em.find(
    Wallet.class,
    1L,
    LockModeType.PESSIMISTIC_WRITE,
    hints
);
```

Or on a query:

```java
TypedQuery<Wallet> query = em.createQuery(
    "SELECT w FROM Wallet w WHERE w.id = :id",
    Wallet.class
);

query.setParameter("id", 1L);
query.setLockMode(LockModeType.PESSIMISTIC_WRITE);
query.setHint("jakarta.persistence.lock.timeout", 2_000);

Wallet wallet = query.getSingleResult();
```

### 19.1. Units and intent

The lock timeout hint in Jakarta Persistence intends to specify **lock acquisition wait time**, typically in milliseconds, with no-wait represented per API/hint semantics. However, **how providers/dialects/DBMSs support the hint varies**; unsupported hints may be ignored.

### 19.2. Test three scenarios

1. No hint passed: observe wait under DB default.
2. Hint `0`: check whether non-blocking acquisition/fast-fail works on your stack.
3. Hint `2_000`: check actual failure time and root cause.

**Do not use Hibernate results on one database to assume every provider supports strictly 2 seconds.**

### 19.3. Lock timeout vs query timeout

`jakarta.persistence.query.timeout` targets broader **query execution timeouts**; `jakarta.persistence.lock.timeout` targets **waiting on locks**. JDBC driver/network/socket timeouts and framework transaction timeouts are separate layers as well.

When an application reports a timeout, record precisely **which mechanism fired first**:

```text
B wait:
  DB lock timeout?
  JPA lock timeout hint?
  JDBC query timeout?
  Spring transaction timeout?
  Pool connection acquisition timeout?
  Network/socket timeout?
  Test Future.get(...) timeout?
```

Do not lump them all into "configured lock timeout."

### 19.4. Session-level settings can persist

If a test modifies lock timeout on a database session, reset it when returning the connection to the pool if the driver/pool does not reset it for you. A connection carrying an old session setting to a later request can corrupt subsequent tests or impact production.

---

## 20. Classifying exceptions: statement vs transaction

Exceptions commonly needing distinction:

| Type | Semantics to note |
|---|---|
| `LockTimeoutException` | Failed to acquire lock within allowed time; under JPA semantics, a statement-level failure does not necessarily mark the whole transaction for rollback |
| `PessimisticLockException` | Locking error with transaction-level rollback per JPA semantics |
| `TransactionRequiredException` | Transaction required, yet no valid transaction active |
| `OptimisticLockException` | Version check/conflict; can occur in flows combining versioning, should not be assumed a deadlock |
| `PersistenceException` or provider wrapper | Inspect root cause and SQLState/vendor code |
| Spring `DataAccessException` | Framework may translate JPA/JDBC exceptions into its own types |

### 20.1. Do not guess rollback behavior from class name alone

The DBMS may mark a transaction aborted after a statement error, or roll back only the statement leaving the transaction active depending on engine/configuration. Providers/frameworks may also mark rollback-only.

Even though JPA exception semantics distinguish statement-level and transaction-level failures, **how the real database handles a specific error must be observed**.

### 20.2. Safe RESOURCE_LOCAL cleanup pattern

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Wallet wallet = em.find(
        Wallet.class,
        1L,
        LockModeType.PESSIMISTIC_WRITE
    );

    if (wallet == null) {
        throw new IllegalStateException("Missing wallet");
    }

    wallet.credit(new BigDecimal("5.00"));
    tx.commit();
} catch (RuntimeException failure) {
    if (tx.isActive()) {
        try {
            tx.rollback();
        } catch (RuntimeException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
    }
    throw failure;
} finally {
    em.close();
}
```

For a read-only lock attempt, an application might catch `LockTimeoutException` and try another operation in the transaction if the stack allows. **Never assume** the transaction is safe to keep using after a lock error: verify DB state and rollback policy. In simple business services, rolling back and retrying a fresh unit of work is usually easier to reason about.

### 20.3. JTA/Spring-managed transactions differ from RESOURCE_LOCAL

If `EntityManager` is managed by JTA or a Spring transaction manager, do not call `em.getTransaction().begin()` as in `RESOURCE_LOCAL`. Use `@Transactional`/the appropriate transaction manager; exception handling and rollback policy are handled by the framework per configuration.

---

## 21. Verifying PESSIMISTIC_FORCE_INCREMENT

`PESSIMISTIC_FORCE_INCREMENT` is a distinct scenario to test with `Wallet.version`:

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Wallet wallet = em.find(
        Wallet.class,
        1L,
        LockModeType.PESSIMISTIC_FORCE_INCREMENT
    );

    Long versionObserved = wallet.getVersion();

    // Balance need not be modified.
    tx.commit();

    System.out.println("Version at access: " + versionObserved);
} catch (RuntimeException e) {
    if (tx.isActive()) tx.rollback();
    throw e;
} finally {
    em.close();
}
```

After commit, use a **fresh `EntityManager`** to query the database and confirm the version incremented per expected force-increment semantics.

### 21.1. Version increment timing is a detail to observe

The provider may execute the version-increment SQL update at a specific phase; `wallet.getVersion()` right after `find` does not necessarily reflect the final committed value. A proper test should:

1. Record version before transaction.
2. Execute force increment.
3. Observe SQL.
4. Commit.
5. Open a new context and read persisted version.
6. Test rollback and verify the persisted version did not increment after transaction rollback normally.

### 21.2. Do not confuse with optimistic updates

A `@Version` entity modified and flushed/committed normally uses optimistic version checking. `PESSIMISTIC_FORCE_INCREMENT` generates a version-increment request even when no domain fields are modified, per lock-mode semantics.

### 21.3. May emit separate SQL

If you see `UPDATE wallets SET version=...` alongside locking SQL, do not jump to calling it an "unintended write." It may be the intended behavior of force increment. Still, ensure no other trigger/logic causes unintended side effects.

---

## 22. PESSIMISTIC_READ, PESSIMISTIC_WRITE, and matching measurements

Not every test uses the same type of query B.

### 22.1. Read/read

A and B both request `PESSIMISTIC_READ`. Observe whether B acquires the lock immediately or waits. Shared locks can be compatible, yet there is no guarantee every DBMS/provider maps READ to a specific shared form.

### 22.2. Read/write

A reads with READ lock; B requests WRITE or UPDATE. Results show whether READ blocks a writer on the same row under the engine's implementation.

### 22.3. Write/plain read

A uses WRITE; B runs plain `SELECT`. With MVCC, B may read the committed version without waiting. This is valid behavior to document.

### 22.4. Write/locking read

A uses WRITE; B uses `PESSIMISTIC_READ` or a shared locking read. Unlike plain `SELECT`, this is a locking operation that may wait.

### 22.5. Write/write

A uses WRITE, B uses WRITE on the same row. This is the foundational test making contention and post-commit/post-rollback lock release easy to observe.

### 22.6. Write/different row

A uses WRITE on `wallet#1`; B uses WRITE on `wallet#2`. If B still waits, find out why: index/gap locking, table lock escalation, uncommitted DDL, pool, triggers, foreign keys, or lock manager scope. Do not assume different rows never interact across every DBMS/workload.

---

## 23. Lock scope and association graphs

JPA has the concept of pessimistic lock scope, e.g., hint:

```java
Map<String, Object> hints = new HashMap<>();

hints.put(
    "jakarta.persistence.lock.scope",
    PessimisticLockScope.EXTENDED
);

Wallet wallet = em.find(
    Wallet.class,
    1L,
    LockModeType.PESSIMISTIC_WRITE,
    hints
);
```

Import:

```java
import jakarta.persistence.PessimisticLockScope;
```

### 23.1. NORMAL and EXTENDED do not mean "lock all child entities"

Pessimistic lock scope in JPA relates to the entity's row and certain mappings/join-tables/collection-tables per `NORMAL`/`EXTENDED` semantics. It is **not** a tool that automatically locks the entire unbounded object graph of `@ManyToOne`/`@OneToMany` associations regardless of ownership.

### 23.2. Providers/DBMSs may not behave as expected

The hint may be ignored if unsupported, or SQL may be implemented via different strategies. When business logic relies on protecting join-table relations, build dedicated tests:

- A locks owner entity with `NORMAL`.
- B modifies related join-table association.
- A locks with `EXTENDED`.
- B repeats the operation.
- Compare SQL, wait states, and DB effects.

### 23.3. Do not use lock scope to solve phantoms generally

Locking existing rows does not automatically block another transaction from INSERTing a new row matching the same predicate, unless specific isolation/predicate locking/range-lock behavior protects it. That is an isolation/serialization concern, not just adding `EXTENDED`.

---

## 24. Locking by primary key vs range locking can differ

Example finding one exact `Wallet`:

```jpql
SELECT w
FROM Wallet w
WHERE w.id = :id
```

and finding by range:

```jpql
SELECT w
FROM Wallet w
WHERE w.balance >= :minBalance
```

When both use `PESSIMISTIC_WRITE`, the SQL/index range touched by the DB can differ greatly:

- Unique-key lookup can target one specific record.
- Range scan can touch many records/index entries.
- MySQL/InnoDB under certain isolation levels may use next-key/gap locks.
- SQL Server under certain isolation/hints may use key-range locks.
- PostgreSQL row-level `FOR UPDATE` does not guarantee blocking new INSERTs matching a predicate under `READ COMMITTED`.

### 24.1. Phantoms differ from lost updates

**Lost update**: two transactions read/modify the same entity/row and overwrite each other.

**Phantom**: a transaction repeats a predicate query and the row set changes due to another transaction's INSERT/DELETE/UPDATE.

Locking existing rows can block writers on those rows, yet **does not necessarily block new rows appearing** in the queried set.

### 24.2. Test phantoms separately

A:

```text
BEGIN
SELECT wallets WHERE balance >= 100 FOR UPDATE
hold transaction
```

B:

```text
BEGIN
INSERT new wallet with balance=150
try COMMIT
```

Observe whether B waits, whether A sees the phantom on a subsequent SELECT, and how isolation/indexes change this. Do not assume a fixed expected outcome before knowing your target DBMS.

---

## 25. Lock ordering and deadlocks

A deadlock is not merely "B waits on A." A deadlock occurs when there is a **dependency cycle**.

```text
Transaction A: holds lock wallet#1
               also needs lock wallet#2

Transaction B: holds lock wallet#2
               also needs lock wallet#1

A waits for B, B waits for A -> deadlock cycle
```

### 25.1. Setting up tests in a dedicated environment

Session A:

```text
BEGIN
lock wallet#1
[barrier]
attempt lock wallet#2
```

Session B:

```text
BEGIN
lock wallet#2
[barrier]
attempt lock wallet#1
```

The database deadlock detector can pick one transaction as victim. Record:

- DB error code/SQLState.
- Did the transaction abort or only the statement fail?
- Deadlock detection latency.
- Effect on persisted state.
- JPA/Spring exception.
- Cleanup of both transactions.

### 25.2. Deadlock vs lock timeout

| Feature | Normal lock wait | Lock timeout | Deadlock |
|---|---|---|---|
| Wait cycle? | Not required | Not required | Yes |
| Clears when A commits? | Yes | Yes if before deadline | DBMS must break wait cycle |
| Outcome | B gets lock after wait | Operation fails at deadline | One or more transactions chosen for termination |
| Mitigation | Reduce lock hold time | Bounded backoff/retry | Consistent lock order, retry whole unit |

### 25.3. Preventing via lock ordering

If a workflow must lock multiple Wallets, acquire them in a **fixed order**, such as ascending ID:

```text
A: lock #1, then #2
B: lock #1, then #2
```

This reduces deadlock risk from reversed ordering. Yet deadlocks can still arise from other SQL, indexes, foreign keys, triggers, or a third workflow. Retry policies and observability are still required.

### 25.4. Retrying must redo the transaction

A deadlock victim cannot simply "continue to the next statement" as if no error happened. Retries should create a **new unit of work/transaction**, cap attempts, apply backoff/jitter, and ensure idempotency for operations with side effects.

---

## 26. Pessimistic locking and reads outside transactions

Situations uncovered in testing:

```java
Wallet w = em.find(
    Wallet.class,
    1L,
    LockModeType.PESSIMISTIC_WRITE
);
```

without an appropriate transaction can fail. So before testing, know:

- Is `EntityManager` created with `RESOURCE_LOCAL` or container/JTA?
- Is Spring `@Transactional` actually applied (proxy invocation)?
- Is there self-invocation preventing the annotation from creating a transaction?
- Does the transaction use the same connection throughout the method?
- What is the default isolation level?
- Does calling a repository method open a `readOnly` transaction just for the query?
- Is the connection resource held until commit?

### 26.1. Spring self-invocation is not a DB lock experiment

If a method in the same bean directly calls its own `@Transactional` method, under standard Spring proxy config it may bypass the proxy so the transaction is never established as expected. Tests must verify the actual transaction before blaming DB locking.

### 26.2. RESOURCE_LOCAL vs JTA must be distinguished

`RESOURCE_LOCAL`:

```java
EntityTransaction tx = em.getTransaction();
tx.begin();
// ...
tx.commit();
```

JTA/Spring-managed:

```java
@Transactional
public void updateWallet(...) {
    // ...
}
```

Never mix both transaction-control mechanisms on the same `EntityManager` arbitrarily.

---

## 27. Query timeout, lock timeout, transaction timeout, and pool timeout

In practice, deadline layers can overlap:

```text
HTTP timeout                 5s
    |
Service transaction timeout  4s
    |
JPA query timeout            3s
    |
JPA lock timeout hint        2s
    |
DB lock wait timeout         10s
    |
JDBC socket timeout          30s
```

Numbers are illustrative, not default recommendations. Which mechanism triggers first depends on provider, DBMS, and execution timing.

### 27.1. Meaningful verification must isolate variables

Test **each timeout type individually**, keeping the other layers wide enough in the test environment to observe the target timeout. If the app request timeout is 1 second while testing a 5-second lock timeout, you will only see HTTP/request timeout first.

### 27.2. Connection pool timeout is not lock timeout

With pool size 1:

```text
A holds connection.
B cannot borrow connection yet.
B reports acquisition timeout.
```

The DB never sees a session B waiting on a row lock. Record pool pending connections alongside DB active sessions to separate them.

### 27.3. Timeouts do not always cancel running SQL

A client-layer timeout may make the caller stop waiting without immediately cancelling the database statement/transaction depending on the driver. Explicit cleanup, cancellation support, and DB-side safeguards are needed to keep locks from lingering.

---

## 28. Verifying transaction completion and lock release

A trustworthy experiment must confirm no lock-holding session remains after completion.

### 28.1. Commit path

A:

```text
begin
lock wallet#1
update wallet#1
commit
```

B waits if the lock is contended. Once A commits, B resolves per isolation/DBMS semantics: typically acquiring the lock or receiving a specific error.

### 28.2. Rollback path

A:

```text
begin
lock wallet#1
update wallet#1
rollback
```

After rollback, A's uncommitted write is gone and transaction-held locks are released per DBMS rules. B can proceed.

### 28.3. Closing EntityManager should not be a "way to commit"

`em.close()` is not a commit operation. In application-managed `RESOURCE_LOCAL`, you must commit/roll back per transaction contract before closing. Never write tests treating "A closes EM = commit"—that confuses transaction boundaries with persistence context lifecycles.

### 28.4. Tests must verify final state

After the transactions finish, use a fresh `EntityManager`/session to read:

```sql
SELECT id, balance, version
FROM wallets
ORDER BY id;
```

Compare against expected state; this is part of **business-level verification of locking behavior**, not just wait logs.

---

## 29. Dirty reads, non-repeatable reads, and locks

Isolation anomalies must be separated from "seeing a lock."

### 29.1. Dirty read

A transaction reads uncommitted data from another transaction. Many common DBMSs/isolation levels prevent dirty reads even without `PESSIMISTIC_READ`. Thus, B not seeing uncommitted values does not prove a `READ` lock was applied properly.

### 29.2. Non-repeatable read

A transaction reads the same row twice and sees different values after another transaction commits in between. Locking reads can prevent writers from modifying the protected row, yet exact behavior depends on isolation and how the provider locks.

### 29.3. Phantom read

Running a predicate query twice sees rows added/removed. Row-level locks on existing rows may not block new inserts matching the predicate.

### 29.4. Lost update

Two transactions read the same balance, compute results independently, and both UPDATE, overwriting one transaction's work. Pessimistic locking, optimistic versioning, or atomic SQL updates can all be appropriate tools depending on context, yet end-to-end logic must be verified.

### 29.5. Tailor tests to each specific anomaly

Do not use one scenario to draw conclusions about dirty reads, phantoms, deadlocks, and lost updates simultaneously. Each phenomenon needs its own SQL/transaction sequence and expected observations.

---

## 30. Lost update: testing the real business case

Suppose `wallet#1` has `balance=100`.

Two transactions both execute:

```text
Read 100
Compute 100 + 10 = 110
Write 110
```

Without proper synchronization, the final balance risks becoming 110 instead of 120 (depending on mapping/version/isolation/UPDATE semantics).

### 30.1. With @Version

Entity `Wallet` has `@Version`. Optimistic version checks can detect the conflicting update and throw an exception instead of silently losing an update. If the goal is measuring **pessimistic locking**, separate version-check errors from row-lock contention.

### 30.2. With PESSIMISTIC_WRITE

A locks and reads balance; B wants to lock the same row and waits. Once A commits, B gets the lock and reads state per transaction/isolation semantics. In a correct flow, B computes from the updated value, never from a stale pre-lock snapshot.

### 30.3. Do not read first and lock too late

Wrong pattern:

```java
Wallet w = em.find(Wallet.class, 1L);
// Application reads w.balance and finishes computing.
em.lock(w, LockModeType.PESSIMISTIC_WRITE);
// Writes a value based on potentially stale state.
```

If business computation already relied on pre-lock state, locking afterward can be **too late** to guarantee correctness without refreshing/re-reading. Acquire the lock before reading/computing protected state, or design proper optimistic retries.

---

## 31. em.lock, em.refresh, and managed state

Besides `find(..., lockMode)`, there are:

```java
Wallet w = em.find(Wallet.class, 1L);

em.lock(w, LockModeType.PESSIMISTIC_WRITE);
```

and:

```java
em.refresh(w, LockModeType.PESSIMISTIC_WRITE);
```

### 31.1. em.lock does not automatically refresh all fields

`em.lock` requests a lock on the managed entity; do not rely on it as a "re-SELECT all state and overwrite every field" guarantee across all providers. If the entity holds stale state and business logic needs fresh DB data, `refresh` has different semantics and should be considered.

### 31.2. Order matters

- `find` with lock upfront: load and request lock in one flow.
- `lock` after loading: lock an existing managed entity.
- `refresh` with lock: reload state from database and request appropriate lock.

Each API can emit different SQL. Measure on the target DBMS, especially when the entity is already in the first-level cache.

### 31.3. Do not carelessly refresh and lose pending changes

`refresh` can overwrite unflushed managed entity state with DB state. Modifying a wallet and then refreshing before commit discards your intended changes. Design clear units of work rather than treating refresh as a universal "fix stale state" button.

---

## 32. Flush ordering and mutations prior to locking

When a transaction already has pending writes before acquiring a lock:

```java
em.getTransaction().begin();

Wallet other = em.find(Wallet.class, 2L);
other.credit(new BigDecimal("5.00"));

Wallet target = em.find(
    Wallet.class,
    1L,
    LockModeType.PESSIMISTIC_WRITE
);

em.getTransaction().commit();
```

The provider may flush pending changes per flush-mode rules and query operations. This affects:

- Order of SQL UPDATEs relative to locking SELECTs.
- Which locks are acquired earlier or held longer.
- Deadlock risk when two workflows order operations differently.

### 32.1. To test a single lock, isolate the unit

Baseline experiments should start with a clean transaction locking only `wallet#1`. Once basic behavior is confirmed, introduce pending writes/flushes to analyze deadlocks and SQL ordering.

### 32.2. Enable SQL logging correlated by connection/transaction

If you enable SQL logs without connection/session IDs or thread correlation, it is hard to tell which statement came from A vs B. Include request/test IDs and, when possible, DB session IDs, timestamps, and transaction labels (without exposing sensitive data).

---

## 33. Protecting multi-row invariants: locking one row is not enough

Example transferring money between two Wallets:

```text
Wallet#1 -= 50
Wallet#2 += 50
```

Requires an atomic transaction and lock-ordering rules. Locking only `Wallet#1` does not protect `Wallet#2` from another writer.

### 33.1. Lock required rows in the same order

When transferring from A to B, compute:

```text
firstId  = min(fromId, toId)
secondId = max(fromId, toId)
```

then lock `first`, lock `second`. This reduces deadlocks from reversed lock ordering.

### 33.2. SQL queries locking multiple IDs

A query:

```jpql
SELECT w
FROM Wallet w
WHERE w.id IN :ids
ORDER BY w.id
```

with `setLockMode(PESSIMISTIC_WRITE)` expresses sorting intent, yet the DB optimizer can acquire row locks under an access plan that does not strictly match `ORDER BY` presentation order. When **strict lock acquisition order control** is needed, lock one ID at a time in order in the application or inspect the exact SQL/dialect behavior.

### 33.3. Group-sum invariants may require stronger serialization

If business logic states "total balance of a group must not exceed threshold" and new Wallets can be inserted into the group, locking existing Wallet rows may not block phantoms. Use transaction isolation/constraints/locking strategies matched to the invariant, not just `PESSIMISTIC_WRITE` on queried entities.

---

## 34. SKIP LOCKED and queue consumers

A common use case:

```text
Multiple workers pick PENDING jobs not yet claimed by another worker.
```

On DBMSs supporting `SKIP LOCKED`, each worker skips locked jobs to locate another job.

### 34.1. It is not "normal PESSIMISTIC_WRITE"

`SKIP LOCKED` intentionally skips rows that cannot be locked immediately. If an API requires a complete list or consistent pagination across the full set, skipping locked rows yields **unstable** and incomplete results.

### 34.2. Provider-specific extensions

Some providers offer extended hints/modes supporting `NOWAIT`/`SKIP LOCKED`. Check documentation for your specific provider/dialect version; never assume one configuration works portably across every DBMS.

### 34.3. Queues need atomic state transitions

Even when `SKIP LOCKED` picks a job, the worker must still update claim/lease state and commit the transaction properly. Do not treat `SELECT` alone as "owning the job forever."

### 34.4. Test multi-worker contention

Test three concurrent consumers on the same `PENDING` rows and observe:

- Did two consumers ever receive the same job?
- Were locked rows skipped per DB semantics?
- Job status after rollback?
- If a worker crashes, does the job ever get retried?
- Fairness/starvation?
- SQL counts and latency?

This is an advanced topic; never use `SKIP LOCKED` to "make lock contention disappear" in ordinary transactional CRUD.

---

## 35. Database monitoring and security

Diagnostic views like `pg_stat_activity`, Performance Schema, SQL Server DMVs, and Oracle `v$session` can expose SQL text, usernames, session metadata, and sensitive data.

### 35.1. Access permissions

Use test/DBA accounts with appropriate privileges. Never widen production application user privileges just to let a lock-observation lab run.

### 35.2. Never log sensitive values

With Hibernate bind-parameter logging, financial data/tokens/PII can appear in logs. In lab setups, use dummy data and keep logging confined to isolated environments.

### 35.3. Automatic cleanup

Experiments creating deadlocks or holding transactions open must include:

- Transaction timeouts/DB lock timeouts.
- Bounded thread waits.
- `finally` rollbacks/closes.
- Connection pool shutdown.
- Never running on production business tables.
- Operator ability to kill stuck sessions.

### 35.4. Observation must not mutate data outside the experiment

The observer should run only diagnostic `SELECT`s—avoiding DDL or UPDATEs on test tables during measurements unless explicitly part of a designed scenario.

---

## 36. Minimum evidence before writing "locking works properly"

A test marked "passed" requires these pieces of evidence:

1. **Environment fingerprint:** DBMS/version, isolation, provider/driver, dialect.
2. **Setup:** schema, rows, indexes, initial values/version.
3. **Statements A and B:** exact SQL or JPA code.
4. **Transaction/session IDs:** allowing correlation of both sides.
5. **Timeline:** A lock acquired, B attempt, B waiting, A commit/rollback, B outcome.
6. **DB-side observation:** blocker/wait state or lock graph.
7. **Provider-side observation:** emitted SQL, root exception if any.
8. **Final state:** balance/version committed or rolled back.
9. **Result classification:** success after wait, nowait failure, timeout, deadlock, no contention.
10. **Exclusions:** not pool starvation, network stall, first-level cache, or premature auto-commit.

A single line `"B took 1200 ms"` is insufficient evidence for production concurrency decisions.

---

## 37. Verification report template

Use this template for each scenario:

```text
SCENARIO:
  W/W same primary key row

ENVIRONMENT:
  DBMS/version:
  Storage engine:
  JDBC driver/version:
  JPA provider/version:
  Dialect:
  Transaction model:
  Isolation:
  Connection pool size:
  Lock timeout settings:
  Schema/index:

INITIAL DATA:
  wallet#1 balance=100.00 version=0

TRANSACTION A:
  SQL/JPA action:
  Session/connection ID:
  Lock acquired at:
  Commit or rollback at:

TRANSACTION B:
  SQL/JPA action:
  Session/connection ID:
  Attempt started at:
  Wait confirmed at:
  Lock acquired or failed at:

DATABASE OBSERVATION:
  Blocking session:
  Waiting resource:
  Lock modes:
  Error code / SQLState (if any):

APPLICATION OBSERVATION:
  Provider SQL:
  Java exception:
  Transaction rollback-only/aborted:
  Connection-pool metrics:

FINAL DATA:
  wallet#1 balance:
  wallet#1 version:

RESULT:
  MATCHES EXPECTATION / DIFFERS / INCONCLUSIVE

NOTES:
  Reproduction steps:
  Confidence limitations:
  Follow-up:
```

### 37.1. "Inconclusive" is a valid result

If B times out in Java `Future.get`, yet the DB reports no wait and it is unknown whether B even obtained a connection, the verdict must be **insufficient evidence**, not forced into "DB locked properly" or "DB locking failed."

---

## 38. Edge cases that must be tested

### 38.1. Non-existent row

```java
Wallet missing = em.find(
    Wallet.class,
    9999L,
    LockModeType.PESSIMISTIC_WRITE
);
```

If the entity does not exist, `find` returns `null` per normal semantics, yet DB query/locking behavior can vary—especially with range/gap locks on some DBMSs. Do not assume "ID 9999 is locked" to block all other transactions from INSERTing that ID just because your lookup found nothing.

### 38.2. Same row, two concurrent writers

The baseline scenario verifying blocking and lock release.

### 38.3. Two different rows

Use `#1` and `#2` to verify lock locality under specific query/index conditions.

### 38.4. Read-only SQL while a row is locked

Verify MVCC/row-version semantics separately; never use it as the sole negative test.

### 38.5. Long-running transaction

Observe lock hold duration and its impact on queue length/latency when A is delayed longer than usual.

### 38.6. Lock upgrade

A and B both take `READ` locks, then both want `WRITE`. This can create blocking/deadlocks depending on the lock manager; design a dedicated scenario with barriers and timeouts.

### 38.7. Missing index or non-sargable query

A predicate query failing to use an index can scan/lock a much wider range. Compare with and without indexes on the test DB to understand cost/time/lock footprint.

### 38.8. Fetch query with JOIN

Providers may lock root and/or choose different SQL with `JOIN`/`FETCH`; do not mechanically assume "only PK row."

### 38.9. Version conflicts outside the ORM

A native SQL UPDATE that fails to increment `version` can break JPA optimistic versioning. Never assume `@Version` forces the entire application and external writers to obey the contract automatically.

### 38.10. Transaction failing at commit

Errors at `commit()` must also be recorded; successful lock acquisition and flush do not guarantee transaction commit succeeds.

---

## 39. Lab A — Proving transaction B waits for a lock

1. Create table `wallets` and two dummy rows.
2. Open two independent SQL clients or JDBC connections.
3. A: `BEGIN` + lock `wallet#1` with an appropriate DBMS write lock.
4. B: `BEGIN` + attempt to lock `wallet#1`.
5. While B has not finished, use the observer to query waits/blocking sessions.
6. Record session IDs and blocker relationship.
7. A `COMMIT`s.
8. Verify B resolves and finish B with `COMMIT`/`ROLLBACK`.
9. Reset data.
10. Repeat with A doing `ROLLBACK`.
11. Compare final balance/version.

## 40. Lab B — Testing READ/READ and READ/WRITE

1. A uses `PESSIMISTIC_READ`.
2. B uses `PESSIMISTIC_READ`.
3. Record SQL, wait states, and durations.
4. Reset.
5. A `READ`; B `WRITE`.
6. Record blocking relationship.
7. Reset.
8. A `WRITE`; B `READ`.
9. Compare with B running a plain `SELECT` without a locking clause.
10. Explain outcomes using actual DBMS/provider mapping.

## 41. Lab C — Comparing JPA and native SQL

1. Run raw SQL `SELECT FOR UPDATE` (or DBMS table hints).
2. Record SQL and transaction timeline.
3. Run `em.find(Wallet.class, id, PESSIMISTIC_WRITE)`.
4. Enable provider SQL logging.
5. Compare emitted SQL/hints/auxiliary statements.
6. Test `em.lock` on an already-managed entity.
7. Test `em.refresh` with a lock mode in a separate transaction.
8. Record state and SQL differences.
9. Never deduce provider mapping from a single native SQL query alone.

## 42. Lab D — Lock timeout

1. A holds `WRITE` lock on `wallet#1`.
2. B uses JPA hint `jakarta.persistence.lock.timeout=0`.
3. Record timing, exception, and DB error code.
4. Repeat with hint `2_000`.
5. Repeat with database session-level lock timeout.
6. Record what was supported and what was ignored.
7. Separate `query.timeout`/connection pool timeout from lock timeout.
8. Inspect transaction state after error.
9. Roll back/close B.
10. Commit/roll back A and verify locks were released.

## 43. Lab E — Deadlock

1. A locks `wallet#1`.
2. B locks `wallet#2`.
3. Use a barrier so both are ready.
4. A attempts to lock `#2`; B attempts to lock `#1`.
5. Observe the deadlock detector.
6. Record victim transaction and SQLState/vendor error code.
7. Confirm rollback cleanup.
8. Change both workflows to lock the smaller ID first.
9. Compare deadlock counts across multiple runs.
10. Never induce deadlocks on production tables.

## 44. Lab F — PESSIMISTIC_FORCE_INCREMENT

1. Set `wallet#1` `version=0`.
2. Open a fresh `EntityManager`.
3. Begin transaction.
4. Call `find(..., PESSIMISTIC_FORCE_INCREMENT)`.
5. Do not modify balance.
6. Record SQL update/version behavior.
7. Commit.
8. Open a fresh context and inspect persisted version.
9. Reset.
10. Repeat and roll back.
11. Verify persisted version did not change after transaction rollback.
12. Compare with normal `PESSIMISTIC_WRITE`.

## 45. Lab G — Isolation and phantoms

1. Run a locking query on wallet rows with `balance >= 100`.
2. B attempts to INSERT a new wallet with balance `150`.
3. Record behavior under default isolation.
4. Switch to `READ COMMITTED` if supported by DBMS and repeat.
5. Test `REPEATABLE READ`/`SERIALIZABLE` per DBMS.
6. Observe index/range locks.
7. Distinguish row locks from range/next-key behavior.
8. Explain why locking existing rows does not solve all phantoms.
9. Do not equate "SQL did not block INSERT" with "`PESSIMISTIC_WRITE` does nothing at all."

## 46. Lab H — Connection pool

1. Test with pool size allowing at least two connections.
2. Record DB sessions A/B and wait states.
3. In the lab environment, change pool size to `1`.
4. B tries to start a transaction while A holds the connection.
5. Observe B waiting on the **pool** rather than a database row lock.
6. Record connection acquisition timeout.
7. Restore pool to previous configuration.
8. Explain why timing measurements at the application layer alone are insufficient.

## 47. Lab I — N+1 and fetch plans in locking queries

1. Create entities with Customer and Lines associations.
2. Query root with `PESSIMISTIC_WRITE` and a to-one JOIN.
3. Record SQL.
4. Add a collection fetch join on the test dataset.
5. Check SQL/follow-on locking or provider warnings.
6. Avoid direct pagination on collection fetch joins.
7. Compare lock footprints and SQL statement counts.
8. Query IDs first, then lock/fetch roots via an appropriate strategy.
9. Never claim every association is locked merely because of a fetch join.

## 48. Lab J — Two writers updating the same Wallet

1. `Wallet` `balance=100`.
2. Run two unlocked `+10` flows in a separate test.
3. Observe version checking if the entity has `@Version`.
4. Test a flow with `PESSIMISTIC_WRITE` before reading balance.
5. Use a latch ensuring A locks before B.
6. Let A commit.
7. B continues and increments from the state observed under the lock.
8. Verify `balance=120` when both units of work commit cleanly.
9. Record version conflict/rollback cases and retry handling.
10. Never conclude concurrency safety from a single run without data loss.

## 49. Lab K — Measuring performance and resources

1. Populate many wallets and indexes.
2. Run 10, 100, and 1,000 competing tasks on a fixed set of row IDs.
3. Bound concurrency appropriately to avoid outages.
4. Collect wait times, throughput, deadlocks, and timeouts.
5. Collect connection-pool pending/active metrics.
6. Monitor DB wait events and CPU/I/O.
7. Try shortening transaction duration.
8. Try consistent lock ordering.
9. Compare isolation/indexes where applicable.
10. Document trade-offs between correctness and throughput.

---

## 50. Final report checklist for the target DBMS

| Question | Required evidence |
|---|---|
| Right DBMS/engine/version? | Environment fingerprint |
| Right JPA provider/dialect? | Startup config and SQL logs |
| Do both EMs have separate connections? | Session IDs/pool metrics |
| Is a transaction active? | Transaction boundaries/logs |
| What is the locking SQL? | Provider SQL capture |
| Did B truly wait on a row lock? | DB blocking session/wait state |
| Are READ/READ compatible? | Independent experiment |
| Does READ/WRITE block? | Independent experiment |
| Does WRITE/WRITE block? | Independent experiment |
| Are plain SELECTs blocked? | MVCC/isolation observation |
| Is the lock timeout hint supported? | Timing measurements + exception/SQL |
| What is the DB timeout config? | Session settings |
| Released on rollback? | DB wait state + final data |
| Released on commit? | DB wait state + final data |
| Does `FORCE_INCREMENT` bump version? | SQL + persisted version |
| Is `EXTENDED` scope supported? | Association/join-table scenario |
| What does a range query lock? | Index plan + data locks |
| Are there deadlocks? | DB deadlock report/vendor code |
| Any pool starvation? | Pool active/pending metrics |
| Any first-level cache interference? | Fresh `EntityManager` per test |
| Any second-level cache/replicas? | Configuration/topology |
| Any unintended flush before lock? | SQL ordering |
| Any JOIN/follow-on locking? | Full provider SQL logs |
| Are indexes appropriate? | `EXPLAIN` and lock footprint |
| Cleaned up after timeout? | Rollback/close/session check |
| Retry/idempotency policy defined? | Service-level contract |
| Reproducible results? | Steps + data + logs |
| Scope limits stated in conclusion? | DBMS/version/isolation |

---

## 51. Common misconceptions

### 51.1. "PESSIMISTIC_WRITE always generates SELECT FOR UPDATE"

Not on every DBMS. SQL Server uses locking hints; providers may use follow-on locking or vendor-specific strategies. Read the actual SQL.

### 51.2. "Plain SELECT not blocking means no row lock exists"

False on many MVCC systems. Plain SELECTs can read committed versions while another locking writer holds a lock.

### 51.3. "Locking a row in PostgreSQL means pg_locks always displays that row's primary key"

No. Waits can appear via transaction IDs and other lock entries; combine multiple diagnostic views.

### 51.4. "Lock timeout in JPA hint is always accurate to 2 seconds"

Not portable. Providers/dialects/DBMSs may support it differently or ignore the hint; measure on the real stack.

### 51.5. "Thread Future timeout equals database lock timeout"

No. `Future.get(timeout)` only bounds how long the Java caller waits for the result. It neither proves nor configures DB row-lock wait limits.

### 51.6. "A READ lock always lets other READs lock concurrently"

A shared-lock strategy is one possibility, not a SQL form forced across every provider/DBMS.

### 51.7. "PESSIMISTIC_WRITE locks the entity's entire graph"

No. Scope depends on root, mappings, hints, provider/dialect, and actual SQL.

### 51.8. "FOR UPDATE by primary key blocks all INSERTs into the table"

No. That is not the normal purpose of row locks; range/gap/serialization scenarios behave differently.

### 51.9. "Once flushed, locks are released"

No. Flush does not commit; transaction-held locks generally stay until transaction end.

### 51.10. "Closing EntityManager is committing"

No. Commit/rollback and `EntityManager` lifecycles are distinct concepts.

### 51.11. "Deadlock and lock timeout are the same error"

No. Deadlocks involve wait cycles; timeouts can be one-way waits exceeding a deadline. Root causes and retry policies differ.

### 51.12. "PESSIMISTIC_FORCE_INCREMENT only locks, modifying nothing"

On versioned entities, force increment requests a version bump per mode semantics; verify the persisted version.

### 51.13. "One H2 test suffices for production PostgreSQL/MySQL"

No. H2 has different locking and isolation behavior; concurrency tests must run on the target DBMS.

### 51.14. "Two EntityManagers always mean two concurrent connections"

Not necessarily if the pool has only one connection or a transaction hasn't acquired one yet. Confirm actual sessions.

### 51.15. "Thread.sleep is enough to prove lock waiting"

No. Sleeping neither synchronizes lock checkpoints nor identifies what caused waiting. Use latches/barriers and DB observation.

### 51.16. "Indexes only affect performance, not locks"

In DBMSs/isolation levels with index-range/next-key locking or lock escalation, indexes and query plans also affect observed lock scope.

### 51.17. "A's rollback always lets B get the lock and succeed"

B may have timed out, have an aborted transaction, or hit another error. Handle each outcome and transaction state explicitly.

### 51.18. "Having @Version removes the need to test transaction locks"

`@Version` provides optimistic conflict detection; it does not turn a flow into row-level pessimistic locking. Both strategies address different scenarios and can be combined.

### 51.19. "Acquiring the lock guarantees commit succeeds"

No. Commit can fail due to constraints, deadlocks, network/DB failures, or other transactions. Record business success only after transaction outcome is confirmed.

### 51.20. "One run without deadlocks means the design is deadlock-free"

Deadlocks can depend on interleavings, data, indexes, load, and multiple SQL statements. Multiple scenarios, monitoring, and retry policies are required.

---

## 52. Review questions

1. Why should you not assume JPA `PESSIMISTIC_WRITE` emits identical SQL on every DBMS?
2. Which environmental details must be recorded before testing?
3. Why are two independent `EntityManager`s/transactions needed?
4. How can a connection pool size of 1 distort an experiment?
5. How do you verify B is genuinely waiting on a row lock inside the database?
6. Why can plain `SELECT` avoid waiting on `FOR UPDATE` in an MVCC DB?
7. How do `PESSIMISTIC_READ` and `PESSIMISTIC_WRITE` differ in standard intent?
8. Can a provider use a stronger lock for `PESSIMISTIC_READ`?
9. How does `PESSIMISTIC_FORCE_INCREMENT` differ from `PESSIMISTIC_WRITE`?
10. What entity mapping is required to verify force increment?
11. Is `wallet.getVersion()` right after `find` always the final post-commit version?
12. Why use a fresh `EntityManager` when verifying persisted version?
13. In PostgreSQL, what does `pg_blocking_pids` report?
14. Why isn't `pg_locks` a full list of all locked row primary keys?
15. In MySQL 8, what does `data_lock_waits` help investigate?
16. Why does InnoDB autocommit affect holding row locks?
17. In what kind of queries can next-key/gap locks arise?
18. For SQL Server, why look at table hints instead of `FOR UPDATE`?
19. How can `READ_COMMITTED_SNAPSHOT` affect plain `SELECT`s?
20. How does Oracle `FOR UPDATE NOWAIT` differ from `WAIT n` in meaning?
21. Why does a raw native SQL test not prove JPA provider mapping?
22. When a query has `JOIN`/`DISTINCT`, how can the provider emit additional lock SQL?
23. Is `jakarta.persistence.lock.timeout` always supported accurately?
24. How does lock timeout differ from query timeout and pool timeout?
25. How do `LockTimeoutException` and `PessimisticLockException` differ in transaction semantics?
26. After a PostgreSQL statement error inside a transaction, what must be noted before running more SQL?
27. Why is `Future.get(300ms)` timing out not proof of a row lock?
28. Why can't the same `EntityManager` be shared across two threads?
29. How do commit and rollback affect transaction-held locks?
30. Is `flush` the same as `commit`?
31. How do `em.lock` and `em.refresh` differ when an entity is already managed?
32. Why can locking after computing values from stale state be too late?
33. How is a deadlock cycle formed between two Wallets?
34. How does consistent lock ordering reduce deadlocks?
35. Why should deadlock retries begin a new transaction?
36. Does locking rows matching a predicate automatically prevent phantom `INSERT`s?
37. How do isolation levels and indexes affect lock scope?
38. Does `PessimisticLockScope.EXTENDED` lock an unbounded graph?
39. Is `SKIP LOCKED` suitable for returning a complete list to a user?
40. Why should long lock-holding experiments never run in production?
41. Which items belong in a verification report?
42. When should a test verdict be `INCONCLUSIVE`?
43. Is a single successful run enough to confirm concurrency safety?
44. Why can a missing/wrong index increase lock wait times?
45. Which metrics help evaluate the cost of pessimistic locking?
46. Why must final balance/version be inspected after both A and B commit?
47. If B sees stale data after A commits, what should you investigate?
48. When can `@Version` mask a lost update during a lock experiment?
49. Why can two transactions querying different rows still contend on certain DBMSs/workloads?
50. Which environmental parameters should bound a "verified" conclusion?

---

## 53. Final quick-reference table

| What to prove | Experiment and observation |
|---|---|
| `PESSIMISTIC_WRITE` actually locks row | A holds `WRITE`; B `WRITE`/UPDATE same row; DB confirms blocker |
| How `PESSIMISTIC_READ` behaves | A `READ`; B `READ`/`WRITE`; measure waits |
| Provider-emitted SQL | SQL logs correlated with transaction/session ID |
| Whether JPA timeout takes effect | Hint `0`/positive values + DB/session observation |
| Deadlocks are detected | A `#1→#2`, B `#2→#1`; DB error/trace |
| Force increment works | `@Version` entity; commit; read new persisted version |
| Rollback releases locks | A rolls back; B proceeds; final data accurate |
| Flush does not commit | A flushes and keeps transaction open; B still waits |
| Whether range locks expand | Predicate/index query + concurrent insert |
| Whether plain SELECT blocks | A `WRITE`; B non-locking `SELECT`; explain MVCC |
| Whether lock scope applies | `NORMAL`/`EXTENDED` with join/collection tables |
| Whether it's pool contention | Pool metrics + DB session IDs |
| Any N+1/follow-on locking | Capture all SQL statements |
| Whether retries are needed | Timeout/deadlock classification + idempotency |
| Usable in production? | Same DBMS/version/driver/provider/isolation/index |
| Evidence quality | Timeline + DB wait graph + SQL + exceptions + final state |

### Conclusion diagram

```text
     START: JPA PESSIMISTIC LOCK
                     |
                     v
      Select DBMS + provider + isolation
                     |
                     v
         Controlled data + indexes
                     |
                     v
        A: BEGIN + ACQUIRE LOCK
                     |
                     v
         Hold A open with barrier
                     |
                     +-------------------+
                     |                   |
                     v                   v
          B: COMPETING OPERATION    OBSERVER:
                     |              DB wait / blockers
                     v                   |
          wait / success / error         |
                     +-------------------+
                     |
                     v
          A COMMIT or ROLLBACK
                     |
                     v
          B proceeds / fails
                     |
                     v
           Read final persisted state
                     |
                     v
          Record SQL, errors, timeline
                     |
                     v
        CONCLUDE WITHIN STACK SCOPE
```

**Closing rule:** pessimistic locking in JPA must be understood at both layers. `LockModeType` expresses **the application's request to the persistence provider**, while **DBMS + SQL dialect + isolation + indexes + transaction lifecycle** determine how locks are actually enforced. A valid experiment must use two independent transactions/connections, hold the lock long enough to observe, use database tools to identify blockers/waiters, distinguish timeouts from deadlocks and pool starvation, and inspect data state after commit/rollback. Only then do you have a solid basis to choose lock modes, timeouts, lock ordering, and retry policies for the **target database management system**, rather than guessing or relying on incidental behavior from a different environment.
