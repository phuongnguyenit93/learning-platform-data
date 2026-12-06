# Handling Dependencies Between Data Access and External Services

In a Java application, a business operation rarely stops at `INSERT` or `UPDATE`. After saving an order, the system may need to call a payment gateway, send an email, publish an event to a message broker, or update a search index. These steps are **coupled at the business level**, yet they do not necessarily belong inside the same technical transaction. If the database commits while the external call fails—or the external service completes while the app drops the connection before receiving the response—the system easily falls into an inconsistent state.

This lesson belongs to the **Application Boundaries** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module covers durable storage principles, data modeling, schemas, queries, indexes, transactions, isolation, and concurrency control—while designing Java persistence boundaries, connection error handling, schema evolution, security, backups, and performance. Within this lesson, the goal is **designing how data operations coordinate with external services** so consistency rules hold, failures are recoverable, and code never assumes a SQL transaction can wrap every external system.

Examples use PostgreSQL, JDBC, and Spring following common practices. Idempotency, callback, ordering, and outcome-verification contracts for **each external service** must be checked individually; they cannot be deduced from Java or SQL syntax alone.

## 1. One Business Operation Spans Multiple Technical Boundaries

Consider creating an order and charging payment:

```text
Client
  |
  v
Order service (Java)
  |-- [A] INSERT orders + order_items in PostgreSQL
  |-- [B] POST /payments to payment provider
  |-- [C] publish OrderPaid to message broker
  `-- [D] send email to customer
```

From a business viewpoint, the user thinks of this as **placing one order**. Technically, at least four systems each maintain their own storage policies, commit points, network protocols, and failure modes. A JDBC transaction governs only statements on **the same database transaction**; it cannot automatically roll back captured funds or sent emails.

| Boundary | Resources and Guarantees | What Is Not Automatically Guaranteed |
|---|---|---|
| **Database transaction** | Atomicity of changes sharing the DB transaction, per isolation and durability settings | That HTTP calls, emails, brokers, or other services succeeded |
| **External HTTP/API** | Outcome per API and provider contract | That a timeout means the provider did nothing |
| **Message broker** | Receives/stores/delivers events per broker config and acknowledgments | Whether consumers processed successfully or merely received the message |
| **Separate consumer** | Mutates consumer's own data in its own transaction | That producer → broker → consumer forms one ACID transaction |

**Foundational principle:** technical boundaries must never be hidden inside abstractions. Spring's `@Transactional` manages the service's DB transaction, yet **does not turn ordinary HTTP requests or message publishes into members of that transaction**.

## 2. Dual Write: The Problem of Writing to Two Systems

A **dual write** occurs when an application must update two independent systems, such as a database and a broker. Either linear order leaves a failure window:

```text
Option 1: commit database -> publish event
  DB commit succeeds
  Process crashes before publish
  => DB has the order; broker never receives OrderCreated

Option 2: publish event -> commit database
  Broker receives OrderCreated
  DB commit fails
  => Consumer receives an event for a non-existent order
```

No simple sequential ordering eliminates both failure windows. Even with `try/catch`, the process can die right after step one; `catch` cannot undo an effect an external system has already confirmed.

### 2.1. Is Calling External Services Inside a DB Transaction Safer?

```java
@Transactional
public void placeOrder(CreateOrderCommand command) {
    Order order = orderRepository.save(newOrder(command));
    paymentClient.charge(order.getId(), command.paymentToken());
    order.markPaid();
}
```

This code carries serious risks:

- The provider **successfully charges**, then the DB transaction rolls back on a later SQL/serialization error → money taken, order never committed.
- The provider **times out** even though it charged → app throws, caller retries, risking a double charge.
- Slow HTTP calls force the transaction to hold **connections, row locks, and snapshots** far longer than necessary, increasing lock waits, deadlocks, and pool exhaustion risk.
- If the provider call succeeds and a subsequent callback/notification fails, DB `ROLLBACK` cannot "unsend" external notifications.

Placing the HTTP call **before** opening the transaction or **after** commit cuts lock hold time, yet **does not solve** cross-system atomicity. You must design intermediate states, idempotency, and recovery grounded in business contracts.

### 2.2. Failure Matrix by Cut Point

| Failure Point | Database | External Service | Safe Conclusion |
|---|---|---|---|
| Before sending HTTP | May be uncommitted | Not yet sent | Can retry transactions confirmed aborted |
| After DB commit, before HTTP | Committed | No request yet | Needs durable work tracking to resume after process restart |
| Waiting for HTTP response | Depends on flow | **May have already processed** | Never infer "not done" from timeout; reconcile with provider |
| HTTP succeeded, DB failed to save outcome | Unreflected external outcome | Side effect likely occurred | Record/reconcile and execute compensation when appropriate |
| DB `COMMIT` timed out / lost ACK | **UNKNOWN to caller** | May have side effects | Use operation ID, query authoritative state; never replay blindly |

`UNKNOWN` describes **the application's certainty**, not a third ACID state stored by the database. What matters is that application code never assumes an exception always equals a failed transaction or failed external action.

## 3. Define the Consistency Contract Before Picking Tools

Before writing code, answer: **what must be true immediately, what may complete later, and within what time bound?**

| Business Requirement | Required Guarantee | Usually Suitable Approach |
|---|---|---|
| Creating an order and line items must succeed/fail together | Atomicity within **one DB** | Single transaction with suitable constraints/locks |
| A saved order must not lose the intent to emit `OrderCreated` | Never lose **event-emission intent** on DB commit | Transactional outbox |
| Payment gateway must not double-charge for the same request | Cross-request/API idempotency | Stable operation ID, provider key, and reconciliation |
| Emails may send asynchronously, yet must not vanish permanently | Controlled redelivery with observable backlog | Queue/outbox, retries, processing status, dedup if needed |
| Multi-service workflow must recover on partial failure | Intermediate states and compensating actions | Saga/orchestration, state machine, reconciliation |
| Reports/search indexes may lag slightly | Eventual consistency within clear bounds | Events/CDC, idempotent consumers, rebuilds, lag monitoring |

**Not everything must synchronize immediately.** For example, an endpoint can return `201 Created` once the order is saved in `PENDING_PAYMENT`, while payment proceeds asynchronously. Yet if the API contract promises `201` means **payment is captured**, the system must hold verified payment proof before returning that status. Endpoint names, HTTP codes, and business statuses must reflect reality accurately.

## 4. Transactional Outbox: Binding Data and Emission Intent

A **transactional outbox** writes **business data** and the **event record to publish** inside **the same database transaction**. When the transaction commits, both persist; when it rolls back, both disappear. Afterward, a worker reads the outbox table and delivers events externally.

```mermaid
flowchart LR
    A[HTTP request] --> B[Java service]
    B --> C[DB transaction]
    C --> D[orders / order_items]
    C --> E[outbox_events]
    E --> F[Outbox dispatcher]
    F --> G[Message broker / external API]
    G --> H[Consumer]
    H --> I[Inbox dedup + DB transaction]
```

### 4.1. Illustrative Schema

```sql
CREATE TABLE orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    operation_id UUID NOT NULL UNIQUE,
    request_hash TEXT NOT NULL,
    customer_id BIGINT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN (
            'PENDING_PAYMENT', 'PAID', 'PAYMENT_FAILED', 'CANCELLED',
            'PENDING_RECONCILIATION', 'REFUND_PENDING'
        )
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id UUID NOT NULL UNIQUE,
    operation_id UUID NOT NULL,
    aggregate_id BIGINT NOT NULL REFERENCES orders(id),
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    delivery_status TEXT NOT NULL DEFAULT 'PENDING',
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    leased_until TIMESTAMPTZ,
    attempts INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    delivered_at TIMESTAMPTZ,
    CHECK (delivery_status IN ('PENDING', 'IN_FLIGHT', 'DELIVERED'))
);

CREATE INDEX idx_outbox_claim
    ON outbox_events (delivery_status, next_attempt_at, id);
```

`operation_id` identifies the **business request** across retries; `event_id` identifies the **event** for consumer deduplication. They relate without having to be identical: one operation can emit several event types with distinct IDs. `request_hash` helps detect clients reusing an operation ID with altered content.

This illustrative schema assumes the application governs status transitions; production requires validating constraints on statuses, retention, leases, and payloads. Never place sensitive payment details like card numbers or secret tokens into payloads/logs without approved justification and protection.

### 4.2. Writing Data and Outbox in the Same Transaction

```sql
BEGIN;

INSERT INTO orders (operation_id, request_hash, customer_id, status)
VALUES (:operation_id, :request_hash, :customer_id, 'PENDING_PAYMENT')
RETURNING id;

-- Assume the application binds :new_order_id from the id returned above.
INSERT INTO outbox_events (
    event_id, operation_id, aggregate_id, event_type, payload
)
VALUES (
    :event_id,
    :operation_id,
    :new_order_id,
    'PaymentRequested',
    jsonb_build_object(
        'orderId', :new_order_id,
        'operationId', :operation_id
    )
);

COMMIT;
```

`:name` parameters are illustrative notation for named-parameter libraries; plain JDBC uses `?` with typed bindings. `RETURNING id` yields a result so the app grabs the ID before running the next statement. In production, `order_items`, inventory checks, and other invariants must also join the appropriate transaction.

**Core invariant:** no new `PENDING_PAYMENT` order exists **without a corresponding payment-request intent** once this transaction commits. Still, the outbox guarantees only that the intent is durably persisted per DB settings—**not that the broker received the message or the provider processed it**.

## 5. Dispatcher: Short Claim, Call External Services Outside the DB Transaction

A common mistake is locking outbox rows with `FOR UPDATE` and **holding the DB transaction open across the HTTP call**. When a provider slows down, workers hold connections and locks far too long. A better pattern is **claiming a batch inside a short transaction**, committing to release locks, then calling external systems and recording results in a separate transaction.

PostgreSQL example for multiple workers claiming with leases:

```sql
BEGIN;

WITH selected AS (
    SELECT id
    FROM outbox_events
    WHERE (
        delivery_status = 'PENDING'
        AND next_attempt_at <= now()
    ) OR (
        delivery_status = 'IN_FLIGHT'
        AND leased_until < now()
    )
    ORDER BY id
    LIMIT 20
    FOR UPDATE SKIP LOCKED
)
UPDATE outbox_events AS e
SET delivery_status = 'IN_FLIGHT',
    leased_until = now() + interval '60 seconds',
    attempts = e.attempts + 1
FROM selected AS s
WHERE e.id = s.id
RETURNING e.id, e.event_id, e.operation_id,
          e.event_type, e.payload, e.attempts;

COMMIT;
```

Once committed, the dispatcher uses the claimed list to call the broker/API **without holding DB locks** during network I/O. Upon receiving provider confirmation per contract, the worker sets `DELIVERED`, `delivered_at`, and clears `leased_until`; if delivery clearly failed, it resets to `PENDING` with `next_attempt_at` and jittered backoff. For **indeterminate** external outcomes, rely on **idempotency keys or reconciliation APIs** before resending.

With multiple workers, an expired lease can be reclaimed by a new worker while the old worker is still running. Production should therefore use a **claim token / lease generation**: each claim writes a unique token, and outcome updates check `WHERE id = ? AND claim_token = ?` to prevent a stale worker from overwriting a newer lease's state. For non-DB side effects, the token only protects DB metadata; **provider idempotency** remains mandatory to prevent duplicates when two workers send the same request.

`SKIP LOCKED` suits queue work distribution because it intentionally skips locked rows and does not provide a consistent snapshot for aggregate reporting. Leases need appropriate durations, renewal for slow tasks, attempt limits, dead-letter/manual review paths, and cleanup of processed rows per retention policy.

### 5.1. Why Can Events Still Be Emitted Twice?

```text
Worker sends PaymentRequested or OrderCreated
Broker/provider confirms receipt
Worker crashes before updating outbox = DELIVERED
Lease expires
Another worker resends the same event_id / operation_id
```

An outbox typically provides **at-least-once delivery**, meaning duplicates can happen. Therefore, consumers or providers must handle requests idempotently. Never claim *end-to-end exactly-once* merely because business rows and outbox rows share a transaction.

## 6. Protecting Consumers with an Inbox and Idempotency

Consumers also have a failure window: updating their own database and crashing before acknowledging the message to the broker. The broker may redeliver. If every receipt blindly applies the same effect again, data gets duplicated.

A simple pattern is **inbox dedup** inside the same transaction as the local effect:

```sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

BEGIN;

INSERT INTO processed_events (consumer_name, event_id)
VALUES (:consumer_name, :event_id)
ON CONFLICT DO NOTHING
RETURNING event_id;

-- If INSERT returns 1 row: apply side effect IN THE SAME DB transaction;
-- if 0 rows: already processed earlier, do not apply again.
-- For example, update a projection or insert a local ledger entry.

COMMIT;
-- Only ACK the broker after the DB transaction commits successfully.
```

If the consumer's transaction rolls back, `processed_events` rolls back too, allowing redelivery to retry cleanly. If the consumer updates multiple DB tables, they must share the transaction with the inbox record. If consumer logic also calls an external API rather than solely writing to the DB, a DB inbox **does not protect that external side effect** unless paired with a separate idempotent step or outbox.

Messages can also arrive **out of order** or delayed. Beyond event-ID dedup, aggregate projections should carry producer-assigned versions/sequences and explicit ordering policies; never let a late `OrderPending` event overwrite an already-applied `OrderPaid` state.

## 7. Java and Spring: Keeping Transaction Boundaries Explicit in Code

### 7.1. Service Model Writing to an Outbox

```java
@Service
public class OrderApplicationService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public OrderApplicationService(
            OrderRepository orders,
            OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public OrderReceipt submit(CreateOrderCommand command) {
        // operationId is assigned once by the caller and kept across retries.
        // Before creating a new record, the service must handle duplicate IDs
        // and verify payload/requestHash per the idempotency contract.
        Order order = orders.createPendingPayment(command);

        outbox.append(new OutboxEvent(
                UUID.randomUUID(),
                command.operationId(),
                order.getId(),
                "PaymentRequested",
                paymentRequestPayload(order)));

        return new OrderReceipt(order.getId(), "PENDING_PAYMENT");
    }
}
```

`OrderRepository`, `OutboxRepository`, `Order`, `OrderReceipt`, `OutboxEvent`, `CreateOrderCommand`, and `paymentRequestPayload` are **illustrative domain code** to be defined in your project. `UUID.randomUUID()` generates a fresh `event_id` per outbox row; if an attempt rolls back and retries, the old row rolls back with it. Still, to guarantee idempotency of **the same request after an uncertain commit**, service logic must check `operationId`, verify the request hash, and avoid creating a duplicate business row if the original request committed.

Crucially, both `orders.createPendingPayment` and `outbox.append` must share **the same physical transaction**. If the outbox accidentally writes to a separate datasource not enrolled in the transaction, atomicity between the two writes disappears. Spring `@Transactional` normally works via transaction interceptors/proxies; self-invocation or mismatched propagation can cause actual boundaries to differ from intent.

Never call `paymentClient.charge(...)` inside `submit`. Payment creation can be executed by the dispatcher or a separate orchestration step **after both the order and outbox have committed**.

### 7.2. Where Are `afterCommit` Hooks Useful?

Spring can run post-commit callbacks to **wake up a dispatcher** or reduce publishing latency, yet a pure in-memory callback is not durable work:

```text
DB commit succeeds
Process crashes before afterCommit callback
=> Callback never runs even though DB committed
```

Therefore, `afterCommit` works as a **notification optimization**, while the outbox table (or equivalent durable mechanism) remains the source of recovery. An `afterCommit` callback also cannot roll back an already-committed DB transaction if publishing fails. If the callback opens a new DB transaction to update status, configure its transaction boundary explicitly; never assume it belongs to the completed transaction.

### 7.3. Direct JDBC Follows the Same Principle

With JDBC, set `connection.setAutoCommit(false)`, write business data and outbox over **the same `Connection`**, and call `commit()` once both succeed. On errors before commit, roll back and return the connection to the pool. If `commit()` loses confirmation, never treat `SQLException` as proof of rollback; reconcile by operation ID before deciding to retry. Ensure `PreparedStatement`, `ResultSet`, and connections close via `try-with-resources` or equivalent management.

## 8. Synchronous Dependencies: Reading External Data Before or After the DB Transaction?

Not every dependency requires an outbox. Some are **data lookups**, such as checking exchange rates, shipping policies, or fraud status before placing an order. Design depends on whether external data must stay strictly consistent with the DB transaction.

| Approach | Advantages | Risks and Limitations |
|---|---|---|
| Call external API **before** DB transaction | Avoids holding DB locks during HTTP wait | External data may shift between lookup and commit; record versions/timestamps if needed for audit |
| Call external API **inside** DB transaction | Linear code, full results available for write decisions | Holds connections/locks long; HTTP cannot roll back with DB; uncertain timeouts |
| Call external API **after** DB commit | Short DB transactions; suited for async handling | Needs durable tracking to resume if process crashes |
| Write **intent** in DB, execute externally via outbox | Recovers unfinished work, easy retries and observability | Eventual consistency, possible duplicate delivery, requires idempotency and worker ops |

For example, when fetching an exchange rate before placing an order: if the price must stay locked to the quote, store `quote_id`, rate, version, and expiration, verifying expiry rules before finalizing. If external prices can change right after lookup, PostgreSQL isolation levels alone cannot guarantee consistency across two systems; you need a **provider-supported price-hold/reservation contract** or explicit re-confirmation per business rules.

Set clear timeouts on synchronous dependencies, cap concurrent connections/requests, and choose *fail-open* vs. *fail-closed* according to risk. Recommendations might safely fall back to cached data, whereas fraud checks or spending limits may demand fail-closed. Never apply one blanket fallback across all dependencies.

## 9. Sagas and Compensating Transactions Across Multiple Services

When a workflow spans operations that cannot fit in a single DB transaction, model it as a **saga**: a stateful sequence of steps paired with **compensating actions** when a downstream step fails.

Example order requiring inventory reservation, payment charge, and shipment booking:

```mermaid
flowchart TD
    A[Create order: PENDING] --> B[Reserve inventory]
    B -->|Success| C[Charge payment]
    B -->|Failure| X[Reject order]
    C -->|Success| D[Book shipment]
    C -->|Failure| E[Release inventory]
    D -->|Success| F[Order CONFIRMED]
    D -->|Failure| G[Refund or void payment]
    G --> H[Release inventory]
    E --> I[Order FAILED]
    H --> I
```

Compensating steps are **not atomic rollbacks**. Refunds can take time, incur fees, be rejected by providers, or need reconciliation; sent emails cannot be "recalled" like a SQL rollback. Sagas therefore need accurate intermediate statuses (`REFUND_PENDING`, `COMPENSATION_FAILED`, etc.), safe retries, operational tooling, and manual intervention paths for prolonged failures.

**Orchestration** uses a coordinator tracking state and driving next steps; **choreography** lets services react to each other's events. Choose based on complexity, step count, and audit needs rather than assuming one style is universally better. For financial flows, store **immutable financial commands and provider evidence**; avoid flipping a `PAID` column directly on an unverified callback.

### 9.1. State Machines Prevent Invalid Transitions

Suppose orders have statuses `PENDING_PAYMENT`, `PAID`, `PAYMENT_FAILED`, and `CANCELLED`. A `PaymentSucceeded` callback arriving **after** an order was cancelled cannot simply set `status='PAID'` without business checks. Enforce a valid transition table via conditional writes:

```sql
UPDATE orders
SET status = 'PAID'
WHERE id = :order_id
  AND status = 'PENDING_PAYMENT';
```

If `UPDATE` returns 0 rows, determine whether it is a duplicate callback, already handled, or a racing transition requiring compensation. Pair this with event ID/inbox tracking in the same transaction and suitable locks/constraints to prevent races. Likewise, a late `PaymentFailed` callback must not overwrite an already-`PAID` order outside an explicit adjustment workflow.

## 10. When Are Distributed Transactions Actually Needed?

Some platforms support **distributed transactions / two-phase commit (2PC)** when all resource managers support the protocol. It can coordinate commits across XA-capable resources, yet brings operational overhead, *in-doubt* blocking states, coordinator coupling, and limited service support.

**A standard payment HTTP API, email service, or ordinary broker does not automatically become an XA participant.** Never add `@Transactional` or JTA annotations assuming external non-DB systems gain global atomicity. When extreme consistency is demanded, weigh 2PC support, availability, coordinator recovery, timeouts, and cost against outbox/saga/constraint designs. In most applications, **local transactions + outbox + idempotency + reconciliation** prove far more practical.

## 11. Retries, Timeouts, and Indeterminate Outcomes

Network faults create a deeper issue than explicit errors: **callers may be unable to tell whether the remote side processed the request or not**.

```text
Order service                          Payment provider
    |  POST /payments --------------------> |
    |                                      | Funds charged and transaction recorded
    |     X <---- response lost ----------- |
    |  timeout                              |
```

After a timeout, retrying with **a fresh payment ID** risks charging twice. Design instead to:

1. Assign a stable **provider idempotency key** per logical charge request, persisted in the DB tied to the operation ID.
2. Check **scope and TTL** of provider idempotency; never assume every API retains keys forever or accepts arbitrary payloads under the same key.
3. On ambiguous responses, query the provider via a **transaction lookup or reconciliation API** before issuing new commands. When retrying, keep the exact same idempotency key and payload if the contract allows.
4. Record `UNKNOWN`/`PENDING_RECONCILIATION` in business state when proof is missing rather than guessing `FAILED` or `PAID`.
5. Apply **exponential backoff with jitter**, max attempts, deadlines, and retry budgets to avoid retry storms when providers or DBs degrade.

Database `COMMIT` outcomes can also be indeterminate if connectivity drops while awaiting confirmation. Distinguish **confirmed DB aborts** (such as PostgreSQL `40001`/`40P01`) from **lost commit proof**. In the latter case, never blindly re-run operations causing external effects; query authoritative state by operation ID, keeping in mind replicas may lag.

## 12. Read Consistency: What Do Users See While Work Is In Flight?

With outbox/sagas, many steps finish **asynchronously**. UIs and APIs must model intermediate states intentionally:

- `PENDING_PAYMENT`: order and payment intent saved; **no confirmation of completed payment yet**.
- `PAID`: verified payment success per provider contract, applied locally in DB.
- `PAYMENT_FAILED`: provider explicitly declined or workflow confirmed valid failure; do not apply this label to every timeout.
- `PENDING_RECONCILIATION`: external result must be queried; cannot conclude success or failure yet.
- `REFUND_PENDING`: compensation decided, yet **no confirmation of completed refund yet**.

APIs returning early can respond with `202 Accepted` alongside `operation_id` and a status polling endpoint; never return `PAID` merely because `PaymentRequested` was enqueued. Set timeouts and **convergence latency SLOs**—e.g., percentage of operations completing within target time—rather than measuring only the initial DB write latency.

Eventual consistency never means "eventually right by magic" without workers, retries, deduplication, dead-letter queues, and backlog monitoring. Operate processes that drive intermediate states to confirmed outcomes or manual resolution.

## 13. Security and Trust Boundaries

External services may be operated by third parties with separate credentials and lower trust than internal databases. Application boundaries should enforce:

- **Authenticate callbacks/webhooks** via signatures, timestamps, replay protection, and provider checks; never mark an order paid solely from an unverified JSON payload claiming `status=SUCCESS`.
- **Keep secrets out of outbox payloads and logs.** Store only fields consumers need, apply appropriate encryption/retention and access controls, and handle payment tokens per provider security requirements.
- **Allow only configured endpoints** on outbound service calls to prevent SSRF from user-supplied URLs.
- **Scope permissions per operation** and follow least-privilege DB grants for workers/consumers; never give dispatchers broad write access to unrelated data.
- **Treat message/webhook data as untrusted** using schema validation and deduplication; version payloads for safe evolution.
- **Avoid broadcasting PII** in events; prefer reference IDs or redaction where downstream systems do not need sensitive details.

Security underpins **business truth**: unauthenticated webhooks can mark orders falsely paid regardless of how solid your outbox architecture is.

## 14. Observability, Reconciliation, and Operational Recovery

Resilience depends on spotting and unsticking **stalled work**, not just catching exceptions in Java methods.

| Signal | Why It Matters |
|---|---|
| Count and max age of `PENDING`/`IN_FLIGHT` outbox rows | Detects stopped workers or growing backlogs |
| Latency from DB commit to broker/provider ACK | Measures eventual-consistency lag |
| Publish failure rate and attempt distribution | Distinguishes transient blips from unhealthy dependencies |
| Expired leases and reclaimed jobs | Reveals worker crashes, slow execution, or overly short leases |
| Duplicate events dropped by inbox | Verifies dedup and flags abnormal retry spikes |
| Count of `PENDING_RECONCILIATION` payments | Surfaces ambiguous commit/API outcomes |
| Pending or failed compensation steps | Prevents sagas from stalling silently |
| Connection pool usage, tx duration, lock waits | Exposes external calls stretching DB transactions |

Attach `operation_id`, `event_id`, `aggregate_id`, `provider_request_id`, and confirmed status to traces. Scrub tokens, card data, secrets, and unneeded personal details from logs. Never use per-request IDs as **high-cardinality metric labels**.

Periodic reconciliation should pull **authoritative sources** from each system (e.g., provider payment ledgers) and match against operation IDs, order statuses, outbox records, and ACK proofs. When two sources diverge, run state machines handling late, duplicate, or missing events rather than ad-hoc manual edits lacking audit trails. Build idempotent repair jobs, exception reports, and runbooks for manual intervention on truly ambiguous cases.

## 15. Testing Critical Failure Windows

A unit test proving `orders.save()` and `outbox.save()` were called does not prove crash resilience. Test these **failure windows**:

| Test | How to Simulate | What to Verify |
|---|---|---|
| Failure after order `INSERT`, before outbox `INSERT` | Throw exception before second statement | Both order and outbox roll back; no half-written state |
| Crash after DB commit, before publish | Kill/stop process right after commit | `PENDING` outbox row exists; dispatcher resumes on restart |
| Provider completes charge, response lost | Drop response / fault injection | Retry with **same idempotency key** or reconcile; never charge twice |
| Broker ACKs before worker marks outbox | Stop dispatcher at cut point | Event can redeliver; consumer deduplicates properly |
| Consumer commits DB before ACKing broker | Inject error before ACK | Broker redelivers; inbox prevents applying local effect twice |
| Multiple workers claim concurrently | Run parallel workers with leases and `SKIP LOCKED` | No double-claiming while lease active; stale worker cannot overwrite newer claim |
| Late or out-of-order callbacks | Deliver `PaymentFailed`/`PaymentSucceeded` in swapped orders | State machine rejects invalid transitions |
| Ambiguous DB commit outcome | Drop connection while awaiting commit | System looks up by operation ID; never blindly creates new writes |
| Saga compensation fails | Simulate repeated refund API errors | `REFUND_PENDING` retries safely and triggers alerts |

In integration tests, exercise **real transaction boundaries** (datasources, transaction managers, propagation), unique constraints, isolation, and repository behavior. Never inject network faults into production to prove correctness. For concurrency tests, use barriers/latches to control execution order rather than `sleep`ing and hoping a race happens.

## 16. Data – External Service Boundary Checklist

Before shipping a workflow touching both a database and external dependencies, answer:

1. **Which invariants must be atomic in the DB?** Put related writes in the same transaction with suitable constraints.
2. **Which calls cross outside the DB?** Document target systems, timeouts, idempotency, lookup APIs, and error policies for each.
3. **What if a crash happens between two steps?** Use an outbox or durable job tracking when later steps must eventually run.
4. **What if a response is lost after the effect occurred?** Reconcile via stable operation IDs rather than replaying with fresh IDs.
5. **What if events arrive multiple times or out of order?** Use inbox dedup, sequences/versions, and transition-checking state machines.
6. **What if downstream steps fail persistently?** Enforce retry budgets/backoff, deadlines, dead-lettering, compensation, and manual handling.
7. **Do transactions hold locks waiting on HTTP?** Shorten transactions, claim jobs then call externally, and avoid holding idle connections.
8. **What evidence backs API responses?** Distinguish `PENDING`, `CONFIRMED`, `FAILED`, and `UNKNOWN` unambiguously.
9. **Are data and access secure?** Authenticate webhooks, protect credentials, minimize sensitive payloads, and restrict worker privileges.
10. **Which failure windows are monitored and tested?** Track backlog/lag metrics, trace operation/event IDs, and integration-test crashes, duplicates, and timeouts.

**Conclusion:** Accessing data and calling external services belong to one business process yet typically span **independent transactions**. Reliable systems never disguise this boundary: they persist intents durably, expose explicit intermediate states, enable controlled retries, deduplicate deliveries, reconcile indeterminate outcomes, and compensate when needed. In Java, solid persistence design ensures not only that SQL commits cleanly, but also that workflows **resume safely after crashes, timeouts, or late responses**.
