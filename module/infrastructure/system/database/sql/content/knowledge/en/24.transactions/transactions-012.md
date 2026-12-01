# Identifying Deadlocks, Serialization Failures, and Retry Boundaries in SQL Transactions

An application may run flawlessly with a single user yet fail sporadically when multiple processes update data concurrently. Some transactions **wait on locks**, some encounter a **deadlock**, some are rejected with a **serialization failure**, and some have already failed while the application keeps trying to execute more SQL statements inside the aborted transaction state.

The hard part is not just recognizing the error message. More importantly, it is answering this question:

> When a transaction fails due to concurrency contention, should you retry the **last statement** or **the entire sequence of reading, validating, computing, and writing data**?

In most scenarios where PostgreSQL reports a deadlock or serialization failure, you must **abort the failed transaction and retry the entire unit of business work** in a new transaction. Re-running only the final `UPDATE` statement risks relying on stale reads and outdated decisions. And if you accidentally invoke an external API on every retry attempt, users may be charged or notified multiple times.

This lesson belongs to the **Database SQL** module, **SQL Transactions** chapter. It uses PostgreSQL to illustrate concepts, explain SQLSTATE codes, simulate two concurrent sessions, distinguish lock issues from isolation errors, design retry boundaries, and provide Java/JDBC examples and exercises with solutions.

## 1. Four Easily Confused Phenomena

| Phenomenon | Description | Example | What to do |
|---|---|---|---|
| **Lock wait** | A transaction waits for a resource held by another transaction | B waits for A to release the lock on row 10 | Identify the blocker, lock duration, and root cause |
| **Deadlock** | Multiple transactions form a **wait cycle** | A holds row 10 and waits for 20; B holds 20 and waits for 10 | One transaction is aborted; inspect SQLSTATE `40P01` |
| **Serialization failure** | A concurrent read/write schedule cannot satisfy serializability guarantees | Two people both see 2 on-call doctors and each lets a different doctor take leave | Roll back and consider retrying the whole transaction; inspect `40001` |
| **Lost update** | A change is overwritten because an operation used a stale read value | A and B both read counter=0 and both write counter=1 | Use atomic updates or appropriate versioning/locking |

Two closely related cases also exist:

- **Unique conflict:** two transactions attempt to insert the same unique key; PostgreSQL typically reports `23505` if the SQL statement lacks proper conflict handling.
- **Timeout/cancel:** a SQL statement is canceled because it timed out or could not acquire a lock immediately; you cannot conclude a deadlock solely from the word “lock” in a message.

### 1.1. A Lock Wait Is Not a Deadlock

```text
Session A holds lock X
Session B waits for lock X
A COMMIT or ROLLBACK
B proceeds
```

This is a **one-way wait**. Once A releases the lock, B can move forward.

### 1.2. A Deadlock Is a Wait Cycle

```text
Session A holds lock X
Session B holds lock Y

A waits for Y held by B
B waits for X held by A

        A ──waits──► B
        ▲            │
        └───waits────┘
```

Neither transaction can resolve the cycle on its own without one side giving up part of its work. PostgreSQL detects the cycle and selects one transaction as the **deadlock victim**.

### 1.3. A Serialization Failure Does Not Require a Lock Cycle

Two transactions may **not update the same row** at all, yet both read a shared aggregate condition and update different rows, producing a combined outcome that cannot correspond to any valid serial execution. Under `SERIALIZABLE`, PostgreSQL can abort one transaction with `40001` to preserve correctness.

**A deadlock is a lock wait-graph problem; a serialization failure is a transaction schedule validity problem.**

## 2. Transactions and Work Boundaries

A PostgreSQL transaction:

```sql
BEGIN;

-- Read data.
-- Check conditions.
-- Update one or more tables.

COMMIT;
```

When a step fails:

```sql
ROLLBACK;
```

Atomicity ensures that transactional changes inside the database are **committed together** or **rolled back together**. However, being inside a transaction does not mean decisions made within it cannot race with another transaction. Isolation levels and locks/constraints determine which concurrent interactions are allowed.

For a funds transfer operation, the work boundary typically includes:

1. Reading account balances and statuses.
2. Checking transfer limits, balance sufficiency, and permissions.
3. Debiting the source account balance.
4. Crediting the destination account balance.
5. Recording the transfer row, request key, and audit information.
6. Committing.

If `40001`/`40P01` occurs, **repeating only step 4** is not enough: the balances and conditions checked in steps 1–2 may have changed. You must re-execute **the entire transaction logic** against fresh state.

### 2.1. Do Not Confuse a Transaction with an HTTP Request

An HTTP request may include:

- Validating the user and input payload.
- Executing a SQL transaction.
- Sending an email/SMS.
- Calling a payment service.
- Returning a response.

Actions outside the DB are not automatically rolled back by PostgreSQL. Therefore, a **transaction retry boundary** must not blindly encompass a payment-capture API or email sender that lacks deduplication.

## 3. SQLSTATE Codes to Recognize

PostgreSQL returns SQLSTATE codes to classify errors independently of localized or worded message text.

| SQLSTATE | Common Name | Meaning | Recommended Approach |
|---|---|---|---|
| `40P01` | `deadlock_detected` | Lock wait cycle detected; one transaction aborted | Roll back; retry the **entire transaction** if business-safe |
| `40001` | `serialization_failure` | Transaction could not satisfy isolation guarantees | Roll back; retry the **entire transaction** if safe |
| `25P02` | `in_failed_sql_transaction` | Transaction is already marked aborted from an earlier command | Find the **root error**, roll back |
| `55P03` | `lock_not_available` | Could not acquire lock with `NOWAIT` or exceeded `lock_timeout` | Investigate lock/timeout; do not assume deadlock |
| `57014` | `query_canceled` | Statement canceled, possibly due to `statement_timeout`/cancel request | Determine the cause and scope of cancellation |
| `23505` | `unique_violation` | Duplicate unique key | Check idempotency, `ON CONFLICT`; do not retry blindly |
| `23503` | `foreign_key_violation` | Foreign key violation | Check data and relationships |
| `23514` | `check_violation` | `CHECK` constraint violation | Fix business condition or input data |
| `23502` | `not_null_violation` | Required value is missing | Fix data source |
| `08006` | `connection_failure` | Connection failure | Be especially cautious if it happened during `COMMIT` |
| `08003` | `connection_does_not_exist` | Connection is no longer valid | Verify whether the commit succeeded or not |

### 3.1. Code 25P02 Is Not the Original Cause

Suppose:

```sql
BEGIN;

-- An UPDATE fails with deadlock, unique violation, or constraint error.

SELECT 1;  -- May report 25P02.

ROLLBACK;
```

In PostgreSQL, many statement errors put the transaction into an aborted state. The subsequent `SELECT 1` merely reports that **the current transaction is broken**. To know whether to retry, you must inspect the **SQLSTATE of the first error**, not just `25P02`.

### 3.2. Retryable Does Not Mean Infinite Retries

`40P01` and `40001` are commonly candidates for transaction retry. However, you must also ensure:

- The work can be safely re-executed.
- External side effects outside the DB are not duplicated.
- Overall request deadlines are not exceeded.
- There is a maximum attempt limit, backoff/jitter, and error logging.
- All business conditions are recomputed from fresh data.

Error `23505` is sometimes related to concurrency contention, yet it may simply mean “the key already exists.” Never blindly loop on the same `INSERT` without understanding the business key.

## 4. Preparing the Practice Database

The SQL scripts below are intended for a **test database**. Run the `CREATE TABLE` statements and sample `INSERT` statements once.

### 4.1. Two Accounts for the Deadlock Exercise

```sql
CREATE TABLE lesson307_accounts (
    account_id INTEGER PRIMARY KEY,
    owner_name VARCHAR(100) NOT NULL,
    balance NUMERIC(14, 2) NOT NULL
        CHECK (balance >= 0)
);

INSERT INTO lesson307_accounts (
    account_id,
    owner_name,
    balance
)
VALUES
    (10, 'Account A', 1000.00),
    (20, 'Account B', 1000.00);
```

### 4.2. Two On-Call Doctors for the Serialization Exercise

```sql
CREATE TABLE lesson307_on_call (
    shift_date DATE NOT NULL,
    doctor_id INTEGER NOT NULL,
    doctor_name VARCHAR(100) NOT NULL,
    on_duty BOOLEAN NOT NULL,
    PRIMARY KEY (shift_date, doctor_id)
);

INSERT INTO lesson307_on_call (
    shift_date,
    doctor_id,
    doctor_name,
    on_duty
)
VALUES
    (DATE '2026-11-14', 1, 'Dr. An', TRUE),
    (DATE '2026-11-14', 2, 'Dr. Binh', TRUE);
```

Assumed business rule: **at least one doctor must remain on duty**. The table does not yet have a database constraint enforcing this aggregate rule.

### 4.3. Request Marker and Outbox to Demonstrate Retry Safety

```sql
CREATE TABLE lesson307_transfers (
    request_key VARCHAR(80) PRIMARY KEY,
    from_account_id INTEGER NOT NULL
        REFERENCES lesson307_accounts(account_id),
    to_account_id INTEGER NOT NULL
        REFERENCES lesson307_accounts(account_id),
    transfer_amount NUMERIC(14, 2) NOT NULL
        CHECK (transfer_amount > 0),
    status VARCHAR(20) NOT NULL
        CHECK (status = 'DONE'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (from_account_id <> to_account_id)
);

CREATE TABLE lesson307_outbox (
    outbox_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_key VARCHAR(80) NOT NULL UNIQUE
        REFERENCES lesson307_transfers(request_key),
    event_type VARCHAR(40) NOT NULL,
    payload TEXT NOT NULL,
    delivered_at TIMESTAMPTZ
);
```

The `transfers` table uses a unique `request_key` to identify **one logical request**; the `outbox` table stores events to be published **after commit**.

Verify the initial state:

```sql
SELECT account_id, balance
FROM lesson307_accounts
ORDER BY account_id;

SELECT doctor_id, on_duty
FROM lesson307_on_call
WHERE shift_date = DATE '2026-11-14'
ORDER BY doctor_id;
```

Initial result: `1000` balance on each account, and both doctors have `TRUE`.

## 5. Demonstrating a Normal Lock Wait

Open **two independent connections** to the same test database.

**Session A:**

```sql
BEGIN;

UPDATE lesson307_accounts
SET balance = balance + 10
WHERE account_id = 10;

-- Keep the transaction open.
```

**Session B:**

```sql
BEGIN;

UPDATE lesson307_accounts
SET balance = balance + 20
WHERE account_id = 10;

-- May block waiting for A to release the lock.
```

Session B may wait because Session A has modified and locked row 10. If Session A runs:

```sql
ROLLBACK;
```

then B can proceed. Afterward, B also runs:

```sql
ROLLBACK;
```

to return the sample data to its initial state.

Because A is **not waiting for any lock held by B**, this scenario **does not form a deadlock cycle**.

**Takeaway:** a long-waiting query alone is not enough to conclude a deadlock. Check the wait type, blocking PID, lock-holding transaction, and SQLSTATE.

## 6. Demonstrating a Deadlock with Two Sessions

This is the core example. You need two SQL windows running **concurrently**; the order of operations matters.

### 6.1. Timeline

| Step | Session A | Session B |
|---:|---|---|
| 1 | `BEGIN` | |
| 2 | Updates account **10**, holds lock on row 10 | |
| 3 | | `BEGIN` |
| 4 | | Updates account **20**, holds lock on row 20 |
| 5 | Updates account **20**, must **wait for B** | |
| 6 | | Updates account **10**, must **wait for A** |
| 7 | PostgreSQL detects the wait cycle; aborts one transaction | |
| 8 | Finish/roll back both sessions so test changes are not saved | |

### 6.2. Session A Locks Row 10

```sql
BEGIN;

UPDATE lesson307_accounts
SET balance = balance - 100
WHERE account_id = 10;

-- Do not COMMIT or ROLLBACK yet.
```

### 6.3. Session B Locks Row 20

```sql
BEGIN;

UPDATE lesson307_accounts
SET balance = balance + 50
WHERE account_id = 20;

-- Do not COMMIT or ROLLBACK yet.
```

### 6.4. Session A Requests Row 20

```sql
UPDATE lesson307_accounts
SET balance = balance + 100
WHERE account_id = 20;
```

While B holds the lock on row 20, A's statement will **block waiting**. Leave window A as is and switch to window B.

### 6.5. Session B Requests Row 10

```sql
UPDATE lesson307_accounts
SET balance = balance - 50
WHERE account_id = 10;
```

B holds the lock on row 20 while wanting the lock on row 10 held by A. Meanwhile, A still wants row 20.

```text
A holds row 10, wants row 20 ───────► B
▲                                     │
└────────── B wants row 10, holds 20 ─┘
```

PostgreSQL detects the wait cycle, and one transaction may receive:

```text
ERROR: deadlock detected
SQLSTATE: 40P01
```

**You cannot predict that Session A or B will always be the victim**: that depends on execution scheduling and engine handling.

### 6.6. Ending the Experiment

- The session that received `40P01` runs `ROLLBACK` to finish the failed transaction.
- The other session, once unblocked, also runs `ROLLBACK` to preserve the sample data.
- Then verify again:

```sql
SELECT account_id, balance
FROM lesson307_accounts
ORDER BY account_id;
```

If both rolled back, the result remains two accounts with `balance = 1000`.

### 6.7. Conclusion from the Experiment

Neither UPDATE statement on its own was wrong. It was the **combined lock acquisition order across concurrent transactions** that created the cycle.

When `40P01` occurs, PostgreSQL chooses one transaction to abort so the other transactions can make progress. For the aborted transaction, do not re-run only the final UPDATE: retry **all business steps** if the request genuinely needs to be completed.

## 7. Reducing Deadlocks with Consistent Lock Ordering

If every transaction modifying accounts 10 and 20 acquires locks in the order `10 → 20`, a transaction may have to wait on row 10, but it is far less likely to form a bidirectional wait cycle like the previous example.

```sql
BEGIN;

SELECT account_id
FROM lesson307_accounts
WHERE account_id = 10
FOR UPDATE;

SELECT account_id
FROM lesson307_accounts
WHERE account_id = 20
FOR UPDATE;

-- Check business conditions and perform updates.

ROLLBACK;
```

### 7.1. Rule for Multiple Locks

When handling a dynamic set of accounts:

1. Normalize the list of IDs.
2. Deduplicate IDs where appropriate.
3. Sort using a deterministic rule, such as ascending numeric order.
4. Acquire locks strictly in that agreed-upon order.
5. Only then perform modifications.

Never assume physical table scan order or query output without `ORDER BY` matches your desired lock order.

### 7.2. Retries Are Still Needed

Consistent lock ordering **reduces** deadlocks; it does not guarantee complete elimination. Foreign keys, triggers, multiple tables, and other code paths can still acquire additional locks unexpectedly. Applications still need controlled handling for `40P01`.

### 7.3. Short Transactions Reduce Contention

Avoid keeping a transaction open while:

- Waiting for user confirmation.
- Calling slow network APIs.
- Generating heavy unnecessary reports.
- Sleeping before a retry.
- Waiting on an external system with unbounded response time.

The longer locks are held, the more likely other sessions are to block and encounter complex lock cycles.

## 8. Serialization Failure: Two Doctors Request Leave Simultaneously

We have two doctors on duty. The business rule is that **at least one doctor must remain on duty**.

Each transaction tries to let **a different doctor** go off duty:

- A wants doctor 1 to go off duty.
- B wants doctor 2 to go off duty.

Each side's workflow:

```text
Count the number of doctors currently on duty.
If count >= 2, one doctor may go off duty.
Update on_duty = FALSE for the chosen doctor.
```

### 8.1. Under READ COMMITTED: Write Skew Can Happen

**Session A:**

```sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT COUNT(*) AS on_duty_count
FROM lesson307_on_call
WHERE shift_date = DATE '2026-11-14'
  AND on_duty = TRUE;

-- Suppose result = 2.
```

**Session B**, before A updates:

```sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT COUNT(*) AS on_duty_count
FROM lesson307_on_call
WHERE shift_date = DATE '2026-11-14'
  AND on_duty = TRUE;

-- Also observes result = 2.
```

**A updates doctor 1:**

```sql
UPDATE lesson307_on_call
SET on_duty = FALSE
WHERE shift_date = DATE '2026-11-14'
  AND doctor_id = 1;

COMMIT;
```

**B still relies on its earlier read and updates doctor 2:**

```sql
UPDATE lesson307_on_call
SET on_duty = FALSE
WHERE shift_date = DATE '2026-11-14'
  AND doctor_id = 2;

COMMIT;
```

Both transactions can commit because they modify **two disjoint rows**. The outcome leaves **0 doctors on duty**, violating the business rule.

### 8.2. Why Is This Write Skew?

Each transaction:

- Reads a condition over a **set of multiple rows**.
- Makes a decision based on the observed state.
- Updates only **one separate row**.

The write sets do not overlap, yet their read/write decisions depend on each other. Each transaction looks valid in isolation; committing both breaks the invariant.

### 8.3. Is REPEATABLE READ Sufficient?

PostgreSQL `REPEATABLE READ` uses snapshot isolation and provides stronger guarantees than `READ COMMITTED` regarding consistency across reads within the same transaction.

However, **write skew across disjoint rows** can still occur under snapshot isolation. Therefore, never assume “repeatable read” automatically protects every aggregate invariant.

## 9. The Same Problem Under SERIALIZABLE

Before running this scenario, reset both doctors back to on-duty in the practice database:

```sql
UPDATE lesson307_on_call
SET on_duty = TRUE
WHERE shift_date = DATE '2026-11-14';
```

### 9.1. Both A and B Read Before Anyone Updates

**Session A:**

```sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*) AS on_duty_count
FROM lesson307_on_call
WHERE shift_date = DATE '2026-11-14'
  AND on_duty = TRUE;
```

**Session B:**

```sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*) AS on_duty_count
FROM lesson307_on_call
WHERE shift_date = DATE '2026-11-14'
  AND on_duty = TRUE;
```

If interleaved properly, both read `2` before any update occurs.

### 9.2. Updating Two Different Doctors

**Session A:**

```sql
UPDATE lesson307_on_call
SET on_duty = FALSE
WHERE shift_date = DATE '2026-11-14'
  AND doctor_id = 1;
```

**Session B:**

```sql
UPDATE lesson307_on_call
SET on_duty = FALSE
WHERE shift_date = DATE '2026-11-14'
  AND doctor_id = 2;
```

Then attempt `COMMIT` in each session.

Under PostgreSQL `SERIALIZABLE`, a schedule where two transactions both observe the full set and update in this manner is not allowed to produce **two successful commits** that leave nobody on duty. One transaction may receive:

```text
ERROR: could not serialize access ...
SQLSTATE: 40001
```

The error may appear on a statement or at `COMMIT` depending on execution timing. **Which session fails is not fixed.**

### 9.3. Retrying the Whole Transaction Preserves the Invariant

If A already committed doctor 1 going off duty and B receives `40001`:

- **Wrong:** simply re-run `UPDATE doctor_id = 2 SET on_duty = FALSE`.
- **Right:** roll back B, start a new transaction, **re-count** the on-duty doctors. At that point only doctor 2 remains on duty, so the business rule **forbids** letting this doctor leave.

A retry **can lead to a different business decision**. That is the whole point of re-reading data: never force through a decision that was only valid against a stale snapshot.

### 9.4. Serializable Snapshot Isolation (SSI)

PostgreSQL uses Serializable Snapshot Isolation to detect dangerous read/write dependencies. It **does not simply lock every table on every SELECT**, and having a transaction rejected to maintain serializability does not mean the SQL has a syntax error.

`40001` is an expected outcome applications must be prepared to handle when using strong isolation under contention.

## 10. Comparing Deadlock and Serialization Failure

| Criterion | Deadlock `40P01` | Serialization `40001` |
|---|---|---|
| Direct cause | **Lock wait cycle** | **Schedule violates serializability guarantees** |
| Must both transactions edit the same row? | Not required, though they contend on conflicting locks | No; they may write completely disjoint rows |
| Isolation levels affected | Possible at many isolation levels | Depends on level and conflict type; prominent in `REPEATABLE READ`/`SERIALIZABLE` |
| DBMS action | Aborts one transaction to break the cycle | Rejects one transaction to preserve isolation |
| Retryable? | Usually yes, under safe conditions | Usually yes, under safe conditions |
| Retry scope | **Entire transaction** | **Entire transaction** |
| Reducing frequency | Lock ordering, shorter lock duration, indexes, less contention | Invariant design, read/write patterns, isolation choice, and retry |

**The most critical commonality:** once a transaction fails, every decision derived from reads made in that attempt must be re-evaluated in the new attempt.

## 11. Timeouts, NOWAIT, and SKIP LOCKED

### 11.1. lock_timeout

PostgreSQL lets you cap how long a statement waits for a lock:

```sql
BEGIN;

SET LOCAL lock_timeout = '2s';

UPDATE lesson307_accounts
SET balance = balance + 1
WHERE account_id = 10;

ROLLBACK;
```

If another session holds a conflicting lock for too long, the SQL statement may be canceled due to `lock_timeout`, typically with SQLSTATE `55P03`.

This is not necessarily a deadlock: it may simply be one transaction waiting on another.

### 11.2. statement_timeout

```sql
BEGIN;

SET LOCAL statement_timeout = '3s';

SELECT pg_sleep(10);

ROLLBACK;
```

A query can be canceled by `statement_timeout`, typically with SQLSTATE `57014`. This is a **statement cancellation** error and does not prove a lock cycle or serialization error.

After a statement errors inside a PostgreSQL transaction, you must roll back/end the failed transaction or use a properly designed savepoint; do not continue as if no error occurred.

### 11.3. FOR UPDATE NOWAIT

```sql
BEGIN;

SELECT account_id
FROM lesson307_accounts
WHERE account_id = 10
FOR UPDATE NOWAIT;

ROLLBACK;
```

`NOWAIT` instructs PostgreSQL not to wait for row locks. If the row is already locked by another transaction and cannot be acquired immediately, this statement may report `55P03`.

### 11.4. FOR UPDATE SKIP LOCKED

```sql
BEGIN;

SELECT account_id
FROM lesson307_accounts
WHERE account_id IN (10, 20)
ORDER BY account_id
FOR UPDATE SKIP LOCKED;

ROLLBACK;
```

`SKIP LOCKED` skips rows that are currently locked, which is useful for certain **multi-worker queue** patterns. However, the query may return an **incomplete set**, making it unsuitable when you need exact totals or invariant checks across all matching rows.

**Never use `SKIP LOCKED` to dodge concurrency errors in funds transfers or on-call headcount checks.**

## 12. Why Retrying Inside a Failed Transaction Is Wrong

Risky flow:

```text
BEGIN
Read balance
UPDATE account A
UPDATE account B → error 40P01
Application catches error
UPDATE account B again → 25P02
COMMIT (cannot complete the transaction as intended)
```

The PostgreSQL transaction is already marked aborted; re-running statements in the same transaction typically only produces `25P02`.

Correct flow for `40001`/`40P01`:

1. Record the **original SQLSTATE**.
2. `ROLLBACK` the failed transaction.
3. Release locks and resources.
4. Wait with bounded backoff if attempts remain.
5. Start a **new transaction**.
6. Re-read data, validate, recompute, and re-write.
7. Report success only when `COMMIT` succeeds.

### 12.1. Computations Must Also Be Retried

Suppose attempt 1 reads a balance of 1,000 and computes it can transfer 700. While you retry, another transaction transfers 500, leaving only 500.

If you merely re-run `UPDATE balance = balance - 700` using the old decision, you break business logic. The new attempt must re-check **the current balance**.

### 12.2. Not Every Variable Should Be Regenerated

Keep stable across attempts:

- The `request_key` representing the same logical request.
- The authenticated requester ID.
- The amount submitted by the user.
- Input parameters independent of DB reads.

Must be re-read/recomputed:

- Current balance/inventory.
- Order status and limits.
- Remaining on-call staffing condition.
- Calculations depending on mutable database state.

## 13. Bounded Retry Pattern with Backoff

A retry loop should wrap **the entire transaction**:

```text
request_key is generated once before the loop

for attempt = 1..MAX_ATTEMPTS:
    open new connection/transaction
    try:
        re-read required rows
        check business rules and recompute results
        write all related tables
        write marker/outbox in the same transaction if needed
        COMMIT
        return SUCCESS
    catch SQLSTATE 40001 or 40P01:
        ROLLBACK
        if attempts exhausted: report temporary failure
        sleep backoff + jitter AFTER releasing locks
        continue to next attempt
    catch business or constraint error:
        ROLLBACK
        return appropriate error, do not retry infinitely
    catch connection error on COMMIT:
        outcome may be unknown
        use request_key to verify before re-executing
```

### 13.1. Backoff and Jitter

An illustrative policy:

\[
\mathrm{delay} = \min(\mathrm{cap}, \mathrm{base}\times 2^{\mathrm{attempt}-1}) + \mathrm{jitter}.
\]

For example `base = 50 ms`, `cap = 1000 ms`, with jitter chosen randomly from `0..49 ms`.

Backoff prevents workers from repeatedly colliding on the same locks; jitter prevents workers from retrying in lockstep at the exact same instant.

**Wait after rollback**, never holding open transactions or locks while sleeping.

### 13.2. How Many Maximum Attempts?

There is no universal number for all systems. Choose the limit based on SLA, contention levels, request timeout budgets, and business criticality. `MAX_ATTEMPTS = 5` is purely illustrative.

When attempts are exhausted, log the incident and return a clear error or hand off to a designed follow-up flow. **Infinite retries can turn a lock incident into a load storm.**

## 14. Java/JDBC: Whole-Transaction Retry Boundary Example

This example uses PostgreSQL JDBC and `DataSource`. It shows the technical structure of a retry loop; it is **not** production-ready money-transfer code, which also requires authorization, double-entry ledgers, auditing, end-to-end idempotency, and financial controls.

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.concurrent.ThreadLocalRandom;

public final class TxRetryExample {
    private static final int MAX_ATTEMPTS = 5;

    private TxRetryExample() {}

    public static void transfer(
            DataSource dataSource,
            int fromId,
            int toId,
            BigDecimal amount
    ) throws SQLException, InterruptedException {
        if (fromId == toId) {
            throw new IllegalArgumentException(
                    "The two accounts must be different");
        }
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            try (Connection connection = dataSource.getConnection()) {
                connection.setTransactionIsolation(
                        Connection.TRANSACTION_SERIALIZABLE);
                connection.setAutoCommit(false);

                try {
                    // Locking in consistent ID order helps reduce deadlocks.
                    lockAccount(connection, Math.min(fromId, toId));
                    lockAccount(connection, Math.max(fromId, toId));

                    debit(connection, fromId, amount);
                    credit(connection, toId, amount);

                    connection.commit();
                    return;
                } catch (SQLException error) {
                    rollbackQuietly(connection, error);
                    if (!isRetryable(error)
                            || attempt == MAX_ATTEMPTS) {
                        throw error;
                    }
                } catch (RuntimeException error) {
                    rollbackQuietly(connection, error);
                    throw error;
                }
            }

            // Old connection is closed and locks have been released.
            long delay = Math.min(
                    1000L, 50L * (1L << (attempt - 1)));
            long jitter =
                    ThreadLocalRandom.current().nextLong(50L);
            Thread.sleep(delay + jitter);
        }

        throw new IllegalStateException("Unreachable");
    }

    private static void lockAccount(
            Connection connection, int id
    ) throws SQLException {
        String sql = """
            SELECT account_id
            FROM lesson307_accounts
            WHERE account_id = ?
            FOR UPDATE
            """;
        try (PreparedStatement ps =
                     connection.prepareStatement(sql)) {
            ps.setInt(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new IllegalArgumentException(
                            "Account does not exist: " + id);
                }
            }
        }
    }

    private static void debit(
            Connection connection, int id, BigDecimal amount
    ) throws SQLException {
        String sql = """
            UPDATE lesson307_accounts
            SET balance = balance - ?
            WHERE account_id = ?
              AND balance >= ?
            """;
        try (PreparedStatement ps =
                     connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setInt(2, id);
            ps.setBigDecimal(3, amount);
            if (ps.executeUpdate() != 1) {
                throw new IllegalStateException(
                        "Insufficient balance or account does not exist");
            }
        }
    }

    private static void credit(
            Connection connection, int id, BigDecimal amount
    ) throws SQLException {
        String sql = """
            UPDATE lesson307_accounts
            SET balance = balance + ?
            WHERE account_id = ?
            """;
        try (PreparedStatement ps =
                     connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setInt(2, id);
            if (ps.executeUpdate() != 1) {
                throw new IllegalStateException(
                        "Destination account does not exist");
            }
        }
    }

    private static boolean isRetryable(SQLException error) {
        String state = error.getSQLState();
        return "40001".equals(state) || "40P01".equals(state);
    }

    private static void rollbackQuietly(
            Connection connection, Throwable original
    ) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            original.addSuppressed(rollbackError);
        }
    }
}
```

### 14.1. What Gets Retried?

Each attempt acquires a fresh connection and transaction, locks the target rows, executes both updates, and commits. If `40001`/`40P01` occurs, the old attempt rolls back, closes the connection, and a new attempt begins from scratch.

### 14.2. Business Errors Are Not Blindly Retried

If the balance is insufficient, the code throws `IllegalStateException` and rolls back instead of endlessly retrying. A real system should use domain-specific exceptions and clear error contracts.

### 14.3. Why Not Retry Connection Errors on COMMIT?

If the connection drops right at `COMMIT`, the outcome is **ambiguous**: the DB may already have committed while only the response was lost. The sample above does **not** put every `SQLException` into the retry bucket. To be safe in real business workflows, you need a `request_key` marker and an outcome reconciliation mechanism.

### 14.4. Connection Pools and Autocommit

When using a connection pool:

- Never reuse a failed transaction.
- Ensure proper rollback/connection closure.
- Manage isolation/autocommit configuration according to pool contracts.
- Never keep a transaction open during backoff delays.

## 15. Spring: Retries Must Sit Outside the Transaction

When using Spring `@Transactional`, a common bug is implementing the retry loop **inside the transactional method itself**. Subsequent attempts may end up reusing a transaction already marked rollback-only or an invalid connection.

Target design:

```text
Coordinator with retry
    │
    ├── Attempt 1 → creates transaction 1 → rollback
    ├── sleep backoff
    ├── Attempt 2 → creates transaction 2 → rollback
    ├── sleep backoff
    └── Attempt 3 → creates transaction 3 → commit
```

An architectural sketch:

```java
// Illustrates the concept, not a complete Spring application.

class RetryCoordinator {
    private final TransferTransactionService transferService;

    void execute(TransferRequest request) {
        for (int attempt = 1; attempt <= 5; attempt++) {
            try {
                transferService.runOneTransaction(request);
                return;
            } catch (RetryableDatabaseException ex) {
                if (attempt == 5) {
                    throw ex;
                }
                // Backoff after the previous transaction has rolled back.
            }
        }
    }
}

class TransferTransactionService {
    // @Transactional on a method invoked through a bean/proxy.
    void runOneTransaction(TransferRequest request) {
        // Re-read, recompute, write, and commit when the method completes.
    }
}
```

In proxy-based Spring setups, calling `this.runOneTransaction(...)` inside the same bean can **bypass the proxy**, failing to start a new transaction as intended. Also keep in mind that SQL exceptions may be translated by the framework into different exception types; when defining retry rules, inspect the underlying cause/SQLSTATE properly.

**The boundary must wrap the actual transaction**, including the commit phase that happens upon exiting the transactional method.

## 16. Do Savepoints Replace Whole-Transaction Rollback?

PostgreSQL supports savepoints:

```sql
BEGIN;

SAVEPOINT before_optional_step;

-- Attempt an optional step.

ROLLBACK TO SAVEPOINT before_optional_step;

ROLLBACK;
```

Savepoints are useful when a local step might fail and the business logic allows skipping it. However, they are **not the default mechanism to “salvage” stale decisions after `40001`/`40P01`**.

Flawed mental model:

```text
BEGIN
SELECT inventory → 1 left
SAVEPOINT s1
UPDATE order → serialization_failure
ROLLBACK TO s1
UPDATE order again assuming "1 left"
COMMIT
```

Even if a specific savepoint action is permitted by the DBMS, data read earlier may already be stale; sticking with the old business decision is unsafe.

For serialization/deadlock errors, the sound approach is to **roll back the failed transaction and re-run the entire workflow from the beginning**. Savepoints are meant for localized error recovery with different semantics.

## 17. Ambiguous COMMIT Status Is a Distinct Risk

Suppose an application executes:

```text
BEGIN
UPDATE accounts ...
INSERT transfers(request_key = 'TR-001')
COMMIT
```

and **loses the connection right after sending `COMMIT`**.

Two possibilities:

1. PostgreSQL did not commit; the transaction was aborted.
2. PostgreSQL committed, but the response packet was lost on the network.

If the application assumes case 1 and re-runs with a **new request key**, case 2 can cause a **double transfer**.

### 17.1. How Does This Differ from 40001?

`40001` is an explicit DBMS signal rejecting the transaction under serialization rules. Losing the connection at COMMIT leaves the client **unaware of the outcome**, so it cannot blindly conclude “it definitely rolled back.”

### 17.2. A Durable Request Key

Use a single `request_key` representing **one logical request**, such as `TR-001`.

In the same transaction as the balance updates:

- Insert a marker row `lesson307_transfers(request_key, ...)`.
- Enforce `PRIMARY KEY(request_key)`.
- Write required ledger/audit entries.
- Commit everything together.

When a connection drops, the application opens a new connection, queries by the **same request_key**, and checks the outcome. If the marker confirms completion, do not re-execute the transfer. If no outcome exists yet, retrying must continue using the **same request_key** under a unique constraint and proper idempotency policy.

**The marker must reside in the same transaction as the business mutations**, never written after balances have already committed.

### 17.3. Same Key with Different Payload

If `TR-001` originally requested transferring 100 and a later call reuses the same key with amount 500, the system must detect the **inconsistent request** instead of silently returning the old result or transferring additional money.

Typically you store a hash/fingerprint or immutable request attributes for comparison.

## 18. Transactional Outbox and Post-Commit Side Effects

If you send an email or call an external API **inside a retried transaction**, the first two attempts might send events externally even though the DB transactions roll back.

A common pattern is the **transactional outbox**:

1. Update business data.
2. Write the marker/idempotency key.
3. Write the outbox record to publish.
4. Commit all together in the same transaction.
5. A **post-commit** dispatcher reads the outbox to emit notifications.

Illustrating the marker/outbox structure (**not a complete money-transfer flow**):

```sql
BEGIN;

-- In real business logic, balance updates must reside
-- in the SAME transaction as this marker and outbox entry.

INSERT INTO lesson307_transfers (
    request_key,
    from_account_id,
    to_account_id,
    transfer_amount,
    status
)
VALUES (
    'TR-001',
    10,
    20,
    100.00,
    'DONE'
);

INSERT INTO lesson307_outbox (
    request_key,
    event_type,
    payload
)
VALUES (
    'TR-001',
    'TRANSFER_DONE',
    '{"requestKey":"TR-001","amount":"100.00"}'
);

COMMIT;
```

**The snippet above only illustrates recording the marker and event; it does not update balances.** Do not use it alone as a complete transfer transaction.

### 18.1. Outbox Does Not Automatically Guarantee End-to-End Exactly-Once

A dispatcher can publish an event successfully and crash before updating `delivered_at`, leading to redelivery. Consumers therefore need idempotency keyed by event ID or request key.

Outbox generally provides **at-least-once delivery**, not an automatic guarantee that every email, SMS, or external API executes strictly once.

### 18.2. Retries Repeat Only Transactional Changes

If an attempt fails with `40001` before commit, the business updates, marker, and outbox rows in the DB all roll back together. The next attempt rebuilds those records in a fresh transaction without firing external side effects on every retry.

## 19. Observing Blocked Transactions in PostgreSQL

When a SQL query is slow or blocked, PostgreSQL offers diagnostic tools. Appropriate privileges are required to see full details of other sessions.

### 19.1. pg_stat_activity

```sql
SELECT
    pid,
    usename,
    application_name,
    state,
    wait_event_type,
    wait_event,
    xact_start,
    query_start,
    query
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST, pid;
```

Useful columns:

- `pid`: backend ID.
- `state`: e.g., `active`, `idle`, `idle in transaction`.
- `wait_event_type`/`wait_event`: type of event being waited on.
- `xact_start`: when the transaction began.
- `query_start`: start time of the recorded query.
- `query`: query text (may be restricted/hidden depending on privileges).

**`idle in transaction` deserves special attention**: a session may not be actively running a query while still holding locks from an open transaction.

### 19.2. pg_blocking_pids

```sql
SELECT
    a.pid AS waiting_pid,
    a.application_name,
    a.wait_event_type,
    a.wait_event,
    pg_blocking_pids(a.pid) AS blocking_pids,
    a.query AS waiting_query
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
  AND cardinality(pg_blocking_pids(a.pid)) > 0
ORDER BY a.pid;
```

`pg_blocking_pids(pid)` helps identify backends blocking another backend at the moment of observation.

Once a deadlock is detected and PostgreSQL aborts a victim transaction, the wait cycle can vanish quickly. Monitoring queries may miss the exact moment of failure.

### 19.3. pg_locks

```sql
SELECT
    pid,
    locktype,
    mode,
    granted,
    relation::REGCLASS AS locked_relation,
    transactionid
FROM pg_locks
WHERE pid IS NOT NULL
ORDER BY pid, granted, locktype;
```

`pg_locks` exposes many lock types, including locks that cannot simply be understood as “a SQL row is locked.” To see which session is blocking another, `pg_blocking_pids` is usually much more convenient than writing complex self-joins on the lock view.

### 19.4. Cumulative Deadlock Counter

```sql
SELECT
    datname,
    deadlocks,
    stats_reset
FROM pg_stat_database
WHERE datname = current_database();
```

`deadlocks` is a cumulative counter since the last stats reset, **not the count of deadlocks happening right now**. In production monitoring, track its rate of change over time and correlate with traffic.

### 19.5. Related Configuration Parameters

PostgreSQL includes parameters such as:

- `deadlock_timeout`: wait time before checking for a deadlock.
- `log_lock_waits`: logs long lock waits according to configuration.
- `lock_timeout`: maximum wait time to acquire a lock.
- `statement_timeout`: maximum execution time for a statement.

Do not arbitrarily set timeouts too low or enable noisy logging in production; evaluate workload and operational policy first.

## 20. EXPLAIN and Indexes Do Not Prove Concurrency Safety

A fast SQL query can still hit a deadlock if two transactions acquire locks in opposite orders. A query using proper indexes can still hit a serialization failure due to read/write dependencies.

`EXPLAIN` helps uncover:

- Unnecessary large table scans.
- Expensive JOINs.
- Unindexed filter predicates.
- Operations that prolong resource hold times.

However, **EXPLAIN is no substitute for two-session concurrency testing**, and it does not prove concurrency correctness.

Indexes on lock-lookup columns can make transactions faster and shorten lock hold duration. At the same time, indexes and constraints also participate in write execution; evaluate them across the full workload.

## 21. Properly Testing Concurrency and Retry Boundaries

### 21.1. Use Two Real Connections

Running A then B sequentially on a single connection **does not** simulate concurrency. Use two separate SQL windows with distinct connections, plus an optional third connection solely for monitoring.

### 21.2. Control Timing

To reproduce a deadlock:

1. A locks account 10.
2. B locks account 20.
3. A requests the lock on account 20.
4. B requests the lock on account 10.

To reproduce write skew under SERIALIZABLE:

1. Both A and B begin transactions.
2. Both read the on-call doctor count **before any update occurs**.
3. Each updates a different doctor.
4. Attempt commits; observe `40001` depending on schedule.

If the first transaction commits before the second reads, you may **fail to reproduce** the race condition you want to examine.

### 21.3. Inspect Data After Testing

```sql
SELECT account_id, balance
FROM lesson307_accounts
ORDER BY account_id;

SELECT
    shift_date,
    COUNT(*) FILTER (WHERE on_duty) AS on_duty_count
FROM lesson307_on_call
GROUP BY shift_date;
```

Do not just check whether exceptions were thrown. For the on-call shift case, verify that the invariant `on_duty_count >= 1` holds when the application enforces validation and retry rules properly.

### 21.4. Test Failure at COMMIT

A correct application must distinguish:

- Transaction definitely rolled back and the client knows.
- Transaction definitely committed and the client knows.
- Client does not know commit status due to a connection failure.

The third case requires testing idempotency and status reconciliation rather than simply “catching an exception and sending a brand-new request.”

## 22. Engineering Decision Table

| Scenario | Primary Action |
|---|---|
| `40P01` | Roll back, inspect lock graph, and retry entire transaction if appropriate |
| `40001` | Roll back, re-read/recompute everything in a new transaction |
| `25P02` | Find the root error; do not continue as if the transaction were still valid |
| Long lock wait | Check blocking PID, lock-holding transaction, duration, and query |
| `55P03` | Inspect `NOWAIT`/`lock_timeout`; decide whether to wait or retry |
| `57014` | Investigate `statement_timeout`/cancel; do not blindly retry |
| `23505` | Check unique constraints, idempotency, UPSERT, or business conflict |
| Frequent deadlocks | Fix lock ordering, shorten transactions, inspect indexes and triggers |
| Frequent serialization failures | Review read/write scope, invariants, load, isolation level, and retry policy |
| Connection drop at COMMIT | Do not assume rollback; reconcile via request key |
| Sending notifications inside transaction | Separate side effects appropriately, e.g., outbox |
| Herd of workers retrying together | Backoff + jitter + attempt cap |
| Overwritten counters | Atomic updates or optimistic locking as required |
| Multi-worker queue | `FOR UPDATE SKIP LOCKED` may fit, provided skipping locked rows is valid |
| Multi-table transaction | Define one commit and retry boundary enclosing the invariant |

## 23. Common Pitfalls

### Mistake 1. Treating Every Lock Wait as a Deadlock

A transaction simply waiting for another to commit does not imply a cycle. Check for `40P01` and inspect the blocking graph.

### Mistake 2. Treating `25P02` as the Root Cause

`25P02` is usually just a cascading error. Always log the SQLSTATE of the first failing statement.

### Mistake 3. Re-running Only the Last UPDATE After `40001`

The earlier decision may have relied on a stale snapshot. Retry the entire transaction and recompute.

### Mistake 4. Retrying Inside an Un-Rolled-Back Transaction

An aborted transaction cannot be salvaged as valid. End it first and start a new transaction.

### Mistake 5. Thinking SERIALIZABLE Eliminates All Errors

PostgreSQL may actively abort transactions with `40001` to uphold serializability. Applications must implement bounded retries.

### Mistake 6. Thinking REPEATABLE READ Automatically Prevents Write Skew

Consistent snapshots do not automatically enforce every multi-row invariant; appropriate isolation, locking, or constraint modeling is needed.

### Mistake 7. Using Inconsistent Lock Ordering

A locking X→Y while B locks Y→X is a classic deadlock recipe. Standardize lock ordering.

### Mistake 8. Holding a Transaction Open Across Slow API Calls

This extends lock duration and drives up contention. Keep DB transactions short while still covering the invariant.

### Mistake 9. Sleeping Before Rolling Back

Backoff should happen **after the failed transaction has ended** so locks and resources are not held idly.

### Mistake 10. Infinitely Retrying Every SQLException

Errors like `23505`, FK violations, CHECK violations, or permission errors will not resolve with retries. Classify error codes and enforce attempt limits.

### Mistake 11. Failing to Catch Exceptions on COMMIT

Serialization errors can surface at commit time. Include commit inside the attempt error-handling boundary.

### Mistake 12. Assuming Connection Loss Means Uncommitted

The outcome may be unknown. Use a request key and verification mechanism; never double-transfer money.

### Mistake 13. Generating a New Request Key on Every Retry

One logical request must keep the same key so prior completion can be detected.

### Mistake 14. Sending Email/SMS Before COMMIT in a Retried Transaction

The DB may roll back after the email is already sent. Handle side effects post-commit with proper idempotency.

### Mistake 15. Assuming Outbox Guarantees Strict Exactly-Once

A dispatcher can redeliver after a crash. Consumers must deduplicate by event key.

### Mistake 16. Expecting `SKIP LOCKED` to Return a Complete Result Set

`SKIP LOCKED` skips locked rows. Never use it for sums or invariants requiring complete row visibility.

### Mistake 17. Not Testing with Two Connections

Running statements sequentially does not expose lock cycles or write skew. Use multiple connections and controlled interleaving.

### Mistake 18. Checking Only Errors Without Checking Final Business State

A transaction that succeeds after SQL retries can still send duplicate SMS messages or increment a counter twice. Verify all invariants and side effects.

## 24. Exercises with Solutions

### Exercise 1. Lock Wait or Deadlock?

A holds row 10; B waits for row 10; A is not waiting on any resource held by B.

**Answer:** this is a one-way lock wait, not a deadlock.

### Exercise 2. Which Cycle Causes a Deadlock?

A holds row 10 and wants row 20. B holds row 20 and wants row 10.

**Answer:** the cycle `A → B → A`. PostgreSQL may report `40P01` and abort one transaction.

### Exercise 3. After `40P01`, Just Re-run the Second UPDATE?

**Answer:** no. Roll back the failed transaction, open a new transaction, re-read, and execute the whole workflow if safe.

### Exercise 4. Does `25P02` Prove the First Error Was a Deadlock?

**Answer:** no. It only indicates the current transaction is already aborted. Inspect the SQLSTATE of the first error.

### Exercise 5. Reducing Deadlocks When Transferring Between Accounts 10 and 20

**Answer:** every transaction acquires locks in the order `10 → 20`, regardless of transfer direction. This does not eliminate all deadlocks involving other tables or triggers.

### Exercise 6. Two Doctors Requesting Leave Under READ COMMITTED

A and B both read an on-duty count of 2, then each sets a different row to off duty.

**Answer:** both can commit, leaving 0 doctors on duty. This is write skew.

### Exercise 7. Why Can SERIALIZABLE Report `40001`?

**Answer:** because the two concurrent transactions cannot both commit while remaining equivalent to a valid serial order consistent with the conditions they read. PostgreSQL rejects one transaction to preserve isolation.

### Exercise 8. B Hits `40001` After A Lets Doctor 1 Take Leave

**Question:** may B immediately re-run `UPDATE doctor_id=2 SET on_duty=FALSE`?

**Answer:** no. B must open a new transaction and re-count; if only doctor 2 remains on duty, leave must be denied.

### Exercise 9. `FOR UPDATE NOWAIT` Cannot Acquire a Lock

**Answer:** it may report `55P03`. That is a lock-wait refusal, not proof of a deadlock cycle.

### Exercise 10. `statement_timeout` Cancels a SQL Query

**Answer:** usually `57014`, distinct from `40P01` and `40001`. Investigate the reason for the timeout/cancellation.

### Exercise 11. Inside a Retry Loop, Can a Previously Read Balance Be Reused?

**Answer:** no. The balance must be re-read and business rules re-validated/recomputed from the latest state.

### Exercise 12. Should `23514` Errors Be Retried Forever?

**Answer:** no. That is a `CHECK` constraint violation; fix the data or business decision. Retrying will not turn a negative amount valid.

### Exercise 13. `40001` Occurs at COMMIT

**Answer:** it must sit inside the attempt's `try/catch`; roll back as required and retry the whole transaction if safe.

### Exercise 14. Why Must Backoff Happen After Rollback?

**Answer:** so transactions, locks, and resources are not held during sleep, which would worsen contention.

### Exercise 15. Transaction Committed, Response Lost

**Answer:** do not automatically retry with a new request key. Verify the outcome using the durable idempotency key.

### Exercise 16. Retried Transaction Calls an SMS API Before COMMIT

Attempts 1 and 2 roll back; attempt 3 commits.

**Answer:** the SMS may have been sent three times. Separate side effects via an outbox and proper idempotency.

### Exercise 17. Does Outbox Guarantee Exactly-Once Delivery?

**Answer:** not automatically. A dispatcher may redeliver after a crash; consumers must handle duplicates.

### Exercise 18. Inspecting Blocking Sessions with SQL

```sql
SELECT
    pid,
    pg_blocking_pids(pid) AS blockers
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY pid;
```

**Answer:** the `blockers` array identifies PIDs currently blocking each session at observation time. An empty array does not prove a query isn't slow due to CPU or I/O.

### Exercise 19. Does `pg_stat_database.deadlocks` Equal to 5 Mean 5 Live Deadlocks Right Now?

**Answer:** no. It is a cumulative counter since the last stats reset, not the number of active wait cycles.

### Exercise 20. When Should the Whole Transaction Be Retried?

| Scenario | Conclusion |
|---|---|
| `40P01` | Roll back and retry entire transaction if safe |
| `40001` | Roll back and retry entire transaction if safe |
| `25P02` | Find root error, roll back |
| `23505` | Handle business key conflict; do not retry blindly |
| Connection drop at COMMIT | Verify outcome/idempotency before re-running |

**Answer:** each error has distinct semantics. Only `40P01` and `40001` belong in the automatic conditional transaction-retry bucket shown in this lesson.

### Exercise 21. Why Is Retrying Only the UPDATE After Reading Inventory Potentially Wrong?

A transaction reads inventory 10, decides to sell 8, and hits `40001`. Another transaction already sold 5.

**Answer:** the new attempt sees only 5 items remaining. It must re-read inventory and make a new decision rather than reusing the old calculation.

### Exercise 22. Ordering Transaction Steps

**Prompt:** order the steps `ROLLBACK`, `sleep`, `BEGIN`, re-read/write when encountering `40P01`.

**Answer:** `ROLLBACK` failed transaction → `sleep` backoff (if attempts remain) → `BEGIN` new transaction → re-read/validate/compute/write → `COMMIT`.

## 25. Quick Reference Table

| Concept | Key Takeaway |
|---|---|
| Deadlock | Lock wait cycle, SQLSTATE `40P01` |
| Serialization failure | Cannot guarantee serializable schedule, `40001` |
| Lock wait | Not necessarily a deadlock |
| `25P02` | Transaction already aborted; check earlier cause |
| `55P03` | Lock unavailable per `NOWAIT`/`lock_timeout` |
| `57014` | Statement canceled |
| Whole-transaction retry | Re-read, recompute, re-write, re-commit |
| Never retry inside failed transaction | Roll back before starting a new attempt |
| Backoff + jitter | Reduce synchronized retries, perform after releasing locks |
| Lock ordering | Consistent across all write paths |
| Serializable | Can abort transactions with `40001` |
| Repeatable Read | Does not automatically prevent all write skew |
| Savepoint | Does not replace whole-transaction retry when decisions are stale |
| Error at COMMIT | Still inside transaction error-handling boundary |
| Connection loss at COMMIT | Outcome may be unknown |
| Idempotency key | Keep the same key for the same request across all attempts |
| Outbox | Write events in the same transaction, dispatch after commit |
| `pg_stat_activity` | Inspect session states and wait events |
| `pg_blocking_pids` | Identify blocking backends |
| `pg_stat_database.deadlocks` | Cumulative counter, not current deadlocks |
| Concurrency testing | Two real connections and controlled interleaving |

## 26. Conclusion

**Deadlocks, serialization failures, and lock waits are distinct problems**, even though all arise when multiple transactions access data concurrently. A deadlock is a resource wait cycle typically carrying SQLSTATE `40P01`; a serialization failure is PostgreSQL protecting isolation semantics and typically carries `40001`; lock waits or timeouts do not by themselves prove a deadlock.

Core rule:

> **After `40P01` or `40001`, end the failed transaction and retry the entire transaction logic inside a new transaction, with bounded attempts and without duplicating external side effects.**

A reliable solution simultaneously addresses **business invariants**, **lock ordering**, **isolation**, **commit/retry boundaries**, **idempotency**, **handling ambiguous COMMIT failures**, and **DBMS observability tools**.

The goal is not merely to make the SQL “succeed on the next try,” but to guarantee that final data is **correct** and business requests are **neither over-executed nor missed**.

## References

- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row locks, deadlocks, and reducing wait cycles.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): `READ COMMITTED`, `REPEATABLE READ`, SSI, and `SERIALIZABLE`.
- [PostgreSQL — Error Codes](https://www.postgresql.org/docs/current/errcodes-appendix.html): SQLSTATE `40P01`, `40001`, `25P02`, `55P03`, etc.
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): `pg_stat_activity`, `pg_locks`, `pg_blocking_pids`, and `pg_stat_database`.
- [PostgreSQL — SET TRANSACTION](https://www.postgresql.org/docs/current/sql-set-transaction.html): choosing transaction isolation levels.
- [PostgreSQL — INSERT](https://www.postgresql.org/docs/current/sql-insert.html): `ON CONFLICT` and handling unique conflicts.
- [Java SE — Connection](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Connection.html): `setTransactionIsolation`, `setAutoCommit`, `commit`, and `rollback`.
- [Java SE — SQLException](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/SQLException.html): `getSQLState` for JDBC error classification.
