# Controlling Side Effects Before and After Commit

In the **Application Boundaries** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, an important question when designing Java persistence is: **if a business operation writes to a database and also sends an email, calls a payment API, or publishes a message, should those side effects run before or after `COMMIT`?**

The answer is not simply "put them inside the transaction" or "run them after commit." A database transaction guarantees atomicity among changes **belonging to the same managed resource**, yet it cannot automatically roll back an already-sent email, an HTTP call received by a third party, a written file, a mutated cache, or a message accepted by a broker. Even actions executed **after DB commit** can be lost if the process crashes in the window between commit and event emission.

This lesson helps learners place **transaction boundaries**, distinguish reversible from irreversible side effects, choose `afterCommit`, **transactional outbox**, idempotency, or sagas in the right context, and design retries, tests, and observability so Java applications maintain explainable behavior when failures occur.

## 1. Identifying Side Effects and ACID Scope

A **side effect** is any state change outside a function's return value. An ordering workflow might include:

| Operation | Affected System | Rolled Back with DB Transaction? |
| --- | --- | --- |
| `INSERT orders`, `UPDATE inventory` on same DB/transaction | Database | **Yes**, when executed properly inside the same transaction |
| Inserting an `outbox_events` row in same DB/transaction | Database | **Yes**, atomic with the business data change |
| Sending email/SMS | Mail/SMS provider | **No**, DB transaction cannot recall a sent email |
| Calling card-charge API | Payment provider | **No**, requires idempotency contracts and refund/compensation |
| Publishing directly to a broker | Message broker | **Not automatically**, even if the broker has its own transactions |
| Writing a file to object storage | Storage service | **No**, requires separate cleanup/recovery design |
| Evicting/writing distributed cache | Cache service | **No**, requires invalidation, TTLs, versions, or sync mechanisms |
| Emitting metrics/logs | Observability backend | Usually **no need** to roll back, provided it never alters business decisions |

> **Atomic scope must be defined explicitly:** a local transaction on one database **does not** automatically encompass external resources. Nor should "calling two Java methods inside one `@Transactional`" be mistaken for "two external systems committing atomically."

When designing a use case, write down its **data invariants** and **user promises**. For instance:

- Never create a `CONFIRMED` order without valid inventory reservation.
- For a given `order_id`, never charge twice for the same payment intent.
- Once an order commits, the `OrderCreated` event must **eventually reach processing**, even across application restarts.
- Never send an "Order Confirmed" email for a rolled-back order.

Those promises span **multiple systems**; separate what the database solves from what application mechanisms must cover.

## 2. Both Direct Side-Effect Call Orderings Have Flaws

Suppose a service performs three steps: save the order, publish `OrderCreated` to a broker, and commit the transaction.

### 2.1. Publishing **Before Commit**

```text
BEGIN
  INSERT orders ...
  PUBLISH OrderCreated to broker → succeeds
  INSERT order_items ... → fails
ROLLBACK
```

The broker received the message, and consumers may send emails or dispatch shipments, yet **the order never committed**. If a consumer reads the DB, it may not see the order due to an open or rolled-back transaction. If the message carries order data, consumers act on details of an order that does not exist.

Calling JPA's `flush()` before publishing does not solve this. **Flush is not commit**: SQL may have reached the DB, yet the transaction can still roll back.

### 2.2. Publishing **After Commit** in Ordinary Sequence

```text
BEGIN
  INSERT orders ...
COMMIT → succeeds

--- Java process crashes here ---

PUBLISH OrderCreated → never happens
```

The order exists in the DB, yet downstream systems never receive the event. If the application merely runs `eventPublisher.publish(...)` on the next line in the service, it leaves **no durable record** proving an unsent notification remains after process restart.

### 2.3. Viewing Through Failure Windows

| Failure Timing | DB | External System | Hazard |
| --- | --- | --- | --- |
| External call succeeds, then DB rolls back | Uncommitted | Side effect occurred | **Ghost side effect:** email/charge for uncommitted data |
| DB commits, crash before external call | Committed | No side effect | **Missing side effect:** lost event |
| External call succeeds, response lost | Committed/processing | Likely executed | **Unknown outcome:** retry risks duplication |
| External call transiently fails post-commit | Committed | Not yet completed | Cannot roll back already-committed DB over external failure |
| Consumer processes message then crashes before ACK | Committed | Likely executed | Broker redelivers, risking duplicates |

```mermaid
sequenceDiagram
    participant App as Java Service
    participant DB as Database
    participant MQ as Message Broker
    App->>DB: BEGIN + INSERT order
    App->>DB: COMMIT
    DB-->>App: Commit ACK
    Note over App: Crash / network-drop window
    App->>MQ: Publish OrderCreated
    MQ-->>App: Publish ACK
    Note over App,MQ: ACK may be lost even though broker received it
```

**Conclusion:** Ordering statements properly is necessary, yet **reordering alone cannot eliminate all failure windows** when two systems commit independently.

## 3. What Should Happen Before Commit?

Before commit, prioritize operations that **determine validity and persist business state in the same transaction**:

1. Pure I/O-free input validation (e.g., `quantity > 0`); run before opening the transaction to keep it short.
2. Reading and verifying required data under appropriate isolation/locking.
3. Writing all changes that must succeed or fail **together** inside one DB transaction.
4. Recording **event-emission intent** in an outbox table when notifications must survive post-commit crashes.
5. Enforcing constraints, checking affected rows/optimistic versions, and handling errors before returning.

Conditional stock reservation example:

```sql
BEGIN;

UPDATE inventory
   SET available = available - :quantity
 WHERE product_id = :product_id
   AND available >= :quantity;
-- Require exactly 1 row updated.

INSERT INTO orders(id, status, quantity)
VALUES (:order_id, 'CONFIRMED', :quantity);

-- Record intent to emit OrderCreated in the same transaction if using outbox.
COMMIT;
```

If `UPDATE` affects 0 rows, **do not** proceed to insert the order or treat the flow as successful. If any write fails, roll back the transaction; never let a repository commit early before the entire workflow finishes.

### 3.1. Do Not Mistake Checks for Irreversible Side Effects

Calling an external API to **fetch a price quote** may be read-only per provider contract; calling an API to **hold funds or send email** is an external mutation. Even HTTP `GET` can log audit entries, consume quotas, or hide provider-side mutations; always verify real API contracts.

When external data informs decisions, consider:

- Fetching info **before opening the DB transaction** if time-sensitive drift is acceptable and re-validation policies exist.
- Applying timeouts, authentication, and versions/expiries to received data.
- Avoiding holding DB locks across long network calls unless strictly justified and tightly bounded.
- If the external system must change state too, designing a **multi-step workflow** instead of expecting a DB rollback to undo it.

### 3.2. `beforeCommit` Is Not a Reliable Place for External Side Effects

Some frameworks expose pre-commit callbacks. These can validate state or finish work **inside the same transaction** per framework contract, yet they are **not safe points to send emails or charge cards**: callbacks can succeed while the final commit fails. Pre-commit callbacks also do not replace database constraints or proper `flush`ing.

Simple rule: **irreversible** side effects must not fire prior to final commit without an intentionally designed **compensation/idempotency mechanism**.

## 4. Transaction Boundary at the Service, Not Inside Each Repository

In Java applications, transactions typically wrap **one meaningful business use case**. Repositories handle storage operations while services coordinate steps sharing a commit decision:

```java
@Service
public final class OrderService {
    private final InventoryRepository inventory;
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public OrderService(InventoryRepository inventory,
                        OrderRepository orders,
                        OutboxRepository outbox) {
        this.inventory = inventory;
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public UUID placeOrder(UUID orderId, long productId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        int updated = inventory.decreaseIfAvailable(productId, quantity);
        if (updated != 1) {
            throw new InsufficientStockException();
        }

        orders.insert(orderId, productId, quantity, "CONFIRMED");
        outbox.insertOrderCreated(
            orderId,
            productId,
            quantity
        );
        return orderId;
    }
}
```

The repositories and `InsufficientStockException` are hypothetical application APIs. The example relies on properly configured Spring imperative transaction management: all three repositories must participate in **the same transaction manager and database**. This pattern **does not** call brokers or mail providers inside the transaction. On commit, order data and **event-publish intent** persist together; on rollback, both vanish.

With plain JDBC, the same rule applies: the service owns one `Connection`, sets `autoCommit(false)`, passes that connection to repositories, and calls `commit`/`rollback` once. Never let repositories borrow separate connections and commit independently when steps must be atomic.

### 4.1. Avoid Holding Transactions Open Too Long

Never hold a DB transaction open while:

- Waiting for user confirmation on a screen.
- Waiting tens of seconds on an HTTP payment API.
- Uploading large videos or running slow file processing.
- Sending bulk emails or waiting for broker recovery.
- Waiting on workers/`CompletableFuture` across threads without clear boundaries.

Doing so holds connections, locks, and snapshots unnecessarily, raising deadlock and timeout risk **without creating cross-system atomicity**. Split into steps with durable business states and asynchronous processing where appropriate.

## 5. Running Tasks After Commit: Useful, Yet Not Durable

Frameworks provide **transaction callbacks** to execute logic during specific phases. In Spring, `TransactionSynchronization` offers `beforeCommit`, `afterCommit`, and `afterCompletion`. Using them requires understanding each phase's exact **guarantees**.

```java
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

public void scheduleBestEffortNotification(UUID orderId) {
    if (!TransactionSynchronizationManager.isSynchronizationActive()
            || !TransactionSynchronizationManager.isActualTransactionActive()) {
        throw new IllegalStateException("An active transaction is required");
    }

    TransactionSynchronizationManager.registerSynchronization(
        new TransactionSynchronization() {
            @Override
            public void afterCommit() {
                // Use only for best-effort actions where losing the
                // notification on process crash is acceptable.
                notificationDispatcher.trySignal(orderId);
            }
        }
    );
}
```

This is a **best-effort** example, not guaranteed event delivery. `notificationDispatcher` is a hypothetical abstraction needing explicit error and timeout handling. If a callback is mandatory to complete business work without a durable record, **losing work cannot be prevented** if the process dies after commit before the callback runs.

### 5.1. `afterCommit` Runs Outside the Committed Transaction, Yet Resources May Still Be Bound

In Spring, `afterCommit()` executes after the primary transaction has committed; during the callback, some transaction resources may **still be bound to the thread** prior to cleanup. Consequently, if the callback invokes a repository write, that write can attach to leftover resource bindings with **no subsequent commit** from the primary transaction.

If you truly must **write to the DB post-commit** via framework transactions, start an explicitly coordinated **new transaction**—such as a public method invoked via Spring proxy with `REQUIRES_NEW` or a properly configured `TransactionTemplate`. Still, a new transaction **does not eliminate the crash window** between primary commit and this step; for durability guarantees, write an outbox record inside the primary transaction.

### 5.2. How Should Callback Errors Be Handled?

- If after-commit logic fails sending an email, throwing from the callback **cannot roll back** the already-committed DB transaction.
- The framework may propagate callback exceptions to the caller; seeing an exception does not mean the order failed to save.
- Slow callbacks delay API responses, potentially causing client timeouts despite successful commit.
- `afterCompletion` receives completion status; never infer from it that an external side effect ran "exactly once."

Use callbacks only for tasks **safe to drop without breaking business contracts** or to **nudge** a worker backed by durable polling. For example, after committing an outbox row, a callback can signal "new work available" to cut latency; if that signal drops, the poller still sweeps the outbox table.

## 6. Spring `@TransactionalEventListener` and Limits of Internal Events

Spring provides `@TransactionalEventListener` to listen to application events at a specific transaction phase:

```java
public record OrderCreatedInApp(UUID orderId) {}

@Service
public class OrderApplicationService {
    private final ApplicationEventPublisher events;

    @Transactional
    public void createOrder(UUID orderId) {
        // Persist order via repository.
        events.publishEvent(new OrderCreatedInApp(orderId));
    }
}

@Component
public class AuditListener {
    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void onOrderCreated(OrderCreatedInApp event) {
        // Best-effort work after transaction commits successfully.
    }
}
```

Calling `publishEvent(...)` here **does not send a durable message to a broker**. It dispatches an internal in-process event to the application context's listener mechanism. The listener binds to the transaction and fires at the configured phase. With `AFTER_COMMIT` as default, it does not run on rollback; when no transaction is active, such listeners normally **do not run** unless `fallbackExecution=true` is enabled.

| Phase | When Invoked? | Suitable Usage |
| --- | --- | --- |
| `BEFORE_COMMIT` | Before primary transaction commits | Final validation or valid in-transaction prep; never irreversible external side effects |
| `AFTER_COMMIT` | After successful commit | Best-effort notifications, nudging a poller |
| `AFTER_ROLLBACK` | When transaction rolls back | Cleanup/failure logging not requiring durable cross-transaction guarantees |
| `AFTER_COMPLETION` | When transaction finishes | Cleanup/telemetry needing transaction completion signals |

Never assume all transaction managers or reactive pipelines share the same thread boundaries. In Spring imperative transactions, context usually binds to the executing thread; switching to `@Async` or `CompletableFuture` does not automatically transfer full context. Reactive transactions propagate context differently. Test against your exact framework and configuration.

### 6.1. `@Async` Does Not Turn an Event Into a Durable Queue

Annotating a listener with `@Async` runs the callback on a different executor; it can still **be lost on process crash**, rejected when the executor queue fills, or finish after the API returned success. Asynchronous execution changes **scheduling**, not durability of intent.

**Choose by requirement:** if delivery loss affects only a non-critical notice, post-commit listeners may suffice. When business rules require **eventual delivery**—e.g., updating ledgers or notifying partners after charging—use durable persistence and retries such as an outbox.

## 7. Transactional Outbox: Persisting Event Intent in the Same Commit

A **transactional outbox** separates "deciding an event must be emitted" from "actually sending it over the network." Intent is **durably recorded in the same DB transaction as business data**. A worker/poller later reads the outbox and sends messages to brokers or external services.

```mermaid
flowchart TB
    A["HTTP / Command"] --> B["Order Service"]
    B --> C["BEGIN DB transaction"]
    C --> D["UPDATE inventory + INSERT orders"]
    D --> E["INSERT outbox_events"]
    E --> F["COMMIT order and outbox together"]
    F --> G["Outbox poller/worker"]
    G --> H["Publish event to broker"]
    H --> I["Consumer: inbox/dedup + business logic"]
    H --> J["Worker marks published"]
    G --> K["Retry / alert on failure"]
```

Key guarantees:

1. If the transaction rolls back, **no committed order** and **no committed outbox row** exist.
2. If the transaction commits, the outbox row survives even if the application crashes right after commit.
3. Workers resume reading the outbox after restarts and retry when brokers are temporarily unavailable.
4. Because publishing and marking sent are **two actions across two systems**, **duplicate messages** can occur. Outbox typically provides *at-least-once* delivery, not automatic *end-to-end exactly-once*.

### 7.1. A Minimal PostgreSQL Schema

This schema is illustrative and should be adapted for ordering, throughput, payload security, and retention needs:

```sql
CREATE TABLE outbox_events (
    id            UUID PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id   UUID NOT NULL,
    event_type     TEXT NOT NULL,
    payload        JSONB NOT NULL,
    status         TEXT NOT NULL DEFAULT 'PENDING'
                    CHECK (status IN ('PENDING', 'PROCESSING', 'SENT')),
    available_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    attempt_count  INTEGER NOT NULL DEFAULT 0,
    locked_until   TIMESTAMPTZ,
    claim_token    UUID,
    published_at   TIMESTAMPTZ
);

CREATE INDEX outbox_pending_idx
    ON outbox_events (available_at, created_at, id)
    WHERE status = 'PENDING';
```

`id` is the **stable event ID** for deduplication; `aggregate_id` identifies the business entity (e.g., the order). Payloads should carry **the minimum data needed by consumers** or references to authorized data rather than defaulting to personal/secret details. For schema evolution, consider `event_version` and compatibility rules between publishers and consumers.

Typical business transaction:

```sql
BEGIN;

UPDATE inventory
   SET available = available - 1
 WHERE product_id = 101
   AND available >= 1;
-- If affected rows != 1: ROLLBACK; do not INSERT order.

INSERT INTO orders (id, status)
VALUES ('11111111-1111-1111-1111-111111111111', 'CONFIRMED');

INSERT INTO outbox_events (
    id, aggregate_type, aggregate_id, event_type, payload
)
VALUES (
    '22222222-2222-2222-2222-222222222222',
    'Order',
    '11111111-1111-1111-1111-111111111111',
    'OrderCreated',
    '{"orderId":"11111111-1111-1111-1111-111111111111"}'::jsonb
);

COMMIT;
```

The `orders`/`inventory` tables here are minimal and assumed to exist with matching schemas; checking affected rows must be performed by **transaction-coordinating code**, since SQL comments do not automatically roll back a DB transaction. `aggregate_type`, `event_type`, and payloads need clear versioned contracts.

### 7.2. Why Not Just Write the Event in a Separate Transaction?

If a service `COMMIT`s the order first and then `INSERT`s into `outbox_events` in a new transaction, the app can crash between commits and lose the event. If it writes outbox first and the order transaction rolls back, the outbox emits an event for a non-existent order. **Sharing one local transaction** is what gives atomicity between business data and **emission intent**.

This requires both tables to join one DB transaction. If orders sit in database A and outbox sits in database B with no shared transaction coordinator, that atomicity assumption **breaks**. Alternative designs such as log-based CDC, orchestration workflows, or distributed transactions with explicit trade-offs would be needed.

## 8. Outbox Publisher: Claim, Publish, ACK, and Retry

A production poller must handle concurrent workers, mid-flight worker crashes, broker timeouts, and marking delivered messages. Never rely on naive "SELECT event, send, DELETE" without tracing failure windows.

### 8.1. Claiming a Batch in a Short Transaction

In PostgreSQL, `FOR UPDATE SKIP LOCKED` lets **multiple workers claim work with low contention**. Illustrative batch claim:

```sql
BEGIN;

WITH picked AS (
    SELECT id
    FROM outbox_events
    WHERE status = 'PENDING'
      AND available_at <= now()
    ORDER BY created_at, id
    FOR UPDATE SKIP LOCKED
    LIMIT 50
)
UPDATE outbox_events AS e
   SET status = 'PROCESSING',
       attempt_count = attempt_count + 1,
       locked_until = now() + interval '30 seconds',
       claim_token = :worker_claim_token
FROM picked
WHERE e.id = picked.id
RETURNING e.id, e.event_type, e.payload, e.claim_token;

COMMIT;
```

Once the claim commits, the worker publishes events **outside DB transactions**, then opens a short transaction to mark success if it **still owns the claim**:

```sql
UPDATE outbox_events
   SET status = 'SENT',
       published_at = now(),
       locked_until = NULL,
       claim_token = NULL
 WHERE id = :event_id
   AND status = 'PROCESSING'
   AND claim_token = :worker_claim_token;
```

On publish failure, the worker can reset `status='PENDING'` and `available_at` with backoff, using the same `claim_token` predicate so a stale worker never overwrites a newer worker's claim.

This is **not the entire production algorithm**. You must also reclaim `PROCESSING` rows whose `locked_until` expired after crashes, generate sufficiently unique worker/claim tokens, guard against races around lease expiry, and handle permanently failing events. If publishing takes longer than the lease, either renew leases or accept that another worker may republish the same event; consumers must be idempotent.

### 8.2. Why Broker ACKs Still Permit Duplicates

```text
1. Worker publishes event E.
2. Broker persists it and returns ACK.
3. Worker crashes before UPDATE outbox_events SET status='SENT'.
4. Another worker sees expired lease and republishes E.
```

Consumers can receive **two messages with the same event ID**. You cannot automatically infer from `PROCESSING` whether the broker received it. Conversely, marking `SENT` **before** broker acknowledgment risks losing events when publishing fails.

Therefore, the standard choice is **prioritizing no lost events** by tolerating duplicates and enforcing idempotency/deduplication on receivers. Claiming "outbox guarantees exactly-once delivery" without qualifying scope is inaccurate.

### 8.3. Message Ordering Is Not Automatically Guaranteed

`ORDER BY created_at` during claiming does not guarantee consumers observe events for the same order in sequence when:

- Multiple workers publish concurrently.
- An older event retries while a newer event succeeds first.
- The broker uses multiple partitions.
- `created_at` does not reflect commit order or multiple events share timestamps.

When per-aggregate ordering matters, include **aggregate sequence/version numbers**, partition by aggregate key, have consumers enforce version ordering, and constrain concurrent publishing accordingly. Some systems tolerate out-of-order events and reconcile by version; **never enforce global ordering** when only per-entity ordering is needed.

## 9. Consumer Inbox and Idempotency

Outbox prevents **losing emission intent after DB commit**, yet **does not prevent consumers from running twice**. Assume brokers can redeliver messages when consumer ACKs drop, consumers crash, or publishers resend.

For consumers backed by a database, the **inbox/dedup** pattern records processed event IDs in **the same transaction as the business update**:

```sql
CREATE TABLE processed_messages (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

A consumer updating a read model:

```text
Receive event E with stable id
BEGIN
  INSERT processed_messages (consumer_name, event_id)
  VALUES ('order_projection', E.id)
  ON CONFLICT DO NOTHING
  → if 0 rows: already processed; COMMIT/ACK per contract

  UPDATE/INSERT projection table for E
COMMIT
ACK message after DB commit succeeds
```

If the consumer's transaction rolls back, both the marker and projection changes roll back, allowing redelivery to try again. If the transaction commits and the consumer crashes before ACK, the broker redelivers E; the marker exists, so the consumer **skips reapplying the DB mutation**.

For safety, logic **must explicitly check** whether `INSERT ... ON CONFLICT DO NOTHING` affected one row. If inserting the marker fails due to another DB error, never treat it as a duplicate and ACK the message. Scope markers appropriately: if one event feeds multiple handlers, include `consumer_name`/handler in the key rather than `event_id` alone.

### 9.1. Inbox Does Not Cover Non-DB Side Effects

If a consumer writes the marker and **sends an email** inside the DB transaction, the email may send while the DB rolls back the marker; redelivery sends the email again. If it commits the marker first and sends afterward, crashing in between **loses** the side effect. The two-system problem persists on the consumer side too.

Solutions depend on the side effect:

- Provider supports **idempotency keys:** use the event ID or business operation ID as the key, kept stable across retries.
- Email/SMS lacking full dedup guarantees: track send state separately, accept and document duplicate/missed limits, or choose providers with idempotent APIs.
- Updating a DB read model: execute atomically with the inbox marker inside one transaction.
- Calling external systems needing durable guarantees: the consumer can write its own **downstream outbox** or run a stateful workflow.

**Idempotent consumer** does not mean "messages arrive once"; it means **repeated delivery of the same message produces no unintended business state changes** within the designed scope.

### 9.2. Dedup Should Also Validate Request Content

If a client reuses an idempotency key with **different content**, never return the prior result blindly. For instance, `payment_request_id = P` initially for amount 100 followed by `P` for amount 500 must be flagged as a key-reuse conflict rather than claiming "500 already paid."

In the database, store the business operation identifier alongside a fingerprint or comparable fields within the same transaction. Avoid storing or logging raw payloads containing sensitive data solely for idempotency checks.

## 10. Payments and Irreversible Side Effects

Suppose placing an order requires **charging an external payment provider**. A DB transaction cannot automatically roll back a charge already recorded by the provider.

### 10.1. Why Calling a Payment Provider Inside `@Transactional` Is Dangerous

```java
@Transactional
public void chargeAndConfirm(UUID orderId) {
    Order order = orders.requirePending(orderId);
    paymentGateway.charge(order.paymentRequestId(), order.total());
    orders.markPaid(orderId);
}
```

This snippet is **risky**:

- Provider charge succeeds, then `orders.markPaid(...)` or DB commit fails: internal DB still shows unpaid.
- Provider API times out even though charge succeeded: retrying without the same idempotency key double-charges.
- Slow payment connections hold DB connections/locks far too long.
- App crashes after charging and before saving status: internal records and provider diverge.

Moving `paymentGateway.charge(...)` right after `COMMIT` only trades one failure window for another: crashing post-commit before charging leaves the order stuck in "awaiting payment" indefinitely unless a recovery worker exists.

### 10.2. Designing with a Stateful Workflow

A generally sounder flow:

```mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT
    PENDING_PAYMENT --> PAYMENT_REQUESTED: Commit order + outbox
    PAYMENT_REQUESTED --> PAID: Provider confirms + DB updated
    PAYMENT_REQUESTED --> PAYMENT_FAILED: Provider explicitly declines
    PAYMENT_REQUESTED --> PAYMENT_UNKNOWN: Timeout / lost response
    PAYMENT_UNKNOWN --> PAID: Reconciled as charged
    PAYMENT_UNKNOWN --> PAYMENT_REQUESTED: Verified uncharged, safe retry
    PAYMENT_FAILED --> CANCELLED: Release reservation
    PAID --> [*]
    CANCELLED --> [*]
```

Typical design:

1. In the first DB transaction, create `PENDING_PAYMENT`, reserve stock per policy, and write outbox `PaymentRequested`.
2. A worker consumes the event and calls the provider using a **stable idempotency key** tied to the payment intent—never generating a new key per retry.
3. On confirmed provider success, the worker writes `PAID` and the next event in a separate DB transaction.
4. On confirmed provider decline, record `PAYMENT_FAILED`; releasing stock or notifying customers gets its own status and retries.
5. On timeout/network drop with unknown outcome, record or hold `PAYMENT_UNKNOWN`, **query provider status via API** or verified webhooks rather than assuming failure.
6. A periodic reconciliation process catches payment intents stuck in intermediate states.

This is a **multi-transaction saga/workflow**. Each step commits locally; the whole workflow achieves **eventual consistency via explicit states**, without any single transaction spanning both DB and provider.

### 10.3. Compensation Is Not a Physical Rollback

If a charge succeeded yet the order cannot finish, a compensating action might be a **refund**. A refund is a **new side effect**, not turning back time:

- The customer may already have received a charge alert.
- Transaction fees or settlement delays may apply.
- The refund itself can time out/fail and require its own retries and idempotency.
- Business rules may mandate manual reconciliation for ambiguous cases.

Never write "if DB commit fails, call refund and treat it as a clean rollback" without durable state, idempotency, and indeterminate-refund handling.

## 11. When `COMMIT` Does Not Return a Certain Outcome

A situation requiring special care:

```text
Service sends COMMIT
Database commits and persists durably
Connection drops before Service receives ACK
Service sees SQLException / timeout
```

Java **cannot assume the transaction did not commit** just because `Connection.commit()` threw an error. Nor can it assume it committed. This is an **ambiguous/unknown commit outcome**.

If the service inserted an order and outbox in that transaction, both rows may already exist despite the client error. Retrying with a **fresh order ID** can create two orders and two events. Design a unique **business request ID**:

```sql
CREATE TABLE order_requests (
    request_id UUID PRIMARY KEY,
    order_id UUID NOT NULL UNIQUE,
    request_fingerprint TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

When the client retries:

1. Reuse the exact `request_id` and business inputs from the first attempt.
2. Look up the record by ID on a sufficiently fresh data source; immediately after a commit error, never trust a lagging read replica as authoritative.
3. If already processed with a matching fingerprint, return the **stored outcome** without repeating side effects.
4. If the same ID arrives with different data, report an idempotency-key conflict.
5. If no record is seen yet, **it is still uncertain** whether the earlier transaction is finishing or reads are stale. Use a retry flow backed by unique constraints, request-tracking status, and time bounds/reconciliation.

`UNIQUE(request_id)` is a crucial defense, yet **does not handle the entire response policy alone**: the application must manage key collisions, in-flight states, and indeterminate transactions.

### 11.1. Retries Must Repeat the Right Business Unit

For deadlocks/serialization failures, the database likely aborted the transaction; retrying typically requires **starting a new transaction and re-running the full read–check–write sequence**. Retrying only the final SQL statement inside a failed transaction or against stale in-memory entities is usually wrong.

For network timeouts on commit or publish, retrying the whole "create order and issue a new charge" flow is dangerous. Retries must anchor on **stable request IDs**, recover prior state first, and apply limits/backoff/jitter.

| Failure Type | Preferred Handling |
| --- | --- |
| DB rollback from deadlock or serialization | Retry entire transaction with backoff if business rules permit |
| Broker temporarily unavailable | Keep in outbox, retry publish with backoff |
| Worker crashes after publish before marking `SENT` | Allow republish with same event ID; consumer deduplicates |
| Client loses DB commit ACK | Query state by business request ID before re-executing |
| Payment provider returns no ACK | Reconcile payment intent by idempotency key |
| Unrecoverable data error | Record failed/dead-letter/quarantine and alert; never retry infinitely |

## 12. Matching Mechanisms to Required Guarantees

| Scenario | Typically Suitable Mechanism | Guarantees / Limits |
| --- | --- | --- |
| Updating multiple tables in one DB | Single service-owned transaction | Atomic across changes in that transaction |
| Evicting a rebuildable cache entry | Best-effort post-commit, paired with TTL/version or repair | Invalidation signal may drop; manage staleness |
| Emitting `OrderCreated` reliably after DB commit | Transactional outbox + worker + retries | Emission intent commits atomically; duplicates possible |
| Consumer updating projection table | Inbox/dedup marker in same tx as projection | At-least-once delivery achieves idempotent DB effects |
| Sending non-critical notification email | `AFTER_COMMIT` best-effort listener or durable queue per SLA | Plain listener does not survive post-commit crash |
| Calling external payment/refund | Durable workflow + provider idempotency + reconciliation | No physical rollback across DB and provider |
| Uploading object storage file + DB metadata | Staging/commit-marker/cleanup or workflow design | Prevents orphan files; DB tx does not roll back object storage |
| Syncing search index | Outbox/CDC + versioned consumer + periodic rebuild | Eventually consistent index; repair path needed |
| Emitting metrics or logs | Best-effort outside business decision path | Metric drops must never roll back business transactions |

### 12.1. CDC Replacing or Complementing an Outbox Publisher

Some systems use **Change Data Capture (CDC)** reading committed changes from database logs to turn outbox inserts into events. This is an alternative to polling tables repeatedly. However:

- CDC still requires configuring retention, snapshots, connectors, offsets, and lag monitoring.
- Events can redeliver after connector restarts or uncommitted offset checkpoints.
- Schema evolution, event ordering, and backlogs still require management.
- Avoid broadcasting raw internal business table changes directly as public events without an explicit versioned domain-event contract.

Combining **outbox + CDC** keeps business decisions inside DB transactions and offloads transport to CDC infrastructure; it does not remove the need for idempotent consumers.

### 12.2. Should You Use Distributed Transactions / Two-Phase Commit?

If every participating resource natively supports distributed transactions and a transaction coordinator exists, **two-phase commit (2PC)** can offer cross-resource atomicity. Weigh coordination overhead, prepared locks held during coordinator outages, operational complexity, and the fact that **most HTTP/SMS/payment providers do not participate in 2PC**.

Never adopt 2PC as the default for general microservice communication. For common HTTP services and brokers, **outbox, idempotency, stateful workflows, and compensation** are usually more manageable when simultaneous atomic commit isn't required. If adopting 2PC, verify real resource and infrastructure support and document partial-failure recovery costs.

## 13. Practicing Failure-Window Testing

Happy-path tests checking only "place order → message appears" **are insufficient**. Test points where processes can crash or networks can drop.

### 13.1. Transaction and Outbox Test Matrix

| Fault Injection Point | What to Verify in Database | What to Verify Externally |
| --- | --- | --- |
| After `UPDATE inventory`, before `INSERT orders` | Stock rolls back if operation fails | `OrderCreated` is not sent |
| After `INSERT orders`, before `INSERT outbox` | On rollback, no committed order remains | No "orphan" event emitted |
| After `INSERT outbox`, before DB commit | On rollback, neither order nor outbox exists | Worker never emits uncommitted events |
| Right after commit, before worker wake-up | Both order and outbox exist | Restarted poller still discovers and sends event |
| Worker crashes right after claiming | Outbox retains event with bounded lease | Another worker claims/retries after lease expiry |
| Broker receives event, worker crashes before `SENT` | Outbox may stay `PROCESSING` | Consumer tolerates redelivered event |
| Consumer writes projection then crashes before ACK | Inbox marker/projection committed | Broker redelivery does not double-count |
| Payment provider charges, ACK lost | Internal state stays `UNKNOWN` | Reconciliation by idempotency key resolves outcome |
| DB commit returns network error after committing | Order/request ID exists or is verified | Client retry with same ID creates no duplicate order |

In Java integration tests, use databases and brokers or test doubles with **fault-injection points**. Never inject crashes in production to test correctness. Tests can use latches, fault hooks, network-blocking proxies, or containers to trigger faults precisely; enforce timeouts and cleanup so tests never hang.

### 13.2. Invariants to Assert

1. **Atomicity:** if the place-order transaction rolls back, `orders` and `outbox_events` have no new rows and stock is untouched.
2. **Durability of intent:** once DB commits, the outbox event persists until workers process it per retention policy.
3. **No lost publish:** simulate crashes at each worker step; valid events eventually deliver upon recovery.
4. **Duplicate tolerance:** deliver the same event ID two or more times; consumers do not compound DB side effects.
5. **Correct retry key:** same request ID + payload creates no duplicate charge/order; same ID + different payload is safely rejected.
6. **Isolation/ordering:** `OrderUpdated(v2)` arriving before `OrderUpdated(v1)` never overwrites newer state with stale state when monotonic versions apply.
7. **Failure isolation:** poison or schema-broken messages do not block the entire backlog forever; retry limits, alerts, and quarantine handle them.

### 13.3. Testing Spring Transaction Events

For `@TransactionalEventListener`, verify at minimum:

- `AFTER_COMMIT` fires when the transaction **genuinely commits**.
- Rolled-back transactions do not trigger `AFTER_COMMIT` listeners.
- Without an active transaction, listeners skip by default unless fallback execution is explicitly enabled.
- Exceptions inside after-commit listeners **are not misread as DB rollbacks**.
- If a listener must write to the DB, a fresh transaction is genuinely created and committed rather than reusing a lingering closed-transaction connection.

Note that tests annotated with `@Transactional` often **auto-roll back**, preventing `AFTER_COMMIT` listeners from firing unless the test commits explicitly. Avoid concluding a listener is broken solely due to test-framework rollback behavior.

## 14. Post-Commit Pipeline Observability and Operations

Outboxes and stateful workflows **do not run unattended** without tracking backlogs, retry failures, and stuck rows.

| Metric | What It Detects | Operational Action |
| --- | --- | --- |
| Count of `PENDING` events over time | Workers falling behind write rate | Check broker health, worker throughput, DB load |
| Age of oldest unsent event | Eventual-delivery delay breaching SLA | Prioritize backlog, investigate head-of-line blocking |
| Count of `PROCESSING` past `locked_until` | Worker crashes or leases too short | Controlled reclaim, check publish latencies |
| Retry rate / `attempt_count` | Flaky network, broker throttling, bad schemas | Exponential backoff, alerting, quarantine/dead-letter |
| Consumer duplicate rate | Worker crashes / lost ACKs / lease expirations | Confirm dedup works, hunt abnormal retry causes |
| Count of `UNKNOWN` payments above threshold | Unverified provider outcomes | Reconciliation, cross-checks, manual intervention |
| Latency from DB commit to event processed | End-to-end eventual consistency time | Track p95/p99 and UX impact |
| Outbox table size and growth rate | Inadequate `SENT` cleanup/retention policy | Batch archive/partition/drop once safe |

**Never delete `PENDING` outbox rows merely because they are old** if they represent unsent required notifications. Distinguish permanently failed events (requiring quarantine and business review), contractually expired events, and processed events past retention. Cleanup must respect audit and replay needs.

### 14.1. Securing Payloads and Operational Data

Outboxes and inboxes are **durable storage**, potentially holding sensitive data longer than expected. Designs should:

- Minimize payloads; prefer non-PII IDs/references when consumers have authorized lookup access.
- Scope worker and consumer privileges under least privilege.
- Apply encryption, retention, and redaction suited to data sensitivity and compliance.
- Avoid logging full payloads on every retry; log event ID, event type, permitted aggregate ID, and correlation ID.
- Validate broker messages at trust boundaries rather than blindly trusting internal events when multiple services can publish.
- Keep payment secrets, auth tokens, and unnecessary customer details out of payloads and headers.

### 14.2. On "Exactly Once" Claims

Many brokers and streaming engines provide transactional or exactly-once semantics within a **bounded scope**, such as topic-to-topic processing inside one platform. That scope **does not extend automatically** to databases, email providers, or payment APIs. Whenever stating "exactly once," specify **for which operation, across which resources, and under which failure models**.

In practice, reliable designs typically combine: **at-least-once delivery + idempotent business effects + reconciliation**. This achieves the exact business outcome desired even when physical messages arrive multiple times.

## 15. Pre- and Post-Commit Design Checklist

When reviewing a Java use case, ask in order:

1. **Which system owns each side effect?** Database, cache, broker, email, payment, object storage, or external API?
2. **Which invariants require atomic commit?** Which DB mutations must share a transaction?
3. **Who owns the transaction?** Service/use case, repository, or transaction manager? Do any repositories commit or close connections prematurely?
4. **Which side effects are irreversible?** What breaks if they fire before DB commit?
5. **Which post-commit side effects must eventually run?** Is intent durably persisted in an outbox or workflow?
6. **What happens on crash at every cut between commit–publish–ACK–mark sent?** Can events be lost or duplicated?
7. **Are consumers idempotent?** Are stable event IDs, inboxes, or dedup markers written in the same transaction as effects?
8. **Can external providers return indeterminate outcomes?** Are provider idempotency keys and reconciliation in place?
9. **Are retries bounded?** Do they separate confirmed rollbacks from unknown outcomes, with backoff/jitter/deadlines?
10. **Does event ordering matter?** Are aggregate versions/sequences and out-of-order handling defined?
11. **Is it observable and repairable?** Do metrics/policies track backlogs, event age, dead letters, unknown payments, timeouts, and retention?
12. **Were failure windows tested?** Crash tests after DB commit and after broker ACK matter more than happy paths alone.

## 16. Self-Check Questions

**Question 1.** A service sends an "Order Confirmed" email after `INSERT`ing the order but before `COMMIT`. If the transaction rolls back, what goes wrong?

**Hint:** The email is already sent and cannot be rolled back by the DB transaction; the recipient believes a non-existent order succeeded. Avoid irreversible side effects pre-commit, or build explicit workflows/compensation if truly necessary.

**Question 2.** Does `@TransactionalEventListener(AFTER_COMMIT)` guarantee an event is sent if the app crashes right after DB commit?

**Hint:** No. The listener depends on the live process remaining up; for guaranteed eventual delivery, record an outbox row in the same transaction as the order.

**Question 3.** Why can an outbox still publish the same event twice?

**Hint:** A broker can accept the event and then the worker crashes before marking `SENT`. On retry, the same event ID can be republished. Consumers need dedup/idempotency.

**Question 4.** Why isn't marking an outbox row `SENT` before receiving the broker ACK a safe way to avoid duplicates?

**Hint:** If publishing fails after marking `SENT`, the worker won't resend and the event can be lost. Usually it is safer to allow potential duplicates and guard effects in consumers.

**Question 5.** A consumer writes its inbox marker, commits, and only then updates the projection. What happens if it crashes between the two steps?

**Hint:** The marker claims the event was processed even though the projection never updated; redeliveries get skipped. Inbox markers and projection updates must share **the same transaction**.

**Question 6.** A payment provider returns a timeout. Can you safely issue a second charge call with a fresh request ID?

**Hint:** No. The provider may already have captured payment. Use a stable idempotency key, query payment intent status, and reconcile.

**Question 7.** After `Connection.commit()` hits a network error, can the service assume the DB definitely rolled back and create a new order?

**Hint:** No. The commit outcome is indeterminate. Use a stable `request_id`, query durable state, and apply idempotent retry policies.

**Question 8.** A system uses Kafka's exactly-once features. Can you conclude that emails and database updates are also exactly-once?

**Hint:** No. Broker/streaming guarantees apply within a specific scope and do not cover DBs, email, or HTTP providers. Define invariants and idempotency for each side effect individually.

**Key takeaway:** **DB transactions confirm data and business intents that commit atomically; external side effects must be coordinated under separate contracts.** Before commit, prioritize validating and writing data that must roll back together; after commit, use callbacks only for best-effort tasks, use **transactional outbox + retries + idempotent consumers** when notifications must not be lost, and use **stateful workflows/sagas + reconciliation** for irreversible side effects like payments that local transactions cannot undo.
