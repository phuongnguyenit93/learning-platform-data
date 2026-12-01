# Lifecycle of Locks and Resources Before, During, and After COMMIT or ROLLBACK

When processing a transaction, a database does more than execute SQL statements. It also manages **locks**, **data versions or snapshots**, **transaction state**, **connections**, memory, recovery structures, and the resources needed so concurrent transactions do not corrupt data consistency.

These resources have **different creation, retention, and release times**. Understanding that lifecycle explains a common phenomenon: an `UPDATE` statement runs very fast, yet keeping the transaction open for 30 extra seconds can still block many other requests.

This lesson focuses on three points in time:

- **Before the transaction starts:** which resources already exist, and when are they actually allocated?
- **While the transaction executes:** which locks and data versions are held, and how may other transactions wait?
- **At COMMIT or ROLLBACK:** which resources are released immediately at the transaction boundary, which persist across the session lifecycle, or are cleaned up later by the DBMS?

Primary examples use relational databases, especially **PostgreSQL** and **MySQL/InnoDB**. Detailed behavior depends on the DBMS, isolation level, engine, and SQL operation type.

## 1. A Transaction Is Not Synonymous with a Connection or a Statement

Before analyzing locks, distinguish three scopes:

| Scope | Created/managed by | Typical end point | Example resources |
|---|---|---|---|
| **Statement** | One SQL execution | After the statement finishes and statement resources close | Execution plan, query buffers, certain statement-level locks/cursors or snapshots |
| **Transaction** | `BEGIN`, `COMMIT`, `ROLLBACK`, or transaction manager | When commit/rollback completes | Write locks, transaction snapshot, transaction state, required recovery info |
| **Session/Connection** | Client connection or connection pool | When the session actually closes or resets | Connection session, session variables, certain prepared statements/cursors, certain advisory locks |

A transaction normally uses **one connection** to execute SQL statements. Yet one connection can run **many sequential transactions**, and when an application calls `close()` on a pooled connection, that object is usually only **returned to the pool** rather than physically closed.

**Rule to remember:** `COMMIT`/`ROLLBACK` release resources **belonging to the transaction**; they do not guarantee every **session** resource or internal DBMS structure vanishes instantaneously.

## 2. Important Lock and Resource Types

Not everything called a "lock" behaves like a locked data row. The following table provides a conceptual map.

| Resource type | Purpose | Typical lifecycle |
|---|---|---|
| **Row/record lock** | Coordinates transactions updating or locking the same record | Many write lock types are held until the end of the transaction |
| **Table-level lock** | Coordinates table-level operations, including certain DDL and DML accesses | Depends on lock mode and statement; many locks are transaction-scoped |
| **Gap/next-key lock** (InnoDB) | Protects index ranges, preventing certain phantom-causing inserts | Depends on isolation level and statement type; typically transaction-scoped |
| **Metadata/schema lock** | Protects table definitions during queries or structural changes | DBMS-dependent; may last until statement end or transaction end |
| **Snapshot/read view** | Determines which data versions a query may observe | Can be statement-scoped or transaction-scoped depending on isolation level |
| **Transaction ID / transaction state** | Tracks active, committed, or aborted transactions | State updates upon completion; recovery metadata may persist afterward |
| **Undo/MVCC versions** | Supports rollback and consistent version reads | Cleanup of old versions can happen after commit/rollback |
| **WAL/redo log** | Preserves durability and crash recovery per DBMS mechanics | Log records are retained and pruned by their own policy, not deleted at transaction end |
| **Connection/backend worker** | Carries statements and holds session context | Can outlive many transactions |
| **Prepared statement/cursor/temp object** | Reuses execution plans or holds temporary results/state | Depends on declaration and DBMS; does not implicitly end with the transaction |

### Explicit locks and implicit locks

Locks can be acquired **explicitly**:

```sql
BEGIN;
SELECT id, balance
FROM accounts
WHERE id = 1
FOR UPDATE;
-- Holds appropriate locks protecting the selected row.
```

Or acquired **implicitly** by a write statement:

```sql
BEGIN;
UPDATE accounts
SET balance = balance - 100
WHERE id = 1;
-- DBMS acquires necessary locks during the update.
```

Application authors do not necessarily see a separate `LOCK` command. An `UPDATE` statement can block waiting for a lock even though source code shows only one SQL command.

### Do not interpret "SELECT does not lock" in an absolute sense

In PostgreSQL under MVCC, an ordinary `SELECT` **does not acquire `FOR UPDATE`-style row locks to block writers**. Even so, the query still takes a table-level lock to coordinate with structural changes. In InnoDB, a consistent read likewise differs from a locking read; `SELECT ... FOR UPDATE` carries its own locking requirements.

Therefore, distinguish **row locks for updates**, **metadata/table locks**, and **read snapshots**.

## 3. Before the Transaction: Which Resources Already Exist?

Suppose an application uses a pool of connections to PostgreSQL:

1. The pool may already have opened and authenticated multiple physical connections.
2. A request borrows a connection (immediately or on first query, depending on the framework).
3. The application or transaction manager configures autocommit, isolation, read-only, and other settings.
4. The transaction starts explicitly or implicitly when SQL executes.
5. The DBMS allocates locks and snapshots as statements actually require them.

Simply **having a connection** does not mean a business transaction is open, and simply **calling `BEGIN`** does not mean all rows intended for modification are already locked.

```mermaid
flowchart TD
    A["Application receives request"] --> B["Borrow connection or wait on pool"]
    B --> C["Set up transaction: BEGIN / framework"]
    C --> D["Execute first statement"]
    D --> E["DBMS allocates locks, snapshot, state as needed"]
    E --> F["Continue statements / wait for locks / business checks"]
    F --> G{"Completed validly?"}
    G -- "Yes" --> H["COMMIT"]
    G -- "No" --> I["ROLLBACK"]
    H --> J["Release transaction-level resources"]
    I --> J
    J --> K["Return connection to pool / continue session"]
```

If the application runs with **autocommit enabled**, a standalone SQL statement typically executes as its own single-statement transaction. Once the statement finishes and commits, locks belonging to that statement's transaction are not carried over to the next statement. Conversely, when a transaction is opened explicitly, write locks can persist across statements until commit or rollback.

A key check when investigating incidents: **before which SQL statement did the transaction start, and when did it actually end?**

## 4. During the Transaction: How Are Locks Acquired, Used, and Held?

Assume this table:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    owner_name VARCHAR(100) NOT NULL,
    balance NUMERIC(18, 2) NOT NULL CHECK (balance >= 0)
);

INSERT INTO accounts (id, owner_name, balance)
VALUES (1, 'A', 1000.00),
       (2, 'B', 400.00);
```

Two independent sessions T1 and T2 both want to modify account A.

### 4.1. T1 updates the row and keeps the transaction open

**Session T1:**

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100.00
WHERE id = 1;

-- Not yet COMMITted or ROLLBACKed.
-- T1 is still inside the transaction.
```

The `UPDATE` statement itself finished, yet the write locks protecting that update remain attached to the open transaction. T1 can read A = 900 within its own transaction.

### 4.2. T2 attempts to update the same row

**Session T2** (on another connection):

```sql
BEGIN;

UPDATE accounts
SET balance = balance + 50.00
WHERE id = 1;

-- In PostgreSQL at READ COMMITTED, this UPDATE may wait on T1.
-- Do not run T2's COMMIT before the UPDATE above completes.
```

While T2 cannot yet acquire the required lock, its `UPDATE` sits in a **waiting/blocking** state. This happens even while T1 is not actively running any SQL.

```text
Time            Session T1                       Session T2
──────────      ─────────────────────────        ─────────────────────────
t0              BEGIN                            BEGIN
t1              UPDATE A: 1000 -> 900            -
t2              Keeps transaction open           UPDATE A: +50 -> must wait
t3              Executes no new SQL              Still waiting on T1's lock
t4              COMMIT or ROLLBACK               Woken up when able to proceed
t5              Transaction T1 ends              UPDATE finishes or raises error
t6              -                                COMMIT / ROLLBACK T2
```

**Key takeaway:** **lock hold duration** can be far longer than **the execution time of the statement that acquired the lock**.

### 4.3. If T1 COMMITs

In T1:

```sql
COMMIT;
```

T1 confirms its change and ends the transaction. Locks owned by T1 are released. In PostgreSQL under `READ COMMITTED`, T2 can proceed after waiting, re-evaluate the update predicate per DBMS rules, and add 50 to the newly committed value: A becomes 950 when T2 later commits.

This example uses `UPDATE balance = balance + 50`. If T2 had read the old balance into application memory and written `SET balance = 1050`, the **lost update** problem would still depend on update-control mechanisms; waiting on a lock alone does not fix a calculation based on stale data.

### 4.4. If T1 ROLLBACKs

In T1:

```sql
ROLLBACK;
```

T1's deduction of 100 is discarded. Once able to proceed, T2 updates against valid data per DBMS rules. In the `+ 50` example under `READ COMMITTED`, assuming no other changes, A becomes 1050 after T2 commits.

These are **two separate branches** starting from the same initial data, not a single run executing both commit and rollback.

### 4.5. Wait duration also depends on timeouts and isolation

T2 does not necessarily wait indefinitely:

- It may hit a **lock timeout** if waiting too long.
- It may hit a **deadlock** if a lock-wait cycle forms; the DBMS selects a victim transaction to abort per its rules.
- Under stronger isolation levels, some DBMSs may return a **serialization failure** instead of letting T2 proceed along the `READ COMMITTED` path described above.
- With `NOWAIT` or `SKIP LOCKED` where supported, locking operations can fail immediately or skip locked rows according to business goals.

Never treat "waiting eventually succeeds" as an invariant across all isolation levels.

## 5. Difference Between Locks and Read Snapshots

**Locks** coordinate potentially conflicting actions. **Snapshots/read views** determine which data version a query can read.

For example, in PostgreSQL:

- Under `READ COMMITTED`, each statement typically takes a snapshot for that statement.
- Under `REPEATABLE READ`, a transaction typically uses a stable snapshot established when it first needs one; update-conflict handling rules also differ.
- A `SELECT` reading an older snapshot does not mean it holds write locks on the rows read.
- A long transaction holding an old snapshot can prevent the DBMS from reclaiming old row versions even if it holds no row write locks.

In InnoDB, **consistent reads** use a read view/MVCC, whereas **locking reads** such as `SELECT ... FOR UPDATE` use locks. Under `REPEATABLE READ`, a consistent read's read view can span multiple statements, while locking reads follow separate visibility and locking rules.

Thus, two symptoms can appear independently:

| Symptom | Possible cause | What to inspect |
|---|---|---|
| Another UPDATE is blocked | An earlier transaction holds a conflicting lock | Lock holder, blocker, transaction age |
| Read queries keep seeing old values | Snapshot per isolation level | Isolation level, snapshot timing |
| Old versions / undo storage grows | Long-lived transaction or snapshot prevents cleanup | Long transactions, vacuum/purge |
| Read transaction runs normally but DDL cannot run | Metadata/table lock is held | Statement type, schema lock, session |

Both locks and snapshots affect concurrency, yet never lump them into a single object released by the same mechanism.

## 6. At COMMIT: What Is Confirmed and Released?

When the application calls `COMMIT`, the DBMS completes transaction confirmation per engine mechanics. This involves transaction state, log/recovery records, and making committed results visible to other transactions per isolation rules.

Once **`COMMIT` succeeds and the transaction ends**, typically:

1. The transaction's changes are confirmed as one unit.
2. Transaction-level locks, including write locks, are released.
3. Waiting transactions can wake up and proceed or detect conflicts.
4. Transaction-scoped snapshots and context terminate.
5. The connection can serve a new transaction or return to the pool.

Do not picture all these steps happening in one rigid physical sequence across every DBMS. The essential client contract is: **once a transaction has ended successfully, it no longer holds that transaction's locks**.

### 6.1. COMMIT does not immediately delete undo, WAL, or old row versions

Some resources have longer lifecycles:

- PostgreSQL writes WAL for recovery; WAL segments are managed by checkpoint, archiving, and replication/backup needs. They are not deleted simply because a transaction just committed.
- Old row versions in PostgreSQL continue existing until `VACUUM` can safely reclaim them.
- InnoDB uses undo/redo and purge mechanisms; undo/history cleanup can run asynchronously after the transaction, depending on active transactions/read views still needing older data.
- Data in caches/buffer pools can remain in memory; cached pages are not transaction locks and need not be evicted at commit.

**Logical lock release** and **physical storage reclamation** are two distinct activities.

### 6.2. The session still exists after COMMIT

Suppose an application borrows a connection from a pool and runs:

```sql
BEGIN;
UPDATE accounts SET balance = balance + 10 WHERE id = 2;
COMMIT;
```

After `COMMIT`, the connection may stay open, prepared statements may persist, session-level variables may keep their values, and the next transaction can run immediately on that connection. Hence an **open but idle** connection is not necessarily a bug; far more dangerous is a connection **idle in transaction**.

## 7. At ROLLBACK: What Is Undone and Released?

`ROLLBACK` requests discarding uncommitted changes of the transaction. After rollback completes, the DBMS releases transaction-level locks so other transactions can proceed.

In the transfer example:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 250.00
WHERE id = 1;

UPDATE accounts
SET balance = balance + 250.00
WHERE id = 2;

-- Business rule violation detected:
ROLLBACK;
```

Both uncommitted updates are discarded. In outcome, data remains as it was before the transaction made these changes.

### 7.1. ROLLBACK can take time

Never assume a large rollback always finishes instantaneously. Depending on the engine and amount of written data, the DBMS may need to perform undo/recovery work, process resources, and update state before undoing completes. During that time, necessary locks may still be held or the transaction may not yet count as ended.

Therefore, after requesting rollback, verify **whether rollback has completed** before asserting all blockers have cleared.

### 7.2. An SQL error does not necessarily mean the entire transaction rolled back

Common differences:

- **PostgreSQL:** when an SQL statement errors in a normal transaction, the transaction usually enters an *aborted* state. Subsequent statements are rejected until rollback, unless handled via an appropriate savepoint. If the application catches the error and leaves the connection in that state, transaction resources can stay held until the transaction ends.
- **MySQL/InnoDB:** some errors roll back only the failing statement, leaving the transaction open. On deadlock, InnoDB may roll back the entire victim transaction. For lock wait timeouts, by default only the failing statement rolls back; the application must explicitly roll back the transaction if the business flow cannot proceed.

Never rely on a universal rule that "any error means locks are already released" across all DBMSs.

### 7.3. ROLLBACK TO SAVEPOINT does not end the transaction

Example:

```sql
BEGIN;

UPDATE accounts SET balance = balance - 100 WHERE id = 1;

SAVEPOINT before_bonus;

UPDATE accounts SET balance = balance + 50 WHERE id = 2;

ROLLBACK TO SAVEPOINT before_bonus;

-- Transaction is still open.
-- Changes before the savepoint are still uncommitted.
COMMIT;
```

`ROLLBACK TO SAVEPOINT` discards changes after the marker; it does not replace a full-transaction `ROLLBACK`. Some locks acquired after the savepoint may be released when rolling back to it per DBMS rules, yet **never assume every lock of the transaction is gone**. Locks from the remaining work can persist until final commit or rollback.

## 8. Comparing Resources Across Lifecycle Stages

| Resource | Before transaction | During execution | After COMMIT | After ROLLBACK |
|---|---|---|---|---|
| Physical connection | May already exist in pool | Serves SQL and session context | Usually remains usable | Usually remains usable |
| Write-acquired row locks | None for the new transaction | Acquired as needed; may be held until end | Released when transaction ends | Released when rollback completes |
| Table/metadata locks | Locks from other sessions/tasks may exist | Acquired per statement type | Transaction-scoped locks released | Transaction-scoped locks released |
| Snapshot/read view | Not yet needed/created | Created per isolation/statement | Transaction snapshot context ends | Transaction snapshot context ends |
| Transaction state | Not started | Active/waiting/failed depending on situation | Records commit outcome | Records rollback outcome |
| Undo / old versions | May exist from other transactions | Created/maintained per engine | Cleanup may be deferred | Cleanup may be deferred |
| WAL/redo and cached data | May already exist | Written/buffered per engine | Managed per durability/recovery | Managed per recovery/cleanup |
| Session-level advisory lock | May already have been acquired earlier | May continue being held | **Not necessarily auto-released** | **Not necessarily auto-released** |

This table describes typical behavior of transactional DBMSs; verify specific resource types in production.

## 9. Transaction Locks Differ from Session-Level Advisory Locks

Some applications use **advisory locks** to coordinate business logic (for example, allowing only one worker to process a job at a time). Advisory lock lifecycles can differ from SQL row locks.

In **PostgreSQL**, distinguish two categories:

```sql
-- Transaction-level advisory lock:
BEGIN;
SELECT pg_advisory_xact_lock(12345);
-- Lock is released when the transaction ends.
COMMIT;
```

```sql
-- Session-level advisory lock:
SELECT pg_advisory_lock(12345);
-- COMMIT or ROLLBACK of an ordinary transaction
-- does not automatically release this session-level lock.

SELECT pg_advisory_unlock(12345);
-- Releases the lock acquired at the session level.
```

In MySQL, `GET_LOCK()` also exhibits session-bound behavior and must be checked against your version and release rules. Never expect a transaction manager to automatically reclaim session-level advisory locks.

This matters especially with connection pools: if a connection returns to the pool while still holding a session-level lock, subsequent requests may see unpredictable behavior depending on the pool and driver. Design explicit lock scopes, proactively unlock session-level locks when needed, and avoid holding them past the work itself.

## 10. Observing the Behavior with Two PostgreSQL Sessions

You can practice using two independent SQL windows connected to one PostgreSQL database. Avoid using production data for exercises.

### Step 1: Create a demo table

In one session, let table creation complete:

```sql
CREATE TABLE lock_demo (
    id INTEGER PRIMARY KEY,
    value INTEGER NOT NULL
);

INSERT INTO lock_demo (id, value) VALUES (1, 100);
```

### Step 2: T1 acquires the lock and keeps the transaction open

**Session 1:**

```sql
BEGIN;

UPDATE lock_demo
SET value = value + 10
WHERE id = 1;

-- Do not COMMIT immediately.
-- The UPDATE finished, yet the transaction stays open.
```

### Step 3: T2 tries to update the row protected by T1

**Session 2:**

```sql
BEGIN;

UPDATE lock_demo
SET value = value + 20
WHERE id = 1;
-- May wait for T1 to finish.
```

From a third session, if available, inspect wait state:

```sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    now() - xact_start AS transaction_age,
    pg_blocking_pids(pid) AS blocking_pids,
    query
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start;
```

If T2 is waiting on a lock, output can show `wait_event_type = 'Lock'` and `blocking_pids` containing the blocking session's PID. Visible details may be restricted by user privileges.

**Note:** not every PostgreSQL row lock appears directly as an obvious row in `pg_locks`. Sometimes transaction-ID wait mechanics and combining monitoring views are needed to identify the blocker.

### Step 4: End T1 and observe T2

**Session 1:**

```sql
COMMIT;
```

Once T1 ends, T2 can resume its `UPDATE`. After the statement in session 2 actually completes, run:

```sql
COMMIT;

SELECT id, value FROM lock_demo;
-- In this example with no other changes: value = 130.
```

If session 1 ran `ROLLBACK` instead of `COMMIT`, after T2 finishes and commits, the value will be 120. These two outcomes correspond to **two independent runs**, both starting from initial value 100.

### Step 5: Recognizing "idle in transaction"

If T1 ran a statement and then sat idle sending no more SQL, `pg_stat_activity` can show `idle in transaction`. This is not a "truly idle" connection: the transaction is still open and may be holding locks or snapshots awaiting cleanup upon completion.

## 11. Observing on MySQL/InnoDB

MySQL/InnoDB provides observation tools depending on version and configuration:

```sql
-- MySQL 8.x with Performance Schema enabled appropriately:
SELECT * FROM performance_schema.data_locks;
SELECT * FROM performance_schema.data_lock_waits;
```

You can use views in the `sys` schema, such as `sys.innodb_lock_waits` if available, to correlate waiting transactions with blocking transactions.

Key differences to know:

- InnoDB has **record locks**, **gap locks**, and **next-key locks**; these relate to indexes and isolation levels. Consequently, range updates or locking reads can affect inserts into an index range, not merely an existing row.
- **Metadata locks** can block an `ALTER TABLE` behind a transaction currently accessing the table; inspect metadata locks as well as data row locks.
- Under `REPEATABLE READ`, consistent reads and locking reads differ in both observed data versions and lock types.
- Certain DDL commands trigger an **implicit commit**. Never assume all schema operations belong to the same normal DML transaction.

Monitoring views depend on privileges and Performance Schema configuration; illustrative examples do not guarantee they are enabled on every MySQL instance.

## 12. Impact of COMMIT/ROLLBACK in JDBC and Spring

### 12.1. JDBC: statement closing does not mean locks were released

Example:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class AccountUpdater {
    private final DataSource dataSource;

    public AccountUpdater(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void addAmount(long accountId, int amount) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                try (PreparedStatement statement = connection.prepareStatement(
                        "UPDATE accounts SET balance = balance + ? WHERE id = ?")) {
                    statement.setInt(1, amount);
                    statement.setLong(2, accountId);

                    if (statement.executeUpdate() != 1) {
                        throw new SQLException("Account not found");
                    }
                } // Statement closes; transaction is still open.

                connection.commit(); // Transaction ends; DB locks are released.
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        } // Connection closes or returns to pool.
    }
}
```

The closing brace of `PreparedStatement` does not issue `COMMIT` and does not implicitly release transaction-level write locks. Calling `commit()` or `rollback()` determines the unit of work's outcome. Similarly, closing a `ResultSet` is no substitute for ending the transaction.

With some drivers/pools, the application must ensure autocommit state is reset when returning a connection. This example uses an isolated connection briefly; in Spring-managed transaction setups, avoid manually toggling `setAutoCommit` inside a framework-owned scope.

### 12.2. Spring: lock hold time follows the real transaction

Example with `JdbcTemplate`:

```java
import java.math.BigDecimal;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AccountTransferService {
    private final JdbcTemplate jdbc;

    public AccountTransferService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void transfer(long fromId, long toId, BigDecimal amount) {
        if (fromId == toId || amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid amount or account");
        }

        int debit = jdbc.update(
            "UPDATE accounts SET balance = balance - ? " +
            "WHERE id = ? AND balance >= ?",
            amount, fromId, amount
        );
        if (debit != 1) {
            throw new IllegalStateException("Missing account or insufficient funds");
        }

        int credit = jdbc.update(
            "UPDATE accounts SET balance = balance + ? WHERE id = ?",
            amount, toId
        );
        if (credit != 1) {
            throw new IllegalStateException("Destination account not found");
        }
    }
}
```

When the transaction manager controls the proper connection, locks acquired by both `UPDATE` statements can remain held until the transaction truly ends. In default Spring proxy mode, `@Transactional` must be invoked through the appropriate proxy to take effect.

If the method joins an **existing transaction** under `REQUIRED` propagation, returning from the inner method **does not necessarily end the transaction**. Locks can remain held until the outer transaction commits or rolls back. Putting `@Transactional` on a method wrapping slow HTTP calls can inadvertently prolong lock retention.

If an exception is caught and ignored, the outer transaction may still commit or be marked **rollback-only** depending on how the framework handles it. Spring's default rollback rules cover unchecked exceptions and `Error`; checked exceptions require explicit configuration if rollback is desired for them.

### 12.3. JPA/Hibernate: flush does not equal COMMIT

With JPA/Hibernate, entity mutations may sit in the persistence context before SQL is sent to the DBMS. Calling `flush()` sends pending SQL statements without confirming the transaction:

```java
@Transactional
public void updateBalance(EntityManager entityManager, long accountId) {
    Account account = entityManager.find(Account.class, accountId);
    account.setBalance(account.getBalance().add(new BigDecimal("10.00")));

    entityManager.flush(); // SQL may have run; transaction is not committed yet.
    // Locks and transaction state can still persist until completion.
}
```

This snippet is illustrative, assuming an `Account` entity and proper mapping. Flushing earlier can acquire locks earlier, increasing lock hold duration if much work remains afterward in the transaction. Calling `clear()` on the persistence context is likewise not equivalent to `ROLLBACK`.

## 13. Lock Hold Time and Wait Chains

In multi-request production systems, one slow transaction can trigger a chain reaction:

```mermaid
flowchart LR
    A["T1 updates row A"] --> B["T1 holds lock and waits on other work"]
    B --> C["T2 needs to modify A so it waits"]
    C --> D["T3 needs resource held by T2"]
    D --> E["Latency and busy connections climb"]
```

The issue is not just T1 running slowly. While blocked requests still occupy connections or worker threads, pools can exhaust, causing cascading timeouts.

Metrics commonly useful to monitor:

| Metric | Meaning |
|---|---|
| **Transaction age** | How long the transaction has existed |
| **Time idle in transaction** | Duration the transaction stays open while the app sends no SQL |
| **Lock wait duration** | How long a statement has waited for a lock |
| **Blocking session / blocking PID** | Which session is obstructing others |
| **Connection pool in-use / waiting** | How many connections are busy or being requested |
| **Deadlock / lock timeout rate** | Severity of contention |
| **MVCC history / vacuum-purge pressure** | Impact of long transactions/snapshots on old-version reclamation |

Do not optimize only the runtime of individual `UPDATE` statements. If the application runs a 2 ms `UPDATE` and then keeps the transaction open for 20 seconds calling another service, lock hold time can approach 20 seconds.

## 14. Deadlocks, Timeouts, and Connection Drops

### 14.1. Deadlock

Example of two transactions updating in opposite order:

```text
T1: locks A ──► waits for lock B
                 ▲       │
                 │       ▼
T2: waits for A ◄── locks B
```

The DBMS has deadlock detection in supported cases and chooses one transaction as the victim. The victim transaction's lifecycle ends per DBMS rules; its locks are released once abort completes, allowing the remaining transaction to proceed.

In application code, retries usually must cover **the entire business unit**, paired with retry limits and idempotency, rather than re-running a single failed SQL statement without knowing the transaction state.

### 14.2. Lock timeout

A lock timeout bounds how long a statement may wait. It **does not mean** every DBMS automatically rolls back the entire transaction upon timeout. For instance, in PostgreSQL a failed statement puts the transaction into an aborted state, whereas in InnoDB a lock wait timeout normally fails only the statement under default configuration.

Therefore, the application must properly end the transaction after a timeout rather than returning a connection to the pool with an open transaction.

### 14.3. Connection loss or process crash

When a session truly disconnects, the DBMS normally ends uncommitted transactions and reclaims associated resources. However, detecting disconnection is not always instantaneous; detection time can depend on the network, driver, TCP settings, and server timeouts.

If the client loses the connection right while sending `COMMIT`, it may not know whether the transaction committed. **Never automatically retry a write operation that could execute twice**; use a unique request ID or state-reconciliation step.

### 14.4. Canceling a query is not canceling a transaction

Some DBMSs/APIs allow canceling a running statement. Canceling a statement does not inherently guarantee the transaction rolled back and prior locks were released. After a cancel operation, check whether the transaction remains open or was aborted and explicitly close that boundary.

## 15. Habits That Help Manage Resource Lifecycles

1. **Scope transactions strictly to DB work needing atomicity.** Prepare data, perform independent validations, and run lock-free calculations before starting the transaction when business-safe.
2. **Terminate every transaction on every branch.** Include post-update validation errors, SQL errors, timeouts, and application exceptions.
3. **Avoid API calls, user waits, or slow I/O while holding locks.** For external system integration, design outbox/saga/idempotency rather than stretching a DB transaction across service boundaries.
4. **Check affected row counts.** An `UPDATE` returning 0 rows is usually not an SQL error; the application must decide whether committing is permitted.
5. **Maintain consistent record-access order whenever possible.** For instance, update accounts in ascending ID order to reduce wait-cycle risk.
6. **Configure sensible timeouts and handle outcomes cleanly.** Distinguish statement timeout, lock timeout, transaction timeout, idle-in-transaction timeout, and pool borrow timeout.
7. **Inspect blockers before merely increasing pool size.** A larger pool cannot fix a transaction holding a lock; it can even let more requests pile up waiting.
8. **Use lock scopes matching your intent.** Row locks and transaction-level advisory locks have different lifetimes from session-level advisory locks.
9. **Let the transaction manager and connection pool fulfill their roles.** Avoid mixing multiple transaction-management mechanisms on the same connection without an explicit design.
10. **Separate lock release timing from physical cleanup timing.** WAL, undo, and old row versions persisting after commit do not mean the transaction is still holding write locks.

## 16. Practice Scenarios

### Scenario 1: Fast UPDATE, yet another request hangs

T1 runs `BEGIN`, updates account A in 5 ms, then makes a 10-second HTTP call before `COMMIT`. T2 needs to update A at second 2.

**Analysis:** T2 may wait on T1's lock for many seconds. Lock hold time runs until transaction T1 ends, not until the `UPDATE` statement finishes. Review the transaction boundary and where the HTTP call sits.

### Scenario 2: PreparedStatement closed, why is the lock still held?

An application uses JDBC, sets `setAutoCommit(false)`, and runs `executeUpdate()`. After closing `PreparedStatement`, it has not yet called `commit()` or `rollback()`.

**Analysis:** The statement is closed, yet the transaction remains open. Transaction-scoped write locks persist until the transaction ends.

### Scenario 3: Transaction COMMITted, yet WAL still exists

The DBMS confirmed the transaction; operators still observe WAL files or old data versions.

**Analysis:** WAL serves recovery/replication and old versions rely on separate cleanup mechanisms. Their existence does not mean write locks from that transaction are still held.

### Scenario 4: Rollback to savepoint followed by lock waiting

T1 updates A, creates a savepoint, updates B, and executes `ROLLBACK TO SAVEPOINT`. T1 stays open for several more seconds before committing.

**Analysis:** Changes before the savepoint still belong to the open transaction, and related locks can remain held. Rolling back to a savepoint does not replace ending the transaction.

### Scenario 5: Connection pool still holds connections after transaction ends

After `COMMIT`, the application returns the connection to the pool, yet the database still shows an active session.

**Analysis:** This can be normal pool behavior. Check whether the session has an open transaction holding locks or is simply idle outside any transaction. Those two states have very different impacts.

### Scenario 6: Deadlock still happens even with @Transactional

Two requests update A then B and B then A in two separate transactions.

**Analysis:** `@Transactional` establishes commit/rollback boundaries, not deadlock immunity. Design consistent access order, bound transaction duration, and retry appropriate error types.

## 17. Final Mental Model

Lock lifecycles align with **transaction boundaries**, while overall DB resource lifecycles span multiple layers:

```text
Connection/Session:  |--------------------------------------------|
Transaction T1:           |------- BEGIN ... COMMIT -------|
Transaction T2:                                              |---|
T1's write locks:               |====== holds locks =====|
T1's snapshot:              |====== per isolation ======|
WAL / undo / MVCC history:        |====== persists and cleaned later... ====>
Connection returned to pool:                                  ^
```

- **Before the transaction:** the connection may already exist; it does not necessarily hold locks for new work yet.
- **During the transaction:** the DBMS acquires and retains needed locks/snapshots; other transactions may wait, read via snapshots, or hit conflicts.
- **After `COMMIT`:** results are confirmed, the transaction ends, and transaction-level locks are released; the session or recovery data may persist.
- **After `ROLLBACK`:** uncommitted changes are discarded and transaction locks are released when rollback completes; physical cleanup may continue.
- **After returning the connection to the pool:** the connection session may remain open, so manage session-level resources carefully and avoid `idle in transaction`.

Clearly knowing **who owns a resource** (statement, transaction, session, or DBMS) and **which event releases it** is foundational for diagnosing lock waits, deadlocks, long transactions, and performance bugs in Database Transaction Concurrency.
