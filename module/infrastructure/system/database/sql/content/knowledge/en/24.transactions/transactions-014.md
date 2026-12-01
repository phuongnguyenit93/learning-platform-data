# Limits of a Single-Connection Transaction and Path to Deeper Mastery

A SQL transaction is usually introduced with three commands:

```sql
BEGIN;
-- Related SQL statements.
COMMIT;
-- Or ROLLBACK if confirmation is not possible.
```

Yet when an application transfers money, creates orders, or synchronizes data, the hardest question is often not **where to put `BEGIN` or `COMMIT`**, but rather: **which SQL statements genuinely belong to the same transaction, which connection executes them, and what lies outside the database's ability to `ROLLBACK`?**

For example, suppose an application debits a sender on connection A and credits a recipient on connection B. If B commits while A rolls back, the system ends up crediting money without debiting anyone. A `ROLLBACK` on A **cannot undo an independent `COMMIT` on B**. Similarly, if an application sends an email, calls a payment gateway, or writes a file between `BEGIN` and `COMMIT`, those external effects **do not automatically join** the SQL transaction.

This lesson belongs to **Database SQL → SQL Transactions**, focusing on:

1. The boundary of a **local transaction** per connection/session and transaction manager.
2. Interactions among `BEGIN`, `COMMIT`, `ROLLBACK`, autocommit, isolation, and connection pools.
3. Limits across multiple connections, multiple databases, and external services.
4. Advanced patterns: **idempotency, outbox/inbox, XA/two-phase commit, sagas, retries, and reconciliation**.
5. **A deep-dive learning roadmap** with PostgreSQL exercises, JDBC examples, and real-world failure scenarios.

The primary examples use **PostgreSQL**. We will seed data in a dedicated practice database so **two real connection sessions** can observe the same tables. Differences in syntax and behavior across SQL Server, MySQL, SQLite, and Oracle are noted where relevant.

> **Core rule:** a transaction only covers the resources and operations actually enlisted within that transaction's management scope. It does not automatically detect business bugs, span separate connections, or undo non-SQL side effects.

## 1. Four Concepts That Must Never Be Confused

| Concept | Example | Role |
| --- | --- | --- |
| **Statement** | `UPDATE accounts SET ...` | A single SQL command, executed standalone or inside a transaction |
| **Connection/session** | A `psql` window, a JDBC `Connection` instance | Execution context that holds local transaction state |
| **Transaction manager / DBMS** | PostgreSQL, InnoDB, JTA manager | Coordinates commit/abort, locks, isolation, and recovery across managed resources |
| **Business operation** | Funds transfer, order placement, notification | May span multiple statements, connections, databases, and services |

One HTTP request does not automatically equal one transaction:

```text
HTTP POST /transfer
        |
        +--- Repository debit ---> Connection A ---> Database
        |
        +--- Repository credit --> Connection B ---> Database
        |
        +--- Payment API -------> Another HTTP service
        |
        +--- Notify ------------> Message broker
```

Without explicit coordination design, each of these steps has **its own confirmation boundary**.

### 1.1. One Connection Can Modify Multiple Tables

Within the same PostgreSQL database:

```sql
BEGIN;

UPDATE sales.orders
SET status = 'PAID'
WHERE order_id = 42;

INSERT INTO audit.order_events (order_id, event_type)
VALUES (42, 'PAID');

COMMIT;
```

This snippet is a **conceptual illustration** assuming both tables exist. Having two schemas (`sales` and `audit`) does not split the transaction. When executed on the same connection under the same DBMS, changes across both schemas belong to **one local transaction**.

### 1.2. Two Connections to the Same Database Remain Independent

```text
Connection A                      Connection B
------------                      ------------
BEGIN                             BEGIN
UPDATE account A                  UPDATE account B
ROLLBACK                          COMMIT

A's changes are discarded.        B's changes are saved.
```

Targeting the same database name does not mean two connections share transaction state.

### 1.3. A Transaction Can Be Shorter or Longer Than One Statement

An `UPDATE` sent by a client with autocommit enabled is typically processed and committed as an implicit transaction. Conversely, an explicit transaction can enclose many `SELECT`, `UPDATE`, `INSERT`, `DELETE` statements and DBMS-supported DDL commands.

In real applications, one request can accidentally spawn **multiple local transactions** if repositories borrow separate connections or calls autocommit prematurely.

## 2. Reviewing BEGIN, START TRANSACTION, COMMIT, and ROLLBACK

In PostgreSQL:

```sql
BEGIN;
UPDATE accounts SET ... WHERE ...;
COMMIT;
```

or:

```sql
START TRANSACTION;
UPDATE accounts SET ... WHERE ...;
ROLLBACK;
```

Semantics:

- **`BEGIN` / `START TRANSACTION`:** starts an explicit transaction in SQL dialects that support this syntax.
- **`COMMIT`:** confirms and ends the transaction if successful.
- **`ROLLBACK`:** discards uncommitted changes belonging to the transaction and ends it.
- **`SAVEPOINT` / `ROLLBACK TO SAVEPOINT`:** rolls back a sub-section within the same transaction without creating an independent commit.

### 2.1. Autocommit Is a Critical Setting

If an application sends two SQL statements under autocommit mode:

```sql
UPDATE accounts SET balance = balance - 100 WHERE account_id = 1;
UPDATE accounts SET balance = balance + 100 WHERE account_id = 2;
```

each statement can commit individually. If the second statement fails, the first statement has **already committed** and cannot be rolled back by a later command.

Autocommit behavior depends on the DBMS, client, and driver:

- `psql` commits each standalone statement outside a transaction block by default.
- Standard JDBC `Connection` objects start with `autoCommit = true`.
- MySQL maintains a session-level `autocommit` setting.
- SQL Server has implicit autocommit as well as `IMPLICIT_TRANSACTIONS` mode.
- Frameworks may open transactions programmatically via APIs even when source code contains no explicit `BEGIN` string.

Always verify the **actual transaction boundary**, never guessing from method names or source-code proximity.

### 2.2. ROLLBACK Cannot Turn Back Time Past COMMIT

```text
BEGIN -> UPDATE -> COMMIT -> transaction ends.
BEGIN -> UPDATE -> ROLLBACK -> this transaction's changes are undone.
```

Once `COMMIT` confirms changes, altering state afterward requires a **new transaction** executing appropriate adjusting or compensating logic. In financial systems, that typically demands a new audited ledger entry rather than rewriting history.

## 3. Setting Up a Practice Database for Two PostgreSQL Connections

**Do not use `TEMP TABLE` for two-session experiments.** PostgreSQL temporary tables are private to the session that creates them and invisible to other sessions. To observe two concurrent connections, create regular tables inside a **dedicated study database**, never a production database.

Run in a session with schema-creation privileges:

```sql
CREATE SCHEMA tx_scope_lab;

CREATE TABLE tx_scope_lab.accounts (
    tenant_id INTEGER NOT NULL,
    account_id INTEGER NOT NULL,
    owner_name TEXT NOT NULL,
    balance NUMERIC(14, 2) NOT NULL CHECK (balance >= 0),
    PRIMARY KEY (tenant_id, account_id)
);

CREATE TABLE tx_scope_lab.transfers (
    transfer_ref TEXT PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    from_account_id INTEGER NOT NULL,
    to_account_id INTEGER NOT NULL,
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (from_account_id <> to_account_id),
    FOREIGN KEY (tenant_id, from_account_id)
        REFERENCES tx_scope_lab.accounts (tenant_id, account_id),
    FOREIGN KEY (tenant_id, to_account_id)
        REFERENCES tx_scope_lab.accounts (tenant_id, account_id)
);

CREATE TABLE tx_scope_lab.outbox (
    outbox_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_key TEXT NOT NULL UNIQUE,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    sent_at TIMESTAMPTZ
);

INSERT INTO tx_scope_lab.accounts (
    tenant_id, account_id, owner_name, balance
) VALUES
    (10, 101, 'An',   1000.00),
    (10, 102, 'Binh',  500.00),
    (10, 103, 'Chi',   200.00),
    (20, 101, 'An (tenant 20)', 900.00);
```

Verify:

```sql
SELECT tenant_id, account_id, owner_name, balance
FROM tx_scope_lab.accounts
ORDER BY tenant_id, account_id;
```

| Tenant | Account | Owner | Balance |
| ---: | ---: | --- | ---: |
| 10 | 101 | An | 1000.00 |
| 10 | 102 | Binh | 500.00 |
| 10 | 103 | Chi | 200.00 |
| 20 | 101 | An (tenant 20) | 900.00 |

Tenant 10's total balance is **1700.00**. Notice both tenants have `account_id = 101`: a transaction will not protect tenant isolation if an `UPDATE` forgets `tenant_id`.

**Note:** if the schema `tx_scope_lab` already exists, do not blindly alter or drop it; use a separate practice database or schema. Experiments that `COMMIT` mutate lab data; reset the rows between experiments when comparing from the same baseline.

## 4. Experiment: One Connection Uncommitted—What Does the Other Read?

Open **Session A** and **Session B** in two independent `psql` windows connected to the same PostgreSQL database. Use `READ COMMITTED` for this walkthrough.

**Session A:**

```sql
BEGIN;

UPDATE tx_scope_lab.accounts
SET balance = balance - 100
WHERE tenant_id = 10 AND account_id = 101;

SELECT balance
FROM tx_scope_lab.accounts
WHERE tenant_id = 10 AND account_id = 101;
-- Session A sees 900.00.
```

Leave transaction A open. In **Session B**:

```sql
SELECT balance
FROM tx_scope_lab.accounts
WHERE tenant_id = 10 AND account_id = 101;
-- Session B sees 1000.00.
```

PostgreSQL does not allow B to read A's uncommitted changes under `READ COMMITTED`. Meanwhile, A reads **its own uncommitted changes**.

Back in A:

```sql
ROLLBACK;
```

B queries again and still sees 1000. If A had run `COMMIT` instead of `ROLLBACK`, a **new** `SELECT` in B under `READ COMMITTED` afterward would see 900. Inside a `REPEATABLE READ` transaction in B holding an earlier snapshot, B would continue seeing its old snapshot until transaction B ends.

### 4.1. Why Are Two Real Sessions Needed?

You cannot demonstrate cross-connection isolation boundaries using two editor tabs that share the same underlying backend connection. In PostgreSQL you can inspect:

```sql
SELECT pg_backend_pid() AS backend_pid;
```

Two independent connections normally display different backend PIDs. However, a PID is **not a business transaction ID**; a connection pool can reuse the same backend across many transactions over time.

## 5. Two-Connection Experiment: A's ROLLBACK Cannot Undo B's COMMIT

Assume `account 101 = 1000` and `account 102 = 500` before the experiment.

**Session A**:

```sql
BEGIN;

UPDATE tx_scope_lab.accounts
SET balance = balance - 20
WHERE tenant_id = 10 AND account_id = 101;

-- Not committed yet.
```

**Session B**:

```sql
BEGIN;

UPDATE tx_scope_lab.accounts
SET balance = balance + 20
WHERE tenant_id = 10 AND account_id = 102;

COMMIT;
```

Then **Session A**:

```sql
ROLLBACK;
```

Outcome:

| Account | Initial | After B COMMIT and A ROLLBACK |
| --- | ---: | ---: |
| 101 | 1000 | **1000** |
| 102 | 500 | **520** |
| Sum of both accounts | 1500 | **1520** |

This is a **corrupted business transfer** even though both local transactions faithfully obeyed their respective `COMMIT`/`ROLLBACK` rules. A cannot undo what B already committed because B ran in a separate transaction.

During practice, reset account 102 back to 500 **in the lab database** via a new transaction:

```sql
BEGIN;
UPDATE tx_scope_lab.accounts
SET balance = 500
WHERE tenant_id = 10 AND account_id = 102;
COMMIT;
```

This is a lab-data reset, **not** advice for “undoing” production financial transactions.

### 5.1. What If Both Update the Same Row?

Session B blocks waiting on the write lock held by A. That is **concurrency control**, not two connections merging into one transaction. One connection may wait on a lock during an `UPDATE`, yet the other connection's `ROLLBACK` still rolls back only its own transaction.

## 6. Atomicity Alone Does Not Guarantee Business Correctness

A transfer transaction must verify more than syntax:

```sql
BEGIN;

UPDATE tx_scope_lab.accounts
SET balance = balance - 150
WHERE tenant_id = 10
  AND account_id = 101
  AND balance >= 150;

UPDATE tx_scope_lab.accounts
SET balance = balance + 150
WHERE tenant_id = 10 AND account_id = 102;

COMMIT;
```

If the first `UPDATE` affects **0 rows** due to insufficient balance or a missing account, SQL does not raise an exception. If the application proceeds to run the second `UPDATE` and `COMMIT`, money is credited without being debited.

### 6.1. Affected Row Counts Must Be Verified

A transfer operation typically requires:

- Both source and destination accounts exist, matching tenant and currency.
- Amount is positive and within policy limits.
- Debit affects **exactly one row**.
- Credit affects **exactly one row**.
- Ledger entries are recorded in the same transaction.
- Replay-protection transfer codes are unique or handled under explicit idempotency rules.

In PostgreSQL PL/pgSQL, use `GET DIAGNOSTICS ... ROW_COUNT`. Java/JDBC applications use `executeUpdate()` return values.

### 6.2. PostgreSQL Example with Validation and Ending Rollback

```sql
BEGIN;

DO $$
DECLARE
    v_rows INTEGER;
BEGIN
    UPDATE tx_scope_lab.accounts
    SET balance = balance - 25
    WHERE tenant_id = 10
      AND account_id = 101
      AND balance >= 25;

    GET DIAGNOSTICS v_rows = ROW_COUNT;
    IF v_rows <> 1 THEN
        RAISE EXCEPTION 'Debit: expected exactly one row';
    END IF;

    UPDATE tx_scope_lab.accounts
    SET balance = balance + 25
    WHERE tenant_id = 10
      AND account_id = 102;

    GET DIAGNOSTICS v_rows = ROW_COUNT;
    IF v_rows <> 1 THEN
        RAISE EXCEPTION 'Credit: expected exactly one row';
    END IF;

    INSERT INTO tx_scope_lab.transfers (
        transfer_ref, tenant_id, from_account_id, to_account_id, amount
    )
    VALUES ('demo-sandbox-001', 10, 101, 102, 25.00);
END;
$$;

-- You can SELECT here to inspect changes inside the transaction.
ROLLBACK;
```

Here the trailing `ROLLBACK` leaves demo data intact when everything succeeds. If the `DO` block raises an error, PostgreSQL marks the transaction aborted; run `ROLLBACK` before issuing further statements. This remains a teaching example: production transfers also require full idempotency/ledger records, authorization, concurrency safety, and further checks.

## 7. Same Connection Does Not Always Mean Same Transaction

A connection pool can reuse one backend across requests:

```text
Request 1 -> borrows Connection X -> BEGIN ... COMMIT -> returns to pool
Request 2 -> borrows Connection X -> BEGIN ... ROLLBACK -> returns to pool
```

Sharing a physical connection **at two different times** does not mean those operations share one transaction. A local transaction has a **defined start and end**, independent of the TCP connection's lifetime.

### 7.1. Logical Connection Handles vs. Physical Connections

In a pool, `getConnection()` returns a logical handle; `close()` typically returns it to the pool while the physical connection stays alive. What the application must guarantee is that **all SQL statements meant to commit together execute inside the same transaction context**.

### 7.2. Never Return a Connection with an Open Transaction

If a function opens a transaction, hits an exception, and fails to `ROLLBACK` before returning the connection, locks, snapshots, or aborted transaction states can linger. Some pools perform a defensive rollback/reset on close, yet relying blindly on pool cleanup instead of explicit rollback is poor practice.

### 7.3. Correlation IDs Do Not Merge Transactions

Two SQL statements sharing the same `request_id` in logs do not share a transaction. Correlation IDs serve **observability and tracing**; actual transaction boundaries are enforced by the DBMS, driver, and transaction manager.

## 8. Java/JDBC: Transactions Bind to a Connection

A JDBC transaction example:

```java
try (Connection conn = dataSource.getConnection()) {
    boolean oldAutoCommit = conn.getAutoCommit();
    try {
        conn.setAutoCommit(false);

        try (PreparedStatement debit = conn.prepareStatement(
                 "UPDATE accounts SET balance = balance - ? " +
                 "WHERE tenant_id = ? AND account_id = ? AND balance >= ?");
             PreparedStatement credit = conn.prepareStatement(
                 "UPDATE accounts SET balance = balance + ? " +
                 "WHERE tenant_id = ? AND account_id = ?")) {

            BigDecimal amount = new BigDecimal("100.00");

            debit.setBigDecimal(1, amount);
            debit.setInt(2, 10);
            debit.setInt(3, 101);
            debit.setBigDecimal(4, amount);
            if (debit.executeUpdate() != 1) {
                throw new SQLException("Debit failed");
            }

            credit.setBigDecimal(1, amount);
            credit.setInt(2, 10);
            credit.setInt(3, 102);
            if (credit.executeUpdate() != 1) {
                throw new SQLException("Credit failed");
            }
        }

        // In real systems, also write ledger/idempotency/outbox on the same conn
        // before calling commit.
        conn.commit();
    } catch (Exception ex) {
        try {
            conn.rollback();
        } catch (SQLException rollbackError) {
            ex.addSuppressed(rollbackError);
        }
        throw ex;
    } finally {
        conn.setAutoCommit(oldAutoCommit);
    }
}
```

This is an architectural illustration assuming an `accounts` table exists. Notice how:

1. Debit and credit use **the same `conn`**.
2. Autocommit is disabled prior to updates.
3. Parameters are bound safely via `PreparedStatement`.
4. Each step verifies **affected row counts**.
5. `commit()` runs only after all mandatory steps pass.
6. On failure, `rollback()` executes on that same `conn` and cleans up.

**Note:** toggling `autoCommit` from `false` back to `true` while a transaction is active can trigger an implicit `COMMIT` per the JDBC specification. Always finish the transaction properly before restoring `autoCommit`; if `conn` is severely broken or the commit outcome is uncertain, avoid returning it to the pool as healthy.

### 8.1. A Common JDBC Bug

```java
Connection a = dataSource.getConnection();
Connection b = dataSource.getConnection();

a.setAutoCommit(false);
b.setAutoCommit(false);

// Debit runs on a.
// Credit runs on b.
// b.commit();
// a.rollback();
```

`b`'s `COMMIT` survives `a`'s `ROLLBACK`. Sharing a `DataSource` does not imply sharing a transaction.

### 8.2. Ambiguous COMMIT Outcome on Network Loss

If a client calls `conn.commit()` and loses the network connection before receiving the acknowledgment, the database **may already have committed**. You cannot always treat an exception as “it definitely rolled back.” Critical operations need an idempotency key and post-reconnect verification.

## 9. Frameworks: `@Transactional` Does Not Automatically Make Every Resource Atomic

In frameworks like Spring:

```java
@Transactional
public void transfer(...) {
    accountRepository.debit(...);
    accountRepository.credit(...);
    transferRepository.save(...);
}
```

When invoked properly through a transaction proxy using the right transaction manager and with all repositories bound to the same datasource/transaction, database calls participate in one local transaction.

Yet watch out for these traps:

| Scenario | Risk |
| --- | --- |
| Repositories A and B use two different DataSources | A local transaction manager typically manages only one datasource |
| Self-invocation within the same class | Proxy-based AOP may bypass transaction interception |
| `@Async` or manually spawned threads | Transaction context may not propagate across threads |
| Propagation `REQUIRES_NEW` | Starts an independent inner transaction, suspending the outer one |
| `NESTED` | Often implemented with savepoints, not an independent commit |
| Caught and swallowed exception | Framework may proceed to `COMMIT` unless marked rollback-only |
| Checked exception rules | Rollback behavior depends on framework defaults and configuration |
| Raw JDBC/JPA fetching connections outside manager | SQL may execute outside the intended transaction scope |
| HTTP/broker calls inside a transactional method | Non-SQL resources do not participate in SQL rollback |

### 9.1. What Does REQUIRES_NEW Mean?

```text
Outer transaction:
  UPDATE order
  Inner REQUIRES_NEW:
      INSERT log -> commits independently
  Outer -> ROLLBACK
```

The inner log entry survives. Sometimes logging a **failed attempt** independently makes sense, yet if that log means “order succeeded,” you have a serious bug. Distinguish **attempt auditing** from **committed-state auditing**.

### 9.2. Reactive and Async Stacks

In reactive stacks like R2DBC, transaction context flows through reactive subscribers/context rather than `ThreadLocal`. Operations subscribed outside that scope may check out a different connection. The invariant remains **verify that SQL statements actually bind to the intended transaction context**, rather than guessing from threads, coroutines, or annotation names.

## 10. ACID and What ACID Does Not Promise

| Letter | Meaning | Limitation to Remember |
| --- | --- | --- |
| **A — Atomicity** | Transaction mutations commit or abort as one unit | Does not cover unenlisted connections or external side effects |
| **C — Consistency** | Enforced constraints and checks are preserved | The DB cannot infer unexpressed business rules |
| **I — Isolation** | Coordinates concurrent transactions per isolation level | Not every level blocks every concurrency anomaly |
| **D — Durability** | Confirmed commits persist per DBMS guarantees/settings | Depends on WAL flushing, replication, and recovery infrastructure |

If you debit 100 and credit 120 **in the same transaction**, SQL will happily `COMMIT` unless an explicit check enforces total-balance conservation. Atomicity never proves your arithmetic or business logic is correct.

### 10.1. Isolation and Concurrency Anomalies

Core phenomena to master:

- **Dirty read:** reading uncommitted writes from another transaction.
- **Non-repeatable read:** re-reading a row in the same transaction yields newly committed values from another transaction.
- **Phantom:** the set of rows matching a predicate changes between reads.
- **Lost update:** overwriting concurrent updates due to acting on stale reads.
- **Write skew:** two transactions update disjoint rows yet break a multi-row invariant together.
- **Deadlock:** two or more transactions wait for locks in a cycle.

PostgreSQL implements MVCC with `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` semantics. MySQL/InnoDB, SQL Server, and Oracle differ in locking vs. snapshot mechanics even when sharing similar SQL isolation names.

### 10.2. SERIALIZABLE Does Not Mean Error-Free

Under PostgreSQL `SERIALIZABLE`, transactions can be aborted with SQLSTATE `40001` (*serialization failure*) whenever concurrent execution cannot be reconciled with any valid serial schedule. Applications must **roll back and retry the entire business unit** when safe, not merely re-run the last SQL statement.

### 10.3. Deadlocks and Retries

PostgreSQL signals deadlocks with SQLSTATE `40P01`. Standard mitigations:

- Keep transactions short.
- Acquire locks in consistent order across code paths.
- Use proper indexes and selective `WHERE` predicates.
- Never wait on users or slow HTTP calls while holding locks.
- Use bounded retries with backoff/jitter and idempotency.

Never blindly retry every error: insufficient funds, wrong tenant, FK violations, or unique key conflicts are often permanent business/data rejections rather than transient glitches.

## 11. SAVEPOINT and “Nested” Transactions

PostgreSQL example:

```sql
BEGIN;

UPDATE tx_scope_lab.accounts
SET balance = balance - 10
WHERE tenant_id = 10 AND account_id = 101;

SAVEPOINT before_optional;

UPDATE tx_scope_lab.accounts
SET balance = balance + 20
WHERE tenant_id = 10 AND account_id = 102;

ROLLBACK TO SAVEPOINT before_optional;

UPDATE tx_scope_lab.accounts
SET balance = balance + 10
WHERE tenant_id = 10 AND account_id = 102;

RELEASE SAVEPOINT before_optional;

ROLLBACK;
```

After `ROLLBACK TO`, the accidental `+20` is undone while the earlier `-10` remains uncommitted inside the transaction. `RELEASE SAVEPOINT` drops the partial rollback marker; it **does not commit**. The final `ROLLBACK` discards both `-10` and `+10`.

SQL Server has `SAVE TRANSACTION` along with its own nested-transaction/`@@TRANCOUNT` rules. Never assume an inner savepoint-backed framework transaction can commit independently of its outer transaction.

## 12. A SQL Transaction Cannot Roll Back Side Effects Outside the Database

```text
BEGIN on PostgreSQL
  UPDATE order -> PAID
  HTTP POST to Payment API
  Send email "Payment successful"
  INSERT ledger ... -> fails
PostgreSQL ROLLBACK
```

Result:

- Order changes in PostgreSQL are rolled back.
- Payment API **already recorded an external transaction**.
- Sent email **cannot be unsent**.

The following generally sit outside local SQL transactions unless specialized distributed protocols are used:

- External HTTP/gRPC service calls.
- Emails, SMS messages, push notifications.
- Message brokers and queues.
- Local files, object storage, caches, search indexes.
- Other databases on separate connections.
- Third-party payment gateways/ERPs with independent commit lifecycles.

### 12.1. Sending Immediately After COMMIT Is Also Risky

```text
DB COMMIT succeeds
Application crashes
Email/event never sent
```

Sending before commit risks notifying users about a rolled-back transaction; sending right after commit risks losing notifications if the process crashes in between. This gap is what the **transactional outbox** pattern bridges.

### 12.2. ROLLBACK Does Not Reclaim Sequence Values

In PostgreSQL, sequence numbers issued by `nextval()` are typically not reclaimed upon rollback. System logs may also retain traces of attempted statements. Do not confuse “business data rolled back” with “zero trace or external effect remains.”

## 13. Transactional Outbox: Recording Event Intent in the Same COMMIT

Pattern outline:

```text
BEGIN local transaction on PostgreSQL
    UPDATE accounts
    INSERT transfers
    INSERT outbox(event_key, type, payload)
COMMIT

Publisher worker:
    polls committed outbox rows
    publishes event to broker
    updates sent_at / retries per policy
```

If the transaction rolls back, both the transfer and the outbox row disappear together. If it commits, the durable outbox row ensures a worker can publish it even after an application restart.

### 13.1. Outbox Example in Our Practice Schema

```sql
BEGIN;

UPDATE tx_scope_lab.accounts
SET balance = balance - 25
WHERE tenant_id = 10
  AND account_id = 101
  AND balance >= 25;

UPDATE tx_scope_lab.accounts
SET balance = balance + 25
WHERE tenant_id = 10 AND account_id = 102;

INSERT INTO tx_scope_lab.transfers (
    transfer_ref, tenant_id, from_account_id, to_account_id, amount
)
VALUES ('demo-outbox-001', 10, 101, 102, 25.00);

INSERT INTO tx_scope_lab.outbox (
    event_key, event_type, payload
)
VALUES (
    'demo-outbox-001',
    'TransferCompleted',
    jsonb_build_object('transfer_ref', 'demo-outbox-001', 'amount', 25.00)
);

SELECT event_key, event_type, sent_at
FROM tx_scope_lab.outbox
WHERE event_key = 'demo-outbox-001';

ROLLBACK;
```

After `ROLLBACK`, neither the transfer nor the outbox record for `demo-outbox-001` exists. Note this illustrates the atomicity boundary only: a real transfer must **verify debit and credit row counts, permissions, currency, idempotency, and concurrency** before committing.

### 13.2. Why Can an Outbox Still Publish Duplicates?

A publisher worker can experience this sequence:

```text
1. Read PENDING outbox row.
2. Publish successfully to broker.
3. Crash before marking sent_at.
4. Restart: outbox row still appears PENDING.
5. Publish the same event a second time.
```

An outbox ensures **event intent is not lost** after commit, not that the broker receives every message strictly once. Consumers must therefore be **idempotent**, backed by publisher retries and reconciliation.

## 14. Inbox: Safely Deduplicating Repeated Messages on the Consumer

A consumer may receive the same `event_id` multiple times. A common safeguard:

```text
BEGIN consumer DB transaction
    INSERT inbox(event_id) protected by UNIQUE constraint
    if event already existed -> skip business action
    if new -> UPDATE business data
COMMIT consumer DB
```

Illustrative schema:

```sql
CREATE TABLE consumer_inbox (
    event_id TEXT PRIMARY KEY,
    received_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

This applies to the **consumer's database**, not the lab schema above. The inbox insert and business update must execute **in the same local consumer transaction**—never commit the inbox row first before applying business changes, or a crash in between will permanently drop processing of the message.

### 14.1. Exactly-Once Requires Scoped Precision

A broker advertising “exactly-once processing” typically guarantees semantics strictly within its broker protocol boundary; that does not automatically make downstream SQL updates or HTTP calls execute once. You must specify **exactly-once with respect to which operation** and place deduplication or transactional coordination at that exact boundary.

## 15. Unknown COMMIT Outcome on Network Loss

```text
Application                       Database
-----------                       --------
COMMIT -------------------------> Committed successfully
          X network drops
No ACK received
```

The application cannot tell whether the database **committed or rolled back**. Retrying a transfer with a brand-new key risks **double-transferring money**.

### 15.1. Stable Idempotency Keys

Each critical operation needs a durable identifier:

```text
transfer_ref = T-2026-00042
Attempt 1 -> timeout
Attempt 2 -> keeps the exact same transfer_ref
```

The database needs a unique constraint or atomic claim mechanism on that key. Requests reusing the same key with a **different payload** (amount, account, tenant) must be rejected as mismatched rather than silently treated as valid retries.

### 15.2. Procedure When Commit Outcome Is Unknown

1. Re-establish connectivity or read through a reliable query channel.
2. Query ledger/transfer status by idempotency key.
3. If already recorded, return the confirmed outcome.
4. If absent and safe to retry, retry with **the same key**.
5. If uncertainty persists, leave in PENDING/UNKNOWN state for reconciliation; never assume “missing OK means rolled back.”

### 15.3. SELECT-Then-INSERT Is Insufficient

Two concurrent requests can both `SELECT`, find no existing `transfer_ref`, and both proceed. You need an **atomic unique claim inside the transaction** via unique constraints/locking and explicit conflict handling, not a racy pre-check `SELECT`.

## 16. Coordinating Across Multiple Databases

An e-commerce order workflow might touch:

```text
Order DB     -> create PENDING order
Inventory DB -> reserve stock
Payment DB   -> authorize payment
Email        -> send notification
```

Each database or service typically maintains its own local transaction. If Inventory committed stock reservation and Payment subsequently fails, **rolling back Order DB does not automatically release reserved inventory**.

### 16.1. Different Schemas Inside One DBMS

Two tables in different schemas within the same PostgreSQL database can be updated together by one connection in one local transaction. In MySQL/InnoDB, transactional tables across schemas on the same server instance can likewise participate in one transaction. SQL Server supports cross-database transactions within an instance in certain configurations, though remote servers and specialized topologies impose limits.

Never claim “different schemas always require 2PC.” The real boundary is the **transaction manager, storage engine, connection, and enlisted resources**.

### 16.2. Foreign Data Wrappers and Linked Servers

A SQL query using FDW, dblink, or linked servers can touch remote data sources. Never assume that simply because a remote access sits inside **one SQL statement**, rolling back the local database automatically rolls back all remote side effects across all drivers and failure modes. Verify transactional capabilities of the exact provider, driver, version, and protocol in use.

## 17. Two-Phase Commit (2PC) and XA

**Two-phase commit** coordinates an atomic commit decision across multiple protocol-compliant resource managers:

```text
             COORDINATOR
                  |
      +-----------+-----------+
      |                       |
   Database A               Database B
      |                       |
  PHASE 1: PREPARE        PHASE 1: PREPARE
  "Ready to commit?"      "Ready to commit?"
      |                       |
      +-----------+-----------+
                  |
        If all vote ready:
           PHASE 2: COMMIT
        Otherwise:
           PHASE 2: ABORT
```

### 17.1. Benefits

In supported topologies, a coordinator aligns participants behind a **single global commit/abort decision**, preventing one participant from committing unilaterally before knowing whether peers are ready.

### 17.2. Costs and Limitations

- Participants must hold locks and resources while prepared.
- Coordinator or network failures leave transactions **in-doubt**, requiring recovery protocols.
- Decision logs must be durable and monitored.
- Many databases, HTTP APIs, brokers, and cloud services do not support XA/2PC at all.
- End-to-end latency and availability become coupled across all participants.

**2PC is not as simple as “open BEGIN on two DBs and call it done.”**

### 17.3. PostgreSQL Prepared Transactions

PostgreSQL exposes low-level 2PC primitives:

```sql
BEGIN;
-- Transaction changes.
PREPARE TRANSACTION 'global-operation-001';

-- Later, per coordinator decision:
COMMIT PREPARED 'global-operation-001';
-- or ROLLBACK PREPARED 'global-operation-001';
```

This is a **syntax illustration, not an exercise to run casually**. Using prepared transactions requires configuring settings like `max_prepared_transactions` alongside a coordinator and recovery process. Forgotten prepared transactions hold locks and resources indefinitely, causing production incidents.

In enterprise Java, you may encounter JTA/XA transaction managers and `XADataSource`. A plain `@Transactional` annotation **does not automatically imply** a global XA transaction; verify resource enlistment and crash recovery explicitly.

## 18. Saga: Multiple Local Transactions with Compensating Actions

When independent services do not support 2PC, or workflows span long durations, teams often use a **saga**:

```text
1. Order:     create PENDING order    -> local COMMIT
2. Inventory: reserve inventory       -> local COMMIT
3. Payment:   authorize payment       -> local COMMIT
4. Order:     confirm order           -> local COMMIT
```

If step 3 fails:

```text
Inventory: release reserved stock   -> compensating transaction
Order:     mark CANCELED            -> compensating transaction
```

**Compensation is not a SQL `ROLLBACK` across databases.** Earlier steps already committed; compensation is a **new forward business transaction** requiring its own auditing, retries, and error handling.

### 18.1. Compensations Are Not Always Exact Mathematical Inverses

- Reserved stock can be released.
- An authorized payment can often be voided per contract.
- Captured funds usually require a refund workflow, not a simple undo.
- A delivered email has no guaranteed “unsend.”
- Shipped physical goods require a returns workflow.

Intermediate `PENDING` states, timeouts, compensation policies, and manual intervention runbooks must be designed upfront rather than improvised after an outage.

### 18.2. Orchestration vs. Choreography

| Approach | Description | Trade-offs |
| --- | --- | --- |
| **Orchestration** | A central coordinator drives next steps and compensations | Easier to trace complex flows, but coordinator state must be durable/recoverable |
| **Choreography** | Services react to domain events and emit subsequent events | Avoids central coordinator coupling, but harder to trace across many branches |

### 18.3. Eventual Consistency Is an Explicit Contract

After Inventory commits, Order may temporarily remain `PENDING`. That intermediate state is acceptable only when SLAs and recovery bounds are defined: systems must specify **how long waiting is acceptable**, when to retry, when to compensate, and when human intervention triggers.

## 19. Comparing Coordination Mechanisms

| Mechanism | Purpose | Limitations |
| --- | --- | --- |
| **Local transaction** | Atomic commit/rollback across scoped DB operations | Does not cover unenlisted connections or side effects |
| **XA/2PC** | Atomic global decision across protocol-compliant participants | Locking/recovery overhead; unsupported by many external services |
| **Saga** | Coordinates sequential local commits plus compensations | No global atomic rollback; requires intermediate states |
| **Transactional outbox** | Stores event emission intent alongside business COMMIT | May publish duplicates; needs worker and consumer dedup |
| **Transactional inbox** | Prevents duplicate business mutations on redelivered events | Only protects operations inside consumer's local transaction |
| **Idempotency key** | Allows safe request retries without duplicate business execution | Requires atomic key claim and payload matching |
| **Reconciliation** | Detects and resolves drift across independent sources | Detective, not preventive |

Reliable architectures commonly combine **local transactions + outbox + inbox + sagas + reconciliation**, rather than expecting one pattern to solve everything.

## 20. Never Hold Transactions Open Across Slow Service Calls

Classic anti-pattern:

```text
BEGIN DB
SELECT account FOR UPDATE
CALL payment provider (blocks 15 seconds)
UPDATE account
COMMIT DB
```

While waiting on HTTP, the open transaction holds locks and snapshots, causing:

- Other transactions to block.
- Deadlocks, lock timeouts, and collapsing throughput.
- Long-lived MVCC snapshots hindering vacuum/cleanup.
- Connection pool exhaustion because each in-flight request pins a connection.

Instead, design **reservations, state machines, outbox entries, or sagas** so DB transactions stay **short**, enclosing only the atomic SQL steps and committing quickly.

### 20.1. Locks Do Not Replace Unique Constraints

`SELECT ... FOR UPDATE` locks **existing rows matching the query**. It cannot lock a row that does not exist yet. Enforcing “no double-booking of the same seat” typically requires a unique/exclusion constraint or appropriate isolation semantics covering that invariant.

### 20.2. Isolation Does Not Replace Authorization

Even a `SERIALIZABLE` transaction will corrupt another tenant's data if an update writes `WHERE account_id = 101` while omitting `tenant_id`. Isolation governs concurrency interleaving, not access control.

## 21. Observability and Incident Investigation

When investigating reports like “the DB rolled back, yet business state still changed,” construct a **resource-by-resource timeline**:

```text
request_id / transfer_ref
connection/session A
connection/session B
actual BEGIN / COMMIT / ROLLBACK timestamps
SQL affected row counts and SQLSTATE
HTTP/broker calls and responses
outbox event IDs and consumer inbox IDs
commit vs. timeout timestamps
```

### 21.1. PostgreSQL: Inspecting Open Transactions

With appropriate monitoring privileges:

```sql
SELECT
    pid,
    state,
    xact_start,
    wait_event_type,
    wait_event
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start;
```

States such as `idle in transaction` and `idle in transaction (aborted)` expose connections holding transactions open without executing work. Other sessions' details may be restricted by privilege; never grant superuser to applications solely for monitoring.

### 21.2. Key Metrics to Monitor

- Transaction duration and open-transaction age.
- Lock waits, deadlocks, serialization failures, and timeouts.
- Rollback rates, retry rates, and retry-exhaustion counts.
- Outbox backlog, overdue pending events, and consumer lag.
- Stalled or overdue pending/compensating sagas.
- Operations ending in unknown `COMMIT` status.
- Discrepancies surfaced by ledger and state reconciliation jobs.

### 21.3. Protecting Sensitive Data in Logs

Logs should record correlation IDs, SQLSTATEs, row counts, connection IDs, and event keys while excluding unnecessary PII, payment credentials, tokens, or full sensitive payloads. Observability must never bypass data privacy controls.

## 22. Common Mental Traps

| Misconception | Why It Is Wrong | Sound Mental Model |
| --- | --- | --- |
| One HTTP request equals one transaction | A request can open multiple connections | Verify actual transaction contexts |
| Same PostgreSQL DB means rollback on one connection cancels all writes | Each connection holds its own transaction | Only statements inside the same scope roll back together |
| Same DataSource guarantees same connection | Pools assign connections per checkout | Use a shared transaction manager or single connection |
| Same thread always means same transaction | Proxies, async calls, and reactive contexts vary | Check framework propagation and context binding |
| `@Transactional` rolls back emails and HTTP calls | External resources do not enlist automatically | Use outbox, sagas, and idempotency |
| Sending email after COMMIT never loses messages | Process can crash right after COMMIT | Use transactional outbox |
| `ROLLBACK` after `COMMIT` undoes it | `COMMIT` permanently ended the transaction | Execute audited compensating transactions |
| `SAVEPOINT` is an independently committed sub-transaction | Savepoints live inside the outer transaction | `RELEASE` is not `COMMIT` |
| No exception means UPDATE succeeded | 0-row UPDATEs are valid SQL | Check affected row counts and invariants |
| `SERIALIZABLE` eliminates concurrency errors | DBMS can abort with `40001` | Retry the entire unit of work with bounds |
| Retrying every exception is safe | Business/constraint conflicts will not self-heal | Classify errors and preserve idempotency |
| Timeout on COMMIT proves rollback | DB may already have committed | Reconcile via durable idempotency key |
| Outbox means broker receives strictly once | Workers can crash before marking sent | Make consumers idempotent with inbox/dedup |
| Broker exactly-once covers downstream consumer DBs | Guarantees have protocol boundaries | Use transactional inbox + unique event ID |
| 2PC works with any HTTP service | Participants must implement XA/2PC | Use sagas/compensation for independent services |
| Sagas roll back like SQL | Individual steps already committed locally | Compensations are new forward actions |
| FDW/linked servers are automatically atomic everywhere | Depends on engine, provider, and protocol | Verify documentation and failure behavior |
| Cross-schema writes always require 2PC | One DB/connection handles multi-schema locally | Distinguish schemas from resource managers |
| Shared request ID in logs implies one transaction | Request ID is tracing metadata only | Prove boundaries via connection/transaction manager |
| Keeping transactions open longer is safer | Holds locks/snapshots and starves pools | Keep transactions short; use state machines |

## 23. Deep-Dive Learning Roadmap: Eight Stages from SQL to Reliable Systems

### Stage 1 — Local Transactions and Autocommit

**Master:** `BEGIN`/`START TRANSACTION`, `COMMIT`, `ROLLBACK`, `SAVEPOINT`, aborted transaction state, JDBC `autoCommit`.

**Practice:** run the two-session experiments in Sections 4–5; record values observed before and after `COMMIT`/`ROLLBACK`.

**Milestone:** explain clearly why an independent `COMMIT` on one connection cannot be undone by a `ROLLBACK` on another.

### Stage 2 — MVCC, Isolation, and Locking

**Master:** snapshots, read-your-own-writes, row locks, `READ COMMITTED`, `REPEATABLE READ`, `SERIALIZABLE`, lost updates, write skew.

**Practice:** hold `SELECT ... FOR UPDATE` in Session A while updating the same row in Session B; observe lock waits and reproduce a deadlock in a lab DB.

**Milestone:** distinguish deadlocks, lock timeouts, and serialization failures, and know when whole-transaction retries apply.

### Stage 3 — Connection Pooling and Frameworks

**Master:** single-Connection JDBC transactions, transaction managers, rollback rules, propagation, self-invocation, multi-DataSource pitfalls, async/reactive contexts.

**Practice:** write a test proving debit and credit on one connection roll back together; intentionally split across two connections to observe partial failure.

**Milestone:** read a multi-repository service method and trace exactly which SQL calls share each transaction.

### Stage 4 — Retries and Idempotency

**Master:** unique operation keys, atomic claims, payload consistency checks, timeouts/ambiguous COMMITs, error classification.

**Practice:** submit the same transfer request twice with identical keys; test timeout recovery after the DB already committed.

**Milestone:** never confuse a dropped ACK with rollback, and never execute duplicate business actions on retry.

### Stage 5 — Outbox/Inbox and Event Delivery

**Master:** business writes + outbox in one local transaction, at-least-once publishing, idempotent consumers, unique inbox tables, DLQs, and replay.

**Practice:** simulate a crash after publishing to a broker before marking `sent`, then verify the consumer avoids applying the mutation twice.

**Milestone:** state accurately what guarantees outbox, inbox, and brokers each provide.

### Stage 6 — Distributed Transactions and 2PC

**Master:** coordinators, `PREPARE`/`COMMIT`, in-doubt states, recovery, XA/JTA, prepared transaction monitoring.

**Practice:** diagram the state machines of a coordinator and two participants under network partitions. Avoid leaving orphaned prepared transactions on shared servers.

**Milestone:** explain blocking/recovery trade-offs and participant protocol prerequisites.

### Stage 7 — Sagas and Business Compensation

**Master:** orchestration, choreography, `PENDING`/`CONFIRMED`/`CANCELED` lifecycles, compensation, timeouts, retries, and manual intervention.

**Practice:** model `Order → Inventory → Payment`; inject a payment failure and design stock-release and order-cancellation steps.

**Milestone:** stop equating compensations with SQL `ROLLBACK`, and identify irreversible external effects.

### Stage 8 — Operations and Reconciliation

**Master:** distributed tracing, lock/transaction age monitoring, outbox lag, unknown commit resolution, reconciliation jobs, and runbooks.

**Practice:** inject duplicate/delayed events, monitor backlogs, and design audited corrective adjustments.

**Milestone:** answer confidently: “when a step times out without a reply, how do we determine true state and recover safely?”

## 24. Practice Exercises

Analyze the transaction boundaries before running each exercise. Run `UPDATE`/`DELETE` statements only in a lab database. For exercises that `COMMIT`, note the resulting balances and reset lab data before repeating.

### Exercise 1 — Two Backends

Open two `psql` windows and run `SELECT pg_backend_pid()`. If the PIDs differ, do the two windows share one transaction? Can a single backend PID serve multiple sequential transactions through a pool?

### Exercise 2 — Read-Your-Own-Writes

Session A runs `BEGIN` and debits 100 from account 101 without committing. Why does A see 900 while B under `READ COMMITTED` sees 1000? After A runs `ROLLBACK`, what does B see?

### Exercise 3 — COMMIT and Snapshots

Repeat Exercise 2, except A executes `COMMIT`. What can B observe upon re-reading under `READ COMMITTED`? How does behavior change if B is inside a `REPEATABLE READ` transaction holding an older snapshot?

### Exercise 4 — Cross-Connection Rollback

Session A debits 20 from account 101, B credits 20 to account 102 and commits, and A rolls back. Starting from 1000/500, what is the new sum of the two accounts? Why is this a business bug rather than a DBMS rollback bug?

### Exercise 5 — Temporary Tables

Session A runs `CREATE TEMP TABLE t(x INT)`; B tries querying `t`. Why can B not see it? Which tables in our lab allow two sessions to observe the same data?

### Exercise 6 — JDBC Transaction

Implement a service using `setAutoCommit(false)`, `PreparedStatement`, and `executeUpdate() == 1`. Throw an exception right after the debit to prove debit and credit commit or roll back atomically.

### Exercise 7 — Two-Connection Bug

Move the credit call onto connection B with autocommit enabled. Throw an exception after crediting and roll back A. Which rows keep changes, and how do you fix the design?

### Exercise 8 — Framework Propagation

An inner method using `REQUIRES_NEW` writes an audit row and commits; the outer method rolls back. Does the audit row remain? When is independently committing an attempt audit appropriate?

### Exercise 9 — Transactions with Async Threads

A `@Transactional` method spawns a new thread that writes to the DB. Can you assume the spawned thread joins the outer transaction? How should you verify context and connection management?

### Exercise 10 — Zero-Row UPDATE

Debit amount exceeds balance, so the debit `UPDATE` matches 0 rows, yet the credit runs afterward. Describe how to detect this via affected row count and roll back the entire operation.

### Exercise 11 — Outbox Rollback

Run the example in Section 13 ending with `ROLLBACK`. Confirm `tx_scope_lab.transfers` and `tx_scope_lab.outbox` contain no new rows. Why does directly sending an email not behave the same way?

### Exercise 12 — Duplicate Outbox Publish

A publisher sends an event and crashes before updating `sent_at`. Why can the event be published twice? Design an inbox with a unique event ID to block duplicate business mutations.

### Exercise 13 — Unknown Commit Outcome

The DB commits, yet the client times out before receiving the ACK. What happens if the client retries using a different `transfer_ref`? Why are a stable key and outcome verification essential?

### Exercise 14 — Serialization Retry

PostgreSQL returns SQLSTATE `40001`. Should you retry just the last statement or the whole transaction? If HTTP side effects exist, what protection is needed before retrying?

### Exercise 15 — Deadlock

Session A locks 101 then requests 102; B locks 102 then requests 101. Sketch the wait-for graph and propose lock ordering, shorter transactions, and bounded retries.

### Exercise 16 — Multiple Schemas

One PostgreSQL connection updates tables in both `sales` and `audit` schemas within the same database. Is XA required? Contrast this with updating two separate PostgreSQL databases over two connections.

### Exercise 17 — 2PC

Diagram the `PREPARE` and `COMMIT` phases. If the coordinator crashes after both participants vote `PREPARED`, what recovery is needed? Why must stale prepared transactions be monitored?

### Exercise 18 — Saga

Design Order/Inventory/Payment using `PENDING`, `RESERVED`, `CONFIRMED`, and `CANCELED` states. If payment fails after inventory commits, which compensations must execute?

### Exercise 19 — Non-Rollbackable Email

A confirmation email is sent before `COMMIT`, and then a final `INSERT` fails. Does `ROLLBACK` retract the email? Propose an outbox plus idempotent consumer fix.

### Exercise 20 — CDC and Data Warehouses

The source DB commits, yet the analytics warehouse does not show the new row yet. Did the local `COMMIT` fail? How should you measure CDC lag, snapshots, and watermarks?

### Exercise 21 — Tenant Isolation

In the lab schema, both tenant 10 and tenant 20 have `account_id = 101`. What happens if an `UPDATE` writes only `WHERE account_id = 101`? Does `SERIALIZABLE` replace checking `tenant_id`?

### Exercise 22 — Connection Pool Leaks

An application leaves connections `idle in transaction` for minutes. What effects does this have on locks, MVCC, vacuum, and the connection pool? Propose timeouts and cleanup practices.

### Exercise 23 — Simulated Production Incident

Logs say “ROLLBACK transaction,” yet the recipient's balance increased by 300. Construct a timeline covering connections A/B, autocommit, commit timestamps, and events, specifying what evidence to look for in code and logs.

### Exercise 24 — Selecting an Architecture

Pick local transaction, XA/2PC, saga, outbox, or inbox for each case:

1. Writing `order` and `order_items` in the same PostgreSQL database.
2. Saving an order and triggering an email notification.
3. Two XA-capable resources requiring one global commit.
4. Capturing payment through a non-XA HTTP API.
5. A consumer receiving potentially duplicate messages and updating a database.

### Exercise 25 — Full Service Design

Outline a funds transfer API featuring a stable `transfer_ref`, tenant/currency checks, debit/credit/ledger/outbox in one transaction, affected-row assertions, rollback/retry loops, unknown-commit reconciliation, an inbox consumer, transaction monitoring, and ledger reconciliation. State clearly which parts are **atomic** in the database versus **eventually consistent**.

## 25. Multi-Component Transaction Design Checklist

### Scope

- [ ] Do all statements requiring atomic commitment run inside **the same transaction context**?
- [ ] Could any repository, ORM call, or JDBC helper accidentally acquire a separate connection?
- [ ] Have autocommit settings and propagation behaviors been verified?
- [ ] Are any async or reactive operations escaping the transaction scope?
- [ ] Are there external DB, HTTP, queue, email, or object-storage calls inside the flow?

### Correctness

- [ ] Do `WHERE` clauses include tenant IDs, keys, and status predicates?
- [ ] Are affected row counts and business invariants checked explicitly?
- [ ] Are unique constraints and locking sufficient to prevent race conditions?
- [ ] Do requests/events carry idempotency keys with payload comparison?
- [ ] Are critical side effects protected by outbox/inbox or reliable coordination?

### Errors and Recovery

- [ ] Do exceptions properly roll back the connection, including mid-flow failures?
- [ ] Are deadlock/serialization errors classified separately for bounded retries?
- [ ] Is there a reconciliation lookup when a `COMMIT` acknowledgment is lost?
- [ ] Do sagas define explicit compensations and pending/timeout handling?
- [ ] Is there a reconciliation runbook for data drift or event backlogs?

### Operations

- [ ] Are transactions short, never holding locks across slow UI or external API calls?
- [ ] Are transaction age, lock waits, rollbacks, retries, and outbox lag monitored?
- [ ] Do logs record request/operation keys without exposing sensitive payloads or PII?
- [ ] Have syntax and transactional semantics been verified on the target DBMS and version?

## 26. Summary Decision Diagram

```text
                  BUSINESS REQUEST
                         |
                         v
            Where do operations live?
                         |
             +-----------+-----------+
             |                       |
             v                       v
    Single local DB txn?     Multiple sources / side effects?
             |                       |
             v                       v
      BEGIN on connection     Choose consistency model
      UPDATE/INSERT/DELETE           |
      CHECK affected rows    +-------+---------+
      COMMIT or ROLLBACK     |                 |
             |               v                 v
             v             XA/2PC            Saga
        Local ACID      Coordinator +     Local commits +
                          recovery         compensations
                                               |
                          +--------------------+
                          |
                          v
                 Outbox / inbox / idempotency
                          |
                          v
                   Retry + monitoring +
                   reconciliation + runbook
```

## 27. Conclusion

**The limits of a single-connection transaction** are defined not by the number of SQL statements or tables, but by **the scope of operations actually managed and committed/rolled back together by one transaction manager**. Two separate connections execute independent transactions even against the same database, whereas one connection can update multiple schemas within supported bounds. A local `ROLLBACK` never cancels an independent `COMMIT` on another connection, nor does it retract sent emails, HTTP requests, or broker messages.

When building applications, verify **connections, autocommit, framework propagation, concurrency, isolation, affected row counts, and ambiguous COMMIT failures**. Across distributed services, local transactions still protect individual boundaries while **XA/2PC, sagas, outbox/inbox, idempotency, and reconciliation** address distinct coordination needs—no single mechanism replaces all others.

The best path to deep mastery is **reproducing failures across two PostgreSQL sessions**, experimenting with JDBC/connection pools, injecting network drops and contention, implementing outbox/inbox flows, modeling sagas, and practicing operational recovery. Once you can answer with certainty **“which operation sits in which transaction, who committed, what ROLLBACK still undoes, and how to recover after a dropped connection?”**, you have a solid foundation for engineering reliable data systems.
