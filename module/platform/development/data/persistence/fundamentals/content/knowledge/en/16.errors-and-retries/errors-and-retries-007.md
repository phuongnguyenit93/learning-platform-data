# Choosing Retry Scope for a Single Statement or an Entire Transaction

When a database operation fails, a Java application typically has three choices: re-run **a single SQL statement**, abort and re-run the **entire transaction**, or **stop to verify the outcome** before doing anything further. Picking the wrong *retry scope* can deduct data twice, evaluate business checks on stale values, emit duplicate events, or worsen overload.

For example, two people try to book the last seat simultaneously. Each request reads remaining seats, checks the condition, decrements inventory, and inserts a booking record inside a transaction. If one transaction is aborted due to an isolation conflict, re-running only the final `INSERT` or `UPDATE` is wrong: the "seat still available" decision must be recomputed from the start. Conversely, when a standalone read-only query hits a transient error before returning results, re-running that exact query on a fresh connection is sometimes sufficient.

In the **Errors and Retries** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, the goal is to recognize transaction state after failures, choose retry scopes aligned with Java persistence boundaries, and separate **errors guaranteed to have aborted the operation** from **unknown commit outcomes**.

## 1. Three Distinct Decisions After a Failure

| Decision | When to Consider | Conditions That Must Hold |
| --- | --- | --- |
| **Retry a single statement** | An isolated read encounters a transient error; or a SQL statement inside a transaction is permitted by the DB to retry after appropriate state recovery. | Prior attempt is guaranteed not to have caused non-repeatable business effects, or operation is idempotent; transaction remains valid if reused. |
| **Retry the entire transaction** | Deadlock victim, serialization failure, a rolled-back transaction, or any read–decide–write sequence needing fresh consistent data. | Abort/confirm abort of the old transaction; open a new transaction; re-run checks, calculations, and writes. |
| **Stop and reconcile** | Connection drop/timeout right during `COMMIT`; unsure whether writes or external actions succeeded. | Look up outcome by unique request code, idempotency key, or reconciliation mechanism before triggering effects again. |

These three decisions do not align one-to-one with three Java exception types. For instance, a timeout `SQLException` can occur **before SQL executes**, **while waiting on locks**, **while the server is writing**, or **after the DB committed but the response was lost**. You cannot decide retries solely from the word "timeout".

Conceptual decision flow:

```text
DB operation reports error
        |
        v
Certain prior operation/transaction failed
and no uncertain effects remain?
        |
    +---+---+
   No      Yes
    |       |
    v       v
Reconcile Does DB still keep transaction valid?
before         |
retrying    +--+-----------------+
           No                   Yes
             |                   |
             v                   v
      Retry whole tx       Can retry statement
      if error classified  if safe and useful
      & business permits
```

In practice, answering "does the DB keep the transaction valid?" and "did it definitely fail?" depends on **DBMS, version, SQLSTATE/error code, configuration, and failure location**. Unless safety conditions are proven, do not auto-retry write operations.

## 2. Distinguishing Statement, Transaction, and Business-Request Scope

A **SQL statement** is the unit sent via `PreparedStatement.executeQuery()` or `executeUpdate()`. A **transaction** can contain multiple SQL statements and decisions based on recently read data. A **business request** can also span HTTP calls, emails, or message brokers outside the DB transaction.

Example booking workflow:

```text
Booking request R-123
  |
  +-- BEGIN transaction
  |     SELECT seats_left
  |     Decide: enough seats?
  |     UPDATE seats_left = seats_left - 1
  |     INSERT booking(request_id = R-123)
  |     COMMIT
  |
  +-- Send confirmation email after commit / via outbox
```

If `COMMIT` reports a serialization failure, the entire old transaction failed under DB rules, so restart from `SELECT` and recompute decisions. If `UPDATE` committed and the client lost the response, re-running the entire request without an idempotency key can reserve another seat. If an email was already sent before part of the DB failed, retrying cannot "unsend" that email.

Therefore, before writing a retry loop, establish three boundaries:

1. **DB atomicity boundary:** which statements must commit or roll back together?
2. **Business decision boundary:** which reads, checks, and calculations must re-run if data changes?
3. **External side-effect boundary:** which actions cannot be undone by `ROLLBACK` and require idempotency/outbox?

Only after answering these three questions can you pick the right retry scope.

## 3. Retrying a Single Statement: When Is It Appropriate?

### 3.1. Standalone Read-Only Query With No Side Effects

A read-only `SELECT` running outside a long business transaction is usually the easiest candidate. Suppose a screen only fetches an order's current status:

```sql
SELECT status, updated_at
FROM orders
WHERE order_id = ?;
```

If the connection drops before returning results, the service can open another connection and rerun if policy classifies it as a transient error. The new read **may observe a different state**, since another transaction could have committed in between; that is acceptable if the requirement is "read current state."

However, **not every statement starting with `SELECT` is harmless**: it may call a function with side effects, take `FOR UPDATE` locks, or sit mid-way through a transactional decision chain. If a read's output feeds an open transaction, retrying just the `SELECT` can mix snapshots or break logic.

### 3.2. Conditional Writes or Idempotency Keys

Never assume this write statement is idempotent:

```sql
UPDATE accounts
SET balance = balance - 100
WHERE account_id = 42;
```

If the server committed the first execution and the client missed the response, resending deducts another 100. A `balance >= 100` predicate prevents negative balances, **not double deductions**.

Conversely, a statement setting a fixed state:

```sql
UPDATE orders
SET status = 'CANCELLED'
WHERE order_id = ? AND status = 'PENDING';
```

may leave the row in the same state if repeated, yet the application must still interpret a `0` updated row count and account for triggers, audits, events, permission checks, and accompanying actions. "Idempotent on one row's state" does not automatically mean "idempotent business request."

For operations with once-only effects, a unique request key such as `request_id` plus a `UNIQUE` constraint enables reliable reconciliation. That key must bind to the **request content**: two requests with the same key and different amounts must never be treated as identical.

### 3.3. Statements Inside a Transaction

When a SQL statement fails, you cannot assume the connection remains in a state allowing subsequent statements. In **PostgreSQL**, most SQL errors mark the current transaction as aborted; normal statements afterward will fail until a full `ROLLBACK` or a valid `ROLLBACK TO SAVEPOINT`.

```sql
BEGIN;
SAVEPOINT before_optional_write;

-- Suppose this violates a foreign key and raises SQLSTATE 23503:
INSERT INTO order_tags(order_id, tag_id) VALUES (1001, 999999);

-- Application must handle the error before continuing SQL:
ROLLBACK TO SAVEPOINT before_optional_write;
RELEASE SAVEPOINT before_optional_write;

-- Continue only the remaining valid work, then COMMIT.
COMMIT;
```

Here, a savepoint allows **discarding an optional subset of operations** and continuing the parent transaction. Yet a foreign key violation because `tag_id` does not exist is **not** a sensible reason to immediately retry the exact same `INSERT` with identical parameters. Address the cause, choose the business fallback (skip tagging, return error, or reload data), and retry a SQL statement only if recovery actually makes success possible.

In other DBMSs, lock timeouts, deadlocks, and post-error transaction behavior differ from PostgreSQL. For example, **MySQL/InnoDB** by default usually rolls back the **entire transaction** on deadlock victim selection, whereas lock wait timeout normally rolls back only the **statement** (though `innodb_rollback_on_timeout` changes that scope). Never write one generic handler for every "lock" error without verifying the target DB.

## 4. Retrying the Entire Transaction: When Decisions Must Be Recomputed

A transaction commonly executes **read → check → write**. If the DBMS aborts the transaction due to deadlock or serialization failure, earlier reads are no longer valid grounds for writing. Start a new transaction with a fresh snapshot/locks and re-run all steps.

For example, two doctors both check the rule "at least one doctor remains on call" and each updates **their own row**. Under an isolation level that allows write skew, both could commit and leave the shift empty. Under PostgreSQL `SERIALIZABLE`, the engine detects the non-serializable schedule and aborts one transaction with SQLSTATE `40001`. On retry, the aborted party must recount on-call doctors; repeating only the final `UPDATE` defeats isolation guarantees.

Situations commonly requiring full-transaction retries:

| Signal | Examples | Handling |
| --- | --- | --- |
| Serialization failure | PostgreSQL SQLSTATE `40001` | Roll back if still needed/possible, open new transaction, rerun full logic, cap attempts. |
| Deadlock victim | PostgreSQL `40P01`; SQL Server error `1205`; MySQL error `1213` | Transaction chosen as victim; recover per DB/driver and retry entire DB unit of work. |
| Optimistic lock conflict | `UPDATE ... WHERE version = ?` returns `0` rows | Reload state, re-check business rules; may report "data changed" instead of auto-retrying. |
| Multi-step dependent transaction | Check balance then debit/credit two accounts | If re-run, re-execute both checks and the full write group. |

An **optimistic conflict** is not necessarily an infrastructure glitch: if a user is editing data someone else just updated, reporting a conflict and asking for a fresh decision may be far better than blindly retrying. For automated background tasks, bounded retries make sense when business logic allows recomputing on fresh data.

**Never place HTTP calls, emails, payment gateway calls, or irreversible side effects inside a transaction retry loop**. Every attempt could re-execute them even if the DB commits only once. Separate them via outbox/idempotency/state machines as required.

## 5. Java/JDBC Example: Properly Retrying the Entire Transaction

Consider an event-booking service. `event_inventory` tracks remaining seats; `bookings` stores unique booking IDs. This example targets **PostgreSQL**, Java 17+, and a compatible JDBC driver. In real systems, define foreign keys, payment status, and seat-hold policies appropriately.

```sql
CREATE TABLE event_inventory (
    event_id   BIGINT PRIMARY KEY,
    seats_left INTEGER NOT NULL CHECK (seats_left >= 0)
);

CREATE TABLE bookings (
    booking_id UUID PRIMARY KEY,
    event_id   BIGINT NOT NULL REFERENCES event_inventory(event_id)
);
```

A single attempt reads inventory, checks availability, decrements seats conditionally, inserts the booking, and commits. The retry loop sits **outside connection and transaction boundaries**. Only PostgreSQL errors reporting transaction abort from serialization/deadlock trigger automatic retries in this example:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

public final class BookingService {
    private static final int MAX_ATTEMPTS = 3;
    private final DataSource dataSource;

    public BookingService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean reserve(long eventId, UUID bookingId)
            throws SQLException, InterruptedException {
        if (bookingId == null) {
            throw new IllegalArgumentException("bookingId must not be null");
        }

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            boolean shouldRetry = false;

            try (Connection connection = dataSource.getConnection()) {
                // Set isolation before starting the transaction.
                connection.setTransactionIsolation(
                        Connection.TRANSACTION_SERIALIZABLE);
                connection.setAutoCommit(false);

                try {
                    int seatsLeft = readSeatsLeft(connection, eventId);
                    if (seatsLeft < 1) {
                        connection.rollback();
                        return false;
                    }

                    int updated = decrementIfAvailable(connection, eventId);
                    if (updated != 1) {
                        // May have run out of seats; do not confirm booking.
                        connection.rollback();
                        return false;
                    }

                    insertBooking(connection, bookingId, eventId);
                    connection.commit();
                    return true;
                } catch (SQLException failure) {
                    try {
                        connection.rollback();
                    } catch (SQLException rollbackError) {
                        failure.addSuppressed(rollbackError);
                        // Do not continue when old connection/transaction
                        // state cannot be determined.
                        throw failure;
                    }

                    if (isTransactionAbort(failure)
                            && attempt < MAX_ATTEMPTS) {
                        shouldRetry = true;
                    } else {
                        throw failure;
                    }
                } catch (RuntimeException failure) {
                    try {
                        connection.rollback();
                    } catch (SQLException rollbackError) {
                        failure.addSuppressed(rollbackError);
                    }
                    throw failure;
                }
            } // Return connection to pool before waiting for next attempt.

            if (shouldRetry) {
                // Short backoff + jitter, outside the transaction.
                long delayMillis =
                        ThreadLocalRandom.current().nextLong(30L, 121L)
                        * attempt;
                try {
                    Thread.sleep(delayMillis);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw interrupted;
                }
            }
        }
        throw new IllegalStateException("Unreachable branch");
    }

    private static boolean isTransactionAbort(SQLException error) {
        String state = error.getSQLState();
        return "40001".equals(state) || "40P01".equals(state);
    }

    private static int readSeatsLeft(Connection connection, long eventId)
            throws SQLException {
        String sql =
                "SELECT seats_left FROM event_inventory WHERE event_id = ?";
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, eventId);
            try (ResultSet rows = ps.executeQuery()) {
                if (!rows.next()) {
                    throw new IllegalArgumentException("Event not found");
                }
                return rows.getInt(1);
            }
        }
    }

    private static int decrementIfAvailable(Connection connection, long eventId)
            throws SQLException {
        String sql = """
                UPDATE event_inventory
                SET seats_left = seats_left - 1
                WHERE event_id = ? AND seats_left > 0
                """;
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, eventId);
            return ps.executeUpdate();
        }
    }

    private static void insertBooking(Connection connection, UUID bookingId,
                                      long eventId) throws SQLException {
        String sql =
                "INSERT INTO bookings(booking_id, event_id) VALUES (?, ?)";
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setObject(1, bookingId);
            ps.setLong(2, eventId);
            ps.executeUpdate();
        }
    }
}
```

In this code:

1. **Re-read all data on retry:** each attempt calls `readSeatsLeft()` and decides fresh. Never cache prior read values in variables across transaction retries.
2. **Atomicity:** inventory decrement and booking insert share one transaction; if insert fails, rollback reverts the decrement too.
3. **Bounded retries:** only `40001` and `40P01` trigger retries in this PostgreSQL example. After max attempts, the error propagates to the caller; no infinite loop exists.
4. **Release resources:** `try-with-resources` closes the connection after each attempt; `Thread.sleep` runs only **after** leaving the connection-borrowing scope, avoiding holding DB locks during backoff. Because the code modifies `autoCommit` and isolation, verify the pool/driver restores defaults cleanly before returning connections to other callers.
5. **Clear failure outcomes:** sold out or missing event are business outcomes; never retry them as infrastructure failures.
6. **Ambiguous commit boundary:** the code does not retry timeouts/connection drops with SQLSTATE other than `40001`/`40P01`, because a failure after sending `COMMIT` leaves it unclear whether the booking was created.

**Example limitations:** `booking_id` serves as a unique key for the application to **reconcile when outcomes are unknown**. This alone is not a complete idempotent API: if a client resends an already-succeeded booking, depending on timing it might hit unique conflict `23505` or see zero seats left. The API layer must look up `booking_id`, verify it matches `event_id`, and return that request's outcome rather than treating `23505` as a retry signal. If a valid booking already exists with the same ID and different parameters, reject the request as a conflict.

In production apps, error codes may sit nested inside framework exceptions. Classify by error code and SQLSTATE from the actual driver rather than string-matching exception messages. Even if the server aborts a transaction while keeping the connection alive, start the next attempt in a new transaction with clean resource state.

## 6. When to Retry a Single Statement in Java?

An isolated read service can borrow a fresh connection per attempt:

```java
// Sketch of structure; isRetryableReadError is an application-implemented
// DB/driver error classification policy.
for (int attempt = 1; attempt <= 3; attempt++) {
    try (Connection c = dataSource.getConnection();
         PreparedStatement ps = c.prepareStatement(
                 "SELECT status FROM orders WHERE order_id = ?")) {
        ps.setLong(1, orderId);
        try (ResultSet rows = ps.executeQuery()) {
            return rows.next() ? rows.getString(1) : null;
        }
    } catch (SQLException error) {
        if (attempt == 3 || !isRetryableReadError(error)) {
            throw error;
        }
        // Finite backoff here, once the connection is closed.
    }
}
```

This is a **sketch**, not a complete Java method: it assumes `dataSource`, `orderId`, and `isRetryableReadError` exist in the application layer. Retrying a read like this is valid only if the interface permits returning **the latest state on retry**, and the query has no side effects.

For a write inside a long transaction, never mechanically wrap `executeUpdate()` in a similar loop. First verify:

- Has previous SQL already committed? If unsure, reconcile.
- Did the DB mark the open transaction aborted? If so, roll back fully or to an appropriate savepoint.
- Can that SQL statement repeat without causing double effects?
- Do earlier reads and business checks remain valid if underlying data changed?

If any answer is uncertain, retrying just **one SQL statement** is likely the wrong scope.

## 7. When You Do Not Know Whether COMMIT Succeeded

One of the most dangerous failures is when the client never receives the commit response:

```text
Application                 DB
   |                        |
   | ------- COMMIT ------> |
   |                        | Write log / confirm commit
   |  X (connection lost)   |
   |                        |
   |   No ACK received      |
```

Both possibilities match what the application observes: the transaction **committed** and the response was lost, or it **did not commit** due to a failure before confirmation. Calling `rollback()` on a broken connection cannot prove the server aborted the transaction. A `commit()` call throwing an exception is **insufficient** to infer all prior writes rolled back.

With a unique `booking_id`, a safer workflow is:

1. Keep the original request's `booking_id`; **never** generate a new ID when retrying or reconciling.
2. Once connectivity recovers, query booking status by ID against a data source consistent enough for the decision (usually the primary DB).
3. If a booking exists with the matching `event_id`, return the recorded result; if it exists with different parameters, report an idempotency conflict.
4. If no booking appears, base retry policy on the read source's consistency guarantees and your locking/idempotency design. Never conclude "definitely never committed" from a single read on a lagging replica.
5. If payments, emails, or message brokers are also involved, reconcile those effects using corresponding request IDs.

This boundary separates two failure modes: **server confirmed transaction abort** lets you retry on a new transaction; **client missed the commit result** requires resolving uncertainty first.

## 8. Timeouts, Backoff, and Retry Limits

No retry scope is safe if unbounded or if resources stay held while waiting. Under heavy load, thousands of failing requests retrying simultaneously pile extra pressure onto the DB.

| Measure | Purpose | Notes |
| --- | --- | --- |
| **Cap attempts and total duration** | Avoid holding requests indefinitely | Respect deadlines from upstream HTTP/gRPC or queues. |
| **Backoff with jitter** | Spread attempts, reduce synchronized contention | Sleep only after rolling back and returning DB connections/locks. |
| **Error classification** | Retry only recoverable failure classes | Timeouts, deadlocks, unique violations, and connection drops require distinct policies. |
| **Idempotency key** | Prevent recreating already-completed effects | Store state/output by unique key, verify matching parameters. |
| **Circuit breakers and bulkheads** | Prevent cascading failures when dependencies degrade | Does not alter transaction state or replace rollback. |
| **Logs/metrics** | Distinguish helpful retries from retry storms | Track root error rates, retry counts, wait durations, latency, and unknown-commit counts. |

Also avoid **nested retries**. If the repository retries three times, the service retries three times, and the HTTP gateway retries three times, one request can trigger up to 27 attempts if every layer exhausts its count. Designate one layer that **owns retries for a business unit of work**; lower layers can simply classify and propagate errors upward.

Queue-based systems should consider asynchronous retries with delay queues or dead-letter queues when immediate responses are unnecessary. Yet workers re-running jobs still need idempotency and controlled transaction boundaries.

## 9. DBMS Differences You Must Verify

Not just the exception name, **actual rollback scope** and failure timing dictate retry boundaries.

| DBMS | Behavior to Confirm |
| --- | --- |
| **PostgreSQL** | SQLSTATE `40001` (serialization failure) and `40P01` (deadlock) typically require retrying the **entire transaction**. After a SQL error inside a transaction, subsequent statements are rejected until `ROLLBACK` or a valid `ROLLBACK TO SAVEPOINT`. |
| **MySQL/InnoDB** | Deadlock victims typically roll back the whole transaction; lock wait timeouts roll back only the statement by default unless `innodb_rollback_on_timeout` changes it. Distinguish MySQL errors 1213/1205 and SQLSTATEs. |
| **SQL Server** | Deadlock victims usually raise error 1205; restart the transaction. After other errors, check transaction state—such as via `XACT_STATE()` in T-SQL—before proceeding. |
| **Oracle Database** | Serialization errors, deadlocks, and statement-level rollbacks have distinct rules; do not assume PostgreSQL's all-transaction abort semantics apply universally. |
| **SQLite** | `SQLITE_BUSY`, `SQLITE_BUSY_SNAPSHOT`, journal/WAL modes, and upgrading read transactions to write transactions may require retrying outside the current transaction. |

Even within a single DBMS, isolation levels, lock timeout settings, auto-commit mode, savepoints, and transaction managers alter behavior. A sound implementation reads the target DB/driver documentation and verifies with two-session schedules rather than relying on generic online error tables.

In **Spring**, `@Transactional` establishes transaction boundaries through the transaction manager. Once an exception marks the transaction `rollback-only`, re-calling a repository method **within the same transaction** does not create a clean transaction. Place retries outside the proxy or at a boundary starting a fresh transaction—for example, via a separate orchestrator or properly configured `TransactionTemplate`. When placing `@Retryable` and `@Transactional` on the same method, verify **advice/interceptor ordering**, since that determines whether each attempt gets a fresh transaction or reuses the broken one.

## 10. Practice Exercises

### Exercise 1 — Choosing Scope

A transaction performs three steps:

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT seats_left FROM event_inventory WHERE event_id = 10;
UPDATE event_inventory
SET seats_left = seats_left - 1 WHERE event_id = 10;
INSERT INTO bookings(booking_id, event_id) VALUES ('00000000-0000-0000-0000-000000000010', 10);
COMMIT;
```

`COMMIT` returns SQLSTATE `40001`. Should only the `INSERT` be retried? **Answer:** no. The old transaction aborted due to conflict; start a new transaction, re-read seat counts, re-check conditions, and run the required writes. Also, the `UPDATE` in this exercise needs `seats_left > 0` to prevent negative seat counts.

### Exercise 2 — Timeout and Unknown Outcome

The application calls `COMMIT` for a debit operation, then the socket disconnects before receiving a response. Can the exact debit command be retried right away? **Answer:** no. Verify the request by unique idempotency key or recorded transaction status, because the first attempt may already have committed.

### Exercise 3 — Savepoints

A group of optional tagging steps sits after `SAVEPOINT optional_tag`. The `INSERT` violates a PostgreSQL foreign key and returns `23503`. Should you retry the statement, the entire transaction, or roll back to the savepoint? **Answer:** if business rules allow skipping the tag, roll back to the savepoint and continue with mandatory work. Retrying the same statement with an invalid tag ID helps nothing; if the error breaks overall transaction invariants, roll back completely.

### Exercise 4 — Lock Errors and Backoff

Two transactions contend for data; PostgreSQL picks one as deadlock victim (`40P01`). The application holds its connection while calling `Thread.sleep(5000)` before retrying. What needs fixing?

**Answer:** roll back and close/return the connection before sleeping, then retry the **entire transaction** in a fresh transaction; cap attempts and use short backoff with jitter. Sleeping inside an old transaction can keep holding resources and increase contention.

### Checklist Before Implementing Retries

- Have you separated **already-aborted** errors, **statement-only** cancellations, business errors, and **unknown commit** cases?
- Which reads, checks, and writes belong to one consistency unit and must re-run from the beginning?
- Outside the transaction, could emails, HTTP calls, brokers, files, or payments execute twice?
- Does each retry open a clean transaction, roll back properly, and release connections before backoff?
- Is there an idempotency key/business key for unknown write outcomes, and are parameters validated for mismatches?
- Are attempt limits, deadlines, DBMS-specific SQLSTATE/error classification, metrics, and final failure handling in place?
- Have you tested concurrently under serialization conflicts, deadlocks, optimistic conflicts, commit-time disconnects, and restarts?

**Conclusion:** Retry scope is governed by **end-to-end consistency**, post-error transaction state, and the ability to verify whether effects already occurred. An isolated read may need only a statement retry; conflicts that abort a transaction demand re-running all read–decide–write steps; and unknown commit outcomes must be reconciled before creating effects again. Every strategy requires retry limits, resource release, and idempotency protection.
