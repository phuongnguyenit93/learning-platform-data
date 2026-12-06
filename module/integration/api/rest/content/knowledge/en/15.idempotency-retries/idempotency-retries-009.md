# Persisting Outcomes, In-Progress State, and Key Retention

> **Module:** INTEGRATION_API_REST — designing REST APIs around resources, URIs, HTTP methods, and status codes; practicing idempotency, retries, OpenAPI, authentication, authorization, error handling, and testing with Java/Spring.  
> **Chapter:** Idempotency and Retries.  
> **Focus:** Designing an **idempotency key** store to durably persist outcomes, distinguish completed requests from in-progress ones, and manage **leases** alongside **key retention** without duplicating business effects.

## 1. The Problem: Server Created the Order, Client Never Received the Response

A client creates an order with `POST`:

```http
POST /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Idempotency-Key: 018fd6e7-4cd8-7a10-a2de-912d8221e4ae
Content-Type: application/json

{"customerId":"cus-17","items":[{"sku":"KB-01","quantity":1}]}
```

The server saves order `ord-501`, yet the connection drops before the client receives `201 Created`. The client cannot tell whether:

- The request never reached the server;
- The server is currently processing it;
- The order was created successfully and the response was lost;
- The transaction failed before commit;
- An external system received a command whose outcome is not yet confirmed.

If the client resends `POST` as a fresh request, the system may create **two orders** for one purchase intent. Conversely, if the server records only "seen this key" without **persisting the outcome**, the client still has no idea which order was created.

**The goal of an idempotency key is to recognize a retried business intent**, return its determined outcome, or report clearly that it is still in progress—within the API's documented scope and retention window.

After this lesson, you will be able to:

1. Design idempotency keys bound to tenant, operation, and request fingerprint.
2. Distinguish `IN_PROGRESS`, `COMPLETED`, terminal failures, and undetermined outcomes.
3. Durably persist status/body/headers needed to **replay responses** without re-executing business logic.
4. Prevent concurrent requests sharing a key from running together via unique constraints, transactions, and fenced leases.
5. Distinguish **lease duration** from **outcome record retention**; handle crashes and expired keys.
6. Design Java/Spring APIs, SQL, OpenAPI, and test races, retries, and crash recovery.

## 2. What an Idempotency Key Solves—and What It Does Not

`POST` is not idempotent by default like `PUT` under HTTP semantics. On an endpoint creating resources with server-assigned IDs, clients can send the same `Idempotency-Key` header for **retries of the same intent**.

The following is **an explicit API policy**, not an assertion that every REST API understands that header automatically:

```http
Idempotency-Key: 018fd6e7-4cd8-7a10-a2de-912d8221e4ae
```

- **First call:** server creates the order, saves the outcome, and returns `201`.
- **Retry with same key, content, and scope after completion:** returns the **stored outcome** without creating a second order.
- **Retry while the first is still running:** returns an **in-progress** response per contract without launching a parallel execution.
- **Same key, different payload:** returns a **key-conflict error** rather than treating it as a new intent.
- **After retention expires:** the key may no longer be recognized; the API **must not promise indefinite deduplication** without another business mechanism.

An idempotency key **is not a security token**, does not replace authentication/authorization, does not prove a client is permitted to access an order, and does not guarantee "exactly-once execution" across databases, queues, and external providers.

### 2.1. The Retry Sequence to Support

```mermaid
sequenceDiagram
    participant C as Client
    participant A as REST API
    participant D as Database
    C->>A: POST /orders + Idempotency-Key K
    A->>D: Reserve K (IN_PROGRESS)
    A->>D: Create order + store response (atomic)
    D-->>A: Commit: ord-501, COMPLETED
    A--xC: 201 Created lost on network
    Note over C: Timeout; unsure if committed
    C->>A: POST /orders + same K, same payload
    A->>D: Lookup K + verify fingerprint
    D-->>A: COMPLETED + stored response
    A-->>C: Replay 201 Created, ord-501
```

Keeping **business commit and outcome persistence inside the same atomic boundary** is critical. If the order was saved without the outcome record, retries need a reconciliation mechanism or unique business key so they do not create a duplicate order.

## 3. Defining Key Scope and Fingerprints

A key like `abc-123` should never be global across all users and endpoints. Define a server-trusted scope:

```text
identity = (authenticatedTenantId, operationId, idempotencyKey)
fingerprint = SHA-256(canonicalBusinessRequest)
```

For example, `operationId = "POST:/api/orders:v1"`. Never rely on an arbitrary caller-supplied path string as the sole scope; derive route/operation on the server after routing and authentication.

| Component | How Determined | Purpose |
|---|---|---|
| Tenant/account | From verified principal | Isolates requests across tenants |
| Operation | Fixed server-defined ID | Prevents colliding order-creation keys with refunds |
| Idempotency key | Client-provided, high entropy, bounded length | Separates distinct intents within the same scope |
| Request fingerprint | Hash of canonicalized request per contract | Detects reusing a key for different content |
| User/permission scope if needed | Per API threat model | Prevents another user in the same tenant from reading unauthorized records |

**Fingerprints are not authorization.** On replay, the server still checks whether the current caller has permission to use/view the outcome. If permissions were revoked, never return order details merely because the key matched.

### 3.1. Canonical Requests Must Be Deterministic

These two JSON payloads can carry identical meaning:

```json
{"customerId":"cus-17","items":[{"sku":"KB-01","quantity":1}]}
```

```json
{"items":[{"quantity":1,"sku":"KB-01"}],"customerId":"cus-17"}
```

Hashing raw bytes yields different digests for the same intent. APIs must **publish criteria for "same request"** and canonicalize consistently: valid schema/DTO, field names, defaults, numeric representation, currency units, whether lists are ordered, API version, and outcome-affecting headers.

You may choose raw-byte matching if the contract explicitly says "payload must be byte-identical" and clients resend exact bytes—never silently treat that as semantic equivalence. Exclude Bearer tokens and unrelated headers from fingerprints. When canonicalization evolves across versions, preserve compatibility for active keys or version the fingerprint.

### 3.2. Rule for Same Key with Different Content

First call:

```http
POST /api/orders HTTP/1.1
Idempotency-Key: K-123
Content-Type: application/json

{"customerId":"cus-17","items":[{"sku":"KB-01","quantity":1}]}
```

Next call, same scope and key, changing quantity to 2:

```http
POST /api/orders HTTP/1.1
Idempotency-Key: K-123
Content-Type: application/json

{"customerId":"cus-17","items":[{"sku":"KB-01","quantity":2}]}
```

The server must **reject**, e.g., `409 Conflict` with Problem Details `type=idempotency-key-reused`. Neither create a second order nor return the old outcome as if quantity 2 had been accepted.

## 4. A Minimal Yet Production-Capable State Model

An idempotency record can transition through these states:

```mermaid
stateDiagram-v2
    [*] --> IN_PROGRESS: Reserve key
    IN_PROGRESS --> COMPLETED: Commit effect + stored response
    IN_PROGRESS --> FAILED_FINAL: Confirmed terminal failure
    IN_PROGRESS --> RECONCILE_REQUIRED: Suspected external side effect
    IN_PROGRESS --> IN_PROGRESS: Lease renewal / fenced owner takeover
    RECONCILE_REQUIRED --> COMPLETED: Verified effect succeeded
    RECONCILE_REQUIRED --> FAILED_FINAL: Verified no final effect occurred
    COMPLETED --> [*]: Retention expired and cleaned up
    FAILED_FINAL --> [*]: Retention expired and cleaned up
```

| State | Meaning | When Client Resends Same Key/Payload |
|---|---|---|
| `IN_PROGRESS` | A worker is executing or holds an active lease | Do not run in parallel; return "in progress" per contract |
| `COMPLETED` | Business effect reached a durable final outcome | Replay stored status/body/headers |
| `FAILED_FINAL` | Failure **confirmed, no ongoing effect to continue** | Replay chosen terminal error |
| `RECONCILE_REQUIRED` | Uncertain whether external side effect executed | Never re-execute blindly; reconcile or return waiting status |

Do not persist every transient error into `FAILED_FINAL`. A pre-commit database connection error differs from a final business rejection. For an ambiguous `500`, never simply "delete the key and allow retries" if an external system might have executed the command.

### 4.1. Deciding Which Errors to Persist

| Initial Outcome | Store for Replay? | Rationale |
|---|---|---|
| `201 Created` after order commit | **Yes**, mandatory if promising replay | Prevents creating a second order after timeout |
| `200/204` of completed operation | **Yes**, store exact published outcome | Client observes consistent final state |
| `409` from definitively checked business state | May store as `FAILED_FINAL` per contract | Deterministic failure at processing time |
| `400` malformed JSON before recognizing valid intent | May reject **before reserving** | Avoids consuming keys on invalid syntax |
| `401/403` | Usually handled **before** lookup/replay | Never replay data to unauthorized callers |
| `500/503` pre-commit, guaranteed zero side effects | Safe to allow retry after cleanup/recovery per policy | No final business outcome exists yet |
| Timeout to payment provider, charge uncertain | Mark for reconciliation | Never risk double-charging for lack of a response |

What matters is defining **the point where an intent begins executing** and **where final outcomes commit**. Error-storage policy must stay deterministic per API rather than depending ad hoc on exception messages.

## 5. What Outcome Data to Store for Replay?

Do not store only `key → orderId` if your contract promises **replaying the original response**. Persist at least:

- **HTTP status** such as `201` or a chosen terminal `4xx`.
- **Response body** (or a durable reference able to reconstruct it per contract).
- **Selected response headers** that must stay consistent, such as `Location` of the created resource and media type.
- **Fingerprint**, tenant, operation, state, and created/completed/expiry timestamps.
- **Business reference** such as `orderId` for reconciliation and operations.

First call example:

```http
HTTP/1.1 201 Created
Location: /api/orders/ord-501
Content-Type: application/json

{"id":"ord-501","status":"PENDING_PAYMENT"}
```

A retry within the retention window can receive **the exact same `201`, `Location`, and body**, since this is a **replay of the prior creation result**, not a second creation. APIs may optionally add a replay header (e.g., `Idempotency-Replayed: true`), treating it as an API-specific extension.

### 5.1. Never Blindly Store All Headers

Never store/replay:

- `Set-Cookie`, `Authorization`, or headers containing sensitive session data.
- Hop-by-hop headers like `Connection` or `Transfer-Encoding`.
- Stale `Date` headers if the HTTP stack should emit current time.
- Principal-dependent headers without verifying current permissions.

Keep an **allowlist** of response metadata to replay; let the framework generate fresh dynamic protocol headers. If bodies contain PII, apply retention policies, encryption at rest, access controls, and data-deletion rules.

### 5.2. Store Bytes or Reconstruct from `orderId`?

Two viable approaches:

1. **Response snapshot**: store status, JSON body, and allowlisted headers. Replays are more faithful, yet consume more storage and risk retaining stale schemas or sensitive data.
2. **Business reference**: store `orderId` and reconstruct the response. Saves space, yet if the order's state or API schema changed, the retry response may **differ from the initial call**.

If the contract promises "returning the original response", use snapshots or versioned representations rather than assuming current GET output matches the creation POST. Returning "the current resource reference" is also valid if documented explicitly as **a different contract**.

## 6. Two Time Intervals That Must Never Be Conflated

**Leases** and **retention TTLs** both measure time, yet serve completely different purposes.

| Property | Processing Lease | Idempotency Record Retention TTL |
|---|---|---|
| Purpose | Indicates which worker currently owns execution | How long to remember an intent/outcome |
| Illustrative example | 30 seconds, renewed if needed | 48 hours from completion |
| Expiration means | Worker may have died/stalled; inspect and potentially take over | Terminal record may be purged per policy |
| Delete immediately on expiry? | **No**; requires fencing/recovery | Purge only eligible terminal records after deadline |
| Consequence of misuse | Two workers execute concurrently | Retries past TTL may duplicate business effects |

### 6.1. Lease Expiry Does Not Prove the Old Worker Stopped

Worker A holds a lease until 10:00:30. It hits a 40-second GC pause and then resumes. Worker B sees the expired lease and claims execution.

Without **fencing**, both A and B can write concurrently. A lease is only a **temporary ownership convention**, not a kill switch stopping the old worker.

Solution: every reserve/reclaim assigns a **monotonically increasing attempt token** or **fencing version**. Before committing business changes, a worker must verify it is still the current owner inside a transaction/compare-and-swap. Stale workers cannot commit merely because they once held a lease.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant DB as DB/idempotency store
    participant B as Worker B
    A->>DB: Reserve K, attempt=17, lease=30s
    Note over A: Paused > 30s
    B->>DB: Reclaim K after check, attempt=18
    DB-->>B: B is current owner
    A->>DB: Commit with attempt=17
    DB-->>A: Fencing reject; effect not committed
    B->>DB: Commit with attempt=18
    DB-->>B: Commit effect + response
```

Fencing must be **enforced where the effect is written**. Checking a token in application code and then calling an external API that lacks fencing/idempotency can still duplicate side effects.

### 6.2. How Retention TTL Expiration Differs

Suppose completed outcomes are retained for 48 hours. Within that window, clients resending the same key and payload receive the stored outcome. After 48 hours, the record may be purged, so the same key can be treated as a new intent **unless another safeguard exists**.

For high-stakes effects like payments, enforce business uniqueness or retain business references longer than the idempotency cache to prevent late double charges/orders outside the retry window.

**Never delete `IN_PROGRESS` records merely because `lease_until` passed.** If side-effect state is unknown, deleting the record opens the door to duplicates.

### 6.3. Choosing Retention From Business Requirements

Account for:

- Real retry/backoff windows across web, mobile, and SDKs.
- Offline clients syncing hours later.
- Proxy, queue, webhook, or delayed-retry latencies.
- Maximum processing duration and outage recovery times.
- Privacy regulations, storage cost, and personal-data erasure.
- Business impact of re-execution post-retention.

An API might publish **keys retained for at least 48 hours after completion**. That is illustrative; REST APIs have no single mandatory TTL. Never extend TTL infinitely on every replay if that prevents records from ever cleaning up.

## 7. Schema Design and Database Constraints

For orders stored in PostgreSQL, an illustrative schema:

```sql
CREATE TABLE idempotency_records (
    id              BIGSERIAL PRIMARY KEY,
    tenant_id       UUID NOT NULL,
    operation_id    VARCHAR(80) NOT NULL,
    idem_key        VARCHAR(128) NOT NULL,
    request_hash    CHAR(64) NOT NULL,
    state           VARCHAR(24) NOT NULL
                    CHECK (state IN ('IN_PROGRESS',
                                    'COMPLETED',
                                    'FAILED_FINAL',
                                    'RECONCILE_REQUIRED')),
    attempt_version BIGINT NOT NULL DEFAULT 1,
    lease_until     TIMESTAMPTZ,
    status_code     INTEGER,
    response_body   JSONB,
    response_location TEXT,
    business_ref    TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at    TIMESTAMPTZ,
    expires_at      TIMESTAMPTZ,
    UNIQUE (tenant_id, operation_id, idem_key)
);

CREATE INDEX idx_idempotency_expiry
    ON idempotency_records (expires_at)
    WHERE state IN ('COMPLETED', 'FAILED_FINAL');

-- Links effect to idempotency record during retention.
-- Avoid a blocking FK that prevents purging expired records:
ALTER TABLE orders
    ADD COLUMN idempotency_record_id BIGINT UNIQUE;

-- To deduplicate beyond retention, retain an independent stable
-- business reference unaffected by idempotency record cleanup:
ALTER TABLE orders
    ADD COLUMN client_order_ref VARCHAR(128);
CREATE UNIQUE INDEX idx_orders_tenant_client_order_ref
    ON orders (tenant_id, client_order_ref)
    WHERE client_order_ref IS NOT NULL;
```

This schema is a **design template**, not an immediately deployable migration. An existing `orders` table with `tenant_id` is assumed. `idempotency_record_id` prevents creating multiple orders from one record while it exists; it **does not** substitute for a business key once the record is purged. To deduplicate past retention, the creation contract needs a stable `clientOrderRef` (or equivalent business ID), stored in `client_order_ref` under its own unique constraint. Without such an ID, the API cannot promise duplicate prevention after forgetting the key. Choose FK/cleanup strategies, indexes, and retention rules tailored to your real data.

### 7.1. Why Database Unique Constraints Are Mandatory

Never do only:

```text
if cache.get(key) == null:
    cache.put(key, IN_PROGRESS)
    createOrder()
```

Two nodes can both see the key absent and both create an order. You need an **atomic create-if-absent** operation at the authoritative store, such as a DB unique constraint + transaction.

In PostgreSQL:

```sql
INSERT INTO idempotency_records (
    tenant_id, operation_id, idem_key, request_hash,
    state, attempt_version, lease_until
)
VALUES (
    :tenantId, 'create-order-v1', :key, :requestHash,
    'IN_PROGRESS', 1, now() + INTERVAL '30 seconds'
)
ON CONFLICT (tenant_id, operation_id, idem_key)
DO NOTHING
RETURNING id;
```

If nothing is inserted because the key exists, read the existing record and branch on **fingerprint/state**. Concurrent requests sharing a key are serialized by the database's unique constraint so both cannot reserve simultaneously. Never rely on JVM `synchronized`, since systems run multiple instances.

### 7.2. `IN_PROGRESS` Must Commit Separately When Observable

If you insert `IN_PROGRESS`, create the order, and switch to `COMPLETED` inside **one single uncommitted transaction**, competing requests never see an in-progress row; they block on the unique lock and then see only the committed final result.

That is acceptable for very short transactions, yet **cannot support promising clients they will observe `IN_PROGRESS`**. When you need to return "in progress" and manage leases, a two-step pattern is:

1. **Transaction A:** reserve key, persist `IN_PROGRESS`, and commit quickly.
2. **Processing:** run business logic/preparation, managing leases and external calls.
3. **Transaction B:** verify owner/fencing, write business effect **and** terminal idempotency outcome **in the same transaction**, then commit.

If Transaction B rolls back, you must never leave a committed order while the record stays `IN_PROGRESS`. Side effects outside the same database require separate outbox/reconciliation designs.

### 7.3. Fenced Conditional Commit

SQL pseudocode for Transaction B:

```sql
BEGIN;

SELECT state, attempt_version, lease_until, request_hash
FROM idempotency_records
WHERE id = :recordId
FOR UPDATE;

-- Application verifies:
-- state = IN_PROGRESS
-- attempt_version = :ownedAttempt
-- lease_until is still valid
-- request_hash matches, authorization/context remain valid
-- If any fail: ROLLBACK, create no order.

INSERT INTO orders (tenant_id, idempotency_record_id, ...)
VALUES (:tenantId, :recordId, ...)
RETURNING id;

INSERT INTO outbox_events (aggregate_id, event_type, payload)
VALUES (:newOrderId, 'OrderCreated', :eventPayload);

UPDATE idempotency_records
SET state = 'COMPLETED',
    status_code = 201,
    response_body = :responseJson,
    response_location = :location,
    business_ref = :newOrderId,
    completed_at = now(),
    expires_at = now() + INTERVAL '48 hours'
WHERE id = :recordId
  AND state = 'IN_PROGRESS'
  AND attempt_version = :ownedAttempt;

-- Mandatory check that exactly 1 row updated;
-- otherwise ROLLBACK everything.
COMMIT;
```

In production code, all steps run within one DB transaction. Check lease expiry and fencing **while holding the row lock**, and never ignore the `UPDATE` affected-row count. If a lease expires during an overly long transaction, enforce explicit rules: reject expired commits, safely renew leases ahead of long work, or hold locks appropriately without permitting unauthorized takeovers. Never make long network calls inside a transaction holding row locks.

### 7.4. Is Redis `SET NX EX` Enough?

`SET key IN_PROGRESS NX EX 30` can help throttle contention, yet **a short-TTL Redis lock alone neither persists outcomes durably nor prevents duplicate side effects**:

- TTL can expire while a worker is still running.
- Redis restarts/failovers can drop keys depending on durability settings.
- There is no atomic transaction spanning Redis locks and order DB writes.
- A fresh request can claim the expired key even though the prior effect already ran.

Redis works well as an auxiliary cache/lock, yet systems still need a **durable source of truth**, business uniqueness, and recovery paths. For moderate workloads, relational databases with unique constraints and transactions are far easier to prove correct.

## 8. How Should the API Respond While the Same Key Is In Progress?

A duplicate request with matching key/payload arrives while the record is `IN_PROGRESS`, the lease is active, and the owner is working. Several valid contracts exist:

| Handling | When Suitable | Caveats |
|---|---|---|
| `409 Conflict` + Problem Details | Synchronous API asking client to retry shortly | Never execute twice; optionally include `Retry-After` if a sensible estimate exists |
| Bounded wait then replay outcome | Very short tasks within latency budget | Must enforce strict wait timeouts; avoid exhausting connection pools |
| `202 Accepted` + status URI | API **intentionally designed asynchronously** | Exposes job/operation tracking resource; never return 202 as "busy" without a contract |
| `503` on infrastructure overload | Genuine resource exhaustion | Distinct from in-progress key conflict; do not conflate |

Illustrative synchronous conflict response:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Retry-After: 2
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/idempotency-in-progress",
  "title": "Request in progress",
  "status": 409,
  "detail": "A request with this key is currently running. Please retry shortly."
}
```

`Retry-After: 2` is a two-second hint, **not** a guarantee the request finishes in two seconds. Clients need bounded retries, backoff/jitter, and overall deadlines. Never return a fake `201` pre-commit or let a second worker create a parallel order.

### 8.1. Same Key, Different Fingerprint

Return a distinct error, e.g.:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/idempotency-key-reused",
  "title": "Key reused for different content",
  "status": 409,
  "detail": "Use a new key for a new business request."
}
```

Clients **must not** edit the payload and keep retrying with the same key. For a changed intent, mint a new key. If the original request already created an order, altering the payload with a new key initiates a genuinely new transaction; the UI should ask the user to confirm rather than silently duplicating orders.

## 9. Crash Recovery, Uncertain Outcomes, and External Systems

### 9.1. Crash Points Requiring Explicit Solutions

| Crash Point | Observable State | Correct Handling |
|---|---|---|
| Before reserve commits | No record | Retry can reserve fresh |
| After reserve, before business transaction | `IN_PROGRESS` | Lease/recovery verifies no effect exists, then takes over |
| Inside order + response commit transaction | Atomically rolled back or committed | Retry sees either absent effect or `COMPLETED` |
| After commit, before sending HTTP response | `COMPLETED` and order exists | Replay durably stored response |
| After external provider accepted command, before saving result | Likely `RECONCILE_REQUIRED` | Query provider by operation ID; never blindly re-call |

Within **a single transactional database**, order updates, outbox rows, and terminal idempotency states commit together. With external payment gateways or services, no shared transaction exists; rely on **provider idempotency keys, status lookups, webhooks/reconciliation**, and explicit unknown-outcome handling.

### 9.2. Never Blindly Reclaim Merely Because a Lease Expired

When a lease expires:

1. Lock the record and inspect `state`, `attempt_version`, and `lease_until`.
2. Check whether the business reference or side effect already committed.
3. If the outcome can be verified, transition to terminal state and store the replayable response.
4. If no effect ran and retrying is safe, increment the fencing version and grant a new lease.
5. If external state remains uncertain, move to `RECONCILE_REQUIRED` without duplicating execution.

A scheduled recovery worker can sweep expired records. Recovery itself must be idempotent, exposing metrics and alerts for stalled records—never delete expired records and let clients recreate operations.

### 9.3. Payments Demand Deeper Defense Than Order Creation

Suppose a charge command carries `Idempotency-Key: K`. A worker sends the request to the payment provider and loses connectivity. Without provider-side idempotency or lookup capabilities, the server **cannot know** whether the charge executed. Never infer "not saved in DB = unpaid".

Sound designs:

- Generate a durable **merchant operation ID** per payment intent.
- Reuse the same provider idempotency key on retries where supported by the provider.
- Persist `PENDING/UNKNOWN` states, ingest webhooks, and run reconciliation.
- Enforce unique constraints preventing duplicate payment intents for the same obligation.
- Never mark completed merely because a network call timed out.
- Halt auto-retries and escalate to manual review when no safe verification path remains.

No global "exactly once" comes from an HTTP header alone. Real guarantees provide **at-most-one business effect within defined constraints and windows**, paired with recovery when outcomes are unclear.

## 10. Java/Spring: Separating Reservation and Commit Into Two Transactions

The snippets below are **implementation design blueprints**, not a standalone compilable app. Repositories, fingerprint services, principals, and error handlers must be implemented for your stack.

### 10.1. Controller and Header

```java
import jakarta.validation.Valid;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.net.URI;

@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final OrderCreationService creation;

    public OrderController(OrderCreationService creation) {
        this.creation = creation;
    }

    @PostMapping
    public ResponseEntity<OrderCreated> create(
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateOrderRequest request) {

        // Tenant and permissions are resolved from SecurityContext inside service.
        StoredResult result = creation.create(key, request);

        // result holds committed response snapshot (including on replay).
        return ResponseEntity.status(result.statusCode())
                .location(URI.create(result.location()))
                .header(HttpHeaders.CACHE_CONTROL, "no-store")
                .body(result.body());
    }
}
```

This contract covers **success responses carrying `Location`**. Errors and in-progress responses are mapped via exception handlers into Problem Details. Never run the `Location` builder branch on error paths lacking a resource URI.

### 10.2. Orchestrator Never Spans a Transaction Over Network Calls

```java
public final class OrderCreationService {
    private final ReservationService reservations;
    private final OrderCommitService orderCommit;
    private final RequestFingerprint fingerprints;

    public StoredResult create(String key, CreateOrderRequest request) {
        String tenant = CurrentPrincipal.requiredTenant();
        validateKey(key);
        validateRequest(request);

        String hash = fingerprints.forOrderCreate(request);
        AcquireResult acquired = reservations.acquire(
                tenant, "create-order-v1", key, hash);

        return switch (acquired.kind()) {
            case REPLAY -> acquired.storedResult();
            case REPLAY_FINAL_ERROR ->
                    throw new StoredFinalProblemException(
                            acquired.storedProblem());
            case IN_PROGRESS -> throw new RequestInProgressException();
            case KEY_REUSED -> throw new KeyReusedException();
            case RECONCILE -> throw new OutcomeUnknownException();
            case OWNED -> orderCommit.createAndFinalize(
                    acquired.recordId(),
                    acquired.attemptVersion(),
                    tenant,
                    request);
        };
    }
}
```

Types here are project-defined. `ReservationService.acquire` must execute in a **separate transaction that commits the reservation before returning `OWNED`**. `OrderCommitService.createAndFinalize` lives in a separate Spring bean annotated with `@Transactional` to atomically persist order/outbox and terminal state. Separating beans avoids the classic self-invocation pitfall where calling an internal `@Transactional` method bypasses Spring AOP proxies.

### 10.3. Transaction B: One Atomic Boundary for Business State and Replay Record

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCommitService {
    private final IdempotencyRepository idempotency;
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public OrderCommitService(IdempotencyRepository idempotency,
                              OrderRepository orders,
                              OutboxRepository outbox) {
        this.idempotency = idempotency;
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public StoredResult createAndFinalize(
            long recordId,
            long expectedAttempt,
            String tenant,
            CreateOrderRequest request) {

        IdempotencyRecord record =
                idempotency.lockForUpdate(recordId);

        if (!record.isOwnedBy(tenant, expectedAttempt)
                || record.leaseExpired()) {
            throw new LostProcessingLeaseException();
        }

        Order order = orders.insertForIntent(
                tenant, recordId, request); // UNIQUE(recordId)
        outbox.insertOrderCreated(order);    // Same DB transaction

        StoredResult response = StoredResult.created(
                "/api/orders/" + order.id(),
                new OrderCreated(order.id(), "PENDING_PAYMENT"));

        idempotency.markCompleted(recordId, expectedAttempt,
                response, order.id());

        return response; // Transaction commits before HTTP completes.
    }
}
```

This is a **transactional pattern**, not a complete runnable implementation. `lockForUpdate` must genuinely issue `SELECT ... FOR UPDATE`; `markCompleted` must verify owner/fencing and affected-row count. `orders.insertForIntent` needs a unique constraint preventing duplicates during recovery. Never execute direct network side effects inside this transaction; publish outbox events post-commit to idempotent consumers.

**Common pitfall:** if `markCompleted` fails and the service swallows the exception and commits the order anyway, the system ends up with a committed business effect and no replay record. Always let the entire transaction roll back.

### 10.4. Reserving Under Concurrent Requests

`ReservationService.acquire` can execute:

```text
transaction A:
    INSERT reservation ON CONFLICT DO NOTHING
    SELECT record FOR UPDATE

    if request_hash mismatches -> KEY_REUSED
    if COMPLETED -> REPLAY
    if FAILED_FINAL -> REPLAY_FINAL_ERROR
    if RECONCILE_REQUIRED -> RECONCILE
    if IN_PROGRESS and lease still active:
        if inserted by current request -> OWNED
        else -> IN_PROGRESS
    if IN_PROGRESS and lease expired:
        check business effect / unknown outcome
        if safe to reclaim:
            attempt_version += 1, lease_until = now + leaseDuration
            -> OWNED
        if undetermined:
            -> RECONCILE
commit transaction A
```

Distinguishing **"just inserted by this call"** from **"already existed"** is crucial: the initial caller owns execution, while duplicate requests must never claim ownership merely by observing `IN_PROGRESS`.

In production, handle collisions and lock waits when two transactions reserve concurrently, define lock timeouts, recovery precedence, and current access authorization. Never return outcomes across tenants when scope/hash fails validation.

## 11. HTTP Contract and OpenAPI

A contract may define:

| Scenario | Sample Response | Meaning |
|---|---|---|
| Valid key, first creation succeeds | `201 Created`, `Location`, body | Committed and outcome persisted |
| Same key/scope/fingerprint, completed | Replay **`201`**, `Location`, body | No second order created |
| Same key, in progress | `409 Conflict`, `Retry-After`, Problem Details | Client retries with bounds |
| Same key, different payload | `409 Conflict`, distinct Problem Type | Client must mint a new key for a new intent |
| Missing required key | `400 Bad Request` per contract | Not executed |
| Malformed/oversized key | `400 Bad Request` | No record persisted |
| External provider outcome unknown | `409/202/503` per status contract | Never re-execute blindly |
| Unauthorized request | `401/403` or `404` per policy | Never replay unauthorized data |

Never treat `202` as "in progress" unless the API exposes a trackable resource/job. If choosing asynchronous execution, return `202 Accepted` with an explicit `Location`/status link for progress polling.

Condensed OpenAPI:

```yaml
openapi: 3.0.3
info:
  title: Order API
  version: 1.0.0
paths:
  /api/orders:
    post:
      summary: Create an order with an idempotency key
      description: >
        Same Idempotency-Key within tenant and operation scope,
        with matching valid content, replays the final result for at
        least 48 hours after completion.
        Keys sent after this retention window may be treated as new intents.
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          description: >
            Key for one order-creation intent; keep constant across retries.
            Never reuse with different content.
          schema:
            type: string
            minLength: 16
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [customerId, items]
              properties:
                customerId:
                  type: string
                items:
                  type: array
                  minItems: 1
                  items:
                    type: object
                    required: [sku, quantity]
                    properties:
                      sku: {type: string}
                      quantity: {type: integer, minimum: 1}
      responses:
        '201':
          description: >
            Order created; completed retries replay the stored
            status, Location, and body.
          headers:
            Location:
              schema: {type: string}
          content:
            application/json:
              schema:
                type: object
                properties:
                  id: {type: string}
                  status: {type: string}
        '400':
          description: Invalid key or request
        '401':
          description: Unauthenticated
        '403':
          description: Insufficient permissions
        '409':
          description: >
            Key is currently processing or reused with different content.
          headers:
            Retry-After:
              description: Suggested retry wait time, when applicable
              schema: {type: string}
          content:
            application/problem+json:
              schema:
                type: object
                properties:
                  type: {type: string}
                  title: {type: string}
                  status: {type: integer}
                  detail: {type: string}
        '500':
          description: Unexpected error; do not assume effect did not occur
```

Values like 48 hours and key lengths are **illustrative policies**. Real OpenAPI specs need complete schemas, security schemes, retention/cleanup notes, mismatched-request handling, and infrastructure errors—explicitly stating when clients **are permitted** to retry safely.

## 12. Focused Testing: Retries, States, and Time

### 12.1. Minimum Test Matrix

| Test | Scenario | Assertion Evidence |
|---|---|---|
| IDEM-01 | Initial request succeeds | 201, one order, `COMPLETED` record with stored response |
| IDEM-02 | Post-commit retry, same key/payload | Replays identical result; still **one order and one outbox event** |
| IDEM-03 | HTTP response lost after commit | Retry reads `COMPLETED` record; business logic never runs again |
| IDEM-04 | Two concurrent requests sharing key | Only one worker executes; other waits / gets 409 / replays |
| IDEM-05 | Same key, different payload | Distinct 409 error; zero side effects |
| IDEM-06 | Different tenant, same key | Never reads other tenant's response; executes in isolated scope |
| IDEM-07 | Client loses permissions after first call | Replay enforces current authorization |
| IDEM-08 | Lease expires while old worker still runs | Fencing blocks old worker from committing |
| IDEM-09 | Crash before business transaction | Reservation recovers cleanly; no duplicates |
| IDEM-10 | Crash after commit before HTTP response | Stored outcome replays intact |
| IDEM-11 | DB commit fails between order and record | Transaction rolls back **both** |
| IDEM-12 | Provider times out after receiving effect | `RECONCILE_REQUIRED`; no blind retry |
| IDEM-13 | Retention expires | Terminal records cleaned up; old-key behavior documented |
| IDEM-14 | Processing lease expires with unknown outcome | Never deletes record to allow a second effect |
| IDEM-15 | Two instances share one DB | Unique constraint works without JVM locks |
| IDEM-16 | Stored terminal error | Replays error per policy without re-executing business logic |

### 12.2. MockMvc: Response Replay

This illustrative test assumes configured services, security fixtures, and DB. **It is not proof of executed test runs.**

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class OrderIdempotencyTest {
    @Autowired MockMvc mvc;
    @Autowired OrderRepository orders;

    @Test
    void completedRequestIsReplayedWithoutCreatingAnotherOrder()
            throws Exception {

        String key = "018fd6e7-4cd8-7a10-a2de-912d8221e4ae";
        String body = """
            {"customerId":"cus-17",
             "items":[{"sku":"KB-01","quantity":1}]}
            """;

        long before = orders.count();

        MvcResult first = mvc.perform(post("/api/orders")
                .header("Idempotency-Key", key)
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().isCreated())
            .andReturn();

        MvcResult retried = mvc.perform(post("/api/orders")
                .header("Idempotency-Key", key)
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().isCreated())
            .andReturn();

        assertThat(retried.getResponse().getContentAsString())
            .isEqualTo(first.getResponse().getContentAsString());
        assertThat(retried.getResponse().getHeader("Location"))
            .isEqualTo(first.getResponse().getHeader("Location"));
        assertThat(orders.count()).isEqualTo(before + 1);
    }
}
```

Fixtures must isolate keys and tenants across tests while asserting actual outbox/side effects. If the API uses authentication, supply a valid principal via Spring Security test utilities; this sample assumes a preconfigured fixed tenant.

### 12.3. Concurrency Tests Require a Real DB and Fault Injection

Sequential MockMvc tests do not prove race safety. Write integration tests with two threads/barriers or Testcontainers/PostgreSQL:

1. Same tenant, operation, key, and fingerprint; two requests arrive concurrently.
2. Hold the first worker deterministically in `IN_PROGRESS`.
3. Assert the second request receives in-progress or waits and replays—**never launching a second worker**.
4. Let the first worker commit; subsequent retries replay the stored response.
5. Simulate Worker A pausing past its lease while Worker B reclaims; A attempts to commit with its old attempt token → rejected, zero extra orders/outbox rows.
6. Simulate crash after commit before sending response → retry receives the saved result.
7. Simulate provider timeout after applying side effect → system enters reconciliation without double-charging.

To test expiry, use a **controllable clock** and explicit transaction state—never rely on `Thread.sleep` hoping timing lands inside a lease window. Assert **business-effect counts and outbox event counts**, not merely HTTP status codes.

## 13. Anti-Patterns That Cause Duplicate Effects

### 13.1. Remembering the Key Without Remembering the Outcome

Server stores `K = seen` without saving order ID/status/body. When the initial response is lost, retries cannot return a consistent result. Always persist the terminal response or sufficient business references to reconstruct the replay contract.

### 13.2. Using a Redis Lock TTL as Retention

A 30-second lease expires, Redis evicts the key, and the client retries at 31 seconds creating a second order despite the first having committed. **Lease ≠ retention**; retain outcomes for the full business retry window.

### 13.3. Creating the Order First and Saving the Key in Another Transaction

A crash between steps leaves an order with no completed idempotency record. Within one database, commit effect and terminal outcome in **one transaction**; across external systems, use reconciliation.

### 13.4. Skipping Fingerprint Comparison

Client accidentally reuses a key for a different payload, and the server replays the old order. Always compare request hashes within the scope before replaying outcomes or starting execution.

### 13.5. Letting Two Workers Run Past Lease Expiry

Leases do not halt paused workers. Without fencing, both commit. Use attempt versions and verify ownership at the exact point of writing business effects.

### 13.6. Auto-Retrying Side Effects With Unknown Outcomes

Payment-provider timeouts do not mean unpaid. Use provider keys or reconciliation queries—never mint a new charge solely because local state has not finished.

### 13.7. Replaying Data After Permissions Are Revoked

The key matches, yet the user lost access. Never let stored responses bypass authorization. Verify current scope/permissions and prevent cross-tenant leaks.

### 13.8. Caching Transient 500 Errors Indefinitely

A brief DB outage gets frozen as a permanent failure, blocking retries even though zero side effects ran. Separate verified terminal errors, transient failures, and uncertain outcomes.

### 13.9. Purging In-Progress Records

A cleanup job deletes every row with `lease_until < now()`, including `RECONCILE_REQUIRED`, wiping out tracking for uncertain side effects. Clean up only terminal records past retention; route in-progress records through recovery.

## 14. Practice Exercises and Checklist

### Exercise A — Picking the Right State

A client creates an order and the server reserves key `K`. For each scenario, select the handling and justify why:

1. Two requests sharing key/payload arrive before the first worker commits.
2. The server committed the order, yet the HTTP response was lost.
3. Same key arrives with altered quantity.
4. Worker lease expired while the worker is still running.
5. Payment provider timed out; unknown whether charged.
6. Client retries the same key after retention expired.

### Exercise B — Designing Transactions and Durability Boundaries

Write a schema/transaction design for `POST /api/orders` with unique `(tenant, operation, key)`. Ensure:

- `IN_PROGRESS` reservation commits before long processing.
- When creating the order, terminal response record and outbox commit together.
- Old workers cannot write after being reclaimed.
- Same key/payload post-commit replays cleanly.
- Zero business effects happen when key matches yet request hash differs.

Mark **crash points** at every step and describe recovery.

### Exercise C — Selecting Retention and Leases

Suppose mobile users may retry after 24 hours offline, and order creation usually takes under 5 seconds yet spikes to 45 seconds under heavy load. Propose:

- Initial lease and renewal mechanism;
- Terminal result retention;
- Takeover/recovery rules;
- Business keys preventing duplicates past retention;
- Metrics evaluating real-world TTLs.

No single second count fits every system—explicitly state your assumptions and trade-offs.

### Pre-Production Checklist

- [ ] API documents scope, fingerprint, key retention, and retry states.
- [ ] Keys validate format/length, never act as credentials, and do not leak in logs.
- [ ] Unique constraint or atomic reservation spans all instances.
- [ ] `IN_PROGRESS` blocks parallel execution for the same key; in-progress responses follow a clear contract.
- [ ] Terminal status/body/`Location` persist durably and replay only when authorized.
- [ ] Same-key different-payload requests are rejected rather than falsely replayed.
- [ ] Order/business effects and terminal outcomes commit atomically within the same DB.
- [ ] Non-DB side effects use provider keys/outboxes/reconciliation as appropriate.
- [ ] Leases include owner/fencing; expiration never authorizes deleting records.
- [ ] Retention TTL is separate from leases and spans the promised retry window.
- [ ] Cleanup removes only eligible terminal records and is monitored.
- [ ] Tests cover races, lost responses, pre/post-commit crashes, expired leases, reused keys, and tenant isolation.
- [ ] Never advertise global exactly-once guarantees without proof.

## 15. Key Takeaways

**Persisting outcomes** ensures clients receive a deterministic response on retry, even when the initial response drops. **In-progress state** stops duplicate concurrent execution for the same key, provided reservations are atomic and recovery rules exist. **Leases** govern temporary processing ownership and require fencing; **retention TTLs** govern how long keys/outcomes are remembered and must never substitute for leases.

Reliable designs combine **scope + fingerprint**, unique constraints, transactions saving **business effect + terminal outcome**, current-permission replay checks, and reconciliation for external side effects. The objective is preventing duplication of **one business intent within the published scope and retention window**—not merely "adding a header" or a short-lived Redis lock.
