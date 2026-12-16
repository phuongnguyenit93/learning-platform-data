# Commit, Rollback, and Partial Changes on Failure

A business operation may involve multiple data changes. For instance, creating an order might write the order, insert order items, reserve inventory, create a payment, and emit an event. If an error occurs midway through these steps, the system must ensure data does not enter an inconsistent state. An order cannot be marked paid without a valid payment transaction; inventory cannot stay reserved without a corresponding order; a retry must not generate unintended duplicate transactions.

**Commit** confirms the changes within a successful transaction. **Rollback** cancels uncommitted changes within that transaction's scope. These two mechanisms are foundational for ensuring data atomicity, yet they do not automatically undo effects that have already occurred outside the transaction—such as sent emails, published messages, or requests processed by a payment provider.

Test design must identify transaction boundaries, commit points, errors that can occur before/during/after commit, and side effects lying outside the transaction. This lesson guides how to verify data after commit or rollback, detect partial changes, handle ambiguous commit outcomes, and test mechanisms like outbox, saga/compensation, and idempotency.

After this lesson, learners will be able to:

- Explain transactions, commit, rollback, and atomicity.
- Identify transaction boundaries and changes falling outside those boundaries.
- Distinguish pre-commit failures, mid-commit failures, and lost responses after commit.
- Design tests verifying that data is persisted completely or not partially left behind unexpectedly.
- Verify rollbacks, savepoints, nested transactions, and rollback failures.
- Test side effects across message brokers, email, payment providers, and other services.
- Evaluate outbox, saga/compensation, retries, and idempotency against contracts.
- Use failure injection and tracing to pinpoint the first step causing state divergence.

## 1. Transactions and Data Boundaries

A transaction is a unit of work comprising one or more data operations managed as a group. In standard database transactions, changes within the transaction are confirmed via commit or discarded via rollback.

Example money transfer between two accounts:

1. Read source account balance.
2. Verify sufficient balance.
3. Debit source account.
4. Credit target account.
5. Record the transfer transaction.
6. Commit.

If crediting the target or recording the transfer fails before commit, the transaction must roll back so the source account is not solely debited. If all three changes belong to the same transaction and the database executes properly, the post-rollback state must match the pre-transaction state for business data within that transaction.

### 1.1. Transaction Boundaries

Transaction boundaries determine which operations commit or roll back together. Do not assume every call inside a function or HTTP request sits inside the same transaction.

Example:

```text
HTTP request
  -> OrderService
      -> BEGIN DATABASE TRANSACTION
          -> INSERT order
          -> INSERT order_items
          -> UPDATE inventory reservation
      -> COMMIT
      -> publish message
      -> send email
  -> HTTP response
```

In this diagram, publishing the message and sending the email occur post-commit and outside the database transaction. If sending the email fails, rolling back the already-committed transaction cannot automatically delete the order or recall a sent email. Appropriate retry, outbox, or compensation policies are required.

### 1.2. Questions to Determine Before Designing Tests

- Where does the transaction begin and end?
- Which tables or resources are updated inside the transaction?
- Do any operations auto-commit?
- Are external service calls made before commit?
- Are messages/emails/payments emitted before or after commit?
- When a step fails, which parts must roll back?
- When the client loses connection, might the server have already committed?
- Which effects can a retry repeat?

Without knowing the transaction boundaries, writing accurate expected results for failure scenarios is very difficult.

## 2. Atomicity and ACID Properties

Atomicity is typically expressed as a transaction succeeding in full or leaving no partial business changes within the transaction's scope. It is the central property when testing commit and rollback.

ACID comprises four properties commonly used to describe database transactions:

| Property | Meaning | Testing Angle |
|---|---|---|
| Atomicity | Changes in a transaction apply completely or are discarded | Failures between statements leave no partial changed data |
| Consistency | Transactions preserve data constraints and invariants | Constraints, balances, key relationships, and business rules hold |
| Isolation | Concurrent transactions do not produce results violating committed isolation | Test dirty reads, lost updates, write skew, or conflicts per config |
| Durability | After successful commit, changes remain durable per system guarantees | Read back after commit or restart within test scope |

ACID properties are related but do not substitute for one another. A transaction can be atomic yet still contain a business logic bug; or data can commit cleanly while two concurrent transactions produce inconsistent results if logic and isolation are inadequate.

### 2.1. Atomicity Does Not Mean the Entire Request Rolls Back

Atomicity applies only within managed transaction boundaries. If a request includes a database transaction, a payment provider call, and sending an email, those operations do not automatically form a single ACID transaction.

For example:

- The database committed the order.
- The payment provider captured the funds.
- Sending the confirmation email failed.

The system cannot simply invoke a database rollback to undo the external charge. It needs continuation rules such as retrying the email, recording an event to resend, or executing compensation if the payment must be cancelled.

### 2.2. Consistency Must Be Expressed as Testable Invariants

Example invariants:

- Order total equals the sum of line items and adjustments per rules.
- No inventory reservation exceeds available quantity.
- Every successful payment references exactly one valid order.
- Balances are non-negative if the product disallows overdrafts.
- Child records do not exist if the parent record was not successfully created.

These invariants must be checked after commit and after rollback, not merely by inspecting API responses.

## 3. How Commit and Rollback Work

### 3.1. Commit

Commit confirms the transaction's changes. Once committed successfully, changes become confirmed state according to database semantics and durability configuration.

Illustrative SQL example:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 200000
WHERE account_id = 'A-01';

UPDATE accounts
SET balance = balance + 200000
WHERE account_id = 'A-02';

INSERT INTO transfers(transfer_id, from_account, to_account, amount)
VALUES ('TR-9001', 'A-01', 'A-02', 200000);

COMMIT;
```

Upon successful commit, tests must verify both balances and the transfer record. Checking only that the source balance decreased is insufficient.

### 3.2. Rollback

Rollback cancels uncommitted changes within the current transaction:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 200000
WHERE account_id = 'A-01';

-- A subsequent step raises an error.
ROLLBACK;
```

After rollback, the source account balance must return to its pre-transaction value, assuming no other transaction committed changes to it and no out-of-transaction effects occurred.

### 3.3. Automatic Transactions and Auto-Commit

Some environments or drivers operate in auto-commit mode, where each statement commits independently unless an explicit transaction is started. In that mode, two consecutive statements do not implicitly belong to the same transaction.

Tests should verify:

- Whether a transaction is actually opened.
- Whether the driver/framework auto-commits after statements.
- Whether exceptions automatically roll back or require the application to invoke rollback.
- Whether connections return to the pool in a clean state.

Do not infer transaction boundaries solely from an annotation or service method in code. Verify the actual configuration and runtime behavior.

### 3.4. Savepoints and Intentional Partial Rollback

A transaction can create a savepoint to roll back part of its operations while keeping changes made before the savepoint. This is a scoped rollback, not unintended partial data.

```sql
BEGIN;

INSERT INTO orders(order_id, status)
VALUES ('ORD-10', 'DRAFT');

SAVEPOINT before_optional_note;

INSERT INTO order_notes(order_id, note)
VALUES ('ORD-10', 'Optional note');

-- If note is invalid:
ROLLBACK TO SAVEPOINT before_optional_note;

UPDATE orders SET status = 'READY' WHERE order_id = 'ORD-10';
COMMIT;
```

If requirements allow an order to be created without a note, the expected result may be a committed `READY` order with no note. Tests must reflect this rule; do not enforce full-transaction rollback if the design permits rolling back to a savepoint.

## 4. Failure Points in the Transaction Lifecycle

To design tests, classify failures by when they occur relative to commit.

### 4.1. Failure Before the Transaction Starts

For example, request validation fails or a database connection cannot be acquired.

Expected results typically include:

- No business changes.
- No orphaned open transaction left behind.
- Error returned or handled per contract.
- No side effects executed prematurely.

### 4.2. Failure After One or More Statements, Before Commit

This is a critical area for verifying rollback. Example:

1. Insert order succeeds.
2. Insert order lines succeeds.
3. Update inventory raises an error.
4. Transaction rolls back.

Expected result: no order, order lines, or inventory changes persist from the failed transaction, except data intentionally written outside the transaction by design.

### 4.3. Failure During Commit

Failures can happen while the database processes the commit, when a connection drops, or when the client fails to receive confirmation. The outcome can be ambiguous to the application: the transaction may have committed, may not have committed, or the connection dropped before the result was known.

Do not always expect a rollback when a client receives an exception at commit time. The application may not know whether the transaction was confirmed. Look up the state using a business identifier or idempotency key before deciding to retry.

### 4.4. Commit Succeeds but Response Is Lost

This differs from a commit failure:

1. Server writes data and commits successfully.
2. Server builds the response.
3. Connection drops before the client receives the response.
4. Client observes a timeout and does not know whether the operation succeeded.

If the client resends the request without idempotency in the system, duplicate orders or transactions may be created. Tests must simulate a lost response post-commit and verify retries do not duplicate effects per contract.

### 4.5. Post-Commit Failure in Side Effects

For example, the database commits the order successfully, but publishing a message or sending an email fails. The database should not be artificially rolled back after committing. The system needs to persist a pending retry state, retry, or emit durable events per architecture.

## 5. Partial Changes and Inconsistent States

A partial change occurs when only part of a business operation is applied, causing the system to violate an invariant or contract.

Money transfer example:

| Data | Before Operation | Corrupted State on Mid-Failure |
|---|---:|---:|
| Balance A | 1,000,000 | 800,000 |
| Balance B | 500,000 | 500,000 |
| Transfer record | None | None |

If the system debits A without crediting B and does not roll back, money disappears from the total balance. Tests must detect this state.

### 5.1. Common Types of Partial Changes

- Parent record created without child records.
- Inventory deducted without order saved.
- Order moved to `PAID` while payment has not succeeded.
- Source balance reduced while target balance did not increase.
- Database committed while event was not emitted.
- Event emitted while database rolled back.
- Some elements in a batch processed while response reports full failure.
- Retry created duplicate records or transactions.

### 5.2. Defining Invariants Before Testing

For example, with orders:

- Every committed order must have valid line items.
- Order total must equal the sum of line items plus adjustments per rules.
- `PAID` orders must have a corresponding successful payment.
- Inventory reservations must link to valid orders.
- An idempotency key produces at most one business outcome per policy.

Do not inspect only a single table. Partial changes often span multiple records or systems.

## 6. Designing Tests to Verify Successful Commit

A successful commit test must prove all changes belonging to the transaction are persisted and observable from an appropriate read context.

### 6.1. Do Not Inspect Only In-Memory Objects

If a service updates an in-memory object and returns it, asserting on that object does not prove data committed to the database.

Read back via a new connection or transaction after the write transaction finishes:

1. Prepare initial data.
2. Invoke create/update operation.
3. Confirm operation completes per contract.
4. Read data back via a fresh repository or connection.
5. Verify all related records and relationships.

With databases having isolation or replica lag, use an appropriate read source to avoid mistaking read lag for a commit failure. Document whether the test reads from primary or replica.

### 6.2. Example Money Transfer Commit Test

Suppose:

- Initial account A: 1,000,000.
- Initial account B: 500,000.
- Transfer: 200,000.

Expected result after commit:

- A = 800,000.
- B = 700,000.
- Exactly one transfer of 200,000 linking A and B.
- Transfer status is `COMPLETED`.
- Total balance across both accounts is preserved if there are no fees.

### 6.3. Commit Assertion Matrix

| Component | Assertion |
|---|---|
| Primary record | Exactly one record exists |
| Child records | Complete count and valid foreign keys |
| Computed values | Totals, balances, taxes, or fees match |
| Status | Final state matches workflow |
| Data relationships | No orphan records or invalid links |
| Guaranteed side effects | Events/outbox or reservations recorded properly |
| Readability | Data visible after commit per consistency contract |

## 7. Designing Tests to Verify Rollback

Rollback tests must induce an error after at least one change has occurred but before commit. If the failure occurs before any write statement, the test does not prove rollback undid changes.

### 7.1. Principles

- Pinpoint the exact failure injection point.
- Confirm at least one write statement prior to the failure point executed.
- Confirm the transaction rolled back or aborted per defined mechanism.
- Re-read data using a fresh transaction/connection.
- Compare against pre-operation snapshot.
- Verify no out-of-transaction side effects violated the contract.

### 7.2. Mid-Transaction Failure Example

Suppose order creation executes:

```text
BEGIN
  INSERT order
  INSERT order_items
  UPDATE inventory
  INSERT payment_intent
COMMIT
```

Inject failure at `UPDATE inventory` after the first two operations succeed.

Expected result if all belong to the same transaction:

- No new order.
- No new order items.
- Inventory unchanged.
- No new payment intent.
- No success events emitted outside the transaction.
- Connection returned to the pool in a usable state.

If `payment_intent` or events are written outside the transaction, expected results must reflect actual architecture and compensation mechanisms. Do not assume all data rolls back with the database transaction.

### 7.3. Rollback Test Matrix by Failure Point

| Test ID | Failure Point | Changes Executed Before Error | Expected Result |
|---|---|---|---|
| TX-ROLL-01 | After order insert | Order inserted in transaction | Order does not exist after rollback |
| TX-ROLL-02 | After order item insert | Order and items inserted | Neither exists after rollback |
| TX-ROLL-03 | After inventory update | Order, items, and reservation modified | All revert to initial snapshot |
| TX-ROLL-04 | After payment intent insert | Multiple records modified | No changes from transaction remain |
| TX-ROLL-05 | Exception in calculation step before commit | Some writes executed | Full rollback; error returned per contract |

Each test must verify the failure point was actually triggered. If a mock or test double throws an exception before any write statement is sent, the test does not prove rollback of modified data.

## 8. Failure Injection — Intentionally Inducing Failures at Boundaries

Failure injection is the practice of intentionally triggering faults at specific steps or boundaries to observe recovery. You can use test hooks, test doubles, network proxies, constraints, triggers, or fault injection tools suited to the environment.

### 8.1. Points Where Failures Can Be Injected

- Before opening a transaction.
- After the first write statement.
- Between related write operations.
- Before commit.
- During commit or upon database connection loss.
- Right after commit but before sending the response.
- While writing outbox or publishing messages.
- When downstream receives the request but the response is lost.
- While retry or compensation is running.

### 8.2. Failure Points Must Be Clearly Identified

Avoid vague descriptions like "simulate database error." Specify the failure point and state reached:

```text
Failure point: after INSERT order_items succeeds,
before UPDATE inventory.
Injection: InventoryRepository test double throws a specific error.
Precondition: order and order_items have been written within the transaction.
Expected: rollback deletes both order and order_items.
Evidence: before/after DB snapshots, transaction log, and request ID.
```

### 8.3. Distinguishing Injected Faults from Natural Faults

Failure injection tests controlled scenarios. It does not replace testing natural database, network, or external system faults. For critical boundaries, combine injected-fault tests with integration tests in a realistic environment.

## 9. Ambiguous Commit Outcomes and Lost Responses

One of the hardest scenarios is when the client does not know whether the transaction committed.

### 9.1. Three Distinct Scenarios

| Scenario | Server/Database State | Client Observation | Safe Action to Test |
|---|---|---|---|
| Request never reached server | No transaction | Timeout/network error | Can retry per policy |
| Server rolled back before commit | No transaction changes | Error response or timeout | Controlled retry if error permits |
| Server committed but response lost | Changes confirmed | Timeout/network error | Look up result or idempotent retry; no duplicate effect |

A client-side exception does not prove the database rolled back. Commit outcome may be indeterminate from the client's perspective.

### 9.2. Testing Successful Commit with Lost Response

1. Send transaction creation request with idempotency key K.
2. Let the server process and commit successfully.
3. Drop the response before the client receives it.
4. Resend the same request with key K.
5. Read back data and check transaction count.

Expected result if the contract supports idempotency:

- Only one business transaction is created.
- Retry returns an equivalent result or references the created outcome.
- Balances, inventory, or statuses are not modified a second time.
- Same key with a different payload is handled per conflict policy.

### 9.3. Looking Up State Before Retrying

If no idempotency key exists, the system may need to query by request ID or business key before retrying. Tests must verify how "unprocessed" vs. "processed with lost response" is distinguished. Do not blindly retry financial operations when state is unknown if doing so can create duplicate transactions.

## 10. Transactions and External Side Effects

Database transactions cannot automatically roll back external systems. When a workflow spans multiple services, define coordination and recovery behavior.

Example order placement workflow:

```text
Order database transaction
  -> save order and order_items
  -> commit

Post-commit
  -> publish OrderCreated
  -> Inventory service reserves stock
  -> Payment service captures funds
  -> Notification service sends email
```

If payment fails after the order has committed, the system needs business rules to keep the order pending, cancel it, release reservations, or retry. You cannot assume an SQL rollback will undo those external services.

### 10.1. Testing Pre-Commit vs. Post-Commit Effects

| Effect | If Executed Before Commit | If Executed After Commit |
|---|---|---|
| Database write in same transaction | Can roll back with transaction | Already confirmed; old rollback no longer applies |
| Sending email | Email cannot be recalled via rollback | Needs retry/correction if sent erroneously |
| Publishing message | Consumer may process before DB commit, reading missing data | May fail post-commit and require redelivery |
| Calling payment provider | May charge money even if DB rolls back | Needs reconciliation or compensation on state mismatch |
| Writing logs/audit outside transaction | May remain after rollback | Usually retained for investigation |

The placement and semantics of each effect must be verified from the actual architecture.

## 11. Transactional Outbox

Transactional outbox is a design pattern for synchronizing database changes with event publishing. Instead of committing data and directly publishing a message in a separate loss-prone step, the application writes the business record and an outbox record within the same transaction.

High-level flow:

```text
BEGIN
  INSERT order
  INSERT outbox_event
COMMIT

Outbox publisher
  -> read unsent events
  -> publish message
  -> mark sent or update processing state
```

### 11.1. Why Outbox Is Useful

- If the transaction rolls back, neither the order nor the outbox event exists.
- If the transaction commits, events requiring emission are durably persisted in the outbox.
- The publisher can retry after temporary broker unavailability.
- Events can be reconciled against business records.

Outbox does not inherently guarantee exactly-once delivery. A publisher might send successfully but fail before marking as sent; on retry, the message may be redelivered. Consumers must handle duplicates per contract, usually via event IDs or idempotent handlers.

### 11.2. Outbox Tests

| Test ID | Scenario | Expected Result |
|---|---|---|
| TX-OUT-01 | Create order and commit | Order and outbox event coexist |
| TX-OUT-02 | Error before commit | Neither order nor outbox event exists |
| TX-OUT-03 | Publisher/broker unavailable | Outbox event remains pending; no event lost |
| TX-OUT-04 | Publish succeeds but marking sent fails | Retry may redeliver; consumer avoids duplicate business processing |
| TX-OUT-05 | Event sent and acknowledged | Outbox status updated properly |
| TX-OUT-06 | Invalid payload or unprocessable event | Error/parking status per policy; not silently deleted |

### 11.3. Key Assertions

- Order and outbox event commit together.
- Event contains accurate ID, version, and required data.
- Publisher does not mark as sent before protocol acknowledgement.
- Retries do not drop events.
- Consumers handle duplicate events safely.
- Error states are observable and investigable.

## 12. Sagas and Compensation

A saga coordinates a distributed workflow across multiple local transactions. Each step commits independently; if a later step fails, the system may execute compensating actions to bring the business into an acceptable state.

Example order placement:

1. Create order in `PENDING` status.
2. Reserve inventory.
3. Capture payment.
4. Confirm order.

If payment capture fails after reserving inventory, compensation may release the reservation and transition the order to `PAYMENT_FAILED` or `CANCELLED`.

### 12.1. Compensation Is Not Database Rollback

Rollback cancels uncommitted changes in a local transaction. Compensation is a new, separately committed business operation designed to offset effects that already occurred.

Example:

- Inventory reservation committed.
- Payment failed.
- System invokes `releaseReservation`.

This does not erase reservation history via rollback; it records a release event/entry according to business rules.

### 12.2. Testing Sagas

- Each successful step advances workflow state properly.
- Failures at each step trigger appropriate compensation.
- Compensation is invoked once or idempotently on retries.
- Failed compensations are recorded and can be retried/reconciled.
- Workflows are never marked complete while a required step remains unfinished.
- Intermediate states are explicitly represented and not mistaken for success.

### 12.3. Failure and Compensation Matrix

| Failure Point | Committed Effects | Expected Compensating Action |
|---|---|---|
| After creating order | Order `PENDING` | Cancel or hold pending per policy |
| After reserving inventory | Reservation exists | Release reservation |
| After capturing payment, before confirming order | Payment succeeded | Refund or resume completion per rules |
| Stock release compensation fails | Reservation still exists | Record state needing retry/reconciliation |

Expected results must derive from confirmed policy. Not every failure requires undoing all prior steps; some workflows may resume from a pending state.

## 13. Testing Idempotency and Retries

Retries are a common source of duplicate changes. Systems must define which operations are repeatable and how duplicate requests are identified.

### 13.1. Idempotency Keys

For an operation supporting idempotency keys:

- First call with key K: execute operation and store result.
- Resend same key K and same payload: return equivalent result or reference prior result.
- Same key K with different payload: reject conflict per contract.
- New key: treated as a new request per policy.

### 13.2. Retry Matrix

| Test | Retry Timing | What to Verify |
|---|---|---|
| TX-IDEM-01 | After success response | No second effect created with same key |
| TX-IDEM-02 | After timeout before outcome is known | Safe lookup or replay |
| TX-IDEM-03 | After commit but lost response | Only one business change persisted |
| TX-IDEM-04 | Same key, different payload | Rejected per contract |
| TX-IDEM-05 | Retry compensation | Does not release stock/refund twice |
| TX-IDEM-06 | Two concurrent requests with same key | Only one business outcome created |

### 13.3. Not All Errors Should Be Retried

Validation or business errors usually do not resolve on retry. Transient errors may retry with backoff. Ambiguous commit failures require lookup first or idempotency. Policies must depend on error type and operation contract.

## 14. Nested Transactions, Savepoints, and Rollback-Only

Frameworks may support nested transactions or propagation. However, "nested transactions" are not always independent database transactions nested inside an outer transaction.

Common mechanisms:

- **Join existing transaction:** inner function joins the currently open transaction.
- **New transaction:** inner function opens an independent transaction per config.
- **Savepoint/nested scope:** creates a partial rollback point within the current transaction.
- **Rollback-only:** marks the outer transaction to roll back on completion even if the exception was caught in an inner layer.

### 14.1. Testing Propagation

Verify:

- Does the inner function join the current transaction properly?
- Does an exception in the inner function mark rollback-only?
- Does catching the exception cause the outer transaction to commit unexpectedly?
- Does an inner independent transaction survive if the outer transaction rolls back, if semantics require it?
- Does a savepoint rollback preserve changes made before the savepoint?

### 14.2. Avoiding Misleading Behavior from Test Frameworks

Some test frameworks open a transaction per test and roll it back afterward. While convenient for isolating data, it can mask bugs where a service commits on its own or opens the wrong transaction. For tests verifying durability, explicitly manage test transactions and read back via an independent connection after the operation completes.

## 15. Isolation and Failures Under Concurrent Transactions

Commit/rollback cannot be fully tested while ignoring concurrent transactions. Isolation levels govern what one transaction can observe from another.

Key phenomena to understand:

- **Dirty read:** reading uncommitted data from another transaction.
- **Non-repeatable read:** reading the same row twice and seeing different values committed by another transaction.
- **Phantom read:** re-running the same predicate query and seeing a changed row set due to another transaction's commits.
- **Lost update:** one update overwrites another.
- **Write skew:** individual transactions satisfy their read predicates yet together violate an invariant.

Likelihood depends on the actual database and isolation level. Do not assume all databases at all isolation levels behave identically.

### 15.1. Lost Update Example

Initial balance is 1,000,000. Two transactions both read the balance, each subtracts 100,000, and writes 900,000. Without proper protection, the final balance may end up 900,000 instead of 800,000.

Tests must control interleaving:

1. T1 reads 1,000,000.
2. T2 reads 1,000,000.
3. T1 writes 900,000 and commits.
4. T2 writes 900,000 and commits.

Expected results depend on locking/versioning mechanisms: one transaction might retry, get rejected on conflict, or serialize so the final balance is 800,000. The contract must specify the behavior.

### 15.2. Testing Isolation

- Use two independent connections.
- Control ordering with barriers/latches instead of arbitrary sleeps.
- Record the isolation level.
- Create deterministic initial data.
- Check final state from a third connection or fresh transaction.
- Verify which transaction commits, rolls back, or receives a conflict.
- Repeat tests to detect concurrency flakiness.

## 16. Batch Operations and Partial Success

A batch API can be designed in two ways:

- **Atomic batch:** all items succeed or the entire batch rolls back.
- **Partial success:** each item is processed independently; the response reports per-item outcomes.

Do not assume batches are always atomic. Expected results must match the contract.

### 16.1. Example

Request includes three records A, B, C; record B is invalid.

| Policy | Expected Result |
|---|---|
| Atomic batch | Neither A, B, nor C is saved if one item fails the batch |
| Partial success | A and C may be saved; B is rejected; response details each outcome |

### 16.2. Tests to Cover

- All items valid.
- One invalid item at the start, middle, and end of the batch.
- Empty batch.
- An item with a duplicate ID.
- System error mid-batch processing.
- Timeout after some items were saved.
- Retrying the full batch.
- Size limits and result ordering.

For partial success, verify each item's exact state and ensure no out-of-contract cascading effects. For atomic batches, inject failure after writing several items and verify the entire transaction rolls back.

## 17. Commit and Rollback Failure Matrix

A matrix helps ensure critical failure points are covered by tests.

| ID | Failure Point | Expected Transaction State | Business Data After Test | Additional Checks |
|---|---|---|---|---|
| TX-01 | Failure before BEGIN | Not opened | Unchanged | No leaked connections/transactions |
| TX-02 | Failure after first write | Open then rolled back | Reverted to snapshot | Verify with fresh connection |
| TX-03 | Failure between writes | Open then rolled back | No partial changes | Check all related tables |
| TX-04 | Failure before COMMIT | Rolled back | No transaction changes | No external side effects emitted |
| TX-05 | Commit succeeds | Committed | All changes persist | Read back and verify relationships |
| TX-06 | Connection lost during commit | Outcome possibly unknown | Look up state | Do not retry blindly |
| TX-07 | Commit done, response lost | Committed | Changes exist once | Retry/idempotency |
| TX-08 | Post-commit event publish fails | DB committed | Outbox record pending or workflow pending | Publisher retry |
| TX-09 | Compensation fails | Earlier steps still committed | State requiring recovery/reconciliation | Retry compensation and alert |
| TX-10 | Rollback/cleanup fails | Connection possibly dirty | Prevent dirty connection returning to pool | Inspect pool and transaction state |

## 18. Test Design Process by Transaction Boundary

1. **Map business flow:** list writes, reads, and side effects in sequence.
2. **Mark transaction boundaries:** BEGIN, commit, rollback, savepoints, and independent transactions.
3. **Classify side effects:** same-transaction DB, other DB, broker, payment, email, or files.
4. **Write invariants:** define valid data state before and after operations.
5. **Identify failure points:** pre-write, mid-write, pre-commit, mid-commit, and post-commit.
6. **Choose failure injection:** induce deterministic errors at each point without polluting other tests.
7. **Verify commit/rollback:** read back from an appropriate connection and inspect all related data.
8. **Verify retry/compensation:** check duplicate effects, intermediate states, and recovery capability.
9. **Record evidence:** request ID, transaction ID, snapshots, logs, outbox/event IDs, and timestamps.
10. **Trace and regress:** link tests to requirements, transaction boundaries, and discovered defects.

## 19. Commit/Rollback Test Case Template

```markdown
## Test ID: TX-ROLL-03

- Requirement/Rule ID:
- Operation/API:
- Transaction boundary:
- Database/connection:
- Risk:

### Preconditions
- Initial data:
- Snapshot of related records:
- Inventory/balance/business state:
- Isolation configuration:

### Failure injection
- Failure point:
- Injection mechanism:
- Verification that prior writes executed:

### Expected result
- Transaction rollback or outcome per contract:
- Records that must not exist / remain unchanged:
- Records allowed to exist:
- Side effects that must not happen or require compensation:

### Assertions and evidence
- Re-read via fresh connection:
- Before/after snapshot comparison:
- Invariant checks:
- Request/transaction/correlation ID:
- Logs and evidence:
- Retry/recovery outcome:
```

## 20. Common Mistakes

**Checking only error responses.** An error response does not prove rollback completed. Re-read all related data after the transaction.

**Injecting failure before any changes occur.** The test cannot prove rollback if no write has executed. Pick a failure point after a confirmed modification.

**Re-reading with the same in-memory object.** The object may retain uncommitted values. Use a fresh repository/connection as appropriate.

**Assuming database rollback recalls emails or payments.** External side effects do not auto-roll back. Retry, outbox, or compensation mechanisms are required.

**Treating timeout as rollback.** The server may have committed while the response was lost. Look up via business key or idempotency key.

**Not checking connection state after rollback.** Faulty connections or dangling open transactions can return to the pool and contaminate subsequent requests.

**Not clarifying batch semantics.** Batches may be atomic or partial success. Expected results must match the contract.

**Ignoring retries and idempotency.** Retries can duplicate transactions, events, or refunds.

**Mocking the database in tests needing real transaction verification.** Mocks can assert `commit()`/`rollback()` calls but do not prove the database actually keeps or discards data properly. Integration tests against a real database or equivalent test instance are needed.

**Using sleep to control concurrency.** Sleep causes flaky tests. Use barriers, latches, or deterministic synchronization mechanisms.

## 21. Commit and Rollback Test Review Checklist

- Are transaction boundaries identified from the implementation and contract?
- Are in-transaction writes distinguished from out-of-transaction side effects?
- Are pre/post-operation data invariants explicitly documented?
- Are there tests for successful commit and reading back committed data?
- Is failure injected after at least one write to verify rollback?
- Are all related tables/records checked after rollback?
- Is connection/transaction cleanup verified?
- Are savepoints or propagation behaviors tested if used by the app?
- Are ambiguous commit outcomes and lost responses tested?
- Are retries idempotent per contract?
- Do outbox events commit alongside business data?
- Do consumers handle duplicate messages safely?
- Is compensation tested for both success and failure?
- Are atomic/partial-success batch semantics tested accurately?
- Are isolation and concurrency tested on high-risk operations?
- Does evidence capture transaction IDs, request IDs, and snapshots for traceability?

## 22. Self-Check Questions

1. How do commit and rollback differ?
2. Why does a response timeout not prove a transaction rolled back?
3. If an error occurs after inserting an order but before updating inventory in the same transaction, what data should remain after rollback?
4. Why can't a database rollback recall a sent email or a payment already processed by a provider?
5. What gap between database commit and event publishing does transactional outbox solve?
6. How does compensation differ from rollback?
7. How do you verify that rollback actually restored database state?
8. Why must batch tests clarify atomic vs. partial success?

**Suggested Answers:**

1. Commit confirms changes within a transaction; rollback discards uncommitted changes within the transaction's scope.
2. The server may have committed successfully while the response was lost on the way back to the client. A client cannot determine the outcome from a timeout alone.
3. If all writes belong to the same transaction and have not committed, the order and related changes in the transaction must vanish after rollback; inventory remains unchanged.
4. Because external systems outside the transaction do not participate in database rollback. Retries, reconciliation, or compensating actions per rules are required.
5. Outbox writes the business record and event in the same transaction, preventing event loss when the DB commits successfully but the publisher/broker temporarily fails.
6. Rollback cancels uncommitted changes in a transaction; compensation is a new, separately committed business operation to offset already-occurred effects.
7. Inject a failure after a write, confirm the failure fired, then read back through a fresh connection/transaction and compare before/after snapshots.
8. Because some batches require all-or-nothing success while others allow items to succeed independently. Expected results and rollbacks differ accordingly.

## 23. Key Takeaways on Commit, Rollback, and Partial Changes

- Commit confirms changes; rollback discards uncommitted changes in the current transaction.
- Atomicity protects only operations within the same transaction boundary.
- Failures before commit, failures during commit, and lost responses after commit are distinct scenarios.
- Response timeouts do not prove data was not committed; lookup and safe retries are required.
- Rollback tests must inject failure after at least one write and read back via an appropriate connection.
- Check all invariants and related records, not just status or a single table.
- Emails, payments, messages, and external services do not automatically roll back with the database.
- Outbox helps coordinate commits and publishing; consumers must still handle duplicates.
- Saga compensation is a separate compensating action, not a rollback of the old transaction.
- Test idempotency, batch semantics, isolation, concurrency, and cleanup at high-risk boundaries.
- Save transaction IDs, request IDs, snapshots, and failure points so results remain reproducible and traceable.
