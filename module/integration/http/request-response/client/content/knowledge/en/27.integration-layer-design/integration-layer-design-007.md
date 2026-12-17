# Coordinating Local Writes with HTTP Without Atomic Transactions

An ordering application must perform two actions: **persist an order in its database** and **send a charge request over HTTP** to a payment provider. If the database commits successfully but HTTP times out, what should the application do? If HTTP collects the payment while the database rolls back, how do we avoid charging again when the customer clicks "Retry"? These questions cannot be solved merely by wrapping both operations in `@Transactional`.

This lesson belongs to the **Integration Layer Design** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module. The module covers building reliable HTTP clients for service-integration applications: managing URIs, headers, methods, responses, authentication, timeouts, retries, connection pools, observability, and testing abnormal network conditions. Here we combine those techniques into a consistent workflow **between local database writes and an HTTP system outside the same transaction manager**.

The goal is designing a workflow resilient to process crashes, database rollbacks, lost responses, duplicate requests, concurrent workers, and late provider replies, while clearly distinguishing **sent**, **unknown outcome**, **confirmed success**, and **terminal failure**.

> **Central Principle:** Without an atomic transaction spanning database and HTTP, you cannot guarantee "commit both or roll back both" with `@Transactional`. You must design **explicit states, durable messages, idempotency, controlled retries, and reconciliation**.

All `*.example` domains, tables, amounts, and policies in this article are illustrative. Real workflows involving money, inventory, or access rights require provider-confirmed idempotency contracts and status-lookup mechanisms.

## 1. Why Are Database Writes and HTTP Calls a Non-Atomic Dual-Write?

A local database transaction governs operations using **the same transaction manager and transactional resources**. An HTTP request to an external system does not automatically enlist in that transaction. Even inside a method annotated with `@Transactional`, the provider's receipt of a request, stock deduction, or payment charge can persist after the local database rolls back.

A common example:

```java
@Transactional
public void createAndPay(CreateOrderCommand command) {
    Order order = orderRepository.save(
            new Order(command.orderId(), "CREATED"));

    paymentRestClient.post()
            .uri("/v1/charges")
            .body(new ChargeRequest(order.id(), command.amountMinor()))
            .retrieve()
            .toBodilessEntity();

    order.markPaid();
}
```

This snippet **is not an atomic transaction across both systems**:

- If HTTP collected funds and a subsequent SQL statement fails, the local transaction rolls back while the charge remains.
- If the database holds locks while waiting on HTTP, other requests stall, deadlock, or exhaust the pool.
- If the HTTP client times out, the provider **may have succeeded** while the response never reached the client.
- If a framework retries the entire method, the provider may receive a second charge request.
- `toBodilessEntity()` may treat any 2xx as HTTP success without proving **payment completed**, such as when the provider returns `202 Accepted` or processes asynchronously.

**Local ACID transactions do not extend across TCP at the caller's whim.** HTTP has no obligation to roll back business effects simply because Java threw an exception.

### Both Ordering Choices Still Leave a Gap

```mermaid
flowchart TD
  A["Receive command from caller"] --> B{"Order of the two operations?"}
  B --> C["DB COMMIT then HTTP"]
  B --> D["HTTP then DB COMMIT"]
  C --> E["Crash after commit before send"]
  C --> F["HTTP finishes but response lost"]
  D --> G["HTTP caused side effect yet DB rolls back"]
  D --> H["DB commits after HTTP returns unclear error"]
  E --> I["Final outcome cannot be inferred from one transaction alone"]
  F --> I
  G --> I
  H --> I
```

The issue is not merely **which operation goes first**, but that an unprotected non-atomic window always exists between two independent resources.

## 2. Failure Matrix: Breakpoints That Must Be Tested

Suppose a `PayOrder(ORD-42, 129000 VND)` command creates a local order and triggers a charge at the provider.

| Moment in Time | Local Database | Provider HTTP | What Client Knows for Sure | Risk of Blind Retry |
| --- | --- | --- | --- | --- |
| Before starting | No order | No charge | Can reject immediately | Low |
| DB insert succeeded, uncommitted | *Non-durable* change | Not called | Transaction may roll back | Order disappears after rollback |
| DB committed, HTTP not sent yet | Durable order | Not received | Pending work exists, easily lost if only in-memory | Lost charge request |
| HTTP sent, uncertain if provider received | Order exists | Unknown | **UNKNOWN** | Possible duplicate send |
| Provider committed charge, response lost | Order exists | **Charged** | Client still sees **UNKNOWN** | Double charge if non-idempotent |
| Provider returned 200 confirming completion | Order exists | Charged | Confirmed proof per contract | If local update fails, state diverges |
| Local `PAID` update after HTTP fails to commit | Order still `PENDING` | Charged | Proof came from response, not persisted | Later worker may recharge without dedupe |
| Provider returned definitive non-charge decline | Order exists | Not charged per contract | Can mark terminal `FAILED` | Never infer from arbitrary 5xx |
| Process died after receiving success before saving | Order `PENDING` | Possibly charged | New worker unaware without lookup | Duplicate side effect |

**Timeouts, TCP resets, mid-response EOFs, and proxy 502/504s do not prove the provider never processed the request.** Intermediaries can return errors after the origin committed the side effect. Model the state as `UNKNOWN / NEEDS_RECONCILIATION`, never `FAILED_FINAL` solely from an `IOException`.

### Sequence Diagram of a Lost Response

```mermaid
sequenceDiagram
    participant App as Application
    participant DB as Local DB
    participant P as Payment Provider
    App->>DB: COMMIT order + outbound intent
    App->>P: POST /charges, Idempotency-Key=pay-ORD-42
    P->>P: Commit charge CH-9001
    P--xApp: 200 response lost on network
    Note over App: HTTP timeout, uncertain if charged
    App->>DB: Persist UNKNOWN / retry schedule
    App->>P: GET operation by key / lookup charge
    P-->>App: CH-9001 SUCCEEDED
    App->>DB: COMMIT payment SUCCEEDED
    Note over App,DB: Never send a new charge
```

If the provider **lacks** idempotency keys or reliable lookup APIs, auto-retrying after an `UNKNOWN` outcome is dangerous. Use manual handling or redesign the business workflow rather than bumping retry counts.

## 3. Define Business Invariants Before Choosing a Pattern

Before writing code, answer:

1. What is the **local source of truth**? Which states indicate order created, payment requested, and payment actually confirmed?
2. What is the **provider source of truth**? Is there a transaction lookup API by business ID/idempotency key/provider ID?
3. Are **external side effects idempotent**? An HTTP `POST` is not idempotent simply because a worker invokes it.
4. Is **eventual consistency acceptable**? Is an order sitting in `PENDING` for 30 seconds tolerable? What is the max SLA?
5. Can callers **receive a pending state**? Returning `202 Accepted` from our API means intent was persisted durably, **not** that payment finished.
6. Where must the system **fail closed**? Money, permissions, tenant data, and settlement usually forbid guessing.
7. What defines **completion**? HTTP success, provider object creation, funds capture, settlement, and fulfillment can be distinct states.

Testable invariants:

| Invariant | Interpretation |
| --- | --- |
| One logical payment has one stable operation ID | User retrying the same command creates no new operation |
| Local order commits atomically with outbound intent | No chargeable order exists without persisted dispatch work |
| Outbound intent survives process crashes | Durable outbox plus recovery scanner/worker |
| Never create two charges for the same business operation | Provider idempotency/dedupe or equivalent reconciliation |
| Never mark `PAID` just because transport returned 2xx | Requires provider-confirmed business outcome |
| Never mark `FAILED_FINAL` solely due to timeout | Unknown states preserved explicitly |
| A customer/tenant never reads/writes another tenant's operations | Account scope verified at every boundary |
| Side effects are audited | Safe attempt IDs, provider references, statuses, and timestamps recorded |
| Every waiting state has an exit path | Retry, reconciliation, terminal failure, or manual review |

**"Exactly once" from the user's perspective does not mean the network sent exactly one HTTP request.** In practice, the system may transmit a request multiple times while guaranteeing **one effective business outcome** via idempotency, unique constraints, and reconciliation.

## 4. Architectural Options: From Simple Sync to Outbox and Saga

| Approach | Real Guarantee | When to Use | Risk |
| --- | --- | --- | --- |
| DB commit, then direct HTTP call | No durable intent if crash right after commit | Best-effort ops not requiring guaranteed delivery | Lost operation |
| HTTP first, then DB commit | Provider effect may persist if DB rolls back | Almost never for critical side effects | Orphan remote side effect |
| `@Transactional` wrapping DB + HTTP | Still DB-atomic only, holds locks longer | Not a dual-write solution | False sense of atomicity |
| In-memory event / `@Async` after commit | Process death loses non-durable events | Best-effort notifications | At-most-once-ish delivery |
| **Transactional Outbox** | Local data + send intent in one DB transaction | Needs reliable outbound delivery, allows eventual consistency | At-least-once send; needs idempotency |
| Outbox + durable queue/CDC | Decouples producer from dispatcher, lowers polling | High throughput, multiple consumers | Complex CDC/ordering/dedup setup |
| **Saga** with forward/compensating steps | Coordinates multiple side effects across services | Multi-step workflows with business reversals | Compensation is not rollback |
| **Inbox/idempotent receiver** | Deduplicates inbound webhooks/events | Provider pushes callbacks at least once | Duplicates/out-of-order arrivals |
| **Reconciliation** | Narrows `UNKNOWN` gaps against provider state | Delayed provider replies/lost responses | Lookup APIs, rate limits, and retention |

**Recommendation for the order example:** Use a local DB transaction to persist **Order + Outbox**, have a dispatcher send HTTP **after commit** using a per-logical-payment provider idempotency key, persist the provider result in a separate transaction, and run a reconciliation worker for `UNKNOWN` states.

```mermaid
flowchart LR
  API["Order API"] --> TX["Local transaction: Orders + Outbox"]
  TX --> DB[("Local DB")]
  DB --> W["Outbox dispatcher"]
  W -->|"POST with stable key"| P["Payment HTTP API"]
  P -->|"Success / pending / unknown"| W
  W --> DB
  R["Reconciliation job"] -->|"Lookup same operation"| P
  R --> DB
  P -->|"Webhook at-least-once"| IN["Inbox / callback handler"]
  IN --> DB
```

Here **the local transaction covers only tables in the same DB**, never the HTTP request. Even using two separate databases for Order and Outbox lacks **local atomicity** unless they share the same transaction manager/resource.

## 5. Durable Data Model: Order, Payment Operation, and Outbox

A reliable design separates the **order** from a **logical payment request** and from **delivery attempts**. With only an `orders.payment_status` column, it is hard to distinguish "request not created," "sent but response lost," and "accepted by provider but still processing."

### Illustrative PostgreSQL Schema

```sql
CREATE TABLE orders (
    order_id          UUID PRIMARY KEY,
    tenant_id         VARCHAR(64) NOT NULL,
    client_command_id VARCHAR(128) NOT NULL,
    amount_minor      BIGINT NOT NULL CHECK (amount_minor > 0),
    currency          CHAR(3) NOT NULL,
    status            VARCHAR(32) NOT NULL,
    row_version       BIGINT NOT NULL DEFAULT 0,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, client_command_id)
);

CREATE TABLE payment_operations (
    operation_id       UUID PRIMARY KEY,
    tenant_id          VARCHAR(64) NOT NULL,
    order_id           UUID NOT NULL REFERENCES orders(order_id),
    provider_account   VARCHAR(128) NOT NULL,
    idempotency_key    VARCHAR(200) NOT NULL,
    request_hash       VARCHAR(64) NOT NULL,
    state              VARCHAR(32) NOT NULL,
    provider_charge_id VARCHAR(128),
    row_version        BIGINT NOT NULL DEFAULT 0,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, order_id),
    UNIQUE (provider_account, idempotency_key)
);

CREATE TABLE outbound_jobs (
    job_id             UUID PRIMARY KEY,
    operation_id       UUID NOT NULL REFERENCES payment_operations(operation_id),
    destination        VARCHAR(64) NOT NULL,
    event_type         VARCHAR(64) NOT NULL,
    payload_json       JSONB NOT NULL,
    status             VARCHAR(24) NOT NULL,
    attempts           INT NOT NULL DEFAULT 0,
    next_attempt_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_owner        VARCHAR(128),
    lease_token        UUID,
    leased_until       TIMESTAMPTZ,
    last_error_code    VARCHAR(64),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (operation_id, event_type)
);

CREATE INDEX outbound_jobs_due_idx
    ON outbound_jobs (status, next_attempt_at, created_at);
```

This is an **illustrative schema**, not complete production DDL: add tenant/ownership foreign keys to prevent cross-tenant references, state constraints or transition triggers, retention/partitioning, sensitive-data encryption, scale-appropriate migrations/indexes, and least-privilege DB grants.

### Separating Three State Layers

| Entity | Example States | Question Answered |
| --- | --- | --- |
| Order | `PAYMENT_PENDING`, `PAID`, `PAYMENT_DECLINED`, `CANCEL_PENDING` | Can the order proceed to fulfillment yet? |
| Payment Operation | `INTENT_RECORDED`, `IN_FLIGHT`, `UNKNOWN`, `ACCEPTED_PENDING`, `SUCCEEDED`, `DECLINED_FINAL`, `MANUAL_REVIEW` | Has the business payment effect been confirmed? |
| Outbound Job | `READY`, `LEASED`, `WAITING_RECONCILIATION`, `DONE`, `DEAD_LETTER` | Should workers send, wait for lookup, or stop? |

**Never unconditionally conflate `job.status=DONE` with `payment.state=SUCCEEDED`.** For example, if the provider returns `202 Accepted`, we can stop resending the charge command because we received a provider operation ID, yet the payment remains `ACCEPTED_PENDING` until callback/lookup confirms a terminal outcome.

### Stable Operation IDs and Immutable Canonical Inputs

- `client_command_id` lets our API endpoint deduplicate caller retries.
- `operation_id` identifies **one logical payment request** inside our system.
- `idempotency_key` is minted/kept stable per provider account and operation—**never** regenerated per attempt.
- `request_hash` fingerprints **canonical payment parameters** (amount, currency, order ID, merchant) to catch callers reusing a key with different payloads.
- `provider_charge_id` is populated only when a valid provider reference actually exists.
- `row_version` supports optimistic locking or fencing; never rely on a PostgreSQL row lock spanning a long HTTP request.
- `payload_json` should hold minimal schema-versioned payload data without storing Bearer tokens or payment card numbers in plain JSON.

A new client command arriving while an order is `PENDING` **must never turn into a brand-new charge** just because the worker has not recorded a provider ID yet. Single-logical-operation rules start at API ingress.

## 6. Transactional Outbox: Writing Data and Send Intent in One COMMIT

The outbox works because `orders`, `payment_operations`, and `outbound_jobs` are written **in the same local transaction**. If SQL commits, **all three exist**; if it rolls back, **no send intent is ever published**.

```mermaid
sequenceDiagram
    participant Client as Caller
    participant API as Order Service
    participant DB as Local DB
    participant Worker as Outbox Worker
    participant Provider as Payment API
    Client->>API: POST /orders, client-command-id
    API->>DB: BEGIN
    API->>DB: INSERT order(PAYMENT_PENDING)
    API->>DB: INSERT operation(INTENT_RECORDED)
    API->>DB: INSERT outbound job(READY)
    DB-->>API: COMMIT
    API-->>Client: 202 Accepted + local operation ID
    Worker->>DB: Claim ready job + commit lease
    Worker->>Provider: POST charge (stable idempotency key)
    Provider-->>Worker: Accepted / success / unknown
    Worker->>DB: Commit operation state and job state
```

Notice **HTTP appears only after COMMIT**. Workers must never pick up uncommitted jobs; the API method must never invoke HTTP inside the local transaction.

### Spring Boot / Spring Data: Atomic Local Persistence

Assuming repository adapters with `insert` methods and DB unique constraints:

```java
import java.util.UUID;

record CreateOrderCommand(
        UUID orderId,
        String tenantId,
        String clientCommandId,
        long amountMinor,
        String currency,
        String providerAccount) {}

record AcceptedOrder(UUID orderId, UUID paymentOperationId,
                     String state) {}

interface OrderWriteRepository {
    void insertOrder(CreateOrderCommand command, String status);
}

interface PaymentOperationWriteRepository {
    void insertOperation(UUID operationId, CreateOrderCommand command,
                         String idempotencyKey, String requestHash);
}

interface OutboxWriteRepository {
    void insertJob(UUID jobId, UUID operationId,
                   String eventType, String payloadJson);
}
```

Service:

```java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
final class CreateOrderService {
    private final OrderWriteRepository orders;
    private final PaymentOperationWriteRepository operations;
    private final OutboxWriteRepository outbox;

    CreateOrderService(OrderWriteRepository orders,
                       PaymentOperationWriteRepository operations,
                       OutboxWriteRepository outbox) {
        this.orders = orders;
        this.operations = operations;
        this.outbox = outbox;
    }

    @Transactional
    public AcceptedOrder create(CreateOrderCommand cmd) {
        validateAuthorizedTenantAndAmount(cmd);

        UUID operationId = UUID.randomUUID();
        UUID jobId = UUID.randomUUID();

        // Retries of the same logical operation must reuse the key.
        // Here the key is persisted inside the local transaction.
        String stableKey = "pay-" + operationId;
        String requestHash = fingerprintStablePaymentFields(cmd);
        String payload = serializeMinimalPaymentPayload(cmd, operationId);

        orders.insertOrder(cmd, "PAYMENT_PENDING");
        operations.insertOperation(
                operationId, cmd, stableKey, requestHash);
        outbox.insertJob(jobId, operationId, "PAYMENT_REQUESTED", payload);

        // Do not call the Payment API here.
        return new AcceptedOrder(
                cmd.orderId(), operationId, "PAYMENT_PENDING");
    }

    private void validateAuthorizedTenantAndAmount(
            CreateOrderCommand cmd) {
        // Production: validate tenant from authenticated context,
        // amount/currency limits, provider account mapping, etc.
        if (cmd.amountMinor() <= 0 || cmd.tenantId() == null) {
            throw new IllegalArgumentException("Invalid order");
        }
    }

    private String fingerprintStablePaymentFields(
            CreateOrderCommand cmd) {
        // Production: SHA-256 over canonical immutable fields.
        // Never hash arbitrary toString(); preserve stable serialization.
        return CanonicalPaymentHash.compute(cmd);
    }

    private String serializeMinimalPaymentPayload(
            CreateOrderCommand cmd, UUID operationId) {
        return PaymentPayloadJson.encode(cmd, operationId);
    }
}
```

`CanonicalPaymentHash.compute` and `PaymentPayloadJson.encode` are **abstractions to implement**, shown to separate transaction logic from serialization libraries. This is not standalone compilable code. The persistence layer must also handle `UniqueConstraintViolation` when two requests share `clientCommandId`: **load and return the original operation if fingerprints match**, or return conflict if payloads differ. Never catch a unique violation and create a new operation.

### What Should Our API's HTTP Response Say?

Once the outbox commits, the caller can receive:

```http
HTTP/1.1 202 Accepted
Location: /v1/payment-operations/5f13c0f7-7aad-4f0a-a45c-4f8f11f06612
Content-Type: application/json
Cache-Control: no-store
```

```json
{
  "orderId": "c754b1f5-2f65-405c-848e-52db82343cc4",
  "paymentOperationId": "5f13c0f7-7aad-4f0a-a45c-4f8f11f06612",
  "state": "PAYMENT_PENDING",
  "completed": false
}
```

Our **application API**'s `202 Accepted` says only that the command was **accepted for processing**, not that the provider charged the card. If the application contract requires a synchronous payment confirmation response, different UX/timeout/reconciliation trade-offs apply, and an outbox-queued order must never be reported as `PAID`.

### Never Rely on In-Memory Publishing as a Delivery Guarantee

These patterns **do not replace an outbox**:

```java
@Transactional
void saveThenAsyncNotify(...) {
    repository.save(...);
    applicationEventPublisher.publishEvent(new PaymentRequested(...));
}
```

Or:

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void afterCommit(PaymentRequested event) {
    paymentApi.send(event);
}
```

`AFTER_COMMIT` prevents the listener from firing on rollback **in typical cases**, yet if the process crashes between DB commit and HTTP send, **no durable queue exists** unless the listener merely wakes an outbox worker reading committed DB rows. In-memory thread pools/queues and after-commit callbacks do not provide durability.

## 7. Dispatcher: Claiming Jobs, Leases, Fencing, and Transaction Boundaries

An outbox dispatcher must simultaneously ensure:

- Concurrent workers do not claim the same job **simultaneously**.
- A worker can crash or stall after claiming.
- HTTP calls may take seconds; **never hold DB transactions/row locks across HTTP**.
- A worker whose lease expired might still get a late HTTP reply and try to overwrite newer state.
- Networks/workers can send the same request twice: the provider **must** enforce idempotency.

### Claiming via PostgreSQL `FOR UPDATE SKIP LOCKED`

A **short** transaction can pick due jobs:

```sql
BEGIN;

WITH picked AS (
    SELECT job_id
    FROM outbound_jobs
    WHERE status = 'READY'
      AND next_attempt_at <= now()
    ORDER BY next_attempt_at, created_at
    LIMIT 20
    FOR UPDATE SKIP LOCKED
)
UPDATE outbound_jobs AS j
SET status = 'LEASED',
    lease_owner = :worker_id,
    lease_token = gen_random_uuid(),
    leased_until = now() + interval '30 seconds',
    attempts = j.attempts + 1,
    updated_at = now()
FROM picked
WHERE j.job_id = picked.job_id
RETURNING j.job_id, j.operation_id, j.lease_token,
          j.attempts, j.leased_until;

COMMIT;
```

This is **PostgreSQL-specific SQL** illustrating the concept. Other databases require different locking/claiming strategies. `gen_random_uuid()` generates **a unique lease token per row** on PostgreSQL versions supporting it; if unavailable, the app must generate a unique token per claim similarly. The token returns to the claiming worker and is never reused across leases.

### Lease Recovery

A `LEASED` job owned by a dead worker must not stay stuck forever:

```sql
-- Periodic reaper running per safe downtime policy.
UPDATE outbound_jobs
SET status = 'READY',
    lease_owner = NULL,
    lease_token = NULL,
    leased_until = NULL,
    next_attempt_at = now(),
    updated_at = now()
WHERE status = 'LEASED'
  AND leased_until < now();
```

**Important:** Lease expiration does not prove the prior HTTP call went unprocessed. It only permits **a subsequent attempt** using **the exact same idempotency key and immutable payload**. For payments, policy may route expired leases to `WAITING_RECONCILIATION` before retrying, depending on the provider API and idempotency retention window.

### Fencing Tokens Prevent Stale Results from Overwriting State

After HTTP, the worker may update the job only if its lease token still matches:

```sql
UPDATE outbound_jobs
SET status = :new_status,
    lease_owner = NULL,
    lease_token = NULL,
    leased_until = NULL,
    next_attempt_at = :next_attempt_at,
    last_error_code = :safe_error_code,
    updated_at = now()
WHERE job_id = :job_id
  AND status = 'LEASED'
  AND lease_token = :claimed_lease_token;
```

If `UPDATE count = 0`, the worker lost write authority (lease superseded, job terminalized, or reset by reaper); it must not blindly update `payment_operations` from its stale HTTP result.

**A local transaction is required when recording results:** verify lease/fencing and update `payment_operations` and `outbound_jobs` **in the same DB transaction** so the two tables cannot diverge. A fenced SQL UPDATE on the job does not protect a separate `payment_operations` UPDATE running in a different transaction.

### Do Not Promise Exactly-Once Delivery

`FOR UPDATE SKIP LOCKED` prevents **concurrent duplicate claims**, not double-sending when Worker A loses its lease while HTTP is still in flight and Worker B reclaims and resends. That is normal in at-least-once delivery. **Provider idempotency prevents duplicate business effects**, while fencing protects local state from stale workers.

### Ordering by Aggregate Key

If one order generates `PAYMENT_REQUESTED`, `PAYMENT_CANCELLED`, and `REFUND_REQUESTED`, picking outbox rows arbitrarily can reorder them. Enforce ordering per `operation_id`/`aggregate_id` and local version; dispatch the next event only once prior steps reach an appropriate terminal state, or partition/serialize by key. `created_at` is not a strict ordering key under concurrent workers/clocks. With CDC/queues, preserve partition keys and sequence versions.

## 8. HTTP Idempotency: Preserving One Logical Operation Across Attempts

For a charge request:

```http
POST /v1/charges HTTP/1.1
Host: pay.partner.example
Authorization: Bearer <redacted>
Content-Type: application/json
Accept: application/json
Idempotency-Key: "pay-1f70a0c7-9a5e-4b6c-9019-9b10489a2f27"

{
  "merchantOrderId": "ORD-42",
  "amountMinor": 129000,
  "currency": "VND"
}
```

**`Idempotency-Key` syntax is part of the target HTTP API contract.** Some providers expect an unquoted raw string, others follow Structured Fields string syntax; the example above assumes the provider accepts a quoted string. Never guess key syntax or scope without reading provider docs. If the provider does not support this header, never assume sending a custom header provides deduplication.

### Four Requirements for Truly Safe Retries

1. **Stable key:** the same logical payment uses the **exact same idempotency key** across retries, process restarts, and workers.
2. **Stable payload:** amount, currency, merchant ID, order ID, and any effect-bearing fields remain unchanged; persist a fingerprint to detect payload drift.
3. **Server-side dedup:** the provider must guarantee concurrent requests with the same key cannot create two charges and define in-flight collision rules.
4. **Retention/lookup:** know how long keys are retained, how old results are replayed, and how to look up when responses drop or keys expire.

An idempotency key is not magic. If the server forgets keys after 24 hours, retrying the same key on day three **may create a brand-new charge**. Operations still `UNKNOWN` near retention expiry must move to reconciliation or manual review; **never** keep retrying side effects indefinitely.

### Comparing Common IDs

| ID | Scope | Purpose |
| --- | --- | --- |
| `clientCommandId` | Caller ↔ Application API | Deduplicate order/command submission |
| `orderId` | Order domain | Reference domain aggregate |
| `paymentOperationId` | Local logical effect | Correlate outbox, retries, status |
| `Idempotency-Key` | Provider account + endpoint per contract | Ask provider to deduplicate effects |
| `attemptId` | Single HTTP attempt | Tracing/debugging; **never** use as idempotency key |
| `providerChargeId` | Provider | Reconciliation/refunds/callbacks |
| `traceId` | Distributed tracing | Observability, does not guarantee single effect |

Never call `UUID.randomUUID()` inside an HTTP interceptor to mint a fresh idempotency key per retry. If a worker loses a response and retries with a new key, the provider can create a second charge even though every request carried an `Idempotency-Key` header.

### Fingerprint Mismatches with the Same Key

If a caller retries the same `clientCommandId` with a different amount, return a clear conflict error rather than overwriting the old operation. On the provider side, reusing a key with a different payload may be rejected or handled per contract.

```text
Logical key: pay-ORD-42
Attempt 1 payload: 129000 VND
Attempt 2 payload: 129000 VND       -> same operation; retry candidate
Attempt 3 payload: 159000 VND       -> conflict; NEVER treat as same effect
```

Compute fingerprints over **canonical immutable business fields** (independent of JSON field ordering, whitespace, or current clocks). If the provider hashes raw request bytes, follow their contract strictly; a `requestTimestamp=now()` regenerated on each attempt makes payloads look "different" even when amounts match.

### HTTP Method Idempotency Differs from Business Deduplication

Per RFC 9110, `GET`, `PUT`, and `DELETE` have idempotent HTTP semantics; `POST` is not idempotent by default. Nonetheless, a POST endpoint backed by server-side idempotency can enforce a single logical effect. Conversely, even with idempotent `PUT`, clients still need to handle `UNKNOWN` outcomes, preconditions/`ETag`, and provider-side effects/contracts.

Some providers require **globally unique idempotency keys per endpoint**, or do not deduplicate across API versions, merchant accounts, or regions. Document the exact scope in integration config; never assume one key protects everything everywhere.

## 9. HTTP Adapter: Distinguishing Confirmed Success from Timeouts and Accepted-Pending

The HTTP client adapter should receive an **immutable operation snapshot** from the outbox rather than reading live order tables and assembling mutable payloads. It must not run hidden internal retries outside worker-level policy; if adapter, gateway, and load balancer all retry, total attempts explode exponentially.

### Clear Outcome Model

```java
enum ProviderOutcomeKind {
    SUCCEEDED,           // Provider confirmed effect completed.
    DECLINED_FINAL,      // Provider confirmed no effect created per contract.
    ACCEPTED_PENDING,    // Provider accepted job; final outcome still pending.
    UNKNOWN              // Cannot determine whether effect occurred.
}

record ProviderOutcome(
        ProviderOutcomeKind kind,
        String providerReference,
        String safeErrorCode,
        boolean retryable) {

    static ProviderOutcome success(String chargeId) {
        return new ProviderOutcome(
                ProviderOutcomeKind.SUCCEEDED, chargeId, null, false);
    }
    static ProviderOutcome unknown(String safeCode,
                                   boolean retryable) {
        return new ProviderOutcome(
                ProviderOutcomeKind.UNKNOWN, null, safeCode, retryable);
    }
}
```

**Never collapse `UNKNOWN` into `DECLINED_FINAL`**. `UNKNOWN` occurs when a TCP connection resets **after** provider commit. Here `retryable=true` means "the system may attempt the next step per policy," **not necessarily another POST**: the next step may be lookup/reconciliation first. Interpret `providerReference` **according to `kind`**: for `SUCCEEDED` it is the charge ID, while for `ACCEPTED_PENDING` it may be an asynchronous operation ID. Store each in its proper column rather than writing an operation ID into `provider_charge_id` and treating it as a completed charge.

### Spring RestClient: Checking Status + Body Per Contract

Illustrative provider API contract:
- `201 Created` with JSON `{"state":"SUCCEEDED","chargeId":"CH-9001"}` means completed charge.
- `202 Accepted` with `{"state":"PENDING","operationId":"..."}` means asynchronous processing.
- `422` with typed code `CARD_DECLINED` means **terminal decline** with no charge per contract.
- Timeout/connection reset or `502/503/504` yields `UNKNOWN` until looked up.
- `409` may mean same-key request in-flight or payload conflict; classify using provider error codes rather than guessing generically.

```java
import java.io.IOException;
import java.util.UUID;
import org.springframework.http.MediaType;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;

record ChargeWireRequest(
        String merchantOrderId, long amountMinor, String currency) {}

record ChargeWireResponse(
        String state, String chargeId, String operationId) {}

record ChargeIntent(
        UUID operationId,
        String idempotencyKey,
        String merchantOrderId,
        long amountMinor,
        String currency) {}

final class PaymentHttpAdapter {
    private final RestClient rest;

    PaymentHttpAdapter(RestClient rest) {
        this.rest = rest;
    }

    ProviderOutcome submit(ChargeIntent intent) {
        try {
            return rest.post()
                    .uri("/v1/charges")
                    .contentType(MediaType.APPLICATION_JSON)
                    .accept(MediaType.APPLICATION_JSON)
                    .header("Idempotency-Key", intent.idempotencyKey())
                    .body(new ChargeWireRequest(
                            intent.merchantOrderId(),
                            intent.amountMinor(), intent.currency()))
                    .exchange((request, response) -> {
                        int code = response.getStatusCode().value();
                        if (code == 201 || code == 202) {
                            // Parse with bounded body and schema validation.
                            ChargeWireResponse wire =
                                    parseBoundedChargeResponse(response);
                            if (code == 201
                                    && "SUCCEEDED".equals(wire.state())
                                    && validChargeId(wire.chargeId())) {
                                return ProviderOutcome.success(
                                        wire.chargeId());
                            }
                            if (code == 202
                                    && "PENDING".equals(wire.state())
                                    && validProviderOperationId(
                                            wire.operationId())) {
                                return new ProviderOutcome(
                                        ProviderOutcomeKind.ACCEPTED_PENDING,
                                        wire.operationId(), null, false);
                            }
                            return ProviderOutcome.unknown(
                                    "UNEXPECTED_SUCCESS_BODY", false);
                        }
                        if (code == 422) {
                            String typedCode =
                                    parseBoundedSafeErrorCode(response);
                            if ("CARD_DECLINED".equals(typedCode)) {
                                return new ProviderOutcome(
                                        ProviderOutcomeKind.DECLINED_FINAL,
                                        null, "CARD_DECLINED", false);
                            }
                            return ProviderOutcome.unknown(
                                    "UNRECOGNIZED_422", false);
                        }
                        if (code == 429 || code == 502
                                || code == 503 || code == 504) {
                            // Never infer that the charge did not occur.
                            // Handle Retry-After in worker policy.
                            return ProviderOutcome.unknown(
                                    "REMOTE_TRANSIENT_" + code, true);
                        }
                        if (code == 409) {
                            return ProviderOutcome.unknown(
                                    "PROVIDER_CONFLICT_REQUIRES_LOOKUP",
                                    false);
                        }
                        return ProviderOutcome.unknown(
                                "UNEXPECTED_HTTP_" + code, false);
                    });
        } catch (ResourceAccessException network) {
            // Connection errors/timeouts do not prove effect did not occur.
            return ProviderOutcome.unknown(
                    "NETWORK_OUTCOME_UNKNOWN", true);
        }
    }

    private ChargeWireResponse parseBoundedChargeResponse(
            org.springframework.http.client.ClientHttpResponse response)
            throws IOException {
        // Pseudocode adapter boundary: apply body cap, MIME check,
        // JSON parser hardening, and typed schema validation.
        return BoundedPaymentJson.parseCharge(response, 64 * 1024);
    }

    private String parseBoundedSafeErrorCode(
            org.springframework.http.client.ClientHttpResponse response)
            throws IOException {
        return BoundedPaymentJson.parseSafeErrorCode(response, 16 * 1024);
    }

    private boolean validChargeId(String id) {
        return id != null && !id.isBlank();
    }

    private boolean validProviderOperationId(String id) {
        return id != null && !id.isBlank();
    }
}
```

`BoundedPaymentJson` is a helper to implement with parser/body limits; this code is intentionally **not standalone compile-ready**. Inside `RestClient.exchange(...)`, consume/close the response per framework lifecycle up to a strict byte limit; never read unbounded HTML error bodies. An `IOException` while parsing the body after a 201 still leaves local interpretation **UNKNOWN**.

**Code warning:** `ResourceAccessException` covers one group of transport exceptions, while parsing/HTTP callbacks can throw other exception types across the adapter layer. Production must catch/translate via a typed error hierarchy at the boundary; never catch-all `RuntimeException` and treat every error—including mapping bugs or authorization errors—as retryable.

### JDK `HttpClient` Without Spring

The JDK API must preserve operation identity just the same:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

String payload = immutableCanonicalChargeJson;
String key = persistedOperation.idempotencyKey();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://pay.partner.example/v1/charges"))
        .timeout(Duration.ofSeconds(5))
        .header("Authorization", "Bearer " + secretToken)
        .header("Content-Type", "application/json")
        .header("Accept", "application/json")
        .header("Idempotency-Key", key)
        .POST(HttpRequest.BodyPublishers.ofString(payload))
        .build();

HttpResponse<java.io.InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

// Open/read body capped inside try-with-resources, then branch on
// 201/202/409/422/429/5xx per provider contract.
// Never check only "2xx" and mark payment SUCCEEDED.
try (var body = response.body()) {
    // bounded parsing/status classification, never unlimited reads.
}
```

**Never store tokens in outbox JSON or log raw requests.** Fetch credentials from a secret manager/runtime for the exact provider account and audience before each attempt, while keeping the request body and idempotency key immutable.

## 10. Retry Policy: Retry, Look Up, or Stop?

Retrying is a mechanism for **advancing toward a final outcome**, not a knee-jerk reaction to every exception. For HTTP writes, retries depend on three factors: **provider idempotency contract**, **known/unknown side effect**, and **deadline/attempt budget**.

| Observation | Safe Interpretation | Next Step |
| --- | --- | --- |
| Connect failure before sending bytes, with strong proof | Provider likely did not receive, yet transport proof must be solid | Bounded retry if idempotency allows |
| Socket reset after sending request | `UNKNOWN` | Lookup/reconcile or **same-key** retry per provider contract |
| HTTP `201` + validated `SUCCEEDED` | Confirmed success | Update local state atomically |
| HTTP `202` + provider operation ID | Accepted, processing | Wait for webhook/poll; never issue a new charge |
| HTTP `422 CARD_DECLINED` terminal per contract | Confirmed decline | `FAILED_FINAL`; never auto-retry same card |
| HTTP `429` | Backpressure; outcome may be unknown | Respect `Retry-After`, budget, lookup if needed |
| HTTP `502/503/504` | Provider result may be ambiguous | `UNKNOWN`/reconcile; never default to declined |
| HTTP `409` | Typed error dependent: duplicate-in-flight or payload conflict | Parse code, lookup/stop; never retry blindly |
| HTTP `401/403` | Credential/scope issue | Stop sending, fix auth; never downgrade scopes |
| HTTP `400` invalid schema/version | Client contract issue | Never retry; fix request/adapter |
| Provider lookup `NOT_FOUND` | Not proof of non-processing under eventual consistency | Wait consistency window; recreate only when contract proves safe |
| Idempotency key near/past TTL, outcome `UNKNOWN` | Dedupe guarantee no longer reliable | Manual review/provider reconciliation, never blind POST |

### Exponential Backoff with Jitter and Retry Budgets

```text
attempt 1: now
attempt 2: after ~0.5–1.0 s
attempt 3: after ~1–2 s
attempt 4: after ~2–4 s
...
cap delay: 30 s
cap attempts: 5   (illustrative only)
cap logical operation: 10 min
stop early if key retention/deadline/auth/security policy forbids retry
```

This is not a universal schedule for all providers. Delays need jitter so workers do not thundering-herd simultaneously; `Retry-After` on 429/503 is parsed as delay-seconds or HTTP-date per RFC 9110 and never allowed to exceed global deadlines/lease budgets. For financial/costly effects, prefer reconciliation **before** repeating POSTs.

### Retry Layers Must Not Multiply

If the payment worker retries 5 times, the HTTP adapter retries 3 times, and the API gateway retries 2 times, one logical operation can send **30 attempts**. Even with server-side idempotency, traffic and resource consumption amplify. Pick **one layer to own business-operation retries**, aligning timeouts, body replayability, and metrics.

### Making Leases Longer Than Attempts Is Not Always Enough

If an HTTP read can take 40 seconds while the lease is only 30 seconds, another worker reclaims the job while the old request is still running. Options:
- Keep per-attempt deadlines shorter than the lease with safety margin.
- Heartbeat/renew leases in independent transactions while requests run.
- Cap workers and fence stale completions.
- Always retain the **stable provider idempotency key** in case lease expiry causes a duplicate send.

**Never hold transaction locks across HTTP calls just to prevent duplicate sends.** That causes lock contention and still fails on process crashes after provider commit.

## 11. Completing an HTTP Attempt Without Holding Transactions Across the Network

The transaction-boundary-safe sequence is:

```text
TX A: Claim outbox job + lease/fencing token -> COMMIT
             |
             v
HTTP: POST immutable body, persisted idempotency key
             |
             v
TX B: Check fencing token + apply payment transition
      + update order + update job state -> COMMIT
             |
             v
If TX B fails: durable intent remains; next worker reconciles.
```

A gap always exists between HTTP and TX B. If the provider succeeds and TX B rolls back, the local DB still reads `PENDING`. **Design to recover from this failure**, rather than trying to eliminate it with a wider transaction.

### Separating Orchestration Ports

```java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

record ClaimedJob(
        UUID jobId,
        UUID leaseToken,
        UUID operationId,
        ChargeIntent intent,
        Instant leasedUntil) {}

interface OutboundJobClaimer {
    // Each call uses a short LOCAL DB transaction.
    List<ClaimedJob> claimReady(int maximum);
}

interface PaymentCompletionRecorder {
    // New local transaction: check fencing token, update operation,
    // order, and outbound job atomically.
    void apply(ClaimedJob job, ProviderOutcome outcome);
}

interface PaymentProviderPort {
    ProviderOutcome submit(ChargeIntent intent);
}
```

Worker:

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
final class PaymentOutboxDispatcher {
    private final OutboundJobClaimer claimer;
    private final PaymentProviderPort provider;
    private final PaymentCompletionRecorder recorder;

    PaymentOutboxDispatcher(OutboundJobClaimer claimer,
                            PaymentProviderPort provider,
                            PaymentCompletionRecorder recorder) {
        this.claimer = claimer;
        this.provider = provider;
        this.recorder = recorder;
    }

    @Scheduled(fixedDelayString = "2000")
    void poll() {
        // NO @Transactional on methods involving network calls.
        for (ClaimedJob job : claimer.claimReady(10)) {
            process(job);
        }
    }

    private void process(ClaimedJob job) {
        ProviderOutcome result = provider.submit(job.intent());
        recorder.apply(job, result);
    }
}
```

`OutboundJobClaimer` and `PaymentCompletionRecorder` must be separate beans/services enforcing transaction boundaries. This snippet demonstrates sequencing; production needs worker bulkheads, per-job exception isolation, retry scheduling, graceful shutdown/cancellation, and lease recovery. **Never let an exception on one job strand all other claimed jobs without recovery**; the reaper acts as the durable fallback.

### Recorder Updates All Three Tables in One Local Transaction

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
final class DatabasePaymentRecorder
        implements PaymentCompletionRecorder {
    private final OutboundJobDao jobs;
    private final PaymentOperationDao payments;
    private final OrderDao orders;

    DatabasePaymentRecorder(OutboundJobDao jobs,
                            PaymentOperationDao payments,
                            OrderDao orders) {
        this.jobs = jobs;
        this.payments = payments;
        this.orders = orders;
    }

    @Override
    @Transactional
    public void apply(ClaimedJob job, ProviderOutcome result) {
        // UPDATE ... WHERE job_id=? AND lease_token=?.
        // Locks/fences the job row inside the current transaction.
        if (!jobs.confirmLeaseAndMarkProcessing(
                job.jobId(), job.leaseToken())) {
            throw new StaleLeaseException(job.jobId());
        }

        switch (result.kind()) {
            case SUCCEEDED -> {
                payments.markSucceeded(
                        job.operationId(), result.providerReference());
                orders.markPaidByOperation(job.operationId());
                jobs.markDone(job.jobId());
            }
            case DECLINED_FINAL -> {
                payments.markDeclined(job.operationId(),
                        result.safeErrorCode());
                orders.markPaymentDeclined(job.operationId());
                jobs.markDone(job.jobId());
            }
            case ACCEPTED_PENDING -> {
                payments.markAcceptedPending(
                        job.operationId(), result.providerReference());
                jobs.markWaitingReconciliation(job.jobId());
            }
            case UNKNOWN -> {
                payments.markUnknown(
                        job.operationId(), result.safeErrorCode());
                jobs.markWaitingReconciliation(job.jobId());
            }
        }
    }
}
```

The DAOs and `StaleLeaseException` are **abstractions to implement**; this is an architectural skeleton, not a standalone program. `jobs.confirmLeaseAndMarkProcessing` must actually lock/update the exact row by fencing token and check affected rows. Payment and order DAOs also need **monotonic compare-and-set state transitions**: a late `UNKNOWN` attempt must never downgrade a `SUCCEEDED` already confirmed by webhook. If any UPDATE returns 0 rows because state changed, the recorder must treat it as conflict/reconciliation rather than overwriting.

### `@Transactional` Self-Invocation Is a Common Trap

In standard Spring proxy-based transactions, calling `this.someTransactionalMethod()` inside the same object **bypasses the transactional proxy**. Place transaction entrypoints on distinct service beans or use `TransactionTemplate`; verify real commits/rollbacks with integration tests.

Never hold DB row locks across HTTP calls just to stop duplicate sends. That creates lock contention and still fails if a crash hits after remote commit.

## 12. UNKNOWN Outcomes and Reconciliation: Only New Evidence Authorizes Conclusions

When providers execute side effects, a lost response means **the client does not know**, not that nothing happened. Reconciliation can use:

- Lookup by provider operation/charge ID when `202 Accepted` was received.
- Lookup by idempotency key or merchant reference per contract.
- Signature-verified webhooks persisted via an inbox.
- Provider settlement reports or reconciliation exports.
- Manual review when lookup is unavailable, states conflict, or retention expired.

**Never treat `404 Not Found` on an immediate post-timeout lookup as proof the provider never charged.** Lookups can be eventually consistent, the old request may still be in flight, or the lookup endpoint may read a lagging index/region.

### State Machine for a Payment Operation

```mermaid
stateDiagram-v2
    [*] --> INTENT_RECORDED
    INTENT_RECORDED --> IN_FLIGHT: job claimed
    IN_FLIGHT --> SUCCEEDED: verified success
    IN_FLIGHT --> DECLINED_FINAL: verified terminal no-effect
    IN_FLIGHT --> ACCEPTED_PENDING: accepted async job
    IN_FLIGHT --> UNKNOWN: ambiguous transport/protocol
    UNKNOWN --> RECONCILING: provider lookup
    ACCEPTED_PENDING --> RECONCILING: poll / webhook
    RECONCILING --> SUCCEEDED: authoritative success
    RECONCILING --> DECLINED_FINAL: authoritative decline
    RECONCILING --> UNKNOWN: unresolved, backoff
    RECONCILING --> MANUAL_REVIEW: contradictory evidence / SLA
    UNKNOWN --> MANUAL_REVIEW: key retention expired
    SUCCEEDED --> [*]
    DECLINED_FINAL --> [*]
    MANUAL_REVIEW --> [*]
```

**There is no `UNKNOWN → DECLINED_FINAL` transition simply after five timeouts.** Exhausting the retry budget stops automatic sending; side effects from earlier HTTP attempts may still have occurred.

### Conservative Reconciliation Procedure

1. Read `operation_id`, `provider_account`, `idempotency_key`, `request_hash`, and attempt timestamps.
2. Verify tenant, provider account mapping, credential scope, and lookup deadline/rate limit.
3. Look up the exact prior logical operation; never mint a new key.
4. If the provider confirms success and charge ID/amount/currency/merchant match, commit `SUCCEEDED` and mark the order `PAID`.
5. If the provider definitively confirms no effect/declined per contract, commit `DECLINED_FINAL`.
6. If still pending, missing within the consistency window, or timing out, remain `UNKNOWN`/`PENDING` and schedule a backoff lookup.
7. If the provider reports two charges or mismatched amounts, transition to `MANUAL_REVIEW`, alert, and block unauthorized fulfillment.
8. When lookup is unavailable or idempotency TTL expires, **never blindly POST again**; escalate to provider support or manual review.

### Callbacks Can Arrive Before HTTP Responses

A provider may deliver a `SUCCEEDED` webhook **before** the POST call returns `202` or `502`. Recorders must check current state and **never overwrite terminal success with pending/unknown**. Enforce evidence-aware transitions/optimistic locking rather than trusting arrival order as truth.

Reconciliation also consumes network connections: bound concurrency, quotas, jitter, and retries separately. Never let 10,000 `UNKNOWN` operations trigger 10,000 concurrent GET lookups and overwhelm the payment API.

## 13. Inbox and Webhooks: Handling Duplicate, Late, and Out-of-Order Callbacks

Many payment providers deliver webhooks **at-least-once**: a `charge.succeeded` event may arrive twice or resend after a listener returns 500. Webhooks can also arrive **before** the POST response or after a job entered `UNKNOWN`. If the callback handler calls `orders.markPaid()` and triggers emails/fulfillment directly on every delivery, the same business action runs multiple times.

### Build a Durable Inbox Keyed by Unique Provider Event ID

```sql
CREATE TABLE payment_inbox (
    provider_account  VARCHAR(128) NOT NULL,
    provider_event_id VARCHAR(200) NOT NULL,
    operation_id      UUID NOT NULL,
    event_type        VARCHAR(80) NOT NULL,
    received_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at      TIMESTAMPTZ,
    PRIMARY KEY (provider_account, provider_event_id)
);
```

Proper webhook boundary workflow:

1. Verify endpoint, TLS, signature/HMAC over the **raw body**, timestamp/replay window, and provider account per contract.
2. Bound body bytes/JSON depth; never log signatures, secrets, or raw payment details.
3. Parse event ID, provider charge ID, operation ID, amount/currency, and tenant/account; verify correlation.
4. Open a local database transaction.
5. `INSERT ... ON CONFLICT DO NOTHING` into the inbox (or equivalent). If duplicate, apply the already-processed acknowledgement policy.
6. If new, lock/validate operation state and apply a **monotonic transition**; never downgrade `SUCCEEDED` to `PENDING`.
7. Mark the inbox row processed in the same transaction, then COMMIT.
8. **Return 2xx ACK only after commit** so crashes never drop events.

```text
if !verifyProviderSignatureTimestampAndAudience(rawBody, headers):
    reject 401/400 according to callback contract
event = parseAndValidate(rawBody)

BEGIN TRANSACTION
    inserted = inbox.insertIfAbsent(providerAccount, eventId)
    if inserted:
        operation = operations.lockAndVerify(event.operationId)
        verifyChargeReferenceAmountCurrencyAndTenant(operation, event)
        applyAllowedTransition(operation, event)
        inbox.markProcessed(providerAccount, eventId)
    COMMIT
return 2xx acknowledgement
```

If the inbox insert succeeds and the domain update fails, roll back the **entire transaction** or retain a durable `PROCESSING`/`FAILED` state for retry; never ACK without durable processing.

### Different Deduplication Layers

| Layer | Dedupe Key | What It Prevents |
| --- | --- | --- |
| Inbox delivery | `provider_account + provider_event_id` | Reprocessing the same webhook delivery |
| Domain/payment operation | `payment_operation_id`, `provider_charge_id`, state version | Two different event IDs describing the same charge/effect |
| Outbox | `operation_id + event_type`, persisted idempotency key | Resending HTTP commands without creating a second logical effect |
| Caller ingress | `tenant + client_command_id` and payload hash | User/client retries creating duplicate orders |

No single dedup key solves every layer alone.

### Out-of-Order Events

```text
Event sequence 10: charge.pending
Event sequence 11: charge.succeeded

Arrival order:
  event 11 arrives first
  event 10 arrives later
```

Never transition `SUCCEEDED → PENDING` simply because event 10 arrived late. If the provider supplies trustworthy sequence/version numbers, enforce monotonic versioning; otherwise treat webhooks as **triggers** to query authoritative state before deciding. A `SUCCEEDED` charge can later be refunded or charged back—that is a **subsequent business operation/event**, not "undoing" `SUCCEEDED` back to `UNKNOWN`.

## 14. Saga and Compensation: Business Reversal Is Not Rollback

When a workflow spans multiple side effects—reserving inventory, charging payment, booking shipping—an outbox reliably delivers each step yet does not define **what to do when a later step fails**. A saga is a durable state machine coordinating forward steps and **compensating operations**.

```text
Step A: ReserveInventory(orderId, reservationKey)
Step B: ChargePayment(orderId, paymentKey)
Step C: CreateShipment(orderId, shipmentKey)

If B definitively declined:
    Compensate A -> ReleaseInventory(reservationId)
If C definitively failed after B succeeded:
    Decide among retry shipment, refund payment, or manual review
If any step outcome UNKNOWN:
    reconcile FIRST; do not compensate or repeat blindly
```

### Compensation Cannot Turn Back Time

- `ReleaseInventory` may fail, the reservation may have expired, or stock may already be picked.
- `RefundPayment` is a **new transaction** with its own SLAs, fees, and outcomes; it does not make the original charge "never have existed."
- `CancelShipment` may be impossible after carrier handover.
- Compensations also need **their own idempotency keys**, outboxes, timeouts, `UNKNOWN` handling, retries, and reconciliation.
- When contradictions arise, route the workflow to `MANUAL_REVIEW` with audit/trace IDs.

```mermaid
flowchart TD
    A["Order accepted"] --> B["Reserve inventory"]
    B -->|confirmed| C["Charge payment"]
    B -->|terminal failure| X["Order FAILED"]
    B -->|unknown| R["Reconcile reservation"]
    C -->|confirmed| D["Create shipment"]
    C -->|terminal decline| E["Release inventory"]
    C -->|unknown| P["Reconcile payment"]
    D -->|confirmed| F["Order FULFILLING"]
    D -->|terminal failure| G["Retry shipment or start refund saga"]
    D -->|unknown| H["Reconcile shipment"]
    E --> I{"Compensation confirmed?"}
    I -->|yes| X
    I -->|no| M["Manual review"]
    G --> M
```

Saga steps run **outside** any shared database transaction. **Begin compensation only after understanding the previous step's state.** Immediately refunding or re-charging while a payment result is `UNKNOWN` creates even worse divergence.

### Orchestration vs. Choreography

- **Orchestration:** a durable coordinator persists step states, commands, outbox records, deadlines, and compensations. Suits complex workflows needing clear governance.
- **Choreography:** services emit events and react independently. Reduces some coupling, yet makes global visibility, ordering, and compensation harder without strong correlation IDs and auditing.

Both models still require idempotency, inbox/outbox, saga state, and reconciliation; **neither creates atomic transactions across HTTP**.

## 15. Spring `WebClient`: Reactive HTTP Does Not Create Distributed Transactions

With `WebClient`, using `Mono` does not change dual-write invariants. A `TransactionalOperator` or `@Transactional` covering database operations **cannot** make an HTTP provider commit/roll back alongside the DB. Maintain clear boundaries:

```text
Publisher A: local DB transaction persists order+outbox
       -- COMMIT --
Publisher B: HTTP sends persisted intent
Publisher C: local DB transaction persists outcome/fencing
```

Specifically avoid:

```java
// Conceptual flaw: local transaction stays open across network wait,
// and the HTTP provider never joins the transaction despite reactive chaining.
transactionalOperator.transactional(
    orderRepository.save(order)
        .then(webClient.post()
            .uri("/charges")
            .retrieve()
            .bodyToMono(ChargeReply.class))
);
```

This is *pseudocode* demonstrating an anti-pattern, not valid production code. Reactive transaction boundaries must wrap only **DB writes on the same resource**; HTTP executes independently from the committed outbox.

### Reactive Adapter Classifying Outcomes Instead of Just Returning Bodies

Spring WebFlux 6.x example matching the contract in section 9:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import reactor.core.publisher.Mono;

final class ReactivePaymentAdapter {
    private final WebClient client;

    ReactivePaymentAdapter(WebClient client) {
        this.client = client;
    }

    Mono<ProviderOutcome> submit(ChargeIntent intent) {
        return client.post()
                .uri("/v1/charges")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", intent.idempotencyKey())
                .bodyValue(new ChargeWireRequest(
                        intent.merchantOrderId(),
                        intent.amountMinor(), intent.currency()))
                .exchangeToMono(response -> {
                    int status = response.statusCode().value();

                    if (status == 201 || status == 202) {
                        return response.bodyToMono(ChargeWireResponse.class)
                                .map(wire -> {
                                    if (status == 201
                                            && "SUCCEEDED".equals(wire.state())
                                            && wire.chargeId() != null) {
                                        return ProviderOutcome.success(
                                                wire.chargeId());
                                    }
                                    if (status == 202
                                            && "PENDING".equals(wire.state())
                                            && wire.operationId() != null) {
                                        return new ProviderOutcome(
                                                ProviderOutcomeKind
                                                        .ACCEPTED_PENDING,
                                                wire.operationId(),
                                                null, false);
                                    }
                                    return ProviderOutcome.unknown(
                                            "UNEXPECTED_SUCCESS_BODY",
                                            false);
                                })
                                .switchIfEmpty(Mono.just(
                                        ProviderOutcome.unknown(
                                                "EMPTY_SUCCESS_BODY",
                                                false)));
                    }

                    if (status == 409) {
                        return Mono.just(ProviderOutcome.unknown(
                                "PROVIDER_CONFLICT_LOOKUP",
                                false));
                    }
                    if (status == 429 || status == 502
                            || status == 503 || status == 504) {
                        return Mono.just(ProviderOutcome.unknown(
                                "REMOTE_TRANSIENT_" + status,
                                true));
                    }
                    // For 422/other 4xx, parse bounded provider errors
                    // in a dedicated adapter if confirming terminal declines.
                    return Mono.just(ProviderOutcome.unknown(
                            "UNCLASSIFIED_HTTP_" + status,
                            false));
                })
                .timeout(Duration.ofSeconds(5))
                .onErrorResume(TimeoutException.class,
                        ex -> Mono.just(ProviderOutcome.unknown(
                                "NETWORK_TIMEOUT_UNKNOWN", true)))
                .onErrorResume(WebClientRequestException.class,
                        ex -> Mono.just(ProviderOutcome.unknown(
                                "NETWORK_IO_UNKNOWN", true)));
    }
}
```

**Important illustrative limitations:**

- The snippet does not yet parse `422 CARD_DECLINED` into a final failure because it requires error-body reading and provider-specific codes; **never** classify every 422 as a decline.
- `bodyToMono(ChargeWireResponse.class)` depends on codecs. Configure `maxInMemorySize` and parser bounds; enforce separate limits on error bodies rather than reading unbounded raw HTML/stack traces.
- If a 201 response created a charge yet carried malformed JSON, `DecodingException` propagates as an unexpected error. **Worker boundaries must treat unreadable confirmation responses as `UNKNOWN`**, not "not charged." Rather than auto-retrying 10 times, prioritize reconciliation.
- `exchangeToMono` enables branching by status; unconsumed response bodies are released by the framework at publisher completion per lifecycle, yet you must verify exact Spring/Reactor Netty behavior and cancellation cleanup.
- `Mono.timeout` bounds publisher waiting per Reactor semantics, without creating atomic DB/HTTP transactions or proving the provider aborted side effects on cancellation.
- Any `retryWhen` added must apply only to safe errors while preserving the **same idempotency key**. Never let codec bugs or schema mismatches trigger retry storms.
- Adapters may need per-provider token exchange/certs; never use one `WebClient` with a shared default `Authorization` across tenants/origins.

### Reactive Workers Must Split Three Publishers at Exact Transaction Boundaries

```java
// Orchestration pseudocode, not standalone code:
outboxClaimService.claimReady()          // DB transaction COMMITS first.
    .flatMap(job ->
        paymentHttpAdapter.submit(job.intent())
            .flatMap(result ->
                paymentCompletionService
                    .recordOutcomeAtomically(job, result) // Separate DB transaction.
            )
    );
```

When local DB access uses R2DBC, wrap each local commit step in its **own** `TransactionalOperator`. When using blocking JPA/JDBC, avoid running blocking DAOs on Netty event loops; offload to a bounded worker scheduler or explicit thread boundary. Whether reactive or blocking, the outbox queue remains the durable bridge between DB and HTTP.

## 16. Security, Operations, and Observability for Dual-Write Workflows

An outbox holds **intentions to trigger external side effects** and should be protected like a critical command queue, not a casual log table.

### Security Boundaries

| Threat | Defense |
| --- | --- |
| One tenant accesses/executes another tenant's job | Row-level/tenant-bound queries, account mapping, and pre-ingress authorization |
| Outbox JSON contains access tokens/card PANs | Store minimal immutable business payloads only; fetch scoped secrets at dispatch |
| Worker sends Bearer tokens to arbitrary URLs | Destination enums/approved hosts, TLS, no unsafe redirects, SSRF/DNS egress rules |
| Idempotency keys/tokens logged raw | Redaction, bounded metadata, never put raw IDs/keys in metric labels |
| Spoofed webhook marks charge succeeded | HMAC/signature verification, replay window, charge/amount/account correlation |
| Admin edits DB status directly to "fix it" | Restricted tooling, audit approvals, and state-transition APIs |
| Outbox payload tampered after commit | Immutable payload fingerprint, DB ACLs, audit/forensic hashes if appropriate |
| Signed callback/user-supplied URL triggers SSRF | Call only fixed provider lookup endpoints; never follow untrusted callback payload URLs |
| Provider account changes after command creation | Pin account/scope on the operation; require explicit migration |
| Retrying an expired idempotency key | Manual review/lookup; never mint unauthorized new keys |

Never rely on storing `request_hash` as cryptographic security if canonicalization or access control is weak. For financial data, checksum fingerprints comparing operation parameters **differ** from cryptographic request/provider signatures.

### Observability Must Separate Business State from Delivery State

Sample structured audit record:

```json
{
  "operationId": "3c68ce60-d004-44af-9aec-fad921ce3f18",
  "orderId": "ORD-42",
  "paymentState": "UNKNOWN",
  "outboundJobState": "WAITING_RECONCILIATION",
  "attempts": 2,
  "errorCode": "NETWORK_OUTCOME_UNKNOWN",
  "providerAccountAlias": "merchant-a",
  "lastAttemptAt": "2026-12-11T09:02:00Z",
  "nextReconcileAt": "2026-12-11T09:05:00Z",
  "correlationId": "req-123"
}
```

In practice, `operationId` may appear in access-controlled logs, while raw IDs/account IDs must stay out of metric labels. Use provider aliases, route templates, error classes, and state names with bounded cardinality. Enforce masking and retention policies for DB audit/outbox payloads.

| Metric/Alert (Illustrative Names) | What It Detects |
| --- | --- |
| `outbox.ready_oldest_age_seconds` | Jobs not getting dispatched |
| `outbox.leased_expired_count` | Dead workers or overly short leases |
| `outbox.attempts_per_operation` | Retry amplification |
| `payment.unknown_age_seconds` | Unreconciled operations |
| `payment.reconciliation_success_rate` | Effectiveness resolving `UNKNOWN` |
| `payment.duplicate_effect_alerts` | Provider reporting two charges for one business ID |
| `payment.state_transition_rejected` | Stale webhooks/workers blocked from overwriting |
| `payment.provider_429_503_rate` | Rate limiting/outages |
| `outbox.dead_letter_count` | Operations needing intervention |
| `http.client.pool.pending_acquire` | Exhausted connection slots |
| `http.client.request_timeout` | HTTP attempts exceeding budget |
| `inbox.duplicate_event_count` | Duplicate webhook deliveries |
| `saga.compensation_pending_age` | Unresolved compensations |

Separate **infrastructure alerts** (growing outbox queue, saturated pools) from **business alerts** (`UNKNOWN` operations past SLA, duplicate charges, pending refunds). Watching HTTP 2xx rates alone cannot confirm money was recorded accurately.

### Quotas and Backpressure

A slow provider grows the `READY` outbox backlog. Design for it:
- Bounded poll batches, worker counts, per-provider concurrency/bulkheads, and rate limits.
- Database indexes on `next_attempt_at` and lease cleanup; partition/archive `DONE` jobs.
- Bounded HTTP response/error bodies and codecs, plus connect/pool/read deadlines.
- Retry budgets, jitter, and circuit breakers for outbound traffic; dedicated quota for reconciliation.
- Graceful shutdown: stop claiming new jobs, cancel attempts per policy, and let leases recover if workers are killed.
- Dead-letter/manual-review runbooks with operator triage rather than "log and ignore."
- Release HTTP connections/streams and DB connections on every error path.

**Never purge `UNKNOWN` outbox/job rows after a short TTL just to save disk.** Retention must cover idempotency windows, audits, provider settlement cycles, and compliance rules; at expiration, retain verified resolution proof or archive into an appropriate audit store.

## 17. Fault-Injection Testing: Local Commits, Remote Side Effects, and Lost Responses

A happy-path test checking only that an Order saved and Payment API returned 201 **proves nothing** under flaky networks. Inject faults **before/between/after both transactions** and simulate the provider committing a side effect while the client receives no response.

### 17.1. Testing One Local Transaction: Order and Outbox Commit or Roll Back Together

Use a database integration test matching production DB semantics (e.g., PostgreSQL via Testcontainers). Two fundamental assertions:

1. When `createOrderService.create(...)` succeeds, **Order, Payment Operation, and Outbound Job all exist**, sharing the same operation ID and immutable payload fingerprint.
2. When the outbox insert fails (e.g., constraint violation), **the Order insert and Payment Operation insert also roll back**. No "order awaiting charge" exists without its outbox intent.

Pseudo-test:

```java
@Test
void outboxInsertFailureRollsBackOrderAndOperation() {
    repositoryFaults.failNextOutboxInsert();

    assertThrows(RuntimeException.class,
            () -> createOrderService.create(command));

    assertFalse(orderDao.exists(command.orderId()));
    assertFalse(operationDao.existsForOrder(command.orderId()));
    assertEquals(0, outboxDao.countForOrder(command.orderId()));
}
```

`repositoryFaults` and the DAOs are **test fixtures**, not built-in Spring types. Do not run rollback tests inside a test-level `@Transactional` that auto-rolls back before assertions: verify persisted state **outside the service transaction boundary** using non-transactional tests or fresh transactions.

### 17.2. MockWebServer: Provider Committed, Response Cut Mid-Stream

A fake provider **deduplicates by `Idempotency-Key`**. Each request with the same key + payload returns one charge ID. On the first attempt, the provider commits the charge and disconnects while returning the response.

OkHttp MockWebServer 4.x and JUnit Jupiter example:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;
import okhttp3.mockwebserver.SocketPolicy;
import okio.Buffer;

final class IdempotentChargeDispatcher extends Dispatcher {
    private final ConcurrentHashMap<String, String> chargeByKey =
            new ConcurrentHashMap<>();
    private final AtomicInteger effects = new AtomicInteger();
    private final AtomicInteger received = new AtomicInteger();

    int effectsCommitted() {
        return effects.get();
    }

    int requestsReceived() {
        return received.get();
    }

    @Override
    public MockResponse dispatch(RecordedRequest request) {
        String key = request.getHeader("Idempotency-Key");
        if (key == null || key.isBlank()) {
            return new MockResponse().setResponseCode(400);
        }

        // Demo key deduplication. Production must also check payload
        // fingerprints, merchant scope, and in-flight concurrency.
        String chargeId = chargeByKey.computeIfAbsent(key, ignored -> {
            effects.incrementAndGet();
            return "CH-9001";
        });

        int attempt = received.incrementAndGet();
        String body = """
                {"state":"SUCCEEDED","chargeId":"%s"}
                """.formatted(chargeId);

        MockResponse response = new MockResponse()
                .setResponseCode(201)
                .addHeader("Content-Type", "application/json")
                .setBody(new Buffer().writeUtf8(body));

        if (attempt == 1) {
            // After the side effect is recorded in the map,
            // drop the network connection mid-response body.
            response.setSocketPolicy(
                    SocketPolicy.DISCONNECT_DURING_RESPONSE_BODY);
        }

        return response;
    }
}
```

Integration test using `HttpClient`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class PaymentIdempotencyWireTest {
    @Test
    void oneBusinessEffectEvenIfRequestIsRepeated()
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            var provider = new IdempotentChargeDispatcher();
            server.setDispatcher(provider);
            server.start();

            String stableKey = "pay-ORD-42-operation-1";
            String stableBody = """
                    {"merchantOrderId":"ORD-42",
                     "amountMinor":129000,"currency":"VND"}
                    """;

            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(2))
                    .build();

            HttpRequest request = HttpRequest.newBuilder(
                    server.url("/v1/charges").uri())
                    .header("Idempotency-Key", stableKey)
                    .header("Content-Type", "application/json")
                    .timeout(Duration.ofSeconds(3))
                    .POST(HttpRequest.BodyPublishers.ofString(stableBody))
                    .build();

            // First call may throw IOException or yield a truncated body
            // depending on transport/framing. Never assume HTTP success
            // until parser/body validation finishes.
            try {
                HttpResponse<String> first = client.send(
                        request, HttpResponse.BodyHandlers.ofString());
                // Even if returned, the adapter must schema-validate the body.
                // Do not assert exact body at this fault boundary.
            } catch (java.io.IOException expectedAmbiguity) {
                // In the application: persist UNKNOWN, never DECLINED.
            }

            HttpResponse<String> retry = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            assertEquals(201, retry.statusCode());
            assertTrue(retry.body().contains("CH-9001"));
            assertEquals(1, provider.effectsCommitted());
            assertTrue(provider.requestsReceived() >= 2);
        }
    }
}
```

**Test limitations:** `DISCONNECT_DURING_RESPONSE_BODY` simulates an incomplete response. Never assume sockets always cut at the exact byte offset or that JDK throws identical exceptions across every OS/transport; the body may simply arrive truncated for the parser to catch. An HTTP client may also perform transport retries under specific conditions. The most reliable assertions are **the provider committed one logical effect**, and the client never mistakes a corrupted body for payment confirmation.

In this test, the fake server deliberately deduplicates only by key; a real production provider must also reject **same key + different payload**, enforce atomic deduplication on concurrent requests, and retain outcomes long enough. Add tests for payload fingerprint conflicts and concurrency.

### 17.3. Testing Crash Windows Around Both Transactions

| Fault Point | What Must Be Proven |
| --- | --- |
| Failure before local `COMMIT` | No Order, Operation, or Outbox row published |
| Crash right after `COMMIT`, before poll | `READY` outbox row survives; another worker picks it up |
| Crash after claim, before HTTP | Lease expires; job recovers |
| Crash after provider commit, before response | Local state `UNKNOWN`; lookup or same-key retry creates no duplicate |
| Crash after HTTP 201, before TX B | New worker recovers and updates cleanly without re-charging |
| TX B Order update fails | Operation and Job updates roll back together; tables stay consistent |
| Lease expires, Worker A replies late | Fencing blocks Worker A from overwriting Worker B's state |
| Two workers send same key on lease race | Provider creates only one effect; local state converges |
| Outbox `READY` across multiple restarts | Job never lost, no new operation ID created |
| Retry same key with different amount | Conflict/quarantine, never sends two charge amounts |
| Provider idempotency retention expires while `UNKNOWN` | Stops automatic POSTs; routes to manual review |
| Provider returns 202 with operation ID | `PENDING`/`WAITING`, never marks `PAID` |
| Provider 422 terminal decline with valid code | `DECLINED_FINAL`, never retries charge |
| Provider 409 key in-flight | Look up/poll per contract, never mints new key |
| Provider 503 after committing charge | `UNKNOWN`, never assumes uncharged |
| Success callback arrives before HTTP 202 | Terminal `SUCCEEDED` never downgraded to `PENDING` |
| Duplicate success callbacks with same event ID | Inbox deduplicates; fulfillment runs once |
| Pending/success events arrive out of order | `SUCCEEDED` never rolls back to `PENDING` |
| Refund saga times out | Refund enters its own `UNKNOWN`; never blindly sends a new refund key |
| Outbox record belongs to another tenant | Never dispatched via wrong provider account |
| Worker cancelled mid-body | Releases stream, pool slot, and recovers lease |
| Disk/quota full or DB unavailable | Intent preserved; alerts on outbox backlog |

### 17.4. Assert Business State, Not Just HTTP Statuses

Example complete test assertion:

```text
GIVEN order + outbound intent COMMITTED
AND provider "charges once, then loses response"
WHEN dispatcher executes and sees UNKNOWN
THEN:
  payment state = UNKNOWN
  order status = PAYMENT_PENDING
  outbox status = WAITING_RECONCILIATION or safe retry state
  stable idempotency key unchanged
  provider effects count = 1
WHEN reconciliation confirms charge CH-9001
THEN:
  payment state = SUCCEEDED
  order status = PAID
  outbox terminalized
  provider effects count STILL = 1
  no duplicate fulfillment event
```

Run such tests in integration scenarios with a real database and fake HTTP provider, checking state **after commit** rather than inspecting pre-flush Java objects.

### 17.5. Testing Observability and Backpressure

Beyond correctness, verify:
- Growing `READY` jobs while the provider hangs never spawns unbounded threads or HTTP connections.
- The reaper recovers expired leases without looping infinitely once deadlines expire.
- Retries use jitter and respect attempt/time caps; `429 Retry-After` is honored properly.
- Raw authorizations, card details, and idempotency keys never appear in error logs.
- The poller can still process healthy jobs after a job times out (no stuck pool).
- `UNKNOWN` operations exceeding SLA fire alerts and route to manual review.
- Worker shutdown preserves durable intents and holds no DB transactions across HTTP.

A transaction-safe outbox guarantees only **no lost intent**; end-to-end tests prove business effects are never duplicated and final states reconcile accurately.

## 18. Case Study: Ticketing App Creating Orders, Charging, and Holding Seats Under Network Faults

Suppose a ticketing application runs this workflow:

1. Persist order `ORDER-2026-0042` in local PostgreSQL.
2. Send an HTTP POST to charge 1,290,000 VND.
3. Reserve 2 seats in the seating inventory system.
4. Return the result to the customer and unlock ticket downloads.

Business requirements: **never charge twice**, **never issue tickets without confirmed payment success**, **never hold seats indefinitely**, and make every `UNKNOWN` transaction investigable.

### Broken Design

```java
@Transactional
void purchaseTicket(TicketRequest r) {
    orders.save(r);
    paymentClient.charge(r);    // Remote side effect.
    seatsClient.reserve(r);     // Another remote side effect.
    orders.markCompleted(r);
}
```

Realistic failure timeline:

```text
12:00:00 DB insert order (uncommitted)
12:00:01 Provider charge succeeds (CH-9001)
12:00:02 Seat reservation times out
12:00:03 @Transactional rolls back local order
12:00:10 Customer retries POST purchase
12:00:11 New request charges again (CH-9002)
```

From the customer's perspective: no tickets, charged twice. Moreover, a seat-reservation HTTP timeout does not prove the reservation failed; the seats may actually be held, creating further inconsistency.

### Resilient Design Using a State Machine

Choose one `ticketPurchaseOperationId` stable per client command and tenant. One local transaction creates `Order`, `PaymentOperation`, and outbox job `REQUEST_CHARGE`. The API returns `202 Accepted` with the operation ID, or shows `PENDING` if using a polling UI. Never issue tickets before payment is confirmed.

Sequence afterward:

```mermaid
sequenceDiagram
    participant C as Customer
    participant A as Ticket API
    participant DB as Local DB
    participant W as Worker
    participant P as Payment Provider
    participant S as Seat Service
    C->>A: POST /purchases, Client-Command-ID
    A->>DB: TX: Order PENDING + payment op + outbox
    DB-->>A: COMMIT
    A-->>C: 202 + operation ID
    W->>DB: Claim outbox lease
    W->>P: POST charge, stable Idempotency-Key
    P--xW: 201 response lost
    W->>DB: Record UNKNOWN / schedule reconciliation
    W->>P: Lookup by operation / idempotency key
    P-->>W: Charge CH-9001 SUCCEEDED
    W->>DB: TX: Payment SUCCEEDED, Order PAYMENT_CONFIRMED
    W->>S: Reserve seats, stable reservation key
    S-->>W: Reservation confirmed
    W->>DB: TX: Order TICKET_READY + outbox fulfillment event
    C->>A: GET /purchases/{operationId}
    A-->>C: TICKET_READY
```

If Seat Service definitively fails after payment succeeds, the saga decides between retrying seats within deadline or launching a separate **refund operation**. If seat reservation hits `UNKNOWN`, **look up first**; never blindly cancel seats or refund without knowing whether seats were held.

### Caller-Facing API Representation

```json
{
  "purchaseOperationId": "a0a93b83-6d16-4e35-8e9b-d17266431fe2",
  "orderId": "ORDER-2026-0042",
  "state": "PAYMENT_RECONCILIATION",
  "completed": false,
  "payment": {
    "outcome": "UNKNOWN",
    "providerChargeId": null
  },
  "seatReservation": {
    "state": "NOT_STARTED"
  },
  "messageCode": "PROCESSING_PENDING_CONFIRMATION"
}
```

Note: `UNKNOWN` does not mean `payment.failed`. The UI should not show a "Pay again with a new transaction" button while the current operation is unresolved; if such an option is offered, orchestration policy must guard against duplicate charges, verify provider status, and warn clearly about the risk.

### Correctness Across the Timeline

| Failure Point | How the New Workflow Responds |
| --- | --- |
| Initial DB transaction fails | No Order/Outbox exists; caller gets failure, no HTTP charge sent |
| Worker killed after DB commit | `READY` outbox survives; another worker dispatches upon startup |
| Payment POST charged, response lost | `UNKNOWN`, lookup/retry with same stable key per contract |
| `SUCCEEDED` callback arrives right after timeout | Inbox updates local state; reconciliation sees terminal state and stops |
| Two workers POST on lease expiry | Provider deduplicates same payment key; no `CH-9002` |
| Seat service returns 503 after charge succeeds | Bounded retries or compensation flow; never erases Payment success |
| Refund HTTP times out | Refund gets its own `UNKNOWN`, lookup, never sends a new key |
| Caller resends `CreatePurchase` with same command ID | Returns existing operation or payload conflict; no duplicate order |
| User opens status page mid-processing | Returns honest `PENDING`/`UNKNOWN`, never falsely claims `FAILED` |
| Provider account token expires | Pauses dispatch, alerts/manages credentials; never switches merchant accounts |

### Self-Check Questions

1. Why doesn't `@Transactional` on a method containing an HTTP POST roll back HTTP when SQL rolls back?
2. Does "DB before HTTP" eliminate all failure windows?
3. Why doesn't a timeout after sending a body prove the provider never processed it?
4. In an Outbox design, which rows must be written in the same local transaction?
5. Can `@TransactionalEventListener(AFTER_COMMIT)` replace a durable outbox? Why or why not?
6. Does an HTTP POST become idempotent just because the client sends an arbitrary `Idempotency-Key` header?
7. How do a stable idempotency key and an attempt ID differ?
8. Why must reusing the same key with a different amount be detected?
9. What does `FOR UPDATE SKIP LOCKED` solve, and what does it not solve?
10. Why does lease expiration require fencing when old responses arrive late?
11. What must happen if the provider succeeded but the local transaction saving `PAID` failed?
12. May a `202 Accepted` response from a provider be marked as Payment `SUCCEEDED`?
13. When an immediate post-timeout provider lookup returns 404, why shouldn't we conclude no charge occurred?
14. Does exhausting a retry budget mean Payment is `DECLINED_FINAL`?
15. Why separate the outbound job state from the payment business state?
16. Can a callback arrive before the POST response? How do you prevent downgrading `SUCCEEDED` to `PENDING`?
17. Is inbox deduplication by event ID enough to prevent two different charges on the same order?
18. May a webhook be acknowledged before local DB `COMMIT`?
19. Why isn't a refund an atomic rollback of a charge?
20. When seat reservation is `UNKNOWN`, should you immediately issue a new reserve call with a new key?
21. Why does Saga compensation also need outbox/idempotency/reconciliation?
22. Does `WebClient`'s `Mono.timeout` prove the provider cancelled the charge upon timeout?
23. When an app uses JPA/JDBC, why shouldn't blocking DB calls run on Netty event loops?
24. If an idempotency key's retention expired while still `UNKNOWN`, what should happen?
25. Which three metrics reveal a stalled outbox even when HTTP healthchecks are green?
26. What must a lost-response test assert on the fake provider side?
27. If a caller retries the same `clientCommandId` with a different payload, how should it be handled?
28. May Bearer tokens be forwarded when a provider returns HTTP 302 to an unapproved host?
29. If a 502 occurs after server commit, what happens when gateway + adapter + worker all retry?
30. What conditions must hold before an order is published as `PAID`/`TICKET_READY`?

**Hints:** (1) The DB manager does not control remote providers. (2) No, crashes can occur between commit and send. (3) Responses can drop after the effect commits. (4) Domain/order + operation + outbound intent. (5) No, in-memory events can be lost after commit. (6) No, the provider must enforce a dedup contract. (7) Operation keys stay constant; attempt IDs change per send. (8) Prevents payload drift and mismatched duplicate charges. (9) Prevents concurrent claims, not double sends after lease expiry. (10) Stale workers lose authority to update local state. (11) Reconcile/retry the same operation, never mint a new charge. (12) No, it remains pending. (13) Eventual consistency. (14) No, remain `UNKNOWN` without proof. (15) Delivery differs from business completion. (16) Yes; CAS/monotonic state transitions. (17) No, unique domain/provider references are needed. (18) No. (19) A refund is a new effect. (20) No, look up or use the same key per contract. (21) Compensations have failure windows too. (22) No. (23) Blocking the event loop stalls request/reactive threads. (24) Manual review/provider reconciliation, no blind auto-POST. (25) Oldest ready job age, `UNKNOWN` age, expired lease count. (26) Committed effect count = 1 even with HTTP requests >= 2. (27) Conflict, never create a new operation. (28) No. (29) Retry amplification and excess remote load. (30) Authoritative payment success and all required fulfillment steps committed.

## 19. Implementation Checklist and References

### Architecture and Data Checklist

- [ ] Clearly defined business operation IDs, idempotency key scopes, and caller/tenant/provider-account identities.
- [ ] Never call HTTP side effects inside a DB transaction expecting rollback protection.
- [ ] Write Order/Operation/Outbox in **one local DB COMMIT**; rolling back one row rolls back all.
- [ ] Enforce unique constraints for duplicate client commands, logical payments, outbox events, and provider charge references.
- [ ] Use immutable provider payloads + fingerprints to block same-key retries with altered amounts/currencies.
- [ ] Separate order, payment, and job states; never treat delivery `DONE` as business `SUCCEEDED`.
- [ ] Distinguish `SUCCEEDED`, `DECLINED_FINAL`, `ACCEPTED_PENDING`, and `UNKNOWN`.
- [ ] Never downgrade `UNKNOWN` to terminal failure solely on timeouts, 502, 503, or exhausted retry budgets.
- [ ] Never mark payment succeeded just because HTTP returned 2xx, especially 202.
- [ ] Workers claim via short leases and short DB transactions; never hold row locks across HTTP.
- [ ] Implement lease recovery, fencing tokens, and compare-and-set state transitions to block stale writes.
- [ ] Persist job state and payment/order state **in the same transaction** when handling outcomes.
- [ ] Replay HTTP using the exact same idempotency key and payload, understanding provider TTL/dedup semantics.
- [ ] Never assume `FOR UPDATE SKIP LOCKED` or broker partitioning alone eliminates duplicate HTTP sends.
- [ ] For `UNKNOWN` states, look up by provider reference/key, webhooks, or settlement reports; provide manual review paths.
- [ ] Never treat an immediate 404 lookup after a POST timeout as proof of non-execution when the provider is eventually consistent.
- [ ] Verify callback HMAC/timestamp/account/correlation before writing; update inbox and domain in the same transaction.
- [ ] Block duplicate and out-of-order callbacks; never downgrade terminal success to pending.
- [ ] If using Sagas, define step order, timeouts, compensation operation IDs, and failure/manual-review paths.
- [ ] Refunds/cancellations/inventory releases are new side effects with dedicated idempotency and reconciliation.

### HTTP, Operations, and Testing Checklist

- [ ] Provider-specific `RestClient`/`WebClient`/JDK `HttpClient` configured with HTTPS, trust, proxy, redirects, auth, and approved hosts.
- [ ] Bound connect/pool/first-byte/read/absolute deadlines, retry budgets, HTTP error-body bytes, and codec buffers.
- [ ] Prevent HTTP adapters and gateways from multiplying worker attempts without a single retry owner.
- [ ] Honor `Retry-After` on 429/503, backoff+jitter, and connection pool quotas.
- [ ] Same logical operation uses one stable key across app restarts, lease expirations, and network resets.
- [ ] Record provider references, error codes, attempt counts, next reconcile times, and audits without storing secrets.
- [ ] Partition data/queues/credentials by tenant/provider account; never send `Authorization` across unapproved redirects.
- [ ] Emit metrics for oldest `READY` age, lease expirations, `UNKNOWN` age, reconciliation success, duplicate effects, and DLQ.
- [ ] Enforce cleanup/retention for `DONE`/`DEAD_LETTER` without purging unresolved `UNKNOWN` records.
- [ ] Test transaction rollbacks, crashes after commit, crashes after HTTP effects, lost responses, timeouts, 202 pending, and 422 terminal declines.
- [ ] Test duplicate commands, same-key-different-payload, concurrent provider dedup, stale-lease fencing, and out-of-order callbacks.
- [ ] Test reconciliation across `NOT_FOUND` consistency windows, expired idempotency TTLs, and manual review.
- [ ] Test HTTP failure cleanup: closed streams/connections, released buffers, restored worker capacity, and zero prolonged DB locks.
- [ ] For financial/access-control workflows, establish auditing/incident runbooks and manual reconciliation capabilities before launch.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — idempotent HTTP methods, POST, 2xx/4xx/5xx, 202, and `Retry-After`.
- [IETF HTTPAPI — Idempotency-Key Header draft](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/) — idempotency header design; verify document status and actual provider contracts.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — typed error responses without turning transport errors into business outcomes.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — local transactions, propagation, proxy behavior, and transaction boundaries.
- [Spring Framework — RestClient](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — HTTP request/response handling and `exchange` callbacks.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP, status mapping, cancellation, and body handling.
- [Spring Framework — TransactionalOperator](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html) — programmatic/reactive local transaction boundaries.
- [PostgreSQL — SELECT / SKIP LOCKED](https://www.postgresql.org/docs/current/sql-select.html) — row locking and `FOR UPDATE SKIP LOCKED`.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) — transaction visibility/isolation and concurrency.
- [Microservices.io — Transactional Outbox Pattern](https://microservices.io/patterns/data/transactional-outbox.html) — durable local writes + outbound events and at-least-once delivery.
- [Microservices.io — Idempotent Consumer Pattern](https://microservices.io/patterns/communication-style/idempotent-consumer.html) — duplicate message handling/inbox.
- [Microservices.io — Saga Pattern](https://microservices.io/patterns/data/saga.html) — choreography/orchestration and compensating transactions.
- [Oracle Java — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — JDK HTTP client connection reuse and request execution.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — timeouts, pool limits, and network lifecycles.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/#mockwebserver) — HTTP fault simulation and testing lost responses.
- [OWASP — Server-Side Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — outbound destination/redirect safeguards.
