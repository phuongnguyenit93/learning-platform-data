# Assuming Rollback Restores All Generated IDs and External Side Effects

A database transaction can perform several operations and then execute `ROLLBACK`. Data changes belonging to that transaction are generally undone, yet this **does not mean everything that occurred while the transaction ran returns to its initial state**.

Some ID-generation mechanisms such as sequences, identities, or auto-increment counters may have already consumed a value and will not return it on rollback. An email already sent, an HTTP request that already reached another service, a message already received by a consumer, or a file already written to the filesystem also will not vanish just because the database transaction rolled back.

This is a common design mistake in concurrent systems: the application treats a transaction as a bubble that can undo every effect, whereas a transaction controls only the resources actually participating in that transaction mechanism. Ensuring consistency between the database and external systems requires clear boundaries, outbox/inbox patterns, idempotency, or appropriate compensating workflows.

## 1. What does rollback actually undo?

A database transaction groups changes under the DBMS's management into a single commit or rollback unit. For tables and storage engines with transactional support, if a transaction rolls back before commit, that transaction's uncommitted DML changes do not become committed data.

Example:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 'A';

UPDATE accounts
SET balance = balance + 100
WHERE account_id = 'B';

ROLLBACK;
```

If both tables/rows belong to a rollback-capable transaction, A's and B's balances are restored to their state before the `UPDATE` statements. Locks held by the transaction are also released as part of ending the transaction.

However, a transaction is not a time machine for the entire application process. Rollback does not automatically:

- Return consumed sequence/identity/auto-increment numbers.
- Recall emails, SMS messages, HTTP requests, or payment commands already sent externally.
- Delete messages already received by a broker or consumer.
- Restore written files, uploaded objects, or modified cache entries.
- Undo changes committed by an independent transaction.
- Undo operations performed in an autonomous transaction or another transaction mechanism.
- Guarantee every DDL statement can be rolled back; this depends on the DBMS and DDL command.

### Transaction scope

```text
Application
  │
  ├── Database transaction
  │     ├── Transactional INSERT / UPDATE / DELETE
  │     ├── constraints and data changes in the same transaction
  │     └── COMMIT or ROLLBACK
  │
  ├── Sequence / identity allocator
  ├── Message broker
  ├── Email / SMS / payment provider
  ├── Filesystem / object storage
  └── Cache / other services
```

Only resources participating in the same transaction coordinator/protocol can be coordinated atomically within one transaction. Simply running inside the same Java method does not automatically place an operation inside the same database transaction.

## 2. Auto-generated IDs can have gaps after rollback

Many DBMSs use a number-allocation mechanism independent of committing data rows. The primary goal of a sequence or identity allocator is issuing unique values efficiently under concurrency, not producing gapless consecutive numbers.

Suppose the orders table uses an auto-incrementing ID:

```sql
BEGIN;

INSERT INTO orders (customer_id, total_amount)
VALUES (101, 500000);

-- Database allocates order_id = 5001.
-- A later step encounters an error.

ROLLBACK;
```

After rollback, the row `order_id = 5001` is gone from the table. Yet the value 5001 may already have been consumed by the allocator. The next insert may receive 5002.

```text
Values allocated: 5000 → 5001 → 5002

Committed rows:
  order_id = 5000
  order_id = 5002

Row 5001 does not exist because the transaction rolled back.
```

This gap is normal. It proves neither that a row was lost after commit nor that the database is corrupted.

### Why aren't allocated numbers reused?

If the DBMS had to reclaim every value on rollback, allocation would require complex coordination across concurrent transactions. Another transaction might have already observed, logged, or referenced that value. Keeping the allocator simple and avoiding reuse allows much higher concurrency for ID generation.

Sequences and identities generally serve to produce unique surrogate keys. Do not use them as invoice counters, voucher numbers, or business sequences if regulations forbid gaps.

## 3. Differences across ID-generation mechanisms

Exact names and details depend on the DBMS, yet remember that standard mechanisms do not promise to return allocated numbers after rollback.

| DBMS / mechanism | Behavior on transaction rollback |
|---|---|
| PostgreSQL `SEQUENCE` / `nextval()` | Consumed values are not returned; `nextval()` does not roll back with the transaction |
| Oracle `SEQUENCE.NEXTVAL` | Allocated sequence values are not returned when the transaction rolls back |
| MySQL InnoDB `AUTO_INCREMENT` | Values allocated to failed/rolled-back inserts are normally not reused; gaps can appear |
| SQL Server `IDENTITY` | Consumed identity values are not refunded when an insert/transaction rolls back |
| SQL Server `SEQUENCE` | `NEXT VALUE FOR` allocates values independently of transactions; rollback does not return numbers |

### PostgreSQL

Example:

```sql
CREATE SEQUENCE order_id_seq START WITH 100;

BEGIN;

SELECT nextval('order_id_seq'); -- 100

ROLLBACK;

SELECT nextval('order_id_seq'); -- 101
```

`nextval()` has non-transactional effects. Conversely, `setval()` modifies sequence state under its own semantics; do not use `setval()` to try patching gaps while concurrent transactions are running, as it can cause duplicates or break application assumptions.

PostgreSQL identity columns are implemented on top of sequences; therefore, rolling back an `INSERT` does not return the identity value.

### Oracle

Example:

```sql
CREATE SEQUENCE order_seq START WITH 100;

SELECT order_seq.NEXTVAL FROM dual; -- 100

ROLLBACK;

SELECT order_seq.NEXTVAL FROM dual; -- 101
```

Oracle sequences allocate values independently of transactions. Sequence caching can also introduce gaps if an instance aborts unexpectedly or the sequence cache is lost. Hence, never rely on sequences for gapless numbering.

### MySQL InnoDB

Example:

```sql
CREATE TABLE orders (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    customer_id BIGINT NOT NULL
) ENGINE = InnoDB;

START TRANSACTION;

INSERT INTO orders (customer_id) VALUES (101);

ROLLBACK;

INSERT INTO orders (customer_id) VALUES (102);
```

The `AUTO_INCREMENT` value allocated for the first insert can leave a gap. Allocation details may vary by version, lock mode, bulk inserts, and engine settings; applications must not assume rolled-back numbers will be reissued.

Note that DML rollback capability depends on the storage engine. InnoDB supports transactions; a table using a non-transactional engine like MyISAM lacks the same rollback guarantees for table data. Verify the actual storage engine rather than looking only at `START TRANSACTION`.

### SQL Server

Example:

```sql
CREATE TABLE dbo.orders (
    id BIGINT IDENTITY(1, 1) PRIMARY KEY,
    customer_id BIGINT NOT NULL
);

BEGIN TRANSACTION;

INSERT INTO dbo.orders (customer_id) VALUES (101);

ROLLBACK TRANSACTION;

INSERT INTO dbo.orders (customer_id) VALUES (102);
```

The identity value allocated for the first insert is not refunded on rollback. SQL Server `SEQUENCE` likewise does not roll back values issued by `NEXT VALUE FOR`.

## 4. Do not use IDENTITY/SEQUENCE for continuous document numbers

A surrogate key normally needs uniqueness, not continuity. Some business domains, however, require invoice or document numbers to follow strict sequential rules.

If you use a sequence as the invoice number and the invoice-creation transaction rolls back, the allocated number may become a gap. If the application tries to fix it by finding the smallest missing number and reissuing it, two concurrent transactions can pick the exact same number.

### Separate surrogate keys from business numbers

```sql
CREATE TABLE invoices (
    invoice_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    invoice_number VARCHAR(40) NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(18, 2) NOT NULL
);
```

- `invoice_id` is a surrogate key for internal references; gaps are acceptable.
- `invoice_number` is the business number governed by organizational numbering rules.

If regulations truly require gapless numbers within a scope, design a coordinated business-number allocator with appropriate legal/accounting validation. One method is locking a counter row per scope (e.g., fiscal year/branch), issuing the number, and inserting the invoice within the same transaction. Rolling back can then restore the counter to its prior state if the counter itself is a transactional row; every number-issuing transaction must lock that same row under a unified protocol.

Conceptual example:

```sql
BEGIN;

SELECT last_number
FROM invoice_counters
WHERE fiscal_year = 2026
FOR UPDATE;

UPDATE invoice_counters
SET last_number = last_number + 1
WHERE fiscal_year = 2026;

INSERT INTO invoices (invoice_number, customer_id, total_amount)
VALUES ('2026-000125', 101, 500000);

COMMIT;
```

This illustrates coordinating numbering via a counter row; you still must fetch the new number cleanly per DBMS, check results, and handle transaction failures. Locking a counter row creates a serialization point that can reduce throughput if all invoices contend on the same scope. Whenever legal rules allow non-contiguous numbers, sequences are simpler and scale much better.

Never automatically delete or reuse already-issued numbers merely to fill gaps. Rules for canceled numbers, voided numbers, and audits must follow business and regulatory requirements.

## 5. Rollback does not recall emails, SMS, or HTTP requests

Another mistake is calling an external service while a database transaction is open:

```text
BEGIN DATABASE TRANSACTION
  INSERT order
  send order confirmation email
  call shipping API to create shipment
  UPDATE order
  error occurs
ROLLBACK
```

The database can erase uncommitted `INSERT` and `UPDATE` changes. However, the email has already entered the mail system and the shipment may already exist at the carrier. Rollback cannot turn back time to recall those actions.

Possible consequences:

- The customer receives a confirmation email for an order that does not exist in the database.
- The carrier creates a shipment while the order rolled back.
- An external service deducted money or reserved capacity while the database recorded nothing.
- A retried request may send a second email or create a second shipment.

### Call external services before or after commit?

No simple ordering automatically makes two independent systems atomic:

**Call externally before commit:** external service succeeds, then database rolls back. The external system has the effect while the database lacks the corresponding state.

**Commit database first, call externally after:** the database has committed, yet the process can crash before calling the external service. The database has the order, but the external service never received the request.

**Use post-commit callbacks:** reduces sending side effects before data is confirmed, but still leaves a gap if the process crashes after commit and before the callback runs.

Closing this gap requires a mechanism that durably records the work to be done within the same database transaction.

## 6. Transactional outbox: persisting event-publishing intent in the same transaction

Transactional outbox is a widely used pattern for coordinating database changes with message publishing.

Instead of sending a message directly while the transaction is open, the application writes an outbox event in the same transaction as the business change:

```sql
BEGIN;

INSERT INTO orders (order_id, status, total_amount)
VALUES ('ORD-125', 'CONFIRMED', 500000);

INSERT INTO outbox_events (event_id, event_type, aggregate_id, payload)
VALUES (
    'EVT-9001',
    'OrderConfirmed',
    'ORD-125',
    '{"orderId":"ORD-125","total":500000}'
);

COMMIT;
```

Both changes commit or roll back together:

- If the transaction rolls back, neither a confirmed order nor a committed outbox event exists.
- If the transaction commits, both the order and the publishing intent persist durably.

A separate worker reads the outbox and sends the event to a broker or external service. If the worker dies before sending, the event remains in the outbox to be retried. If sending succeeds but the worker dies before marking it sent, the event may be re-sent; consumers must protect against duplicate processing.

### Outbox flow diagram

```text
Request
   │
   ▼
BEGIN DATABASE TRANSACTION
   ├── write Order
   ├── write Outbox Event
   └── COMMIT
          │
          ▼
     Outbox Publisher
          │
          ├── send message to broker
          └── mark/record as published
                    │
                    ▼
               Consumer
                    ├── check event_id
                    ├── apply change idempotently
                    └── commit inbox + business update
```

An outbox does not turn the broker and database into a single ACID transaction. It guarantees event-publishing intent is saved with the database change, enabling publisher retries. Delivery may be at-least-once, so consumers need deduplication.

## 7. Inbox and idempotent consumers

A consumer can receive the same message multiple times. A common pattern stores processed event IDs in an inbox table with a unique constraint:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_processed_event
        UNIQUE (consumer_name, event_id)
);
```

The consumer processes the message within the same transaction as the business update:

```text
BEGIN
  INSERT processed_events(consumer_name, event_id)

  if insert succeeds:
      update business data

  if event_id already exists:
      skip already-processed effect
COMMIT
ACK message
```

If the transaction rolls back, both the inbox marker and business change roll back; the broker can redeliver and the consumer can retry. If the transaction commits but the ACK is lost, the message may be redelivered; the unique event ID lets the consumer recognize it was already processed.

Never record the inbox entry in one transaction and update business data in another. If the inbox commits first and the process crashes, redelivery gets skipped even though the business effect never occurred. Conversely, if the business update commits first and the inbox is written later, redelivery can apply the effect twice.

## 8. Idempotency keys for external service calls

A payment service or partner API may support idempotency keys. When calling the same business intent multiple times, pass the same key so the provider recognizes retries as the same operation.

Example:

```http
POST /charges
Idempotency-Key: payment-intent-ORD-125
Content-Type: application/json

{
  "orderId": "ORD-125",
  "amount": 500000,
  "currency": "VND"
}
```

On timeout, the worker re-sends the same key and payload. The provider can return the already-created charge result instead of creating a new charge.

Before relying on this mechanism, verify:

- Whether the provider supports idempotency.
- Whether key uniqueness is scoped by merchant, endpoint, account, or resource.
- How long the provider retains keys and when they expire.
- How the same key with a different payload is handled.
- Whether a status-lookup API exists for reconciliation when outcomes are unclear.
- Whether retry responses return the same resource ID or outcome.

An internal idempotency key does not automatically protect side effects at the provider. You must pass or map a stable key across to the external system to protect that boundary as well.

## 9. Sagas and compensation are not rollback

When a workflow spans multiple independent services or databases, you cannot always hold a single ACID transaction across everything. A Saga breaks the workflow into multiple locally committed steps. If a later step fails, the system executes **compensating actions** to bring the business state to an acceptable condition.

Order placement example:

| Step | Action | Compensating action if a later step fails |
|---|---|---|
| 1 | Create order in `PENDING` state | Cancel order or transition to `CANCELLED` |
| 2 | Reserve inventory | Release reserved inventory |
| 3 | Authorize payment | Void authorization |
| 4 | Create shipment | Cancel shipment if provider allows |
| 5 | Confirm order | Transition to error/compensation state per business rules |

Compensation does not erase history like a database rollback. For example, a captured payment may require a new refund transaction; a shipment that already left the warehouse may not be immediately recallable. The system must record both original actions and compensating actions for auditing.

A Saga requires:

- Durable state for each step.
- Bounded retries and idempotency for each command.
- Idempotent compensation or ability to verify prior execution.
- Timeouts and mechanisms to detect stuck steps.
- Manual intervention/reconciliation workflows when automatic compensation cannot complete.

Never call compensation "rollback." Rollback undoes uncommitted changes inside a transaction; compensation is a new business action designed to correct or balance already-committed effects in another system.

## 10. Autonomous transactions and independent commits

Some DBMSs support nested independent transactions within an execution flow. Oracle has **autonomous transactions**: such a transaction can commit or roll back independently of its calling transaction.

Conceptual PL/SQL example:

```sql
CREATE OR REPLACE PROCEDURE write_audit(p_message VARCHAR2) AS
    PRAGMA AUTONOMOUS_TRANSACTION;
BEGIN
    INSERT INTO audit_log(message, created_at)
    VALUES (p_message, SYSTIMESTAMP);

    COMMIT;
END;
/
```

The main transaction can call `write_audit` and then roll back. The audit row committed by the autonomous transaction still persists.

This can be useful for auditing or error logging that must survive even if the main transaction fails, yet it also easily misleads readers into thinking a main rollback will erase every change produced in the call stack. An autonomous transaction is not part of the parent transaction and is not rolled back with it.

Watch out for locks and data dependencies: an autonomous transaction can wait on resources held by the main transaction while the main transaction waits on the autonomous routine, creating deadlocks or design flaws. Never use autonomous transactions casually for business data that must commit or roll back together.

## 11. DDL and operations with implicit commits

Not all SQL statements follow the same rollback rules as DML. Some DBMSs perform implicit commits around DDL or certain administrative commands.

| DBMS | Notes on DDL/transactions |
|---|---|
| Oracle | Many standard DDL statements perform implicit commits before and after successful DDL; do not assume DDL inside a DML transaction can be rolled back |
| MySQL | Many DDL and administrative commands cause implicit commits; exact exceptions depend on statement and version |
| PostgreSQL | Many DDL statements can run inside a transaction and roll back, though exceptions exist such as certain administrative/index commands or statements disallowed inside transaction blocks |
| SQL Server | Many DDL statements support transactions, but behavior varies by command and operation; do not assume every command rolls back |

Oracle example:

```sql
UPDATE accounts
SET balance = balance - 100
WHERE account_id = 'A';

CREATE TABLE audit_temp (id NUMBER);

ROLLBACK;
```

Because Oracle DDL typically causes an implicit commit, the `UPDATE` preceding the DDL may already have committed before `CREATE TABLE` executed. The subsequent `ROLLBACK` cannot undo the already-committed change.

Do not run schema migration DDL mid-way inside a business transaction assuming earlier operations can still roll back. Separate schema migrations from request transactions and verify DBMS docs for specific commands.

## 12. Filesystems, object storage, and caches are also outside database transactions

### Writing files

Suppose an application generates a PDF invoice:

```text
BEGIN DATABASE TRANSACTION
  INSERT invoice row
  write file invoice-125.pdf
  error updating ledger
ROLLBACK
```

The invoice row may roll back while the PDF file remains on disk. Conversely, if the file is written after commit and the upload fails, the database has an invoice without a file.

One design approach:

- Record a job row or outbox entry inside the transaction.
- Have a worker generate/upload the file after commit.
- Track states `PENDING`, `READY`, or `FAILED`.
- Use deterministic file names / object keys derived from business IDs so retries do not create unintended duplicates.
- Run reconciliation jobs to detect records missing files or orphaned objects.
- Clean up temporary files via a controlled process, never deleting speculatively while a transaction might still commit.

### Caches

If an application updates a cache before database commit and the transaction rolls back, the cache holds state that does not exist in the database. If the database commits and the process crashes before invalidating the cache, the cache retains stale data.

Common approaches:

- Update/invalidate the cache only after commit.
- Write an invalidation event to an outbox in the same transaction.
- Use versions or timestamps to avoid overwriting newer cache entries with older data.
- Accept bounded eventual consistency with refresh/reconciliation mechanisms.

Post-commit callbacks prevent updating the cache before data commits, but do not guarantee the callback always runs if the process crashes right after commit. A durable outbox is preferable when event delivery is mandatory.

## 13. Distributed transactions and two-phase commit

In theory, systems can coordinate multiple resource managers via distributed transactions / two-phase commit (2PC). A coordinator asks participants to prepare, then decides to commit or roll back.

2PC can provide atomic commit across resource managers supporting the protocol, at the cost of complexity and operational overhead:

- Participants must support XA or a compatible protocol.
- Transactions can hold resources locked throughout the prepare phase.
- Coordinator or network failures can leave participants in-doubt.
- Recovery logs and operational procedures for unresolved transactions are required.
- Not every HTTP API, email provider, filesystem, or broker participates in XA.

Do not assume Spring `@Transactional` automatically creates a distributed transaction between a database and an HTTP API. That annotation generally manages transactions via the configured transaction manager. With only a single JDBC datasource, HTTP calls inside the method do not join the database transaction.

For most microservice integrations, outbox/inbox and sagas are more practical than trying to span a single transaction across disparate systems. 2PC fits when every participant supports it and strict atomic commit justifies the operational cost.

## 14. Code patterns that easily mislead

### Sending email before commit

```java
@Transactional
public void createOrder(OrderRequest request) {
    Order order = orderRepository.save(toOrder(request));
    emailClient.sendConfirmation(order.getId());
    ledgerRepository.post(order);
}
```

If `post()` throws an exception and the transaction rolls back, the email may already have been sent. `@Transactional` cannot recall the email.

### Calling a provider then rolling back the database

```java
@Transactional
public void charge(Order order) {
    paymentProvider.charge(order.amount());
    paymentRepository.save(new Payment(order.id(), order.amount()));
}
```

If saving `Payment` fails after the provider charged the customer, the database rolls back while the provider charge remains. You need a provider idempotency key, persisted intent state, outbox/saga, and reconciliation.

### Using a sequence as a contiguous counter

```sql
BEGIN;
SELECT nextval('invoice_seq');
ROLLBACK;
```

Fetching from the sequence already consumed the number. Do not assume the next fetch will receive that number back.

### Adding only a post-commit callback and assuming message delivery is guaranteed

```java
@Transactional
public void createOrder(Order order) {
    orderRepository.save(order);
    registerAfterCommit(() -> broker.publish(orderCreated(order)));
}
```

The callback will not run if the process crashes after commit but before the callback executes. If the event is mandatory, write an outbox entry inside the transaction and publish after commit.

## 15. Designing proper transaction boundaries

A business workflow should clearly separate:

1. **Data needing database atomicity:** write within the same transaction.
2. **External intent to emit:** write to the outbox in the same transaction.
3. **External side effects:** execute post-commit via a worker or workflow.
4. **Retries:** use a stable idempotency key for the same intent.
5. **Consumers:** deduplicate by event ID and inbox within the same transaction as database effects.
6. **Post-commit failures:** use durable state, retries, compensation, or reconciliation.

Example order flow:

```text
HTTP request
   │
   ▼
BEGIN
  ├── INSERT order(PENDING)
  ├── INSERT payment_intent(PENDING)
  ├── INSERT outbox(OrderCreated)
  └── COMMIT
          │
          ▼
   Outbox publisher
          │
          ▼
   Payment worker
          ├── call provider with idempotency key
          ├── record payment outcome in separate transaction
          └── emit PaymentAuthorized event via outbox
```

If the payment provider times out, the worker can retry with the same key or query status. If the provider already processed it, the retry does not create a new charge under the provider's idempotency contract. If the provider lacks support, use an appropriate reconciliation/manual-handling workflow.

## 16. Testing rollbacks and side effects

Tests must demonstrate accurately what rolls back and what persists after rollback.

### Sequence gap test

- Start a transaction.
- Fetch a sequence/identity value.
- Roll back.
- Fetch the next value.
- Confirm the new value can be larger; do not assert the series must be contiguous.

### Test that email/provider is not called before commit

- Simulate an error after writing database rows but before commit.
- Verify the transaction rolls back.
- Verify no committed outbox event exists.
- Verify the worker/provider received no request.

### Post-commit outbox test

- Commit the order and outbox event in the same transaction.
- Simulate process/worker shutdown before publishing.
- Restart the publisher.
- Verify the event is published from the outbox.
- Simulate publishing succeeding while marking sent fails.
- Verify the event can be re-sent while the consumer applies the effect only once.

### Saga compensation test

- Complete the inventory-reservation step.
- Force the payment step to fail.
- Run inventory-release compensation.
- Verify order state reflects failure/cancellation and audit logs retain the history of steps executed.
- Re-send the compensation to verify it is idempotent and does not restock inventory twice.

Do not test solely with a mocked `@Transactional` and conclude database rollback works. Use integration tests against a real DBMS to verify transactions, sequences, and engines. For external side effects, use a fake server or sandbox and inject faults at pre-commit and post-commit boundaries.

## 17. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Rollback returns the entire system to pre-transaction state | Rollback affects only managed transaction/resource changes; external side effects do not reverse automatically |
| Sequences/identities must revert to the old number after rollback | Allocated values are usually consumed; gaps are normal |
| Contiguous IDs prove no data was lost | IDs are technical keys, not counters of committed rows |
| Sending email inside a `@Transactional` method makes email roll back with the DB | Email providers do not join JDBC transactions merely by being called inside the method |
| Post-commit callbacks guarantee the event is always sent | A process can crash after commit before the callback runs; an outbox persists publishing intent durably |
| Writing an outbox means the broker receives exactly one message | Publishers can send duplicates; consumers need inbox/idempotency |
| Compensation is equivalent to rollback | Compensation is a new business action, not erasing history of effects that already occurred |
| DDL always rolls back like UPDATE | DDL can trigger implicit commits or exceptions depending on DBMS and statement |
| `@Transactional` covers HTTP APIs and filesystems | The annotation manages only resources enlisted in the transaction manager; HTTP/files do not enlist automatically |
| All sequence gaps can be filled by reissuing the smallest missing number | Creates duplicates under concurrency and breaks audits; business numbers need a dedicated allocator |

## 18. Self-check

**Scenario 1:** A transaction calls PostgreSQL `nextval()` and then rolls back. Is the next call guaranteed to receive that exact same number?

**Answer:** No. `nextval()` does not roll back; the allocated value is consumed. Sequence gaps are normal.

**Scenario 2:** A Java `@Transactional` method inserts an order, sends an email, and then throws an exception. The order rolls back. Does the email disappear from the recipient's inbox?

**Answer:** No. The email service is external to the database transaction. Once sent, database rollback cannot recall it. Write an outbox entry in the transaction and send after commit.

**Scenario 3:** An application commits an order and calls a broker in a post-commit callback. The process crashes right after commit before the callback runs. What happens?

**Answer:** The order exists, but the event may never be published. In-memory callbacks are not durable. Write an outbox event in the same transaction as the order so a publisher can resume after restart.

**Scenario 4:** A publisher sends an event successfully but crashes before marking the outbox row sent. What might the next run send?

**Answer:** It may re-send the same event. Consumers must persist processed event IDs and update business data in the same transaction so redelivery does not duplicate effects.

**Scenario 5:** An Oracle procedure invokes an autonomous transaction to write an audit row and commits. The main transaction rolls back. Is the audit row deleted?

**Answer:** No. An autonomous transaction commits independently and is not rolled back with the main transaction.

**Scenario 6:** An application uses a sequence for invoice numbers and discovers a gap after a transaction rolled back. Should it automatically reissue the smallest unused number?

**Answer:** Do not do so casually. Under concurrency, multiple transactions could pick the same empty number; reuse can also violate audit/regulatory rules. Separate surrogate keys from business numbers and design a coordinated business allocator if strict continuity is truly required.

**Scenario 7:** A transaction updates an InnoDB table and a MyISAM table, then rolls back. Can you assume both tables are restored?

**Answer:** No. InnoDB supports transactions; MyISAM does not provide the same rollback guarantee for table data. Use a transactional storage engine for data that must commit/roll back atomically.

**Scenario 8:** A payment provider captured funds, but the database transaction recording the payment rolled back. How can database rollback resolve that charge?

**Answer:** Rollback cannot refund at the provider. Persist intent state and execute a compensating action such as refund/void via the provider API, with idempotency keys and reconciliation to confirm outcomes.

When designing transactions, determine precisely which resources are managed by the database, which commit independently, and which effects cannot be recalled. Accept sequence gaps as a property of technical keys; use a separate mechanism for business numbers. For emails, messages, payments, files, and caches, persist durable intent inside the transaction and process post-commit via outboxes, idempotency, and compensation as needed. Rollback protects atomicity within a transaction's scope; consistency across multiple systems requires an explicit coordination design.

## References

- [PostgreSQL — Sequence Manipulation Functions](https://www.postgresql.org/docs/current/functions-sequence.html)
- [Oracle Database — CREATE SEQUENCE](https://docs.oracle.com/en/database/oracle/oracle-database/26/sqlrf/CREATE-SEQUENCE.html)
- [MySQL 8.0 — InnoDB AUTO_INCREMENT Handling](https://dev.mysql.com/doc/refman/8.0/en/innodb-auto-increment-handling.html)
- [SQL Server — IDENTITY Property](https://learn.microsoft.com/en-us/sql/t-sql/statements/create-table-transact-sql-identity-property)
- [SQL Server — Sequence Numbers](https://learn.microsoft.com/en-us/sql/relational-databases/sequence-numbers/sequence-numbers)
- [Oracle Database — Autonomous Transactions](https://docs.oracle.com/en/database/oracle/oracle-database/26/lnpls/autonomous-transactions.html)
