# Savepoints and Limits of Partial Recovery

In a database transaction, an application sometimes needs to attempt an operation that might fail while still keeping valid changes made earlier. A **savepoint** is a marker *inside an open transaction* allowing rollback to that point without necessarily discarding the entire transaction. This mechanism often appears in batch processing, workflows with optional steps, or Java code that needs to recover from a specific SQL error.

For example: an order-creation system must save the order record and the order-created event. Attaching a UI display tag is only an optional feature; if the tag ID no longer exists, the system can discard the tag-related changes, continue saving the primary event, and complete the order. Savepoints help specify the exact scope to discard.

Within **DATA_PERSISTENCE_FUNDAMENTALS**, understanding savepoints also requires knowing transaction boundaries in the Java persistence layer, how to handle connection errors, and the difference between recovering partial data and recovering an entire business workflow. A savepoint **does not** create an independently committed transaction.

## 1. Three Operations: Create, Roll Back To, and Release a Savepoint

DBMSs that support savepoints typically provide commands like:

```sql
BEGIN;

-- Change A: mandatory
SAVEPOINT before_optional_step;

-- Change B: can be discarded if the optional step fails
ROLLBACK TO SAVEPOINT before_optional_step;

-- Can release the marker once no longer needed
RELEASE SAVEPOINT before_optional_step;

-- Change C: mandatory, executed after recovery
COMMIT;
```

The block above is a **syntax outline**; the "Change A/B/C" placeholders should be replaced with real SQL. Meaning of each command:

| Command | Role | Things to Remember |
| --- | --- | --- |
| `SAVEPOINT name` | Places a marker within the current transaction. | Meaningful only while a transaction is open; requires DB/driver support. |
| `ROLLBACK TO SAVEPOINT name` | Undoes transaction changes made since the chosen marker. | Changes before the marker remain *uncommitted*; the transaction can continue. |
| `RELEASE SAVEPOINT name` | Removes the savepoint marker when returning to it is no longer needed. | **Does not commit** any changes. |
| `COMMIT` | Confirms the current transaction. | Only changes remaining after any rollbacks to savepoints are committed. |
| `ROLLBACK` (without `TO`) | Cancels the entire open transaction. | Discards changes both before and after savepoints, except side effects outside transaction scope. |

Timeline visualization:

```text
BEGIN
  |
  +-- A: create order            [kept]
  |
  +-- SAVEPOINT s1  <----------- recovery marker
  |
  +-- B1: create UI note         [discarded]
  +-- B2: attach invalid tag     [error]
  |
  +-- ROLLBACK TO s1 ------------ return to state at s1
  |
  +-- C: record order event      [kept]
  |
COMMIT                            A and C are committed
```

"Rolling back" to a marker only restores data state within the DBMS's capabilities; it does not rewind program execution time. Java code, HTTP calls, sent emails, and external side effects have still occurred.

## 2. SQL Example: A Group of Optional Steps Fails

The following example uses **PostgreSQL**. Assume the application has these tables:

```sql
CREATE TABLE orders (
    order_id     BIGINT PRIMARY KEY,
    customer_id  BIGINT NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL CHECK (total_amount >= 0),
    status       VARCHAR(20) NOT NULL
);

CREATE TABLE tags (
    tag_id   BIGINT PRIMARY KEY,
    tag_name VARCHAR(40) NOT NULL
);

CREATE TABLE order_ui_notes (
    order_id BIGINT PRIMARY KEY REFERENCES orders(order_id),
    note     TEXT NOT NULL
);

CREATE TABLE order_tags (
    order_id BIGINT PRIMARY KEY REFERENCES orders(order_id),
    tag_id   BIGINT NOT NULL REFERENCES tags(tag_id)
);

CREATE TABLE order_events (
    order_id   BIGINT NOT NULL REFERENCES orders(order_id),
    event_type VARCHAR(30) NOT NULL,
    PRIMARY KEY (order_id, event_type)
);
```

The business rule here is: **the order and the order-created event must succeed together**; the display note and tag are saved only if *both* succeed. Because `order_tags.tag_id` has a foreign key to `tags`, a non-existent tag ID causes a constraint error.

In the same connection session, you can execute step by step as follows (assuming tag ID `999999` is not in `tags`):

```sql
BEGIN;

INSERT INTO orders (order_id, customer_id, total_amount, status)
VALUES (1001, 42, 250000, 'NEW');

SAVEPOINT before_optional_tag;

INSERT INTO order_ui_notes (order_id, note)
VALUES (1001, 'Display gift tag');

-- The next statement fails if tag_id = 999999 is not in tags.
INSERT INTO order_tags (order_id, tag_id)
VALUES (1001, 999999);

-- After the error, the application catches the exception and runs:
ROLLBACK TO SAVEPOINT before_optional_tag;
RELEASE SAVEPOINT before_optional_tag;

INSERT INTO order_events (order_id, event_type)
VALUES (1001, 'CREATED');

COMMIT;
```

In PostgreSQL, when `INSERT INTO order_tags` violates the foreign key (SQLSTATE `23503`), the portion of the transaction after the savepoint enters an error state. Before continuing with normal SQL, the application needs `ROLLBACK TO SAVEPOINT before_optional_tag`. After this command, the note record created after the marker is also undone; the `orders` record created before the marker remains in the transaction. The subsequent `INSERT INTO order_events` can then succeed, and `COMMIT` confirms both the order and the event.

To run the failure example manually, the client must allow continuing to send commands after an error in the same transaction session; an SQL client configured to abort the entire script on any error will not automatically run the trailing `ROLLBACK TO` commands. In a real application, catch the error and issue the recovery commands in a controlled way.

**If both optional steps succeed**, do not call `ROLLBACK TO`; simply call `RELEASE SAVEPOINT before_optional_tag` before proceeding with the mandatory steps. You can verify the state after the failure example with:

```sql
SELECT * FROM orders WHERE order_id = 1001;
SELECT * FROM order_ui_notes WHERE order_id = 1001;
SELECT * FROM order_tags WHERE order_id = 1001;
SELECT * FROM order_events WHERE order_id = 1001;
```

Expected outcome: order `1001` and event `CREATED` exist; the rolled-back note and tag do not. This holds when the statements truly execute in one transaction and `COMMIT` succeeds.

## 3. A Savepoint Is Not an Independent Nested Transaction

Some resources refer to savepoints as a form of "nested transaction," yet the accurate understanding is **an undo marker inside the same parent transaction**. Suppose:

```sql
BEGIN;
INSERT INTO orders (order_id, customer_id, total_amount, status)
VALUES (1002, 42, 100000, 'NEW');

SAVEPOINT after_order;
INSERT INTO order_events (order_id, event_type)
VALUES (1002, 'CREATED');
RELEASE SAVEPOINT after_order;

ROLLBACK;
```

Even after `RELEASE SAVEPOINT`, the final `ROLLBACK` deletes *both* records. Therefore:

- There is no "commit only part B" simply by calling `RELEASE SAVEPOINT`.
- If the parent transaction is rolled back, all undoable changes in that transaction are discarded.
- Savepoints share the **same connection and same transaction boundary** and do not create a new isolation level.
- If an operation must truly commit even when the main transaction is aborted, that requires a **separate transaction**, with its own consistency risks; savepoints cannot provide that.

A transaction can have multiple savepoints. For example `s1` then `s2`: when rolling back to `s1`, changes after `s1` are discarded and markers created after `s1` are no longer usable under PostgreSQL behavior. `ROLLBACK TO s1` does not itself destroy `s1`; you can roll back to it again or release it after recovery. Use clear names and avoid duplicate names within the same transaction to prevent ambiguity when selecting markers.

## 4. Important Limits of Partial Recovery

### 4.1. Cannot Rescue Errors Before the Marker

If `INSERT orders` fails before creating the savepoint, rolling back to a later marker (which was never created) is impossible. Even if an earlier savepoint existed, rolling back to it might discard changes the business considers mandatory. When transaction invariants cannot be preserved, you must **roll back everything**.

### 4.2. Does Not Replace Business Decisions

Only ignore an error in an optional step when business rules permit. For instance, a missing UI tag may be acceptable; however, failing to debit funds, update inventory, or write a required log should normally fail the entire transaction. If a buyer was promised a discounted price via a promo code, you cannot silently ignore a promo-application error and commit at a different price without handling the business requirement.

In code, **never catch every `SQLException` and blindly continue**. Connection errors, transaction failures, deadlocks, or unexpected data errors can make continuing unsafe. Only recover partially after identifying the specific error type, confirming the operation remains viable, and verifying the outcome meets business rules.

### 4.3. Does Not Undo Side Effects Outside the Database

Savepoints affect only data and resources that the DBMS can manage within the transaction. They cannot recall sent emails/SMS messages, written files, HTTP requests sent to partners, directly published events, or money captured in a separate payment service. Systems needing to coordinate such effects typically use a transactional outbox, idempotent processing, sagas, or suitable compensating steps. Do not publish events to a broker before knowing the commit status if the system requires accurate data.

### 4.4. Does Not Reverse All Counters or Auxiliary State

In PostgreSQL, values generated from `SEQUENCE` / `nextval()` are not reclaimed when rolling back to a savepoint. Thus ID gaps can occur even though the corresponding row was undone. Many DBMSs have similar ID-generation mechanisms; never assume IDs must be gapless or reflect exact successful transaction counts.

Locks and resources follow specific rules too: PostgreSQL normally releases locks acquired after a savepoint upon rolling back to it; in other engines such as InnoDB, some locks may remain held. Never design concurrency control on the assumption that `ROLLBACK TO SAVEPOINT` always releases *every* acquired lock.

### 4.5. Does Not Protect Against Commit Failures or Connection Drops

`ROLLBACK TO SAVEPOINT` itself can fail, for example due to a broken connection or an invalid savepoint. Even after successful recovery, `COMMIT` can still fail because of deferred constraint checks, isolation conflicts, or system errors. When the connection drops right when sending `COMMIT`, the application may **not even know for sure** whether the transaction committed. Handling must rely on unique business keys, reconciliation queries, and idempotent retries—never treat savepoints as a guarantee that the transaction will finish.

### 4.6. Does Not Cross Transaction Boundaries or DDL

Once the parent transaction executes `COMMIT` or `ROLLBACK`, savepoints inside it are no longer usable. Certain DDL statements or special operations can trigger an *implicit commit* depending on the DBMS (notably many DDL commands in MySQL). Check your DB's characteristics before expecting rollback to a savepoint to undo schema changes.

## 5. Using Savepoints with JDBC in Java

JDBC provides `java.sql.Savepoint` and methods on `Connection`:

```java
Savepoint point = connection.setSavepoint("before_optional_tag");
connection.rollback(point);           // roll back to marker
connection.releaseSavepoint(point);   // release marker
```

These calls normally require `autoCommit = false` and driver/database savepoint support. You can check via `connection.getMetaData().supportsSavepoints()`. Never use savepoints on a connection in auto-commit-per-statement mode; in that state there is no long-running transaction to return to.

The following example illustrates **a service that owns its transaction**: it takes a `DataSource`, acquires its own connection, and closes the connection when done. The tag and note are optional; if the tag ID does not exist and triggers PostgreSQL foreign-key error `23503`, the service removes *both* optional changes and can still complete the order. Any other errors abort the whole transaction.

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Savepoint;

public final class OrderWriter {
    private final DataSource dataSource;

    public OrderWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void createOrder(long orderId, long customerId,
                            BigDecimal total, Long optionalTagId)
            throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                insertOrder(connection, orderId, customerId, total);

                if (optionalTagId != null) {
                    Savepoint sp = connection.setSavepoint("before_optional_tag");
                    try {
                        insertUiNote(connection, orderId);
                        insertTag(connection, orderId, optionalTagId);
                        connection.releaseSavepoint(sp);
                    } catch (SQLException optionalError) {
                        // PostgreSQL: recover the failed subtransaction before
                        // executing subsequent SQL statements.
                        connection.rollback(sp);
                        connection.releaseSavepoint(sp);
                        if (!"23503".equals(optionalError.getSQLState())) {
                            throw optionalError;
                        }
                        // Tag does not exist: business allows skipping
                        // both tag and note, then continuing order creation.
                    }
                }

                insertCreatedEvent(connection, orderId);
                connection.commit();
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback(); // unrecoverable error
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }

    private static void insertOrder(Connection c, long orderId,
                                    long customerId, BigDecimal total)
            throws SQLException {
        String sql = """
            INSERT INTO orders (order_id, customer_id, total_amount, status)
            VALUES (?, ?, ?, 'NEW')
            """;
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, orderId);
            ps.setLong(2, customerId);
            ps.setBigDecimal(3, total);
            ps.executeUpdate();
        }
    }

    private static void insertUiNote(Connection c, long orderId)
            throws SQLException {
        String sql = """
            INSERT INTO order_ui_notes (order_id, note)
            VALUES (?, 'Optional tag display')
            """;
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, orderId);
            ps.executeUpdate();
        }
    }

    private static void insertTag(Connection c, long orderId, long tagId)
            throws SQLException {
        String sql = "INSERT INTO order_tags (order_id, tag_id) VALUES (?, ?)";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, orderId);
            ps.setLong(2, tagId);
            ps.executeUpdate();
        }
    }

    private static void insertCreatedEvent(Connection c, long orderId)
            throws SQLException {
        String sql = """
            INSERT INTO order_events (order_id, event_type)
            VALUES (?, 'CREATED')
            """;
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, orderId);
            ps.executeUpdate();
        }
    }
}
```

Key details to examine carefully:

1. `setAutoCommit(false)` makes the statements execute in one transaction. The service acquires and closes the connection itself, so it is authorized to decide `commit` or `rollback`. If receiving a connection/transaction managed by a caller, **never commit or alter auto-commit yourself**: obey that layer's transaction ownership.
2. The savepoint is created **after** the mandatory order record and **before** the two optional write statements. If `insertTag` fails, `rollback(sp)` also undoes `insertUiNote`.
3. Foreign-key error `23503` is ignored per business rules **only within this optional step**. If additional foreign-key constraints are added inside the optional block, identify the error specifically enough to avoid accidentally ignoring a wrong-object failure. For unexpected errors, the service rethrows to trigger full rollback.
4. If `rollback(sp)` or `releaseSavepoint(sp)` fails, the exception propagates to the outer `catch`, where the service attempts a full rollback. Connection error handling may require separate classification at the orchestration layer alongside a retry/idempotency strategy.
5. `PreparedStatement` binds data parameters and closes resources with `try-with-resources`. Even if `releaseSavepoint` succeeds, only `connection.commit()` confirms the transaction.

This is a purposeful JDBC example demonstrating savepoints on PostgreSQL. In real production systems, check `SQLException.getSQLState()` accurately for your DB/driver, track ignored errors, and choose appropriate customer notifications. If the error is merely an invalid tag ID, validating or checking existence before writing is also worth considering; savepoints remain helpful when multiple optional changes have already executed and must be undone as a group.

## 6. Savepoints Across Frameworks and DBMSs

| Environment | Common Usage / Limitations |
| --- | --- |
| PostgreSQL | Supports `SAVEPOINT`, `ROLLBACK TO SAVEPOINT`, `RELEASE SAVEPOINT`. After many SQL error types inside a transaction, rolling back to a valid savepoint or rolling back entirely is required before continuing. Side effects like `nextval()` are not rolled back. |
| MySQL with InnoDB | Supports savepoints inside transactions; watch out for statements causing implicit commits, and note lock release after rolling back to a savepoint is not identical to PostgreSQL. |
| SQLite | Supports `SAVEPOINT`, `ROLLBACK TO`, and `RELEASE`; can be used as a nested-transaction stack. Releasing an inner savepoint does not necessarily commit durably for the entire outer transaction. |
| JDBC | Uses `Connection.setSavepoint()`, `rollback(Savepoint)`, and `releaseSavepoint()` if driver supports them; requires managing `autoCommit` and connection lifecycle. |
| Spring | `Propagation.NESTED` can use JDBC savepoints on the same physical transaction **if** the transaction manager and resource support them; `REQUIRES_NEW` typically creates an independent physical transaction. Do not assume every JPA configuration supports `NESTED`. |

A framework note: an error occurring inside a Spring-managed transaction may already mark the transaction `rollback-only`; creating or rolling back to a savepoint at a low layer does not automatically clear all rollback decisions of the transaction manager. Therefore, place error-handling boundaries in the same layer that owns the transaction, configure propagation appropriately, and test real exception scenarios.

## 7. When to Use and When to Avoid

**Reasonable situations:** an optional supplementary step spanning multiple SQL statements, per-item handling in a batch where individual failures can be skipped by clear rules, or a block expected to hit recoverable constraint errors while preserving business invariants.

**Situations needing other solutions:** writing across multiple databases, calling payment gateways, publishing events to other services, business rules requiring full rollback when any step fails, or needing to independently commit part of the data before the main transaction finishes.

Savepoints carry transaction state management overhead. Creating tens of thousands of simultaneous savepoints inside one long transaction can consume significant resources and complicate error/lock management. Prefer transactions of reasonable duration; release markers when no longer needed; use batching, upserts, or batch retries where appropriate. For simple duplicate-key handling, statements such as PostgreSQL `INSERT ... ON CONFLICT DO NOTHING` are often clearer and less complex than intentionally triggering an error and rolling back to a savepoint.

## 8. Practice and Review Questions

**Exercise 1 — state tracking.** A transaction runs sequentially:

```sql
BEGIN;
INSERT INTO orders (order_id, customer_id, total_amount, status)
VALUES (2001, 9, 120000, 'NEW');

SAVEPOINT s1;
INSERT INTO order_events (order_id, event_type)
VALUES (2001, 'CREATED');

SAVEPOINT s2;
INSERT INTO order_ui_notes (order_id, note)
VALUES (2001, 'Sample note');

ROLLBACK TO SAVEPOINT s2;
ROLLBACK TO SAVEPOINT s1;
COMMIT;
```

Predict which rows remain in the three tables `orders`, `order_events`, and `order_ui_notes`. Then run it on a test database and compare. **Answer:** only the `orders(2001, ...)` row remains; the event was rolled back at `s1`, and the note was rolled back at `s2`.

**Exercise 2 — error handling.** If `insertCreatedEvent` in the Java example encounters a connection error, should an optional savepoint be used to ignore the error and commit the order anyway? **No:** that is a mandatory step, and the error may also render the connection unusable. Perform a full rollback when feasible, propagate the error to the caller, and handle indeterminate commit outcomes per application design.

**Exercise 3 — distinguishing mechanisms.** In Spring, explain why `NESTED` (when actually backed by a savepoint on the same transaction) and `REQUIRES_NEW` yield different results if the parent transaction ultimately rolls back. **Hint:** a savepoint only allows undoing portions of the parent transaction; an independent transaction can commit separately, while introducing consistency risks between the two transactions.

### Checklist Before Using Savepoints in a Java Service

- Have you identified which changes are **mandatory** and which group of changes may be independently discarded by business rules?
- Does the code own the transaction/connection? Does the driver support savepoints, and is `autoCommit` configured properly?
- After an SQL error, do you roll back to the savepoint **before** continuing? Is failure of rolling back to the savepoint itself handled?
- Are only expected, specifically identified errors ignored? Does the parent transaction still preserve all data invariants?
- Are there external side effects, ID allocations, DDL, locks, or commit-time constraint checks that make "recovery" incomplete?
- Have you tested success, optional failure, mandatory failure, and commit failure with test data?

The core point of savepoints is **narrowing the undo scope inside an open transaction**. The final outcome still depends on the parent transaction, DBMS characteristics, and business decisions about which errors are recoverable.
