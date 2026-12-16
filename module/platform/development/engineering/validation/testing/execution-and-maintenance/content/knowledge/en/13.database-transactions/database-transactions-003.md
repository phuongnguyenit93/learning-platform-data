# Rollback, Commit, and Cases Not Covered by Rollback

Transactions group multiple data operations into a single processing unit that can be committed or rolled back. When commit succeeds, changes belonging to the transaction are confirmed according to the database management system's durability policy. When rolled back, uncommitted changes within the transaction are discarded. This mechanism is fundamental for protecting consistency when a business workflow involves multiple write statements.

However, rollback is not an undo button for everything the application has done. It only affects changes within the transaction managed by the same transaction manager or participating transactional resources. Sent emails, messages published to a broker, files written to object storage, external API calls, or operations on another database usually do not vanish automatically when the primary database rolls back.

In test operations, it is essential to identify transaction boundaries, commit points, rollback paths, and side effects outside that scope. A test that only checks whether database data rolled back can miss a dispatched message or a submitted payment. Understanding the exact scope helps design reproducible tests, prevent leftover data, and catch coordination bugs between the database and external systems.

## Learning Outcomes

After this lesson, learners will be able to:

- Explain the meaning and appropriate usage of commit, rollback, and autocommit.
- Identify which changes fall within the scope of a single transaction.
- Use savepoints to partially undo operations inside a transaction.
- Recognize cases not covered by rollback, such as emails, queues, files, APIs, and independent resources.
- Understand the difference between single-database rollback and multi-resource distributed transactions.
- Analyze commit-time failures, including indeterminate outcomes where commit completion is unknown.
- Design tests that verify commit paths, rollback paths, and non-database side effects.
- Apply outbox, idempotency, and compensation when coordinating across multiple systems.

## 1. Transactions and Data Boundaries

A transaction is a sequence of operations processed by a database as a single unit. Its guarantees are commonly described by the four ACID properties:

- **Atomicity:** changes in a transaction are either accepted as a unit or discarded by the transaction mechanism.
- **Consistency:** a transaction transitions data from one valid state to another while respecting enforced constraints.
- **Isolation:** concurrent transactions are isolated according to the configured isolation level.
- **Durability:** once commit is confirmed successful, data is persisted according to the DBMS durability guarantees and configuration.

ACID describes a transaction on a single transaction-capable data resource. It does not automatically expand into a transaction spanning every service the application invokes.

For example, an order placement operation might:

1. Deduct inventory quantity in the database.
2. Create an order record.
3. Insert a payment record.
4. Send a confirmation email.
5. Publish a message for warehouse fulfillment.

If the first three operations target the same database and transaction, they can commit or roll back together. Emails and messages belong to that transaction only if sent through a mechanism that truly participates in the transaction; typically, SMTP servers and message brokers do not automatically enlist in database transactions. Thus, a database rollback does not retract an email or message already accepted by an external system.

### 1.1. Where Does a Transaction Start and End?

Transaction boundaries are defined by how the application, driver, framework, and database manage connections. With JDBC, manual transactions typically begin by disabling autocommit and executing statements on the connection. With frameworks like Spring, a transaction may begin at a proxy or transaction manager when invoking a `@Transactional` method.

A transaction can span multiple SQL statements on the same connection. If an operation opens another connection or runs on another thread, it normally does not automatically join the current transaction. Inspect transaction propagation settings, connection management, and how the framework propagates context.

Never conclude from a single annotation or function name alone that all operations share the same transaction. Verify:

- Which database connection is being used?
- Which transaction manager manages that connection?
- Do operations execute on the same thread or supported context?
- Does propagation like REQUIRES_NEW create a separate transaction?
- Are any other resources enlisted into the transaction?

## 2. Commit: Confirming Changes

Commit ends a transaction by accepting its changes. Once committed successfully, changes are persisted per the DBMS durability guarantees and become visible to other transactions according to the isolation level.

SQL example:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 500000
WHERE account_id = 'A-100';

UPDATE accounts
SET balance = balance + 500000
WHERE account_id = 'A-200';

COMMIT;
~~~

Both balance updates reside in the same transaction. If commit succeeds, both changes are confirmed. The application must still verify affected row counts and business conditions such as account existence, non-negative balance, or transaction limits.

### 2.1. Commit Does Not Replace Validation

Transactions protect atomicity and database constraints, but do not automatically ensure business correctness. For instance, a money transfer can commit successfully even if the application miscalculated the amount when proper validation or constraints are missing.

Verify:

- Input conditions before writing.
- Number of rows updated or records created.
- Database constraints and foreign keys.
- Business outcomes before committing.
- Which side effects must only be emitted after a successful commit.

### 2.2. When Does Data Become Durable?

Once the database confirms commit, the transaction is considered complete under the DBMS durability policy. However, specific guarantees depend on logging configuration, replication, storage, and synchronization modes. Applications should not assume a success response from an intermediate layer means every replica or downstream system is updated immediately.

Other transactions may not see changes right away if they hold snapshots or operate under appropriate isolation levels. This is not necessarily a commit bug; it may be intentional isolation behavior.

## 3. Rollback: Discarding Uncommitted Changes

Rollback ends a transaction by discarding uncommitted changes belonging to it. It is commonly used when validation fails, an SQL statement errors, or a business step cannot complete.

Example:

~~~sql
BEGIN;

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 'P-20';

INSERT INTO orders(order_id, product_id, quantity)
VALUES ('O-300', 'P-20', 1);

-- A business condition is not met.
ROLLBACK;
~~~

After rollback, the inventory update and order record in this transaction are discarded, provided the operations genuinely shared the same transaction and the storage engine supports transactions.

### 3.1. Rollback on Errors

A transaction may need to roll back when:

- A required record is not found.
- A database constraint or validation rule is violated.
- Balance or inventory does not meet requirements.
- A write operation fails.
- The application detects that a business condition is no longer valid.
- A deadlock or serialization error forces the database to abort the transaction.

Not all exceptions trigger automatic rollback in every framework. For example, Spring's rollback policy depends on exception type and configured rollback rules. Verify the behavior of your transaction manager, especially when exceptions are caught and handled inside a method.

### 3.2. Rollback Does Not Erase All Traces

Rollback cancels transactional changes, but it does not mean the database or system returns byte-for-byte to its prior state. Certain counters, sequences, or internal resources may not revert. Audit logs outside the transaction, application logs, and observability traces also remain.

For instance, in PostgreSQL, values fetched from a sequence via `nextval` are not returned when a transaction rolls back. Therefore, gaps in auto-incrementing IDs do not prove that records were committed or deleted.

## 4. Autocommit and Explicit Transactions

Many database drivers or sessions enable autocommit by default. When autocommit is enabled, each successful SQL statement typically commits as its own transaction unless the statement or execution environment defines special rules.

For example, if two statements run separately under autocommit:

~~~sql
UPDATE accounts
SET balance = balance - 500000
WHERE account_id = 'A-100';

UPDATE accounts
SET balance = balance + 500000
WHERE account_id = 'A-200';
~~~

If the first statement commits successfully and the second fails, a subsequent rollback cannot undo the first statement because its transaction already ended. To make both updates atomic, place them inside an explicit transaction or equivalent mechanism.

### 4.1. Manual JDBC Transactions

Java example with JDBC:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        debit(connection, "A-100", 500_000);
        credit(connection, "A-200", 500_000);

        connection.commit();
    } catch (Exception error) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }
}
~~~

This is a conceptual example; production code must handle `SQLException`, connection states, and appropriate exception types. The key point is that both operations use the same connection with autocommit disabled. Fetching a separate connection for the credit operation places it outside this transaction.

### 4.2. Restoring Autocommit

For manually managed connections, ensure autocommit state is properly handled before returning the connection to a pool. Many connection pools attempt to reset connection state upon recycling, yet applications should still honor the pool and transaction manager contract. Leaving a connection in an unfinished transaction can affect subsequent requests or tests.

With framework-managed transactions, avoid calling `setAutoCommit`, `commit`, or `rollback` directly on a connection owned by the framework. Let the transaction manager control the lifecycle.

## 5. Savepoints and Partial Rollback

A savepoint marks a position inside a transaction. Rolling back to a savepoint cancels changes made after that marker while keeping earlier changes within the transaction.

~~~sql
BEGIN;

INSERT INTO orders(order_id, status)
VALUES ('O-400', 'pending');

SAVEPOINT before_optional_discount;

UPDATE orders
SET discount_code = 'SPRING'
WHERE order_id = 'O-400';

-- Invalid discount code: revert to savepoint.
ROLLBACK TO SAVEPOINT before_optional_discount;

UPDATE orders
SET status = 'confirmed'
WHERE order_id = 'O-400';

COMMIT;
~~~

In this example, the discount update is undone, while the order insert and status update can still be committed. A savepoint is not an independent transaction; if the entire transaction rolls back later, changes before the savepoint are discarded as well.

### 5.1. When to Use Savepoints?

Savepoints are useful when:

- An optional step may fail while the main workflow continues.
- You need to attempt an operation and revert only the trial portion.
- A batch wants to process groups of records inside a larger transaction.
- You need to restore state prior to an operation that might violate a constraint.

Do not use savepoints to mask errors in mandatory steps. If the workflow is invalid when that step fails, roll back the entire transaction.

### 5.2. Savepoints and Nested Transactions

Some frameworks provide the concept of nested transactions. Depending on the framework and transaction manager, a nested transaction may be implemented via savepoints on the same transaction rather than creating an independent database transaction. Therefore, rolling back a nested scope may revert to a savepoint, whereas committing a nested scope typically only releases the savepoint; the outermost transaction still decides the final commit.

Inspect how your framework implements nested transactions. Do not assume all databases and transaction managers support the same semantics.

## 6. Cases Not Covered by Rollback

Rollback only discards changes belonging to the transaction being rolled back. The following actions usually lie outside that scope:

| Action | Why Database Rollback Does Not Undo It | Common Management Approach |
|---|---|---|
| Sending email or SMS | Provider accepted the send request independently of the DB transaction | Send after commit, outbox, or idempotent notification service |
| Publishing messages to a broker | Broker has its own transaction and storage | Transactional outbox, publisher confirms, consumer idempotency |
| Calling payment/partner APIs | External system already processed the request independently | Idempotency keys, status queries, and compensation |
| Writing files or object storage | Filesystem/object store does not automatically join DB transactions | Stage then promote, cleanup, or compensating workflow |
| Writing to another database | Second connection/database has its own transaction | Distributed transactions if supported, or Saga/outbox |
| Triggering async background services | Work may continue after the current transaction ends | Persist commands in an outbox and process by state |
| Writing logs to an external system | Logs are typically shipped outside the business transaction | Distinguish diagnostic logs from audit records needing consistency |

### 6.1. Email and Notifications

Suppose an application sends an order confirmation email before committing the order. The email can be delivered successfully, and then the database transaction rolls back due to a constraint. The customer receives a notification for a non-existent order.

Sending emails after commit reduces this risk, yet a gap remains: the database may commit successfully and the process may crash before sending the email. Thus, for critical notifications, consider the outbox pattern instead of merely calling a send function in a post-commit callback.

### 6.2. Message Queues

Publishing a message before commit can cause consumers to receive messages about records that are uncommitted or eventually rolled back. Publishing after commit avoids that scenario, yet the process can crash between commit and publish.

A transactional outbox bridges this gap by writing both the business record and an outbox event in the same database transaction. A separate publisher reads the outbox and dispatches messages after the transaction commits. If the transaction rolls back, neither the business record nor the outbox event exists.

Publishers may send duplicates if uncertain whether the broker acknowledged a message before a connection drop. Consumers need idempotency or deduplication by event ID.

### 6.3. Payment APIs and Partner Systems

If an application calls a payment API successfully and then the database rolls back, the database transaction cannot automatically refund the charge. Calling a void or refund API may be needed to compensate. However, compensation itself can fail or remain pending, requiring workflow state persistence and controlled retries.

For APIs supporting idempotency keys, reuse the same key across retries for the same business intent. On timeout, do not immediately send a new request with a different key, because the first request may have already succeeded.

### 6.4. Files and Object Storage

Writing files or uploading objects does not automatically participate in SQL transactions. If an upload succeeds and the database rolls back, orphaned objects may remain. If the database commits first and the upload fails, records may point to non-existent objects.

One pattern is uploading to a staging area with a unique ID, committing metadata with a pending status, and having a worker promote the object and update its status. A cleanup job can delete expired staged objects. Specific designs must ensure retryability and avoid deleting active objects.

## 7. Transactions Across Multiple Databases or Resources

A standard database transaction manages only the resource scope controlled by its transaction manager. If an application updates two independent databases, rolling back the first does not automatically roll back the second.

### 7.1. Multiple Independent Connections

Example:

1. Write an order to the sales database and commit.
2. Write an inventory record to the warehouse database.
3. The inventory write fails.

Because the sales database already committed, a warehouse rollback cannot remove the change in the sales database. The application must redesign transaction boundaries or execute compensating actions.

### 7.2. Distributed Transactions and Two-Phase Commit

Some systems support distributed transactions using a transaction coordinator and resource managers participating in protocols such as two-phase commit (2PC). The coordinator asks participants to prepare, then decides to commit or roll back per protocol rules.

2PC requires all resources to support it and be properly configured for enlistment. It does not happen automatically just because an application accesses two databases in the same method. 2PC also carries operational overhead, resource locking risks, and coordinator failure handling requirements.

Never claim global rollback when using two independent JDBC connections. Verify the actual transaction manager, drivers, databases, and configuration before relying on distributed transactions.

### 7.3. Sagas and Compensation

In distributed systems, a Saga splits a workflow into multiple locally committed steps. If a downstream step fails, the system runs compensating actions to return the business state to an acceptable condition.

Order placement example:

1. Create order in pending status.
2. Reserve inventory.
3. Capture payment.
4. Confirm order.

If payment capture fails, the system can release inventory and mark the order `payment_failed`. If payment succeeded but confirmation fails, the system can issue a refund or move the transaction to a manual-handling state.

Compensation is not a physical rollback. It is a new business action that can experience latency, failures, or require retries. Therefore, persist step states, idempotency keys, and execution evidence.

## 8. Exceptions Within Database Scope

Even within a single DBMS, not all operations share identical rollback behavior. Understand the characteristics of your DBMS, storage engine, and statement types.

### 8.1. DDL and Implicit Commit

Some database systems support rollback for many DDL operations, while others—or specific DDL statements—trigger an implicit commit or cannot run inside a transaction. Examples:

- PostgreSQL supports transactions for many common DDL statements, though certain commands cannot run inside a transaction block.
- MySQL causes implicit commits on many DDL statements; exact behavior depends on the statement and version.
- Oracle performs implicit commits before and after many DDL statements.

Therefore, do not assume `CREATE`, `ALTER`, or `DROP` statements always roll back like `UPDATE` or `INSERT`. Consult the documentation for the exact DBMS and version used in your pipeline.

### 8.2. Non-Transactional Storage Engines

In MySQL, for example, tables using a non-transactional storage engine like MyISAM lack InnoDB's rollback semantics. A transaction may touch multiple tables, yet rollback cannot revert changes on non-transactional tables.

Tests should verify table engines and configurations. Do not merely check that autocommit is off and conclude every change can roll back.

### 8.3. Sequences and Counters

Some ID generators are not transactional in the way users expect. In PostgreSQL, `nextval` consumes a sequence value and does not return it when a transaction rolls back. Hence, gaps in IDs are normal.

Do not write tests requiring consecutive, gap-free IDs after rollback unless the system explicitly implements a mechanism guaranteeing that. Verify uniqueness and data relationships instead of relying on gap-free sequences.

### 8.4. Triggers and Auxiliary Operations

Triggers writing to other tables in the same database and transaction usually roll back alongside the triggering transaction. However, if a trigger invokes external functionality, writes to another system, or uses an autonomous transaction mechanism, those effects can fall outside the current rollback.

Review trigger implementations, stored procedures, and database extensions. Do not infer rollback scope solely from the SQL sent by the application.

## 9. Errors During Commit and Indeterminate Outcomes

A difficult failure mode occurs when the client loses connection while sending `COMMIT`. The application receives a timeout or connection error and does not know whether the database committed. The database may have committed with the response lost in transit, or the commit may not have completed.

Do not blindly retry with a fresh request. If the first request committed, retrying can create duplicate transactions or double-charge a customer.

A safer strategy:

1. Assign a stable idempotency key or business request ID to the business intent.
2. Store request status and a unique key in the database.
3. When connection drops during commit, query the status using that key.
4. If the transaction completed, return the stored result.
5. If no result exists, retry only according to designed rules.
6. If state remains indeterminate, route to reconciliation or a resolution queue.

Errors like constraint violations or serialization failures indicate the transaction could not commit and generally require rollback/retry per policy. Deadlocks can also cause the database to abort a chosen victim transaction. Distinguish deterministic non-commit errors from indeterminate outcomes caused by connection loss at a critical moment.

## 10. Transaction Propagation and Independent Transactions

In frameworks like Spring, propagation determines whether a method joins the active transaction or starts another. This directly affects rollback scope.

Common modes:

- **REQUIRED:** joins the active transaction if one exists; otherwise creates a new transaction.
- **REQUIRES_NEW:** suspends the active transaction and creates a new independent transaction.
- **NESTED:** if supported by the transaction manager, may create a savepoint within the active transaction.
- **SUPPORTS:** joins a transaction if one exists; otherwise executes non-transactionally.

For example, an audit logging method marked REQUIRES_NEW can commit independently. Even if the outer transaction rolls back, the audit record may remain. This may be intentional for recording failure traces, yet it can surprise tests expecting an outermost rollback to erase all records.

In testing, verify the actual transaction manager and propagation. Placing `@Transactional` on a test does not necessarily cover every operation if the application uses REQUIRES_NEW, separate threads, or another transaction manager.

## 11. Designing Commit and Rollback Tests

A good transaction test clearly specifies the initial state, executed operations, managing transaction, and post-transaction evidence.

### 11.1. Testing the Commit Path

Commit tests should verify:

- Expected operations executed.
- Transaction committed successfully.
- Data exists when read from a new transaction or separate connection under appropriate isolation conditions.
- Constraints and business states are correct.
- Outbox events or side-effect state were persisted in the same transaction if using the outbox pattern.

Do not inspect data only within the same uncommitted transaction and conclude commit works. Reading from a fresh transaction verifies the data was actually confirmed.

### 11.2. Testing the Rollback Path

Rollback tests should:

1. Record the initial state.
2. Start a transaction.
3. Perform one or more modifications.
4. Trigger an intentional error or rollback condition.
5. Confirm the transaction rolled back.
6. Read data from a new transaction to verify uncommitted changes do not exist.
7. Verify non-database side effects were prevented or compensated as designed.

Do not only assert that an exception was thrown. An exception might occur after another operation already committed in an independent transaction. Inspect the actual state of every resource.

### 11.3. Tests Wrapped in Auto-Rolling-Back Transactions

Some test frameworks automatically open a transaction before each test and roll it back afterward so no data lingers. This is helpful for integration tests, but has limitations:

- It only rolls back operations participating in that test transaction.
- If code uses REQUIRES_NEW, the inner transaction can commit independently.
- If code runs on another thread or async worker, the test transaction may not propagate.
- Emails, messages, files, or external APIs can still cause side effects.
- If a test needs to verify real commit behavior, the outer wrapping transaction may prevent changes from committing until the test ends.

Therefore, auto-rollback test transactions do not replace real commit tests. Maintain separate tests verifying commits and others verifying rollbacks.

### 11.4. Example: Verifying Rollback with JDBC

~~~java
assertThrows(IllegalStateException.class, () -> {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            insertOrder(connection, "O-500");
            insertOrderLine(connection, "O-500", "P-20", 1);

            throw new IllegalStateException("Simulated failure");
        } catch (IllegalStateException error) {
            connection.rollback();
            throw error;
        }
    }
});

assertFalse(orderRepository.existsById("O-500"));
~~~

This example assumes `orderRepository` checks via a new connection/transaction after the previous connection rolled back and closed. In real code, ensure exceptions are handled properly and assertions do not inadvertently reuse a transaction or cache holding stale state.

## 12. Testing Non-Transactional Side Effects

When rollback does not cover a side effect, tests must verify the application's policy for that side effect.

### 12.1. Not Dispatching Messages on Transaction Rollback

With a transactional outbox, tests can:

- Start the business workflow.
- Trigger a failure prior to commit.
- Verify the business record does not exist.
- Verify the outbox event also does not exist.
- Verify the publisher has no event to dispatch.

With direct publishing, tests must verify the application does not publish before commit or has an appropriate compensating mechanism.

### 12.2. Testing Idempotent Publishers and Consumers

Publishers may deliver the same event multiple times on retries. Consumers should store processed event IDs or enforce unique business keys to avoid applying duplicate side effects.

Tests should deliver the same event twice and verify the business outcome is applied only once. Also test consumer crashes after writing data but before acknowledging the message.

### 12.3. Testing Compensation

For payment APIs or partner systems, tests can simulate:

- External service call succeeds but database write fails.
- Timeout leaving the API outcome indeterminate.
- Compensation succeeds.
- Compensation fails and requires retry.
- Retrying with the same idempotency key does not create duplicate transactions.

Do not merely mock compensation as succeeding. Include integration or contract tests for how the system persists state and handles retries.

## 13. Investigation Workflow When Rollback Behaves Unexpectedly

When data remains after rollback or a side effect occurred, inspect in this order:

1. **Identify connections:** did all statements use the same connection?
2. **Identify transaction managers:** did they share the same manager and resource?
3. **Check autocommit:** did any statement auto-commit prior to rollback?
4. **Check propagation:** was REQUIRES_NEW or an independent transaction involved?
5. **Check threads:** did operations run in an async executor or another thread?
6. **Check the database:** do the storage engine, DDL, and statements support rollback?
7. **Check side effects:** were emails, queues, files, or APIs invoked before commit?
8. **Check savepoints:** did rollback only revert to a savepoint or roll back the entire transaction?
9. **Check commit outcome:** did connection drop right during COMMIT, leaving an indeterminate state?
10. **Check caches/read paths:** did observed data come from a cache or lagging replica?

Record transaction IDs if provided by the system, connection/worker IDs, commit/rollback timestamps, request IDs, event IDs, and sanitized logs. These details help distinguish skipped rollback, rollback on the wrong connection, independent commit, and reads from another source.

## 14. Common Mistakes

- **Assuming rollback reverts all side effects:** emails, messages, files, or external API calls can still persist.
- **Using autocommit for multi-step workflows:** earlier statements may commit before a later statement fails.
- **Using different connections while thinking they share a transaction:** transactions are not shared across independent connections.
- **Catching exceptions and continuing to commit:** the transaction may hold partial updates or be marked rollback-only.
- **Confusing savepoints with independent transactions:** rolling back to a savepoint only discards changes after the marker.
- **Using `@Transactional` tests to prove commit:** the test framework may roll back the outer transaction at the end.
- **Ignoring propagation:** REQUIRES_NEW can commit independently of the outer transaction.
- **Assuming DDL is always rollbackable:** behavior depends on the DBMS and statement.
- **Expecting gap-free IDs after rollback:** sequences can legitimately produce gaps.
- **Retrying a commit timeout with a fresh request:** can create duplicates if the first attempt actually committed.
- **Mocking only compensating APIs:** fails to test real retry states and distributed workflow errors.
- **Ignoring outbox/consumer idempotency:** messages can be lost or processed repeatedly.

## Commit and Rollback Testing Checklist

- [ ] Transaction boundaries and transaction managers are identified.
- [ ] Operations requiring atomicity share the proper connection/resource.
- [ ] Autocommit is configured intentionally.
- [ ] Commit paths verify data from a new transaction.
- [ ] Rollback paths verify uncommitted changes do not exist.
- [ ] Savepoints are tested separately if used by the application.
- [ ] DDL and storage engines match rollback assumptions.
- [ ] Sequences or ID generators are not assumed to revert.
- [ ] Transaction propagation and async/thread boundaries are checked.
- [ ] Emails, queues, files, and APIs are identified as non-transactional side effects.
- [ ] Outbox, idempotency, or compensation are tested when needed.
- [ ] Connection loss during commit has a state-determination procedure.
- [ ] Auto-rollback test transactions do not replace real commit tests.
- [ ] Evidence is linked to transaction, request, and event IDs for traceability.
- [ ] CI collects logs and reports even when transaction tests fail.

## Conclusion

Commit confirms changes belonging to a transaction; rollback discards uncommitted changes within the same transactional scope. Savepoints enable partial rollbacks without creating independent transactions. Rollback does not automatically undo emails, messages, files, APIs, other databases, or non-transactional DBMS operations. During testing, properly identify connections, transaction managers, propagation, autocommit, and side-effect boundaries. Combining commit/rollback tests with outbox, idempotency, and compensation ensures multi-system workflows remain recoverable and traceable when a step fails.
