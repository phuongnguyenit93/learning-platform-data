# Idempotency of Distributed Operations

## Learning Objectives

After this lesson, learners can:

1. Explain **idempotency** in distributed operations and distinguish safe repeatability from assuming the network, message broker, or client sends requests only once.
2. Identify retry, timeout, duplicate message, parallel processing, and lost-response scenarios that can create duplicate business effects.
3. Design API contracts covering idempotency keys, subject scoping, request fingerprints, retention periods, and state-based response handling.
4. Combine unique constraints, transactions, transactional outbox, idempotent consumers, and external-system reconciliation to protect steps with side effects.
5. Build authorization checks, anti-replay controls, resource limits, and sensitive-data protections aligned with secure design principles.
6. Test realistic failure conditions and prove key business invariants rather than merely seeing the API return success codes.

## 1. The Problem: Networks Do Not Tell You Whether an Operation Happened

A customer clicks **Pay** for an order of 850,000 VND. The client sends `POST /payments`. The server calls the payment provider, the charge is recorded, yet the server-to-client connection drops right before returning the response. The client only sees a timeout, so it retries.

If every received request creates a new payment transaction, the customer can be charged twice. If the system "prevents retries" by always returning an error without persisting state, the customer cannot tell whether payment succeeded. In distributed systems, **a timeout proves only that the waiting party did not receive a response on time**; it never proves the side effect did not occur.

**Idempotency** is the property that re-executing a logical operation with the same identifier and parameters produces the business effect of executing it once, within a **clearly defined scope and timeframe**. For example, creating *one* payment for one purchase intent still records only one transaction, even if the client resends the request or the message broker delivers the event multiple times.

This topic is part of **Secure distributed composition** in the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module: when combining multiple services, preserve security and business invariants across trust boundaries using least privilege, secure defaults, defense in depth, attack surface reduction, and fail-safe error handling.

### 1.1. Think in Terms of Effects, Not Just Requests

For a state operation `F` and input `x`, idempotency is conceptually expressed as:

```text
F(F(state, x), x) = F(state, x)
```

That is, repeating the same valid action produces no additional unintended effect. This is a conceptual model; in practice, timestamps, logs, read counts, and HTTP responses may differ. What must usually be guaranteed is **not duplicating business side effects** such as charging money, creating orders, granting permissions, or shipping items.

Examples:

| Operation | Naturally idempotent in effect? | Condition |
| --- | --- | --- |
| Set order status to `CANCELLED` | Yes | Repeating the same request does not trigger a new refund |
| Assign `viewer` role to someone who already holds it | Yes | Does not create extra permission rows or independent side effects |
| "Add 100 points" | Not naturally | Needs a business identifier for the award event and deduplication |
| "Create 850,000 VND payment" | Not naturally | Needs stable keys, persisted transaction state, and provider contract |
| Send notification email | May need dedicated controls | Do not send two emails for one event if business requires once |
| Write logs/audits per retry attempt | May record multiple attempt entries | Ensure audits distinguish retry attempts from the single side effect |

Not every visually similar repeated operation is a duplicate. A customer can legitimately buy two independent orders for the exact same amount. **Identical parameters do not automatically mean identical business intent**; the system needs an identifier for the *same logical operation*, such as a `client_operation_id` or properly reused idempotency key.

### 1.2. Distinguishing From HTTP Method Semantics

Methods like `GET` (safe per HTTP semantics), `PUT`, and `DELETE` (idempotent in intended effect) carry standard conventions. Calling `DELETE` twice may return `204` first and `404` second while preserving the deleted state. `POST` is not idempotent by default, yet **can be designed** as a safe repeatable operation using identifiers and result-persistence rules.

Never interpret "idempotent" as permission to skip authentication/authorization on retries. Every invocation must undergo appropriate checks at request time.

## 2. Why Do Duplicates Occur in Distributed Systems?

### 2.1. Multiple Legitimate Sources of Repetition

- **Client retries:** user double-clicks, browser resends on timeout, mobile SDK retries after signal loss.
- **Load balancers / reverse proxies:** some layers retry failed connections; misconfigured side-effect awareness causes risk.
- **At-least-once message brokers:** brokers redeliver messages if consumers crash pre-ack or acks drop.
- **Workers and schedulers:** jobs rerun after restarts, expired leases, two workers claiming a task, or overlapping schedules.
- **Late / out-of-order events:** a `cancel` command or stale status event arrives after a newer command.
- **External systems:** providers finish processing yet return late or time out, leaving callers uncertain.
- **Manual user resubmission:** reopening an app and retrying an old action unaware it already finished.

A solid design **accepts retries and duplicates** on the wire, then ensures business outcomes stay correct. Trying to "guarantee zero duplicate messages" at one layer does not replace end-to-end protection.

### 2.2. At-Most-Once, At-Least-Once, and "Exactly-Once"

| Model | Typical meaning | Additional design needed |
| --- | --- | --- |
| **At-most-once delivery** | System tries never to deliver more than once | Operations can be lost on network or process failures |
| **At-least-once delivery** | Retries boost delivery likelihood; messages may duplicate | Consumers must handle duplicates safely |
| **Scoped exactly-once** | A platform may provide specific guarantees for its own logs/state or transactions | Does not extend automatically to other DBs, emails, payments, or third parties |

A broker advertising "exactly once" does not mean **"write to database A and charge at provider B"** commits atomically across both systems. End-to-end correctness requires identifying transaction boundaries and external side effects, combining unique constraints, business states, provider idempotency, and reconciliation.

## 3. Scoping Operations and Safety Invariants

### 3.1. Payment Flow Diagram

```mermaid
flowchart LR
    U["Client"] --> G["API gateway"]
    G --> P["Payment API"]
    P --> DB[("Operation + payment DB")]
    P --> O[("Transactional outbox")]
    O --> B[("Message broker")]
    B --> W["Payment worker"]
    W --> X["Payment provider"]
    W --> DB
    X -. "Timeout / unknown outcome" .-> W
```

The system must protect **client → API**, **API → database/outbox**, **broker → consumer**, and **worker → provider**. Each boundary has distinct retry mechanics; an API key alone cannot protect the worker if the worker creates a fresh side effect per received message.

### 3.2. Write Business Invariants Before Writing Code

Example for payments:

1. A valid `payment_intent_id` is created for **one** authenticated, authorized payment intent.
2. Within that operation's scope, the system records **at most one successful payment outcome** per business contract.
3. Requests sharing a key yet differing in payload must never silently reuse results or run as a different operation.
4. Consumers perform only valid state transitions; stale, duplicate, or wrong-subject events cannot override newer decisions.
5. Unknown provider states are recorded as **needs verification**, never guessed as failures to trigger a new charge.
6. Every step reading/returning payment details still checks the current account/tenant's permissions.
7. Sufficient audit records exist to link attempts to the single side effect without logging secrets or card data.

Never use idempotency keys as proof the caller is authorized to access a payment. A key is **an operation identifier**, not an authentication credential.

### 3.3. Trust Boundaries and Untrusted Inputs

| Entry point | Threat | Mandatory control |
| --- | --- | --- |
| HTTP header `Idempotency-Key` | Intentional collisions, oversized strings, guessing, cross-account use | Format/length validation, scope to verified identity, quotas, payload binding |
| HTTP body | Caller alters amount or target while reusing an old key | Canonical request fingerprint, validation, and authorization |
| Broker message | Duplicates, delays, altered metadata, wrong tenant | Consumer verifies origin, schema, operation ID, and state transition validity |
| Provider outcomes | Timeouts, error responses, duplicate or forged webhooks | Webhook origin verification, idempotent processing, reconciliation by transaction ref |
| Caches / distributed locks | Races, expired leases, stale state | Unique constraints/transactions at the authoritative store |
| Data stores / audits | Duplicate rows, key leaks, missing query authz | Unique constraints, RBAC, TTL/retention, and bounded traces |

## 4. Idempotency Contracts in HTTP APIs

### 4.1. Defining What a Key Means

The client app generates an **unpredictable key** when a user starts a logical action and reuses that exact key across all retries of that action. Starting a **new action** requires a new key. Example:

```http
POST /v1/payments
Authorization: Bearer <access-token>
Idempotency-Key: 9e4c8d4a-16df-4c97-a8bc-311a83b7f8d6
Content-Type: application/json

{
  "order_id": "ord_demo_042",
  "amount_minor": 850000,
  "currency": "VND"
}
```

The key format here is illustrative. If using UUIDs, generate them with proper randomness; any identifier with sufficient entropy works. Never put real tokens into docs, logs, or examples.

Contracts must specify:

- **Scope:** bound to verified tenant/subject, operation type, and resource if needed; never use a global key table serving data across accounts.
- **Immutable parameters:** same key must match the same logical payload. Compute fingerprints over **validated/canonicalized representations**, independent of JSON key order or insignificant whitespace.
- **Repeated outcomes:** succeeded requests can retrieve current status and resource ID; servers may return the saved response if policy permits.
- **In progress:** retries while executing receive an explicit status, e.g., `202 Accepted` with lookup URL or `409 Conflict` with contract-compliant retry guidance.
- **Different payload:** same key changing `amount_minor`, `currency`, or `order_id` must be rejected—never pick one payload arbitrarily.
- **Retention / expiry:** retain records longer than retry windows and provider reconciliation windows; state how post-expiry key reuse behaves.
- **Limits:** key length, key creation rate, permissions, and protections against request floods or unbounded storage.
- **Security:** authentication, authorization, and data-exposure bounds apply equally to initial and retried requests.

### 4.2. Reference Response Matrix

| Situation | Reference server behavior | Why |
| --- | --- | --- |
| New valid key, valid payload | Create durable operation and return `201` or `202` per contract | Exactly one business intent |
| Retry same key/payload while running | Return `PROCESSING`/status URL or transient conflict | Avoid starting a second side effect |
| Retry same key/payload after success | Return stable result or current permitted resource view | Helps client resolve timeouts |
| Same key, different payload | `409 Conflict` or equivalent contract error; do not execute anew | Prevent intent ambiguity |
| Key belonging to another tenant/subject | Never return other owner's data; check separate scope/authz | Prevent cross-tenant leaks |
| Expired key | Follow predefined policy; can reject and require querying original operation | Avoid new side effects when prior outcome unclear |
| Permanently failed operation | Return repeatable failure outcome; new attempts require new intent | Keep retries distinct from new commands |
| Unknown provider outcome | Return `PENDING_RECONCILIATION` or equivalent state | Never guess failure and re-charge |

HTTP codes are examples; what matters is a **consistent contract** where clients know when to retry, when to poll, and when a new action is needed. HTTP `409` alone does not replace informing clients of current status.

### 4.3. Distinguishing Idempotency From Security Anti-Replay

A business-idempotent endpoint can still be abused if attackers repeatedly probe the same key to infer status, generate load, or enumerate transaction existence. For sensitive functions:

- Fully authenticate **every** request, even when reading cached responses.
- Check resource access permissions when returning results; never leak cached data after callers lose rights.
- Bound key sizes, request rates, new-key counts, and record lifetimes.
- Never treat raw keys as bearer tokens letting anyone read outcomes; keys do not replace authorization.
- For OTP/challenge-confirmed actions, define challenge validity and valid retry rules so expired challenges cannot **initiate new tasks**.

Idempotency mitigates duplicate execution. **Anti-replay, freshness, and authorization** remain separate necessary controls; never conflate them.

## 5. State Store: One Operation, One Authoritative Decision

### 5.1. Using Unique Constraints to Arbitrate Races

In multi-instance systems, two requests can arrive concurrently before caches update. "Check if key exists, then insert" patterns fail under concurrent races.

Enforce a **unique constraint at the authoritative store**, such as a composite key:

```text
UNIQUE (tenant_id, authenticated_subject_id, operation_type, idempotency_key)
```

Depending on business rules, scope may bind to account/tenant rather than individual user, yet permission and intent semantics must stay consistent. If users switch devices or a service retries on their behalf, the contract must clarify how valid principals share access to an operation. Never rely on self-asserted `subject_id` in request bodies.

Persist at minimum:

| Field | Purpose |
| --- | --- |
| `operation_id` | Stable internal identifier across hops |
| `tenant_id`, `subject_id`, `operation_type`, `idempotency_key` | Deduplication scope, trust-boundary isolation |
| `request_fingerprint` | Detects same key with differing request |
| `status` and `revision` | Manages retries, concurrency, and update order |
| `business_resource_id` | Links to unique payment/order/task |
| `provider_reference` (when needed) | Reconciles outcomes with external systems |
| `created_at`, `updated_at`, `expires_at` | Retry windows, retention, and cleanup |
| `error_code` / normalized result | Returns controlled outcomes to clients |

Fingerprints serve to **compare requests**, not anonymize them. If payloads contain guessable or sensitive fields, compute fingerprints over canonicalized inputs and restrict storage/read access; use keyed HMACs when probing via fingerprints is a concern. Never store raw sensitive payloads and secrets in idempotency tables just for debugging.

### 5.2. State Machine With Clear Transitions

```mermaid
stateDiagram-v2
    [*] --> RECEIVED: Accept key + payload
    RECEIVED --> PROCESSING: Worker claims task
    PROCESSING --> SUCCEEDED: Side-effect success confirmed
    PROCESSING --> FAILED_FINAL: Terminal error, no valid retry
    PROCESSING --> UNKNOWN: Timeout / uncertain external outcome
    UNKNOWN --> SUCCEEDED: Reconciliation confirms success
    UNKNOWN --> FAILED_FINAL: Reconciliation confirms non-execution and finality
    UNKNOWN --> PROCESSING: Controlled retry after safety verification
    PROCESSING --> PROCESSING: Valid lease renewal / new attempt
    SUCCEEDED --> [*]
    FAILED_FINAL --> [*]
```

`UNKNOWN` means **uncertainty requiring reconciliation**, not `FAILED_FINAL`. Likewise, worker lease expiration does not prove external side effects did not happen. `SUCCEEDED` must never revert to `PROCESSING` due to a late-arriving event.

Some workflows add a `REJECTED` state for requests invalid before acceptance; distinguish pre-operation validation/authorization errors from errors occurring **after** creating an operation. You do not necessarily need to store every rejected API call forever as a business operation.

### 5.3. Pseudocode: Request Intake Transaction and Outbox

Goal: **create the operation and outgoing event record in the same transaction**. Below is pseudocode, not directly executable SQL/ORM code.

```text
function submit_payment(authenticated_context, request, idempotency_key):
    principal = verify_identity(authenticated_context)
    require_authorized_to_pay(principal, request.order_id)
    validated = validate_and_normalize(request)

    scope = (principal.tenant_id, principal.subject_id,
             "payment:create", idempotency_key)
    fingerprint = secure_fingerprint(validated)

    begin_transaction()

    inserted = insert_operation_if_absent(
        unique_scope=scope,
        fingerprint=fingerprint,
        status="RECEIVED",
        operation_id=new_random_operation_id()
    )

    if not inserted:
        existing = read_operation_for_scope(scope)
        if existing.fingerprint != fingerprint:
            commit_transaction()
            return KEY_REUSED_WITH_DIFFERENT_REQUEST
        commit_transaction()
        return response_for_existing_operation(existing, principal)

    operation = inserted.operation
    insert_business_payment_intent(
        operation_id=operation.id,
        order_id=validated.order_id,
        amount_minor=validated.amount_minor,
        currency=validated.currency
    )
    insert_outbox_event(
        event_id=stable_id_for(operation.id, "payment.requested"),
        operation_id=operation.id,
        type="payment.requested"
    )

    commit_transaction()
    return ACCEPTED(operation.id)
```

On duplicates, result-retrieval logic must still check authorization; for example, the order may have changed ownership or view rights may have been revoked. Inserts must obey unique constraints and isolation semantics of the real database. Databases differ in conflict behavior, so test concurrency races against the actual implementation.

**Defense-in-depth note:** beyond the idempotency unique key, place a unique constraint on `business_payment_intent(operation_id)` and other business invariants. Handling a client sending a **new key** for the exact same old intent may require a server-managed `checkout_session_id` or `business_intent_id`; never infer two intents are identical solely from matching amounts.

## 6. Transactional Outbox and Idempotent Consumers

### 6.1. Why Write-DB-Then-Publish Has Failure Gaps

Suppose an API creates an order in the database and then calls the broker to publish `payment.requested`. If the process crashes **after DB commit yet before publish**, the order exists while the worker never hears it needs to pay. If it publishes before DB commit and the transaction rolls back, the worker executes an action for a nonexistent order.

**Transactional outbox** persists the event record (outbox event) in the same transaction as the business mutation. A relay then publishes events; the relay may send duplicates, so consumers still need duplicate handling.

```mermaid
sequenceDiagram
    participant A as API
    participant D as Database
    participant R as Outbox relay
    participant B as Broker
    participant W as Worker
    A->>D: Transaction: insert operation + outbox
    D-->>A: Commit
    A-->>A: Return operation ID
    R->>D: Read unpublished outbox
    R->>B: Publish stable event ID
    B-->>R: Ack
    R->>D: Mark delivered
    Note over R,B: Crash before mark delivered can resend
    B->>W: Deliver event (possibly duplicate)
    W->>D: Claim / dedup by event and operation
```

Outbox aligns **business mutation and event-publishing intent** within one DB transaction; it neither guarantees the broker delivers only once nor makes provider side effects run once.

### 6.2. Consumer: Inbox / Processed Message Table

The consumer receives an event carrying `event_id` and `operation_id`. Verify provenance, schema, tenant, and operation validity; then check deduplication inside the transaction governing local mutations.

```text
on_message(message):
    verify_source_and_schema(message)
    require_known_operation_and_tenant(message.operation_id, message.tenant)

    begin_transaction()
    if inbox_already_contains(consumer_name, message.event_id):
        commit_transaction()
        acknowledge(message)
        return

    claim_or_validate_operation_transition(message.operation_id)
    apply_local_effect_once(message)
    insert_inbox_record(consumer_name, message.event_id)
    commit_transaction()

    acknowledge(message)
```

**Critical condition:** `apply_local_effect_once` covers only side effects **inside the same local transaction**. If it calls a payment provider or sends email over the network, DB transactions cannot atomically commit external results. Split external calls into operations with stable IDs, state tracking, and separate reconciliation.

Also deduplicate at the **business operation level**: two distinct event IDs could still request the same payment. Thus, `operation_id` constraints, business unique constraints, and state machines reinforce the inbox layer.

### 6.3. Concurrent Workers, Leases, and Fencing

Two workers can run concurrently when leases expire or partitions hit. Distributed locks like `SETNX` with TTL cannot guarantee an external task runs once: an old worker can wake up after its lock expires.

Design guidance:

- Use **conditional claims** at the authoritative store, e.g., compare-and-swap on status/revision.
- When using leases, persist `lease_owner`, `lease_deadline`, and where appropriate a monotonically increasing **fencing token** so downstream systems can reject stale actors.
- Once a worker holds execution rights, still pass idempotent operation IDs to every local side effect.
- Ack messages per contract only once state is durably persisted; early acks lose work, late acks increase duplicates.
- Avoid relying solely on in-process memory or ephemeral caches; understand failover and consistency semantics of the state store.

Fencing helps only when the **target resource receiving side effects actually validates the fencing token**; never assume payment providers support it automatically.

## 7. External Side Effects: Idempotency Does Not Stop at the Database

### 7.1. Timeouts at the Payment Provider

Suppose a worker sends a charge request to a provider. The provider might return a transaction ID or time out. On timeout, there is no basis to assume the charge did not happen.

Safe handling:

1. Generate and persist a **stable provider operation reference** bound to your payment intent.
2. If the provider supports idempotency keys, pass the **same key across all attempts of that operation** within the provider's supported scope and retention window.
3. On timeout, transition to `UNKNOWN`/`PENDING_RECONCILIATION` and query transaction/status from the provider using trusted references.
4. If verified succeeded, record that same business result; if definitively verified unexecuted, decide on retries per contract.
5. If the provider lacks idempotency or status cannot be verified, cap auto-retries and escalate to reconciliation/investigation to prevent double charges.
6. Verify callbacks/webhooks (signature, timestamp, replay policy) and deduplicate repeated callbacks by event/transaction reference. **A webhook is not trustworthy proof solely for carrying a valid operation ID.**

Also align definitions of "success": `authorized`, `captured`, `settled`, and `refunded` may be distinct states. Two-step authorize/capture flows need **separate idempotency per step** and rules preventing unintended double captures.

### 7.2. Preventing Duplicate Side Effects With Business Keys

In some workflows, the server-generated transaction ID (`payment_intent_id`) is the sole ground truth; client keys simply link API retries.

```text
Client idempotency key  ──>  API operation ID
                             │
                             ├──> Payment intent ID (unique)
                             │       │
                             │       ├──> Provider authorize key (stable)
                             │       └──> Provider capture key (stable per capture)
                             │
                             └──> Outbox event ID / consumer dedup
```

Each ID has its **own semantics and scope**. Never reuse one key for two distinct actions like authorize and capture just because they share an order. Never let a late `payment.succeeded` message reopen a cancelled order if the state machine forbids that transition.

### 7.3. Sagas, Compensation, and Limits of "Rollback"

A multi-service transaction may span placing an order, reserving stock, charging payment, and scheduling shipping. Often no atomic transaction spans them all. A **Saga** coordinates steps with state tracking and compensating actions when needed.

Example:

```text
OrderCreated
  -> ReserveInventory (unique by order_id)
  -> AuthorizePayment (unique by payment_intent_id)
  -> CommitOrder
  -> ScheduleShipping (unique by shipment_intent_id)

If AuthorizePayment definitively fails:
  -> ReleaseInventory (release only active reservation)
  -> MarkOrderFailed

If provider outcome is UNKNOWN:
  -> Do not issue new authorize with a different key
  -> ReconcilePayment
  -> Only after learning the outcome, choose proceed or compensate
```

**Compensation does not turn back time**: refunding does not immediately erase all effects of a charge; sending a cancellation email does not delete the earlier email; service fees or legal consequences may remain. Therefore, every step and every compensating action needs its own idempotency, auditing, and explicit transition preconditions.

## 8. Security Controls for Idempotency

### 8.1. Least Privilege and Per-Layer Permission Checks

- API authenticates callers and verifies permissions on the **actual business resource** before creating or reading back operations.
- Workers hold permissions only for required actions on confirmed scope resources—no broad admin credentials "to make retries easier."
- Broker topics, inboxes, outboxes, and databases separate read/write rights per service; events never grant cross-tenant data access.
- Knowing an `operation_id` or `idempotency_key` never replaces authorization. Someone reading an ID from logs cannot automatically view or update the transaction.
- Permission changes between retries must be enforced when polling outcomes; never replay sensitive cached responses to callers who lost access.

### 8.2. Secure Defaults and Unknown Outcomes

Actions to block rather than guess:

- **Record missing yet signs of an unreconciled old operation**: never auto-create a new payment just because a key record's TTL expired.
- **State store unreadable**: never treat silence as a "new key"; deny or defer in a controlled manner.
- **Provider timeout**: never auto-retry with a fresh provider key.
- **Authorization unverifiable**: never use cached results to bypass policy.
- **Message origin unauthenticated**: never trust payloads even if `operation_id` looks valid.

Lower-risk workflows may adopt different strategies when properly designed and verified. The rule is failing safely proportional to **impact scope**, avoiding unnecessary product-wide outages.

### 8.3. Key Management, Retention, and Sensitive Data

| Decision | Design direction |
| --- | --- |
| Key format and entropy | Bound length and characters; use proper randomness; never derive from email or account numbers |
| Key scope | Bind verified tenant/subject + operation type; add business intent if needed |
| Payload fingerprint | Compare canonicalized requests; avoid storing full sensitive bodies; protect fingerprints |
| TTL | Longer than retry and reconciliation windows; prevent duplicates after purging records |
| Quota | Cap new keys and rates per tenant/principal; prevent memory exhaustion |
| Logging | Log safe operation IDs/references, statuses, and reason codes; omit access tokens, sensitive payloads |
| Response cache | Never store payment/PII data indefinitely; recheck permissions on every return |
| Cleanup | Separate durable business audit history from short-term dedup storage; plan safely for expired records |

Predictable or globally shared keys allow interfering with state or probing information. Even so, **long random keys do not prevent unauthorized access on their own**; scoping and authorization remain foundational.

### 8.4. Attack Surface From Retries and Duplicates

An attacker can exploit retries to:

1. Send many fresh keys for one intent to bypass dedup and trigger multiple side effects.
2. Send the same key with altered payloads to cause races or system conflicts.
3. Supply another user's key to probe transactions or steal cached responses.
4. Replay stale messages to overwrite newer state or reactivate revoked permissions.
5. Flood keys to exhaust dedup tables, queues, or providers.

Solutions combine **business invariants + idempotency + authorization + rate limiting + validation + replay protection + observability**. Idempotency does not replace any of those defenses.

## 9. Observability: Proving Zero Duplicate Side Effects

### 9.1. Signals to Collect

| Metric / event | Purpose | Privacy notes |
| --- | --- | --- |
| `idempotency.requests_total{outcome}` | Distinguish `new`, `reused`, `conflict`, `in_progress` | Never use raw keys or user IDs as metric labels |
| `operation.inflight` and operation age | Spot stuck work, prolonged `unknown` states | Aggregate by service/operation type |
| `consumer.duplicate_events_total` | Detect broker redeliveries or worker reruns | Count by event family; never label by event ID |
| `outbox.pending_age_seconds` | Find unpublished events or broken relays | Alert on missing telemetry too |
| `provider.unknown_outcomes_total` | Track payments needing reconciliation | Use permissioned lookup links |
| `business.duplicate_prevented_total` | Measure unique constraints/business rules blocking repeats | Do not interpret higher counts as confirmed breaches |
| `operation.state_transitions_total` | Spot anomalous state changes | Bound label cardinality; separate audits for sensitive cases |

Logs may include protected references like `trace_id`, `operation_id`, `attempt_number`, and `event_id`. **Never put high-cardinality IDs into metric labels.** When valid retries arrive, request counts exceed completed operations; business outcome metrics must track `operation_id` to avoid double-counting.

### 9.2. Actionable Alerts

Useful alert example:

> **[HIGH] Payment operations UNKNOWN above threshold**  
> System holds operations with unverified provider outcomes; do not retry using new keys. Check reconciliation lag, outbox/consumer health, and provider runbook. Owner: Payment On-call. Link to permissioned dashboard and operation list.

Alerts should state count, duration, scope, owner, and action; never paste card numbers, customer names, access tokens, or raw provider responses into chat/pagers.

### 9.3. Three Questions During an Incident

When an order is suspected of double-charging, determine:

1. Were there **two valid distinct business intents** or one intent retried?
2. How many operation IDs, provider references, events, and attempts exist, and how do they link?
3. What do authoritative business records and the provider confirm as the actual count of side effects?

Never assert "processed once" solely from one `payment.succeeded` log line. Logs can drop, or a stale worker may have called the provider after lease expiry.

## 10. Testing Failures and Race Conditions

### 10.1. Testing Matrix

| Scenario | Expectation |
| --- | --- |
| Client resends same key/payload after timeout | One operation, one effect; result or status queryable |
| Two concurrent requests on two API instances | Unique constraint arbitrates; no duplicate payment intents |
| Same key, changed amount or resource | Returns conflict; no mutated execution |
| Key belonging to another tenant | Cannot read outcomes or overwrite other tenant's state |
| Order view permission revoked between calls | Retry does not leak sensitive cached response |
| API crashes before DB commit | No half-baked operation/outbox; client retries per contract |
| API crashes post-commit pre-response | Retry finds persisted operation rather than creating new one |
| Relay publishes then crashes before marking delivered | Event repeats; consumer deduplicates effect |
| Consumer crashes before local-effect commit | Event redelivers and executes once in local transaction |
| Consumer crashes post-commit pre-ack | Event redelivers; inbox/business uniqueness blocks repeat |
| Two workers claim as lease expires | Versioned transitions/fencing protect side effects |
| Provider charges yet response times out | Transitions to `UNKNOWN`, reconciles, creates no second charge |
| Duplicate or out-of-order provider webhooks | Origin verified, deduped, never reverts terminal states |
| Order cancelled while payment uncertain | Keeps safe business state, reconciles before compensating |
| Idempotency table/DB unreachable | Never treats every key as new to trigger duplicate side effects |
| Key expires past TTL while old task unverified | Never creates conflicting new intent; business ID lookup exists |
| Flood of retries with many new keys | Quotas/rate limits, resource bounds, and business-intent controls |
| Audit/metrics disrupted | Reports telemetry loss; never equates zero errors with zero duplicates |

### 10.2. Controlled Fault Injection

Meaningful tests inject **network drops right at commit boundaries**, rather than merely firing two sequential happy-path requests. Pick cut points:

```text
A. Before creating the operation
B. After creating operation/outbox, before returning response
C. After relay publishes, before marking delivered
D. After consumer commits local effect, before ack
E. After provider receives charge command, before returning response
F. As old worker lease expires and new worker starts
G. After user loses read permission, before retry reads result
```

At each cut point, collect evidence from databases, outbox/inbox, provider sandboxes, and audits to reconcile **business intent counts, attempt counts, and actual side-effect counts**. Use synthetic accounts and transactions in controlled environments—never risk real funds or user data.

### 10.3. Acceptance Evidence

These criteria are stronger than checking "API returned no error":

- Every retry of the same intent binds to **one** business operation with zero duplicate side effects.
- Differing payloads never reuse an old key.
- Retries never bypass authorization or tenant boundaries.
- Records, outboxes, and business states stay transactionally consistent; consumers tolerate redelivery.
- Uncertain external outcomes always have explicit reconciliation paths, never assumed failed.
- State machines forbid stale events from reviving completed orders/permissions.
- Outcomes are observed and verified even under injected failures across points in time.

## 11. Practical Scenario: Double-Awarding Points for One Submission

**Context.** An online learning platform has `submission-api` accepting assignments and pushing `submission.graded` events through a broker. `reward-worker` awards achievement points to learners. The broker uses at-least-once delivery. During a deployment, the worker added 50 points to the database yet crashed before acking; the broker redelivered the event and the worker added another 50 points.

The engineering team proposes "adding a 30-second Redis lock to prevent duplicates" and skipping other fixes.

### 11.1. Analysis

**Root cause:** `add_points(+50)` is non-idempotent; the worker lacks a business constraint establishing that grading one submission grants points only once. A Redis lock reduces concurrency races yet neither fixes post-commit pre-ack crashes nor stops stale workers waking after TTL.

**Invariant:** for a verified `(student_id, submission_id, reward_rule_version)` tuple, there is **at most one** point award per recognized grading event; re-grading under policy requires explicit adjustment identifiers. Events never grant workers rights to alter points for students outside verified scope.

**Reference design:**

```text
DB transaction:
    verify authoritative submission + grade state
    INSERT INTO reward_ledger(
        student_id, submission_id, rule_version, amount
    )
    ON CONFLICT (student_id, submission_id, rule_version)
    DO NOTHING

    if insert_succeeded:
        UPDATE student_points SET total = total + amount
    record_processed_message_if_needed()
COMMIT
acknowledge_broker_message()
```

This is pseudocode: exact syntax and detecting `insert_succeeded` depend on the DB. **The ledger unique constraint and points update must live in the same transaction** so ledger entries never exist without point updates or vice versa. If points change upon re-grading, use an **adjustment event** model with distinct identifiers and rules rather than arbitrarily reusing ledger keys.

### 11.2. Testing the Solution

1. Deliver the same `submission.graded` 20 times with a fixed `event_id` or varying event IDs sharing one business intent.
2. Run two workers concurrently, then crash one right after DB update before ack.
3. Confirm the ledger contains exactly one row for the scope and total points increased by 50—not 100 or 1,000.
4. Test events with the same `submission_id` yet different `student_id`, invalid signatures/origins, and over-broad privilege requests; all must be rejected or isolated.
5. Simulate re-grading with a new `reward_rule_version` or valid adjustment event; verify separate credit/debit logic without duplicate rewards.

This exercise demonstrates that idempotency must protect **business invariants at the authoritative data source**, not merely deduplicate identical request payloads.

### 11.3. Self-Practice Question

A payment app receives two requests with identical amount and currency yet **different idempotency keys** within one second. Should it automatically merge them into one transaction?

**Hint:** you cannot conclude solely from the amount. Verify whether these are two independent purchases or the same checkout intent; check `order_id`, `checkout_session_id`, user payment confirmation, order status, and API contracts. Proper business-identity design blocks unintended double payments while still allowing two legitimate purchases for the same amount.

## 12. Common Pitfalls

| Symptom | Risk | Remedy |
| --- | --- | --- |
| Check key in cache then insert | Two instances pass check before writing | Unique constraints and transactions at authoritative source |
| 30-second lock as sole protection | Lease expiry, crashes, partitions | Controlled fencing/claims and idempotent business effects |
| Same key ignoring payload differences | Ambiguous intent on amount or resource | Canonical request fingerprints; return conflict |
| Globally shared keys | Cross-tenant collisions or data leaks | Scope keys to verified identity, operation type, and resource |
| Using keys as access tokens | Anyone finding a key reads data | Authenticate and authorize every call and result retrieval |
| Acking broker before commit | Message loss on worker crash | Ack only after durable state persistence per contract |
| Publishing events post-DB-commit without outbox | Orders exist without events | Transactional outbox and relays |
| Retrying providers with new keys on timeout | Potential double charges | Reuse provider reference, `unknown` state, and reconciliation |
| Assuming broker "exactly once" is global | External side effects still duplicate | Protect at every boundary and business intent |
| Purging records too early | Late retries create duplicate operations | Proper TTLs, business keys, and outcome lookup strategies |
| Caching responses without rechecking authz | Leaks data after permission revocation | Reauthorize and bound cached content |
| Logging raw keys, tokens, or payloads | Secret leaks and state probing | Log safe references only; limit retention |
| Marking timeouts as `FAILED_FINAL` | Retries duplicate effects provider already ran | Use `UNKNOWN` state and reconciliation workflows |
| Testing duplicates only sequentially | Misses concurrency races and crash windows | Test concurrency, fault injection, replays, and final states |

## 13. Pre-Release Review Checklist for Distributed Operations

- [ ] Defined **business intent** and the at-most-once side-effect invariant per scope.
- [ ] Identified hops prone to retries, duplicates, timeouts, out-of-order messages, and concurrent workers.
- [ ] Clients preserve idempotency keys for identical intents and mint new keys for new intents.
- [ ] API validates keys, enforces size/rate limits, and scopes by verified subject/tenant.
- [ ] Canonical request fingerprints exist, rejecting conflicts when keys carry differing payloads.
- [ ] Responses for `PROCESSING`, `SUCCEEDED`, `FAILED_FINAL`, and `UNKNOWN` are documented.
- [ ] Keys never replace credentials; access rights and tenant isolation are verified on every call.
- [ ] Authoritative store uses unique constraints/transactions, not merely check-then-insert or Redis locks.
- [ ] Business mutations and outbox events commit in the same transaction.
- [ ] Consumers maintain inbox/event dedup and business-operation constraints, acking at the right time.
- [ ] External side effects use stable keys/references, retry policies, and reconciliation for uncertain outcomes.
- [ ] Leases, state revisions, and late events cannot overwrite final results or create duplicate effects.
- [ ] Sagas and compensations have their own idempotency, never assuming atomic undo.
- [ ] Record TTLs/retention cover retry windows and late retries without falsely recreating operations.
- [ ] Resource controls, quotas, anti-replay, and sensitive-data protections exist in logs/traces.
- [ ] Metrics, alerts, audits, and runbooks separate attempt counts from actual successful operations.
- [ ] Tested races, pre/post-commit crashes, duplicate outbox publishes, provider timeouts, and revoked permissions.
- [ ] API, worker, database, SRE, and security teams agree on owners, incident handling, and closure criteria.

## Conclusion

**Idempotency of distributed operations** is a commitment about **business outcomes when the same operation is requested repeatedly**, not a promise that networks will never duplicate messages. Sound design starts from intent identifiers and business invariants, uses unique constraints/transactions at authoritative stores, outbox/inbox for async flows, and stable keys/references with reconciliation for external systems. Combined with identity verification, authorization, key protection, state machines, and fault-point testing, distributed transactions can run safely despite request timeouts, worker crashes, and message redeliveries. This is how least privilege, secure defaults, defense in depth, and fail-safe error handling apply to distributed architecture.
