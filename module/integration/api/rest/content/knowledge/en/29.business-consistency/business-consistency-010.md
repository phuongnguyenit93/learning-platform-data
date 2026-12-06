# Avoiding Holding Database Transactions While Waiting on External APIs

A REST API often needs to write local data while also calling an external system: payment gateways, shipping carriers, identity verification, ERPs, or notification services. A deceptively convenient pattern is opening a database transaction, updating rows, calling the external API, and finally running `COMMIT`. When the external API lags or drops its connection, the database transaction is stuck waiting on an operation outside the database's control. This hurts throughput, increases lock contention, and leaves business state hard to recover.

In the **Business Consistency** topic of the **INTEGRATION_API_REST** module, this lesson teaches how to place transaction boundaries in Java/Spring REST APIs: keep transactions short, expose processing states, and use idempotency and transactional outboxes for reliable external communication.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Spot where `@Transactional` wraps an HTTP call and analyze its impact on connections, locks, timeouts, and concurrency.
2. Design a **short state write → end transaction → external API call → write outcome in a new transaction** flow.
3. Explain why two local transactions still **do not** create an ACID transaction spanning an external system.
4. Use **intermediate states, idempotency keys, transactional outboxes, retries, and reconciliation** to handle failures and indeterminate outcomes.
5. Apply transaction boundaries properly with Spring `@Transactional` and test timeouts, crashes, retries, and duplicate suppression.

## 2. Problem: An HTTP Call Extends Transaction Lifetime

Consider a payment-collection endpoint:

```http
POST /orders/6b4e.../pay HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: pay-req-862
Content-Type: application/json

{"paymentMethodId":"pm-123"}
```

A flawed implementation:

```java
@Service
public class PaymentService {
    private final OrderRepository orders;
    private final ExternalPaymentClient paymentClient;

    public PaymentService(OrderRepository orders,
                          ExternalPaymentClient paymentClient) {
        this.orders = orders;
        this.paymentClient = paymentClient;
    }

    @Transactional
    public PaymentReceipt pay(UUID orderId) {
        Order order = orders.findByIdForUpdate(orderId); // locks row
        order.setStatus(OrderStatus.PAYING);

        // WRONG: network call executes before COMMIT.
        PaymentReceipt receipt = paymentClient.charge(
                order.getId(), order.getAmount());

        order.setPaymentReference(receipt.reference());
        order.setStatus(OrderStatus.PAID);
        return receipt; // COMMIT happens after method exits
    }
}
```

Suppose the payment gateway takes 2.5 seconds to respond. During that time:

- The transaction stays open, and the `orders` row locked via `SELECT ... FOR UPDATE` remains unreleased.
- The JDBC connection backing the transaction stays pinned; other requests wait on the connection pool.
- Concurrent operations on the same order block on the lock, compounding tail wait times.
- If the request times out or the app thread aborts, the payment gateway may **have succeeded** even though the local transaction rolls back.

```mermaid
sequenceDiagram
    autonumber
    participant A as REST API
    participant DB as Database
    participant P as Payment API
    A->>DB: BEGIN; SELECT FOR UPDATE
    DB-->>A: Row locked
    A->>P: POST /charges
    Note over A,DB: Transaction and lock remain open
    P-->>A: Responds after 2.5 seconds
    A->>DB: UPDATE; COMMIT
    DB-->>A: Completed
```

An important distinction: **not every `SELECT` holds a row lock until `COMMIT`**. Lock types and blocking depend on `SELECT FOR UPDATE`, `UPDATE` operations, isolation level, and the database engine. Even so, keeping a transaction open and holding resources after SQL statements already incurs substantial overhead. Some drivers/pools acquire connections lazily, so you should not claim every transaction pins a connection the instant a method starts; in this example, SQL has already run and locked a row, so resources are actively tied up.

### 2.1. Impact on Throughput

Suppose a connection pool has 40 connections and each request holds a connection for ~2 seconds waiting on an external API. A rough saturated upper bound is around:

```text
40 connections / 2 seconds = 20 transactions/second
```

If actual SQL work takes only 30 ms and the transaction closes before calling the external API, the connection-occupancy ceiling becomes orders of magnitude higher. This is only a qualitative illustration—throughput is also constrained by CPU, locks, I/O, other waits, pool tuning, and latency distributions—but the contrast explains why wrapping network I/O in transactions bottlenecks the whole service.

### 2.2. Timeouts and Rollbacks Do Not Undo External APIs

`@Transactional(timeout = 3)` does not turn an HTTP call into a rollbackable database operation. Spring, JDBC, transaction manager, and HTTP client timeouts work differently; a transaction timeout **is not guaranteed** to interrupt a blocking network call immediately. Even when the transaction rolls back, the payment gateway, shipping carrier, or email API may already have completed its action.

Dangerous failure chain:

```text
Payment Provider records charge successfully
    ↓
Application hits read timeout and assumes failure
    ↓
DB rolls back update to PAID
    ↓
Client retries POST; application calls charge again
    ↓
Risk of double charging
```

**ACID protects only changes inside participating transactional resources.** Payment gateways called over HTTP do not join your database transaction. Raising isolation levels, adding `REQUIRES_NEW` arbitrarily, or holding locks longer cannot make two independent systems one atomic transaction.

## 3. Placing Transaction Boundaries in the Right Spot

Core rule:

> A database transaction should wrap only the reads and writes that must be mutually consistent; never wrap HTTP waits, RPCs, broker calls, or unbounded slow tasks.

A minimal three-step flow:

1. **Transaction A (short):** validate preconditions and persist an intermediate state like `PAYMENT_PENDING`; commit.
2. **Outside any transaction:** call the payment API with timeouts, a stable request key, and idempotency rules.
3. **Transaction B (short):** record the outcome conditionally against current state; commit.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Spring Service
    participant DB as Database
    participant P as Payment API
    C->>S: POST /pay
    S->>DB: TX A: write PAYMENT_PENDING
    DB-->>S: COMMIT
    S->>P: POST /charges (no DB TX)
    P-->>S: Receipt or error/timeout
    S->>DB: TX B: conditional state transition
    DB-->>S: COMMIT
    S-->>C: Result / status
```

This avoids holding locks across provider waits, yet introduces a **gap between commits**: the process could die right after saving `PAYMENT_PENDING` before calling the provider, or die after the provider charged the card before saving `PAID`. Thus, two short transactions solve resource contention; ensuring business completion requires a recovery mechanism on top.

### 3.1. Intermediate States Are Part of the Business Contract

Example design:

| Status | Meaning | Permitted Actions |
|---|---|---|
| `PAYMENT_PENDING` | Order accepted and awaiting payment processing | Workers may claim it; clients can inspect status |
| `PAYMENT_PROCESSING` | A worker claimed execution under a lease | Track lease; limit parallel duplicate charges |
| `PAID` | Verified provider acceptance of payment | Proceed to fulfillment or next step |
| `PAYMENT_FAILED` | Provider confirmed terminal rejection without charging | Return business error; allow a new payment attempt per policy |
| `PAYMENT_UNKNOWN` | Outcome indeterminate (e.g., read timeout post-send) | Look up/reconcile before deciding to retry or refund |
| `CANCELLED` | Order cancelled per business rules | Must handle races with in-flight charges |

Never automatically treat `timeout` as `PAYMENT_FAILED`. A timeout only means the caller did not receive an answer within its wait limit.

### 3.2. Synchronous Call vs Asynchronous Outbox

| Criterion | External Call Between Two Short TXs | Transactional Outbox + Worker |
|---|---|---|
| Client needs immediate result | Can respond directly if provider responds fast enough | Usually returns in-progress status |
| Crash recovery | Needs extra sweeper logic to find stranded tasks | Durable event/work row in DB for workers to pick up |
| Complexity | Fewer moving parts initially | Requires outbox, worker, claim/lease, and monitoring |
| Consistency | Still eventually consistent between DB and provider | Still eventually consistent; easier to coordinate retries/reconciliation |
| Best suited for | Read-only lookups, low-risk tasks, fast calls with clear fallbacks | Payments, shipping, ERPs, critical events that cannot be dropped |

If an external call only **reads** data, fetch a snapshot/ID in a short transaction, commit, call the external REST API, and open a new transaction checking the version before updating. If the external call creates **non-rollbackable side effects** (charging money, creating shipments), persist durable intent and add reconciliation.

## 4. Standard Pattern for Critical Work: Transactional Outbox

Instead of committing an order and firing an untracked HTTP request, persist both the **order** and the **intent to call the external API** inside one database transaction. A worker reads committed intents, calls the provider outside any transaction, and records the result in a separate short transaction.

```mermaid
flowchart TD
    A["POST /orders with Idempotency-Key"] --> B["TX 1: create Order PAYMENT_PENDING"]
    B --> C["Same TX 1: write PaymentOutbox"]
    C --> D["COMMIT"]
    D --> E["HTTP 202 + Location"]
    D --> F["Worker claims outbox in short TX"]
    F --> G["Call Payment Provider outside transaction"]
    G --> H{"Outcome?"}
    H -->|"Succeeded"| I["TX 2: PAID and complete outbox"]
    H -->|"Definitively rejected"| J["TX 2: PAYMENT_FAILED"]
    H -->|"Timeout or unknown"| K["TX 2: PAYMENT_UNKNOWN, schedule reconciliation"]
    I --> L["GET /orders/{id}: PAID"]
    J --> L
    K --> L
```

Because order and outbox commit atomically, no committed `PAYMENT_PENDING` order lacks a tracked work item when writes follow the path properly. However, workers can resend HTTP requests on crashes, so **an outbox gives at-least-once dispatch, not automatic single execution at the provider**.

### 4.1. Example Table Design

PostgreSQL illustration:

```sql
CREATE TABLE orders (
    id                uuid PRIMARY KEY,
    tenant_id         uuid NOT NULL,
    client_request_id text NOT NULL,
    request_hash      text NOT NULL,
    amount            numeric(19, 2) NOT NULL,
    currency          char(3) NOT NULL,
    status            text NOT NULL,
    provider_charge_id text,
    version           bigint NOT NULL DEFAULT 0,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_order_request UNIQUE (tenant_id, client_request_id),
    CONSTRAINT ck_order_amount CHECK (amount > 0)
);

CREATE TABLE payment_outbox (
    id              uuid PRIMARY KEY,
    order_id        uuid NOT NULL REFERENCES orders(id),
    status          text NOT NULL,
    attempts        integer NOT NULL DEFAULT 0,
    next_attempt_at timestamptz NOT NULL DEFAULT now(),
    lease_until     timestamptz,
    lease_token     uuid,
    created_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_payment_request UNIQUE (order_id)
);

CREATE INDEX idx_outbox_dispatch
    ON payment_outbox (status, next_attempt_at, created_at);
```

Unique key `(tenant_id, client_request_id)` prevents duplicate orders when clients retry the same command. `request_hash` rejects reusing a key with a modified payload. A unique constraint on `payment_outbox(order_id)` fits when **each order triggers at most one primary charge**. If the domain allows multiple independent payment attempts, model a separate `payment_attempt` table with its own ID and unique constraints instead of forcing every attempt into one row.

Protect transaction IDs, idempotency keys, and sensitive values under data-security policies; never put access tokens, PAN/CVVs, or provider credentials in plaintext logs or outbox tables.

### 4.2. REST Endpoint Accepting Work

Example HTTP contract:

```http
POST /orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: order-client-7b13

{"amount":150000,"currency":"VND"}
```

The server authenticates the user, canonicalizes input, and binds the key to tenant, caller, and payload. Within one transaction, it inserts a `PAYMENT_PENDING` order and an outbox row. Once committed, the API responds:

```http
HTTP/1.1 202 Accepted
Location: /orders/8d74bf44-e4ad-4c71-97f8-6f0bbde72818
Content-Type: application/json
Retry-After: 2

{
  "id": "8d74bf44-e4ad-4c71-97f8-6f0bbde72818",
  "status": "PAYMENT_PENDING",
  "statusUrl": "/orders/8d74bf44-e4ad-4c71-97f8-6f0bbde72818"
}
```

`202 Accepted` signals the request was accepted for deferred processing, **not** that payment succeeded. `Location` points to a queryable status resource. `Retry-After: 2` merely hints at polling timing based on operational sizing and is not mandatory for every `202`. In resource-oriented APIs where creating the order itself is the primary outcome, returning `201 Created` with `PAYMENT_PENDING` status is also valid—keep documentation consistent.

Retries with the same tenant + `Idempotency-Key` and identical payload return the same resource per contract. Same key with a different payload must be rejected cleanly (e.g., `409 Conflict`). Enforce uniqueness/atomic inserts in the database to handle concurrent retries rather than `SELECT`-then-`INSERT`.

Client checks progress:

```http
GET /orders/8d74bf44-e4ad-4c71-97f8-6f0bbde72818 HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "8d74bf44-e4ad-4c71-97f8-6f0bbde72818",
  "status": "PAID",
  "paymentReference": "ch_284"
}
```

GET must enforce **owner/tenant authorization**, never allowing callers to guess IDs to inspect another user's payment status.

## 5. Spring: Separating Transaction Managers from Network Callers

### 5.1. Creating Business Intent in a Short Transaction

This example focuses on transaction boundaries. Repository and mapper types are domain interfaces implemented with Spring Data JPA/JDBC; `insertOrLoadEquivalent` must execute atomically using the unique constraint and verify `request_hash`.

```java
@Service
public class OrderCommandService {
    private final OrderStore orders;
    private final PaymentOutboxStore outbox;

    public OrderCommandService(OrderStore orders,
                               PaymentOutboxStore outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public UUID accept(CreateOrderCommand command) {
        // Uses UNIQUE (tenant_id, client_request_id);
        // same key with different payload => reject.
        InsertOutcome result = orders.insertOrLoadEquivalent(command);

        if (result.created()) {
            // Write outbox in the EXACT SAME transaction that creates the order.
            outbox.insertPending(
                    UUID.randomUUID(),
                    result.orderId());
        }
        return result.orderId();
    }
}
```

Here, `CreateOrderCommand` carries validated tenant, client request key, amount, and currency; `InsertOutcome` holds `orderId` and a `created` flag. Zero HTTP calls happen inside the `@Transactional` method.

Remember that standard Spring `@Transactional` operates via proxies. Calling `this.markPaid()` inside the same object can **fail to start a transaction** due to self-invocation. Separate `OrderCommandService`, `OutboxTxService`, and the worker into distinct Spring beans.

### 5.2. Worker Claims Work, Calls Provider, Updates Outcome

```java
@Component
public class PaymentWorker {
    private final OutboxTxService tx;
    private final ExternalPaymentClient paymentClient;

    public PaymentWorker(OutboxTxService tx,
                         ExternalPaymentClient paymentClient) {
        this.tx = tx;
        this.paymentClient = paymentClient;
    }

    @Scheduled(fixedDelay = 500)
    public void runBatch() {
        // claimBatch opens and commits its own transaction, returning claimed jobs.
        for (ClaimedPayment job : tx.claimBatch(1)) {
            try {
                // NO @Transactional on runBatch or charge().
                // Use the exact same key on every retry of this job.
                PaymentReceipt receipt = paymentClient.charge(
                        job.orderId(),
                        job.id().toString());

                tx.markPaid(job, receipt);  // fresh, short transaction
            } catch (UnknownPaymentOutcomeException e) {
                // Never assume failure after a read timeout.
                tx.scheduleReconciliation(job);
            } catch (TransientPaymentException e) {
                tx.rescheduleWithBackoff(job);
            } catch (DefinitivePaymentRejectedException e) {
                tx.markFailed(job, e.reasonCode());
            }
        }
    }
}
```

`ClaimedPayment` and the exceptions represent domain types. Enable scheduling on the application (e.g., `@EnableScheduling`). `ExternalPaymentClient` must configure explicit connect/read timeouts and classify HTTP/transport failures cleanly; some APIs return decline codes inside HTTP `200` bodies, so read the provider's contract carefully.

`OutboxTxService` lives in its own Spring bean:

```java
@Service
public class OutboxTxService {
    private final OutboxRepository outbox;
    private final OrderRepository orders;

    public OutboxTxService(OutboxRepository outbox,
                           OrderRepository orders) {
        this.outbox = outbox;
        this.orders = orders;
    }

    @Transactional
    public List<ClaimedPayment> claimBatch(int maxItems) {
        return outbox.claimWithLease(maxItems);
    }

    @Transactional
    public void markPaid(ClaimedPayment job, PaymentReceipt receipt) {
        // Verify lease_token so a stale worker never overwrites a newer one.
        if (!outbox.lockIfLeaseCurrent(job.id(), job.leaseToken())) {
            return;
        }

        // Conditional UPDATE on business status.
        boolean moved = orders.markPaidIfPending(
                job.orderId(), receipt.reference());

        if (moved) {
            outbox.markCompleted(job.id(), job.leaseToken());
        } else {
            // E.g. order already CANCELLED: still needs reconciliation/refund
            // because the provider already charged successfully.
            outbox.flagForReconciliation(job.id(), job.leaseToken());
        }
    }

    @Transactional
    public void scheduleReconciliation(ClaimedPayment job) {
        outbox.markOutcomeUnknownIfLeaseCurrent(
                job.id(), job.leaseToken());
    }

    @Transactional
    public void rescheduleWithBackoff(ClaimedPayment job) {
        outbox.retryLaterIfLeaseCurrent(
                job.id(), job.leaseToken());
    }

    @Transactional
    public void markFailed(ClaimedPayment job, String reasonCode) {
        if (outbox.lockIfLeaseCurrent(job.id(), job.leaseToken())) {
            orders.markFailedIfPending(job.orderId(), reasonCode);
            outbox.markCompleted(job.id(), job.leaseToken());
        }
    }
}
```

These repository methods are **illustrative contracts**, not built-in Spring Data methods: implement their SQL and verify atomicity. For example, `markPaidIfPending` runs `UPDATE orders SET ... WHERE id = :id AND status IN ('PAYMENT_PENDING', 'PAYMENT_PROCESSING', 'PAYMENT_UNKNOWN')` and inspects the updated row count; handle idempotently if already `PAID` with the same reference, or escalate to reconciliation on conflicting states. Lease verification, order update, and outbox completion must share one transaction.

Notice every `paymentClient.charge(...)` executes **after** `tx.claimBatch(...)` commits and **before** `tx.markPaid(...)` opens a new transaction. That guarantees no DB transaction stays open during HTTP I/O. Putting `@Transactional(propagation = REQUIRES_NEW)` on the update method does not save a broken design if an outer `@Transactional` method wraps the provider call; that outer transaction still holds locks and connections while waiting.

### 5.3. Concurrent Claiming Without Holding Row Locks During HTTP

In PostgreSQL, claim work in a single SQL statement inside a **short transaction**:

```sql
WITH selected AS (
    SELECT id
    FROM payment_outbox
    WHERE (status = 'PENDING'
           AND next_attempt_at <= now())
       OR (status = 'PROCESSING'
           AND lease_until < now())
    ORDER BY created_at, id
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE payment_outbox AS p
SET status = 'PROCESSING',
    attempts = attempts + 1,
    lease_until = now() + interval '30 seconds',
    lease_token = gen_random_uuid()
FROM selected
WHERE p.id = selected.id
RETURNING p.id, p.order_id, p.lease_token;
```

Only after the statement and claiming transaction commit does the worker call HTTP. `SKIP LOCKED` keeps workers from queuing behind locked rows. `lease_until` recovers jobs abandoned by crashed workers, while `lease_token` acts as a **fencing token** stopping a stalled worker from overwriting outbox state after losing ownership; when strict monotonic ordering across claims is required, use a monotonically increasing generation instead of a UUID.

This sequential worker claims one job per cycle so additional jobs do not sit leased in memory waiting their turn. When scaling to batches or parallel execution, cap concurrency and set leases longer than local queue wait plus HTTP timeout, or renew leases while running. If a lease expires while an old HTTP call is still in flight, two workers can send concurrent requests. **Leases and fencing do not prevent duplicate execution at the provider**: always send a stable idempotency key, such as `payment_outbox.id`, across all attempts of the same payment intent.

On databases other than PostgreSQL, syntax, lock modes, and `SKIP LOCKED` support vary; use your database's equivalent claiming pattern.

## 6. Indeterminate External Outcomes: Idempotency and Reconciliation

Separate three outcomes:

- **Confirmed success:** provider returns a charge ID and confirms capture; conditionally update order to `PAID`.
- **Confirmed failure:** provider permanently rejects per contract (e.g., card declined, guaranteed no charge); update to `PAYMENT_FAILED`.
- **Unknown:** timeout, dropped connection after sending body, crash before reading response, or provider returns a pending state; move to `PAYMENT_UNKNOWN` and look up/reconcile.

### 6.1. Two Distinct Levels of Idempotency

| Level | Key | What It Deduplicates |
|---|---|---|
| Client → Our REST API | `Idempotency-Key` bound to tenant and payload hash | Two `POST /orders` calls never create two orders/outboxes |
| Worker → Payment Provider | Stable key derived from payment intent or outbox ID | Retries after crash/timeout never create two charges if provider honors contract |

Never generate a fresh random key on worker retries. Check the provider's contract for key TTL, payload mismatch handling, and replay semantics. If a provider **lacks reliable idempotency**, never automatically retry a charge after an indeterminate outcome; query transaction status by business reference, reconcile settlement data, or escalate manually first.

### 6.2. Crash Recovery at Every Point

| Crash Point | Remaining State | Recovery Path |
|---|---|---|
| Before `COMMIT` of order + outbox | Both order and outbox rolled back | Client retries with the same request key |
| After `COMMIT`, before worker claims | Outbox `PENDING` | Next worker picks up the job |
| After claim, before HTTP call | Outbox `PROCESSING` with lease | Lease expires; another worker reclaims |
| Provider charged, before DB `PAID` | DB still pending/processing; provider may have completed | Look up by provider key/idempotency; update state conditionally |
| After `PAID`, before HTTP response to client | Order `PAID` committed | Client GETs status or retries same key; no second charge |

This is **eventual consistency**: temporarily, DB and provider can disagree on final state. Define reconciliation target times, stale-job sweepers, bounded retries, and overdue alerts.

### 6.3. Controlling Concurrent State Transitions

Suppose a user cancels an order right as the worker collects payment. If cancellation commits `CANCELLED` while the provider successfully charged the card, the worker's conditional `PAID` update affects `0` rows. That cannot be dismissed as a "harmless no-op."

Define explicit rules: block cancellation while payment is in flight, queue cancellation pending outcome, or run a **compensating action** such as refunding once the charge is confirmed. Optimistic `version` checks and `UPDATE ... WHERE status = ...` prevent lost DB updates, **but never undo provider-side charges**.

A Saga/compensation workflow models these steps cleanly. Keep each step safely re-executable, recording state history and external references for investigation.

## 7. Timeouts, Retries, Rate Limiting, and Preventing Retry Storms

Moving external calls out of transactions does not allow unbounded waiting. Enforce limits on workers:

- Explicit **HTTP connect/read/response timeouts**, shorter than or aligned with lease/deadline bounds.
- **Max attempts and exponential backoff with jitter** for safely repeatable transient errors.
- **Retry budgets and concurrency limits** per provider/tenant to avoid exhausting connections or triggering retry storms.
- **Circuit breakers** plus handling `429 Too Many Requests`, `503 Service Unavailable`, and `Retry-After` per provider contract.
- **Dead-letter / reconciliation queues** and alerts once retries exhaust—never drop an outbox row without a resolved business state.

Example provider response:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
Content-Type: application/problem+json

{"type":"about:blank","title":"Too Many Requests","status":429}
```

The worker should not retry immediately. Update `next_attempt_at` in a short transaction honoring the provider's hint (after parsing `Retry-After` formats safely and applying maximum bounds). For providers without idempotent charges, timed-out requests must still enter reconciliation before resending, regardless of generic retry rules.

Place retry limits at the owning layer. If an API Gateway, internal service, and worker each independently retry one operation, total attempts multiply across layers; configure and measure total amplification explicitly rather than tracking only incoming HTTP request counts.

## 8. Common Anti-Patterns When Fixing Long Transactions

| Approach | Why It Is Insufficient or Wrong | Appropriate Alternative |
|---|---|---|
| Increasing `@Transactional(timeout = 30)` | Holds resources even longer; never makes HTTP atomic | Move HTTP outside transactions; set independent HTTP timeouts |
| Adding `REQUIRES_NEW` around post-HTTP save inside an outer `@Transactional` | Outer transaction still pins locks/connections across HTTP | Remove outer transaction around HTTP; split coordinator and TX beans |
| Calling HTTP inside `@TransactionalEventListener(AFTER_COMMIT)` | Post-commit callback is not durable if process crashes before/during send | Durable outbox written in the same TX + replayable worker |
| Using `@Async` alone for external API calls | Asynchronous thread execution is not durable; crashes drop tasks | Durable outbox/queue with persisted intent, retries, and ACKs |
| Publishing to message broker right after DB commit | Crash window between DB commit and publish drops events | Transactional outbox/CDC or an explicit dual-write protocol |
| Rolling back on provider timeout | Cannot roll back an external charge | `PAYMENT_UNKNOWN`, idempotency, and status lookup |
| Relying on `SELECT FOR UPDATE` to stop duplicate calls | DB locks do not span HTTP providers and stretch transactions | Short claims, leases/fencing, and provider-side idempotency |
| Wrapping an entire Saga in one DB transaction | Long-lived transaction defeating state separation | Multiple short transactions with explicit states and compensation |

"Send email after commit" might tolerate occasional loss for low-priority notices, yet whenever delivery must be guaranteed, `AFTER_COMMIT` should only act as an optional **latency optimization trigger**—the durable outbox remains the source of recovery.

## 9. Observability and Operations

Measure both **DB transaction health** and **business progress**:

| Metric Group | Suggested Signals |
|---|---|
| Transaction / DB | Duration p95/p99, open transaction count, lock-wait time, deadlocks, active/pending pool connections |
| External API | Latency p95/p99, status/exception breakdown, connect/read timeouts, `429`/`503`, circuit breakers, concurrency |
| Outbox | `PENDING`/`PROCESSING`/`UNKNOWN` counts, oldest row age, claim rate, expired leases, retry counts |
| Business | Orders incomplete past SLO, blocked duplicate charges, DB/provider state drift, reconciliation backlog |
| Tracing | Correlation ID, sanitized internal order ID, outbox/event ID, provider request reference, span timings |

In expected traces, the DB transaction span must finish **before** the provider call span begins. If a transaction span overlaps a 2-second HTTP call, inspect proxy boundaries, annotations, repository calls, transaction interceptors, and blocking I/O.

Never attach tokens, card data, or unbounded-cardinality identifiers as metric labels; store investigative references in access-controlled, properly redacted traces and logs.

A runbook for stuck outbox rows should answer: which step is the job on, whose lease is active, has the provider already acted, is retrying safe, when to escalate to manual reconciliation, and who is authorized to issue refunds or compensations.

## 10. Testing Transaction Boundaries and Consistency

### 10.1. Testing Resource Usage and Concurrency

Configure a mock provider to delay responses for several seconds. While the mock waits, open another transaction writing an independent record or updating the same order per policy. Measure lock waits and active pool connections before and after refactoring:

- With the flawed `@Transactional`-wrapping-HTTP design, the transaction likely blocks updates to that order for the entire slow provider call.
- With split transactions, `PAYMENT_PENDING` commits before the HTTP call, and the worker holds no DB transaction while waiting. Business state concurrency rules still apply.
- When verifying transaction boundaries and locks, use a real database or production-matched Testcontainers; H2/in-memory engines differ from PostgreSQL on locking and isolation.

### 10.2. Fault-Injection Matrix

| Scenario | Outcome to Verify |
|---|---|
| SQL failure writing outbox in Transaction A | Order rolls back too; zero pending orders without jobs |
| Two clients concurrently send same key + payload | One order and one job; both receive the same resource |
| Client reuses key with changed amount | Rejected per contract; no new charge created |
| Worker crashes right after claiming | Lease expires; another worker reclaims job |
| Provider charges successfully, app loses response | Does not assume `FAILED`; reconciles state without double charging |
| Worker crashes after provider success before DB update | Replays with same provider idempotency key; order ends `PAID` once |
| Provider returns terminal decline without charging | Order becomes `PAYMENT_FAILED` and outbox completes |
| Stale worker finishes after lease passed to another worker | Fencing blocks overwrite; provider idempotency still protects |
| Order cancellation races with payment success | No lost update; reconciles/compensates per policy |
| Provider returns `429` with `Retry-After` | Reschedules appropriately without causing a retry storm |
| Cross-tenant status GET | Zero leaked data; returns `403` or `404` per security policy |

Count **actual charges executed at the provider**, not only client response codes. If a provider sandbox supports fault injection, testing "provider committed charge, response timed out" is especially critical since it is a leading cause of duplicate charges.

### 10.3. Exercise 1 — Spot the Long Transaction Bug

Inspect this code:

```java
@Transactional
public void ship(UUID orderId) {
    Shipment shipment = shipments.lock(orderId);
    shipment.setStatus("CREATING_LABEL");
    CarrierLabel label = carrierApi.createLabel(shipment);
    shipment.setTrackingNumber(label.trackingNumber());
}
```

Answer: which locks may be held, what happens if `createLabel()` takes 8 seconds, and why does rolling back the transaction not guarantee the carrier cancelled the shipment? Sketch two short transactions and states `LABEL_PENDING`, `LABEL_CREATED`, and `LABEL_UNKNOWN`.

### 10.4. Exercise 2 — Design REST + Outbox

Design `POST /shipments` with an idempotency key and `GET /shipments/{id}`. Write minimal schemas for `shipment` and `outbox`, define `202` responses, worker claiming/leases, unique keys, and handling when the carrier times out after generating a tracking number.

*Self-assessment criteria:* repeated requests create no duplicate shipments, outbox commits in the same transaction, zero HTTP inside transactions, stable provider keys, explicit unknown state, and lookup/reconciliation endpoints.

### 10.5. Exercise 3 — Crash Matrix

Suppose a worker has five steps: claim job → call provider → receive result → persist local state → ACK outbox. Simulate a process crash and restart at every boundary. Prove via tests that no committed work is lost, indeterminate outcomes are never marked failed, and every transaction eventually reaches the right state or reconciliation queue.

## 11. Pre-Implementation Design Checklist

- [ ] Every external HTTP/RPC call executes outside any open database transaction.
- [ ] Transactions wrap only DB operations needing mutual atomicity; network waits never hold `SELECT FOR UPDATE` or connections.
- [ ] Intermediate states and valid conditional transitions exist for concurrent races.
- [ ] Work that could be lost on crash is durably persisted via an outbox or equivalent.
- [ ] Both client requests and provider calls enforce dedicated idempotency strategies with atomic unique constraints.
- [ ] Outcomes distinguish provider success, definitive rejection, and unknown, backed by reconciliation and compensation.
- [ ] Worker claiming/leases enforce fencing, timeouts, backoff, retry budgets, and concurrency limits.
- [ ] HTTP `202`/`201`, `Location`, and status endpoints communicate actual guarantees honestly.
- [ ] Crash/retry/concurrency tests count real provider invocations against a real or production-like DB.
- [ ] Metrics track transaction duration, outbox age, unknown counts, and reconciliation backlog alerts.

**Key takeaway:** Ending database transactions before waiting on external APIs frees resources quickly and cuts contention. To preserve business correctness at the same time, **persist intent durably, apply idempotency, track intermediate states, and reconcile indeterminate outcomes**. No single `@Transactional` annotation can merge two independent systems into one atomic operation.
