# Analyzing ACID Through a Two-Account Money Transfer Example

## 1. The Problem: Transferring 300 Units from An to Binh

Suppose a simplified banking system stores balances for two accounts:

| Account | Account Holder | Balance Before Transfer |
| --- | --- | ---: |
| 101 | An | 1,000 |
| 202 | Binh | 500 |
| **Total** | | **1,500** |

An wants to transfer **300** units to Binh's account. When the transaction succeeds, the outcome must be:

| Account | Initial Balance | Change | Balance After Transfer |
| --- | ---: | ---: | ---: |
| An (101) | 1,000 | −300 | 700 |
| Binh (202) | 500 | +300 | 800 |
| **Total** | **1,500** | **0** | **1,500** |

From a business perspective, this is **one money transfer operation**. From an SQL perspective, it requires at least **two data updates**:

```sql
UPDATE accounts SET balance = balance - 300 WHERE account_id = 101;
UPDATE accounts SET balance = balance + 300 WHERE account_id = 202;
```

If both statements execute independently and the system crashes midway, money could be deducted from An's account without being credited to Binh. If two transfer requests run concurrently, both could rely on stale balances and make wrong decisions. If data only lives in memory without durable persistence, a transfer reported as successful could disappear after a crash.

That is why a transactional database management system needs the **ACID** model:

- **A — Atomicity:** Either the entire transfer operation succeeds, or none of it is accepted.
- **C — Consistency:** A valid transaction moves data from a state satisfying business rules to a state that also satisfies those rules.
- **I — Isolation:** Concurrent transactions are controlled to avoid interactions that corrupt data; exact guarantees depend on the *isolation level*.
- **D — Durability:** Once the system confirms a successful `COMMIT`, the committed outcome must survive failures according to the DBMS's storage guarantees.

All four properties protect the same transaction, yet each solves a **different class of problem**. We will use this same money transfer example to clearly distinguish each property.

## 2. Data Model and Hands-On Environment

The commands below use **PostgreSQL 16** for illustration. You can practice using an existing PostgreSQL installation or Docker. The examples focus on ACID concepts; syntax and row-locking mechanics may differ in MySQL, SQL Server, Oracle, or other DBMSs.

### 2.1. Creating the Database with Docker (Optional)

If you do not have PostgreSQL installed, open a terminal on a machine with Docker running:

```powershell
docker run --name acid-transfer-lab -e POSTGRES_USER=lab_user -e POSTGRES_PASSWORD=lab_password -e POSTGRES_DB=acid_lab -p 127.0.0.1:55433:5432 -d postgres:16
```

Check that the server is ready:

```powershell
docker exec acid-transfer-lab pg_isready -U lab_user -d acid_lab
```

Open **Terminal A**:

```powershell
docker exec -it acid-transfer-lab psql -X -U lab_user -d acid_lab
```

When you need to test two concurrent transactions, open **Terminal B** and run the same connection command. The two windows must be **two separate PostgreSQL connections**; you can verify this by running `SELECT pg_backend_pid();` in each window and confirming two different PIDs.

The password above is strictly for a local practice environment, not for production systems. If you already have PostgreSQL, simply open two connections to the same database and skip the Docker commands.

### 2.2. Creating the Accounts and Transfer Log Tables

Run the SQL in **one** `psql` window:

```sql
-- Run only in the practice database: tables with these names will be dropped.
DROP TABLE IF EXISTS transfer_log;
DROP TABLE IF EXISTS accounts;

CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    owner_name TEXT NOT NULL,
    balance BIGINT NOT NULL CHECK (balance >= 0)
);

CREATE TABLE transfer_log (
    transfer_id TEXT PRIMARY KEY,
    from_account_id BIGINT NOT NULL REFERENCES accounts(account_id),
    to_account_id BIGINT NOT NULL REFERENCES accounts(account_id),
    amount BIGINT NOT NULL CHECK (amount > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (from_account_id <> to_account_id)
);

INSERT INTO accounts (account_id, owner_name, balance)
VALUES
    (101, 'An', 1000),
    (202, 'Binh', 500);

SELECT account_id, owner_name, balance
FROM accounts
ORDER BY account_id;
```

Here, `balance` uses `BIGINT` and stores **whole currency units** to focus on transactions and avoid floating-point rounding issues. In a real application, you can use integers in the smallest currency unit or `NUMERIC` with explicit rounding rules.

The `accounts` table has three noteworthy constraints:

1. `PRIMARY KEY` ensures each account has a unique ID.
2. `NOT NULL` prevents balance and owner name from being omitted.
3. `CHECK (balance >= 0)` blocks updates that would make the balance negative.

The `transfer_log` table uses a unique `transfer_id` to record a transfer request and help handle retried requests. This is a simplified transfer history for learning purposes, **not yet a full double-entry accounting ledger**. Recording this log entry must also reside in the same transaction as the debit and credit.

> The `DROP TABLE` statements in the example are only appropriate for a practice database. Never run them on data you need to keep.

## 3. Transferring Money in One Transaction: The Happy Path

With only two `UPDATE` statements and no `BEGIN`, PostgreSQL in standard autocommit mode commits **each statement separately**. To group them into a single unit of work, use an explicit transaction.

In Session A, run step by step:

```sql
BEGIN;

-- Lock both accounts up front, in a consistent account_id order.
SELECT account_id, balance
FROM accounts
WHERE account_id IN (101, 202)
ORDER BY account_id
FOR UPDATE;

-- Debit; execute only if balance is still sufficient.
UPDATE accounts
SET balance = balance - 300
WHERE account_id = 101
  AND balance >= 300
RETURNING account_id, balance;

-- Credit the exact debited amount to the destination account.
UPDATE accounts
SET balance = balance + 300
WHERE account_id = 202
RETURNING account_id, balance;

-- Record the transfer request within the same transaction.
INSERT INTO transfer_log (
    transfer_id, from_account_id, to_account_id, amount
) VALUES (
    'transfer-demo-001', 101, 202, 300
);

COMMIT;
```

**Mandatory conditions for allowing `COMMIT`:** `SELECT ... FOR UPDATE` must find **both accounts**; both `UPDATE ... RETURNING` statements must affect **exactly one row**; and the log insert must succeed. If any condition fails, the application must execute `ROLLBACK` instead of `COMMIT`. In the practice terminal, you observe each statement's result and decide manually; the SQL snippet above illustrates the **happy path**, not a program with automatic checks and branching.

After committing successfully, inspect the state:

```sql
SELECT account_id, balance
FROM accounts
ORDER BY account_id;

SELECT transfer_id, from_account_id, to_account_id, amount
FROM transfer_log;
```

Expected balances are `700` and `800`, still summing to `1500`; the log contains one record, `transfer-demo-001`.

### 3.1. Why Lock Both Accounts?

`SELECT ... FOR UPDATE` instructs PostgreSQL to lock the selected rows. While Transaction A has not finished, another transaction attempting to update those same rows must wait or encounter a timeout depending on configuration. Acquiring locks in a **consistent order** reduces deadlock risk across opposing transfer flows.

Row locking is one way to coordinate concurrent transfers. You still need the `balance >= 300` check inside the `UPDATE`, because the balance could change across requests or another write path might not follow the locking protocol.

### 3.2. Transaction Boundary

```text
BEGIN
  |
  +-- Lock accounts 101 and 202
  |
  +-- Debit 300 from account 101
  |
  +-- Credit 300 to account 202
  |
  +-- Insert into transfer_log
  |
  +-- All succeeded?
          | Yes -> COMMIT   -> 700 / 800, log recorded
          | No  -> ROLLBACK -> 1000 / 500, no log recorded
```

A database transaction takes effect within the **scope of the database and connection participating in that transaction**. Sending a notification email, calling an external bank API, or writing to an independent service is not automatically undone by `ROLLBACK`; those steps require additional design.

## 4. A — Atomicity: All or Nothing

**Atomicity** treats the debit, credit, and log insertion as **an indivisible unit that cannot partially complete**. The DBMS must guarantee that when a transaction aborts, its changes never become committed data.

### 4.1. Testing a Failure After Debiting

Reset the test data by running this in one session while no other transaction is open:

```sql
TRUNCATE TABLE transfer_log;
UPDATE accounts SET balance = 1000 WHERE account_id = 101;
UPDATE accounts SET balance = 500  WHERE account_id = 202;
```

Then run:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 300
WHERE account_id = 101
RETURNING account_id, balance;

-- Simulate detecting an error before crediting:
ROLLBACK;

SELECT account_id, balance
FROM accounts
ORDER BY account_id;
```

The `UPDATE` inside the transaction returns `700`. This does **not** mean the debit was committed. After `ROLLBACK`, balances return to `1000` and `500`. If the transaction had also inserted an uncommitted `transfer_log` row, that row would be undone too.

Real-world failure scenarios include: destination account does not exist, a constraint is violated, the program cancels the request, an exception is thrown, or an SQL statement fails. In PostgreSQL, when a statement raises an error inside an explicit transaction, the transaction enters an aborted/error state; `ROLLBACK` is required to exit and discard uncommitted changes.

### 4.2. What Happens Without Atomicity?

Suppose the accounts start at `1000` and `500`:

| Step | Debit An | Credit Binh | Result |
| --- | --- | --- | --- |
| Before transfer | No | No | 1000 / 500 |
| Debit statement committed separately | Yes | No | 700 / 500 |
| Service crashes before crediting | Yes | No | **Total drops to 1200** |
| Both statements in one transaction and `ROLLBACK` | Undone | Not run | **1000 / 500** |

The problem is not whether each individual `UPDATE` statement is valid; each statement can execute cleanly on its own. Atomicity guarantees that the **group of operations** is handled as a single transaction.

### 4.3. Atomicity Does Not Mean Every Statement Automatically Detects Business Errors

If the debit statement affects zero rows due to insufficient funds, PostgreSQL does not automatically infer that the whole transfer request must abort. For example:

```sql
UPDATE accounts
SET balance = balance - 2000
WHERE account_id = 101
  AND balance >= 2000
RETURNING account_id, balance;
```

The result is `UPDATE 0`, which is not an SQL error. If the program proceeds to credit `2000` to the destination account and runs `COMMIT`, it creates money out of thin air even though all statements were inside one transaction. **The application must check the updated row count** and `ROLLBACK` if the transfer condition is not met.

This is the bridge between **Atomicity** and **Consistency**: the DBMS guarantees rolling back the entire transaction, yet the programmer must decide **when the transaction is allowed to commit**.

## 5. C — Consistency: Preserving Valid Data Rules

**Consistency** means that every **accepted** transaction moves the database from an initially valid state to a new valid state, according to database constraints and properly designed, checked, and enforced business rules.

For this zero-fee internal transfer example, the invariants are:

```text
balance(101) >= 0
balance(202) >= 0
amount > 0
from_account_id != to_account_id
balance(101) + balance(202) = 1500
```

The last invariant holds specifically for this two-account system when there are no deposits, withdrawals, fees, or out-of-model transactions.

### 5.1. Constraints Enforced by the Database

```sql
balance BIGINT NOT NULL CHECK (balance >= 0)
```

The `CHECK` constraint protects **each account row** against negative balances. If you try to deduct `2000` from an account with `1000` using a statement without `balance >= 2000`, PostgreSQL rejects the command for violating `CHECK`.

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 2000
WHERE account_id = 101;

-- PostgreSQL reports a CHECK violation; transaction enters aborted state.
ROLLBACK;
```

`PRIMARY KEY`, `FOREIGN KEY`, `NOT NULL`, `UNIQUE`, and `CHECK` prevent many invalid states. However, a per-row `CHECK` constraint **does not automatically ensure** that the combined balance across both accounts is conserved.

### 5.2. Business Rules Enforced by Application Code or Appropriate Mechanisms

To conserve the total balance in this example, the program must debit and credit the **exact same amount**, target the right accounts, verify both accounts exist, and commit only when every step succeeds.

| Rule | Illustrative Enforcement | If Missing |
| --- | --- | --- |
| Each account exists uniquely | `PRIMARY KEY` | Duplicate account IDs could exist |
| Non-negative balance | `CHECK (balance >= 0)` and `UPDATE` predicate | Could allow overdrafts |
| Positive transfer amount | `CHECK (amount > 0)` and input validation | `0` or negative requests could slip through |
| Valid source and destination accounts | `FOREIGN KEY`, `SELECT ... FOR UPDATE`, and row-count checks | Could debit without crediting a valid target |
| Internal total money conserved | Equal debit and credit in the **same transaction** | Money could be created or lost |
| One request never executed twice | Unique `transfer_id` key and proper retry handling | A retried request could transfer money twice |

A transaction **can still violate business logic** if the application has buggy logic that does not trip any constraint. Therefore, Consistency is the result of **data modeling + constraints + transaction logic + concurrency control**, not merely wrapping code in `BEGIN` and `COMMIT`.

### 5.3. Invariants Are Not a Single Check Outside the Transaction

Suppose a program reads a balance of `1000`, decides that is enough to transfer `800`, and only later begins a debit transaction. In the gap between checking and updating, another transaction may have already debited `300`. Relying on the stale balance leads to a wrong decision.

Checks based on sufficient balance must be placed **inside the transaction's synchronization scope**, such as using `SELECT ... FOR UPDATE` and a conditional update:

```sql
UPDATE accounts
SET balance = balance - 800
WHERE account_id = 101
  AND balance >= 800
RETURNING balance;
```

The program proceeds to the credit step only if this statement returns one row. The `UPDATE` checks the condition against the row state handled atomically by PostgreSQL alongside the update, avoiding reliance on a value read in an earlier step.

## 6. I — Isolation: Two Transfer Transactions Running Concurrently

**Isolation** addresses the question: what happens if two requests access those same accounts at the same time?

Suppose An currently has `1000`:

- **Transaction A:** transfers `300` from An to Binh.
- **Transaction B:** wants to transfer another `800` from An to another account.

If both A and B independently read the initial balance `1000` and both conclude funds are sufficient, both requests might be accepted even though the combined debit is `1100`. The system must synchronize checking and updating—or force one transaction to retry—so decisions rest on valid state.

### 6.1. Observing Two Sessions with `SELECT ... FOR UPDATE`

Reset the data to `1000 / 500` as in section 4.1. Open two separate PostgreSQL connections. In the example below, B only **tests** debiting `800`; there is no need to create a third account.

| Step | Session A | Session B |
| ---: | --- | --- |
| 1 | `BEGIN;` | |
| 2 | `SELECT ... WHERE account_id IN (101, 202) ORDER BY account_id FOR UPDATE;` | |
| 3 | | `BEGIN;` |
| 4 | | `SELECT ... WHERE account_id = 101 FOR UPDATE;` → **waits** |
| 5 | Debits 300 from An, credits 300 to Binh | Still waiting for lock |
| 6 | `COMMIT;` | Unblocked, proceeds |
| 7 | | Sees new balance `700` |
| 8 | | Wants to debit 800, insufficient funds → `ROLLBACK;` |

In **Session A**:

```sql
BEGIN;

SELECT account_id, balance
FROM accounts
WHERE account_id IN (101, 202)
ORDER BY account_id
FOR UPDATE;
```

Keep Session A open and uncommitted. Then in **Session B**:

```sql
BEGIN;

SELECT account_id, balance
FROM accounts
WHERE account_id = 101
FOR UPDATE;
```

Session B blocks waiting on row 101 locked by A. Return to **Session A**:

```sql
UPDATE accounts
SET balance = balance - 300
WHERE account_id = 101 AND balance >= 300;

UPDATE accounts
SET balance = balance + 300
WHERE account_id = 202;

COMMIT;
```

Once A commits, B's waiting query resumes and returns balance `700` under PostgreSQL's `READ COMMITTED` isolation level. B tries:

```sql
UPDATE accounts
SET balance = balance - 800
WHERE account_id = 101
  AND balance >= 800
RETURNING balance;

ROLLBACK;
```

The update affects **0 rows** because `700 < 800`. B rejects the transfer request and rolls back. Transaction A succeeded; final balances are `700 / 800`. That is the required behavior when negative balances are disallowed.

### 6.2. Isolation Is Not Simply "Running Everything One After Another"

In practice, DBMSs try to run many transactions **overlapping** in time to utilize resources efficiently. Some operations run in parallel; some must wait on locks; some transactions encounter conflict errors and must re-run.

The **isolation level** defines which concurrency phenomena are permitted or prevented. In PostgreSQL:

| Isolation Level | Key Meaning in the Money Transfer Example |
| --- | --- |
| `READ COMMITTED` | Each statement receives a snapshot of committed data as of the start of that statement; a later query in the same transaction can see new commits from other sessions. |
| `REPEATABLE READ` | Uses a consistent transaction-wide snapshot; avoids many observable changes between reads, yet may still allow anomalies not equivalent to a serial schedule. |
| `SERIALIZABLE` | Guarantees outcomes equivalent to some valid serial execution order; the DBMS may abort a transaction with a serialization error and the application must retry the entire transaction. |

PostgreSQL's default is normally `READ COMMITTED`. You can check it with:

```sql
SHOW default_transaction_isolation;
```

To start a transaction at a specific isolation level:

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
-- Execute the entire transfer operation.
COMMIT;
```

Under `SERIALIZABLE`, the program must have a strategy to retry the **entire transaction** upon encountering a serialization error (SQLSTATE `40001`). Mechanisms and behaviors at different isolation levels cannot be deduced simply from the name ACID.

### 6.3. Three Easily Confused Concurrency Issues

**Dirty read:** If B reads balance `700` after A debited `300` and A later rolls back, B would have acted on data that never became official state. Ordinary `SELECT` queries in PostgreSQL `READ COMMITTED` never read A's uncommitted changes.

**Lost update:** Two programs both read the initial balance and then write back precomputed balances; one write can overwrite the other's change. For instance, both read `1000`; A computes `700`, B computes `200`, and both run `UPDATE accounts SET balance = <computed value>`. Without concurrency control, the final balance may reflect one debit and lose the other. Avoid designs relying on stale computed values; use conditional atomic updates, locks, or appropriate versioning.

**Write skew:** Two transactions read a shared condition spanning multiple rows, then update **different rows**; each individual update is valid, yet the overall rule is broken. Examples include minimum combined balance rules or keeping at least one account above a reserve threshold. Lock the appropriate dataset, use suitable constraints, or use `SERIALIZABLE` with retries to protect cross-row invariants, depending on the problem.

An atomic transaction does not automatically have enough Isolation. **Grouping debit and credit into one block** still does not guarantee that the "sufficient funds?" decision is accurate if concurrent transactions rely on stale reads.

## 7. D — Durability: `COMMIT` Succeeds, Then the Server Crashes

Suppose A transfers `300` and receives a `COMMIT` success response. Immediately afterward, the application process terminates, the network drops, or the database server must restart.

**Durability** requires that committed transaction state survives crashes per the DBMS's guarantees: An has `700`, Binh has `800`, and the `transfer-demo-001` record still exists. A transaction that only modifies volatile memory and vanishes after a restart does not meet this expectation.

### 7.1. How Does PostgreSQL Achieve Durability?

PostgreSQL uses **Write-Ahead Logging (WAL)**. Simply put, information needed for transaction recovery is written to a durable log according to the rule of writing log records before the corresponding data pages. After a sudden shutdown, PostgreSQL replays WAL records to restore committed changes and handle in-flight transactions.

With standard settings of `fsync = on` and `synchronous_commit = on`, the server waits until WAL durability conditions are met before confirming commit. However, actual guarantees depend on PostgreSQL configuration, storage devices, OS settings, and deployment architecture.

You can inspect these settings:

```sql
SHOW fsync;
SHOW synchronous_commit;
```

If tuned for performance—for example by changing log-sync policies—there may be a window in which recently acknowledged transactions can be lost. Therefore, you cannot make an absolute durability claim while ignoring configuration.

### 7.2. Observing Persistence After Restart

If you are using the `acid-transfer-lab` container and have successfully **committed**:

1. Exit the `psql` windows using `\q`.
2. In your OS terminal, run `docker restart acid-transfer-lab`.
3. Reconnect with `docker exec -it acid-transfer-lab psql -X -U lab_user -d acid_lab`.
4. Run the queries:

```sql
SELECT account_id, balance
FROM accounts
ORDER BY account_id;

SELECT transfer_id, amount
FROM transfer_log
ORDER BY created_at;
```

If you previously completed `transfer-demo-001` and have not reset the data, you will see `700 / 800` along with the transfer log. This is a hands-on illustration of **committed data surviving a process/container restart**; it is not an exhaustive verification against all forms of power loss or storage hardware failure.

**Note:** `docker restart` preserves the existing container filesystem. By contrast, deleting a container without properly configured persistent storage volumes can lose data. Transaction durability does not mean data survives forever if an operator deliberately deletes storage, nor does it replace backups, replication, or disaster recovery plans.

### 7.3. Uncommitted Changes Are Not Durable

If A has debited the balance without committing, and Session A disconnects or the PostgreSQL process terminates, the database must treat the unfinished transaction as unaccepted. After recovery, uncommitted changes **must never appear as a completed transfer**.

Thus:

- **Atomicity** handles whether a transaction completes as a whole or is undone.
- **Durability** handles retaining *successfully committed* state across failures.

The two properties complement each other during recovery.

## 8. Viewing the Same Failure Across All Four ACID Properties

The same `300` transfer request can be examined from four distinct angles:

| Failure or Scenario | Related Property | Condition for Correct Outcome |
| --- | --- | --- |
| Debited An, then failed before crediting Binh | **Atomicity** | Roll back the entire transaction, returning to `1000 / 500` |
| Overdraft or crediting a different amount than debited | **Consistency** | Do not commit transactions violating constraints and business invariants |
| Two requests try to debit An simultaneously | **Isolation** | Checks and updates are synchronized; one request may wait, fail, or retry |
| Transaction committed, server restarts | **Durability** | Preserve `700 / 800` and transfer log per storage guarantees |
| Same request resent after network drops while receiving response | **Application-level Idempotency** | Do not transfer twice; identify request by unique key and inspect prior result |

The last row is an important extension: ACID **does not automatically ensure** a client's request is processed exactly once across an unreliable network. If `COMMIT` actually succeeded but the response to the application was lost, the application may not know the outcome and resend the request.

## 9. From ACID to Safe Transfers When Applications Must Retry

Suppose the application sends a transfer command with `transfer_id = 'transfer-demo-001'`. After sending `COMMIT`, the connection drops before the application receives confirmation. There are two possibilities:

1. The transaction committed: money moved, log recorded.
2. The transaction did not commit: money did not move.

The application should not blindly resend the operation with a **new ID**, as that could transfer money twice. Instead, use a **stable request ID** and check that ID's status:

```sql
SELECT transfer_id, from_account_id, to_account_id, amount
FROM transfer_log
WHERE transfer_id = 'transfer-demo-001';
```

If the record exists and matches the request parameters, that proves the transaction committed in this practice model, since the log was written in the **same transaction** as the balance updates. If not found, the application can re-evaluate conditions and retry with the **same identifier**; the unique key on `transfer_id` prevents two duplicate attempts from committing two log entries.

You must also handle the case where the ID already exists yet the account IDs or amount **differ** from the current request; that must not be treated as a valid retry. In a production system, the application may also use request status columns, error codes, retry limits, and race-condition guards. A unique key is only **one piece** of an idempotency mechanism.

### 9.1. Application-Layer Business Flow Pattern

```text
Receive transferId, from, to, amount
      |
      v
Validate inputs (amount > 0, from != to, ...)
      |
      v
Check if transferId already has a committed result
      |
      +-- Exists and matches payload --> Return prior result
      |
      +-- Exists with different payload --> Reject key conflict
      |
      v
BEGIN TRANSACTION
      |
      v
Lock required accounts in deterministic order
      |
      v
Verify both accounts exist and source has sufficient funds
      |
      +-- Condition fails --> ROLLBACK, return business error
      |
      v
Debit source; credit destination; insert transferId
      |
      +-- Any step fails --> ROLLBACK
      |
      v
COMMIT
      |
      v
Return result to caller
```

Checking the ID before starting the transaction saves unnecessary work, yet **is not enough to stop races** between two concurrent requests. The unique `transfer_id` key at log-insert time and a transaction wrapping all writes serve as the final protection in this example. If a duplicate-key error occurs, the application must roll back, query the committed result, and compare payloads before responding.

### 9.2. What Can a Single ACID Transaction Cover?

The example above places both account balances and the transfer log in the **same PostgreSQL database**, so a local transaction covers all operations.

If money leaves this database for **another database or another service**, you cannot assume a PostgreSQL `COMMIT` automatically commits or rolls back the other side. The system may require distributed transactions, Sagas, outbox patterns, compensating actions, and architectural idempotency handling. Local ACID transactions are an essential foundation, yet do not by themselves coordinate multiple systems.

## 10. Self-Reasoning Practice

Start from `An = 1000`, `Binh = 500`; assume no fees or other activity. Predict the outcome before reading the explanation.

### Scenario A: Debit Then Rollback

```sql
BEGIN;
UPDATE accounts SET balance = balance - 300 WHERE account_id = 101;
ROLLBACK;
```

**Result:** An still has `1000`; Binh still has `500`. The property directly demonstrated is **Atomicity**, because the transaction's changes were discarded.

### Scenario B: Debit 300, Credit 250, Then Commit

```sql
BEGIN;
UPDATE accounts SET balance = balance - 300 WHERE account_id = 101;
UPDATE accounts SET balance = balance + 250 WHERE account_id = 202;
COMMIT;
```

**Result without additional constraints or checks:** An has `700`, Binh has `750`, total equals `1450`. Both rows still have non-negative balances, so existing `CHECK` constraints do not block this bug. **Business-level Consistency is violated** even though the transaction committed atomically. To prevent this, the program must ensure debits and credits match, or use an appropriate ledger design/constraints.

### Scenario C: A and B Both Debit Based on Stale Balances

Two sessions both observe An having `1000`. A wants to debit `300`; B wants to debit `800`. If the application computes new balances from earlier reads and overwrites with absolute values, lost updates or overdraft decisions can occur. **Isolation** and a synchronized check/update flow are required: lock the account, use `UPDATE ... WHERE balance >= amount`, or apply techniques matching the chosen isolation level.

### Scenario D: Commit Reported Successful, Then Server Restarts

The transaction debited `300`, credited `300`, recorded the log, and `COMMIT` succeeded. When the server restarts, the committed data must still exist per the database's **Durability** guarantees and storage configuration. Backups and retention policies remain necessary for accidental deletion or hardware failure.

### Scenario E: Customer Resends the Exact Same Request After a Network Error

Never create a new transfer transaction simply because the previous response was lost. Check the original `transfer_id`, determine the committed outcome, and use **idempotency** to avoid repeating the operation. This is a reliability requirement that sits alongside ACID.

## 11. Cleanup and Resetting Data

After testing, ensure every `psql` window has `COMMIT`ted or `ROLLBACK`ed any open transaction. To reset the example to its initial state, use one session:

```sql
BEGIN;

DELETE FROM transfer_log;

UPDATE accounts SET balance = 1000 WHERE account_id = 101;
UPDATE accounts SET balance = 500  WHERE account_id = 202;

COMMIT;

SELECT account_id, balance FROM accounts ORDER BY account_id;
```

Do not run the reset while another session holds row locks unless you intend for the statement to wait. To exit `psql`, use `\q`. If you created a dedicated container for learning and no longer need the data, stop and remove it with:

```powershell
docker stop acid-transfer-lab
docker rm acid-transfer-lab
```

Removing the practice container may permanently delete the data inside it; never run this on containers serving real work.

## 12. Remembering ACID Through a Transfer Story

A request to transfer `300` from An to Binh is considered complete only when the debit, credit, and transfer log are accepted as **one transaction** (**Atomicity**); balances and money-conservation rules remain valid (**Consistency**); concurrent requests do not make wrong decisions on stale state or cause unhandled conflicts (**Isolation**); and once `COMMIT` is confirmed, the outcome does not vanish just because a connection drops or the server restarts (**Durability**).

Therefore, when analyzing a transfer bug, identify the **transaction boundary**, the **business invariants**, the **overlapping concurrent transactions**, and the **commit confirmation point**. Those four questions help pinpoint whether a bug belongs to business logic, concurrency control, exception handling, or storage durability—rather than looking at a single SQL statement in isolation.
