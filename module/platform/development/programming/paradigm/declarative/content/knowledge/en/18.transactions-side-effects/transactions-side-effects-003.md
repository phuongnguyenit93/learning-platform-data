# Transaction Boundaries and Outcomes When a Step Fails

A business operation often comprises multiple related steps: validating an order, reserving inventory, recording payment, updating status, and sending notifications. If an intermediate step fails, the system must determine which changes are kept, which must be undone, and what state requires follow-up handling.

A **transaction boundary** defines the group of operations treated as a consistent unit. Within a database transaction, changes belonging to the transaction are committed together or rolled back according to DBMS semantics. Yet a business process often spans multiple resources: databases, message brokers, payment services, email, or warehouse systems. These resources typically do not share a single local transaction.

Therefore, transaction design must answer three questions: where is the atomic boundary, what happens when each step fails, and how does the system recover state when not every effect can be rolled back? This is central to declarative programming: we specify which states are observable after success or failure, then choose transactions, compensation, retries, and event-emission mechanisms to uphold that contract.

## 1. A transaction is a unit of work with a consistent outcome

Suppose we transfer 100,000 VND from account A to account B. The business flow requires:

1. Debiting account A.
2. Crediting account B.
3. Recording the transfer transaction.

If steps 1 and 2 succeed while step 3 fails, the system may have altered balances without a transfer history record. If step 1 succeeds and step 2 fails, funds could disappear from the source account without reaching the target account.

A transaction groups related updates into one unit:

```sql
BEGIN;

UPDATE account
SET balance = balance - :amount
WHERE account_id = :source_id
  AND balance >= :amount;

-- Application verifies that exactly one row was updated.

UPDATE account
SET balance = balance + :amount
WHERE account_id = :target_id;

-- Application verifies that exactly one row was updated.

INSERT INTO transfer(transfer_id, source_id, target_id, amount)
VALUES (:transfer_id, :source_id, :target_id, :amount);

COMMIT;
```

If any step fails its condition, the application must roll back instead of committing partially. This is an SQL sketch; placeholder syntax depends on the driver and DBMS. JDBC typically uses `?`, PostgreSQL protocol uses `$1`, `$2`; named parameters like `:amount` are usually provided by frameworks or query builders.

Before executing, the business contract must also confirm `amount > 0`, both accounts exist, source differs from target, and both accounts use the same currency or follow explicit conversion rules. The illustrative SQL does not replace those checks.

Transactions do not understand business semantics on their own. They only protect operations actually enlisted in the same transaction. The application must still verify affected row counts, confirm valid source/target accounts, and ensure every required statement executes within the proper transaction.

## 2. ACID and what transactions guarantee

Database transactions are commonly described via the four ACID properties:

| Property | Meaning | Design question |
|---|---|---|
| Atomicity | Changes in a transaction are applied as a single unit | If the third step fails, are the first two undone? |
| Consistency | A transaction moves data from one valid state to another under enforced constraints | Which invariants must hold before and after commit? |
| Isolation | Concurrent transactions must not observe each other beyond the chosen isolation level | Can two requests booking the same seat both succeed? |
| Durability | Once commit is confirmed, changes persist per DBMS and storage guarantees | After a restart, do committed results survive? |

ACID applies within the transaction scope managed by the DBMS. It does not automatically encompass sending emails, calling payment APIs, or publishing messages to another broker. Ensuring consistency across multiple resources requires a distributed transaction architecture or a coordination workflow such as outbox/saga.

### 2.1. Consistency depends on declared invariants

A DBMS can enforce `NOT NULL`, `CHECK`, `UNIQUE`, foreign keys, and other constraints. Still, a transaction can commit invalid business state if critical conditions are not modeled or checked.

For instance, a balance-debit transaction can commit a negative balance if neither `balance >= amount` nor `CHECK (balance >= 0)` exists. Transactions define the execution unit; constraints and business logic define which states are valid.

### 2.2. Isolation does not mean all transactions execute sequentially

Transactions can run concurrently. Isolation levels dictate which anomalies are observable. Certain invariants require unique constraints, row locks, optimistic locking, or serializable transactions. Never assume `BEGIN` alone prevents race conditions.

## 3. Where does the transaction boundary lie?

A transaction boundary should cover precisely the changes that must succeed or fail together. If the boundary is too narrow, data may commit partially. If too wide, the transaction holds locks longer, increases contention, and rolls back excessive unrelated work.

For example, order creation can be split into:

```text
Transaction A — record order:
  validate loaded data
  create order
  create order lines
  write outbox event
  commit

After commit:
  publisher dispatches event
  consumer handles stock reservation or shipping
```

If creating the order and writing the outbox must coexist, they belong in the same database transaction. Sending messages to the broker usually occurs after commit because brokers typically do not participate in the database's local transaction.

### 3.1. Transaction boundaries do not necessarily match method boundaries

One method may call several others and share a single transaction. Conversely, a method may call a non-transactional service or start a separate transaction. The actual boundary is governed by the transaction manager, connection/session, and propagation policy—not solely by method braces.

During code review, trace the path from entry point to storage operations and identify where transactions begin, commit, or roll back. Inspect internal calls, async invocations, and callbacks too, as they can alter execution context.

### 3.2. Keep transactions short

Avoid network calls, waiting on users, heavy file processing, or sleeps while holding a database transaction open unless necessary. Such operations prolong lock duration, increase timeout risk, and reduce throughput.

A good pattern is performing side-effect-free calculations beforehand, opening a transaction to read/write state requiring atomicity, committing early, and then executing out-of-database work via durable mechanisms like outbox or job queues.

## 4. Lifecycle: begin, commit, and rollback

A local transaction typically has these conceptual states:

```mermaid
stateDiagram-v2
    [*] --> Active
    Active --> Committed: all steps valid and commit succeeds
    Active --> RolledBack: error or rollback requested
    Active --> Failed: connection/DBMS error
    Failed --> RolledBack: rollback/cleanup succeeds
    Committed --> [*]
    RolledBack --> [*]
```

In practice, applications must also handle uncertain commit outcomes—for example, losing the connection right after sending commit. This is an ambiguous state for the caller: the transaction may have committed in the database even though the client never received a reply.

### 4.1. Commit

Commit instructs the DBMS to finalize changes belonging to the transaction. Once committed successfully, the transaction ends and changes become persisted state under the system's durability guarantees.

Do not report success to the caller before commit is confirmed if the API contract requires durable data. Reporting early risks telling the caller it succeeded while the transaction subsequently fails.

### 4.2. Rollback

Rollback instructs the DBMS to discard uncommitted changes within the transaction. Rollback does not undo effects that already happened outside the transaction—such as sent emails, files written to a shared directory, or requests accepted by external APIs.

Some DBMS operations have distinct semantics. For instance, sequences in PostgreSQL are not rolled back with transactions; consuming a sequence value can leave gaps. Thus, do not assume rollback restores all auxiliary DBMS state exactly as before.

### 4.3. Rollback-only

A transaction framework can mark the current transaction as rollback-only. Then, even if outer code continues without throwing an exception, the transaction cannot commit successfully. This commonly happens when a participating transaction fails and marks rollback-only, or when code explicitly requests rollback.

Callers must understand this state and not treat a normal method return as proof that the transaction committed.

## 5. What happens when each step fails?

Build an outcome matrix by failure point instead of merely writing "it rolls back."

| Failure point | Database state | External state | Required action |
|---|---|---|---|
| Validation before transaction | Unchanged | Unchanged | Return input error |
| After first row write, before commit | Uncommitted; entire transaction rolls back | Unchanged if no external calls made | Roll back |
| Constraint failure on mid-transaction statement | Transaction may enter error state depending on DBMS | Unchanged if no external calls made | Roll back transaction and map error |
| Commit succeeds, response lost | Committed | Uncertain if post-commit steps ran | Look up by request/idempotency key |
| Post-commit message send fails | Database committed | Message not sent | Retry from outbox or durable state |
| Email sent successfully, later step fails | Database may roll back or commit per design | Email already sent | Cannot recall email; need compensation or acceptance |
| Consumer processes message then crashes before ack | Consumer may have committed | Broker may redeliver message | Consumer must be idempotent |

This matrix shows "failure" has multiple meanings. A pre-commit error can be rolled back; a post-commit error cannot revert an earlier transaction to uncommitted state. An external effect that has completed does not vanish when the database rolls back.

## 6. Exceptions and rollback in Java/Spring

In Spring, `@Transactional` typically uses a proxy/interceptor to start a transaction before invoking the target method and commit or roll back when the method exits.

```java
@Service
public class TransferService {
    private final AccountRepository accounts;
    private final TransferRepository transfers;

    public TransferService(
            AccountRepository accounts,
            TransferRepository transfers) {
        this.accounts = accounts;
        this.transfers = transfers;
    }

    @Transactional
    public void transfer(long sourceId, long targetId, BigDecimal amount) {
        Account source = accounts.findForUpdate(sourceId)
            .orElseThrow(() -> new AccountNotFoundException(sourceId));
        Account target = accounts.findForUpdate(targetId)
            .orElseThrow(() -> new AccountNotFoundException(targetId));

        source.debit(amount);
        target.credit(amount);
        transfers.save(Transfer.create(sourceId, targetId, amount));
    }
}
```

This example illustrates a transaction boundary around a business operation. Repositories must actually share the same transaction manager/transactional resource; `findForUpdate` is an illustrative name, not a standard API on all repositories. Domain logic must still validate amounts, currency, authorization, and invariants.

### 6.1. RuntimeException and checked exceptions

Under common Spring declarative transaction defaults, `RuntimeException` and `Error` trigger rollback; checked exceptions do not automatically roll back unless configured with an appropriate rollback rule. One can declare:

```java
@Transactional(rollbackFor = IOException.class)
public void importData(InputStream input) throws IOException {
    // read and write data
}
```

Rollback rules depend on framework version and configuration; verify the exact Spring version in use. If an exception is caught and not rethrown, the interceptor may not know the operation needs rollback; decide explicitly whether to continue, mark rollback-only, or translate the error into a business result.

### 6.2. Catching an exception does not mean the transaction rolled back

```java
@Transactional
public void process() {
    try {
        repository.write();
        remoteCall();
    } catch (RemoteException ex) {
        log.warn("Remote step failed", ex);
        // Without rethrowing or marking rollback-only,
        // the transaction may proceed to commit.
    }
}
```

The code above may commit the database write even when `remoteCall()` fails. That might be intentional if the remote step is best-effort; if the contract requires all steps to succeed together, this handling is wrong.

Explicitly define which errors trigger rollback, which are retried, which record a pending state, and which can be ignored.

### 6.3. Self-invocation and proxy call paths

In proxy-based Spring AOP, calling a `@Transactional` method from another method within the same object usually bypasses the proxy. Thus, the annotation on the internally called method may not start a new transaction or apply propagation as expected.

Placing transaction boundaries on public service methods invoked through a bean proxy or extracting operations into separate beans clarifies boundaries. AspectJ weaving and other mechanisms have their own semantics.

## 7. Propagation: joining or opening a new transaction?

In Spring, propagation describes how a transactional method interacts with an existing transaction. Common modes:

| Propagation | Conceptual behavior | Cases to consider |
|---|---|---|
| `REQUIRED` | Join existing transaction; create a new one if none exists | Common default for a business unit of work |
| `REQUIRES_NEW` | Suspend existing transaction and open an independent transaction | Writing audits or status needing independent commit, while understanding consequences if outer transaction rolls back |
| `SUPPORTS` | Join if present; otherwise run non-transactionally | Read operations that can work in either context |
| `MANDATORY` | Require caller to already have a transaction | Guarding internal APIs valid only inside a transaction |
| `NOT_SUPPORTED` | Suspend existing transaction and run non-transactionally | Tasks that should not hold an outer transaction |
| `NEVER` | Reject if a transaction is currently active | Ensuring an operation never runs inside a transaction |
| `NESTED` | Use nested transaction/savepoint if supported by transaction manager | Partial work can roll back to a savepoint |

Propagation does not automatically turn multiple services into a distributed transaction. `REQUIRES_NEW` normally still uses the same transaction manager and local resource; it only separates commit/rollback scope per the manager's semantics.

### 7.1. REQUIRES_NEW can persist data even if the outer transaction rolls back

Suppose an outer transaction creates an order, then calls an audit method with `REQUIRES_NEW`. The audit commits independently. If the outer transaction later rolls back, the audit record remains.

This is useful when audits must capture failed attempts, yet can leave a record referencing an order that was never committed. The audit contract must clarify that the record logs an *attempt* or *request*, rather than asserting the order exists.

### 7.2. NESTED is not the same as REQUIRES_NEW

Nested transactions typically use savepoints within the current physical transaction if supported by the manager. Rolling back the nested scope reverts to the savepoint; committing the nested scope does not necessarily commit the outer transaction. If the outer transaction rolls back, logically "committed" nested changes are still rolled back with the physical transaction.

## 8. Side effects outside database transactions

The following actions are typically not automatically rolled back when a database transaction rolls back:

- Sending email or SMS.
- Calling a payment API.
- Publishing a message to a non-transactional broker.
- Writing files to a filesystem or object storage.
- Sending webhooks.
- Provisioning resources via cloud APIs.
- Calling another service to mutate state.

Dangerous example:

```java
@Transactional
public void placeOrder(CreateOrderCommand command) {
    Order order = orders.save(Order.create(command));
    paymentGateway.charge(order.total());
    inventory.reserve(order.lines());
}
```

If payment succeeds but inventory reservation fails, the database transaction can roll back the order while the payment remains charged. The user is charged without an order being saved.

Putting HTTP calls inside a transaction also prolongs connection and lock hold times. Even though the transaction manager can roll back the database, it cannot cancel a request already accepted by the payment service.

## 9. Choosing how to handle side effects

No single strategy fits every side effect. Classify them by business requirements:

| Effect type | Common strategy | Limitations |
|---|---|---|
| Can be deferred until after commit | After-commit callback or outbox | In-memory callbacks can be lost if process dies |
| Needs durable event emission alongside data | Transactional outbox | Publisher/consumer still need retries and deduplication |
| Can be undone by reverse business action | Saga compensation | Compensation is not atomic rollback and can fail |
| Can be safely re-sent | Retry with idempotency key | Must guard against duplicates at producer/consumer or target service |
| Irreversible, can only notify | Record failure state and support/reconciliation workflow | Must design partial states explicitly |

Before calling an external service, ask: if the next step fails, is there a way to reverse this effect? If not, defer it until after commit or persist a durable job for later execution.

## 10. After-commit callbacks and their limitations

A simple approach invokes side effects only after the transaction commits successfully. In Spring, one can use transaction synchronization or an event listener in the `AFTER_COMMIT` phase.

```java
@Component
public class OrderListener {
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onOrderCreated(OrderCreated event) {
        notificationService.notifyCustomer(event.orderId());
    }
}
```

With appropriate default settings, the listener runs only after the transaction commits. If the transaction rolls back, the `AFTER_COMMIT` listener is not invoked.

The event must be published within an active transaction. By default, without an active transaction, a transactional listener is not called; `fallbackExecution` changes this behavior, but should only be enabled when running outside a transaction genuinely fits the contract. If the listener needs to write additional data post-commit, explicitly start a new transaction when needed; do not assume the just-committed transaction can accept further committed writes.

However, callbacks do not guarantee durable delivery. If the process crashes after commit before the callback runs, or if the callback fails without persisted retry state, the notification can be lost. For critical events that must not be lost after commit, transactional outbox is usually more appropriate.

## 11. Transactional outbox: binding events to commits

An outbox stores events to emit in the same database and same transaction as business data.

```sql
BEGIN;

INSERT INTO orders(order_id, customer_id, status)
VALUES (:order_id, :customer_id, 'CREATED');

INSERT INTO outbox(event_id, aggregate_id, event_type, payload, created_at)
VALUES (:event_id, :order_id, 'OrderCreated', :payload, CURRENT_TIMESTAMP);

COMMIT;
```

If the transaction rolls back, neither the order nor the outbox event exists. If commit succeeds, the event is durably persisted with the business data. A background publisher reads the outbox and sends messages to the broker.

```mermaid
flowchart TD
    A[Order creation request] --> B[Database transaction]
    B --> C[Insert order]
    C --> D[Insert outbox event]
    D --> E{Commit?}
    E -->|Rollback| F[No order and no event]
    E -->|Commit| G[Order and event persisted]
    G --> H[Outbox publisher]
    H --> I[Message broker]
    I --> J[Idempotent consumer]
```

### 11.1. Publishers can send duplicates

A publisher may send a message successfully and crash before marking the outbox row as sent. Upon restart, it resends the same event. This is normal behavior under *at-least-once delivery*.

Consumers should store processed `event_id` values or use a unique business key to detect duplicates. Marking an event processed and updating consumer data should occur within the consumer's same transaction.

### 11.2. Outbox does not create end-to-end exactly-once delivery

Outbox couples event creation with the database commit, yet broker delivery and consumer processing can still duplicate. Systems typically achieve at-least-once semantics plus idempotent processing, rather than assuming messages appear strictly once.

## 12. Sagas and compensation

When a business flow spans multiple services that do not share a transaction, it can be modeled as a saga: a sequence of local transactions, where each step may have a *compensating action* if a subsequent step fails.

Trip booking example:

1. Reserve flight ticket.
2. Book hotel room.
3. Charge payment.
4. Confirm trip.

If hotel booking fails after reserving the flight, the system can invoke a compensating action to cancel the flight hold. If payment fails after holding both flight and room, the system can cancel both or transition to a manual handling state.

```mermaid
flowchart TD
    A[Reserve flight] --> B[Book hotel]
    B --> C[Charge payment]
    C --> D[Confirm]
    B -->|Fail| E[Cancel flight hold]
    C -->|Fail| F[Cancel hotel]
    F --> G[Cancel flight hold]
    E --> H[Compensation complete]
    G --> H
```

This diagram illustrates only a simple flow. Real sagas must persist step states, handle retries, timeouts, duplicate messages, and branches where compensation fails.

### 12.1. Compensation is not rollback

A database transaction rollback discards uncommitted changes within an atomic scope. Compensation is a new business operation intended to mitigate or reverse the effect of an earlier step.

For instance, refunding does not delete charge history; it creates a new refund transaction. Canceling a ticket may incur fees; deleting an already-sent email is impossible. Thus, compensation does not guarantee returning the system to its exact initial state.

### 12.2. Compensation can also fail

A ticket-cancellation API can time out or a partner service may be unavailable. A saga must record `COMPENSATION_PENDING`, apply bounded retries, raise alerts, and provide intervention procedures when thresholds are exceeded. Never mark a saga complete simply because a compensation request was sent.

## 13. Retries, idempotency, and unknown outcomes

A request timeout does not prove the external operation failed. The server may have processed and committed it, with the response lost in transit. If the caller resends a payment-creation command, the system could create two charges.

A common strategy uses an idempotency key:

```text
POST /payments
Idempotency-Key: 7c6d...

{
  "orderId": "ORD-1042",
  "amount": 250000
}
```

The service receives the key, binds it to the canonicalized request, and stores the outcome. If it receives the same key and same content again, it returns the recorded result instead of repeating the side effect. If the key matches but the payload differs, the service rejects the conflict.

### 13.1. Retries are safe only under clear conditions

Before retrying, determine:

- Is the error transient or permanent?
- Do we know for certain the prior attempt was not applied?
- Does the target API support idempotency?
- Could retrying duplicate side effects?
- Are backoff and jitter present to avoid synchronized load spikes?
- Are there retry limits and dead-letter/escalation paths?

Do not retry every exception. Validation, authorization, or business-state errors generally cannot be resolved by immediate retry. Retrying a database transaction after a serialization failure must also re-run the entire logical unit on fresh data, not just replay the last SQL statement.

### 13.2. Consumer-side idempotency

Consumers can maintain an inbox/deduplication table with a unique `event_id` key. Within the same transaction, the consumer checks whether the event was already processed, applies business updates, and records the event. If the message is redelivered, the unique constraint prevents applying the same event twice.

## 14. Distributed transactions and two-phase commit

Some systems support distributed transactions via a coordinator and the two-phase commit (2PC) protocol. Conceptual model:

1. **Prepare:** the coordinator asks participants to prepare to commit and retain necessary state.
2. **Commit/Abort:** if all participants report ready, the coordinator instructs commit; if any participant refuses, the coordinator instructs abort.

2PC can provide atomic commit across participating resource managers, but increases complexity, resource hold times, and reliance on coordinator/recovery logs. Under certain failures, participants may have to wait for a final decision.

If the coordinator fails after participants have prepared but before receiving the final decision, some participants may hold locks while waiting for recovery/decision logs. This is one reason 2PC can impact availability during coordinator or network outages.

Not every HTTP API, email provider, or message broker participates in XA/2PC. Do not assume `@Transactional` spans multiple services just because calls sit in the same method.

In microservices architectures, sagas and outbox are commonly chosen because services keep local transactions and coordinate via messages. The choice depends on consistency requirements, latency, compensability, and acceptable operational complexity.

## 15. Isolation, locks, and business boundaries

Transaction boundaries define the group of changes; isolation and locking determine how competing transactions interact. Both aspects must be designed together.

Example of two requests reserving the same seat:

```sql
UPDATE seat
SET status = 'HELD', held_by = :customer_id
WHERE seat_id = :seat_id
  AND status = 'AVAILABLE';
```

If one row is updated, the request acquired the seat. If zero rows are updated, the seat is no longer available or does not exist. Conditional statements and appropriate constraints decide at write time rather than relying solely on an earlier read.

For more complex operations, `SELECT ... FOR UPDATE`, optimistic versioning, or serializable transactions may be needed. Understand deadlocks, lock timeouts, and retry policies. Do not hold transactions open while waiting for user confirmation or external services.

## 16. Business states when actions cannot be undone

A multi-service workflow does not always end in merely `SUCCESS` or `FAILED`. Intermediate states may be required:

| State | Meaning |
|---|---|
| `PENDING` | Request received, main steps not yet finished |
| `PROCESSING` | One or more steps currently running |
| `SUCCEEDED` | Mandatory steps completed |
| `FAILED` | Failed and no longer auto-retrying |
| `COMPENSATING` | Running compensating actions |
| `COMPENSATION_PENDING` | Needs retry or intervention for compensating action |
| `PARTIALLY_COMPLETED` | Some effects occurred and cannot be fully reversed automatically |
| `REQUIRES_RECONCILIATION` | Needs reconciliation with external system to determine final outcome |

State must be persisted durably if workflows must resume after process restarts. An explicit state machine prevents reporting `FAILED` when funds were charged, or reporting `SUCCEEDED` before a consumer confirmed message processing.

## 17. Observing and reconciling transactions

For local transactions, logs should reveal when transactions start, commit, roll back, or fail due to constraints/timeouts. For sagas/outbox, each step and their relationships must be tracked.

Useful observability fields:

- Correlation ID or business operation ID.
- Transaction/saga ID and idempotency key (masked or hashed per policy).
- Current step and before/after state.
- Retry count, next retry timestamp, and reason.
- Outbox event ID, publish status, and consumer acknowledgement.
- Which compensations ran, succeeded, or remain pending.
- Lock wait duration, deadlocks, timeouts, and serialization retries.

Do not log card numbers, secrets, tokens, or sensitive payloads. Metrics should distinguish input errors, transient failures, conflicts, rollbacks, pending compensations, and reconciliation failures.

### 17.1. Reconciliation

When an external service's outcome is unclear, run a reconciliation workflow using operation ID, idempotency key, or transaction reference. For example, after a payment gateway timeout, query charge status by idempotency key before issuing a new charge command.

Reconciliation must not infer success/failure from timeouts alone. It must query an authoritative source or apply explicit business rules when status remains unknown.

## 18. Testing boundaries and failure outcomes

Tests covering only the happy path are insufficient for multi-step workflows. Simulate failures at every boundary and verify observable state.

| Scenario | What to verify |
|---|---|
| First step fails | No out-of-contract partial data |
| Second step fails before commit | Database rolls back changes in transaction |
| Constraint violated | Invalid data is not committed; error is mapped properly |
| Commit succeeds but response lost | Retry creates no duplicate transaction |
| Publisher crashes after broker accepts message | Event may be resent, but consumer does not apply twice |
| Consumer crashes before commit | Message is retried and processed properly |
| Consumer commits then crashes before ack | Redelivery creates no duplicate side effects |
| Compensation fails | Saga persists pending state and has retry/escalation |
| Serialization failure | Entire transaction is retried per policy |
| Two competing requests | Invariants remain true after both complete |

### 18.1. Fault injection

Actively inject timeouts, exceptions, dropped connections, broker unavailability, or process restarts at specific points. Fault injection tests rare states with major consequences.

Tests should use real databases/brokers or compatible containers for critical semantics. Mocks help test orchestration logic, but do not prove DBMS transactions, locks, isolation, or constraints behave as expected.

### 18.2. Testing idempotency

Send the same command or event multiple times and verify:

- Only one business outcome is created.
- Returned results remain consistent across attempts.
- No duplicate side effects occur.
- Different payloads reusing the same key are rejected.
- Retries after restart still recognize the processed operation.

## 19. Checklist for transaction boundaries and failure semantics

1. Which business unit of work must commit or roll back together?
2. At which method/service/repository does the transaction begin and end?
3. Do all database operations requiring atomicity share the same transaction manager and resource?
4. How can each step fail: validation, constraint, timeout, deadlock, dropped connection, or external service error?
5. For each failure point, what are the database state and external state?
6. Which exceptions trigger rollback; which are handled as business outcomes?
7. Are any checked exceptions or caught exceptions letting transactions commit unintentionally?
8. Does `REQUIRED`, `REQUIRES_NEW`, or `NESTED` propagation match the contract?
9. Are there out-of-transaction side effects; can they be deferred past commit or written to an outbox?
10. If external calls fail after database commit, what is the retry/compensation workflow?
11. Are idempotency keys present for commands, publishers, and consumers?
12. Can compensation fail or reverse only partially?
13. Are durable intermediate states and reconciliation required?
14. Are isolation, locking, and transaction duration suited to concurrency levels?
15. Have faults been injected at every step and post-restart states verified?

Transaction boundaries define which changes are protected as a unit; failure semantics define which states are retained, rolled back, or compensated when a step fails. For updates within the same database, transactions and constraints protect atomicity and invariants. For external side effects, outbox, idempotency, sagas, or reconciliation are needed depending on reversibility. When success, failure, and partial states are explicitly specified, systems recover predictably rather than leaving ambiguous outcomes after failure.
