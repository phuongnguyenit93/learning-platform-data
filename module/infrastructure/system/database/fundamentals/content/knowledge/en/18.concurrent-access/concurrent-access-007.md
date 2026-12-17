# Lock Waits, Timeouts, and Deadlocks

> **Chapter:** Concurrent Access  
> **Module:** DATABASE_FUNDAMENTALS

In an online store, two staff members processing orders simultaneously may need to update the same product. One transaction holds a lock on the inventory row; the other must wait. If the first transaction finishes quickly, the second proceeds normally. But if the first stays open too long, subsequent requests can wait until the application runs out of allowed time. A more complex situation occurs when transaction A holds a lock that B needs, while B holds a lock that A needs: both wait on each other and neither can proceed on its own. That is a **deadlock**.

Three concepts to distinguish:

- **Lock wait:** a transaction needs a lock currently held by another transaction, so it must wait.
- **Timeout:** the system cancels or interrupts an operation because it has waited or run beyond a configured limit.
- **Deadlock:** a cycle of lock waits exists; no transaction in the cycle can advance unless one transaction is aborted or releases its locks.

Not every lock wait is a deadlock. Short waits can be normal operation to protect data. A timeout is a **time limit**, whereas a deadlock is a **lock dependency relationship forming a cycle**. Understanding the difference clearly helps developers choose handling, retry, and safe transaction designs.

This lesson uses **PostgreSQL** as the primary example while noting notable differences in MySQL/InnoDB, SQL Server, Oracle Database, and SQLite. It belongs to the **DATABASE_FUNDAMENTALS** module, connecting to transactions, ACID, locks and integrity constraints, SQL, indexes, connections, and DBMS operations.

## Learning Objectives

After this lesson, you can:

1. Explain why a transaction must wait for a lock and distinguish lock wait from deadlock.
2. Describe a wait cycle using a graph and identify conditions that form a deadlock.
3. Reproduce lock wait and deadlock using two SQL sessions in PostgreSQL.
4. Distinguish `lock_timeout`, `statement_timeout`, `deadlock_timeout`, and client-side timeouts.
5. Recognize the consequences of a timeout or deadlock for a statement and the whole transaction.
6. Use metadata such as `pg_stat_activity`, `pg_locks`, and `pg_blocking_pids()` to investigate.
7. Reduce the risk of long waits/deadlocks through consistent lock ordering, short transactions, and conditional updates.
8. Design bounded retries, idempotency, and appropriate logging.
9. Recognize timeout/deadlock differences across popular DBMSs.

## 1. What Are Locks and Lock Waits?

### 1.1. Why Does a DBMS Need Locks?

Multiple transactions can read and update data concurrently. Without coordination, two sessions could overwrite each other's results or break business invariants.

For example, a product has 1 unit left. Two customers both order that last unit. If both sessions read 1 before either writes, and both subtract 1 in an unprotected way, the system risks recording two orders for the same single unit.

A DBMS uses **locks** and other concurrency mechanisms to coordinate access. Depending on the operation, the engine may lock rows, tables, data pages, metadata, or other resources. In PostgreSQL, `UPDATE` acquires locks on updated rows and relation-level locks; many ordinary read operations do not block row updates the way traditional read/write locks do because PostgreSQL uses MVCC.

Locks protect data while needed. When a transaction commits or rolls back, transaction-scoped locks are released.

### 1.2. Lock Wait

Suppose:

- Session A starts a transaction and updates product row 101.
- Session B also wants to update product row 101.
- A has not committed/rolled back yet, so it still holds a lock conflicting with B's operation.

Then B must **wait**. If A finishes after a short time, B can proceed. This is a normal lock wait, not yet a deadlock.

```mermaid
sequenceDiagram
    participant A as Session A
    participant DB as DBMS
    participant B as Session B
    A->>DB: BEGIN
    A->>DB: UPDATE product 101
    DB-->>A: Updates, holds row lock
    B->>DB: UPDATE product 101
    DB-->>B: Waits on A's lock
    A->>DB: COMMIT
    DB-->>B: Resumes
    DB-->>B: UPDATE completes
```

Lock waits can be caused by:

- Another transaction updating the same row that has not finished.
- A statement holding a table lock running.
- DDL requiring metadata or strong table locks.
- A transaction holding locks long because the application has not committed/rolled back.
- Many transactions accessing a resource in a way that creates contention.

**Having waits does not automatically mean a bad design.** A brief wait can be the necessary cost to ensure correct updates. Problems emerge when wait times grow too long, the number of blocked transactions rises, or latency exceeds service targets.

### 1.3. Lock Waits Differ from Slow Queries

An SQL statement can run slowly for several reasons:

- Reading too many rows or missing indexes.
- Expensive CPU/memory joins, sorts, or aggregations.
- Waiting on I/O or system resources.
- Waiting on locks held by another transaction.
- Waiting on connections or external resources in the application.

**Lock wait** is a specific cause. To resolve it properly, verify what the query is waiting on rather than guessing by blindly raising timeouts or adding indexes.

## 2. Timeouts: Limiting Wait or Execution Time

A **timeout** is a time-limiting policy. When the limit is exceeded, the client, driver, or DBMS can cancel the statement, abort the transaction, or close the connection depending on timeout type and product.

Distinguish these types:

| Timeout Type | What Does It Limit? | Example |
|---|---|---|
| **Lock wait timeout** | Time spent waiting to acquire a lock | Wait no more than 2 seconds for a row lock |
| **Statement/query timeout** | Total execution time permitted for one statement | A query must not run longer than 10 seconds |
| **Transaction timeout** | How long a transaction is allowed to exist | Do not leave transactions open too long |
| **Client/request timeout** | Time the application waits for a response from the DBMS | API must respond within 5 seconds |
| **Idle-in-transaction timeout** | Time a connection sits inside a transaction without running statements | Disconnect sessions with forgotten transactions |

Limits can overlap. For instance, the client sets a 5-second request timeout, the DBMS sets an 8-second statement timeout, and a 2-second lock timeout. If a statement blocks on a lock over 2 seconds, lock timeout triggers first; if it does not wait on locks yet runs past 5 seconds, the client can cut off the request before the DBMS reaches statement timeout.

**A client-side timeout does not guarantee the DBMS stopped the statement.** The driver must send a cancellation signal and handle the connection cleanly; if the connection drops, the commit outcome may be unknown.

## 3. PostgreSQL: Common Timeouts

PostgreSQL provides several configuration parameters related to lock waits and execution time. They differ in scope and meaning.

### 3.1. lock_timeout

`lock_timeout` limits how long a statement is allowed to wait to acquire a lock. If wait time exceeds the threshold, PostgreSQL aborts the statement with a lock timeout error.

Example setting 2 seconds for the current session:

```sql
SET lock_timeout = '2s';
SHOW lock_timeout;
```

It can be set locally for a single transaction:

```sql
BEGIN;
SET LOCAL lock_timeout = '2s';

UPDATE products
SET stock_qty = stock_qty - 1
WHERE product_id = 101;

COMMIT;
```

`SET LOCAL` applies only within the current transaction; after the transaction finishes, the previous session value is restored.

If `lock_timeout` occurs inside an explicit PostgreSQL transaction, the failed statement puts the transaction into an aborted state. The application must roll back the whole transaction or roll back to an appropriate savepoint before continuing. Never catch the error in application code and send the next SQL statement as if the transaction were still healthy.

### 3.2. statement_timeout

`statement_timeout` limits the total execution duration of a statement. This duration includes lock wait time as well.

```sql
SET statement_timeout = '10s';
SHOW statement_timeout;
```

If a statement waits 3 seconds for a lock and then runs for 8 more seconds, total elapsed time exceeds 10 seconds and `statement_timeout` can trigger.

In PostgreSQL, if `statement_timeout` is shorter than or equal to `lock_timeout`, the statement timeout may trigger before lock timeout gets a chance to fire. Set thresholds intentionally so errors report useful root causes.

### 3.3. deadlock_timeout

`deadlock_timeout` is **not the maximum time a query may wait for a lock**. It is how long PostgreSQL waits before running deadlock detection after a backend begins waiting for a lock.

Example checking the setting:

```sql
SHOW deadlock_timeout;
```

The default is typically 1 second in PostgreSQL, though it can be configured differently. Once this interval passes, PostgreSQL checks whether a lock wait cycle exists. If a deadlock is detected, it aborts one transaction as a victim to break the cycle.

If no deadlock exists, the session keeps waiting until the lock is released or another timeout triggers.

**Do not lower `deadlock_timeout` merely to make all lock waits fail faster.** Running deadlock checks more frequently adds overhead; this parameter does not replace `lock_timeout` or `statement_timeout`.

### 3.4. idle_in_transaction_session_timeout

An application might open a transaction, run one statement, and then wait for a user or network service call before continuing. During that time, the transaction remains open while running no SQL and can hold locks/snapshots.

PostgreSQL provides:

```sql
SHOW idle_in_transaction_session_timeout;
SET idle_in_transaction_session_timeout = '60s';
```

This limits how long a session can stay **idle in transaction**. It helps curb damage from forgotten transactions, yet does not substitute for short transaction design and proper connection management.

### 3.5. Summary of the Four Parameters

| PostgreSQL Parameter | Meaning | Do Not Confuse With |
|---|---|---|
| `lock_timeout` | Limits wait time to acquire a lock | Total statement duration |
| `statement_timeout` | Limits duration of one statement | Lifetime of the whole transaction |
| `deadlock_timeout` | Wait interval before checking for deadlock | Deadline to abort every lock wait |
| `idle_in_transaction_session_timeout` | Limits idle time inside a transaction | SQL execution time |

## 4. Deadlock: When Transactions Wait on Each Other

A **deadlock** occurs when a set of transactions forms a cycle of lock dependencies. Each transaction holds a resource needed by the next transaction while waiting for a resource held by the previous one.

### 4.1. Example: Two Sessions Locking Two Rows in Reverse Order

Given two accounts:

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    balance NUMERIC(18,2) NOT NULL
        CHECK (balance >= 0)
);

INSERT INTO accounts (account_id, balance)
VALUES (1, 500000), (2, 300000);
```

Open two separate SQL connections.

**Session A:**

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 10000
WHERE account_id = 1;
-- A holds the lock on row account_id = 1.
```

**Session B:**

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 20000
WHERE account_id = 2;
-- B holds the lock on row account_id = 2.
```

Now A wants to update account 2:

**Session A:**

```sql
UPDATE accounts
SET balance = balance + 10000
WHERE account_id = 2;
-- A must wait for the lock held by B.
```

Next B wants to update account 1:

**Session B:**

```sql
UPDATE accounts
SET balance = balance + 20000
WHERE account_id = 1;
-- B must wait for the lock held by A.
```

At this point:

- A holds lock on row 1 and waits for row 2.
- B holds lock on row 2 and waits for row 1.
- A cannot proceed until B releases its lock.
- B cannot proceed until A releases its lock.

This is a deadlock.

### 4.2. Wait-For Graph

```mermaid
flowchart LR
    A["Transaction A\nHolds lock on row 1"]
    B["Transaction B\nHolds lock on row 2"]
    A -->|"Waits for lock on row 2"| B
    B -->|"Waits for lock on row 1"| A
```

An arrow `A → B` means A is waiting for a resource held by B. When a cycle `A → B → A` exists, we have a deadlock.

### 4.3. How Does the DBMS Handle Deadlocks?

The DBMS can detect cycles by tracking lock-wait relationships. Upon detecting a deadlock, it typically chooses one transaction as the **victim** and aborts it to release its locks; the remaining transaction can proceed once locks are freed.

In PostgreSQL, one session receives a deadlock error, usually SQLSTATE `40P01`. The transaction chosen as victim cannot commit its open changes. The application must roll back connection state as needed and decide whether to retry the entire transaction or return a business error.

**You cannot reliably predict which session will be picked** solely from statement order. Design must handle errors on both sides.

### 4.4. Deadlock Differs from Lock Wait Timeout

| Criterion | Lock Wait | Deadlock |
|---|---|---|
| Lock relationship | One session waits for another | A wait cycle exists |
| Can it resolve on its own? | Yes, if the lock holder finishes | No, unless a transaction is aborted/releases locks |
| Does DBMS need cycle detection? | Not necessarily | Yes |
| Common action | Wait, or abort upon timeout | Pick a victim and abort to break the cycle |
| Common PostgreSQL error code | `55P03` for lock not available/lock timeout depending on context | `40P01` |

Exact error codes and rollback scopes should be verified for your DBMS. Never look only at an application "timeout" message and conclude it was a deadlock.

## 5. Reproducing Deadlock and Recovering in PostgreSQL

### 5.1. Execute Across Two Sessions

To observe a deadlock, you need two independent connections to the same database. Running all of A's commands followed by all of B's commands sequentially in one window will not produce the intended contention.

Sequence:

1. Session A runs `BEGIN` and updates account 1.
2. Session B runs `BEGIN` and updates account 2.
3. Session A runs the update on account 2 and starts waiting.
4. Session B runs the update on account 1.
5. PostgreSQL detects the cycle and aborts one transaction.

In the aborted session, the message looks similar to:

```text
ERROR: deadlock detected
SQLSTATE: 40P01
DETAIL: Process ... waits for ...
        Process ... waits for ...
HINT: See server log for query details.
```

Exact details depend on version, log configuration, and the queries causing the deadlock.

### 5.2. After a Deadlock, Do Not Continue the Transaction Normally

In PostgreSQL, a transaction aborted by a deadlock enters an error state. The application must roll back or end the transaction as required by the driver/DBMS before reusing the connection.

For example at SQL level, after receiving an error inside an explicit transaction:

```sql
ROLLBACK;
```

Then re-read balances:

```sql
SELECT account_id, balance
FROM accounts
WHERE account_id IN (1, 2)
ORDER BY account_id;
```

Do not assume a subset of operations before the deadlock was committed. Uncommitted changes of the aborted transaction are rolled back.

### 5.3. Retry Must Cover the Entire Business Unit

If the application decides to retry after `40P01`, retry **the entire transaction** from the beginning, not just the final statement. Data read earlier may have changed while the previous transaction ran.

A safe retry policy typically includes:

- Retrying only recoverable errors, such as deadlock or serialization failure.
- A bounded retry count.
- Backoff with jitter so competing sessions do not immediately collide again.
- Opening a fresh transaction on each retry and re-reading source state.
- An idempotency key or unique constraint to prevent executing business effects twice.
- Logging retry attempts, SQLSTATE, wait time, and transaction identifier.

Never retry infinitely; if deadlocks recur repeatedly, fix the lock acquisition design.

## 6. Common Causes of Prolonged Lock Waits

### 6.1. Long-Running Transactions

A transaction updates rows and then holds the connection open while the application calls APIs, waits for users, or processes large files. Other transactions needing the same rows must wait.

**How to fix:** open transactions right before the group of operations needing atomicity; never hold a transaction while doing work outside the DBMS; ensure every branch commits or rolls back.

### 6.2. Updating Multiple Rows in Inconsistent Order

Two workflows both update accounts 1 and 2, yet one locks 1 first while the other locks 2 first. This pattern easily creates deadlocks.

**How to fix:** standardize access order, such as always processing in ascending `account_id` order. When updating multiple rows, query/lock them in the same order across all code paths.

### 6.3. Update Queries with Overly Broad Scope

An `UPDATE` lacking selective conditions or scanning many rows can lock more rows than intended, increasing wait and deadlock probability.

**How to fix:** inspect `WHERE` conditions, add suitable indexes, narrow update scope, and review query execution plans. Indexes reduce row lookup time, though they do not solve every lock conflict on their own.

### 6.4. Table Locks or DDL

Certain DDL commands require strong table or metadata locks. For example, adding columns, altering schemas, or creating/modifying indexes can block or be blocked by other queries depending on the DBMS and command.

**How to fix:** schedule migrations in suitable windows; check lock modes of specific commands; set protective timeouts; avoid heavy DDL during peak hours where possible.

### 6.5. Locks from Dependent Relationships

An operation on a child table may need locks/checks on a parent table due to foreign keys, triggers, or business logic. Looking at an individual SQL statement alone can miss contended resources.

**How to fix:** examine all FK relationships, triggers, cascades, and access orders when analyzing deadlocks. Do not inspect only the final statement in logs.

### 6.6. Read-Then-Write Transactions Under Stale Assumptions

An application reads a balance or stock level, processes outside the DBMS, and writes back a calculated value. Meanwhile, another session may have updated it. Without locks, version conditions, or atomic updates, the write can overwrite newer changes.

**How to fix:** use conditional updates such as `UPDATE ... WHERE stock_qty >= requested_qty`, lock rows when needed, use version columns/optimistic locking, or choose an appropriate isolation level.

## 7. Reducing Deadlocks with Consistent Lock Ordering

One effective measure is having all transactions access the same set of resources in **a consistent global order**.

### 7.1. Updating Accounts in Ascending ID Order

Instead of issuing two updates in transfer direction order, the application can lock both rows in ascending ID order first:

```sql
BEGIN;

SELECT account_id, balance
FROM accounts
WHERE account_id IN (1, 2)
ORDER BY account_id
FOR UPDATE;

-- After locking and checking conditions,
-- update both accounts.

COMMIT;
```

If all transfer workflows lock rows in ascending `account_id` order, they are much less likely to form cycles from opposite lock orders.

**Note:** `SELECT ... FOR UPDATE` locks the selected rows. Verify that both rows were found and balances are sufficient before updating. All other write paths must also follow the ordering rule to reduce deadlocks effectively.

### 7.2. Lock Ordering Must Cover All Involved Tables

If an order-placement flow accesses `orders`, `inventory`, `payments`, and `customers`, standardize the order across those resource groups. If one flow locks inventory before order while another locks order before inventory, cycles can still form even if individual tables are ordered.

Lock order does not have to be alphabetical by table name; it must be **defined, documented, and applied consistently** across all write paths.

### 7.3. Atomic Updates Instead of Read-Then-Write

For inventory, the statement:

```sql
UPDATE inventory
SET stock_qty = stock_qty - 2
WHERE product_id = 101
  AND stock_qty >= 2
RETURNING stock_qty;
```

performs checking and decrementing in a single conditional update. If no row is returned, the application knows the deduction failed under current conditions (or the product was not found). Distinguish those two cases if business logic requires separate messages.

This avoids reading inventory, computing in the application, and overwriting with a stale value. It does not eliminate all deadlocks if the transaction also updates other rows/tables, but it shrinks contention windows.

## 8. Timeouts in PostgreSQL: Practice and Error Handling

### 8.1. Using SET LOCAL for a Specific Transaction

Example setting a 1-second lock wait limit for a critical operation:

```sql
BEGIN;

SET LOCAL lock_timeout = '1s';
SET LOCAL statement_timeout = '5s';

UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE product_id = 101
  AND stock_qty > 0
RETURNING stock_qty;

COMMIT;
```

The application must verify the returned row count before committing. On timeout error or unmet condition, roll back according to transaction state; never commit an incomplete business operation.

### 8.2. Rolling Back to a Savepoint After Lock Timeout

In PostgreSQL, a statement error inside a transaction block aborts the transaction. If you want to continue the transaction after a predictable error, place a savepoint before the risky operation:

```sql
BEGIN;

SAVEPOINT before_inventory_lock;
SET LOCAL lock_timeout = '1s';

-- Suppose the following statement hits a lock timeout.
UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE product_id = 101
  AND stock_qty > 0;

-- Application catches the lock timeout error and sends:
ROLLBACK TO SAVEPOINT before_inventory_lock;

-- After rolling back to the savepoint, the transaction can continue
-- if there are no other errors.
ROLLBACK;
```

This illustrates the structure; the application must **catch the error in the driver** and cannot run more statements after a failed SQL command in the same transaction without rolling back to the savepoint first. Any `SET LOCAL` issued after the savepoint is also undone by rolling back to the savepoint, so if you still want the local timeout afterward, set it again after the rollback to savepoint.

In many workflows, it is simpler and safer to roll back the entire transaction and retry with a fresh transaction.

### 8.3. Distinguishing DBMS Timeouts from Client Timeouts

Suppose:

- `lock_timeout = 2s`.
- `statement_timeout = 8s`.
- Client request timeout = 5s.

If a statement is blocked on a lock for over 2 seconds, the DBMS returns a lock timeout first. If it is not blocked on a lock yet runs longer than 5 seconds, the client may abort the request before the DBMS hits 8 seconds. The connection state may need inspection before reuse.

Do not set client timeouts so short that the application gives up while the DBMS keeps executing without proper cancellation/cleanup.

## 9. Investigating Lock Waits and Deadlocks in PostgreSQL

When the system slows down, answer:

- Which session is waiting?
- Which session is blocking?
- Which SQL statements are they running?
- When did the transaction start?
- Is there a wait cycle, or just one session holding a lock too long?
- Is the error a one-off or recurring?

### 9.1. Finding Sessions Waiting on Locks

PostgreSQL provides `pg_stat_activity` to inspect session activity:

```sql
SELECT
    pid,
    usename,
    application_name,
    state,
    wait_event_type,
    wait_event,
    now() - query_start AS query_age,
    now() - xact_start AS transaction_age,
    left(query, 300) AS query_text
FROM pg_stat_activity
WHERE wait_event_type = 'Lock'
ORDER BY xact_start NULLS LAST;
```

Useful columns:

- `pid`: PostgreSQL process ID.
- `state`: session state, e.g., active or idle in transaction.
- `wait_event_type` = `Lock`: currently waiting on some type of lock.
- `wait_event`: detailed wait event type.
- `query_age`: time elapsed since the statement started.
- `transaction_age`: time elapsed since the transaction started.
- `query_text`: latest/active query depending on session state.

Viewing full queries of other sessions depends on privileges such as `pg_read_all_stats` or administrative roles. Protect query output carefully, as SQL text can expose sensitive values.

### 9.2. Finding Blocking Sessions

PostgreSQL offers `pg_blocking_pids(pid)`:

```sql
SELECT
    a.pid AS waiting_pid,
    pg_blocking_pids(a.pid) AS blocking_pids,
    a.wait_event_type,
    a.wait_event,
    now() - a.query_start AS waiting_for,
    left(a.query, 200) AS waiting_query
FROM pg_stat_activity AS a
WHERE a.wait_event_type = 'Lock';
```

This returns the PIDs of backends blocking the specified PID per lock state at call time. Join those PIDs back to `pg_stat_activity` to inspect the blocker's SQL and transaction age.

### 9.3. Inspecting Lock Requests

```sql
SELECT
    l.pid,
    l.locktype,
    l.mode,
    l.granted,
    l.relation::regclass AS relation_name,
    l.transactionid
FROM pg_locks AS l
ORDER BY l.granted, l.pid, l.locktype;
```

`pg_locks` shows held or requested locks. Not every lock maps cleanly to a table name; `relation` can be `NULL` for locks not directly tied to a relation. Analysis typically requires combining `pg_stat_activity` and `pg_blocking_pids()`.

### 9.4. Finding Idle Transactions Left Open

```sql
SELECT
    pid,
    usename,
    application_name,
    now() - xact_start AS transaction_age,
    state,
    left(query, 200) AS last_query
FROM pg_stat_activity
WHERE state = 'idle in transaction'
ORDER BY xact_start;
```

An `idle in transaction` session may hold locks from earlier statements even though it is not currently executing SQL. This indicates a need to investigate application code, connection pooling, and error-handling branches.

### 9.5. Deadlock and Timeout Logging

Administrators can configure logs to capture deadlocks, statement durations, or long-waiting statements. For example, PostgreSQL's `log_lock_waits` logs when a session waits for a lock longer than `deadlock_timeout`.

```sql
SHOW log_lock_waits;
SHOW log_min_error_statement;
SHOW deadlock_timeout;
```

Logging parameters and log access depend on server configuration. Do not indiscriminately log all SQL statements, as logs can contain sensitive data and generate heavy I/O and storage overhead.

### 9.6. Cancel or Terminate a Session?

PostgreSQL provides administrative functions:

- `pg_cancel_backend(pid)` sends a request to cancel the currently running statement.
- `pg_terminate_backend(pid)` terminates the backend session.

These are high-impact operational actions requiring proper privileges and PID verification. Canceling a statement inside an explicit transaction can put the transaction into an errored state; terminating a session causes the DBMS to roll back its uncommitted transaction. Never terminate a session solely to "clear a wait" without understanding its business impact.

## 10. Differences Across Database Management Systems

Parameter names, deadlock detection, rollback scope, and timeout behavior vary. Do not copy a configuration command verbatim from one DBMS to another.

| DBMS | Related Mechanisms | Points to Note |
|---|---|---|
| **PostgreSQL** | `lock_timeout`, `statement_timeout`, `deadlock_timeout`, `pg_locks`, `pg_stat_activity` | Deadlocks typically return SQLSTATE `40P01`; errored transactions must be rolled back. |
| **MySQL / InnoDB** | `innodb_lock_wait_timeout`, InnoDB deadlock detection, `SHOW ENGINE INNODB STATUS` | Lock wait timeout usually rolls back the statement; deadlock victim usually rolls back the transaction. Options exist affecting timeout rollback scope. |
| **SQL Server** | `SET LOCK_TIMEOUT`, deadlock monitor, Extended Events, DMVs | Lock timeout typically raises error 1222; deadlock victim typically raises error 1205 and rolls back the transaction. |
| **Oracle Database** | `DML_LOCK_TIMEOUT` for certain DML lock waits, deadlock detection | Deadlocks usually raise ORA-00060; default rollback scope differs from PostgreSQL, typically rolling back the statement causing the deadlock. |
| **SQLite** | `busy_timeout`, `sqlite3_busy_timeout()`, journal/WAL mode | Limited concurrent write capability; generally one writer at a time, while WAL permits concurrent readers and a writer within limits. |

### 10.1. MySQL/InnoDB

InnoDB uses row locks and index-range locks (next-key/gap locks) depending on isolation level and query. When a lock wait exceeds `innodb_lock_wait_timeout`, MySQL typically rolls back the timed-out statement; rolling back the entire transaction can change with `innodb_rollback_on_timeout`. When a deadlock is detected, InnoDB typically rolls back one transaction as the victim.

You can inspect details of the latest deadlock with:

```sql
SHOW ENGINE INNODB STATUS;
```

Lock wait details depend on the storage engine; do not apply the same expectations across all MySQL engines.

### 10.2. SQL Server

SQL Server supports setting a session lock timeout:

```sql
SET LOCK_TIMEOUT 2000;
```

The value is in milliseconds; `-1` usually means wait indefinitely. Lock timeout returns an error for the statement; check transaction state after errors, especially with `XACT_ABORT` enabled or TRY/CATCH blocks.

Deadlock victims typically receive error 1205. Extended Events and dynamic management views (DMVs) help investigate wait cycles. Do not simply raise `LOCK_TIMEOUT` when you actually need to fix the lock ordering causing deadlocks.

### 10.3. Oracle Database

Oracle provides row locking and deadlock detection. `DML_LOCK_TIMEOUT` can set wait limits for certain DML lock requests:

```sql
ALTER SESSION SET DML_LOCK_TIMEOUT = 5;
```

The value is in seconds. Deadlocks usually raise ORA-00060; Oracle typically rolls back the statement that caused the deadlock rather than necessarily the whole transaction as PostgreSQL does. Applications must handle the error and decide whether to roll back or continue per business state.

### 10.4. SQLite

SQLite uses a different locking model from multi-writer client-server DBMSs. A connection can hit `SQLITE_BUSY` when needing a lock held by another connection. You can configure a busy timeout via API or connection settings, for example:

```text
sqlite3_busy_timeout(connection, 5000)
```

The example value is 5,000 milliseconds. WAL mode allows readers and a writer to run concurrently in many situations, yet SQLite still allows only one writer at a time per database file. You cannot extrapolate PostgreSQL row-locking experience to predict SQLite behavior.

## 11. Retries and Safe Error Handling

Retrying means re-running an operation after a potentially transient error. However, improper retries can duplicate business operations, especially when the client does not know whether the previous attempt committed.

### 11.1. Which Errors Can Be Retried?

| Error Type | Handling Direction |
|---|---|
| Deadlock detected by DBMS | Can retry the entire transaction after rollback |
| Serialization failure | Typically retry the entire transaction from the start |
| Lock timeout | Evaluate root cause; bounded retry if operation remains valid |
| Statement timeout from heavy query | Usually requires query optimization; continuous retries add load |
| Client timeout or connection loss at commit | Outcome may be unknown; look up by idempotency key before retrying |
| UNIQUE/FK/CHECK violation | Usually data/business error; do not retry unconditionally |

Not every timeout is transient. If a query always performs a full table scan or transactions always lock in reverse order, retrying merely repeats the problem.

### 11.2. Retry Pattern with Backoff

An illustrative policy:

1. Catch errors by SQLSTATE or structured error codes.
2. Roll back the current transaction.
3. Retry only errors classified as recoverable.
4. Wait a short increasing interval with jitter.
5. Start a new transaction, re-read data, and re-verify conditions.
6. Cap attempts, e.g., at most 3 attempts.
7. If still failing, return a handleable error and log.

Pseudocode example:

```text
for attempt in 1..3:
    begin transaction
    try:
        perform complete business operation
        commit
        return success
    catch retryable_error:
        rollback
        if attempt == 3:
            return temporary_failure
        wait(backoff_with_jitter(attempt))
    catch non_retryable_error:
        rollback
        return business_or_data_error
```

This is **pseudocode**, not SQL syntax. Error classification and rollback must be implemented per your driver/DBMS.

### 11.3. Idempotency Makes Retries Safe

A transfer request may be resent due to a client timeout. If every resend creates a new transaction, the account could be debited twice.

Use a unique `request_id` and a `UNIQUE` constraint to identify the same business request. Inside the transaction, record the result by request ID; on retry, look up the existing result rather than re-executing unconditionally.

**Idempotency does not fix deadlocks**, yet it enables safe retries after errors or ambiguous outcomes without duplicating business effects.

## 12. Designing Reasonable Timeouts

There is no single timeout value suited to all queries. Determine values from service objectives and measurements.

### 12.1. Layering Timeouts

Example for an API with a 5-second budget:

| Layer | Example Limit | Purpose |
|---|---:|---|
| Client/request | 5 seconds | Total time the API waits |
| DB statement | 4 seconds | Lets DBMS return errors before the client gives up |
| Lock wait | 1 second | Prevents statements from waiting too long on locks |
| Retry budget | Within remaining budget | Prevents retries from blowing past API SLA |

Values are illustrative only. Account for network latency, pool acquisition, application processing, and commit time. If the client times out before the DBMS, the application must cancel the statement and check connection state.

### 12.2. Setting Timeouts Too Short

Consequences can include:

- Aborting valid transactions during traffic spikes.
- Increasing retry rates, pushing system load higher.
- Producing false errors on normal operations with variable latency.
- Exposing users to frequent error messages.

### 12.3. Setting Timeouts Too Long or Infinite

Consequences can include:

- Requests and connection pools held for long durations.
- Subsequent transactions queuing behind blockers.
- Locks held longer, cascading latency.
- Users waiting far too long before seeing an error.
- Deadlocks or abnormal queries taking longer to surface.

The goal is **a limit tight enough to protect the service without cutting off valid operations**, informed by real latency distributions.

## 13. Testing Lock Waits, Timeouts, and Deadlocks

Testing requires at least two independent connections to reproduce contention.

| Case | How to Create | What to Verify |
|---|---|---|
| Lock wait then resume | A updates row, B updates same row, A commits | B proceeds after A releases the lock |
| Lock timeout | A holds lock, B sets short `lock_timeout` then updates same row | B receives timeout error; B's transaction rolls back/recovers properly |
| Deadlock | A locks row 1, B locks row 2, then each requests the other row | DBMS picks victim; errored transaction leaves no uncommitted changes |
| Idle transaction | A opens transaction without committing, B needs lock held by A | Monitoring detects idle session and lock hold age |
| Retry | Induce controlled deadlock or serialization failure | Full-transaction retry, bounded and logged |
| Idempotency | Send same request ID twice | Business operation is not executed twice |
| Concurrent load | Multiple sessions update rows in varying orders | Measure deadlocks, lock waits, throughput, and p95/p99 |

### 13.1. Avoid Destructive Testing on Real Data

- Use a test database/schema and synthetic data.
- Never run backend termination on production sessions without verifying ownership and impact.
- Use small timeouts inside test sessions instead of changing server-wide settings arbitrarily.
- End both sessions cleanly with commit/rollback.
- Restore sample data or generate fresh datasets per test run.
- Record DBMS version, isolation level, and relevant config so results are reproducible.

### 13.2. Metrics to Monitor in Operations

| Metric | Meaning |
|---|---|
| Deadlocks per interval | Frequency of detected lock cycles |
| Lock timeouts | Frequency of statements failing to acquire locks within limit |
| p95/p99 lock wait time | Severity of lock contention |
| Transaction age | How long transactions stay open |
| Idle-in-transaction sessions | Number of sessions with forgotten open transactions |
| Connections waiting on pool | Pressure on application connection layer |
| Retry rate | Proportion of transactions requiring retries |
| Throughput and latency | End-to-end impact on service |

Do not track only deadlock counts. Long lock waits without deadlocks can still slow down APIs and exhaust connection pools.

## 14. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "A lock wait means a deadlock." | A lock wait can finish normally when the lock holder commits/rolls back; a deadlock requires a wait cycle. |
| "Deadlocks only happen with two sessions." | Two sessions are a simple example; cycles can span many transactions and resources. |
| "deadlock_timeout is the maximum wait time." | PostgreSQL uses it to decide when to check for deadlocks; it is not a lock timeout. |
| "statement_timeout only counts CPU execution time." | It limits total statement duration, including lock wait time. |
| "lock_timeout aborts the entire transaction in every DBMS." | Rollback scope varies; in PostgreSQL a statement error inside an explicit transaction leaves the transaction aborted until proper rollback. |
| "When a DBMS detects a deadlock, all transactions roll back." | Typically only one victim is chosen to break the cycle; the other transaction can proceed. |
| "Raising timeouts fixes deadlocks." | Longer timeouts do not break cycles; they only make users wait longer. |
| "Retrying the last statement after a deadlock is enough." | Usually the entire transaction must be retried because previously read data may no longer be valid. |
| "Statement order within each transaction does not matter." | Consistent lock acquisition order is a major measure to reduce deadlocks. |
| "Adding an index definitely eliminates lock waits." | Indexes can reduce scan scope/lookup time, but do not eliminate all lock contention. |
| "Idle sessions cannot hold locks because they aren't running SQL." | Idle-in-transaction sessions can still hold locks acquired earlier. |
| "Client timeout means the DBMS rolled back." | The client may not know whether commit succeeded; handle connection state and idempotency. |
| "pg_locks alone always fully identifies the blocking SQL statement." | Combine `pg_stat_activity`, `pg_blocking_pids`, logs, and transaction context. |
| "Different schemas or tables cannot deadlock." | Transactions can still wait cyclically on shared resources, FKs, indexes, metadata, or different tables. |

## 15. Incident Troubleshooting Workflow

When receiving an alert "database slow due to locks," proceed in order:

1. **Confirm scope:** which services, timeframe, and how many requests are affected?
2. **Find waiting sessions:** query `pg_stat_activity` for `wait_event_type = 'Lock'`.
3. **Find blockers:** use `pg_blocking_pids()`, inspect transaction age and the lock holder's SQL.
4. **Classify:** normal wait, idle transaction, lock timeout, deadlock, or a long query unrelated to locks?
5. **Assess impact:** blocked session count, connection pool usage, p95/p99 latency, critical writes.
6. **Choose action:** wait for short transactions to finish, ask the application to cancel, or intervene with authorized session termination after verification.
7. **Recover:** ensure errored transactions roll back; handle retries by error code and idempotency.
8. **Find root cause:** lock ordering, long transactions, DDL, overly broad updates, FKs/triggers, or inconsistent write paths.
9. **Prevent recurrence:** fix code/schema/indexes/lock ordering, configure appropriate timeouts, and add monitoring.
10. **Reconcile data:** verify business invariants after the incident, especially for transfers, inventory, bookings, and multi-table workflows.

Never terminate a session solely to "clear waits" without verifying what business operation it is performing. Aborting the wrong transaction can cause user-facing errors or roll back vital work; act only under established operational procedures and authorization.

## 16. Self-Check Exercises

**Question 1.** Distinguish lock wait, lock timeout, and deadlock.

**Question 2.** Why is a session waiting 200 ms for a lock and then continuing after another session commits not a deadlock?

**Question 3.** In a two-session deadlock locking two rows in reverse order, describe the wait cycle.

**Question 4.** Is PostgreSQL's `deadlock_timeout` the maximum time a statement is allowed to wait for a lock?

**Question 5.** How do `lock_timeout` and `statement_timeout` differ?

**Question 6.** In PostgreSQL, if a statement inside an explicit transaction hits a lock timeout, can the application immediately send the next SQL statement? What must it do?

**Question 7.** Why can `idle in transaction` cause lock waits for other sessions?

**Question 8.** Name two ways to reduce deadlock risk when two transactions update multiple accounts concurrently.

**Question 9.** When PostgreSQL detects a deadlock, are all participating transactions rolled back or is only one chosen as a victim?

**Question 10.** Why must a retry after a deadlock usually re-run the entire transaction?

**Question 11.** A client times out right after sending COMMIT. Why should the application not unconditionally resend the money transfer?

**Question 12.** In PostgreSQL, what do `pg_stat_activity` and `pg_blocking_pids()` help investigate?

**Question 13.** Why is `pg_locks` not always sufficient on its own to identify the blocking SQL statement?

**Question 14.** How can MySQL/InnoDB and PostgreSQL differ regarding rollback scope on a lock wait timeout?

**Question 15.** Can SQLite handle multiple concurrent writers the same way PostgreSQL does? What is the role of `busy_timeout`?

**Question 16.** Give an example of a situation where raising a timeout does not fix the root cause.

### Suggested Answers

1. **Lock wait:** waiting for a lock held by another session. **Lock timeout:** wait exceeded threshold and the operation was aborted. **Deadlock:** a cycle of transactions waiting on each other.
2. Because the blocker released the lock and the waiting transaction could proceed; there was no unbreakable wait cycle.
3. A holds row 1, waiting for row 2 held by B; B holds row 2, waiting for row 1 held by A; forming cycle A → B → A.
4. **No.** It is the wait interval before PostgreSQL runs deadlock detection.
5. `lock_timeout` limits time waiting to acquire a lock; `statement_timeout` limits total statement duration, including lock waiting.
6. **No.** The PostgreSQL transaction is in an aborted state; it requires `ROLLBACK` or a valid `ROLLBACK TO SAVEPOINT`.
7. An idle session still keeps its transaction open and may hold previously acquired locks; other sessions needing conflicting locks must wait.
8. Lock/update rows in a consistent ID order; keep transactions short; use atomic conditional updates; lock only needed resources.
9. Typically **one transaction is chosen as the victim** and aborted to break the cycle; the other transactions can continue.
10. Because previously read data and decision conditions may have changed; you must re-read and re-execute the whole business unit.
11. Because the client does not know whether the commit succeeded; resending could execute the transfer twice. Use a request ID/idempotency to look up the outcome.
12. `pg_stat_activity` shows sessions, queries, and wait events; `pg_blocking_pids()` finds PIDs blocking a given session.
13. `pg_locks` lists lock requests/grants, yet needs to be joined with PID, query text, transaction age, and blocker relationships to understand the cause.
14. In MySQL/InnoDB, lock wait timeout usually rolls back the statement while deadlock usually rolls back the victim transaction; in PostgreSQL, a statement error in an explicit transaction leaves the transaction aborted until rollback.
15. **No.** SQLite generally allows only one writer at a time per database file; `busy_timeout` allows waiting briefly before returning a busy error.
16. If two transactions always lock rows in reverse order and form a deadlock, raising timeouts does not break the cycle; you must standardize lock order or change the access pattern.

## Takeaways

- **Lock wait** means waiting for a lock; it can finish normally. **Deadlock** is a wait cycle requiring the DBMS to break it by aborting one transaction.
- **Timeouts** are time limits. In PostgreSQL, `lock_timeout` limits lock waits, `statement_timeout` limits statements, and `deadlock_timeout` determines when deadlock checking starts.
- Long transactions, idle-in-transaction sessions, and inconsistent lock ordering are common causes of long waits and deadlocks.
- Reduce deadlocks with **consistent lock ordering**, short transactions, conditional updates, and proper constraints—not just by raising timeouts.
- After deadlocks or serialization failures, usually roll back and **retry the entire transaction** with bounds, backoff, and idempotency.
- Investigation requires combining session activity, locks, blockers, logs, and operational metrics; exact behavior differs across PostgreSQL, MySQL, SQL Server, Oracle, and SQLite.
