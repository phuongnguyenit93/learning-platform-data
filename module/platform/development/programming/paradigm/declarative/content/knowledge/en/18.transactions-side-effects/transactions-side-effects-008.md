# Atomic Execution, Partial Success, and Compensating Actions

In **Declarative Programming**, we describe the desired state and conditions that must hold, while a transaction manager, database, or workflow engine orchestrates execution. When an operation updates only a single database, a transaction can provide atomicity: either all changes commit, or all changes in the transaction roll back. However, real business processes often span multiple systems and create side effects such as calling payment gateways, sending emails, booking shipping, or emitting events. Those side effects typically sit outside the database's transaction.

Therefore, three concepts must be distinguished:

- **Atomicity:** changes belonging to a transaction commit together or roll back together.
- **Partial success:** some steps or items complete while remaining ones fail or stay pending.
- **Compensating action:** a new business action intended to mitigate or reverse the effect of a completed step—for example, issuing a refund after capturing payment.

A compensating action does not turn back time and is not a technical rollback of an earlier transaction. It creates a new state transition to move the overall process into an acceptable business state.

## 1. What does a transaction guarantee?

A transaction is a unit of work managed as a consistent block. In relational databases, transactions are commonly described through the four ACID properties:

| Property | Meaning |
|---|---|
| Atomicity | Changes in the transaction commit together or roll back together |
| Consistency | The transaction transitions data from one valid state to another per enforced invariants |
| Isolation | Concurrent transactions are isolated per the selected isolation level |
| Durability | Once committed successfully, data persists per the database's guarantees |

ACID does not mean all operations across an entire application automatically become one transaction. Guarantee scope depends on resources managed by and enlisted in the transaction manager.

For example, transferring money between two accounts in the same database must debit the source account and credit the destination account. If only one update is saved, overall system balances are wrong. Both updates must belong to the same transaction.

~~~sql
BEGIN;

UPDATE account
SET balance = balance - 100
WHERE account_id = 101
  AND balance >= 100;

-- Application checks that affected row count is exactly one.
-- Otherwise abort the transaction because account does not exist or funds are insufficient.

UPDATE account
SET balance = balance + 100
WHERE account_id = 202;

-- Application also verifies destination account updated exactly one row.

COMMIT;
~~~

If a condition fails, the application raises an error and the transaction rolls back. Both balances remain unchanged. This example omits row-count checks and error handling to focus on the atomic boundary; in real code, never commit if either `UPDATE` fails to affect the expected record.

### Atomicity does not automatically enforce all invariants

A transaction can be atomic yet write invalid data if business logic is wrong. For instance, a transaction meant to transfer 100 units that mistakenly credits 1,000 units can still commit atomically. Atomicity protects all-or-nothing integrity of grouped changes, while invariants such as non-negative balances, unique order codes, or valid states must be expressed via:

- Conditions inside update statements.
- Constraints like `NOT NULL`, `CHECK`, `UNIQUE`, and foreign keys.
- Locks or concurrency control mechanisms when required.
- Business validation in the application/domain layer.

Do not read a balance, validate it in Java, and then update in a separate statement when requests can run concurrently. Conditions like `balance >= 100` inside `UPDATE` or proper locking let the database enforce checks at mutation time.

## 2. Transaction boundaries and external side effects

A database transaction can span multiple SQL statements, yet normally excludes an HTTP request to a payment service, sending an email, or calling an external message broker.

Consider an order placement workflow:

1. Create the order in the database.
2. Reserve stock in the inventory system.
3. Ask the payment gateway to authorize or capture funds.
4. Create a shipping request.
5. Send a confirmation email.

If step 4 fails, the order service's database can roll back its local transaction. However, the stock hold in inventory or the payment captured by the gateway does not automatically reverse.

~~~mermaid
flowchart TD
    A[Place order] --> B[Order transaction]
    B --> C[Commit order]
    C --> D[Reserve stock in warehouse]
    D --> E[Payment]
    E --> F[Shipping]
    F --> G[Send confirmation]
    F -->|Error| H[Compensation workflow]
    H --> I[Release stock or refund]
~~~

### Why avoid holding database transactions during network calls?

A seemingly simple design opens a transaction, calls the payment service, calls inventory, sends email, and only then commits. This causes several problems:

- Database connections and locks are held throughout network wait times.
- One slow service lengthens transactions and degrades concurrency.
- Timeouts do not tell whether the remote system executed the action.
- Database rollback cannot delete sent emails or auto-refund at a payment gateway.
- An external service can succeed while the client sees a timeout.

Keep local transactions short, commit necessary state, and coordinate external side effects with a recoverable workflow.

### Are distributed transactions the answer?

Some systems support distributed transactions, such as XA/two-phase commit, where multiple resource managers participate in one transaction coordinated by a coordinator. This can provide atomic commit across compatible resources, yet requires system support, complex configuration, a coordinator, and handling in-doubt states. HTTP APIs, email, and many SaaS services do not participate in XA that way.

For long-running workflows across independent services, systems commonly use Sagas, outbox, and compensating actions to manage partial success. These techniques deliver workflow-level eventual consistency rather than forcing all services into one ACID transaction.

## 3. Declaring transactions in Spring

Spring lets applications declare transaction boundaries using `@Transactional`. Code declares which methods require a transaction; the transaction manager handles begin, commit, or rollback around method calls.

~~~java
@Service
public class TransferService {

    private final AccountRepository accounts;

    public TransferService(AccountRepository accounts) {
        this.accounts = accounts;
    }

    @Transactional
    public void transfer(long fromId, long toId, BigDecimal amount) {
        int debited = accounts.debitIfSufficient(fromId, amount);
        if (debited != 1) {
            throw new InsufficientFundsException();
        }

        int credited = accounts.credit(toId, amount);
        if (credited != 1) {
            throw new AccountNotFoundException(toId);
        }
    }
}
~~~

This is an illustrative example. Both repository methods must run under the same transaction manager and transaction context. If the second update fails and the exception rolls back the transaction, the first debit also rolls back.

### How does Spring execute `@Transactional`?

In common proxy configurations:

1. Caller invokes the method through a Spring proxy.
2. The transaction interceptor reads `@Transactional` metadata.
3. The transaction manager begins or joins a transaction per propagation settings.
4. The business method executes.
5. If the method exits normally, the transaction commits.
6. If an exception matches the rollback policy, the transaction rolls back.

Annotations declare policy. They do not turn every method call into a transaction and do not start transactions for operations outside enlisted resources.

### Default rollback rules

Under standard Spring transaction defaults, `RuntimeException` and `Error` trigger rollback; checked exceptions do not automatically roll back unless configured otherwise. Policies can be declared explicitly:

~~~java
@Transactional(rollbackFor = Exception.class)
public void processPayment(PaymentCommand command) throws Exception {
    // Database updates belonging to this transaction.
}
~~~

`noRollbackFor` can exempt exceptions known not to require rollback, though use caution since the database can commit while callers receive exceptions.

If a method catches and swallows an exception and returns normally, the interceptor may commit the transaction. When rollback is required, let an appropriate exception propagate or mark the transaction rollback-only via the proper API. Never log an error and proceed as if the operation succeeded.

### Proxies and self-invocation

In proxy mode, external calls passing through the proxy trigger the interceptor. If a method in the same class calls another directly via `this.otherMethod()`, internal calls usually bypass the proxy and `@Transactional` on the called method does not activate as expected.

Example:

~~~java
@Service
public class ImportService {

    public void importAll() {
        importOne(); // Self-invocation: bypasses proxy.
    }

    @Transactional
    public void importOne() {
        // Readers might assume this method always has a transaction,
        // yet internal calls do not trigger the transaction proxy.
    }
}
~~~

Place transactions on outer methods invoked through proxies, extract separately bounded work into another bean, or use appropriate weaving. A clean design lets public application-service methods represent use cases and carry `@Transactional`.

### Propagation changes work boundaries

Common propagation modes:

| Propagation | Conceptual behavior | Implications to note |
|---|---|---|
| `REQUIRED` | Join existing transaction or start a new one | Common default; multiple methods share one transaction |
| `REQUIRES_NEW` | Suspend current transaction and start an independent one | Inner transaction can commit even if outer transaction rolls back |
| `NESTED` | Use nested transaction/savepoint if supported by transaction manager | Rolling back nested scope need not roll back entire outer transaction |
| `SUPPORTS` | Join transaction if present; otherwise run without one | Behavior depends on caller |
| `NOT_SUPPORTED` | Suspend current transaction and run without one | Operation sits outside outer transaction |

`REQUIRES_NEW` is often useful for audits or independent logging, yet can intentionally create partial success: the audit record commits even when main business work rolls back. Ensure that matches actual requirements.

### Isolation and concurrency

Isolation determines how concurrent transactions observe and affect each other. Common levels include `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE`, though exact behavior depends on the database. Higher isolation reduces certain anomalies while raising locking, contention, or serialization failures.

If an invariant is "never oversell inventory," use conditional `UPDATE`, optimistic locking with versions, pessimistic locks, or suitable constraints. Never assume `@Transactional` alone prevents all race conditions.

`readOnly = true` is metadata/a hint to the transaction manager or provider; it is not a universal guarantee that writes cannot occur. Use it for read transactions where appropriate while keeping database permissions and constraints where needed.

## 4. Where does partial success arise?

A properly designed local transaction should not commit half its statements and roll back the other half. Partial success normally arises when a business process spans multiple transactions or independent resources.

Consider a batch import of 100 records:

- If the whole batch shares one transaction, an error on record 100 can roll back all 100.
- If each record runs in its own transaction, 73 may commit while 27 fail.
- If part of the data commits and the system crashes before replying, the client may not know actual results.

This is a choice about business semantics, not merely a technical detail. Define the unit of success: entire batch, individual item, or chunk.

### Two batch contracts

| Policy | Outcome | Suitable when |
|---|---|---|
| All-or-nothing | All items commit or entire batch rolls back | Items are tightly coupled and mixed states are unacceptable |
| Per-item | Each item has an independent outcome | Partial successes and per-item failures are acceptable |

Per-item result example:

~~~json
{
  "batchId": "batch-2026-04",
  "status": "PARTIALLY_COMPLETED",
  "items": [
    {"id": "A-101", "status": "SUCCEEDED"},
    {"id": "A-102", "status": "FAILED", "code": "INVALID_EMAIL"},
    {"id": "A-103", "status": "SUCCEEDED"}
  ]
}
~~~

Response contracts should tell clients which items succeeded, which failed, which can be retried, and whether any are pending. Do not return a generic "failed" message if some updates already committed and cannot auto-rollback.

### Timeouts produce uncertain outcomes

Suppose the server commits an order, then the connection drops before the response reaches the client. The client observes a timeout and cannot tell whether the order was created. Resending without duplicate detection can create two orders.

Timeouts therefore do not mean the operation failed. Actual states include:

- Not started.
- In progress.
- Committed, response lost.
- External service executed, reply lost.

API design must address uncertain outcomes with idempotency keys, operation-ID status lookups, or controlled retries.

### Distinguishing business failures from infrastructure failures

- **Business failure:** out of stock, blocked account, invalid input. Usually should not auto-retry unless inputs or state change.
- **Transient failure:** timeout, connection reset, overloaded service. Can retry with backoff and attempt limits.
- **Indeterminate outcome:** request timed out after the remote side may have processed it. Query status or resend using the same idempotency key.

Retry policy must depend on error category and operation idempotency.

## 5. Saga: coordinating multiple local transactions

A **Saga** is a multi-step workflow where each step typically executes within one service's local transaction. When a later step fails, the workflow runs corresponding compensating actions for prior completed steps.

Order placement example:

| Forward step | Local transaction | Compensating action |
|---|---|---|
| 1. Create order | Save order as `PENDING` | Cancel order or mark `CANCELLED` |
| 2. Reserve stock | Create warehouse reservation | Release reservation |
| 3. Authorize payment | Create payment authorization | Void authorization |
| 4. Create shipment | Create shipment | Cancel shipment if carrier still permits |
| 5. Complete | Mark order `CONFIRMED` | If already captured, issue refund per policy |

Payment authorization and capture can be separate operations: authorization holds funds/limit or confirms ability to pay; capture records the actual collection per provider rules. If business rules allow, authorize before creating shipment and capture only at the chosen milestone. When canceling pre-capture, compensation is usually voiding authorization; post-capture, compensation is usually a refund. Exact terms and rules depend on the payment provider.

Each step commits independently. A Saga does not hold a database transaction open across the whole flow. Workflow state is persisted so the system knows which steps succeeded, which are running, and what to compensate on failure.

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant I as Inventory
    participant P as Payment
    participant S as Shipping
    O->>O: Create PENDING order (local transaction)
    O->>I: Reserve stock
    I-->>O: Reserved
    O->>P: Authorize payment
    P-->>O: Authorized
    O->>S: Create shipment
    S-->>O: Failure
    O->>P: Void authorization
    P-->>O: Voided
    O->>I: Release reservation
    I-->>O: Released
    O->>O: Mark order CANCELLED
~~~

### Orchestration and choreography

Two common ways to organize a Saga:

| Organization | How it works | Considerations |
|---|---|---|
| Orchestration | An orchestrator persists state and commands each step | Easy to observe sequence, timeouts, and compensation; orchestrator must be durable |
| Choreography | Services emit and react to events independently | Reduces central coordination, though event dependency flows can be hard to trace across many steps |

With orchestration, a workflow engine or coordinating application service stores `sagaId`, current state, attempt count, and step outcomes. With choreography, events like `OrderCreated`, `StockReserved`, and `PaymentAuthorized` trigger downstream steps.

Neither is universally superior. Short flows with few branches suit simple orchestration. Independent event-driven processes across bounded contexts may fit choreography. As branch count and compensation logic grow, an observable, recoverable state model is essential.

### Conceptual orchestrator sketch

~~~java
public void placeOrder(OrderId orderId) {
    workflow.markStarted(orderId);

    try {
        inventory.reserve(orderId);
        workflow.markInventoryReserved(orderId);

        payment.authorize(orderId);
        workflow.markPaymentAuthorized(orderId);

        shipping.createShipment(orderId);
        workflow.markCompleted(orderId);
    } catch (RuntimeException failure) {
        compensation.start(orderId, failure);
        throw failure;
    }
}
~~~

This snippet illustrates only sequencing. A production implementation must not keep a database transaction open across the service calls shown here. Each call needs timeouts, bounded retries, idempotency keys, and durable state. If the process crashes between lines, the workflow must resume from committed state.

## 6. How do compensating actions differ from rollback?

Local transaction rollback discards uncommitted changes within transaction boundaries. Compensation is a new operation—often recorded in business history—addressing effects already committed or executed externally.

| Rollback | Compensation |
|---|---|
| Discards uncommitted changes in a transaction | Creates a new business action after prior steps completed |
| Executed by transaction manager/database | Coordinated by workflow or application |
| Usually atomic within resource scope | Can fail, time out, or need retries |
| Leaves no committed business changes | Typically leaves audit traces such as `REFUND` or `RELEASED` |
| Restores data state prior to transaction | Need not restore the exact original historical state |

### Compensation is not always an exact inverse

Examples:

- If the warehouse reserved 3 items, compensation can release the reservation.
- If the payment gateway only authorized, authorization can be voided.
- If funds were captured, a refund must be issued; one cannot pretend the capture never existed.
- If a confirmation email was sent, it cannot be pulled from the recipient's inbox; the system can send a correction notice.
- If goods were handed to a carrier, canceling shipment may be impossible; a return or exception process is needed.

Hence, compensation is a business policy. Define execution conditions, deadlines, applicable fees, final states, and cases that cannot be auto-compensated.

### Compensating in reverse order

If steps succeed in order A, B, C and D fails, systems typically compensate C, B, then A—reverse order of completed steps to respect dependencies:

~~~text
Forward:       A -> B -> C -> D(fail)
Compensation:  C? -> B_compensate -> A_compensate
~~~

Compensate only steps that succeeded or have outcomes needing verification. If step C timed out, never assume C failed; query status or send commands with idempotency keys before deciding on compensation.

### Compensation can also fail

Compensating actions are not guaranteed to succeed immediately. For instance, a payment provider may temporarily fail to respond when voiding authorization. In that case:

1. Record `COMPENSATION_PENDING`.
2. Persist the compensation step, reason, and attempt count.
3. Retry with backoff per policy.
4. Escalate threshold-exceeding cases to an error queue or manual operations.
5. Mark `COMPENSATED` only after receiving authoritative confirmation.

Never mark an order `CANCELLED` as though every effect were undone while a refund is still pending. Intermediate states like `CANCELLATION_REQUESTED`, `REFUND_PENDING`, or `MANUAL_REVIEW` may be required.

## 7. State models for long-running workflows

Multi-step workflows need explicit states. Example:

~~~text
PENDING
  -> INVENTORY_RESERVED
  -> PAYMENT_AUTHORIZED
  -> SHIPMENT_CREATED
  -> COMPLETED

From an active step:
  -> RETRY_PENDING
  -> COMPENSATION_PENDING
  -> COMPENSATING
  -> COMPENSATED
  -> MANUAL_REVIEW
~~~

Each state transition requires valid preconditions. For example, transition to `PAYMENT_AUTHORIZED` only after the payment provider confirms authorization. Do not infer state merely because a method was called or a message was sent.

A workflow record might contain:

| Field | Purpose |
|---|---|
| `saga_id` | Unique workflow identifier |
| `business_id` | Related order or business entity |
| `current_state` | Current state |
| `step_name` | Active or last completed step |
| `attempt_count` | Number of attempts |
| `last_error_code` | Classifiable error code |
| `next_retry_at` | Earliest allowed retry timestamp |
| `updated_at` | Last update timestamp |

Do not store secret tokens, payment card data, or sensitive details in workflow state logs. Persist only references and metadata sufficient to resume processing.

### Final states must reflect business reality

States like `COMPLETED`, `FAILED`, `CANCELLED`, `COMPENSATED`, and `MANUAL_REVIEW` need exact definitions:

- `FAILED` may mean forward progress cannot continue; prior effects may still exist.
- `COMPENSATED` means mandatory compensating actions have been confirmed complete.
- `CANCELLED` is the order's business outcome; if a refund remains pending, represent payment status separately.
- `MANUAL_REVIEW` means human decision or handling is needed for a step that cannot be automated.

Order state and payment state can be separated into two state machines rather than forcing one state to represent all subsystems.

### Sagas have their own isolation issues

Because Saga steps commit separately, another service can observe intermediate state—for example, an order exists before stock is reserved. This is eventual consistency and must be accommodated in the design.

If business rules forbid two workflows from claiming the last remaining stock simultaneously, inventory must protect reservations using local transactions, constraints, versions, or locks. Sagas do not provide global isolation like one long ACID transaction.

Useful techniques include:

- Time-bounded reservations with automatic expiration.
- Semantic locks, such as a `PENDING` status preventing other operations from modifying an unfinished order.
- Optimistic locking or versioning to detect concurrent updates.
- Unique constraints to prevent duplicate reservations.
- Reconciliation jobs to detect stuck workflows or cross-system state mismatches.

## 8. Transactional Outbox: persisting data and event intent together

A common bug updates the database and then publishes a message:

1. Save the order successfully.
2. Send `OrderCreated` to the broker.

If the process crashes after step 1 before step 2, the order exists while inventory never receives the event. If reordered, the message may publish while the order transaction rolls back. These two operations are not atomic unless the database and broker share a distributed transaction.

**Transactional Outbox** bridges this gap by saving the business record and an outbox record within the same database transaction:

~~~java
@Transactional
public OrderId createOrder(CreateOrder command) {
    Order order = orderRepository.save(Order.pending(command));

    outboxRepository.save(OutboxEvent.of(
        "OrderCreated",
        order.getId().toString(),
        serialize(OrderCreated.from(order))
    ));

    return order.getId();
}
~~~

If the transaction commits, both the order and outbox event persist. If it rolls back, neither appears. A separate publisher reads unpublished outbox records, dispatches them to the broker, and marks them published.

~~~mermaid
flowchart TD
    A[Application service] --> B[Local database transaction]
    B --> C[Save business row]
    B --> D[Save outbox row]
    C --> E[Commit]
    D --> E
    E --> F[Outbox publisher]
    F --> G[Message broker]
    G --> H[Consumer]
~~~

### Publishers can emit duplicates

Suppose a publisher sends an event successfully, then crashes before marking the outbox row `PUBLISHED`. Upon restart, the publisher sees the unmarked row and sends it again. Thus outbox normally provides at-least-once delivery, not automatic exactly-once across all systems.

Publishers should:

- Use a stable event ID and never generate a new ID per retry.
- Mark `PUBLISHED` only after the broker acknowledges per the appropriate acknowledgement mechanism.
- Implement retries, backoff, and bounded error handling.
- Use batch/claim or leases so multiple publishers do not concurrently process the same rows uncontrollably.
- Monitor backlog size and age of unpublished events.

If the broker receives the message while the publisher misses the acknowledgement due to network failure, resending creates a duplicate. Consumers must be ready to handle duplicates.

### Idempotent consumers with an Inbox

A consumer can store processed event IDs in an inbox table inside the same transaction as business updates:

~~~java
@Transactional
public void handle(OrderCreated event) {
    if (inboxRepository.existsByEventId(event.eventId())) {
        return;
    }

    inventoryRepository.reserve(event.orderId(), event.lines());
    inboxRepository.save(InboxMessage.processed(event.eventId()));
}
~~~

To prevent race conditions when two copies of an event arrive concurrently, the inbox table should have a unique constraint on event ID. Writing the inbox record and business updates must share a transaction; if business processing rolls back, the inbox record also rolls back so the message can be retried.

If the message broker supports manual acknowledgement, acknowledge only after the consumer transaction commits successfully. Exact mechanics depend on the framework and listener configuration.

### Transactional event listeners are not equivalent to Outbox

Post-commit listeners like `@TransactionalEventListener(phase = AFTER_COMMIT)` are useful for triggering work after database commit. However, if the process crashes after commit before the listener runs, in-memory events are lost. Post-commit listeners do not inherently provide the durability of an outbox row.

Listeners can wake an outbox publisher or run non-critical tasks, but for mandatory events, persist event identity inside the transaction.

## 9. Idempotency: retrying without duplicating impact

An operation is **idempotent** if repeating the same request creates no additional business effect beyond the first execution. For instance, setting order status to `CANCELLED` can be idempotent if repeated commands do not trigger extra refunds; issuing a new refund on every request is not idempotent.

Idempotency matters because:

- Clients retry when responses do not arrive.
- Message brokers may redeliver events.
- Publishers may re-emit duplicates after restarts.
- Workers may crash after a side effect succeeds before saving a checkpoint.
- Compensations may be retried multiple times.

### API idempotency keys

Clients send a stable key for the same logical operation, such as an `Idempotency-Key` header. Servers persist the key, request fingerprint, processing status, and outcome:

| Field | Purpose |
|---|---|
| `idempotency_key` | Unique request identifier within the chosen scope |
| `request_hash` | Detects key reuse with a different payload |
| `status` | `PROCESSING`, `SUCCEEDED`, or `FAILED` per contract |
| `response_ref` | Reference to saved response |
| `created_at` | Supports key retention expiration |

Processing rules:

1. Look up the key within the defined user/tenant and endpoint scope.
2. If absent, insert a record guarded by a unique constraint and start processing.
3. If present with matching request hash and completed, return the stored result.
4. If present with a different payload, reject for improper key reuse.
5. If `PROCESSING`, return in-progress status or let the client poll per contract.

Writing the idempotency record and business database changes should share the same transaction when both reside in one database. For external side effects, still pass keys downstream or use workflows/outbox to handle uncertain outcomes.

### Idempotency keys are not ordinary request IDs

A request ID typically identifies a single HTTP transmission for logging and tracing. An idempotency key identifies the same business intent across multiple retransmissions. Across retries, request IDs may change while the idempotency key must stay the same.

### Compensation must also be idempotent

Suppose a Saga sends a refund command and times out. The orchestrator does not know if the provider issued the refund. Sending a new refund command with a different key risks refunding twice. Use a stable compensation operation ID or provider idempotency key; when outcomes are uncertain, query refund status before creating a new operation.

## 10. Retries, timeouts, and recovery

Retries help handle transient failures, yet unbounded retries can overload systems or duplicate side effects.

A retry policy should specify:

- **Retryable errors:** errors eligible for retry, such as timeouts or temporary service errors.
- **Non-retryable errors:** business or invalid-input errors needing user correction.
- **Attempt limit:** maximum attempts.
- **Backoff:** progressively increasing wait between attempts.
- **Jitter:** random offset preventing synchronized worker retries.
- **Deadline:** point beyond which automatic retries stop.
- **Escalation:** routing exhausted retries to a dead-letter queue or manual review.

Conceptual retry schedule:

~~~text
Attempt 1: immediate
Attempt 2: after 2 seconds
Attempt 3: after 5 seconds
Attempt 4: after 12 seconds
Afterward: transition to MANUAL_REVIEW or dead-letter workflow
~~~

These intervals are illustrative and must be tuned to SLAs and external service limits. Do not retry non-idempotent operations without a way to check prior outcomes.

### Timeout does not mean the provider canceled the operation

When a client times out, the server/provider may still be working. Canceling client-side does not necessarily abort server-side execution. Before compensating or retrying:

1. Look up the operation ID or idempotency key.
2. If the provider reports success, advance the workflow as completed.
3. If the provider reports not processed, retry per policy.
4. If status remains unknown, keep polling or escalate to manual handling.

### Circuit breakers and load limits

If a service fails continuously, retrying every request increases load and can bring down both sides. Circuit breakers pause calls after error thresholds, giving systems room to recover before probing again. Combine timeouts, concurrency limits, and backpressure to bound pending work.

Circuit breakers do not replace idempotency or compensation. They merely regulate calls to unhealthy dependencies.

## 11. Asynchronous tasks and transaction boundaries

In imperative transactions using JDBC/JPA, Spring's transaction context normally binds to the executing thread and transaction-manager resources. When a method dispatches work to another thread via an executor, `@Async`, scheduler, or message listener, the current transaction does not automatically follow onto the new thread. Reactive transactions use Reactor Context to carry transaction context along reactive pipelines rather than imperative `ThreadLocal`.

Example:

~~~java
@Transactional
public void createOrder(CreateOrder command) {
    orderRepository.save(Order.pending(command));
    notificationService.sendAsync(command.customerEmail());
}
~~~

`sendAsync` may execute after the outer method exits or concurrently on another thread. It is not inside `createOrder`'s database transaction; rolling back the transaction cannot recall an email once sent.

If async work must run only after commit, `@TransactionalEventListener` can defer triggering until commit. Still, post-commit listeners have a crash window if the process dies before execution. For critical work, persist an outbox row in the transaction and let a durable worker process it.

### Calling `REQUIRES_NEW` methods can also cause partial success

An audit method using `REQUIRES_NEW` can commit independently while the outer business transaction rolls back. This is useful for preserving failure trails, provided the audit record accurately states the main operation failed or remained incomplete. Never write "payment completed" in an independent transaction before payment is genuinely confirmed.

### Do not rely on in-memory callback order for durability

In-process callbacks, listeners, or internal events help wire steps together, but do not survive crashes. If executing a step is a business obligation that must resume after restarts, persist step identities and states durably.

## 12. Testing atomicity, partial success, and compensation

Testing transactions goes beyond asserting return values. Verify post-commit/rollback data state and behavior when mid-workflow steps fail.

### Local transaction tests

For a money transfer:

- When debit and credit succeed, both balances update properly.
- When source funds are insufficient, neither account changes.
- When destination does not exist, debit rolls back.
- When a repository throws a runtime exception mid-transaction, prior changes do not commit.
- When a checked exception occurs, verify configured rollback rules behave as intended.

Some test frameworks open a transaction per test and roll back at test end. While convenient for repository tests, this can mask real transaction boundaries of application services. In integration tests, clarify whether tests run inside a framework test transaction or the service's own transaction.

### Testing Sagas by failure point

| Failure point | What to verify |
|---|---|
| Stock reservation fails | Payment is not called; order moves to appropriate error state |
| Payment times out | Status queried or retried with same key before compensating |
| Shipment creation fails after payment authorization | Authorization voided and reservation released |
| Void payment times out | Saga enters `COMPENSATION_PENDING`; retries create no duplicate operations |
| Process crashes after provider succeeds | Workflow recovers from persisted state |
| Event delivered twice | Consumer applies business effects only once |
| Compensation fails repeatedly | Moves to `MANUAL_REVIEW` and triggers operational alert |

### Fault injection

Actively configure stubs/fakes to return timeouts, 5xx errors, business errors, or delayed responses at every step. Tests should include "provider succeeded but response was lost," as it is the hardest case to disambiguate.

### Verifying post-workflow invariants

After a workflow completes or finishes compensating, verify business conditions:

- No active reservations remain for canceled orders, unless a specific hold policy applies.
- No two captures exist for the same payment intent.
- Total refunds never exceed captured amounts.
- One event ID never adjusts inventory twice.
- Orders reach `COMPLETED` only when all required steps are confirmed.
- Workflows undergoing compensation are never shown as already compensated.

## 13. Observing and operating workflows

Sagas and outbox are long-running workflows, so observe them by business ID and saga ID across services.

Track:

- Workflow counts per state.
- Age of workflows in `PENDING` or `COMPENSATION_PENDING`.
- Retry counts and failure rates per step.
- Oldest unpublished outbox row age.
- Inbox duplicate counts and event processing errors.
- End-to-end time to completion or compensation.
- Count of cases requiring manual review.

Include correlation IDs, saga IDs, event IDs, and step names in logs where relevant. Avoid logging credentials, tokens, card data, or sensitive payloads.

### Reconciliation

Even with outbox and retries, system states can drift due to operational mistakes, misconfigurations, or unexpected failures. Reconciliation jobs compare critical records between internal systems and providers:

- Orders having payment authorizations unrecorded by the workflow.
- Payments captured while orders stay `PENDING`.
- Expired reservations lingering for invalid orders.
- Refunds completed at providers not yet updated in the payment ledger.

Reconciliation should not blindly auto-fix every discrepancy. It should classify, log findings, and automate only well-defined actions; route ambiguous cases to operators.

### Manual review is a valid state

Not every side effect has an automated compensating API. Dispatched shipments, disputed transactions, or payments with indeterminate status may require human verification. Recording `MANUAL_REVIEW` alongside reason, evidence, and permitted next actions prevents infinite retries or false completion markers.

## 14. Choosing strategies by business scenario

| Scenario | Suitable strategy |
|---|---|
| Multiple updates in one database | Single local transaction with proper constraints and isolation |
| Batch where all items depend on each other | All-or-nothing transaction if size and duration allow |
| Batch with independently processable items | Per-item transactions reporting individual outcomes |
| Database write requiring mandatory event emission | Transactional Outbox |
| Consumer receiving potentially duplicate messages | Inbox/deduplication and idempotent processing |
| Workflow spanning multiple services | Saga with durable state and compensation |
| Request retryable after timeout | Idempotency keys and status lookup |
| Irreversible side effects | Explicit state modeling, correction notice, or manual handling |
| Frequently failing provider | Timeouts, backoff, circuit breaker, and reconciliation |

You do not need a Saga for every operation. If all data lives in one database, local transactions are simpler and stronger. Sagas fit when service boundaries or long durations make distributed transactions impractical.

## 15. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking database rollback undoes payment APIs | Money may remain charged | Design void/refund as compensation |
| Making network calls inside long transactions | Holds connections/locks long, increases contention | Short local transactions, external workflow |
| Catching exceptions and returning success | Transaction can commit partial data | Define rollback policies and error states |
| Retrying with a new key every attempt | Creates duplicate orders, payments, or refunds | Keep idempotency keys stable |
| Marking events processed before committing data | Events lost when transactions roll back | Save inbox and business updates in one transaction |
| Publishing post-commit via in-memory callbacks only | Messages lost on process crash | Transactional Outbox |
| Marking a Saga complete when sending compensation | External effects may remain unreversed | Wait for confirmation and retain `COMPENSATION_PENDING` |
| Assuming compensation is exact rollback | Fails to handle irreversible side effects | Define business-level compensating actions |
| Opening one transaction across an entire Saga | Long locks without covering external services | One local transaction per step |
| Testing only happy paths | Misses partial success or duplicate retries | Inject faults at every boundary |
| Having no reconciliation | Workflows get stuck or states drift long-term | Periodic reconciliation and manual review |

## 16. Connection to declarative programming

`@Transactional` is an example of declaring execution policy: code specifies method transaction boundaries, while Spring's transaction interceptor and manager execute begin/commit/rollback. Similarly, a Saga can be described as a state machine with forward steps and compensating actions; a workflow engine or orchestrator executes the state transitions.

| Description style | What is declared | Executing component |
|---|---|---|
| SQL transaction | Statements that must commit/roll back together | Database engine |
| Spring `@Transactional` | Transaction boundaries and attributes | Proxy/interceptor and transaction manager |
| Saga definition | Steps, transition conditions, and compensation | Orchestrator/workflow engine |
| Outbox contract | Events must persist alongside business data | Database and publisher |
| Idempotency policy | One business intent produces one accepted effect | Storage, unique constraints, and handlers |

Declarativeness does not eliminate decisions about ordering, timeouts, retries, and errors. Those decisions must be specified clearly in workflows so engines can execute them and systems can recover after partial success.

## 17. Self-check questions

An e-commerce service processes orders across four systems:

1. Order Service creates the order.
2. Inventory Service reserves stock.
3. Payment Service collects payment.
4. Shipping Service creates the shipment.

If Shipping Service fails after Payment Service has collected payment, design:

- Local transaction boundaries for each service.
- Saga states and checkpoint persistence.
- Compensations to execute and their order.
- How to handle payment returning timeout after actually capturing.
- Idempotency keys for order creation and refund requests.
- Outbox for publishing events after persisting orders.
- Consumer-side inbox/deduplication.
- Retries, backoff, circuit breakers, and criteria for manual review.
- Tests for process crashes, duplicate events, and compensation failures.

Then explain:

- Why rolling back Order Service's transaction cannot automatically refund payment?
- When to use one ACID transaction instead of a Saga?
- Why outbox usually pairs with idempotent consumers?
- Why `@TransactionalEventListener(AFTER_COMMIT)` cannot replace outbox for mandatory events?
- Why compensation does not necessarily restore exact initial state?
- If a provider executed an operation but the response was lost, what must happen before retrying or compensating?
- How to distinguish `FAILED`, `COMPENSATED`, and `MANUAL_REVIEW`?

Atomic transactions protect grouped changes within managed resources. When business processes span services or involve non-rollbackable side effects, systems must model partial success as part of the contract, persist durable workflow state, retry safely, and execute confirmed compensation. This is how declarative execution is designed so outcomes remain explainable, testable, and recoverable when failures happen.
