# Designing Reconciliation and Remediation After Partial Side Effects

## 1. Problem: A Single REST Request Can Leave Partial Side Effects

An e-commerce API receives `POST /orders`. Completing an order may require:

1. Writing the order to the local database.
2. Reserving inventory via Inventory Service.
3. Authorizing or capturing payment via Payment Provider.
4. Booking shipping and notifying the buyer.

These steps typically cross **multiple databases or external systems**. There is no single shared ACID transaction guaranteeing all commit or roll back together. If Inventory reserves stock and Payment captures funds, yet Orders API loses connectivity before recording the outcome, you can end up with:

~~~text
Orders DB:       PENDING_PAYMENT
Inventory API:   RESERVATION_CONFIRMED
Payment API:     CAPTURED
REST client:     timeout / unknown outcome
~~~

The client does not know whether the order succeeded; the local server is unsure about the payment outcome either. Blindly retrying can **charge the customer twice**. Marking the order `FAILED` misleads the customer into thinking they weren't charged. Refunding immediately before checking can issue an erroneous refund.

This lesson covers **reconciliation** and **remediation** after partial side effects. It builds on REST resources, HTTP statuses, idempotency, transactions, events, and Sagas. The goal is not to simulate an idealized distributed transaction, but to ensure the system **detects discrepancies, preserves evidence, converges to a valid state, and provides safe escalation paths when automation is unsafe**.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish deterministic failures from **unknown outcomes** after timeouts or crashes.
- Design business states, effect intents, evidence, and invariants to detect "partially succeeded" states.
- Structure outboxes, inboxes, idempotency, and reconciliation workers without duplicating side effects.
- Choose among completing missing steps, compensating, and manual review based on evidence.
- Design REST APIs with long-running states, HTTP/Java/Spring/SQL implementations, and failure-case test matrices.
- Monitor operations needing reconciliation using operational metrics, audits, and alerts.

## 2. Distinguishing Transactions, Sagas, Reconciliation, and Compensation

| Mechanism | What It Solves | Limitations |
|---|---|---|
| Local DB transaction | Atomic commit/rollback of writes inside **the same** DB | Cannot roll back transfers or external API calls already executed |
| Transactional outbox | Writes local state and **message intent** in the same DB transaction | Publisher can still send duplicates; consumers need idempotency |
| Saga | Coordinates multi-step workflows with states and compensations | Compensation is not instant rollback or guaranteed to undo everything |
| Idempotency | Repeating one logical operation with the same key avoids duplicate side effects per provider contract | Keys have scopes and TTLs; changing keys breaks protection |
| Inbox / deduplication | Consumer processes repeated messages/events with single net logical effect | Does not prove external providers executed cleanly |
| Reconciliation | Compares **desired state** against **verifiable observed reality** across systems | Subject to visibility lag, unreliable or retention-limited lookup APIs |
| Compensation | Creates a new side effect to offset an earlier step (release, void, refund) | May incur fees, be rejected, be impossible, or itself become `UNKNOWN` |

For example, a **captured** payment cannot be undone with SQL `ROLLBACK`. A refund is a **new business transaction** with its own transaction ID, amount, status, latency, and failure modes. If physical goods already shipped, sending an apology email cannot undo delivery either.

**Reconciliation detects and repairs divergence across systems**, while Sagas define workflow progression and forward/backward rules. The two complement each other: Sagas govern the normal path; reconciliation catches dropped messages, partial runs, ambiguous timeouts, late events, and manual interventions that skew state.

## 3. Three Outcomes of an External Side Effect

A call from Orders to Payment can end in one of three ways:

| Observation | What Can Be Concluded | What **Cannot** Be Concluded |
|---|---|---|
| Confirmed success response with provider transaction ID | Provider recorded an action per contract | That all other order steps succeeded |
| Explicit, **final terminal** failure response per contract | That action was rejected with no committed effect | That earlier steps or other callbacks also failed |
| Timeout, connection reset, process crash, or non-committal 5xx | **UNKNOWN**: unclear whether it executed | "Not charged," "safe to retry with a new key," or "definitely failed" |

HTTP `500`, `502`, `503`, or `504` **does not prove** the provider never recorded the transaction: the request may have reached the provider and the response dropped. Even a gateway `200 OK` requires inspecting the provider's **business status**; some APIs return HTTP 200 with `state=PENDING`.

### 3.1. Safety Rules for `UNKNOWN`

1. Preserve the original **idempotency key / correlation ID** used on the initial attempt.
2. Record `UNKNOWN`, timestamp, attempt metadata, provider, and non-sensitive lookup identifiers.
3. Query the provider using the **provider reference** or original **idempotency key** if supported.
4. Distinguish `CONFIRMED`, `FAILED_FINAL`, `NOT_FOUND`, and `UNKNOWN`; `NOT_FOUND` might simply reflect indexing or visibility lag.
5. Retry execution only when the provider **guarantees idempotency on the same key** within its retention window, or you have definitive proof nothing ran and retrying is allowed.
6. Without sufficient evidence, move to `NEEDS_REVIEW`, block new side-effecting steps, and alert operators.

**Never mint a new idempotency key just because the previous call timed out.** A new key represents a new operation and can double-charge the user.

### 3.2. Example Two-Axis State Model

Separate the order's **workflow state** from the **observed state** of each effect:

~~~text
Order workflow:
  ACCEPTED -> RESERVING -> AUTHORIZING -> CAPTURING
           -> SUCCEEDED
           -> COMPENSATING -> COMPENSATED
           -> NEEDS_REVIEW

Inventory effect:
  PLANNED -> SENT -> UNKNOWN -> CONFIRMED | FAILED_FINAL
                                  |
                             release planned

Payment capture effect:
  PLANNED -> SENT -> UNKNOWN -> CONFIRMED | FAILED_FINAL

Refund/void effect (a distinct new effect):
  PLANNED -> SENT -> UNKNOWN -> CONFIRMED | FAILED_FINAL
~~~

This is an **illustrative model**; not every system needs all states. Never collapse `UNKNOWN` into `FAILED`, or `COMPENSATED` into `SUCCEEDED`. `COMPENSATED` means corrective actions have been **confirmed**; if a refund's outcome is still unverified, the workflow is not done yet.

## 4. Define Business Invariants Before Writing Workers

"Convergence" makes sense only if you know **what a valid state looks like**. For an ordering system:

- **One logical order creation** (`tenantId + caller + Idempotency-Key` plus request fingerprint) never creates two orders.
- **One logical capture** for an order, amount, and purpose keeps one stable transaction identity. Never initiate another capture while the previous one is indeterminate.
- `order.status=PAID` only when **valid payment evidence** matches the order, currency, amount, payee, and provider.
- `order.status=READY_TO_SHIP` only after required stock and payment conditions are confirmed.
- Refunds or inventory releases are issued only for **side effects proven to exist**, per policy and history.
- One provider transaction maps uniquely to one business operation via a uniqueness constraint, preventing the same payment from settling multiple orders.
- Every observation or callback must belong to the **exact tenant, provider, operation, and policy version**; events for other orders must never mutate state.
- Any state that cannot resolve automatically has an operational owner, next check time, and reason history.

Invariants live in **business services and database constraints**. UI validation alone is insufficient; scheduled jobs, webhooks, and event replays follow separate execution paths.

### 4.1. Ordering Steps to Minimize Irreversible Side Effects

Prefer **reserving inventory first, authorizing second, and capturing when ready** when payment and business contracts allow. Authorizations can be voided or left to expire, which is generally easier than refunding captured funds. Hold durations, fees, regulations, and provider rules vary, though—never assume "voids are always free" or "refunds always succeed." Once physical goods ship, changing a `status` column cannot undo delivery.

## 5. Data to Persist: Intents, Attempts, Evidence, and Remediation

Storing only `orders.status` makes it impossible to tell after an outage which steps fired and whether providers may have acted. Separate at least:

1. **Operation**: logical request, tenant, caller, fingerprint, idempotency key, workflow state.
2. **Effect intent**: intended side effect (reserve stock, capture payment), target order/amount, **stable key**, and desired state.
3. **Attempt**: outbound send metadata, timestamps, endpoint/transport, timeout vs response, correlation/request ID.
4. **Evidence/observation**: lookup results, verified webhooks, provider transaction ID, provider sequence/version if any, source, and timestamp.
5. **Remediation action**: decision to complete missing steps, void/refund/release, or escalate manually; actor and independent outcome.
6. **Outbox/inbox**: commands/events to deliver and deduplication keys.

PostgreSQL schema sketch:

~~~sql
CREATE TABLE operations (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    actor_id UUID NOT NULL,
    kind TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    status TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, actor_id, kind, idempotency_key)
);

CREATE TABLE effect_intents (
    id UUID PRIMARY KEY,
    operation_id UUID NOT NULL REFERENCES operations(id),
    tenant_id UUID NOT NULL,
    kind TEXT NOT NULL,                 -- STOCK_RESERVE / PAYMENT_CAPTURE / REFUND ...
    logical_step TEXT NOT NULL,         -- e.g. capture:order-123:v1
    provider TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    desired_state TEXT NOT NULL,
    observed_state TEXT NOT NULL DEFAULT 'PLANNED',
    provider_ref TEXT,
    attempt_count INT NOT NULL DEFAULT 0,
    next_check_at TIMESTAMPTZ,
    version BIGINT NOT NULL DEFAULT 0,
    UNIQUE (operation_id, logical_step),
    UNIQUE (provider, idempotency_key)
);

CREATE TABLE effect_attempts (
    id UUID PRIMARY KEY,
    effect_id UUID NOT NULL REFERENCES effect_intents(id),
    started_at TIMESTAMPTZ NOT NULL,
    ended_at TIMESTAMPTZ,
    transport_outcome TEXT NOT NULL,    -- SENT / TIMEOUT / RESPONSE / CRASH_RECOVERED
    http_status INT,
    trace_id TEXT
);

CREATE TABLE effect_evidence (
    id UUID PRIMARY KEY,
    effect_id UUID NOT NULL REFERENCES effect_intents(id),
    observed_at TIMESTAMPTZ NOT NULL,
    source TEXT NOT NULL,               -- LOOKUP / VERIFIED_WEBHOOK / REPORT
    provider_event_id TEXT,
    provider_ref TEXT,
    result TEXT NOT NULL,               -- CONFIRMED / FAILED_FINAL / NOT_FOUND / UNKNOWN
    evidence_digest TEXT,
    UNIQUE (source, provider_event_id)
);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    tenant_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);
~~~

**Technical notes:** `UNIQUE (source, provider_event_id)` in PostgreSQL permits multiple rows with `provider_event_id IS NULL`, which fits polling observations lacking event IDs. For strict webhook deduplication, enforce `provider + provider_event_id` after verification or use a partial unique index for event-bearing sources. `UNIQUE(provider, idempotency_key)` requires keys to be unique across the provider's namespace; if the provider scopes keys per merchant account, include `merchant_account` in the unique constraint. These tables are a minimal skeleton—add CHECK/ENUM constraints, tenant FKs, and DB access controls before production.

Never store auth tokens or full payment-card data in audit logs. Retain provider references and protected digests of evidence. Keep records **at least** as long as chargeback/dispute windows, provider lookup/retry retention, and compliance rules—never purge `UNKNOWN` rows after a few hours.

### 5.1. Outbox and Transaction Boundaries

Inside a single local `@Transactional`, create the `operation`, initial `effect_intent`, and **outbox event** together. A worker executes outbound calls outside DB transactions, updating attempts and evidence in subsequent transactions. If the worker crashes right after the provider succeeds **before recording `CONFIRMED`**, the DB still shows `SENT`/`UNKNOWN` and reconciliation looks it up with the original key.

~~~mermaid
sequenceDiagram
    actor U as Client
    participant A as Orders API
    participant D as Orders DB + Outbox
    participant W as Worker
    participant P as Payment Provider
    participant R as Reconciler

    U->>A: POST /orders + Idempotency-Key K
    A->>D: TX: operation + effect intent + outbox
    D-->>A: COMMIT
    A-->>U: 202 Accepted + operation URI
    W->>D: Claim intent (lease)
    W->>P: Capture with provider key K-pay
    P-->>W: Succeeded, but response dropped
    Note over W: Timeout/crash; local result UNKNOWN
    R->>D: Poll due UNKNOWN intents
    R->>P: Lookup by K-pay / provider ref
    P-->>R: CONFIRMED + transaction ref
    R->>D: TX: evidence + update state + outbox
    U->>A: GET /operations/{id}
    A->>D: Read reconciled state
    A-->>U: 200 status SUCCEEDED
~~~

**Outboxes yield at-least-once delivery**, not internet-wide "exactly once." Workers, consumers, and provider calls still need idempotency and deduplication. When a provider supports neither idempotency nor reliable lookup, route risky indeterminate side effects to `NEEDS_REVIEW` instead of auto-retrying.

## 6. Reconciliation: Comparing "Desired" Against "Observed"

Every reconciliation run must establish:

- **Targets**: which effect intents have not reached a terminal state or carry conflicting evidence?
- **Sources of truth**: local DB, Payment Provider, Inventory Provider, or settlement reports?
- **Reliability**: does the lookup cover the right merchant/tenant, currency, amount, and date range, and does it have visibility lag?
- **Actions**: record success, retry with the **same key**, issue an independent compensation, wait longer, or open an incident?
- **Completion criteria**: what evidence suffices to transition to a final state, and under which business-rule version?

### 6.1. Four Observation Outcomes

| Lookup Outcome | Meaning | Default Decision |
|---|---|---|
| `CONFIRMED` | Provider confirms the effect executed, with matching reference/evidence | Persist evidence and advance workflow if other invariants pass |
| `FAILED_FINAL` | Provider guarantees the command was permanently rejected with no committed effect | Record failure; decide on alternative business retry or compensating earlier steps |
| `NOT_FOUND` | Effect not visible in query results yet | **Not proof** it did not occur; check indexing lag, lookup window, and provider guarantees |
| `UNKNOWN` | Lookup timed out, or data is conflicting/incomplete | Back off and re-query; escalate to manual review past threshold |

`NOT_FOUND` becomes strong proof of "did not happen" only when **the provider guarantees lookup completeness** after its visibility window, scoped to the right account and idempotency key within retention. Otherwise, treat it as uncertain.

### 6.2. Safe Decision Matrix

| Local State | External Evidence | Additional Conditions | Action |
|---|---|---|---|
| `UNKNOWN` | `CONFIRMED` | Reference/amount/currency/tenant match | Record `CONFIRMED`; advance workflow |
| `UNKNOWN` | `CONFIRMED` | Amount or merchant mismatches | **Halt automation**; file incident / fraud check |
| `UNKNOWN` | `FAILED_FINAL` | Provider guarantees zero side effect | Record failed; plan remaining compensations |
| `UNKNOWN` | `NOT_FOUND` | Within visibility window | Wait and re-check |
| `UNKNOWN` | `NOT_FOUND` | Complete lookup, same-key retry guaranteed, key still valid | May **retry same key** within budget |
| `UNKNOWN` | `NOT_FOUND` | Key expired or provider lacks idempotency guarantee | `NEEDS_REVIEW`; never mint a new key |
| `UNKNOWN` | `UNKNOWN` | Within max attempts/duration | Backoff + jitter; update `next_check_at` |
| `UNKNOWN` | `UNKNOWN` | Operational threshold exceeded | `NEEDS_REVIEW` + alert |
| `COMPENSATING` | Refund `UNKNOWN` | Unclear if refund processed | Query refund by **refund key**; do not send a second refund |
| `SUCCEEDED` | Late webhook says `PENDING` | Delayed / out-of-order event | Keep verified state; log event without regressing state blindly |

**Never decide solely from the lookup's HTTP status code.** If a provider returns 200 containing `status=PENDING`, the effect is still unconfirmed. When evidence conflicts (e.g., lookup says `CONFIRMED` while a webhook says `FAILED`), do not apply "last event wins": follow provider authority/sequence rules, re-query, and escalate to review if needed.

### 6.3. Controlled Reconciliation Algorithm

~~~text
reconcile(intent):
    assert intent is non-final or has an unresolved discrepancy
    if intent holds an active lease:
        skip or reschedule
    observation = provider.lookup(intent.providerAccount,
                                  intent.idempotencyKey,
                                  intent.providerReference)

    if observation == CONFIRMED and matches amount/currency/order:
        transaction: save evidence; update effect; enqueue next step
    else if observation == FAILED_FINAL guaranteed no effect:
        transaction: save evidence; schedule compensation if needed
    else if observation == NOT_FOUND:
        if visibilityWindowPassed AND lookupComplete
           AND sameKeyRetryGuaranteed AND keyStillValid:
            enqueue retry with SAME idempotency key
        else:
            set nextCheckAt or NEEDS_REVIEW
    else:
        backoff+jitter; escalate to NEEDS_REVIEW if budget spent

    audit every decision and piece of evidence
~~~

Lookups may require pagination or report aggregation because not every provider supports direct queries by idempotency key. If a provider has no lookup API, reconcile via webhooks or settlement/batch exports while reflecting their latency and completeness in SLAs. Never infer "not charged" from "no webhook received yet."

### 6.4. What Should Workers Scan?

Scan `SENT` intents past acknowledgment timeout, `UNKNOWN` intents past `next_check_at`, `PENDING` workflows exceeding SLA, unpublished outbox rows, and invariant violations. Complement this with **periodic full reconciliation** between internal ledgers and provider reports to catch transactions missing local intent records (due to legacy bugs or manual actions). That is a distinct class of discrepancy from queue retries.

On large tables, paginate stably with a cursor on `(updated_at, id)` or overlapping watermarks, **re-scanning recent time windows** to avoid missing late-arriving records. Advance `processed_until` watermarks only after all pages in the window checkpoint cleanly.

## 7. Choosing Between Forward Recovery and Compensation

Once partial side effects exist, remediation is a **business decision** with three paths:

1. **Forward recovery**: keep committed effects and finish remaining steps. E.g., payment is `CAPTURED` and reservation is `CONFIRMED`, only logistics submission failed; re-dispatch logistics using a stable key.
2. **Compensation**: intentionally trigger an offsetting side effect. E.g., stock cannot be reserved after payment was captured: create `REFUND_REQUESTED` with a dedicated refund idempotency key, marking `REFUNDED` once confirmed.
3. **Human review**: evidence is missing or contradictory, transactions have already settled, shipments cannot be intercepted, lookup/idempotency windows expired, or automated recovery risks financial loss.

| Effect Already Applied | Later Failing Step | Possible Remediation | Risks to Weigh |
|---|---|---|---|
| Stock reserved | Payment permanently declined | Release reservation by reservation ID/key | Reservation may already be expired or released |
| Payment **authorized** | Order cannot complete | Void/cancel authorization per provider contract | Hold may expire on its own; settlement state may shift |
| Payment **captured** | Unable to reserve stock | Refund using dedicated key | Refunds take time, incur fees, or can fail |
| Shipping label created | Order cancelled | Void label if carrier supports it | Voiding a label does not recall an already-collected parcel |
| Goods delivered | Payment reversed/charged back | Collections / customer support workflow | Delivery cannot be "undone" via HTTP |
| Email sent | Order cancelled | Send follow-up correction notice | Already-read emails cannot be retracted |

Compensation is its own **state machine**, not an unaudited `DELETE`. Refunds progress through `REQUESTED → SENT → UNKNOWN → CONFIRMED` or `FAILED_FINAL`; only once satisfied does the workflow end in `COMPENSATED`. An indeterminate refund undergoes the exact same reconciliation loop as the original charge.

### 7.1. Preventing Double Compensation

Enforce `UNIQUE (operation_id, logical_step)` for effects like `refund:paymentRef:v1`. Two workers spotting the same discrepancy can create at most **one logical refund intent**, sending the same idempotency key to the provider. Only create a `v2` intent after policy or authorized staff approves a genuinely distinct follow-up refund (e.g., an additional partial refund) with remaining balance checks and dedicated auditing. Never swap keys on worker retry.

## 8. REST API: Returning Progress for Long-Running Workflows

Running external side effects outside the HTTP request cannot guarantee completion before request timeouts. Expose an **operation** resource so clients can track progress and retry safely.

### 8.1. Creating an Order with `Idempotency-Key`

~~~http
POST /api/tenants/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer example-access-token
Content-Type: application/json
Idempotency-Key: order-create-7c8e

{
  "cartId": "cart-872",
  "currency": "VND",
  "totalAmount": 320000
}
~~~

On the server:

- Verify token, audience, scope, tenant membership, and order-creation permissions; validate `cartId`, amounts, and anti-price-tampering rules.
- Canonicalize the request and compute its fingerprint from published business fields; never trust client-supplied `totalAmount` to set charge amounts—compute pricing server-side.
- Enforce unique `(tenant, caller, kind, idempotencyKey)`. **Same key, same fingerprint** returns the existing operation. **Same key, different payload** returns `409 Conflict` (or contract-consistent code).
- Inside one transaction, create the operation, draft order, initial effect intent, and outbox row; return acknowledgment only after commit.
- Return final completion only with business evidence; when queued for execution, return `202 Accepted`.

Example post-commit response:

~~~http
HTTP/1.1 202 Accepted
Location: /api/tenants/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa/operations/11111111-1111-4111-8111-111111111111
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "11111111-1111-4111-8111-111111111111",
  "status": "ACCEPTED",
  "links": {
    "self": "/api/tenants/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa/operations/11111111-1111-4111-8111-111111111111"
  }
}
~~~

**202 confirms only that the server accepted the work**, not that external steps succeeded. Never return 202 unless the command/operation was **durably persisted**. If the service cannot persist work right now, return `503` per policy so the client can retry with the **same key**.

### 8.2. Tracking the Operation

~~~http
GET /api/tenants/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa/operations/11111111-1111-4111-8111-111111111111 HTTP/1.1
Host: api.example.test
Authorization: Bearer example-access-token
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "11111111-1111-4111-8111-111111111111",
  "status": "RECONCILING",
  "lastUpdatedAt": "2026-11-18T10:20:00Z",
  "nextCheckAt": "2026-11-18T10:21:00Z",
  "links": {
    "self": "/api/tenants/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa/operations/11111111-1111-4111-8111-111111111111"
  }
}
~~~

Clients see only public business statuses (`ACCEPTED`, `PROCESSING`, `RECONCILING`, `SUCCEEDED`, `COMPENSATED`, `NEEDS_REVIEW`), never provider tokens or other customers' details. `GET` returns `200` with status and order links once complete, as well as `200` while pending. HTTP `200` on polling **does not** mean the business workflow `SUCCEEDED`.

### 8.3. API Status Codes and Usage

| HTTP | Situation | Notes |
|---|---|---|
| `202 Accepted` | Command durably persisted; executing asynchronously | `Location` points to operation |
| `200 OK` | Operation GET, or same-key replay once outcome exists per contract | Business status is in JSON body |
| `201 Created` | Order resource created and committed per contract | Never interpret as "paid" without payment evidence |
| `400/422` | Invalid payload / business rule violated | Do not auto-retry identical request |
| `409 Conflict` | Same idempotency key with different fingerprint; conflicting state | Return consistent Problem Details |
| `401/403` | Unauthenticated / unauthorized | Never reveal another tenant's operations |
| `404` | Operation nonexistent or hidden per policy | Prevents BOLA across tenants/owners |
| `429` | Client polling/retrying above quota | Apply backoff / `Retry-After` if provided |
| `503` | API temporarily unable to accept or serve | Bounded retry using **same Idempotency-Key** |

Never turn a provider timeout into `201 PAID`, and do not return `500` instructing clients to submit a brand-new order. An idempotent request with the same key must let clients retrieve the result even when the initial response dropped.

**Cancelling operations:** `DELETE /operations/{id}` does not mean rolling back all external side effects. If cancellation is supported, define `POST /operations/{id}/cancellations` or an explicit command resource, validate current state, and document that cancellation may trigger compensation. `CANCEL_REQUESTED` is not `CANCELLED`.

## 9. Java/Spring Boot: Accepting Commands Safely

Examples use Java 17+, Spring Boot 3.x, Spring Security 6.x, and Spring Data JPA. They illustrate **transaction boundaries, idempotency, and reconciliation decisions**; entities, repositories, and provider adapters are project-specific. These snippets do not replace access-token validation, tenant isolation, or actual provider contracts.

### 9.1. Saving Operation + Outbox in One Transaction

~~~java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record CreateOrderRequest(String cartId, String currency) {}
record AcceptedOperation(UUID id, String status) {}

@Service
class OrderCommandService {
    private final IdentityPolicy identities;
    private final OperationRepository operations;
    private final OrderRepository orders;
    private final EffectRepository effects;
    private final OutboxRepository outbox;
    private final FingerprintService fingerprints;

    OrderCommandService(
        IdentityPolicy identities,
        OperationRepository operations,
        OrderRepository orders,
        EffectRepository effects,
        OutboxRepository outbox,
        FingerprintService fingerprints
    ) {
        this.identities = identities;
        this.operations = operations;
        this.orders = orders;
        this.effects = effects;
        this.outbox = outbox;
        this.fingerprints = fingerprints;
    }

    @Transactional
    AcceptedOperation accept(
        UUID tenantId, String verifiedIssuer, String verifiedSubject,
        String idemKey, CreateOrderRequest request
    ) {
        // Verify creation permission and tenant membership from verified principal.
        UUID actor = identities.requireActiveMemberWithCreatePermission(
            tenantId, verifiedIssuer, verifiedSubject);

        // Canonical fingerprint and server-side pricing.
        String requestHash = fingerprints.of(request, tenantId, actor);

        var existing = operations.findByTenantIdAndActorIdAndKindAndIdempotencyKey(
            tenantId, actor, "CREATE_ORDER", idemKey);
        if (existing.isPresent()) {
            Operation op = existing.get();
            if (!op.getRequestHash().equals(requestHash)) {
                throw new IdempotencyConflictException();
            }
            return new AcceptedOperation(op.getId(), op.getStatus());
        }

        Operation op = operations.save(Operation.accepted(
            tenantId, actor, idemKey, requestHash));

        Order order = orders.save(Order.draftFromServerPricing(
            tenantId, actor, request));

        EffectIntent reserve = effects.save(
            EffectIntent.stockReserve(op.getId(), tenantId, order.getId()));

        outbox.save(OutboxEvent.forEffect(reserve));
        return new AcceptedOperation(op.getId(), op.getStatus());
    }
}
~~~

Factories `Operation.accepted`, `Order.draftFromServerPricing`, `EffectIntent.stockReserve`, and repositories **represent the domain model**. In production, implement them with validation, request hashing, unique keys, and constraint handling.

**Race condition:** Two concurrent requests with the same key can both see "not found." The DB unique constraint is the final arbiter. If `save/flush` throws a unique violation inside the transaction, **do not keep querying inside the rollback-only transaction**. Catch outside the transaction boundary, read the committed operation in a fresh transaction, verify the fingerprint, and return the existing operation. Alternatively, use PostgreSQL `INSERT ... ON CONFLICT` with tested fingerprint checks. JVM-local `synchronized` blocks do not work across multiple pods.

### 9.2. HTTP Controller Returning Operation URI

~~~java
import java.net.URI;
import java.util.UUID;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/tenants/{tenantId}")
class OrderCommandController {
    private final OrderCommandService commands;

    OrderCommandController(OrderCommandService commands) {
        this.commands = commands;
    }

    @PostMapping("/orders")
    ResponseEntity<AcceptedOperation> create(
        @PathVariable UUID tenantId,
        @RequestHeader("Idempotency-Key") String idemKey,
        @AuthenticationPrincipal Jwt jwt,
        @RequestBody CreateOrderRequest request
    ) {
        AcceptedOperation op = commands.accept(
            tenantId, jwt.getIssuer().toString(), jwt.getSubject(),
            idemKey, request);

        URI uri = URI.create("/api/tenants/" + tenantId
            + "/operations/" + op.id());
        return ResponseEntity.accepted()
            .location(uri)
            .cacheControl(CacheControl.noStore())
            .body(op);
    }
}
~~~

Here the controller always returns `202` for persisted operations, including in-flight replays; if your contract returns 200 once finished, distinguish states accordingly. Validate `Idempotency-Key` length, allowed characters, and request size; this snippet shows the core flow. With Spring Security Resource Server, verify JWT signature, issuer, expiry, API audience, and `orders.write`; the service still checks tenant membership/roles per request and resource ownership. Never take `actorId` from the request body.

### 9.3. Workers Claim Effects Without Holding DB Transactions Across Network Calls

Workers can claim a batch via SQL:

~~~sql
SELECT id
FROM effect_intents
WHERE observed_state IN ('SENT', 'UNKNOWN')
  AND next_check_at IS NOT NULL
  AND next_check_at <= now()
ORDER BY next_check_at, id
FOR UPDATE SKIP LOCKED
LIMIT 50;
~~~

This query targets the **reconciler**: `SENT` means dispatched without final confirmation, and `UNKNOWN` means an indeterminate outcome; both wait until `next_check_at`. `PLANNED` intents are handled by the **outbox dispatcher** on initial dispatch with same-key idempotency and attempt tracking—never run `lookup` on `PLANNED` assuming it was already sent. For `SENT`, set `next_check_at` at dispatch time to catch missing acknowledgments.

**Run the `SELECT` and lease claim in the same short transaction.** `SKIP LOCKED` keeps workers from blocking on locked rows, yet locks last only until commit. If you commit and call the provider without saving lease ownership, another worker can pick up the same intent. Production needs `lease_owner`, `lease_until`, `attempt_count`, fencing/version checks, and expired-lease recovery.

~~~text
Transaction 1 (short):
  lock/claim due intents
  write leaseOwner, leaseUntil, version
  commit

Outside transaction:
  lookup provider / dispatch with same idempotency key

Transaction 2 (short):
  verify lease/version still valid
  persist attempt + evidence
  transition state or schedule nextCheckAt
  emit outbox if advancing to next step
  commit
~~~

Never hold DB locks across network calls lasting seconds or minutes. **Leases do not guarantee single invocation** if a worker crashes, times out, or loses its lease while the provider is still executing. Correctness relies on logical effect identity, stable idempotency keys, DB constraints, and conditional state updates.

Illustrative scheduler (components implemented against your real DB/provider):

~~~java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
class ReconciliationScheduler {
    private final ReconciliationQueue queue;
    private final ProviderObservationClient provider;
    private final EvidenceRecorder recorder;

    ReconciliationScheduler(
        ReconciliationQueue queue,
        ProviderObservationClient provider,
        EvidenceRecorder recorder
    ) {
        this.queue = queue;
        this.provider = provider;
        this.recorder = recorder;
    }

    @Scheduled(fixedDelay = 10_000)
    void reconcileDueIntents() {
        // claimBatch must commit the lease before returning.
        for (LeasedEffect effect : queue.claimBatch(50)) {
            try {
                ProviderObservation observation =
                    provider.lookup(effect.provider(),
                                    effect.idempotencyKey(),
                                    effect.providerReference());

                // recorder runs a transaction with optimistic
                // version/lease checks, saves evidence, and schedules next action.
                recorder.record(effect, observation);
            } catch (Exception transientError) {
                // Record observation error and schedule retry; do not mark FAILED_FINAL.
                recorder.deferWithBackoff(effect, transientError);
            }
        }
    }
}
~~~

Enable scheduling with `@EnableScheduling` in application config. `catch (Exception)` here prevents **dropping the rest of the batch**; production code should classify transient errors, configuration errors, security/credential errors, and non-retryable errors. Never swallow failures or mark success when `recorder` fails. If saving evidence fails, let the lease expire so the reconciler checks again rather than firing an uncontrolled new effect.

### 9.4. Pure Decision Function for Easy Testing

~~~java
enum ObservationStatus {
    CONFIRMED, FAILED_FINAL, NOT_FOUND, UNKNOWN
}

enum NextAction {
    ACCEPT_CONFIRMATION,
    RECORD_FINAL_FAILURE,
    RETRY_SAME_KEY,
    WAIT_AND_RECHECK,
    MANUAL_REVIEW
}

record Evidence(
    ObservationStatus status,
    boolean businessFieldsMatch,
    boolean lookupCompleteAfterVisibilityWindow
) {}

final class ReconciliationPolicy {
    static NextAction decide(
        Evidence evidence,
        boolean sameKeyRetryGuaranteed,
        boolean idempotencyKeyStillValid,
        boolean retryBudgetAvailable
    ) {
        return switch (evidence.status()) {
            case CONFIRMED -> evidence.businessFieldsMatch()
                ? NextAction.ACCEPT_CONFIRMATION
                : NextAction.MANUAL_REVIEW;
            case FAILED_FINAL -> NextAction.RECORD_FINAL_FAILURE;
            case NOT_FOUND -> {
                if (!idempotencyKeyStillValid) {
                    yield NextAction.MANUAL_REVIEW;
                }
                if (!evidence.lookupCompleteAfterVisibilityWindow()) {
                    yield NextAction.WAIT_AND_RECHECK;
                }
                boolean safeRetry =
                    sameKeyRetryGuaranteed
                    && retryBudgetAvailable;
                yield safeRetry
                    ? NextAction.RETRY_SAME_KEY
                    : NextAction.MANUAL_REVIEW;
            }
            case UNKNOWN -> retryBudgetAvailable
                ? NextAction.WAIT_AND_RECHECK
                : NextAction.MANUAL_REVIEW;
        };
    }
}
~~~

This is an **illustrative pure policy**: `WAIT_AND_RECHECK` applies only within SLA; the orchestrator must escalate to `MANUAL_REVIEW` when trustworthy evidence cannot be obtained or deadlines expire. When the key has expired and lookup returns `NOT_FOUND`, the policy moves straight to `MANUAL_REVIEW` rather than retrying with a new key. `FAILED_FINAL` requires authoritative provider proof, never inference from timeouts. Moving the overall workflow to `SUCCEEDED` or `COMPENSATED` depends on **all effects**, not just a single `Evidence` instance.

## 10. Webhooks, Outboxes, and Late Events

Payment Provider may send a `payment.succeeded` webhook right while a worker thinks the HTTP call timed out. Both the reconciler and the webhook consumer can end up updating the same effect.

Design rules:

- **Verify webhooks**: signature, secret/key rotation, timestamp/replay window, and merchant/tenant mapping; never trust unauthenticated callbacks.
- **Deduplicate**: persist the provider event ID in a DB inbox with a unique constraint inside the transaction; ACK duplicate events cleanly without re-running business logic.
- **Do not infer order from arrival time**: a `PENDING` event arriving after `CAPTURED` must never downgrade state merely because it arrived late. Use provider sequence/version numbers when available, or query authoritative state.
- **Persist evidence before deciding**: save event type, transaction ref, amount/currency, timestamp, and digest/evidence; omit sensitive card data.
- **Idempotent transitions**: update DB rows with `WHERE version=?` or short locks, advancing only from valid states; emit outbox events for the next step at most once.
- **Conflict handling**: if a webhook reports `FAILED` while a subsequent lookup confirms `CAPTURED`, retain both pieces of evidence and escalate to review per provider reliability/semantics.

An outbox publisher can emit `PaymentCaptured` twice; the warehouse consumer needs its own inbox/deduplication or business key lock so it never ships twice. Likewise, never claim "Kafka exactly-once" prevents duplicate REST calls to Payment Provider: external calls still require stable idempotency keys and reconciliation.

## 11. Backoff, Retry Budgets, and Avoiding Retry Storms

Polling `UNKNOWN` intents too aggressively triggers provider rate limits and slows recovery. Use `next_check_at`, exponential backoff with full jitter, max attempts, and overall time budgets:

~~~text
base = 5 seconds
cap = 15 minutes
upper = min(cap, base * 2^attempt)
delay = random(0, upper)
nextCheckAt = now + max(providerRetryAfter, delay)
~~~

- If the provider returns `429` or `503` with a valid `Retry-After`, **never send again earlier** than advised; add jitter past that boundary.
- When provider lookups lag or time out, enforce per-attempt timeouts and total SLA deadlines rather than queueing indefinitely.
- Once budget is spent, escalate to `NEEDS_REVIEW`/dead-letter with an assigned owner—**never discard the effect intent**.
- If the provider does not guarantee same-key retries across a long enough window, stop automation after key expiry and switch to settlement reports, support lookups, or manual reconciliation.
- Bound concurrency per provider, merchant, and tenant so thousands of `UNKNOWN` intents never starve live order creation.
- Apply circuit breakers to failing provider lookups, noting that an open breaker does not prove an effect failed.

With money movement, "retry until errors stop" is unsafe. You must know **whether the retry is idempotent**, whether keys survive restarts, and whether an earlier attempt's outcome may still materialize.

## 12. Periodic Reconciliation Against External Reports

Not every mismatch starts with a clean `UNKNOWN` intent. A payment can succeed **without any matching row in Orders DB** due to a bug, manual console action, or migration glitch. Run **two-way reconciliation**:

- **Internal → External:** every `CONFIRMED` intent must have a valid provider transaction; every `UNKNOWN` must have an active resolution path; no order is `SUCCEEDED` without evidence.
- **External → Internal:** every provider transaction within the merchant/tenant/date scope must link to an operation/order or enter **unmatched external transactions** for investigation.

End-of-day settlement reconciliation example:

| Provider Transaction | Orders DB | Finding | Action |
|---|---|---|---|
| PAY-101 captured 320,000 VND | Order 101 paid, amount matches | Reconciled | Save reconciliation checkpoint |
| PAY-102 captured 450,000 VND | Order 102 `UNKNOWN` | Missing evidence update | Attach evidence; advance workflow if invariants hold |
| PAY-103 captured 500,000 VND | No order found | Orphan transaction | Quarantine / manual review; do not auto-refund |
| PAY-104 absent | Order 104 marked `PAID` | DB claims success without evidence | Halt fulfillment; investigate provider/lookup lag |
| PAY-105 refunded | Order 105 `REFUND_UNKNOWN` | Remediation completed | Record refund `CONFIRMED`; evaluate `COMPENSATED` |

Reconciliation must verify **amount, currency, merchant account, payment method/provider reference, settlement status, tenant, and order**. Matching solely on `orderId` metadata risks collisions or spoofing; anchor on unique provider transaction IDs when available. Financial report reconciliation also involves timezones, settlement dates, fees, partial captures, partial refunds, chargebacks, and rounding—never compare gross sums casually and assume zero discrepancies.

At scale: partition by date/merchant, persist watermarks/checkpoints safely, re-scan an overlap window for late-settling items, log record counts read/processed, and mark a batch `COMPLETED` only after saving the checkpoint. Track age, risk tier, owner, and resolution plan for every unmatched item.

## 13. Security, Authorization, and Auditability

Reconciliation touches multiple systems and sometimes triggers **refunds or releases**, making its APIs and jobs high-privilege surfaces.

- **Tenant isolation:** operations, intents, evidence, reports, and lookup logs must bind to a single tenant. Background workers lacking an HTTP principal need a verified service identity, tenant context, and scoped provider account credentials.
- **Least privilege:** separate read-only lookup credentials from capture/refund credentials where supported; manual overrides require role-based authorization and optionally dual approval.
- **Authenticated evidence:** verify webhook signatures; accept provider references only from trusted adapters; never allow callers to set `PAID` via `PATCH /orders`.
- **Append-only audit trail:** record actor/service, reason, operation ID, effect ID, decision, evidence source, timestamp, and outcome; manual edits must store before/after state and approver.
- **Redact sensitive fields:** never store raw access tokens, API keys, card numbers, CVVs, or PII-heavy provider payloads in traces/logs; use masked references and access-controlled logs.
- **Prevent parallel execution:** unique keys, leases, optimistic locking, and idempotency stop two workers from issuing duplicate logical captures or refunds.
- **Protect manual overrides:** verify latest state and version before applying manual fixes so an operator does not overwrite an update just committed by the reconciler.

### 13.1. HTTP Statuses and Securing Tracking Endpoints

`GET /operations/{id}` must verify the caller belongs to the right tenant and is authorized to view that operation. Never rely on unguessable UUIDs as access control. Return `404` to hide other tenants' operations. Basic status reads should not expose raw payment-provider references or dispute details unless the caller's role permits it.

Admin endpoints like `POST /operations/{id}/reconcile` or `POST /remediations` require separate privileges, idempotency keys, and rate/replay guards so normal users cannot force unlimited provider calls. You may allow users to request a "status refresh," letting the worker decide per policy and budget rather than turning the endpoint into an unbounded proxy to the provider.

## 14. Observability and Reconciliation SLOs

A workflow can keep returning `202` with zero HTTP errors while **never finishing**. Metrics must track convergence quality, not just 2xx rates.

| Metric / Telemetry | Meaning |
|---|---|
| `operations_inflight` by workflow/status | Orders currently pending or reconciling |
| `effect_unknown_total` and oldest `UNKNOWN` age | Unresolved ambiguity across the system |
| `reconciliation_backlog`, `oldest_due_age` | Whether reconcilers are falling behind |
| `reconciliation_attempts_total` by result/source | Lookup success/failure and retry churn |
| `reconciliation_resolution_latency` p50/p95/p99 | Time from `UNKNOWN` to verified state |
| `unmatched_provider_transactions` | External transactions lacking internal links |
| `compensation_requested/confirmed/failed` | Reliability of remediation flows |
| `idempotency_conflict_total` | Clients reusing keys with altered bodies or broken key generation |
| `inbox_duplicate_total` / `outbox_lag` | Duplicate deliveries or message-publish delays |
| `manual_review_age` | Open cases exceeding SLA |
| `provider_429/503/timeout` | Provider congestion signals for tuning backoff |

Never put `orderId`/`userId` into high-cardinality Prometheus labels; stick to route templates, providers, statuses, tenant tiers, and error classes, keeping correlation IDs in access-controlled traces/logs. Define SLOs such as "99.9% of non-exception operations reach a terminal state within 10 minutes," alongside separate SLAs for `UNKNOWN`/`NEEDS_REVIEW` and longer settlement windows where money movement is asynchronous.

**Critical alerts:** `UNKNOWN` on captured payments past threshold; `REFUND_UNKNOWN` past SLA; unmatched external payments; multiple logical capture/refund attempts; stale outboxes; expired leases piling up; amount mismatches; and spikes in `NEEDS_REVIEW`. Never judge a worker "healthy" merely because the scheduled job finished without throwing.

## 15. Testing: Injecting Faults at Every Boundary

Happy-path unit tests cannot prove recovery. Build a **fake provider able to persist effects while intentionally dropping responses**, or use a provider sandbox with real idempotency contracts. Use Testcontainers PostgreSQL when verifying unique constraints, transactions, outboxes, and lease locks; mocks do not reproduce real lock contention.

### 15.1. Fault and Invariant Matrix

| Scenario | Initial Observation | Expected State After Reconciliation |
|---|---|---|
| Orders DB rolls back **before** writing outbox | No durable operation | Provider never called; client retry with same key creates valid operation |
| Outbox commits; publisher crashes before send | Operation + outbox waiting | Next publisher run dispatches; no lost command |
| Provider succeeds; response dropped | Effect `UNKNOWN` | Lookup returns `CONFIRMED`; zero duplicate captures |
| Provider rejects finally after stock reserved | `FAILED_FINAL` + reservation confirmed | Release reservation issued with its own key and verified |
| Payment capture succeeds; stock reservation fails | Captured + stock failed | Refund or forward recovery per policy, with audit trail |
| Refund succeeds; response dropped | Refund `UNKNOWN` | Lookup confirms refund; zero duplicate refunds |
| Same webhook delivered 3 times | Duplicate event ID | Inbox deduplicates; state transitions once |
| `PENDING` webhook arrives after `CAPTURED` | Out-of-order event | Confirmed state never regresses without authoritative proof |
| Provider lookup returns `NOT_FOUND` within indexing window | Transaction not yet visible | Waits; never retries with a new key |
| Provider key expired and outcome uncertain | `UNKNOWN` past retention | `NEEDS_REVIEW`; automated duplicate effects blocked |
| Two workers claim on lease expiration | Risk of duplicate call | Same-key provider idempotency + lease/fencing yield one logical effect |
| Client retries POST with same key and body | Replay | Same operation ID; no second order |
| Client retries same key with different body | Conflict | 409; original operation untouched |
| Tenant B guesses Tenant A's operation ID | Cross-tenant request | 403/404 per policy; no evidence leaked |
| Repeated provider timeouts / 429 / 503 | Lookup `UNKNOWN` | Backoff/jitter applied; no retry storm |
| Worker receives response then fails saving evidence | State stays `UNKNOWN` | Next lookup converges without generating a new key |

**Strict test assertion:** count **actual side effects inside the fake provider**, not just HTTP request counts. Two identical HTTP requests deduplicated by the provider are fine; what must hold is **one logical capture** and accurate final state.

### 15.2. Unit Tests for Reconciliation Decisions

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class ReconciliationPolicyTest {
    @Test
    void confirmedEvidenceCompletesEffect() {
        Evidence ev = new Evidence(
            ObservationStatus.CONFIRMED, true, false);
        assertEquals(
            NextAction.ACCEPT_CONFIRMATION,
            ReconciliationPolicy.decide(ev, false, false, false));
    }

    @Test
    void mismatchRequiresReview() {
        Evidence ev = new Evidence(
            ObservationStatus.CONFIRMED, false, true);
        assertEquals(
            NextAction.MANUAL_REVIEW,
            ReconciliationPolicy.decide(ev, true, true, true));
    }

    @Test
    void notFoundBeforeVisibilityWindowMustNotRetry() {
        Evidence ev = new Evidence(
            ObservationStatus.NOT_FOUND, false, false);
        assertEquals(
            NextAction.WAIT_AND_RECHECK,
            ReconciliationPolicy.decide(ev, true, true, true));
    }

    @Test
    void notFoundWithCompleteLookupAndValidSameKeyCanRetry() {
        Evidence ev = new Evidence(
            ObservationStatus.NOT_FOUND, false, true);
        assertEquals(
            NextAction.RETRY_SAME_KEY,
            ReconciliationPolicy.decide(ev, true, true, true));
    }

    @Test
    void expiredKeyMustNotTriggerAutomaticRetry() {
        Evidence ev = new Evidence(
            ObservationStatus.NOT_FOUND, false, true);
        assertEquals(
            NextAction.MANUAL_REVIEW,
            ReconciliationPolicy.decide(ev, true, false, true));
    }
}
~~~

This suite verifies the **pure policy**; also test orchestration escalating `WAIT_AND_RECHECK` to `MANUAL_REVIEW` past SLA, DB state transitions, and zero duplicate refunds.

### 15.3. MockMvc and HTTP Contracts

Example assuming `@SpringBootTest`, `@AutoConfigureMockMvc`, test DB seeding, and Spring Security `jwt()`:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderOperationHttpTest {
    @Autowired MockMvc mvc;

    @Test
    void acceptedRequestReturnsOperationUri() throws Exception {
        UUID tenantId = UUID.fromString(
            "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa");

        mvc.perform(post("/api/tenants/{t}/orders", tenantId)
                .header("Idempotency-Key", "test-create-123")
                .contentType("application/json")
                .content("{\"cartId\":\"cart-872\",\"currency\":\"VND\"}")
                .with(jwt()
                    .jwt(j -> j.issuer("https://login.example.test")
                               .subject("test-sub"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders.write"))))
            .andExpect(status().isAccepted())
            .andExpect(header().exists("Location"));
    }
}
~~~

Real tests require tenant memberships, server-side pricing, cart fixtures, and repositories, so this is a **test skeleton**. `jwt()` mocks the principal only; add integration tests with a real decoder to test signatures, issuers, audiences, and expiry. Also test cross-tenant operation GET returning 403/404, same-key replay returning the same ID, and key + altered payload returning 409.

### 15.4. Ordered Fault-Injection Sequence

An effective fault-injection suite tests:

1. Crash before committing operation/outbox.
2. Crash after outbox commit before sending command.
3. Provider **commits the side effect**, then drops the connection before the server receives the response.
4. Crash after provider returns success **before local DB records evidence**.
5. Replay webhooks and outbox events, and deliver events out of order.
6. Simulate early `NOT_FOUND` followed by `CONFIRMED` after the visibility window.
7. Expire idempotency key TTL, induce a discrepancy, and verify manual review escalation.
8. Trigger dual workers, lease expiration, revoked membership, and an `UNKNOWN` refund.
9. Run full reconciliation against a settlement report containing an orphan transaction.
10. Assert zero duplicate captures/refunds, explainable states on all operations, and alerts fired where expected.

Never load-test against production providers. Build a fake adapter exposing `effectCount`, `lookupByKey`, and controllable delays/dropped responses, running Spring/Testcontainers integration tests in CI or staging.

## 16. Hands-on Exercises

### Exercise 1 — State Machine for an `UNKNOWN` Payment

Order `O-101` reserved inventory `R-55`. Orders Service called capture with key `CAP-O101-1`; the provider captured 320,000 VND, but the response dropped. The DB holds `PAYMENT_UNKNOWN`.

Propose the states, minimal evidence table, lookup query, and decision when the provider returns: (a) `CONFIRMED` matching amount; (b) `NOT_FOUND` with a 2-minute index lag; (c) `CONFIRMED` for the wrong merchant; (d) no lookup API and an expired key. Identify when issuing a new capture command is allowed.

**Hint:** (a) save evidence and continue; (b) wait; (c) manual review; (d) manual review. Never issue a new capture while `UNKNOWN`.

### Exercise 2 — Forward Recovery or Refund?

Order `O-102` captured payment successfully, yet Inventory Service reported `FAILED_FINAL`. Compare **forward recovery** (sourcing stock from another warehouse) with **compensation** (refund), proposing business decision rules, refund states, verification, and auditing. Handle the case where the refund call times out after the provider already refunded.

**Pass criteria:** Refund is its own effect with a stable key; `COMPENSATED` requires refund confirmation; "refund sent" is never treated as "refunded."

### Exercise 3 — Concurrent Requests with the Same `Idempotency-Key`

Two pods simultaneously receive `POST /orders` with identical tenant/user/key. Both read the DB, see no operation, and both attempt `INSERT`.

Propose the unique constraint, the exact exception-handling boundary outside the failed transaction, post-race operation lookup, and request hash comparison. Write a test sending 20 concurrent requests with the same key, verifying **one order** and **one logical effect intent**.

**Pass criteria:** No single-JVM lock dependency; returns the same operation ID for matching bodies and 409 for mismatches.

### Exercise 4 — End-of-Day Report Reconciliation

Provider reports `PAY-201`, `PAY-202`, and `PAY-203`; DB has matching `PAY-201`, `PAY-202` in `UNKNOWN`, and no operation for `PAY-203`. Design two-way batch reconciliation, watermarks/checkpoints, overlap windows, a discrepancy table, and handling for unmatched transactions.

**Pass criteria:** Does more than scan `UNKNOWN` intents; detects external transactions lacking local records and never auto-refunds an unattributed payment.

### Exercise 5 — Fault-Injection Test

Build a fake Payment Provider supporting idempotency keys and lookups. Have it record `CAPTURED` while the client adapter throws a timeout. The worker retries with the same key and reconciliation confirms it.

**Pass criteria:** `provider.captureCountForLogicalKey == 1`, order transitions to `PAID` only with matching evidence, status endpoint does not prematurely report success, and duplicate webhooks plus outbox replays are tested.

### Exercise 6 — Safe Manual Review Workflow

A refund remains `UNKNOWN` for over 24 hours; the provider lacks lookups and the key expired. Design the review ticket, visible evidence fields, approval permissions, state-reset actions, and safeguards preventing automated workers from racing with an operator's decision.

**Pass criteria:** Never blind-refunds again; tickets track owner/SLA, version checks, append-only audits, settlement report cross-checks, and customer communication per policy.

## 17. Self-Check and Reference Materials

1. **Does a Payment timeout mean the customer was not charged?** No; the accurate state is `UNKNOWN` until verified with evidence.
2. **Does a DB rollback undo a provider capture?** No; external side effects live outside the local transaction.
3. **Does an outbox guarantee system-wide "exactly once"?** No; publishers may redeliver, requiring consumer/provider idempotency and reconciliation.
4. **Why is `NOT_FOUND` insufficient to retry immediately?** Lookups can lag, be mis-scoped, or fall outside retention windows.
5. **Can a refund be treated as a rollback?** No; it is a new effect requiring its own state, key, and evidence.
6. **When is `202` appropriate?** When the command is durably accepted for deferred execution without committing to the final outcome yet.
7. **Why must `GET` operations verify tenant/owner?** Operations expose statuses and side-effect trails tied to user data.
8. **When should an intent move to `NEEDS_REVIEW`?** When safe automated verification/retry is exhausted, evidence conflicts, or SLA is breached.
9. **How do you prevent double captures after a crash?** Stable logical keys, provider idempotency, key/reference lookups, unique intents, and reconciliation.
10. **How does daily reconciliation differ from `UNKNOWN` workers?** It also catches external transactions missing local records, amount mismatches, and late settlement updates.

References for implementation:

- **RFC 9110 — HTTP Semantics:** `202`, `409`, `503`, and HTTP status semantics — https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs:** structured error payloads — https://www.rfc-editor.org/rfc/rfc9457
- **RFC 9111 — HTTP Caching:** caching rules for operation/private responses — https://www.rfc-editor.org/rfc/rfc9111
- **Spring Framework — Transaction Management:** local transactions, commit boundaries, and exceptions — https://docs.spring.io/spring-framework/reference/data-access/transaction.html
- **Spring Security — OAuth2 Resource Server:** verifying access tokens before accessing operations — https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html
- **PostgreSQL — Explicit Locking:** `FOR UPDATE SKIP LOCKED`, locks, and concurrency — https://www.postgresql.org/docs/current/explicit-locking.html
- **Microservices.io — Transactional Outbox Pattern:** combining DB mutations and message intent — https://microservices.io/patterns/data/transactional-outbox
- **Microservices.io — Saga Pattern:** step coordination and compensation — https://microservices.io/patterns/data/saga.html
- **Provider-specific idempotency/webhook/lookup documentation:** always verify key scopes, TTLs, visibility lag, and capture/refund semantics for each provider.

**Core takeaway:** After partial side effects, an **unknown** outcome must be modeled as a first-class state. Systems should record **intent → attempt → evidence → remediation decision**, reconcile against sources of truth with explicit trust boundaries, and issue follow-up side effects only when business invariants are proven. Safe remediation requires state machines, idempotency, retry budgets, audit trails, and clean manual escalation paths.
