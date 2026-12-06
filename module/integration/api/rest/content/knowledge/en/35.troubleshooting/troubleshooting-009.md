# Duplicate Side Effects from Retries, Timeouts, and Wrong Deduplication Scope

In the **INTEGRATION_API_REST** module, designing a reliable REST API requires understanding not only resources, URIs, methods, and HTTP status codes, but also what happens when a client resends a request after a **timeout** or lost response. An API with a clean OpenAPI spec, proper authentication, and valid JSON responses can still create **two orders, deduct inventory twice, charge a card twice, or send duplicate notifications** for an action the user intended to perform once.

This lesson belongs to the **Troubleshooting** group, focusing on investigating and preventing **duplicate side effects from retries, timeouts, and wrong deduplication scope**. The main example uses an order-creation API with Java/Spring, PostgreSQL, and the outbox pattern; the same principles apply to payments, reservations, provisioning, sending emails, and message queue processing.

## 1. Recognizing the Bug: One Intent, Multiple Executions

Suppose a user clicks "Place Order" exactly once. The frontend sends:

```http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 7e32c9e2-9db7-473b-9888-35a42c81f99f

{
  "checkoutId": "checkout-881",
  "items": [{"sku": "BOOK-42", "quantity": 1}]
}
```

The server creates the order successfully, but the client times out before receiving `201 Created`. The client or gateway retries the same request. If the server fails to recognize this as **the same business operation**, the second attempt can create a duplicate order.

The key is distinguishing:

- **Request send count:** initial attempt plus retries from browser, SDK, gateway, or background jobs.
- **Server processing count:** can exceed the number of user actions.
- **Database write count:** can exceed one if database-level protection is missing.
- **Side-effect execution count:** charging, inventory deduction, sending emails, or publishing messages can still duplicate even when only one order row exists.

The most dangerous situation is an **ambiguous outcome**: the client sees a timeout and assumes failure, while the server actually committed. A timeout means the client **did not receive a response in time**—not that the server transaction rolled back.

### Common Operational Symptoms

| Symptom | First hypothesis to test |
| --- | --- |
| Two orders milliseconds apart with identical cart | Client/gateway retry or two concurrent requests |
| Single order yet two payment charges | Payment side effect executed multiple times |
| Same `Idempotency-Key` creates a new order each time | Key stored in memory/cache only, non-atomic check-then-act, or wrong scope |
| Retry blocked for a different user | Global key without tenant/operation partitioning |
| Retry with same payload treated as a brand-new request | Client regenerates key per attempt, TTL too short, or gateway strips header |
| Duplicate emails sent after job re-run | Message consumer lacks deduplication or marks processed after side effect |

Never diagnose from an isolated "HTTP 504" or "timeout" log line. Correlate **requests, database transactions, and downstream side effects** under the same business intent.

## 2. Why Timeout + Retry Causes Duplicates

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway
    participant A as Order API
    participant D as Database
    C->>G: POST /orders (key=K)
    G->>A: Forward request K
    A->>D: INSERT order O-101 + COMMIT
    D-->>A: Commit succeeded
    Note over A,G: Slow response or dropped connection
    G--xC: 504 / timeout
    C->>G: Retry POST (key=K)
    G->>A: Forward request K
    Note over A: Without atomic deduplication...
    A->>D: INSERT order O-102
    D-->>A: Commit succeeded
    A-->>C: 201 Created (O-102)
```

The client sees one failure and one success; the database ends up with two orders. The bug comes from **retrying an unprotected operation**, not from HTTP 504 itself creating an order.

Many points can lose a response:

1. Request never reached the server: retry may be the first execution.
2. Request reached the server and transaction rolled back: retry may be the first successful execution.
3. Server committed but the response was lost: retry duplicates side effects without deduplication.
4. Server returned the response but proxy/client dropped it: same behavior as case 3.
5. Server committed the order then called an external service whose response was lost: **external side-effect** outcome is also unknown.

From the client side looking solely at a timeout, there is no reliable way to distinguish these cases. Therefore, the server must be designed so replayed requests produce no unintended extra side effects.

### Distinguishing Three Properties

**Retryable** means the client is allowed to retry under published policy. **Idempotent** means executing the same operation multiple times yields the same effective state as executing it once; HTTP responses across attempts need not be byte-identical. **Exactly-once end-to-end** requires guarantees spanning independent components and generally cannot be claimed without dedicated coordination and downstream guarantees.

In REST, `GET` is expected to be *safe* (causing no client-requested side effects); `PUT` and `DELETE` carry idempotent semantics. `POST` is normally non-idempotent unless mechanisms are added. Even so, a `PUT` can still duplicate emails or published messages if the implementation triggers side effects on every call: **HTTP method semantics do not automatically protect downstream systems**.

## 3. Tracing Retry Sources and Failure Boundaries

Before editing code, identify **who retries, when they retry, and which identifier stays constant**:

| Layer | Common mechanism | What to observe |
| --- | --- | --- |
| Browser / mobile app | User double-clicks, SDK timeout, interceptor retry | Stable `clientOperationId` per action, attempt number, whether key stays identical or rotates |
| Load balancer / reverse proxy | Upstream retry on connection reset, gateway timeout | Route, upstream attempts, proxy headers, whether request was forwarded multiple times |
| Service-to-service | HTTP client retries `502/503/504`, connection timeouts | Method, retry policy, total deadline, forwarded idempotency key |
| Message broker / job | At-least-once delivery, redelivery, cron retries | Message ID, delivery count, consumer ID, ack/nack, commit timing |
| External payment/email | Client SDK retries, redelivered callbacks/webhooks | Provider request ID, payment intent ID, webhook event ID, provider idempotency contract |

Traces can break across retry attempts; therefore separate clearly:

- `traceId`/`spanId`: traces a single processing path; each retry attempt may get a different trace.
- `requestId`: identifies each individual HTTP request for debugging.
- `clientOperationId` or `checkoutId`: represents **one business intent** across all attempts.
- `Idempotency-Key`: identifies retries of the **same API operation** within the defined scope.
- `orderId` / `paymentIntentId` / `outboxEventId`: identifies actual resources or side effects.

Never collapse all of these into a single `requestId`. If every retry generates a new `requestId`, you lose the ability to link attempts back to one user action.

## 4. Deduplication with the "Wrong Scope": The Hardest Bug to Spot

An idempotency key only has meaning when the server defines an explicit **key scope** and **retention window**. Suppose the frontend sends key `K`. Each mistake below causes a distinct failure:

| Mistake | Consequence | Proper design |
| --- | --- | --- |
| Scoping `K` globally across the system | Two tenants accidentally picking `K` receive each other's cached responses | Bind key to verified tenant/principal and operation |
| Scoping by IP or session only | Multiple users share a NAT; session changes break deduplication | Derive tenant/principal from verified auth, not IP |
| Scoping by per-attempt `requestId` | Retries carry new IDs and bypass deduplication | Key by stable intent across attempts |
| Including volatile timestamps/trace IDs in scope | Every attempt builds a fresh effective key | Include only fields defining the operation's semantics |
| Scoping by endpoint without checking payload | Same key with a different cart returns the wrong order | Store request fingerprint and reject reuse with mismatched body |
| Scoping by payload without a user-supplied key | Two legitimate purchases with identical carts get falsely blocked | Use client-generated key per *intent*, never dedup all identical JSON |
| Storing keys in single-instance memory | Retries routed to another pod run as brand-new requests | Use shared datastore with unique/atomic constraints |
| 30-second TTL while SDKs retry for hours | Expired TTL triggers re-execution | Publish a sufficiently long dedup window plus business keys |
| Separate Redis "check then set" | Race across nodes; cache loss leaves DB data unprotected | Atomic insert/constraint or transactional reservation |

For `POST /v1/orders`, an appropriate scope identifier is:

```text
(authenticated tenantId, operationId = "createOrder:v1", Idempotency-Key)
```

For end-user public APIs, you may also include `principalId` to govern who may replay stored results, depending on your authorization model. **Always re-authenticate and re-authorize** before replaying a stored response. Never trust a caller-supplied `tenantId` in headers, queries, or bodies unless verified by auth.

Same key, same scope, **different payload** is a conflict. Return `409 Conflict` (or equivalent contract error) clearly stating the key was reused for another request—never create a new resource and never blindly return the first payload's result. The same key across **two distinct valid scopes** is not automatically the same operation.

### Do Not Equate Idempotency Keys with Business Keys

`Idempotency-Key` deduplicates **replays of an HTTP operation**. `checkoutId` or `merchantOrderId` represents **uniqueness of the business intent**, protecting even when the frontend accidentally generates a new key.

Example:

- Retry creating an order with the same `Idempotency-Key=K` and `checkoutId=C`: replay the existing order result.
- Two requests with different keys yet the same `checkoutId=C`: domain-level unique constraint blocks creating two orders for one checkout. The API should specify returning `409`, returning the existing order (after permission check), or a documented rule.
- Two separate purchases of the same book with two distinct `checkoutId`s: **two valid transactions**, never deduplicated just because the JSON matches.

## 5. Defining the Retry/Idempotency Contract in the API

Example contract for `POST /v1/orders`:

| Condition | Expected outcome |
| --- | --- |
| New key, valid request | Process once and return `201 Created` with `Location` |
| Same key, same scope, same payload, committed | Create no duplicate order; replay stored result (e.g., `201`, `Location`, response body) |
| Same key/scope, different payload | `409 Conflict` with error code `IDEMPOTENCY_KEY_REUSED` |
| Same key/scope still in progress | Bounded wait or documented transient response, e.g., `409`/`202` with status-check instructions |
| Missing key on endpoint requiring it | `400 Bad Request` (or unified contract error code) |
| After key retention expires | Documented policy; may become a new operation unless guarded by a business key |
| Caller lacks permission to read old order | Enforce current authentication/authorization; never leak cached data |
| Request failed before side effects | Policy-dependent: may permit retries; document which errors are stored/replayed |

**Do not cache every error identically.** A `400` validation error normally should not lock a key permanently if nothing was processed, whereas failures after side effects require verifiable state. Some systems persist the exact first outcome including errors; others persist only after transaction commit. Pick an explicit policy and test it consistently.

### Example OpenAPI Specification

The snippet below illustrates the key parts of an operation (not a complete OpenAPI file):

```yaml
paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Create an order
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          description: >-
            Stable key for one order-creation operation. Reuse the same key
            with the same payload when retrying within the 24-hour dedup window.
          schema:
            type: string
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [checkoutId, items]
              properties:
                checkoutId:
                  type: string
                items:
                  type: array
                  minItems: 1
                  items:
                    type: object
                    required: [sku, quantity]
                    properties:
                      sku: { type: string }
                      quantity: { type: integer, minimum: 1 }
      responses:
        '201':
          description: >-
            Order created; retries with the same key and payload within the
            dedup window return the originally created order result.
          headers:
            Location:
              description: URI of created order
              schema: { type: string }
        '400':
          description: Missing or malformed key or request
        '401':
          description: Unauthenticated
        '403':
          description: Forbidden
        '409':
          description: Key reused with different payload or duplicate checkout
        '429':
          description: Rate limit exceeded
        '503':
          description: Service temporarily unavailable
```

"24 hours" is merely an **illustrative policy**; production values must match retry windows, background processing times, and business rules. Documentation should state how long callers keep keys, when to mint fresh keys, how to query status on timeouts, and which error codes are retryable.

## 6. Deduplication Data Model in PostgreSQL

When order creation and outbox insertion share the **same PostgreSQL database**, deduplication can rely on unique constraints and transactions.

```sql
CREATE TABLE api_idempotency (
    tenant_id           text        NOT NULL,
    operation_id        text        NOT NULL,
    idempotency_key     text        NOT NULL,
    request_fingerprint text        NOT NULL,
    state               text        NOT NULL
        CHECK (state IN ('PROCESSING', 'COMPLETED')),
    response_status     integer,
    response_body       jsonb,
    response_location   text,
    created_at          timestamptz NOT NULL DEFAULT now(),
    expires_at          timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, operation_id, idempotency_key)
);

CREATE TABLE orders (
    id                bigserial   PRIMARY KEY,
    tenant_id         text        NOT NULL,
    checkout_id       text        NOT NULL,
    state             text        NOT NULL,
    UNIQUE (tenant_id, checkout_id)
);

CREATE TABLE outbox_events (
    id                uuid        PRIMARY KEY,
    tenant_id         text        NOT NULL,
    aggregate_id      bigint      NOT NULL,
    event_type        text        NOT NULL,
    payload           jsonb       NOT NULL,
    created_at        timestamptz NOT NULL DEFAULT now(),
    delivered_at      timestamptz
);
```

This is a learning schema; production needs operational indexes, retention cleanup, key length/format limits, sensitive-data encryption policies, and proper migration tooling.

**Fingerprint** is a digest of the meaningful request elements: HTTP operation, canonicalized request body, and parameters altering business effects. For example, SHA-256 over canonicalized JSON plus version context. Canonicalization must be deterministic across attempts, including property ordering, numeric formatting, and Unicode; calling `ObjectMapper.writeValueAsString` alone does not guarantee canonical JSON if config/map ordering varies. Never log raw bodies, tokens, card data, or secrets; for sensitive inputs, use hashes/HMACs and strict retention.

### Atomic Transaction for a New Request

Inside **one transaction**, execute in order:

1. Check auth, permissions, and input validation before touching any stored response.
2. Attempt to insert an `api_idempotency` row with the composite key. A successful insert grants execution rights to this request.
3. If the key already exists, **lock/read** the committed row; compare fingerprints. Mismatch returns conflict. Match with `COMPLETED` replays the stored result without touching `orders` or outbox.
4. When granted execution, write `orders` and `outbox_events`, then store the response in `api_idempotency`.
5. Commit all three changes together. Order creation is considered complete only after commit succeeds.

Conceptual SQL example:

```sql
BEGIN;

INSERT INTO api_idempotency (
    tenant_id, operation_id, idempotency_key,
    request_fingerprint, state, expires_at
)
VALUES (
    :tenant, 'createOrder:v1', :idem_key,
    :fingerprint, 'PROCESSING', now() + interval '24 hours'
)
ON CONFLICT DO NOTHING;

-- Check affected row count to distinguish "new" vs. "already exists".
-- Then read current lock row; SELECT FOR UPDATE serializes
-- concurrent threads sharing the same key inside transactions.
SELECT request_fingerprint, state, response_status,
       response_body, response_location
FROM api_idempotency
WHERE tenant_id = :tenant
  AND operation_id = 'createOrder:v1'
  AND idempotency_key = :idem_key
FOR UPDATE;

-- Existing-key branch: different fingerprint -> 409;
-- matching fingerprint + COMPLETED -> replay, COMMIT, return stored result.
-- Newly-inserted branch: INSERT order + INSERT outbox + UPDATE result.

INSERT INTO orders (tenant_id, checkout_id, state)
VALUES (:tenant, :checkout_id, 'PENDING_PAYMENT')
RETURNING id;

INSERT INTO outbox_events (
    id, tenant_id, aggregate_id, event_type, payload
)
VALUES (
    :event_id, :tenant, :order_id, 'OrderCreated', :event_payload::jsonb
);

UPDATE api_idempotency
SET state = 'COMPLETED',
    response_status = 201,
    response_location = :location,
    response_body = :response_body::jsonb
WHERE tenant_id = :tenant
  AND operation_id = 'createOrder:v1'
  AND idempotency_key = :idem_key;

COMMIT;
```

**This illustrates algorithmic branches**, not a SQL script to execute linearly on every request. The replay branch stops **before** `INSERT orders`/`INSERT outbox`; bind variables are supplied by the service. Also handle unique-constraint violations on `(tenant_id, checkout_id)` when two different idempotency keys target the same checkout.

In PostgreSQL, `INSERT ... ON CONFLICT` can block waiting for an in-flight transaction holding the same unique key; once the first commits, the waiting branch reads committed state under appropriate isolation (typically `READ COMMITTED`). Under `SERIALIZABLE` or `REPEATABLE READ`, handle serialization failures by retrying the **entire transaction** with bounded attempts. Never hold database transactions open while calling slow external payment services.

The benefit of committing together is that if the process crashes before `COMMIT`, everything rolls back; if it crashes after `COMMIT`, the order, outbox event, and replay record all survive. It does not by itself protect downstream targets called later by the outbox worker.

### Java/Spring Service Outline

The snippet outlines the service flow assuming repositories implement the atomic SQL above:

```java
@Service
class CreateOrderService {
    private final IdempotencyRepository idempotency;
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    CreateOrderService(
        IdempotencyRepository idempotency,
        OrderRepository orders,
        OutboxRepository outbox
    ) {
        this.idempotency = idempotency;
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    CreateOrderResult create(
        AuthenticatedTenant actor,
        String idempotencyKey,
        CreateOrderCommand command
    ) {
        requireCreateOrderPermission(actor);
        validate(command);

        String operation = "createOrder:v1";
        String fingerprint = canonicalFingerprint(command);

        // tryReserve: INSERT ... ON CONFLICT DO NOTHING;
        // lock: SELECT ... FOR UPDATE with the same composite key.
        boolean firstAttempt = idempotency.tryReserve(
            actor.tenantId(), operation, idempotencyKey, fingerprint
        );
        IdempotencyRecord record = idempotency.lock(
            actor.tenantId(), operation, idempotencyKey
        );

        if (!record.fingerprint().equals(fingerprint)) {
            throw new IdempotencyKeyReuseException();
        }
        if (!firstAttempt) {
            if (!record.isCompleted()) {
                throw new OperationStillProcessingException();
            }
            return record.storedResult();
        }

        Order order = orders.createUniqueCheckout(
            actor.tenantId(), command.checkoutId(), command.items()
        );
        outbox.enqueueOrderCreated(actor.tenantId(), order);

        CreateOrderResult result = CreateOrderResult.created(
            order.id(), "/v1/orders/" + order.id()
        );
        idempotency.complete(
            actor.tenantId(), operation, idempotencyKey, result
        );
        return result;
    }
}
```

`AuthenticatedTenant`, `IdempotencyRepository`, `OrderRepository`, `OutboxRepository`, and `CreateOrderResult` are domain types **you must implement**; the code highlights transaction boundaries. Never back the repository with an in-memory `HashMap` in production. In Spring, `@Transactional` must be invoked through the Spring proxy—never rely on self-invocation expecting transactions to apply.

In this single-transaction model, `PROCESSING` only exists **uncommitted** while order creation runs; concurrent retries wait on the unique key and see `COMPLETED`, or proceed if the initial transaction rolled back. Do not assume observing `PROCESSING` is the common path under this algorithm. If an application **reserves the key in a separate transaction** for long-running or async work, you must also build leases, owners, heartbeats, deadlines, and recovery so keys do not get stuck forever.

### When Is This Pattern Not Enough?

- A request writes across **multiple databases without a shared transaction**.
- The service calls a payment provider inside a transaction and crashes after payment succeeds.
- Outbox publishes to a broker yet misses the ack; the publisher resends.
- Two consumer pods process duplicate deliveries of the same message.
- Key TTL expires before a delayed retry arrives.

These scenarios require deduplication and reconciliation at **each side-effect boundary**, not solely at the HTTP controller.

## 7. Preventing Duplicates Across Outbox and Consumers

When creating an order must trigger payment or email, never do "write DB then call HTTP" expecting a local transaction to protect both.

```mermaid
flowchart LR
    A[POST /orders + key K] --> B[DB transaction]
    B --> C[(Orders)]
    B --> D[(Idempotency result)]
    B --> E[(Outbox event E)]
    E --> F[Outbox publisher]
    F --> G[(Broker)]
    G --> H[Payment consumer]
    H --> I[Consumer inbox/ledger]
    H --> J[Payment provider]
```

**Transactional outbox** persists background task records in the same transaction as the order. The publisher reads the outbox and forwards messages to the broker. If it publishes successfully yet crashes before setting `delivered_at`, the message gets resent: outboxes normally provide **at-least-once delivery**, not exactly-once.

Consumers should:

1. Assign each event a stable `eventId`; redeliveries reuse the same `eventId`.
2. Maintain an inbox/dedup table with a unique key on `consumerName + eventId` or business operation ID per contract.
3. Persist business state and the processed marker in the **same transaction** when sharing a database.
4. When calling a payment provider, pass a stable payment reference and use the provider's idempotency capability; on timeout, query status by reference before issuing another charge.
5. Implement reconciliation aligning `orderId` ↔ `paymentIntentId` ↔ provider transaction ID, including delayed or duplicate webhooks.

**Critical trap:** marking the inbox "processed" first and then calling the provider risks **losing** the side effect on crash. Calling the provider first and then marking the inbox risks **duplicating** the side effect on crash. Because there is no atomic commit across your DB and an external system, you need downstream idempotency/reconciliation protocols or compensating business flows—never claim exactly-once merely because an inbox table exists.

If a provider supports neither idempotency keys nor querying by business reference, application-level locks alone cannot guarantee against double charges on all lost-response paths. Document that limitation in the design and reconciliation process.

## 8. Safe Retry Policies on Clients and Between Services

Retries recover transient failures, yet misconfiguration amplifies load and duplicates side effects.

### Rules Before Enabling Retries

1. Auto-retry only operations **idempotent by contract**, or `POST` requests carrying stable keys with verified server deduplication.
2. Reuse the exact same `Idempotency-Key` across every attempt of **one intent**; mint a new key for a new intent.
3. Use **exponential backoff with jitter**, bounded attempts, and an overall deadline. Never retry infinitely.
4. Respect `Retry-After` when provided per contract, especially on `429` and `503`.
5. Never auto-retry non-transient errors like `400` bad schema, `401` missing auth, `403` forbidden, or `409` key reuse with a different payload.
6. Calculate the **retry budget** across the entire call chain. If client, gateway, and each downstream service each retry 3 times, downstream traffic multiplies exponentially.
7. Cancel retries once the user aborts or the overall deadline expires; never let background retries cause side effects beyond user intent.

For example, 200 ms base delay, multiplier 2, random jitter, max 3 retries; jitter spreads client delays to avoid a "retry storm". Monitor `retry_attempts_total`, upstream failures, in-flight requests, and saturation to catch storms early.

### HTTP Status and Retry Decisions

| Outcome | Default action |
| --- | --- |
| Connection drop, read timeout | **Ambiguous outcome**; retry only if safe by contract, keeping the exact same key |
| `408 Request Timeout` | Retryable if idempotent; still check overall deadline and timeout type |
| `429 Too Many Requests` | Back off per `Retry-After` if present and budget remains |
| `502 / 503 / 504` | Potentially transient; never assume the write did not commit |
| `500` | Investigate error category; if operation is idempotency-protected, may retry per policy |
| `409 IDEMPOTENCY_KEY_REUSED` | Never retry same key with different payload; fix key handling |
| `201` or replayed committed result | Record completion of **one operation**; stop sending create requests |

Depending on the contract, `409` may also indicate an operation **still in progress**; direct clients to poll `GET /v1/operations/{id}` or wait before retrying, rather than treating all `409`s identically. Use stable application error codes alongside HTTP statuses.

## 9. Providing a Status Endpoint for Long-Running Operations

For operations taking seconds or minutes, a cleaner pattern accepts the command once and exposes asynchronous status:

```http
POST /v1/payments HTTP/1.1
Idempotency-Key: pay-req-683
Content-Type: application/json

{"orderId": "ord-101"}

HTTP/1.1 202 Accepted
Location: /v1/operations/op-683
Content-Type: application/json

{"operationId": "op-683", "status": "PENDING"}
```

The client receives `202` and polls:

```http
GET /v1/operations/op-683 HTTP/1.1

HTTP/1.1 200 OK
Content-Type: application/json

{"operationId":"op-683","status":"SUCCEEDED","paymentId":"pay-905"}
```

`202 Accepted` only means the server accepted the work—**not that the background task succeeded**. If `POST` times out, the client retries with the **same idempotency key** to get back the same `operationId`; once it holds `operationId`, it uses `GET` to check progress. Apply proper cache headers and polling intervals.

States should include `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED` (or equivalents), update timestamps, and stable error codes. Never auto-submit a new payment simply because status hasn't turned `SUCCEEDED` within a frontend timeout.

## 10. Real-World Incident Investigation Workflow

When someone reports "customer placed one order and got charged twice", investigate with evidence in order:

### Step 1: Isolate Actual Side Effects

Confirm whether **two transactions settled at the provider** or only two `PENDING`/`AUTHORIZED` entries exist. Separate duplicate UI rendering, duplicate order rows, duplicate payment intents, and duplicate captures. Hold off on issuing refunds or extra charges until state is reconciled.

### Step 2: Build an End-to-End Timeline

Collect in UTC (or normalized consistently), at minimum:

```text
time                clientOp     reqId   idemKey  stage                 result
10:00:00.000        checkout-881 r-101   K1       POST received         -
10:00:00.420        checkout-881 r-101   K1       order DB commit       ord-101
10:00:01.000        checkout-881 r-101   K1       proxy timeout         504
10:00:01.250        checkout-881 r-102   K2       POST retry            -
10:00:01.530        checkout-881 r-102   K2       order DB commit       ord-102
10:00:01.800        checkout-881 r-102   K2       HTTP response         201
```

In this example, **the client rotated keys from K1 to K2** and no strong business unique constraint existed, so `Idempotency-Key` deduplication could not recognize the retry. A trace of `r-102` alone would miss the cause; linking by `checkout-881` reveals it.

### Step 3: Inspect Constraints and Records

Illustrative PostgreSQL queries (bind verified parameters and use a read-only diagnostic role):

```sql
SELECT id, tenant_id, checkout_id, state
FROM orders
WHERE tenant_id = :tenant
  AND checkout_id = :checkout_id;

SELECT operation_id, idempotency_key,
       request_fingerprint, state, response_status,
       created_at, expires_at
FROM api_idempotency
WHERE tenant_id = :tenant
  AND idempotency_key IN (:key_1, :key_2);

SELECT id, aggregate_id, event_type,
       created_at, delivered_at
FROM outbox_events
WHERE tenant_id = :tenant
  AND aggregate_id IN (:order_id_1, :order_id_2);
```

Cross-check provider transactions and webhook events by ID; local DB queries alone cannot prove whether an external payment settled. Query only with proper authorization, keeping tokens and sensitive financial details out of logs.

### Step 4: Form Hypotheses and Verify

| Finding | Likely root cause | Verification needed |
| --- | --- | --- |
| Two requests share key and scope; two order rows | Missing unique/atomic reservation or pod-local key store | Inspect primary keys, transaction boundaries, insert paths, and concurrency tests |
| Two requests share checkout, different keys | Client regenerates key on retry; missing business uniqueness | Check SDK/interceptor and `(tenant, checkout)` unique constraint |
| One order, two outbox events | Handler inserted twice or replay hit enqueue path | Compare event IDs and insert order in transactions |
| One event, two charges | Consumer redelivery + missing provider dedup | Check event deliveries, inbox, and provider idempotency refs |
| Replay returns another tenant's order | Scope omits tenant or principal; authorization gap | Check composite keys, auth, and multi-tenant tests |
| Occurs only after 24 hours | TTL shorter than retry window or cleanup ignores business rules | Compare `expires_at` with job retry schedules and retention |
| Occurs only during Redis failover | Dedup cache lost or DB constraint missing | Audit cache failover, DB uniqueness, and recovery |
| API returns `200` while double-charging | Handler always returns "success" despite repeated side effects | Audit payment ledger and outbound provider calls |

### Step 5: Mitigate Impact and Recover

During an active incident, you may temporarily throttle or disable retries **on unprotected flows**, lower concurrency, cap enqueueing, and alert on duplicates. Weigh mitigations against SLAs: blocking all new requests can halt the business.

For already-duplicated records, reconcile orders and payments first; issue refunds, cancellations, or stock restorations using idempotent business workflows with audit trails—never run ad-hoc production delete scripts. Deploy the root-cause fix and run regression tests afterward.

## 11. Logging, Tracing, and Metrics for Early Detection

Emit consistent structured logs:

```json
{
  "event": "idempotency_decision",
  "service": "order-api",
  "operation": "createOrder:v1",
  "tenantRef": "tenant-hash-abc",
  "clientOperationId": "checkout-881",
  "requestId": "req-102",
  "traceId": "trace-xyz",
  "idempotencyKeyHash": "sha256-prefix-...",
  "fingerprintMatch": true,
  "decision": "REPLAY_COMPLETED",
  "orderId": "ord-101",
  "durationMs": 28
}
```

Hash or pseudonymize sensitive identifiers in logs per security policy. Never log `Authorization`, card details, cookies, full request bodies, or full idempotency keys if they risk leaking secrets.

Useful metrics:

- `http_requests_total{operation,status}` and `http_retry_attempts_total{client,operation,reason}`.
- `idempotency_decisions_total{operation,decision}` with values like `NEW`, `REPLAY`, `CONFLICT`, `IN_PROGRESS`.
- `idempotency_lock_wait_seconds`, deadline exceedances, and unique constraint conflicts.
- `outbox_delivery_attempts_total`, `consumer_duplicate_events_total`, and processing lag.
- `business_duplicate_prevented_total` and order/payment mismatches in reconciliation.

Never put raw idempotency keys, trace IDs, or order IDs in **metric labels** due to unbounded cardinality. Keep those IDs in access-controlled logs/traces with proper retention. Base alerts on abnormal duplicate rates, side effects per intent, unknown provider errors, and outbox lag.

## 12. Regression Testing: Breaking Exact Timing Boundaries

Tests that send identical requests sequentially checking for `201` miss race and crash bugs. A thorough suite covers:

| Scenario | Controlled fault injection | Expected outcome |
| --- | --- | --- |
| Retry after commit with lost response | Drop response after DB commit | Same key replays old result; only one order |
| Concurrent retries | Fire 10–50 concurrent requests with same scope/key/payload across threads/pods | One order, one outbox event, all responses honor contract |
| Same key, different payload | Send altered cart in same scope | `409`, zero new side effects |
| Same key across two tenants | Send via two tokens from different tenants | Scoped independently, no cross-tenant replay leaks |
| Two keys, same `checkoutId` | Simulate frontend minting a new key on retry | Business uniqueness prevents second order |
| Retry past TTL | Use fake clock or backdated timestamps | Follows retention policy; alerts if domain forbids recreation |
| Crash pre-commit | Kill process before transaction commits | No partial records; retry can complete cleanly |
| Crash post-commit, pre-HTTP ack | Kill process right after commit | Replay returns committed result |
| Publisher sends then loses ack | Publish succeeds, `delivered_at` not updated | Message may redeliver; consumer avoids duplicate side effect |
| Provider timeout after capture | Mock provider charges then drops connection | Retry/reconciliation avoids second charge |
| Gateway strips `Idempotency-Key` | Route through real proxy config | Server rejects missing key or proxy preserves header |
| Retry storm | Multiple clients get `503` simultaneously | Jitter, budget, and load caps hold |
| Caller permissions revoked | Create order while authorized, revoke rights, replay | Never leaks response after revocation |

### Sample Contract Test with Spring MockMvc

A test focused on key semantics with clean DB state per test:

```java
@SpringBootTest
@AutoConfigureMockMvc
class CreateOrderIdempotencyIT {
    @Autowired MockMvc mvc;
    @Autowired OrderRepository orders;

    @Test
    void sameKeyDoesNotCreateSecondOrder() throws Exception {
        String payload = """
            {
              "checkoutId": "checkout-test-501",
              "items": [{"sku": "BOOK-42", "quantity": 1}]
            }
            """;

        MvcResult first = mvc.perform(post("/v1/orders")
                .header("Idempotency-Key", "test-key-501")
                .contentType(MediaType.APPLICATION_JSON)
                .content(payload))
            .andExpect(status().isCreated())
            .andReturn();

        MvcResult replay = mvc.perform(post("/v1/orders")
                .header("Idempotency-Key", "test-key-501")
                .contentType(MediaType.APPLICATION_JSON)
                .content(payload))
            .andExpect(status().isCreated())
            .andReturn();

        assertEquals(
            first.getResponse().getHeader("Location"),
            replay.getResponse().getHeader("Location")
        );
        assertEquals(
            1L,
            orders.countByTenantAndCheckoutId(
                "test-tenant", "checkout-test-501"
            )
        );
    }
}
```

This assumes test security context binds tenant `test-tenant` and JUnit/Spring imports are present. It exercises **sequential retries**; add real concurrency tests, ideally against a production-compatible DB engine (such as Testcontainers PostgreSQL), to verify unique constraints, locks, and transaction isolation. MockMvc does not simulate network/proxy timeouts; use real HTTP integration tests to inject response-loss faults.

When injecting faults, assert **business outcomes** after stabilization: order count, charge count, outbox/inbox rows, and client state. Asserting identical HTTP statuses while ignoring side-effect counts is insufficient.

## 13. Short On-Call Runbook

1. Confirm actual side-effect counts in the database and downstream systems; for payments, reconcile provider state.
2. Group HTTP attempts by `clientOperationId`/`checkoutId` and check whether `Idempotency-Key` remained constant.
3. Identify whether retries originated from client, gateway, service calls, or message queues; align timeout timestamps against commits.
4. Inspect unique constraints, transaction boundaries, TTLs, fingerprints, and tenant/principal/operation scopes.
5. For external side effects, inspect outbox, inbox, provider idempotency, and webhook deliveries.
6. Mitigate with retry budgets, rate limits, or temporary circuit/throttling; execute compensations after reconciliation.
7. Reproduce via fault injection, add regression tests, and update REST/OpenAPI contracts and client docs.

### Questions to Answer Before Closing the Incident

- Were these **two valid user intents**, or one intent executed twice?
- Did every attempt share the same idempotency key, fingerprint, and scope?
- Did the server commit before or after the first timeout?
- Is there an enforced unique constraint at the **authoritative storage layer**?
- Did any side effect execute outside the order/ledger transaction?
- When response loss recurs, does the system prevent duplicating side effects?
- Can clients query operation status without creating a new operation?

## 14. Practice Exercise: Reproducing and Fixing the Bug

**Scenario:** A Spring app handles `POST /v1/orders`, creates an order, and publishes `OrderCreated`. The frontend times out after 800 ms; under heavy load, some checkouts produce two orders.

**Requirements:**

1. Write a client sending two identical requests within 100 ms while simulating a lost first response. Record request IDs, keys, checkout IDs, and order IDs.
2. Inspect initial state: how many order/outbox rows exist, and which unique constraints protect them? Draw the commit vs. retry timeline.
3. Add a stable `Idempotency-Key`, fingerprint, and unique key on `(tenant, operation, key)`. Put order, result, and outbox writes into one transaction.
4. Add unique `(tenant, checkoutId)` to guard against accidental key regeneration; define and document the response for an existing checkout.
5. Test at least three faults: **post-commit** timeout, **concurrent** duplicate requests, and publisher **sending event successfully yet losing ack**.
6. Extend tests to the payment consumer: duplicate event delivery using provider idempotency/references and reconciliation instead of guessing from timeouts.
7. Update OpenAPI with headers, `409` conflicts, retry policy, retention window, and operation-status polling endpoint.

**Pass criteria:** each valid checkout produces exactly one order, same-key retries replay, mismatched payloads fail, zero cross-tenant leakage, duplicate messages never double-charge, and operators can verify root cause via logs/traces/ledger.

## 15. Self-Check Questions

1. Why can a client receiving `504 Gateway Timeout` not conclude the server rolled back?
2. Under what race condition does "`if (!redis.exists(key)) { createOrder(); redis.set(key); }`" fail?
3. Why can scoping `Idempotency-Key` without tenant and operation leak data?
4. Should two requests with identical carts yet different checkout IDs be deduplicated? Why or why not?
5. Why does a transaction containing both order and outbox still not guarantee external email/charges run only once?
6. If a payment provider callback arrives twice, which identifier should be used for deduplication and where should state be stored?
7. When a key's TTL expires and a client retries anyway, what additional safeguards prevent duplicate business actions?
8. Which test distinguishes "controller returned one order" from "card was charged twice"?

**Remember:** timeouts create **uncertainty about the outcome**, retries amplify that uncertainty, and deduplication works only when **scope, retention window, transaction boundaries, and side-effect boundaries** all align. Combine intent-based idempotency keys, fingerprints, unique constraints, outbox/inbox, downstream guarantees, and reconciliation so your REST API stays safe when responses drop or requests arrive multiple times.
