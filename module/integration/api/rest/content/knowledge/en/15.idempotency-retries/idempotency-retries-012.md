# Outcome Reconciliation and the Limits of Exactly-Once Promises

## 1. When HTTP Times Out Yet the Transaction May Have Succeeded

Suppose a retail application exposes a payment-request endpoint. A customer clicks **Pay**, the client sends `POST`, and the gateway waits before returning `504 Gateway Timeout`. What should you display: *unpaid*, *paid*, or *unknown*?

You cannot deduce transaction state from `504` alone. While the client waited, the system may have:

1. Persisted the payment request in the database without sending the response yet.
2. Sent the command to the payment service provider (PSP), received success, and lost connectivity before saving the outcome.
3. Lost network connectivity while the PSP is still processing the command.
4. Never reached the application or never committed any transaction.

All four outcomes **look identical from the client's perspective**, yet each demands a different recovery path. If the client sees a timeout and creates a brand-new request, the customer can suffer double holds or double charges. If the server assumes "no success received equals failure", it may misroute refunds or issue another payment while the first remains unresolved.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant A as Payment API
    participant D as Database
    participant P as PSP

    C->>G: POST /payments, Idempotency-Key K
    G->>A: Forward request
    A->>D: Commit operation op-101
    D-->>A: Durably saved
    A->>P: Create/charge with merchant reference op-101
    P-->>A: May succeed, fail, or drop response
    Note over G,A: Final response fails to reach gateway
    G-->>C: 504 Gateway Timeout
    Note over C: Payment outcome remains uncertain
```

That is the heart of **"Outcome Reconciliation and the Limits of Exactly-Once Promises"**, in the **Idempotency and Retries** chapter of **INTEGRATION_API_REST**. Aligning with module goals, this lesson ties together HTTP resources/methods/statuses, data contracts, idempotency, error handling, authentication/authorization, OpenAPI, and testing with Java/Spring.

### Learning Outcomes

After this lesson, learners will be able to:

- Distinguish **HTTP responses**, **data commits**, **side-effect execution**, and **final business state**.
- Explain why "exactly once" **cannot be promised unconditionally** by retries, message brokers, or `Idempotency-Key` alone.
- Design `POST` with idempotency keys, operation resources, status URLs, and contracted replay behavior.
- Build **durable idempotency records** committed atomically with single-database business state, handling concurrent requests.
- Reconcile **uncertain** outcomes with PSPs or dependent systems without triggering duplicate side effects.
- Implement Java/Spring with sound transaction boundaries and test using simulated crashes, timeouts, duplicate events, and late callbacks.

## 2. Four Outcomes That Must Never Be Equated

### 2.1. The HTTP Layer Does Not Reflect Full Business State

| Question | Usable Evidence | Cannot Be Inferred Solely From |
| --- | --- | --- |
| Did the request reach the app? | Access logs with correlation ID, idempotency record | Client-observed timeout or dropped socket |
| Was the command durably saved? | Transaction commit, operation ID in authoritative DB | Worker log saying "started processing" |
| Did the external effect occur? | Provider transaction ID and authoritative PSP status | API failing to receive PSP response |
| Is the final business outcome settled? | Terminal operation state, reconciliation, and audit | An intermediate HTTP `200` |

Always distinguish **acknowledgement** (request received and persisted) from **completion** (final business outcome reached).

### 2.2. Guarantee Vocabulary

| Term | Exact Meaning | Limitations to Remember |
| --- | --- | --- |
| **At-most-once delivery** | A message is delivered zero or one times | May be dropped; no guarantee of execution |
| **At-least-once delivery** | System retries until acknowledged | Messages can arrive multiple times |
| **Idempotent operation** | Repeating the same operation produces the same **intended effect** | HTTP statuses/timestamps/logs may vary; does not prove sent once |
| **Deduplication** | Recognizing previously seen requests/messages to skip re-applying effects | Depends on scope, retention, unique keys, and atomicity |
| **Exactly-once processing** | A specific mechanism ensuring single execution **within a defined boundary** | Never automatically extends across external databases, brokers, PSPs, or notifications |
| **Effectively-once business effect** | Repeated deliveries converge to **one verifiable business outcome** | Requires idempotency, authoritative sources, reconciliation, and exception workflows |

A message broker may advertise "exactly-once" processing/writes **within its own managed boundary or transaction**. That does not create an atomic transaction spanning the broker and a PSP charge. Always ask **exactly once for what, within what boundary, under which assumptions, and for how long** before writing "exactly once" in architecture docs.

### 2.3. HTTP Methods Do Not Promise Single Execution Either

- `GET`, `HEAD` are **safe methods** under HTTP semantics; servers must never intentionally trigger payments on them.
- `PUT`, `DELETE` are idempotent in **intended effect** under HTTP, yet retries after connection loss can receive different status codes than the first call.
- `POST` **is not idempotent by default**. APIs add application-level idempotency especially for creating orders, payments, and business commands.
- `PATCH` **is not idempotent by default**, particularly for increments/decrements; `If-Match` stops stale-version writes without deduplicating already-executed side effects.

For example, `PUT /preferences/u-1` sent twice can leave identical final state; yet if the handler emails "Updated successfully" each time, **notification side effects** still repeat. An idempotent method does not absolve you from protecting external effects.

## 3. Reconciliation Is Essential When Outcomes Are Uncertain

**Outcome reconciliation** gathers evidence from an **authoritative source** and compares it against local command/transaction state to determine whether a command succeeded, definitively failed, or still requires waiting or intervention.

Suppose a payment operation holds:

```json
{
  "operationId": "op-101",
  "orderId": "ord-123",
  "status": "PROCESSING",
  "providerReference": "merchant-op-101",
  "amountMinor": 125000,
  "currency": "VND"
}
```

If calling the PSP times out, **never** immediately mark `FAILED_FINAL`. A reconciliation flow should:

1. Transition the operation to `UNKNOWN` or `RECONCILIATION_REQUIRED`.
2. Query status from the PSP using the **stable merchant reference/operation ID** via supported inquiry APIs.
3. Verify merchant account, order, currency, amount, and transaction type—never trust an unconstrained `SUCCESS` string alone.
4. Once the PSP confirms success, record the outcome and provider transaction ID once in a local transaction.
5. Once the PSP confirms a **final** decline, mark terminal failure and apply business rules.
6. If the PSP has no definitive result yet, continue waiting with backoff, listen for verified webhooks, or escalate to manual review.

Reconciliation never means "on timeout, submit another charge". If a PSP lacks reliable lookup/identification, the system must **cap or halt issuing new commands** until status resolves rather than promising zero double charges.

### 3.1. Separating Temporary and Final States

```mermaid
stateDiagram-v2
    [*] --> PENDING: Operation created and committed
    PENDING --> PROCESSING: Worker claims processing
    PROCESSING --> SUCCEEDED: Evidence confirms success
    PROCESSING --> FAILED_FINAL: Evidence confirms final decline
    PROCESSING --> UNKNOWN: Timeout / lost result
    UNKNOWN --> SUCCEEDED: Reconciliation confirms success
    UNKNOWN --> FAILED_FINAL: Reconciliation confirms final failure
    UNKNOWN --> NEEDS_ATTENTION: Automated reconciliation window expired
    NEEDS_ATTENTION --> UNKNOWN: New info arrives; resume checking
```

This state machine is **illustrative**. Systems may add `CANCELLING`, `REFUND_PENDING`, `PARTIALLY_SETTLED`, `REVERSED`, or finer domain states.

Three rules to enforce:

- `UNKNOWN` **is not** `FAILED_FINAL`; never tell customers "not charged" until verified.
- `SUCCEEDED` must never be overwritten as failed by a stale webhook or delayed error retry.
- Only evidence-backed transitions from the provider/trusted source may finalize terminal states; every transition is **atomic** and audited.

### 3.2. Evidence Sources and Their Limits

| Source | Value | Limitation |
| --- | --- | --- |
| Local operation/outbox record | Proves request committed for processing | Does not prove PSP executed |
| Synchronous HTTP response from PSP | Can report operation result | Lost response leaves state unknown; "accepted" may be non-final |
| Provider status API | Queries outcome by provider reference | May have eventual consistency or unsettled states |
| Verified webhook | Asynchronous state-change updates | Can duplicate, delay, arrive out of order, or drop |
| End-of-day / settlement reports | Authoritative financial outcome at settlement | High latency; rarely solves real-time UX |

Designers must specify **source precedence, consistency windows, and conflict handling**. A status API returning "not found" seconds after a timeout does not always prove the prior request never arrived if the provider has indexing lag; consult provider docs and enforce wait windows.

## 4. HTTP Contract: Safe Submission and Status-Lookup URIs

### 4.1. POST With Client-Generated Idempotency Key

Suppose an API supports asynchronous payments:

```http
POST /api/payment-operations HTTP/1.1
Host: api.example.test
Authorization: Bearer <synthetic-token>
Content-Type: application/json
Idempotency-Key: 7f4a-opaque-client-generated-key

{
  "orderId": "ord-123",
  "amountMinor": 125000,
  "currency": "VND"
}
```

`Idempotency-Key` is an **application-contract convention** adopted by many APIs; it does not mean every HTTP server supports it automatically or every provider shares the same retention rules. Keys should be hard-to-guess opaque tokens containing no passwords, PII, or card numbers. The server publishes **scope**, uniqueness, fingerprinting, and result retention.

The API persists the operation **before executing external side effects** and responds:

```http
HTTP/1.1 202 Accepted
Location: /api/payment-operations/op-101
Content-Type: application/json
Cache-Control: no-store
Retry-After: 3

{
  "id": "op-101",
  "status": "PENDING",
  "statusUrl": "/api/payment-operations/op-101"
}
```

**`202 Accepted` says the operation was accepted for processing, not that payment succeeded.** `Location` points to the queryable operation URI. `Retry-After` suggests a polling delay, not a promise that results will be ready at that exact second.

If an API creates a complete transaction resource synchronously and commits it durably, `201 Created` fits; if synchronous completion returns a resource, `200`/`201` applies per semantics. Choose status codes from **resource creation and completion semantics**, never using one code blindly across every payment API.

### 4.2. GET Operation Status

```http
GET /api/payment-operations/op-101 HTTP/1.1
Authorization: Bearer <synthetic-token>
```

While still uncertain:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Retry-After: 5

{
  "id": "op-101",
  "orderId": "ord-123",
  "status": "UNKNOWN",
  "statusReason": "AWAITING_PROVIDER_CONFIRMATION",
  "retryAfterSeconds": 5
}
```

Once the PSP confirms success:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "op-101",
  "orderId": "ord-123",
  "status": "SUCCEEDED",
  "result": {
    "paymentId": "pay-2401",
    "amountMinor": 125000,
    "currency": "VND"
  }
}
```

`GET` never triggers a fresh payment. Unfinished operations can still return `200` because the **status resource** exists; state lives inside the JSON. Retain records long enough for clients to recover operations after outages; always authorize access to personal data.

### 4.3. Retrying POST After a Timeout

If the client missed `202` due to a dropped network, the right action is **resending the exact same method, URI, key, and payload** per contract:

```http
POST /api/payment-operations HTTP/1.1
Idempotency-Key: 7f4a-opaque-client-generated-key
Content-Type: application/json

{"orderId":"ord-123","amountMinor":125000,"currency":"VND"}
```

If operation `op-101` already exists, the API **does not create `op-102`**. In this sample contract, the server can return the same `202`, `Location: /api/payment-operations/op-101`, and original acceptance body. The client then GETs the operation instead of sending another POST with a fresh key just because the status is non-terminal.

When the same key arrives with a **different payload**, the server must reject rather than silently replaying:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Idempotency key conflict",
  "status": 409,
  "detail": "This key has already been used for a different request.",
  "code": "IDEMPOTENCY_KEY_REUSED"
}
```

If a same-key request is currently committing or processing, publish a clear policy: return the existing operation or a transient retryable code like `409` per contract. **Never trigger a second side effect** merely because the record is `PROCESSING`.

### 4.4. HTTP Status Codes and Business States Are Not One and the Same

| Situation | Appropriate HTTP Code | Information to Supply |
| --- | --- | --- |
| Background operation persisted | `202 Accepted` | `Location`, operation ID/status |
| Complete resource created synchronously | `201 Created` | `Location` of created resource |
| Reading an in-progress operation | `200 OK` | `status=PROCESSING` and polling guidance |
| Reading a succeeded operation | `200 OK` | `status=SUCCEEDED`, authorized result |
| Same key, mismatched payload or scope | `409 Conflict` per contract | Stable error code; never echo sensitive data |
| Missing required idempotency key | `400 Bad Request` per contract | Guidance to include header |
| Unauthenticated / unauthorized | `401`/`403` | Never reveal others' operations |
| Rate limit exceeded | `429 Too Many Requests` | `Retry-After` when appropriate |
| Gateway timeout while backend may have committed | `504 Gateway Timeout` | **Never conclude** transaction failed |
| Operation confirmed business decline | `200` on status GET with `FAILED_FINAL`; or 4xx on sync POST per contract | Safe business reason; avoid misleading PSP claims |

For `500/502/503/504`, avoid advising **every client to retry immediately**. Safe retries depend on key preservation, inquiry endpoints, and side-effect nature; excessive retries overload dependencies or risk downstream duplicates.

### 4.5. Bounded Client Retry Algorithm

Clients should create **one key per payment intent**, retaining it across timeouts and retries:

```text
intent = load_or_create_persisted_payment_intent()
key = intent.idempotencyKey      # Generated once, survives app restart
payload = intent.originalPayload # Preserves business intent

for attempt in 1..MAX_ATTEMPTS:
    try:
        response = POST("/api/payment-operations", key, payload)
    catch timeout_or_connection_lost:
        backoff_with_jitter(attempt)
        continue

    if response.status == 202:
        save_operation_location(response.Location)
        poll_operation_with_bounded_interval_and_deadline()
        return

    if response.status in [502, 503, 504]:
        respect_Retry_After_if_present()
        backoff_with_jitter(attempt)
        continue

    if response.status == 429:
        respect_Retry_After_and_rate_limit_policy()
        continue_only_within_retry_budget()

    if response.status in [400, 401, 403, 409]:
        handle_per_documented_contract_without_new_payment_key()
        return

preserve_intent_and_key()
show_result_unknown_and_offer_status_recovery()
```

This is **pseudocode**, not a rule to retry every `503` automatically: bound overall time, inspect error codes, shed retries during outages, and prevent multiple devices from retrying the same intent concurrently. If the app restarts after a timeout, the key/payload and any known operation URL must survive on disk; RAM-only state leads clients to mint accidental duplicate intents.

## 5. What Must a Durable Idempotency Record Store?

An in-memory `Map<key, response>` works in demos yet fails across replicas, restarts, and failovers. Servers need an **authoritative datastore** so every instance agrees on "which operation was created for this key".

### 5.1. Data Model

| Field | Meaning | Constraints |
| --- | --- | --- |
| `scope_id` | Key namespace, e.g., tenant/account/operation type | Must use verified server-side identity |
| `idempotency_key` | Client-supplied token | Unique within scope and retention window |
| `request_fingerprint` | Digest of business-meaningful request content | Catches reusing a key for a different request |
| `operation_id` | Link to durable job/operation resource | Never generate a new ID on replay |
| `accepted_status`, `accepted_location` | Published HTTP acceptance metadata | Enables consistent replays |
| `created_at`, `expires_at` | Dedupe/replay lifecycle | Retention documented and enforced |
| `operation_state` (via operation table) | `PENDING`/`PROCESSING`/`UNKNOWN`/`SUCCEEDED`... | Never treat HTTP status alone as source of truth |
| `provider_reference` (via operation) | Key for PSP reconciliation | Immutable; never regenerated on retry |

**Scope and fingerprint must be designed together.** Two tenants using the same key occupy independent namespaces; one tenant reusing a key for a new amount triggers a conflict. Never trust a body-supplied tenant ID without verifying it against authorized identity.

### 5.2. Request Fingerprints Should Not Hash Raw Body Strings

Two JSON documents can carry identical data with different property order or whitespace; conversely, one path can vary by currency, account, amount, resource, or API version. Define a stable, documented fingerprinting rule:

```text
fingerprint_input =
    operation_type
    + HTTP method
    + canonical route/target identity
    + canonical business payload fields
    + semantic API version

request_fingerprint = SHA-256(fingerprint_input)
```

This is a **conceptual formula**: production needs unambiguous encoding/canonicalization, allowlisted fields, and standard delimiters. Avoid logging raw payloads or full tokens; for low-entropy or secret inputs, evaluate keyed HMAC and restrict access to the idempotency store. Never treat digests as authentication.

### 5.3. Retention Is Part of the Idempotency Promise

Suppose the API retains replays for 24 hours. After 24 hours, HTTP records expire—yet **you cannot assume repeating the charge is suddenly safe**. A merchant reference or business uniqueness constraint often needs to outlive the HTTP replay window to prevent **double charges** after key purge.

Explicitly publish:

- Key retention duration; once expired, clients must query transactions by `orderId`/operation ID rather than blindly resending commands.
- Replay output for same key/payload, and how `GET` represents terminal operations.
- Status and error code when a key collides with a different payload.
- Scoping behavior across tenants, resources, and API versions.
- Policy when a key expires while an older operation remains **`UNKNOWN`**—never unlock duplicate side effects merely because HTTP cache TTL elapsed.

## 6. Allocating One Unique Operation: Transactions, Unique Constraints, and Outbox

### 6.1. Creation Must Be Atomic in the Database

Unsafe across multiple replicas:

```text
if cache.get(key) == null:
    callPaymentProvider()
    cache.put(key, response)
```

Two requests can both find the key absent, or the server can crash **after the PSP executes** and **before writing cache**. Always commit the **durable operation first**, then dispatch externally via reliable delivery.

Simplified PostgreSQL schema:

```sql
CREATE TABLE payment_operations (
    operation_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    payment_intent_id TEXT NOT NULL,
    provider_reference TEXT NOT NULL UNIQUE,
    state TEXT NOT NULL,
    amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
    currency CHAR(3) NOT NULL,
    provider_transaction_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, payment_intent_id)
);

CREATE TABLE idempotency_records (
    scope_id TEXT NOT NULL,
    idem_key TEXT NOT NULL,
    request_fingerprint TEXT NOT NULL,
    operation_id UUID NOT NULL REFERENCES payment_operations(operation_id),
    accepted_http_status SMALLINT NOT NULL,
    accepted_location TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (scope_id, idem_key)
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    operation_id UUID NOT NULL REFERENCES payment_operations(operation_id),
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    delivered_at TIMESTAMPTZ
);
```

`payment_intent_id` is the stable identifier of a valid **business payment intent**. `UNIQUE(tenant_id, payment_intent_id)` blocks creating multiple operations for one intent even if a client mints fresh keys. Creating a fresh intent after a **final failure** follows **explicit business policy**, never swapping keys arbitrarily to bypass limits.

One local transaction inserts all three:

```sql
BEGIN;

-- IDs and values generated and validated by application before transaction.
INSERT INTO payment_operations (
    operation_id, tenant_id, payment_intent_id,
    provider_reference, state, amount_minor, currency
) VALUES (
    :operation_id, :tenant_id, :intent_id,
    :provider_reference, 'PENDING', :amount_minor, :currency
);

INSERT INTO idempotency_records (
    scope_id, idem_key, request_fingerprint,
    operation_id, accepted_http_status, accepted_location, expires_at
) VALUES (
    :scope_id, :idem_key, :fingerprint,
    :operation_id, 202, :location, :expires_at
);

INSERT INTO outbox_events (
    event_id, operation_id, event_type, payload
) VALUES (
    :event_id, :operation_id, 'PaymentRequested', :minimal_payload
);

COMMIT;
```

If any `INSERT` violates a unique constraint, **roll back the entire transaction**, then read the authoritative record to resolve replay or business conflict. Never keep an "orphaned" operation if the idempotency insert failed. Enforce constraints physically in the DB rather than relying on application `findByKey` checks.

### 6.2. Two Identical-Key POSTs Arriving Simultaneously

```text
T0: Requests A and B arrive with same key K, same payment intent I.
T1: A starts transaction, INSERTs operation + idempotency K.
T2: B starts transaction, tries INSERTing same key/intent.
T3: Unique constraint/transaction serialization lets only one
    transaction commit the authoritative row.
T4: Losing request rolls back and reads committed idempotency record for K.
T5: Matching fingerprint -> return same Location; mismatch -> 409.
```

Never assume two HTTP requests rarely arrive together. Post-commit drops, gateway retries, and UI double-clicks make this race routine. While the winning transaction commits, the other request waits or returns an in-progress status per deadline policy—**never call the PSP while holding DB locks**.

### 6.3. Writing Outbox in the Same Transaction Prevents Lost Intent

If the server simply runs:

```text
COMMIT PENDING operation
publish "PaymentRequested" to broker
```

a crash in between leaves an operation stranded forever with **no message**. Writing the **outbox event inside the operation's DB transaction** lets the relay publish once recovered.

Still, relays can publish **multiple times** if they crash between publishing and recording `delivered_at`. Consumers must deduplicate by `event_id` or operation ID; an outbox never provides end-to-end exactly-once guarantees.

```mermaid
flowchart LR
    H[HTTP POST + key] --> T[(DB TX: operation + idem record + outbox)]
    T -->|Commit| R[202 + Location]
    T --> O[Outbox relay]
    O --> Q[(Broker: may redeliver)]
    Q --> W[Payment worker]
    W --> P[PSP with stable provider reference]
    W --> D[(Operation state / audit)]
```

### 6.4. Never Hold DB Transactions Open During PSP Calls

Avoid:

```text
BEGIN database transaction
  lock row
  call PSP (30-second network wait)
  update result
COMMIT
```

Network calls sit outside the database transaction—even if the DB rolls back, the PSP may still have collected funds. Long locks also crush throughput and invite deadlocks and timeouts. Practical execution flow:

1. Durably commit operation, idempotency record, and outbox.
2. Worker picks up job and acquires an active lease/claim conditionally.
3. Worker calls PSP with a **stable provider reference and idempotency key** per PSP contract.
4. Persist verified status atomically in DB.
5. On timeout, mark `UNKNOWN` and run reconciliation.

If a worker crashes after claiming before calling the PSP, **lease expiry and recovery** handle it. Never infer from "lease expired" that the PSP never executed; if the call might have gone out, query the provider/events or retry using the **exact PSP-deduplicated key**.

## 7. Reconciling With the Provider: From `UNKNOWN` to Evidence-Backed Outcome

### 7.1. Safe Sequence After Timeout

Suppose the PSP provides:

- A transaction endpoint accepting merchant-supplied idempotency keys.
- A status lookup endpoint by `merchantReference`.
- Signed status webhooks carrying `providerEventId`.

For operation `op-101`, generate `merchantReference = merchant-op-101` **once** and keep it immutable across retries. Sequence:

```mermaid
sequenceDiagram
    autonumber
    participant W as Payment Worker
    participant P as PSP
    participant D as Operation DB
    participant R as Reconciler

    W->>P: Create payment (merchant-op-101, provider idem key)
    Note over W,P: Network timeout; PSP may have processed
    W->>D: Mark UNKNOWN + record call attempt & timestamp
    R->>P: GET status by merchant-op-101
    alt PSP confirms SUCCEEDED
        P-->>R: SUCCESS + providerTransactionId
        R->>D: Atomic transition UNKNOWN -> SUCCEEDED
    else PSP confirms final decline
        P-->>R: DECLINED_FINAL
        R->>D: Atomic transition UNKNOWN -> FAILED_FINAL
    else No reliable result yet
        P-->>R: PENDING / NOT_YET_VISIBLE / TIMEOUT
        R->>D: Keep UNKNOWN, schedule next check
    end
```

**Important nuance:** "Transaction not found" does not always mean "never created". If the PSP has indexing delays or eventual consistency, wait longer or verify via secondary channels per PSP contract before initiating any new command.

### 7.2. Webhooks Are Supplementary Evidence, Not Unconditionally Trusted Signals

Before applying a webhook:

1. **Verify signatures** or PSP-specified webhook auth, including timestamp/replay checks if required.
2. Verify `merchantReference`, `providerTransactionId`, merchant account, amount, and currency match the operation.
3. Deduplicate `providerEventId` via unique constraint, or use conditional transitions if the provider lacks stable event IDs.
4. Block stale events from overwriting newer states using provider versions/sequences where available and state-machine guards.
5. ACK webhooks only once receipt and processing intent are **durably saved**; for async handling, persist inbox/outbox before ACKing per provider rules.

A `SUCCESS` webhook arriving before a synchronous `PENDING` HTTP response can happen normally. Without ordering guards, stale callbacks can regress states. Never use "last event wins" on financial data.

### 7.3. When Evidence Conflicts

Suppose the local DB says `FAILED_FINAL`, yet the PSP settlement report shows a captured payment. Never "delete inconvenient events" to force numbers to match. Route to **`RECONCILIATION_REQUIRED` / `NEEDS_ATTENTION`**, log the discrepancy, investigate root cause, and update via audited processes. If a compensating refund is needed, give it its **own operation ID and idempotency scope**—never replay blindly.

Financial phases like **AUTHORIZED, CAPTURED, VOIDED, REFUNDED, and SETTLED** must be tracked distinctly if reported by the PSP. "Success" on authorization does not mean funds were captured or settled. Collapsing every phase into `paid=true` undermines accurate reconciliation.

### 7.4. Authoritative Sources and Late-Arriving Events

Define a source-precedence table:

| Fact Category | Authoritative Source | Behavior on Conflict |
| --- | --- | --- |
| Request accepted by system | Idempotency/operation DB | Do not create a new operation for same scope and key |
| PSP received/charged/refunded | PSP status API, verified webhooks, settlement per policy | Reconcile; never guess from timeouts |
| Order allowed to transition | Authoritative Order DB/business rules | Verify version/state at commit |
| Notification sent | Notification dedupe/receipt store | Retry with stable notification ID |
| Result visible to client | Aggregated operation resource | Never report terminal before evidence exists |

No single source rules **every** kind of truth. That is why you store **both local operations and external references**, instead of collapsing everything into one `status` field.

## 8. Crash, Retry, and Recovery Matrix

Review and test every row of this matrix before claiming an API is retry-safe:

| Failure Point | What May Have Happened | Client/Server Action | Risk If Handled Wrong |
| --- | --- | --- | --- |
| Before DB commit creates operation | No durable record | Client retries **same key**; server can create initially | Assuming created when no record exists |
| After DB commit, before HTTP 202 | Operation and outbox persisted | Retry same key; return **same operation ID** | Spawning extra operations/side effects |
| After commit, before relay publishes | Outbox pending | Relay recovers and emits message | Operation stalls without outbox |
| After relay publishes, before marking delivered | Message may have reached broker | Relay may republish; consumer deduplicates | Worker executes twice |
| Worker claims, crashes before PSP call | Unsure if PSP called | Lease/recovery, stable reference; verify when uncertain | Stuck command or arbitrary duplicate |
| PSP succeeds, response lost | Funds may be collected | Mark `UNKNOWN`, query provider, ingest webhook | Double charge if retried with new reference |
| PSP returns "processing" long | Outcome non-terminal | Keep polling with bounded retries | Prematurely declaring failure |
| `SUCCESS` webhook sent twice | Same event delivered repeatedly | Unique inbox/`eventId`, atomic transition | Duplicate booking/audit/notification |
| Old webhook arrives after new terminal state | Out-of-order delivery | State/version/sequence guard; reconcile anomalies | Overwriting terminal state |
| Idempotency record expires while operation `UNKNOWN` | Side effect uncertain | Keep business guard, query operation, block new command | Bypassing replay window and double-charging |
| Gateway auto-retries POST dropping key | Client unaware of duplicate | Configure conditional retries preserving key/payload | Creates distinct operations |
| Provider idempotency key expires | Provider may treat retry as new | Rely on inquiry/settlement and provider policy; no blind resend | Double charge post-provider TTL |

**Core principle:** every row needs a **repeatable, testable** recovery path. Whenever actual provider state cannot be confirmed, the honest state is **unknown**, never fabricating "failed" just to unblock the UI.

## 9. Java/Spring Boot: Separating HTTP Ingestion From Side-Effect Execution

The code below uses **Java 17+, Spring Boot 3, Spring MVC 6**. DTOs and controllers serve as contract templates; `PaymentApplicationService` must be backed by DB transactions, unique constraints, authorization, and an outbox per Section 6. Never call PSPs inside controllers, and never treat short snippets as full exactly-once promises.

### 9.1. Controller for Payment POST and Operation GET

```java
package example.payments.api;

import java.net.URI;
import java.security.Principal;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/payment-operations")
public class PaymentController {

    private final PaymentApplicationService service;

    public PaymentController(PaymentApplicationService service) {
        this.service = service;
    }

    public record PaymentInput(
            @NotBlank String paymentIntentId,
            @NotBlank String orderId,
            @Positive long amountMinor,
            @NotBlank String currency) {}

    public record OperationView(
            String id, String orderId, String status) {}

    @PostMapping
    public ResponseEntity<OperationView> accept(
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody PaymentInput input,
            Principal principal) {

        // Service derives scope from verified identity, validates payload,
        // atomically creates-or-replays operation in DB, never calling PSP.
        OperationView op = service.accept(
                principal.getName(), key, input);

        URI location = URI.create("/api/payment-operations/" + op.id());
        return ResponseEntity.accepted()
                .location(location)
                .cacheControl(CacheControl.noStore())
                .body(op);
    }

    @GetMapping("/{id}")
    public ResponseEntity<OperationView> get(
            @PathVariable("id") String id, Principal principal) {

        // Does not trigger PSP; service verifies read authorization.
        OperationView op = service.findVisibleTo(principal.getName(), id);
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(op);
    }
}

interface PaymentApplicationService {
    PaymentController.OperationView accept(
            String actor, String key, PaymentController.PaymentInput input);
    PaymentController.OperationView findVisibleTo(String actor, String id);
}
```

This sample intentionally chooses a **replay contract that always returns `202` with the same `Location`** on matching retries, even if the operation already reached a terminal state. Clients poll `GET /api/payment-operations/{id}` for the latest outcome. Another API might replay the **initial status/body** or return `200` with current state; document whichever policy you choose and apply it consistently.

Note that `Principal` represents identity only. The service must still verify tenant, access to `orderId`, amount, currency, and `paymentIntentId`—never trust caller-asserted ownership.

### 9.2. Exception Handler for Same Key, Different Payload

```java
package example.payments.api;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

class IdempotencyConflictException extends RuntimeException {}

@RestControllerAdvice
public class PaymentErrorHandler {

    @ExceptionHandler(IdempotencyConflictException.class)
    public ResponseEntity<ProblemDetail> idempotencyConflict() {
        ProblemDetail p = ProblemDetail.forStatus(HttpStatus.CONFLICT);
        p.setTitle("Idempotency key conflict");
        p.setDetail("This key has already been used for a different request.");
        p.setProperty("code", "IDEMPOTENCY_KEY_REUSED");

        return ResponseEntity.status(HttpStatus.CONFLICT).body(p);
    }
}
```

Never leak raw keys, amounts, original payloads, or SQL error messages inside conflict bodies. Real apps also handle 400/401/403/404/429/5xx appropriately while preserving Spring/Security error handling unrelated to idempotency.

### 9.3. Business Service: Keeping Two Transactions Distinct

This pseudocode shows the boundaries an implementation must maintain:

```text
accept(actor, key, payload):
    authorize(actor, payload.orderId)
    validate_amount_currency_intent(payload)
    scope = server_derived_scope(actor, endpoint, tenant)
    fingerprint = canonical_fingerprint(payload, method, target, version)

    TRANSACTION:
      if durable_idempotency_record(scope, key) exists:
          assert_same_fingerprint_or_409()
          return stored_operation_and_acceptance_response()

      create_new_payment_operation_with_stable_provider_reference()
      insert_idempotency_record(scope, key, fingerprint, operationId)
      insert_outbox_event(operationId, "PaymentRequested")
      commit
    ON UNIQUE CONFLICT:
      rollback
      read committed record/intent and resolve replay-or-conflict

    return 202 + original Location (never call PSP here)

worker(operationId):
    claim_operation_with_atomic_lease_and_state_guard()
    if external_outcome_may_already_exist:
        reconcile_by_stable_provider_reference_before_retry()
    else:
        call_PSP_with_stable_reference_and_provider_idempotency_key()
    persist_verified_outcome_in_separate_transaction()
    on timeout: mark UNKNOWN, schedule reconciliation
```

**Never wrap a slow PSP call in `@Transactional`** assuming a rollback can undo a PSP charge. `@Transactional` governs only resources enlisted by that transaction manager—typically one DB. Once the operation commits, recovery relies on the outbox, workers, and PSP idempotency/status APIs.

Production implementations also need retryable DB conflict handling, lock timeouts, optimistic version guards, transactional response snapshots, job lease recovery, isolated operation read permissions, out-of-order provider event handling, and retention policies. Without those, the controller defines only the HTTP surface.

### 9.4. Never Return 202 Before Durably Committing

Compare:

```text
Avoid:
  receive POST -> send 202 -> then persist operation to database
  (crash pre-DB commit: client holds URI, server has no memory of request)

Prefer:
  receive POST -> commit operation + idempotency + outbox
  -> send 202 with the persisted operation ID
```

If a service uses a durable queue as its **ingestion store**, the contract may vary, yet it must still prove the message was durably persisted before acknowledging accepted—never rely on an in-memory enqueue.

## 10. MockMvc HTTP Tests and Cross-Boundary Fault Injection

### 10.1. Testing Same-Key Replay and Different-Payload Conflict

This **JUnit 5 + standalone MockMvc** example uses an in-memory fake service purely to verify the HTTP contract. Fakes lack transactions and distributed locking, so they **never** certify production deduplication.

```java
package example.payments.api;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.HashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

class PaymentHttpContractTest {

    private static final String URI = "/api/payment-operations";

    private static final class FakeService
            implements PaymentApplicationService {

        private final Map<String, String> fingerprintByKey = new HashMap<>();
        private int operationsCreated = 0;

        @Override
        public PaymentController.OperationView accept(
                String actor, String key, PaymentController.PaymentInput input) {

            String scopedKey = actor + "|" + key;
            // Test-only fingerprint; production uses canonicalization.
            String payload = input.paymentIntentId() + "|" + input.orderId()
                    + "|" + input.amountMinor() + "|" + input.currency();
            String previous = fingerprintByKey.get(scopedKey);
            if (previous != null && !previous.equals(payload)) {
                throw new IdempotencyConflictException();
            }
            if (previous == null) {
                fingerprintByKey.put(scopedKey, payload);
                operationsCreated++;
            }
            return new PaymentController.OperationView(
                    "op-101", input.orderId(), "PENDING");
        }

        @Override
        public PaymentController.OperationView findVisibleTo(
                String actor, String id) {
            return new PaymentController.OperationView(
                    id, "ord-123", "UNKNOWN");
        }
    }

    @Test
    void sameKeySamePayloadReturnsSameLocation() throws Exception {
        FakeService fake = new FakeService();
        MockMvc mvc = MockMvcBuilders
                .standaloneSetup(new PaymentController(fake))
                .setControllerAdvice(new PaymentErrorHandler())
                .build();

        String payload = """
                {"paymentIntentId":"intent-1","orderId":"ord-123",
                 "amountMinor":125000,"currency":"VND"}
                """;

        for (int i = 0; i < 2; i++) {
            mvc.perform(post(URI)
                    .principal(() -> "alice")
                    .header("Idempotency-Key", "test-key-1")
                    .contentType("application/json")
                    .content(payload))
                .andExpect(status().isAccepted())
                .andExpect(header().string(
                    HttpHeaders.LOCATION,
                    "/api/payment-operations/op-101"));
        }
        assertEquals(1, fake.operationsCreated);
    }

    @Test
    void sameKeyDifferentPayloadReturns409() throws Exception {
        FakeService fake = new FakeService();
        MockMvc mvc = MockMvcBuilders
                .standaloneSetup(new PaymentController(fake))
                .setControllerAdvice(new PaymentErrorHandler())
                .build();

        mvc.perform(post(URI).principal(() -> "alice")
                .header("Idempotency-Key", "test-key-1")
                .contentType("application/json")
                .content("""
                    {"paymentIntentId":"intent-1","orderId":"ord-123",
                     "amountMinor":125000,"currency":"VND"}
                    """))
            .andExpect(status().isAccepted());

        mvc.perform(post(URI).principal(() -> "alice")
                .header("Idempotency-Key", "test-key-1")
                .contentType("application/json")
                .content("""
                    {"paymentIntentId":"intent-1","orderId":"ord-123",
                     "amountMinor":130000,"currency":"VND"}
                    """))
            .andExpect(status().isConflict());
        assertEquals(1, fake.operationsCreated);
    }
}
```

In production code, replace `FakeService` with a real database-backed transactional service and test Spring Security integration to confirm tenant/scope isolation. `Text Blocks` require Java 17+ (already targeted).

### 10.2. Testing Atomicity Against a Real DB

Using a PostgreSQL test environment or Testcontainers, open **two independent connections/transactions** and a barrier so two requests contend on the same key:

```text
Given:
  idempotency_records has no row for (scope S, key K)
  payment_intent I has no operation

When:
  request A POST K, payload P
  request B POST K, payload P
  execute concurrently across two app instances/transactions

Then:
  exactly one operation and one outbox command commit
  both A and B (after conflict resolution) return the same operation ID
  no two provider references exist for payment intent I
```

Also test **same key with different payload**: only the winning payload persists; the loser receives `409` with zero side effects. Never rely on `Thread.sleep()` and an in-memory `HashMap` to claim atomicity.

### 10.3. Fault Injection for the Hardest Windows

Build a fake PSP configurable to **collect payment and drop the response**:

```text
Test: PSP succeeded yet response timed out
  1. Worker dispatches operation op-101 to fake PSP.
  2. Fake PSP records SUCCESS for merchant-op-101.
  3. Fake PSP drops socket before returning HTTP response.
  4. Worker persists UNKNOWN without minting a new provider reference.
  5. Reconciler queries merchant-op-101, receives SUCCESS.
  6. Operation transitions to SUCCEEDED once.
  7. Subsequent HTTP retry with same key returns same op-101.

Assertions:
  one business payment effect
  one logical operation per payment intent
  one terminal transition (not overwritten by stale webhooks)
  provider reference stable across retries
  no duplicate customer notification for same completed operation
```

A second test kills the process **right after outbox publish and before setting `delivered_at`**, then restarts; the message redelivers, yet inbox/consumer guards prevent duplicate business updates. A third delivers a `SUCCESS` webhook twice or late after a PSP query already confirmed; the outcome updates only once.

**Never require every component to emit only one physical HTTP call.** Prove instead that **business effects never duplicate and final state reconciles accurately** within documented bounds.

## 11. OpenAPI and Public Client Promises

API contracts must clarify **retries after uncertain outcomes**, not just list the `Idempotency-Key` header. Minimal OpenAPI 3.1 schema:

```yaml
openapi: 3.1.0
info:
  title: Payment Operations API
  version: 1.0.0
paths:
  /api/payment-operations:
    post:
      operationId: acceptPaymentOperation
      summary: Accept an idempotent payment operation
      description: |
        Same authenticated scope + Idempotency-Key + same semantic payload
        reuses the accepted operation within the documented retention window.
        HTTP 202 means accepted, not payment completion.
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          description: Opaque client-generated key retained for the documented window.
          schema:
            type: string
            minLength: 1
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [paymentIntentId, orderId, amountMinor, currency]
              properties:
                paymentIntentId: { type: string }
                orderId: { type: string }
                amountMinor: { type: integer, minimum: 1 }
                currency: { type: string, minLength: 3, maxLength: 3 }
      responses:
        '202':
          description: Durable operation accepted or replayed
          headers:
            Location:
              description: URI of the accepted operation
              schema: { type: string }
            Retry-After:
              description: Optional suggestion for polling delay
              schema: { type: string }
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Operation'
        '400': { description: Invalid request or missing required key }
        '401': { description: Authentication required }
        '403': { description: Caller not authorized for payment intent }
        '409': { description: Key reused with different request, or business conflict }
        '429': { description: Rate limit exceeded }
  /api/payment-operations/{id}:
    get:
      operationId: getPaymentOperation
      parameters:
        - in: path
          name: id
          required: true
          schema: { type: string }
      responses:
        '200':
          description: Current operation state, which may be nonterminal
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Operation'
        '401': { description: Authentication required }
        '403': { description: Forbidden }
        '404': { description: Operation not found or hidden }
components:
  schemas:
    Operation:
      type: object
      required: [id, orderId, status]
      properties:
        id: { type: string }
        orderId: { type: string }
        status:
          type: string
          enum:
            - PENDING
            - PROCESSING
            - UNKNOWN
            - NEEDS_ATTENTION
            - SUCCEEDED
            - FAILED_FINAL
```

This skeleton omits security schemes, Problem Details, `Cache-Control`, and detailed result schemas. Product docs should add **key lifetime, reuse policy, how clients recover lost operation IDs, eventual consistency windows, webhook/callback behavior, and what happens once operations are no longer retained**.

### 11.1. A Testable, Honest Promise

Publish a **bounded, measurable commitment**, such as:

> For the same tenant, payment intent, `Idempotency-Key`, and valid payload within the published retention window, accepted POST calls reference the exact same durable operation. Final payment state is resolved via the operation and PSP reconciliation; clients must not infer failure from timeouts.

This separates **API duplicate-admission guarantees** from **actual PSP outcomes**, which require stable provider references, provider-contract deduplication, reconciliation, and exception workflows.

### 11.2. Claims You Must Never Advertise

- "Every POST executes once across the entire network"—ignoring gateway retries, broker redeliveries, and provider calls.
- "Receiving 504 means the transaction failed."
- "An `Idempotency-Key` alone permanently prevents double charges"—ignoring retention, business uniqueness, and PSP behavior.
- "Kafka has exactly-once, so the DB and PSP are exactly-once too."
- "HTTP 202 success means funds were collected."
- "If PSP inquiry doesn't see the transaction immediately, it's safe to send a fresh payment"—when the provider lacks read-after-write consistency.

Specifications should use bounded phrasing: **"at-most-one accepted operation per scope/key within retention"**, **"idempotent effect per payment intent under provider contract and reconciliation process"**, or equivalent test-backed guarantees.

## 12. Observing and Operating Undetermined Operations

### 12.1. Metrics That Actually Catch Problems

| Metric / Signal | Why Needed | Action When Threshold Breached |
| --- | --- | --- |
| `idempotency_replay_total` | Measures valid retries, gateway/client timeouts | Investigate root cause of high replays |
| `idempotency_conflict_total` | Same key with changed payload or wrong scope | Investigate client bugs or abuse |
| `payment_operation_unknown_total` | Counts unresolved outcomes | Trigger reconciliation / throttle new sends if needed |
| `unknown_operation_age_seconds` | How long operations remain `UNKNOWN` | Escalate per business deadline |
| `reconciliation_success_total` / `failure_total` | Self-healing effectiveness post-timeout | Tune PSP status API / webhook ingestion |
| `provider_status_mismatch_total` | DB and PSP report conflicting states | Open incident / audited reconciliation |
| `duplicate_event_suppressed_total` | Broker/webhook redeliveries | Confirm dedupe works and monitor load |
| `outbox_oldest_pending_age` | Catches stalled post-commit relay | Alert and restore relay |
| `terminal_operations_without_evidence` | Detects finalizing states without proof | Fix workflow bugs and audit |

**HTTP 2xx rate** alone does not tell how many customers actually paid, because 202 means accepted. SLOs must include **rate of operations reaching terminal state on time**, **`UNKNOWN` age**, **reconciliation discrepancy rate**, and **PSP latency**.

### 12.2. Tracing Without Leaking Sensitive Data

Emit structured logs:

```json
{
  "event": "payment_reconciliation_scheduled",
  "operationId": "op-101",
  "traceId": "trace-demo-92",
  "state": "UNKNOWN",
  "providerCategory": "PAYMENT_PROVIDER",
  "retryAttempt": 2,
  "nextCheckAfterSeconds": 30
}
```

**Never log** access tokens, raw idempotency keys, card numbers, PSP credentials, customer payloads, or raw webhooks containing secrets. When correlation requires IDs, use authorized identifiers with governed retention.

### 12.3. Runbook for Stuck `UNKNOWN` Operations

1. Gather `operationId`, `paymentIntentId`, ingestion timestamp, and DB/outbox/inbox state.
2. Query the PSP via stable reference using authorized operations access.
3. Verify amount, currency, merchant account, transaction ID, and webhook/settlement evidence.
4. If succeeded, commit a **conditional state transition** and emit business completion once.
5. If definitively declined with proof, commit `FAILED_FINAL`; if still uncertain, keep `UNKNOWN`/`NEEDS_ATTENTION` without issuing a new charge.
6. If compensation (void/refund) is needed, create a **brand-new operation with its own ID and idempotency scope** under financial controls.
7. Audit who decided, what evidence backed it, and how the incident closed; add a regression test for the discovered gap.

Automated reconciliation cuts wait times, yet **manual intervention procedures** remain indispensable when providers lack reliable proof or cross-system records disagree.

## 13. Hands-On Exercise: Timeout After PSP Charged

### 13.1. Scenario

Order `ord-555` has `paymentIntentId=intent-555`, amount **125,000 VND**. Client sends:

```http
POST /api/payment-operations HTTP/1.1
Idempotency-Key: opaque-key-K
Content-Type: application/json

{
  "paymentIntentId": "intent-555",
  "orderId": "ord-555",
  "amountMinor": 125000,
  "currency": "VND"
}
```

Timeline:

| Simulated Time | Event |
| --- | --- |
| 10:00:00 | API commits operation `op-555` and outbox, before returning 202 |
| 10:00:01 | Gateway returns `504` to client |
| 10:00:02 | Worker dispatches `merchant-op-555` to PSP |
| 10:00:03 | PSP records charge success yet drops socket before responding |
| 10:00:04 | Worker marks `UNKNOWN`; client retries **same key/payload** |
| 10:00:06 | PSP delivers `SUCCESS` webhook twice for the same transaction |
| 10:00:07 | Reconciler also reads `SUCCESS` status from PSP |

**Tasks:**

1. What should the client do right after 504? May it change keys?
2. Which operation must the 10:00:04 replay reference, and what status/`Location` does it get per the sample contract?
3. Why can't the worker–PSP timeout be treated as a failed transaction?
4. Design rules handling two webhooks and one status query so **only one terminal transition** commits.
5. Write three storage constraints/indexes preventing duplicates or mismatched operations.
6. If the client retries with the same key and `amountMinor=130000`, what response is appropriate?
7. If the idempotency record expires after 24 hours while provider status remains `UNKNOWN`, is creating a new charge allowed?
8. Name at least **four tests** required pre-release and **three metrics** to alert on.

### 13.2. Reference Solution Guide

**After 504**, the client does not know the outcome. Keep the **same key and payload**, retry with backoff/deadline or poll the operation if its ID is known. Never change keys to "re-submit the transaction". If the operation ID is missing because the initial response dropped, replaying the same key recovers `Location` per contract.

**Replay** must reference **`op-555`**, never creating `op-556`. Example:

```http
HTTP/1.1 202 Accepted
Location: /api/payment-operations/op-555
Content-Type: application/json

{"id":"op-555","status":"PENDING","statusUrl":"/api/payment-operations/op-555"}
```

This replayed body may reflect the **stored acceptance snapshot** (`PENDING`) even though live state is already `UNKNOWN`/`SUCCEEDED`; the client GETs the operation for current status. If an API instead chooses to return live state on replay, document and test that consistently rather than mixing behaviors haphazardly.

**Handling competing webhooks and reconciler:** enforce a unique key on `providerEventId`, guarded version/state transitions, and transactional audits. Both `SUCCESS` signals refer to `merchant-op-555` with matching amount/currency/account. Only one transition from `UNKNOWN`/`PROCESSING` to `SUCCEEDED` commits; subsequent attempts become idempotent no-ops or logged duplicates without sending three notifications.

**Three typical constraints:** unique `(scope_id, idem_key)` on the idempotency table, unique `(tenant_id, payment_intent_id)` on operations, and unique `provider_reference` (plus inbox `providerEventId` if supported). Also store and verify fingerprints on replay.

**Key K with different amount** must receive `409 IDEMPOTENCY_KEY_REUSED` without issuing a new command. **TTL expiration** never lifts protection for an `UNKNOWN` payment intent: keep querying/reconciling, preserve business constraints, and never auto-issue a fresh charge.

**Tests:** (1) two concurrent same-key POSTs against a real DB, (2) crash post-commit pre-202, (3) PSP charges then drops response, (4) duplicate/out-of-order webhooks, (5) expired provider ID, (6) cross-tenant A/B key collision. **Metrics:** `UNKNOWN` operation age, local–PSP discrepancies, duplicate events suppressed, and pending outbox age.

### 13.3. Implementation Checklist

- [ ] Separate HTTP acknowledgements, local commits, and external business outcomes.
- [ ] Persist operation + idempotency record + outbox in **one durable transaction**.
- [ ] Enforce unique constraints on scope/key and payment intent; concurrent requests never create two operations.
- [ ] Fingerprints use deterministic canonicalization; same key with different payload fails stably.
- [ ] Post-timeout POST retries keep key/payload intact; API returns the same operation ID.
- [ ] Clients have a GET operation URL and never treat 202/504 as terminal outcomes.
- [ ] PSP calls use stable provider references and idempotency features genuinely supported by the PSP.
- [ ] PSP timeouts transition to `UNKNOWN` + reconciliation rather than "definitely failed".
- [ ] Webhooks are authenticated, deduplicated, and applied via atomic state transitions.
- [ ] Handle provider status eventual consistency, late callbacks, and settlement mismatches.
- [ ] Publish retention windows and promise boundaries; TTL expiration never removes business protection.
- [ ] Maintain fault-injection tests, DB/PSP integration tests, `UNKNOWN`-age SLOs, and exception runbooks.

## 14. Conclusion

**Idempotency is not a magic spell turning every message into a single physical transmission.** It ensures retries of **the same intent** converge on one verifiable operation or business outcome within a defined boundary. When a client sees a timeout, the operation may have succeeded, never run, or be mid-flight; therefore API contracts must support **operation lookup, replay recognition, and authoritative reconciliation**, rather than forcing clients to guess from HTTP 504.

An **"exactly-once"** promise has meaning only when scoped precisely: one database commit, one operation per payment intent, one PSP-deduplicated side effect under contract, or one consumer-deduplicated notification. Across multi-service architectures, you must combine **unique constraints, transactions, outbox/inbox, idempotent external calls, state machines, and reconciliation**—while still planning for `UNKNOWN` states and missing evidence. That is how you design REST APIs that are reliable, honest about their guarantees, and operable in production.

### Standards for Further Reference

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): method safety/idempotency, status codes, and retry behavior.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): consistent error responses for key conflicts or invalid requests.
- **Your specific PSP's** idempotency, status-query, and webhook documentation: verify scope, retention, non-final states, replay semantics, and concurrency rules before applying generic examples to production.
