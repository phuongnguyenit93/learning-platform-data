# Preventing Duplicate Side Effects Outside the Database

A customer clicks **Pay**. The Java service calls the payment provider, the provider deducts the funds, yet the connection drops before returning a response. The API hits a timeout, the mobile app resends the request, and a second charge command is created. Inside the internal database, every transaction stays consistent—yet **the customer is still charged twice**. The same issue hits confirmation emails, SMS, webhooks, file exports, broker messages, or external resource provisioning.

The core issue: **database transactions do not span side effects that already occurred in external systems**. You must design stable business identifiers, persist execution intent before calling externally, deduplicate on the receiving side where possible, handle unknown outcomes, and reconcile. This lesson belongs to the **Idempotency and Retries** chapter of **INTEGRATION_API_REST**: applying resources, HTTP methods/statuses, API contracts, idempotency, error handling, OpenAPI, and testing with Java/Spring.

After this lesson, learners will be able to explain why `Idempotency-Key` or a transactional outbox **alone** is insufficient to guarantee zero double charges; implement a stateful payment flow; separate safe retries from hazardous ones; and test failure windows across the database–provider–message broker boundaries.

## 1. Understanding Three Layers of Deduplication

| Layer | Question to Solve | Typical Mechanisms | Limitations |
|---|---|---|---|
| **HTTP/API** | Does resending the same `POST` create two business operations? | `Idempotency-Key`, request fingerprint, unique constraints, returning same operation/result | Does not protect calls to providers if a worker runs twice |
| **Internal system** | Do redelivered events/jobs after crashes run twice? | Transactional outbox, inbox/deduplication, unique business-operation keys, state machines | Outboxes guarantee persisting intent and *at-least-once* delivery—**not** once-only delivery to providers |
| **External side effects** | Do two commands to payment/email/webhook providers trigger two effects? | Provider idempotency tokens, external operation IDs, status queries, reconciliation, business uniqueness | Requires receiver cooperation; without dedupe or inquiry, post-timeout outcomes remain uncertain |

A request that **never duplicates DB rows** can still send two emails. An event written **once in the outbox** can still be published twice. A provider supporting deduplication still fails to help if every retry generates a **new key**.

### 1.1. HTTP Idempotency Does Not Mean "Exactly Once"

Per HTTP Semantics (RFC 9110), `GET`, `PUT`, and `DELETE` are idempotent in their **intended method effect**; `POST` is not idempotent by default. A `DELETE` can be called repeatedly leaving the resource deleted, yet flawed implementations can still trigger duplicate notifications or external jobs.

For `POST /payments`, applications can **define contract-level idempotency** via a stable key. That is an API-provided guarantee, not an automatic HTTP property of all POSTs. The realistic objective is **effectively-once business effects** within a defined scope and window, even when requests or messages repeat.

Never claim "exactly-once delivery" across networks merely due to outboxes, retries, or queues. When responses drop, callers cannot tell whether the command ran; preventing a second effect demands **authoritative receiver-side deduplication** or querying outcomes by an immutable identifier.

## 2. Five Failure Windows Around an External Side Effect

Suppose a worker invokes `paymentProvider.capture(...)` and then updates the database:

| Failure Moment | Possible State | If You Blindly Retry | Mitigation |
|---|---|---|---|
| Before persisting intent in DB | No durable operation | Clients spawn multiple distinct requests | Create operation/idempotency record transactionally with unique key |
| After DB save, before calling provider | DB knows operation; provider may not have received it | Job may redeliver | Outbox + idempotent worker with the same external operation ID |
| **Provider processed, response timed out/lost** | **External state unknown from API's view** | **High risk of double-charging** | Retry with the **same provider idempotency key** if supported, or query/reconcile |
| After provider succeeds, before DB update | Provider processed, DB remains `PENDING`/`UNKNOWN` | Worker repeats call | Provider dedupe + reconciliation + idempotent outcome persistence |
| After DB outcome save, before message ACK | DB knows success, broker redelivers | Sends extra email/charge unless state checked | Consumer checks state/dedupe before every effect; stable event/operation ID |

**The hardest window** is "provider executed, response never arrived". Never conclude payment failed merely because the HTTP client threw `SocketTimeoutException`. An API returning "payment failed, please submit a new request" encourages double charges.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Payment API
    participant D as DB + Outbox
    participant W as Worker
    participant P as Payment provider
    C->>A: POST /payments, Idempotency-Key K
    A->>D: Transaction: operation O + outbox event
    D-->>A: Commit
    A-->>C: 202 Accepted, Location /payment-operations/O
    W->>D: Consume event for O
    W->>P: Capture with provider key = O
    P->>P: Charge exactly one effect per key contract
    P--xW: Response lost / timeout
    W->>D: Mark UNKNOWN, schedule reconciliation
    C->>A: Retry POST with K and same content
    A->>D: Look up existing operation O
    A-->>C: 202 + Location /payment-operations/O
    W->>P: Query O or retry with exact key O
    P-->>W: Existing transaction outcome
    W->>D: Record SUCCEEDED and provider reference
    C->>A: GET /payment-operations/O
    A-->>C: 200, status SUCCEEDED
```

This diagram assumes the **provider guarantees idempotency for key O within an appropriate window** or exposes a transaction inquiry API for O. If the provider supports neither, never treat the retry step as automatically safe.

## 3. HTTP Contract: Identifiable, Stateful Operations

### 3.1. Creating a Payment Operation

Clients mint **one high-entropy `Idempotency-Key` for one payment intent** and retain it across retries—for example, a random UUID:

```http
POST /api/v1/payments HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Idempotency-Key: 7d33dd08-3de0-4930-afb1-7df3ab2b642d
Content-Type: application/json

{
  "orderId": "ord-901",
  "amountMinor": 250000,
  "currency": "VND"
}
```

Once the server authenticates, authorizes, and **durably saves** the operation plus event intent, it can respond:

```http
HTTP/1.1 202 Accepted
Location: /api/v1/payment-operations/payop-18
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "payop-18",
  "status": "PENDING",
  "statusUrl": "/api/v1/payment-operations/payop-18"
}
```

`202` indicates acceptance for processing—**not confirmed success or funds deducted**. Avoid returning `201 Created` implying "payment collected" when only an async operation was created; `202` cleanly signals pending work. `Location` here is an API-defined tracking URI requiring its own authorization checks.

Client retries with the **same key, intent, and payload** after missing the initial response:

```http
POST /api/v1/payments HTTP/1.1
Authorization: Bearer <access_token>
Idempotency-Key: 7d33dd08-3de0-4930-afb1-7df3ab2b642d
Content-Type: application/json

{"orderId":"ord-901","amountMinor":250000,"currency":"VND"}
```

The server must recognize operation **`payop-18`** instead of spawning `payop-19` with a fresh provider token. If still running, return 202 with the status URI. If completed, return 200 with final status or replay the original response per published contract; **two HTTP responses need not match byte-for-byte** to preserve business idempotency.

### 3.2. Same Key, Changed Content

If the client reuses that key with `amountMinor=350000`, that is a **different intent**, not a valid retry:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/idempotency-conflict",
  "title": "Idempotency key already used",
  "status": 409,
  "code": "IDEMPOTENCY_KEY_REUSED",
  "detail": "Use a new key for a different payment request."
}
```

`409` is an **API convention** for keys reused with altered payloads. Never replay the prior command's outcome for new content. Build fingerprints over normalized **business-significant fields**: order, minor-unit amount, currency, actor/tenant, and operation type. Never compare raw JSON strings where semantically identical key orders or whitespace differ.

### 3.3. Tracking Status Without Extra Side Effects

```http
GET /api/v1/payment-operations/payop-18 HTTP/1.1
Authorization: Bearer <access_token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "payop-18",
  "status": "SUCCEEDED",
  "paymentId": "pay-6001"
}
```

An operation `GET` returns `200` even when the body reports `FAILED`: the HTTP GET succeeded in **reading the status resource**, not claiming the payment succeeded. Clients inspect `status` to update UI. A model may include `PENDING`, `PROCESSING`, `UNKNOWN`, `SUCCEEDED`, and `FAILED`; document all transitions in the contract.

### 3.4. API-Boundary Error Codes

| Scenario | Suitable HTTP Status | Behavior |
|---|---|---|
| Missing or malformed `Idempotency-Key` | **`400 Bad Request`** per sample contract | `428` is for HTTP conditional preconditions, not custom headers by default |
| Invalid token | `401` + `WWW-Authenticate` | Blocks cross-tenant access to operations/data |
| Valid token lacking permission for order | `403` or `404` per policy | Never reveals others' payment statuses |
| Same key, different payload | `409` | Zero new side effects |
| Operation accepted and running | `202` on accepted POST; `200` on status GET | Never shows "paid" without proof |
| Payment submission rate exceeded | `429` | `Retry-After` if reliable retry schedule exists |
| Unable to **durably persist** intent before accepting | `503`/`500` per real fault | Never return 202 unless ingestion transaction committed |

### 3.5. Key Lifetime

Document deduplication scope and lifetime, e.g., **tenant + actor + endpoint + key for 7 days** (illustrative only). With money, purging keys after 7 days **must never allow re-collecting funds for the same intent**. Maintain a stable business reference (`orderId` + payment type or payment attempt ID) with uniqueness and reconciliation independent of idempotency-cache expiry.

A **provider's** deduplication window may be shorter or longer than your API's retention. Never automatically retry after the provider forgets the key without verifying state and financial exposure.

## 4. Durable Design: Operations + Transactional Outbox

Never write:

```java
// ANTI-PATTERN: DB write and provider call span two non-transactional systems.
paymentRepository.save(payment);
paymentProvider.charge(payment);
return ResponseEntity.ok().build();
```

If the DB commits and the process crashes before calling the provider, payment drops; if the provider charges and the DB rolls back, retries charge again. Wrapping both lines in `@Transactional` **does not** enroll an external HTTP call in the database's ACID transaction.

### 4.1. Illustrative PostgreSQL Schema

```sql
CREATE TABLE payment_operations (
    id                uuid PRIMARY KEY,
    tenant_id         uuid NOT NULL,
    actor_id          uuid NOT NULL,
    endpoint          text NOT NULL,
    idempotency_key   text NOT NULL,
    request_fingerprint bytea NOT NULL,
    order_id          uuid NOT NULL,
    amount_minor      bigint NOT NULL CHECK (amount_minor > 0),
    currency          char(3) NOT NULL,
    state             text NOT NULL,
    provider_ref      text,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, actor_id, endpoint, idempotency_key)
);

CREATE TABLE outbox_events (
    id             uuid PRIMARY KEY,
    operation_id   uuid NOT NULL REFERENCES payment_operations(id),
    event_type     text NOT NULL,
    payload        jsonb NOT NULL,
    published_at   timestamptz,
    UNIQUE (operation_id, event_type)
);
```

This schema is simplified for learning: production also needs constrained state enums, lease/retry/reconciliation columns, TTLs, and operational indexes. `actor_id` is the **verified** identity, never a client-supplied field. Use a distinct business uniqueness key so two **different actors** in a tenant sending **two different `Idempotency-Key`s** cannot double-charge the same obligation. Unique constraints on business keys must match whether an order permits multiple payments (installments, refunds, top-ups).

### 4.2. Avoiding the "SELECT Then INSERT" Race

If two requests sharing a key arrive together, both can `SELECT` "not found" and try creating operations. The **unique constraint** is the ultimate arbiter—never rely solely on pre-insert checks.

A PostgreSQL strategy:

```sql
-- Inside transaction:
INSERT INTO payment_operations
  (id, tenant_id, actor_id, endpoint, idempotency_key,
   request_fingerprint, order_id, amount_minor, currency, state)
VALUES
  (:operation_id, :tenant_id, :actor_id, :endpoint, :key,
   :fingerprint, :order_id, :amount_minor, :currency, 'PENDING')
ON CONFLICT (tenant_id, actor_id, endpoint, idempotency_key)
DO NOTHING;

-- If insert succeeded, write outbox event in the SAME transaction.
-- Then read operation by unique key and compare request_fingerprint.
-- If existing operation has a different fingerprint: return 409.
```

When insert conflicts on an existing key, **never insert a new outbox event**. To read the winner's row right after a concurrent collision, ensure your transaction isolation sees committed rows (e.g., `READ COMMITTED`) or retry the lookup safely rather than branching on invisible data. If the operation insert succeeds and outbox insert fails, **roll back the entire operation** so the API never returns 202 for an operation no worker will ever see.

### 4.3. State Machine

```mermaid
stateDiagram-v2
    [*] --> PENDING: Commit operation + outbox
    PENDING --> PROCESSING: Worker picks up job
    PROCESSING --> SUCCEEDED: Provider confirms success
    PROCESSING --> FAILED: Definitive failure, uncharged
    PROCESSING --> UNKNOWN: Timeout / lost response
    UNKNOWN --> SUCCEEDED: Inquiry confirms charged
    UNKNOWN --> FAILED: Inquiry confirms uncharged and closes command
    UNKNOWN --> PROCESSING: Safe retry with same provider key
    SUCCEEDED --> [*]
    FAILED --> [*]
```

`UNKNOWN` is an **operational truth to preserve**, not a generic error to sweep under the rug. Never transition `UNKNOWN → FAILED` merely after exhausting retries: the provider may still have succeeded. When the provider cannot verify, route to **reconciliation/investigation** instead of initiating another charge.

## 5. Outbox Workers and Providers

### 5.1. Principles for Calling Providers

An operation has immutable ID `payop-18`. Derive the provider idempotency key **once from that operation**, e.g., `capture:payop-18`, and keep it fixed across all event redeliveries, retries, and crash recoveries. Amount, currency, and merchant reference must remain unchanged: same key with a different amount is a critical bug, never a valid retry.

When executing payment:

1. Worker verifies the operation still needs work, checking stored business permissions and state.
2. Send **fixed provider key** and immutable payload—never timestamps or random values per attempt.
3. Provider returns success: save `provider_ref`, transition to `SUCCEEDED` **atomically in DB**, and emit one business notification outbox event.
4. Provider returns a **definitive decline** (e.g., confirmed card declined): transition to `FAILED` with an appropriate public error code.
5. Timeouts/disconnects/HTTP 5xx do not prove non-charge: transition to `UNKNOWN` and query/reconcile.
6. If the provider exposes an inquiry endpoint by external reference or idempotency key, prefer verifying first; re-calling capture with the same key is safe only when the provider **commits to idempotency** within the active window.

### 5.2. Why Outboxes Do Not Prevent Duplicate External Effects

A transactional outbox solves **dual-write between the DB and event emission**: DB mutations and event intents commit together. Yet the publisher can still:

```text
1. Publish event E to broker.
2. Broker receives E; consumer begins executing.
3. Publisher crashes before marking event published.
4. Publisher recovers and publishes E again.
```

That yields **at-least-once delivery**: events can arrive multiple times. Outboxes + consumer deduplication are essential; for external side effects, you still need provider idempotency/lookup because a consumer can crash **right after the provider executed**.

## 6. Java/Spring Boot Example: Ingesting Commands and Returning the Same Operation

The snippets below use **Spring Boot 3, Spring MVC, Spring Security, and transaction management**. Business interfaces are illustrative abstractions requiring real repositories, schemas, and security configuration—not standalone compilable code.

### 6.1. Controller Never Executes Charges Directly

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;
import java.net.URI;
import java.util.UUID;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

record CreatePaymentRequest(
    @NotBlank String orderId,
    @Positive long amountMinor,
    @NotBlank String currency
) {}

record PaymentOperationView(UUID operationId, String status) {}

@RestController
@RequestMapping("/api/v1")
class PaymentController {
    private final PaymentSubmissionService submissions;

    PaymentController(PaymentSubmissionService submissions) {
        this.submissions = submissions;
    }

    @PostMapping("/payments")
    ResponseEntity<PaymentOperationView> submit(
            @RequestHeader(value = "Idempotency-Key", required = false)
            String key,
            @Valid @RequestBody CreatePaymentRequest body,
            Authentication authentication) {
        if (key == null || !key.matches("[A-Za-z0-9_-]{8,128}")) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Valid Idempotency-Key is required");
        }

        var operation = submissions.submit(authentication, key, body);
        var uri = URI.create("/api/v1/payment-operations/" + operation.id());
        var response = new PaymentOperationView(
            operation.id(), operation.state());
        if ("SUCCEEDED".equals(operation.state())
                || "FAILED".equals(operation.state())) {
            return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(response);
        }
        return ResponseEntity.accepted()
            .location(uri)
            .cacheControl(CacheControl.noStore())
            .body(response);
    }

    @GetMapping("/payment-operations/{id}")
    ResponseEntity<PaymentOperationView> status(
            @PathVariable UUID id, Authentication authentication) {
        var operation = submissions.findAuthorized(authentication, id);
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new PaymentOperationView(
                operation.id(), operation.state()));
    }
}
```

Earlier HTTP examples used short IDs for readability while Java uses `UUID`; real deployments must standardize ID formats across JSON, databases, and OpenAPI. Returning `200` when re-POSTing a finished key is a **contract choice**, not mandated by standards. On `FAILED`, include a business error/status code in the operation view so clients know whether they may start a **new intent**, rather than guessing from HTTP 200.

### 6.2. Service Persisting Intent and Guarding Races

```java
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class PaymentSubmissionService {
    private final PaymentOperationStore operations;
    private final OutboxStore outbox;
    private final VerifiedIdentity identities;
    private final PaymentFingerprint fingerprints;

    PaymentSubmissionService(
            PaymentOperationStore operations,
            OutboxStore outbox,
            VerifiedIdentity identities,
            PaymentFingerprint fingerprints) {
        this.operations = operations;
        this.outbox = outbox;
        this.identities = identities;
        this.fingerprints = fingerprints;
    }

    @Transactional
    public PaymentOperation submit(
            Authentication auth, String key, CreatePaymentRequest request) {
        var actor = identities.requirePaymentPermission(auth, request.orderId());
        var fingerprint = fingerprints.forCanonicalPayment(
            actor.tenantId(), request);

        // insertIfAbsent must be atomic using the UNIQUE key.
        // On collision, return the existing row instead of creating a new operation.
        var attempt = operations.insertIfAbsent(
            actor.tenantId(), actor.actorId(), "POST:/api/v1/payments",
            key, fingerprint, request);
        var stored = attempt.operation();

        // Use constant-time comparison when fingerprint is byte[] if required.
        if (!fingerprints.same(stored.requestFingerprint(), fingerprint)) {
            throw new IdempotencyConflictException();
        }
        if (attempt.inserted()) {
            // Same database transaction as the operation record.
            outbox.insertOnce(stored.id(), "PAYMENT_CAPTURE_REQUESTED");
        }
        return stored;
    }

    public PaymentOperation findAuthorized(
            Authentication auth, java.util.UUID operationId) {
        return operations.findVisibleTo(identities.requireActor(auth), operationId);
    }
}
```

`PaymentOperationStore.insertIfAbsent` abstracts the `INSERT ... ON CONFLICT ...` and unique lookup from Section 4; it must handle commit waiting/races under appropriate isolation. Before persisting, the server **must also validate amount/currency against the authoritative order**, never trusting client-supplied amounts blindly. Beyond the API unique key, enforce business uniqueness on **payment attempts** so two different actors/keys cannot concurrently charge the same obligation.

Map `IdempotencyConflictException` to `409` + Problem Details without leaking stored fingerprints or prior payloads. Compute fingerprints over canonicalized inputs; never store raw card data, tokens, or secrets just for comparison. Because `@Transactional` protects only the database, the service **never** calls the provider inside this transaction.

### 6.3. Worker Executing Side Effects by Immutable ID

```java
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
class CapturePaymentWorker {
    private final PaymentOperationStore operations;
    private final PaymentGateway gateway;
    private final PaymentResultRecorder recorder;

    CapturePaymentWorker(
            PaymentOperationStore operations,
            PaymentGateway gateway,
            PaymentResultRecorder recorder) {
        this.operations = operations;
        this.gateway = gateway;
        this.recorder = recorder;
    }

    public void handle(UUID operationId) {
        var op = operations.findForProcessing(operationId);
        if (op.isTerminal()) return;

        String providerKey = "capture:" + op.id();
        try {
            // Use the exact same key and immutable payload on every retry.
            var receipt = gateway.capture(
                op.orderId(), op.amountMinor(), op.currency(), providerKey);
            recorder.recordSuccessOnce(op.id(), receipt);
        } catch (GatewayDeclinedException definiteDecline) {
            recorder.recordDefiniteFailureOnce(op.id());
        } catch (GatewayTimeoutOrUnknownException ambiguous) {
            // Do not assume the provider did not charge.
            recorder.markUnknownAndScheduleReconciliation(op.id());
        }
    }
}
```

**Mandatory safety condition:** `gateway.capture` must pass a provider-supported idempotency key with verified semantics, or the worker must query/reconcile with the provider first. `PaymentResultRecorder` must persist the state transition + notification outbox **atomically and conditionally**, never emitting success events twice. Two workers may overlap after lease expiry; local locks/leases curb duplicates yet **never replace provider-side deduplication**. When the provider is unresponsive, timeout paths must preserve `UNKNOWN` for investigation instead of retrying unconditionally.

## 7. When the Provider Lacks Idempotency Support

This is the most critical boundary and the one most often misunderstood. Suppose an API sends SMS or charge requests to a system that **accepts no operation ID, cannot look up transactions, and has no deduplication guarantees**. When a timeout hits after sending:

- You cannot tell from local logs whether the provider executed it.
- Retrying risks **a second effect**; not retrying risks dropping the first effect.
- Transactional outboxes, Redis locks, or a local `sent=true` flag **cannot eliminate both possibilities**.

Align with the business on clear options:

1. **Prefer providers offering idempotency or merchant-reference lookup.** For payments, this is usually mandatory.
2. **Preserve `UNKNOWN` + reconcile** via settlement files, signed webhooks, query APIs, or operations tooling.
3. **Block re-issuance** until safety is verified; use manual review workflows for edge cases.
4. **Accept bounded duplicates** when effects are low-severity (e.g., reminder emails arriving twice) and approved by product—never apply this to billing without explicit sign-off.
5. **Separate business intent from delivery attempts:** multiple *deliveries* may happen, yet only one `paymentOperationId` anchors the financial obligation.

Never put "exactly once" in SLAs without specifying system boundaries, dedupe windows, inquiry support, and compensation workflows for discrepancies.

## 8. Email, Webhooks, Messages, and Object Storage: Same Principles, Different Risks

| Side Effect | Stable Identifier to Use | Receiver-Side Mechanism | Action on Timeout |
|---|---|---|---|
| **Payments** | Payment operation/attempt ID | Provider idempotency key + transaction lookup | Keep `UNKNOWN`, query/reconcile before recharging |
| **Email/SMS** | Notification intent ID, template + event ID | Provider idempotent API or message-ID tracking if available | If unverifiable, apply intentional duplicate/drop policy; never promise "once only" |
| **Outbound webhooks** | Fixed event ID per business event | Receiver stores processed event IDs; retry same event ID | Retry with backoff; never mint a new event ID per attempt |
| **Message brokers** | Event ID / aggregate ID + sequence | Consumer inbox/dedupe, checkpoint after commit | Redelivery happens; handlers must be idempotent |
| **Object uploads** | Object key tied to business op and content/version | Conditional put, versioning, or storage idempotent APIs | HEAD/query object + checksum/version; avoid new object keys on retry |
| **Cloud provisioning** | Client token / external request ID | Platform idempotency APIs, resource status queries | Reuse token, reconcile resources before creating anew |

### 8.1. Do Not Send Email Inside the Order Creation Transaction

Anti-pattern:

```java
@Transactional
public Order createOrder(...) {
    Order order = orders.save(...);
    emailProvider.sendConfirmation(order); // Might send, then DB rolls back.
    return order;
}
```

Better design: inside one transaction, create the order and insert an `ORDER_CREATED` outbox event. Post-commit, a notification consumer reads the event and sends the email. Key the notification intent by `eventId + channel + templateVersion` per policy to prevent double emails on redelivery. Still, if the email provider sends and then times out, consumers lack exactly-once proof unless the provider supports idempotency or lookup.

### 8.2. Outbound Webhooks: Make "At Least Once" Explicit

Outbound webhook events need an immutable ID (e.g., `evt-3001`), timestamp, event type, and resource reference. Every retry preserves the **exact same event ID** while optionally carrying a distinct delivery-attempt ID. Receivers use the event ID to avoid applying business logic twice; HTTP `2xx` confirms durable receipt per contract. HMAC signatures, timestamps, and anti-replay windows provide **security**, not deduplication.

If a receiver returns 500 after committing the event but before sending ACK, the publisher retries—normal at-least-once behavior. Therefore consumers should persist `processed_event_id` alongside business updates in a single transaction.

### 8.3. Inbox Pattern for Inbound Events

```sql
CREATE TABLE processed_events (
    consumer_name text NOT NULL,
    event_id      text NOT NULL,
    processed_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

-- Single transaction processing an event:
-- 1) INSERT processed_events ... ON CONFLICT DO NOTHING.
-- 2) If INSERT succeeded: apply business state changes and write next outbox.
-- 3) Commit.
-- 4) ACK message/webhook after commit; if crash pre-ACK, retry deduplicates.
```

The dedupe row and business changes must commit in the same transaction. Writing the processed ID **first** and running non-transactional external logic that fails can mark an event processed even though nothing happened. Inboxes guard **local DB state**; if a consumer calls another external service, apply external-boundary idempotency per Sections 5–7.

## 9. Retry Policies: Bounded and Semantically Driven

Safe retries simultaneously answer four questions:

1. **Allowed to resend?** GETs generally yes; payment POSTs only when keys/operations are protected and provider semantics match.
2. **Is the error transient?** Timeouts, 429, 503 invite retries; 400 bad payloads, 401 bad tokens, 403 forbidden, or 409 key mismatches must **not** retry verbatim.
3. **Is the prior outcome clear?** Timeout means **unknown**, not definitely failed.
4. **How many times and when to stop?** Enforce exponential backoff, jitter, deadlines, retry budgets, and state persistence for reconciliation.

| Scenario | Strategy |
|---|---|
| Provider returns success with `providerRef` | Record `SUCCEEDED` once; if DB write fails, recover/reconcile with same ref |
| Provider confirms permanent decline pre-charge | `FAILED` with business code; do not retry verbatim |
| Provider times out or errors without proving non-effect | `UNKNOWN`; query by operation key, retry only while dedupe window holds |
| API client lost POST response | Retry same `Idempotency-Key` or GET operation if ID is known |
| Broker delivers same event twice | Consumer deduplicates by event/operation ID; business transaction does not repeat |
| Throttled/rate-limited | Backoff + jitter, honoring `Retry-After` if present without exceeding deadline |

Sample exponential backoff with jitter:

```text
base = 0.5 seconds; cap = 30 seconds
max delay on attempt n = min(cap, base * 2^n)
sleep = random in [0, max delay]
Cap attempt count, overall duration, and concurrency per provider/tenant.
```

Values are illustrative. Respect provider quotas, billing rules, and retry semantics; avoid letting every instance retry in lockstep causing a **retry storm**. Move overdue jobs to reconciliation/alerting rather than quietly creating fresh transactions.

### 9.1. Leases, Locks, and Fencing

Workers often use leases or row locks so one process **actively** runs an operation at a time. Yet when Worker A hits a timeout or lease expiry, Worker B can start while A's network call is still completing. Internal locks cannot recall an HTTP call already sent to a provider. If the receiver supports fencing tokens or version checks, use them; otherwise, **immutable provider idempotency keys** remain the primary safeguard.

## 10. Data, Security, and Tenant Isolation

When guarding external side effects, bad key scoping risks both duplicates and data leaks:

- **Key scope:** tenant + actor/merchant + operation type + key, linked to business references. Never let Tenant B read Tenant A's operation via key collision.
- **Access control:** `GET /payment-operations/{id}` enforces owner/tenant and current permissions; unguessable UUIDs **never** replace authorization.
- **Request fingerprint:** build from normalized inputs, never logging raw card numbers, CVVs, or tokens. If inputs have low entropy, consider server-keyed HMAC and restrict store access.
- **Idempotency-Key:** client-supplied, yet validate length/characters/entropy. Never treat as a credential; avoid logging raw keys unnecessarily.
- **Inbound webhooks:** verify signatures, timestamps, and trusted issuers before deduplicating/applying business logic, preventing attackers from poisoning event IDs to drop real events.
- **Logs/traces:** record clean request IDs, operation IDs, and error categories; never log PANs, CVVs, `Authorization` headers, refresh tokens, or sensitive payloads.
- **Retention:** keep dedupe state long enough for retries, provider windows, and chargeback/reconciliation rules; purge per privacy rules while preserving business invariants.
- **Replay with changed permissions:** if an actor loses permissions after submitting an operation, never return sensitive details unconditionally just for supplying the same key. Return minimal safe state or reject per current authorization.

For payments, security duties and compliance obligations depend on processing model, provider, and jurisdiction. Never store card data in databases merely to compute fingerprints.

## 11. OpenAPI 3.1: Documenting Retries as Part of the Contract

Condensed OpenAPI snippet for **operation submission** and **status polling**:

```yaml
openapi: 3.1.0
info:
  title: Payment Operations API
  version: 1.0.0
paths:
  /api/v1/payments:
    post:
      summary: Request a payment with idempotency protection
      description: >
        Reuse the same Idempotency-Key only for the same payment intent.
        A successful acceptance does not mean the provider has charged.
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          description: Stable opaque key for one business intent
          schema:
            type: string
            minLength: 8
            maxLength: 128
            pattern: "^[A-Za-z0-9_-]+$"
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreatePayment"
      responses:
        "202":
          description: Accepted or still processing for this key
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/PaymentOperation"
        "200":
          description: Existing terminal operation returned for this key
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/PaymentOperation"
        "400":
          description: Invalid request or missing key
        "401":
          description: Authentication required
          headers:
            WWW-Authenticate:
              schema:
                type: string
        "403":
          description: Not allowed for the target order
        "409":
          description: Same key used with a different payment intent
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "429":
          description: Rate limit exceeded
        "503":
          description: Cannot durably accept the operation
  /api/v1/payment-operations/{id}:
    get:
      summary: Read the status of one payment operation
      security:
        - bearerAuth: []
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
            format: uuid
      responses:
        "200":
          description: Current operation state
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/PaymentOperation"
        "401":
          description: Authentication required
          headers:
            WWW-Authenticate:
              schema:
                type: string
        "403":
          description: Caller is not allowed to view this operation
        "404":
          description: Operation absent or hidden by access policy
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CreatePayment:
      type: object
      required: [orderId, amountMinor, currency]
      properties:
        orderId:
          type: string
        amountMinor:
          type: integer
          format: int64
          minimum: 1
        currency:
          type: string
          minLength: 3
          maxLength: 3
    PaymentOperation:
      type: object
      required: [operationId, status]
      properties:
        operationId:
          type: string
          format: uuid
        status:
          type: string
          enum: [PENDING, PROCESSING, UNKNOWN, SUCCEEDED, FAILED]
        paymentId:
          type: string
    ApiProblem:
      type: object
      properties:
        type:
          type: string
        title:
          type: string
        status:
          type: integer
        code:
          type: string
```

OpenAPI must accurately state **idempotency key retention**, semantic hashing rules, in-flight vs. completed duplicate responses, retry rules, and provider errors. In real products, specify `Cache-Control: no-store` on sensitive responses, `Retry-After` if used, `FAILED/UNKNOWN` error codes, and concrete request/response examples. Never claim "exactly once" unless the provider's contract supports it.

## 12. Fault-Injection Testing: Assert More Than HTTP Status

### 12.1. Side-Effect-Focused Test Matrix

| ID | Scenario | What Must Be Proven |
|---|---|---|
| IDEM-01 | Two sequential POSTs, same key and payload | One operation ID; one charge intent; response matches current state |
| IDEM-02 | Two **concurrent** POSTs, same key | Unique constraint arbitrates; one outbox capture intent; never two payment attempts |
| IDEM-03 | Same key, changed amount/currency | 409; old operation untouched, no new event emitted |
| IDEM-04 | Two distinct keys for same payment obligation | Business uniqueness/policy blocks unauthorized double billing |
| TX-01 | DB commits payment operation, publisher crashes before send | Outbox remains; recovery publishes |
| TX-02 | Operation write succeeds, outbox write fails inside TX | Both roll back; never returns 202 as accepted |
| EVT-01 | Event delivered twice due to lost ACK | Consumer/worker reuses same operation and provider key |
| EVT-02 | Two workers claim same job after lease expiry | Provider dedupe prevents duplicate effect while window holds |
| EXT-01 | Provider charges, then response times out | Operation becomes `UNKNOWN`, never `FAILED`; reconciler matches `providerRef` |
| EXT-02 | Provider succeeds, DB update fails | Recovery queries/retries same provider key; persists one `SUCCEEDED` |
| EXT-03 | Provider confirms permanent decline | `FAILED`; never retries charging with same intent |
| EXT-04 | Provider lacks dedupe and lookup | No blind retry; escalates to investigation without claiming unpaid |
| EXT-05 | Provider idempotency window expired | Never blindly starts a fresh charge without verifying business state |
| OUT-01 | Saves `SUCCEEDED`, crashes before broker ACK | Redelivery produces no duplicate email/charge events |
| NOTIF-01 | Email provider sends, then times out | Behavior matches policy; never claims once-only without support |
| WEB-01 | Webhook with same event ID arrives twice | Inbox + business mutation share one transaction; applied once |
| AUTH-01 | Actor B tries Tenant A's key/operation | 403/404; never leaks A's data |
| RET-01 | Client retries after lost POST response | Same key returns same operation; zero duplicated effects |
| LIMIT-01 | 429/503 with 100 retrying workers | Backoff/jitter/quotas prevent retry storms |

For **"provider succeeded, response lost"**, tests must simulate the provider **recording the effect first and then dropping the response**. A mock that simply throws a timeout without recording an effect fails to test the deadliest scenario.

### 12.2. MockMvc: Same Key Creates No Second Operation

This sketch tests only the controller contract using auth fixtures and a real/mock store. Proving the provider is invoked only once requires **worker/provider integration tests** below, not MockMvc alone.

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class PaymentIdempotencyApiTest {
    @Autowired MockMvc mvc;

    @Test
    void repeatedPostUsesSameOperation() throws Exception {
        String body = """
          {"orderId":"ord-901","amountMinor":250000,"currency":"VND"}
          """;
        String key = "test-payment-intent-901";

        var first = mvc.perform(post("/api/v1/payments")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_payments:create")))
                .header("Idempotency-Key", key)
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().isAccepted())
            .andReturn();

        String firstId = com.jayway.jsonpath.JsonPath.read(
            first.getResponse().getContentAsString(), "$.operationId");

        mvc.perform(post("/api/v1/payments")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_payments:create")))
                .header("Idempotency-Key", key)
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().isAccepted())
            .andExpect(jsonPath("$.operationId").value(firstId));
    }
}
```

This test assumes the worker has not yet moved the operation to a terminal state during execution; if already terminal, a duplicate POST may return 200 per contract, so stabilize tests by **controlling workers and clocks**. Also supply actor/tenant and order fixtures; `jwt()` creates a mock JWT security context without validating production signatures. Never weaken security filters just to run idempotency tests.

### 12.3. Stateful Provider Stub Testing "Processed, Lost ACK"

The highest-value test uses a stateful provider stub **tracking executed effects**:

```text
Given: operation O persisted, outbox holds PAYMENT_CAPTURE_REQUESTED
When:
  - worker calls capture(O); provider stub sets charged[O] = 1
  - provider stub throws timeout instead of returning response
  - API operation transitions to UNKNOWN
  - event redelivers; worker queries or calls capture(O) with same key
Then:
  - charged[O] remains 1
  - DB transitions to SUCCEEDED exactly once
  - at most one PAYMENT_SUCCEEDED business event exists for O
  - client GET /payment-operations/O observes accurate outcome; no second charge
```

Separate pure logic unit tests from real DB transaction tests: test unique indexes, outbox atomicity, row locks/leases, and two concurrent workers on PostgreSQL or an equivalent database. Never declare deduplication proven merely by verifying a mock `gateway.capture(...)` was called once in a sequential test.

## 13. Exercise: Orders, Payments, and Notifications

A SaaS ticketing platform exposes `POST /orders/{id}/payments`. Mobile apps frequently drop connections. The backend saves orders, calls a payment provider, and then sends emails and partner webhooks. Infrastructure uses PostgreSQL, Kafka, and two worker instances. The payment provider supports idempotency keys for a finite window plus merchant-reference inquiry; the email provider **offers no** idempotency support.

**Tasks:**

1. Design URIs and HTTP requests/responses for initial call, same-key retry, same-key different-payload, `UNKNOWN` operation, and `SUCCEEDED` outcome.
2. Diagram DB + outbox transactions, Kafka at-least-once delivery, and payment provider calls; mark every crash window.
3. Define unique constraints for API keys, business payment attempts, outboxes, and notification intents. Scope using trusted tenant and actor identities.
4. Build a state machine including at least `PENDING/PROCESSING/UNKNOWN/SUCCEEDED/FAILED`. State the exact condition permitting `UNKNOWN → FAILED`.
5. When the provider charges and times out, how do you prevent a second charge across broker redeliveries and after the provider's dedupe-key TTL expires?
6. Design event-ID-based email/webhook notifications and explain the limits of "once only" when the email provider lacks idempotency.
7. Draft a test matrix covering two concurrent POSTs, lost ACKs, worker crashes, response timeouts, and tenant isolation.

**Suggested solution:** first commit the payment operation and outbox in one transaction. Each charge intent gets an immutable `paymentAttemptId` bound to one business obligation. Publishers may redeliver events; workers pass that exact attempt ID as the provider key, persist `UNKNOWN` on uncertain outcomes, and reconcile via merchant reference. Only once the provider confirms success do you emit `PAYMENT_SUCCEEDED` inside the operation-update transaction; notification consumers deduplicate events, yet **never guarantee** once-only emails if the provider delivered and timed out. Clients retry POST with the same key to recover the existing operation rather than spawning new charges.

## 14. Implementation Checklist and References

- [ ] Every external side effect carries a **business operation ID** stable across retries, restarts, and message redeliveries.
- [ ] API documents scope, fingerprint, retention, and responses for `Idempotency-Key`; same key with changed content is rejected.
- [ ] Unique constraints prevent same-key races **and** business rules block distinct keys from causing invalid duplicate effects.
- [ ] Request ingestion and outbox event persist in the **same DB transaction** before returning 202.
- [ ] Workers reuse the exact same external/provider idempotency key and immutable payload—never generating new keys per attempt.
- [ ] Timeouts after calling providers are treated as **`UNKNOWN`** until proven otherwise; never blind-retry unguarded receivers.
- [ ] Broker/webhook deliveries tolerate duplicates; inboxes/consumers commit event IDs alongside business updates.
- [ ] Retry budgets, backoff/jitter, leases, reconciliation, prolonged-`UNKNOWN` alerts, and manual procedures exist.
- [ ] Operation/status resources enforce tenant/actor authorization; payloads, fingerprints, logs, and caches exclude secrets.
- [ ] OpenAPI documents `202`/`200`/`409`, `Location`, operation states, and realistic idempotency guarantees.
- [ ] Tests cover **provider executed with lost ACK**, post-success worker crash, concurrent requests/workers, lost responses, and provider dedupe expiration.

### Standards and References

- **RFC 9110 — HTTP Semantics:** safe/idempotent methods, POST, codes `200/202/409/429/503`, and `Retry-After`. https://www.rfc-editor.org/rfc/rfc9110.html
- **RFC 9457 — Problem Details for HTTP APIs:** `application/problem+json` error schema with stable extension codes. https://www.rfc-editor.org/rfc/rfc9457.html
- **OpenAPI Specification 3.1:** header parameters, response bodies, security schemes, resource statuses. https://spec.openapis.org/oas/v3.1.0
- **Live provider docs:** always inspect each provider's idempotency key rules, retention windows, timeout semantics, and inquiry APIs before building retry policies.

**Key takeaway:** **deduplicating database rows does not equal deduplicating external side effects**. Reliable architectures combine **API idempotency + durable business identity + transactional outbox/inbox + provider idempotency or reconciliation**. Ambiguous post-timeout outcomes must stay **`UNKNOWN`** rather than jumping to `FAILED` or re-issuing commands; only testing crash windows and dropped ACKs proves the path safe.
