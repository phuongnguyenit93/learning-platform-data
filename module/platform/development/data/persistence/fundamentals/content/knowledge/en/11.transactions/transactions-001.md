# What a Transaction Is and Units of Work That Must Succeed Together

When an application stores persistent data, a single user action often produces multiple related changes. Transferring money requires decreasing the source account balance **and** increasing the destination account balance. Placing an order may require creating the order, recording the order line items, and reserving inventory quantity. If the system completes only part of these changes, data is still persisted to the database, yet the business state is already broken.

A **transaction** is a unit of work that the database management system processes under the rule that the changes belonging to the transaction are **accepted together** (`COMMIT`) or **discarded together** (`ROLLBACK`). This lesson focuses on how to identify that unit of work and place transaction boundaries in a Java application.

## 1. Why Are Transactions Needed?

Suppose An transfers 200,000 VND from account A to account B. Two write operations are simplified as follows:

```sql
UPDATE accounts SET balance = balance - 200000 WHERE id = 1;
UPDATE accounts SET balance = balance + 200000 WHERE id = 2;
```

If the first statement succeeds but the application loses its connection before the second statement runs, money has been deducted from A without being credited to B. Each individual `UPDATE` executing successfully is not enough to guarantee that the **money transfer** action succeeds.

Putting both statements into one transaction creates a shared boundary:

```sql
BEGIN;

UPDATE accounts SET balance = balance - 200000 WHERE id = 1;
UPDATE accounts SET balance = balance + 200000 WHERE id = 2;

COMMIT;
```

If an error is detected **before committing**, the application must request `ROLLBACK` instead of `COMMIT`. The database management system will discard the uncommitted changes in that transaction. The syntax for starting a transaction and the default behavior may vary across database management systems; the example above uses SQL for illustration.

| Case | When executing each statement independently | When placing both statements in one transaction |
| --- | --- | --- |
| Both steps succeed | Two changes are written | `COMMIT`, two changes are written |
| Second step fails before commit | First step may already be written | `ROLLBACK`, both changes are discarded |
| Business rule is not met (e.g., insufficient funds) | Easy to persist partial results | Application aborts the entire transaction |

Note: merely adding `BEGIN` and `COMMIT` is not enough to execute business logic correctly. The application still needs to validate input data, check the result of each write statement, and handle concurrent access scenarios.

## 2. A Transaction Boundary Is the Boundary of a Business Invariant

An **invariant** is a condition that must hold true on an accepted data state. For example: an internal transfer transaction must not create or lose money; a balance must not become negative if the system forbids overdrafts; an order must not be in the confirmed state without all required data.

Ask: **"Which changes must coexist for a business outcome to be considered valid?"** Group those changes into one transaction if they lie within the scope where the same database can guarantee atomicity.

| Business operation | Changes that usually must succeed together | Work that should usually be placed outside the data transaction |
| --- | --- | --- |
| Transferring money between two accounts in the same database | Debit, credit, creating a transfer record | Sending notification email |
| Creating an order | Creating the order, adding line items, reserving/deducting stock as designed | Calling a shipping service to create a shipping label |
| User registration | Saving the account, saving authentication details and initial roles | Sending verification email |
| Changing invoice status | Updating the status and recording change history needed for reconciliation | Pushing notifications to an external service |

One HTTP operation, one Java method, or one SQL statement does **not automatically** correspond to one transaction. One HTTP request may require multiple transactions at different stages; conversely, multiple SQL statements in one method may belong to the same transaction. The boundary is determined by the consistency that must be protected and the transactional capabilities of the storage system.

### Viewing a Transaction by Lifecycle

```mermaid
flowchart TD
    A[Receive request and validate input] --> B[Begin transaction]
    B --> C[Read or update related data]
    C --> D{All business conditions met?}
    D -- Yes --> E[COMMIT]
    D -- No or error --> F[ROLLBACK]
    E --> G[Return success result]
    F --> H[Return error or handle controlled retry]
```

Validation steps that do not require data access (for example, the amount must be greater than 0) can be performed before starting the transaction, helping reduce how long connections and locks are held.

## 3. The Four ACID Properties: What Does a Transaction Guarantee?

| Property | Meaning for the application | Key takeaways |
| --- | --- | --- |
| **Atomicity** | Changes in a transaction are committed together or rolled back together | Does not guarantee that an external API will also roll back |
| **Consistency** | A transaction moves data from one valid state to another valid state when rules and constraints are properly enforced | The database does not automatically know all of the application's business rules |
| **Isolation** | Concurrent transactions are observed according to the rules of the active isolation level | Different isolation levels allow different read/write phenomena; do not assume all processing is serial |
| **Durability** | Committed data is protected by the storage system according to its durability mechanisms and configuration | Requires understanding storage configuration, replication, and recovery plans on failure |

In particular, **atomicity is not synonymous with safe concurrency in every case**. Two requests that both read `stock = 1`, both decide to sell one product, and then write data back can still produce errors if the application checks and updates improperly. The lesson on isolation and concurrency control will go deeper into phenomena such as lost update, deadlock, and isolation levels.

## 4. Identifying the Transaction Before Writing Code

You can analyze a use case in the following sequence:

1. **State the valid final outcome.** For example: transferring 200,000 VND must decrease A by exactly 200,000, increase B by exactly 200,000, and record a transfer trace.
2. **List the records to be modified.** Identify tables, objects, constraints, and interdependent write steps.
3. **Distinguish the atomic part from external side effects.** Tables in the same database can participate in one internal transaction; email, HTTP, and message brokers require separate coordination mechanisms.
4. **Identify the point of accepting the outcome.** Only reply "transfer completed" after `COMMIT` is confirmed successful; if the commit outcome is unknown, a lookup and reconciliation mechanism is needed.
5. **Evaluate concurrency and failures.** Consider conditional updates, database constraints, safe retries, and how to handle failure of a step.

Too many operations in a single transaction keep connections and locks held for a long time; too few operations allow business invariants to be broken between commits. A good boundary typically encompasses **one consistent business state transition** and finishes as quickly as possible.

### Example: Creating an Order

A simple design can use a transaction to:

1. Write `orders` with status `CONFIRMED`.
2. Write all `order_items`.
3. Deduct inventory with a conditional update, ensuring sufficient quantity remains.

If step 3 does not succeed, all three steps must roll back. If the store only reserves inventory before payment, the transaction can end in the `RESERVED` state; the payment process afterward is a separate business stage. What needs protection is the **invariant at each committed state**, not holding a database transaction open for the entire time the user enters card details.

## 5. Implementing a Transaction in Java with JDBC

JDBC typically enables `autoCommit` by default: each SQL statement is committed upon completion according to JDBC/driver mechanics. To make multiple statements form one transaction, the application disables `autoCommit` on **a single `Connection`**, executes the steps on that same connection, and then calls `commit()` or `rollback()`.

The following example assumes an `accounts(id, balance)` table where `balance` uses an exact decimal type such as `DECIMAL(19, 2)` and both accounts reside in the same transaction-capable database. This example focuses on the money transfer boundary; in a real financial system, a ledger, unique transaction IDs, and reconciliation capabilities are also needed.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class TransferService {
    private final DataSource dataSource;

    public TransferService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void transfer(long fromId, long toId, BigDecimal amount)
            throws SQLException {
        Objects.requireNonNull(amount, "amount");
        if (fromId == toId || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                // The condition balance >= amount prevents debiting beyond the balance.
                try (PreparedStatement debit = connection.prepareStatement(
                        "UPDATE accounts " +
                        "SET balance = balance - ? " +
                        "WHERE id = ? AND balance >= ?")) {
                    debit.setBigDecimal(1, amount);
                    debit.setLong(2, fromId);
                    debit.setBigDecimal(3, amount);
                    if (debit.executeUpdate() != 1) {
                        throw new IllegalStateException(
                                "Source account does not exist or has insufficient balance");
                    }
                }

                try (PreparedStatement credit = connection.prepareStatement(
                        "UPDATE accounts SET balance = balance + ? WHERE id = ?")) {
                    credit.setBigDecimal(1, amount);
                    credit.setLong(2, toId);
                    if (credit.executeUpdate() != 1) {
                        throw new IllegalStateException(
                                "Destination account does not exist");
                    }
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

Key points in the code snippet:

- **One connection, one transaction:** both `UPDATE` statements must use the same `connection`. Creating two independent connections does not typically provide the expected atomicity.
- **Use `PreparedStatement`:** pass amounts and IDs via parameters; avoid concatenating input into SQL and SQL injection risks.
- **Check affected row count:** `executeUpdate() == 0` may mean the account does not exist or does not meet the condition. This is a business error and requires rollback.
- **Conditional balance update:** `WHERE balance >= ?` checks and deducts the balance in one SQL statement, which is safer than reading the balance into Java and overwriting with a new value without concurrency control.
- **Commit only after the final step:** throwing an exception before `commit()` enters the rollback branch. In the example, any rollback error is attached to the original exception to aid diagnostics.
- **Release resources:** `try-with-resources` closes statements and the connection. With a connection pool, appropriate configuration and driver support are needed so that the connection state is properly reset upon reuse.

In a real database, constraints such as primary keys, foreign keys, `CHECK (balance >= 0)` where appropriate, and decimal scale control should be added. Conditions in SQL and constraints in the database reinforce each other: the application expresses business logic, and the database provides a data guardrail under concurrent access.

### When Using Spring `@Transactional`

In a Spring application with an appropriate transaction manager, the boundary is usually expressed on the service method:

```java
@Service
public class TransferApplicationService {
    private final AccountRepository accounts;

    public TransferApplicationService(AccountRepository accounts) {
        this.accounts = accounts;
    }

    @Transactional
    public void transfer(long fromId, long toId, BigDecimal amount) {
        int debitCount = accounts.debitIfEnough(fromId, amount);
        if (debitCount != 1) {
            throw new IllegalStateException("Insufficient balance");
        }

        int creditCount = accounts.credit(toId, amount);
        if (creditCount != 1) {
            throw new IllegalStateException("Destination account not found");
        }
    }
}
```

This is **illustrative code**, assuming the repository methods execute conditional update statements similar to the JDBC example and participate in the same transaction manager. Spring typically rolls back by default for `RuntimeException` and `Error`; checked exceptions may require configuring `rollbackFor`. When using proxy-based transactions, a call from one method to another `@Transactional` method in the **same object** typically bypasses the proxy and does not open a new boundary. Always verify the framework's actual transaction mechanism and do not treat the annotation as an automatic guarantee for every resource.

## 6. What Transactions Do Not Solve Automatically

### Concurrency Conflicts

An unsafe example when two buyers purchase the last item simultaneously:

```text
Transaction A: SELECT stock -> 1
Transaction B: SELECT stock -> 1
A: computes new stock = 0
B: computes new stock = 0
A/B: both confirm the order
```

Depending on the isolation level and update method, the outcome may violate business constraints or overwrite changes. A common approach is a **conditional update** followed by checking the updated row count:

```sql
UPDATE products
SET stock = stock - :quantity
WHERE id = :product_id AND stock >= :quantity;
```

Only proceed to record the order when exactly one row is updated. Alternatively, you can use row locking (`SELECT ... FOR UPDATE` in supporting DBMSs), optimistic locking via a version column, or an appropriate isolation level. Each option has its own cost and behavior; deadlocks, timeouts, and retries must also be considered.

### Operations Outside the Database

Suppose an application both saves an order and calls a shipping API:

```text
BEGIN DB TRANSACTION
  INSERT orders ...
  POST /shipping/create-label   <-- external system
ROLLBACK DB TRANSACTION
```

`ROLLBACK` cannot delete the shipping label already created in the shipping system. Likewise, an email already sent or a message already published to another service does not disappear just because the database rolls back.

Common design options:

- **Transactional outbox:** the same transaction writes the business change and an event record into an outbox table. Another process publishes the event to the broker after commit; the consumer must handle duplicates safely.
- **Saga / compensating actions:** when multiple systems must change state, split the flow into local transactions and design compensating operations for completed steps if a later step fails.
- **Intermediate states:** write `PENDING`, `RESERVED`, or `PROCESSING`, and then finalize based on the actual response from the external service.

Do not hold a database transaction open while waiting for HTTP calls, payment processing, or user confirmation. Prolonged waiting increases lock retention, connection consumption, and timeout likelihood.

### Failures Happening Right at Commit Time

If the connection drops while the application sends `COMMIT`, the application may **not know** whether the database has committed or not. Therefore, receiving an exception does not always mean the transaction was not persisted. Retrying the entire request without a deduplication mechanism can create two money transfers or two orders.

For critical business operations, store a **unique request ID (idempotency key)** with a unique constraint, and provide a way to look up processed results. When the commit state is unknown, reconcile using the request ID before retrying. Timeouts, deadlocks, and connection errors must also be classified to decide whether retrying is safe.

## 7. Common Mistakes When Placing Transaction Boundaries

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Each repository opens and commits its own connection | One step commits, a later step fails; data is only partially completed | Place the transaction boundary at the service orchestrating the use case, sharing a transaction context |
| Calling `commit()` after every SQL statement even when statements depend on each other | Loses the ability to roll back as a single unit | Commit only when all invariants are satisfied |
| Catching exceptions and returning success | The transaction may commit in an invalid state | Propagate the error to the transaction management layer or explicitly mark for rollback |
| Holding a transaction while calling network services or doing long processing | Locks persist too long, increasing contention and exhausting connections | Separate external side effects from the DB, use an outbox or intermediate states |
| Assuming having a transaction prevents overselling stock | Multiple transactions can still contend over the same data | Combine constraints, conditional updates, and a concurrency strategy |
| Retrying the entire task after any error | Risk of duplicate processing when the commit result is unknown | Use an idempotency key, classify errors, look up, and reconcile |

## 8. Testing Transaction Boundaries

A good test should observe the **persisted state after the transaction ends**, not just check whether the method throws an exception.

| Scenario | Outcome to verify |
| --- | --- |
| Valid transfer | Both balances change accurately; total amount is conserved |
| Insufficient source balance | No balance changes |
| Destination account does not exist | Previous debit is rolled back |
| Error during the second write step | No partial changes remain from the transaction |
| Two requests concurrently deducting from a small balance/stock | No constraint violations; only eligible requests succeed |
| Resending with the same request ID | No duplicate transfer or order is created |

For JDBC or ORM transactions, run integration tests against a database whose transactional behavior closely matches production. A plain mock repository cannot prove rollback, locking, or isolation levels. When a framework wraps tests in a transaction and rolls back at the end of the test, be aware that doing so can hide the application's actual commit behavior.

## 9. Self-Check with a Design Scenario

A bookstore application has the following steps: create an order, deduct inventory, call the payment API, and send an email. Determine what should belong in the same database transaction and what needs separate coordination.

A reasonable approach is to write the order in the `PENDING` state together with its order line items and inventory reservation in **one short transaction**. After commit, the system processes payment in a separate workflow, then uses another transaction to change the status to `PAID` or release the reservation on failure. The email is sent after the appropriate status has been persisted, possibly through an outbox to avoid missed notifications. A unique request ID and a compensation/reconciliation strategy are also needed when payment responses are ambiguous. Details such as when physical stock is actually deducted and reservation expiration depend on business policy.

**Key takeaway:** a transaction is a tool to keep related data changes as an atomic unit. Start from business invariants, identify the records that must commit together, place the boundary at the Java business orchestration layer, and finish transactions quickly. Then add appropriate mechanisms for concurrent access, connection failures, and effects extending beyond a single database.
