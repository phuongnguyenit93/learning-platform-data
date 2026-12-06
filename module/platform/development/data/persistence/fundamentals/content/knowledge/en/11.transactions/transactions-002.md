# Atomicity, Consistency, Isolation, and Durability in ACID

In the **Transactions** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, we treat a transaction as the boundary ensuring that a business operation on the data persistence layer yields a reliable outcome. In Java programming, merely executing an SQL statement is only the first step: the application must also handle connection drops, concurrent updates, constraint violations, write failures, and server crashes.

**ACID** is the acronym for the four properties to understand when designing persistence boundaries:

| Property | Core Question | Meaning |
| --- | --- | --- |
| **A — Atomicity** | What if one step fails? | Changes belonging to a transaction are accepted as one unit or not accepted at all. |
| **C — Consistency** | Is the data still valid after completion? | A transaction moves the database from a state satisfying defined invariants to another state also satisfying those invariants. |
| **I — Isolation** | How do two concurrent transactions see and affect each other? | The DBMS limits misleading interactions between transactions; the level of guarantee depends on the isolation level and mechanisms used. |
| **D — Durability** | After reporting success, does the data survive failures? | Committed transactions are retained according to the DBMS's durability guarantees and storage configuration. |

A bank transaction transferring 500,000 VND from account A to account B serves as the running example. The application needs to debit A, credit B, and record the transfer history. If the application stops midway or two users spend from the same account concurrently, correctness must be preserved across the **entire transaction**, not just per statement.

## 1. Atomicity — All or Nothing

Atomicity requires the changes of **a single transaction** to be committed together. If the transaction fails before committing, uncommitted changes must be discarded; it must not leave a state where money was deducted from A without being added to B.

An SQL transaction typically has the following lifecycle:

```text
BEGIN
  ├─ Operation 1
  ├─ Operation 2
  └─ Operation 3
       ├─ All succeed → COMMIT
       └─ Error       → ROLLBACK
```

Example using PostgreSQL with monetary amounts modeled as `NUMERIC(19,2)`:

```sql
CREATE TABLE accounts (
    id      BIGINT PRIMARY KEY,
    balance NUMERIC(19, 2) NOT NULL CHECK (balance >= 0)
);

CREATE TABLE transfer_history (
    request_id    UUID PRIMARY KEY,
    from_account  BIGINT NOT NULL REFERENCES accounts(id),
    to_account    BIGINT NOT NULL REFERENCES accounts(id),
    amount        NUMERIC(19, 2) NOT NULL CHECK (amount > 0),
    CHECK (from_account <> to_account)
);

BEGIN;

UPDATE accounts
SET balance = balance - 500000.00
WHERE id = 101 AND balance >= 500000.00;
-- The application must verify updated row count = 1.
-- If = 0: ROLLBACK and report invalid account or insufficient funds.

UPDATE accounts
SET balance = balance + 500000.00
WHERE id = 202;
-- If updated row count != 1: ROLLBACK.

INSERT INTO transfer_history
    (request_id, from_account, to_account, amount)
VALUES
    ('a1e9341c-7ae5-4e60-b9ce-5e9a8a394db7', 101, 202, 500000.00);

COMMIT;
```

The statements above **only illustrate the workflow pattern**; to be safe, the application must check the results of both `UPDATE` statements and only execute `COMMIT` after all conditions are satisfied. If the second statement or the `INSERT` fails, a single `ROLLBACK` cancels the earlier debit as well. In many DBMSs, an SQL error can also put the transaction into an aborted/error state, forcing a rollback before continuing.

**Atomicity does not mean every external system rolls back together.** If during this transaction the program sent an email, called a payment API, or wrote directly to another service, a database `ROLLBACK` cannot undo that action. Workflows interacting with external systems typically require a **transactional outbox**, **idempotent** operations (repeating produces no new side effect), or an appropriate compensating workflow.

**Savepoints** help recover a partial set of operations *inside* a transaction without changing the final commit boundary:

```sql
BEGIN;
UPDATE accounts SET balance = balance + 100 WHERE id = 101;
SAVEPOINT optional_step;
-- Optional operation that may fail.
ROLLBACK TO SAVEPOINT optional_step;
COMMIT;
```

`ROLLBACK TO SAVEPOINT` only discards changes made since the savepoint; earlier changes can still be committed. Do not confuse this mechanism with independently committing part of a transaction.

## 2. Consistency — Preserving Data Invariants

Consistency concerns **conditions that must always hold** before and after every successful transaction. In the transfer example, some invariants might be:

- Each account balance is non-negative, if the product does not allow overdrafts.
- Transfer history references existing accounts.
- The transfer amount is greater than 0 and the sender account differs from the receiver account.
- For an internal transfer without fees, the sum of both accounts' balances before and after is equal.

The database can enforce many rules with `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `NOT NULL`, `CHECK`, or triggers. These constraints are especially valuable because they apply to every write path, even when multiple applications access the data concurrently.

However, not every business invariant can be expressed by a single-row `CHECK`. For example, "each class has at most 30 seats," "one doctor is always on call," or "the total limit of a group of accounts does not exceed the budget" typically involve multiple rows. The application and the database must coordinate via schema structure, conditional queries, locks, or sufficiently strong isolation levels.

**Atomicity alone does not guarantee consistency.** A transaction that deducts 500,000 VND from A but due to a programming bug credits 50,000 VND to B can still commit atomically: it completes both statements yet violates money conservation. Conversely, a `CHECK (balance >= 0)` prevents negative balances, but does not replace checks for multi-row rules.

Responsibility diagram:

```text
Business Rules
    ├─ DB Schema and Constraints: prevent representable invalid states
    ├─ Application Logic: determine which operations are allowed
    └─ Concurrency Mechanisms: ensure checks still hold at write/commit time
                         ↓
                   Valid State
```

The **C in ACID** refers to invariants of transactional data; it differs from "consistency" in the **CAP** theorem, which concerns consistent observations across nodes of a distributed system during network partitions.

## 3. Isolation — What Happens When Transactions Overlap?

In a real system, two sessions may read and write the same dataset simultaneously. If each session reads a balance of 1,000,000 VND and calculates the new balance itself, two withdrawals of 300,000 and 500,000 VND can lead to an incorrect result:

| Time | Transaction T1 | Transaction T2 |
| --- | --- | --- |
| 1 | Read balance = 1,000,000 | |
| 2 | | Read balance = 1,000,000 |
| 3 | Write balance = 700,000 | |
| 4 | | Write balance = 500,000 |
| 5 | Commit | Commit |

The correct balance should be **200,000**, but the last write overwrote the previous transaction's result. This is a form of **lost update**. The exact execution history depends on the isolation level, `UPDATE` style, and conflict detection mechanism of the DBMS; this example shows the risk of the "read → compute in app → overwrite" pattern.

One way to reduce the risk for withdrawals is to perform a **conditional modification directly in SQL**, so the database checks and updates at the same time:

```sql
UPDATE accounts
SET balance = balance - 300000.00
WHERE id = 101 AND balance >= 300000.00;
-- Succeeds only when updated row count = 1.
```

When updating the stored column directly, the written row is typically locked for the duration of the transaction. This technique avoids overwriting based on a stale read as in the example above. Cases involving multiple rows or multiple rules still require dedicated concurrency design.

### Anomalies to Distinguish

| Anomaly | Brief Description | Example |
| --- | --- | --- |
| **Dirty read** | Reading uncommitted changes from another transaction. | Seeing a newly credited balance when the other transaction later rolls back. |
| **Non-repeatable read** | Re-reading the same row within a transaction and getting a new value committed by another transaction. | Checking a balance twice yields two different results. |
| **Phantom read** | Repeating a conditional query and getting a different set of matching rows due to another transaction committing. | Counting pending orders the second time yields more than the first time. |
| **Lost update** | One write overwrites a valid change from another write. | Two sessions both modify a balance based on a stale read value. |
| **Write skew** | Two transactions update different rows based on a shared condition, making the condition false after both commit. | Two doctors both take leave because each sees the other still on call. |

**Write skew** is notable because even *snapshot isolation* can still encounter this anomaly. For instance, T1 and T2 both check that two doctors are on call; T1 marks doctor A off duty, T2 marks doctor B off duty. Because they update different rows, some systems at isolation levels weaker than serializable may let both commit, leaving nobody on call.

### Isolation Levels

SQL defines four common isolation levels; their actual implementations and prevented anomalies differ across DBMSs:

| Isolation Level | Practical Meaning | Things to Note |
| --- | --- | --- |
| `READ UNCOMMITTED` | Weakest isolation requirement. | Under the standard model, uncommitted data may be visible; some DBs do not actually allow dirty reads. |
| `READ COMMITTED` | Reads only committed data. | Repeated reads may see different states; still must guard against lost updates and business anomalies depending on how queries are written. |
| `REPEATABLE READ` | Preserves stability when re-reading rows under the standard model. | Phantom and write skew rules depend on implementation; cannot be assumed equivalent to serializable by default. |
| `SERIALIZABLE` | The outcome of successful transactions is equivalent to some serial execution order. | May cause lock waits or abort a transaction to avoid invalid histories; the application must handle retries. |

Under the SQL standard's isolation definitions, `REPEATABLE READ` can still exhibit phantoms. **In PostgreSQL specifically**, `REPEATABLE READ` is snapshot-based and avoids typical phantoms, yet write skew can still occur; `SERIALIZABLE` adds checks to prevent non-serializable histories. PostgreSQL also treats `READ UNCOMMITTED` as `READ COMMITTED`. Other DBMSs have different behaviors and defaults; always consult the documentation of the version in use.

In SQL, you can set the isolation level for a transaction (PostgreSQL syntax example):

```sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

-- Read data, check business conditions, update data.

COMMIT;
```

A serializable transaction may be rejected when a conflict is detected. The application needs to **retry the entire transaction** starting from reading the conditions, rather than merely repeating the last SQL statement. Retries must have a limit, reasonable backoff/delay, and ensure external side effects are not unintentionally duplicated.

### Three Common Concurrency Control Techniques

**1. Pessimistic locking.** Read and lock the rows to be modified before deciding:

```sql
BEGIN;
SELECT id, balance
FROM accounts
WHERE id = 101
FOR UPDATE;
-- Check conditions and update within the same transaction.
COMMIT;
```

`SELECT ... FOR UPDATE` generally forces other transactions wanting to update the same row to wait. Locking multiple rows requires a consistent order to reduce deadlock risk. Do not hold a transaction open while waiting for HTTP calls or user input.

**2. Optimistic locking.** Increment a version column on every edit, and write only if the version matches what was read:

```sql
UPDATE documents
SET content = ?, version = version + 1
WHERE id = ? AND version = ?;
-- If 0 rows updated: data changed; reload and decide whether to retry.
```

This technique suits low-contention cases where users can resolve concurrent edits; it does not replace multi-row invariants.

**3. Constraints and conditional updates.** Use `UNIQUE`, `FOREIGN KEY`, `CHECK`, `UPDATE ... WHERE ...`, and affected row counts to push checks into the DB. For multi-row aggregate rules, locking a parent/representative row, redesigning the schema, or using `SERIALIZABLE` may be needed.

Choosing an isolation level is a **decision driven by the invariant to protect**. Raising all transactions to `SERIALIZABLE` does not automatically fix application logic bugs; using too weak a level without designing locks/constraints can also cause subtle corruption.

## 4. Durability — What Happens After a Successful Commit?

Durability means that once the DBMS **confirms a successful commit**, the changes must survive the kinds of failures the DBMS and its configuration promise to tolerate, such as an abrupt database process crash and restart.

Relational databases typically use a **write-ahead log (WAL)** or equivalent mechanism: writing the required recovery information to durable log storage before acknowledging commit, and possibly flushing data pages to disk on a separate schedule. On restart, the system uses the log to recover committed transactions and discard uncommitted changes. Details of syncing to storage (`fsync`, commit mode, battery-backed cache, and disk controllers) directly affect real-world guarantees.

Distinguish these milestones:

```text
Application sends COMMIT
       ↓
DB completes commit mechanism per configuration
       ↓
DB returns success result
       ↓
Application records business completion
```

**Network failures at the commit boundary can produce an indeterminate outcome for the application.** For example, the server committed, but the connection dropped before the client received the response. The client must not assume "not saved" and transfer money a second time. A unique `request_id` saved with the transaction allows looking up the result before retrying.

Durability **does not mean** "never lose data in any disaster":

- **WAL/redo logs** protect recovery from certain process or server crashes according to configuration.
- **Replicas** increase availability, but an **asynchronous** replica might not have received the final commit during failover.
- **Backups and restores** protect against accidental deletion, widespread corruption, or losing an entire storage cluster; periodic restore testing and appropriate RPO/RTO targets are necessary.
- **Durability settings** such as synchronous write modes, commit acknowledgments, and hardware quality determine the actual risk surface.

If a service only acknowledges a transaction after multiple nodes durably persist it, the chance of losing a commit on failover differs from acknowledging on the primary node alone. Read the product's durability contract and operational configuration carefully rather than inferring from the word "ACID" that every replica or backup holds the latest data.

## 5. Combining ACID at the Java Persistence Boundary

In JDBC, connections typically default to `autoCommit = true`: each statement forms its own commit boundary. If a business operation needs multiple statements to succeed together, open a transaction with `setAutoCommit(false)` and commit after all steps are valid.

The example below uses the schema from the Atomicity section. Monetary values use `BigDecimal`; `requestId` is a unique key to detect duplicate requests:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class TransferService {
    private final DataSource dataSource;

    public TransferService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(long from, long to, BigDecimal amount, UUID requestId)
            throws SQLException {
        if (amount == null || amount.signum() <= 0 || from == to || requestId == null) {
            throw new IllegalArgumentException("Invalid transfer information");
        }

        try (Connection c = dataSource.getConnection()) {
            c.setAutoCommit(false);
            try {
                try (PreparedStatement debit = c.prepareStatement(
                        "UPDATE accounts SET balance = balance - ? " +
                        "WHERE id = ? AND balance >= ?")) {
                    debit.setBigDecimal(1, amount);
                    debit.setLong(2, from);
                    debit.setBigDecimal(3, amount);
                    if (debit.executeUpdate() != 1) {
                        throw new IllegalStateException("Source account has insufficient funds");
                    }
                }

                try (PreparedStatement credit = c.prepareStatement(
                        "UPDATE accounts SET balance = balance + ? WHERE id = ?")) {
                    credit.setBigDecimal(1, amount);
                    credit.setLong(2, to);
                    if (credit.executeUpdate() != 1) {
                        throw new IllegalStateException("Destination account does not exist");
                    }
                }

                try (PreparedStatement log = c.prepareStatement(
                        "INSERT INTO transfer_history " +
                        "(request_id, from_account, to_account, amount) " +
                        "VALUES (?, ?, ?, ?)")) {
                    log.setObject(1, requestId);
                    log.setLong(2, from);
                    log.setLong(3, to);
                    log.setBigDecimal(4, amount);
                    log.executeUpdate();
                }

                c.commit();
            } catch (SQLException | RuntimeException error) {
                try {
                    c.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

This snippet demonstrates placing **two updates and a history insert inside the same transaction**. Before applying it to a production system, you need to add transfer authorization checks, limit checks, currency rounding rules, timeout controls, monitoring, business error classification, and complete idempotency handling.

Several important implementation details:

1. **Conditional `UPDATE` statements** prevent writing negative balances. Checking `executeUpdate() == 1` is critical because SQL can execute without error while updating 0 rows.
2. **DB constraints** catch invalid states even if a developer misses a check in Java.
3. **Rollback in the `catch` block** cleans up uncommitted changes on error. If the commit response was lost, calling rollback on the client side does not prove the transaction did not commit; you must check using `requestId`.
4. **Row locks created by updates** can cause two opposite-direction transfers to deadlock. The system needs a consistent lock ordering and appropriate retries for conflict errors.
5. **History with a `request_id` unique key** helps detect duplicate requests. When rejected for a duplicate key, read the stored transaction and verify matching parameters rather than treating every duplicate error as success.

In a Spring application, `@Transactional` can manage this boundary at the service layer when invoked through an appropriate proxy mechanism. Remember that Spring's default typically rolls back on `RuntimeException` and `Error`; checked exceptions do not trigger rollback by default unless `rollbackFor` or an equivalent rule is configured. Calling a `@Transactional` method internally on the same object may also bypass the proxy. Verify your framework's transaction management behavior and do not mix independent local transactions assuming they are one.

### When a Transaction Must Emit an Event

Suppose after transferring money, the application must publish `TransferCompleted` to a message broker. If it crashes after commit before sending the event, the transfer record exists while other systems receive no notification. If it sends the notification before committing, consumers may observe a transaction that actually rolls back.

The **transactional outbox** pattern solves the *lost event* problem:

```text
Transaction in Primary DB
  ├─ Update balances
  ├─ Write transfer history
  └─ INSERT outbox_event(request_id, type, payload)
               ↓ COMMIT
Worker reads outbox → sends to broker → marks as sent
               ↓
Consumer handles idempotently by event_id
```

The outbox and business data are persisted atomically together. The worker can send duplicates if it crashes after sending and before marking as sent, so the receiver must handle duplicates. This pattern does not turn two systems into a single global ACID transaction; it combines a local transaction with reliable redelivery.

## 6. Interpreting Failure Scenarios Through ACID

| Scenario | Related Property | Expected Handling |
| --- | --- | --- |
| Debit succeeds, credit fails before commit | Atomicity | Roll back everything, leaving no standalone deducted balance. |
| Transfer exceeds balance and violates `CHECK` or conditional update | Consistency | Reject invalid state; return an appropriate business error. |
| Two users withdraw from one account concurrently | Isolation | Use conditional updates, locks, or versioning to avoid overwrites and stale checks. |
| Two doctors concurrently request leave when each sees the other on call | Isolation + Consistency | Protect multi-row invariants via locking/serializable design or suitable constraint modeling. |
| DB crashes after returning a successful COMMIT | Durability | Recover the committed transaction according to storage guarantees and configuration. |
| Connection drops during COMMIT, client gets no response | Durability + idempotency | Query by unique request ID before deciding to retry. |
| Commit succeeds but app crashes before sending event | Atomicity scoped to the DB | Write outbox in the same transaction, worker retries sending, consumer deduplicates. |
| Failover to an asynchronous replica right after primary failure | System-level durability | Evaluate replication lag, failover mechanism, RPO, and recovery strategy. |

## 7. Transaction Design and Verification Rules

When building persistence for a Java use case, start with the question: **"Which changes must succeed together?"** Then:

1. Define concrete business **invariants**, covering both single-row and multi-row rules.
2. Choose a transaction boundary enclosing all data changes that must go together; keep transactions short.
3. Push critical data constraints into the DB; use conditional SQL updates where appropriate.
4. Identify operations that may run **concurrently**, which read values must be protected, and the required isolation level/locking.
5. Check updated row counts, SQL exceptions, deadlines/timeouts, and indeterminate commit failures.
6. Prepare unique request IDs and controlled retries for flows that may be re-invoked.
7. Separate external service calls from long transactions; use an outbox or suitable coordination mechanism when needed.
8. Verify actual durability through commit configuration, storage monitoring, backups, restores, and replication mechanics.

You can validate a design by asking four questions against a scenario: **If an error happens between two statements, is the data still right (A)? If both statements run but the business formula is wrong, what catches it (C)? If two users act at once, what outcomes are permitted (I)? If success was reported and the server crashes, where is the data recovered from (D)?**

ACID is the foundation for understanding transactions, yet the reliability of a persistence system also depends on how Java defines business boundaries, uses proper constraints and isolation levels, handles errors explicitly, implements backups, and integrates external systems safely. These four properties must be evaluated **together** when designing a critical data write path.
