# Distinguishing API Request Deduplication from Business-Level Deduplication

A user clicks **“Pay”**, the network flickers, and the app receives no response. The app resends `POST /payments`. The gateway retries too upon seeing the broken connection. The payment system already received the first request while the callback arrives late, and a queue event worker restarts after crashing. If every layer can resend, how do you guarantee the customer is **never charged twice**?

There are two related yet **non-identical** problems:

1. **API request deduplication (idempotent request handling):** recognizing retries of **the same logical request**, avoiding re-execution or responding from stored contractual outcomes.
2. **Business-level deduplication (effectively-once business effect):** protecting **business invariants** such as “each payment intent may be successfully captured at most once,” regardless of how many HTTP requests, idempotency keys, workers, webhooks, or integration paths deliver it.

A system can deduplicate HTTP requests flawlessly yet still execute business logic twice when **the same intent arrives under two different keys**. Conversely, a database may block two charges via a unique business constraint while clients still suffer confusing responses, noisy errors, or retry storms if the API lacks proper idempotency handling.

This lesson belongs to the **Idempotency, Concurrency, and Consistency** chapter of the `INTEGRATION_API_FUNDAMENTALS` module, focusing on designing APIs as communication contracts between systems: separating HTTP/request-response from business state, defining safe retry boundaries, and combining transactions, unique keys, outbox/inbox, consistency, and operational observability.

Header names, states, error codes, URIs, diagrams, tables, and time thresholds here are **illustrative examples**, not a single mandatory API standard. HTTP semantics such as method idempotency are defined by HTTP; how a specific system uses `Idempotency-Key` and retains records must be specified in its own contract.

## 1. Two Protection Layers Answering Two Different Questions

| Perspective | API request deduplication | Business-level deduplication |
|---|---|---|
| Primary question | “Is this a retry of **the same logical request**?” | “Has **this business effect** already occurred or is it currently executing?” |
| Identifying key | `Idempotency-Key`, client/request scope, request fingerprint | `paymentIntentId`, `orderId`, `externalTransactionId`, business operation ID |
| Time horizon | Typically a bounded record window, e.g., 24 hours per policy | Matches the lifetime of the business invariant, often much longer |
| Goal | Return consistent results on retry without re-running the same request | Never create two charges / two ledger entries for one business event |
| Where implemented | Gateway/API service, idempotency store, request handler | Domain service, transactional DB, unique constraints, ledger, consumers |
| Duplicate input | Same key, same payload per fingerprint rules | Same business ID/transition even across different headers, payloads, or channels |
| Concurrent requests | Must claim key atomically or return in-progress state | Must verify business invariants atomically at commit point |
| Common mistake | Caching response while side effects still ran twice | Hashing payload and treating all identical-looking transactions as one |

**Core insight:** the two layers should **complement**, not replace, each other. A valid idempotent request must still pass authorization, schema checks, business-state rules, and unique constraints.

### Illustrating One Lifecycle

```mermaid
flowchart TD
  A["Client POST + Idempotency-Key"] --> B["API authenticates + determines key scope"]
  B --> C{"Record for same key<br/>already exists?"}
  C -->|Completed same request| D["Return saved/reconciled result<br/>create no new effect"]
  C -->|In progress| E["Wait, report in-progress<br/>or ask retry per policy"]
  C -->|Different request fingerprint| F["Reject invalid key reuse"]
  C -->|Absent| G["Claim key atomically"]
  G --> H["Domain service checks<br/>business operation ID"]
  H --> I{"Business effect<br/>already exists?"}
  I -->|Yes| J["Reconcile/return current result"]
  I -->|No| K["Transaction: unique constraint<br/>+ state + outcome"]
  K --> L["Save request outcome / outbox"]
  J --> L
  L --> M["Return response; support safe retry"]
```

This diagram shows **a typical design**; in practice, authentication, claiming, transactions, outboxes, and responses must coordinate to stop races and crashes. Reading `record absent` and writing separately must never count as an atomic claim.

## 2. Why Do Duplicates Appear Even When the Client Clicks Once?

Application bugs are not needed to produce duplicate requests. In distributed systems, callers often cannot tell whether the server finished when connections drop at the wrong moment.

| Duplicate source | What happens | Risk |
|---|---|---|
| User clicks multiple times | Two clicks emit two HTTP requests | Two orders created if no business boundary |
| Client times out and retries | First request committed, response lost | Caller creates a new operation if generating a new key |
| Gateway/proxy retry | Upstream connection dropped | Second request hits another service instance |
| Mobile offline queue | Syncs the same command repeatedly | Command repeats after restart |
| At-least-once queue delivery | Worker crashes before ACK | Message is redelivered |
| Webhook provider retry | Provider missed 2xx or repeated callback | State/reconciliation runs twice |
| Event replay/rebuild | Consumer rereads old logs | Unintended side effects |
| Two racing workers | Simultaneously handle one business ID | Double commit without constraints |
| Two integrated systems send same business event | Same `externalOrderId` via two API clients | Same order/command created twice |

**Transport duplicate ≠ business duplicate.** Two identical-payload requests can represent **two valid distinct transactions**; conversely, two different-payload requests may target the very same business intent.

## 3. Running Case: Checkout and Payment Capture

Suppose a system accepts:

```http
POST /v1/payment-intents/pi_2048/captures HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: capture-pi2048-attempt-01
Accept: application/json

{
  "amount": 250000,
  "currency": "VND",
  "captureReference": "order_2048"
}
```

For clarity, the contract states:

- `pi_2048` is an established **business payment intent**.
- Business rules permit **only one successful full capture** for this intent. This is a **hypothetical rule**; systems supporting multiple partial captures need a different model.
- `Idempotency-Key` identifies **one client-chosen logical capture request**, not the intent's ID.
- `captureReference` helps reconcile orders, and **does not substitute** for `paymentIntentId` unless specified by the contract.
- Server checks token, tenant, capture permissions, and amount/currency before moving funds.

Initial successful response:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/captures/cap_810
Cache-Control: no-store

{
  "id": "cap_810",
  "paymentIntentId": "pi_2048",
  "amount": 250000,
  "currency": "VND",
  "status": "succeeded"
}
```

If the response is lost and the client **retries with the same Idempotency-Key and request per rules**, the server must not create `cap_811` for that logical submission. Yet what if the user opens another tab and sends `Idempotency-Key: capture-pi2048-attempt-02`? **Key-based request dedup misses it**, so the **business invariant on `pi_2048` must block a second full capture**.

### Three Requests, One Collection Intent

| Request | API key | Business intent | What must happen |
|---|---|---|---|
| Initial | `attempt-01` | `pi_2048` | Create or recognize capture outcome |
| Retry after timeout | `attempt-01` | `pi_2048` | Do not re-run capture; recover response |
| Different tab or different system | `attempt-02` | `pi_2048` | No second capture; domain handles “already captured” |
| Valid payment for another order | `attempt-03` | `pi_2049` | Allowed if all conditions pass |

This example proves **`Idempotency-Key` is not an “absolute duplicate-payment lock”**; it solves only one layer of the problem.

## 4. HTTP Idempotency and Idempotency-Key Are Not Synonymous

Under HTTP semantics, a method is **idempotent** if multiple **identical** requests to a resource have an intended effect equivalent to one request. This is a **method-semantics property**, not a promise of byte-for-byte identical responses.

| Method | Idempotent per HTTP semantics? | Points to note |
|---|---|---|
| `GET` | Yes; also safe | Reads must not create business side effects by design; logs/metrics still change |
| `HEAD` | Yes; safe | Like GET without a body |
| `PUT` | Yes | Replaces resource state to target representation; may produce new ETag/audits |
| `DELETE` | Yes | Repeating delete may return `404` after `204`; final intended effect matches |
| `POST` | **Not by default** | May create a new resource or action every time |
| `PATCH` | **Not by default** | Some patches are idempotent; incrementing or array-appending patches are not |

For instance, `PUT /v1/users/u17/settings` setting `{"theme":"dark"}` usually leads to the same final state when repeated. Yet `POST /v1/wallets/w1/transactions` with the same amount twice may represent **two valid transactions**.

`Idempotency-Key` is an **application/API-layer mechanism** often protecting side-effecting POSTs/PATCHes. Though the header name and TTL behaviors appear across many systems, it **does not automatically make every POST idempotent across all layers**. Specific API contracts must specify which endpoints support it, key format, equivalence matching, and duplicate responses.

### Never Misread “Idempotent” as “Has No Side Effects”

Idempotent **does not mean nothing changes**; it means **repeating the same request creates no extra intended effects beyond one execution**. `DELETE` alters resources; `PUT` writes data. Even on an idempotent endpoint, secondary effects like events, emails, or webhooks must still be guarded if they must not repeat.

## 5. What Should an Idempotency-Key Represent?

The key should represent **one logical request-submission intent**, kept **unchanged by the client across retries** of that exact intent.

Example:

```http
POST /v1/orders HTTP/1.1
Idempotency-Key: create-order-client-7b48
Content-Type: application/json

{"cartId":"cart_71","shippingMethod":"standard"}
```

If the response is lost, the client retries:

```http
POST /v1/orders HTTP/1.1
Idempotency-Key: create-order-client-7b48
Content-Type: application/json

{"cartId":"cart_71","shippingMethod":"standard"}
```

**Never generate a new key per retry** if the goal is continuing the already-sent operation. Conversely, when the user genuinely intends **a new operation**, the client needs a new intent/key per contract.

### Key Scope

A key like `create-order-client-7b48` must not be assumed unique **across the entire Internet** when multiple tenants/clients may collide. The server can define record identity as:

```text
(tenantId, authenticatedClientId, operationScope, idempotencyKey)
```

where `operationScope` is an endpoint/action or API-published namespace. **Pick a consistent scope** so different endpoints do not collide accidentally and callers cannot probe each other's keys.

### Format and Security

- Client-generated keys need sufficient entropy, e.g., random UUIDs, per system requirements.
- Restrict valid length/characters and enforce size caps; prevent huge keys from inflating storage.
- Never put passwords, card numbers, personal data, or secret tokens inside keys.
- Never treat keys as auth tokens; **matching a key grants no right to view another caller's result**.
- Servers must enforce authentication/authorization before replaying sensitive responses.
- Keep keys identical across retries, yet **never reuse a key for two different business intents**.

## 6. Same Key, Different Request: Why Is a Fingerprint Needed?

If a client sends:

```http
POST /v1/payment-intents/pi_2048/captures HTTP/1.1
Idempotency-Key: capture-001
Content-Type: application/json

{"amount":250000,"currency":"VND"}
```

and then sends:

```http
POST /v1/payment-intents/pi_2048/captures HTTP/1.1
Idempotency-Key: capture-001
Content-Type: application/json

{"amount":350000,"currency":"VND"}
```

**this is not a retry of the same request**; the client mutated the content while keeping the old key. The server must never silently return success for the 250,000 VND capture as if 350,000 VND were accepted; nor should it create a new capture under the same key.

A sensible policy compares the **request fingerprint** stored when the key was claimed:

```text
requestFingerprint =
  stableEncode(method, route/target scope, normalizedRequestBody,
               semanticHeadersRelevantToOperation)
```

Define payload canonicalization carefully; do not hash raw JSON bytes if whitespace or object member order carries no contractual meaning. Conversely, **never ignore business-significant fields** like amount/currency, as that conflates distinct operations.

On improper key reuse, return:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/idempotency-key-reused",
  "title":"Idempotency key was reused with a different request",
  "status":409,
  "code":"IDEMPOTENCY_KEY_REUSED"
}
```

`409` is a **reasonable API choice**, not a mandatory status for every system. Document stable error codes, and never leak stored fingerprints, secrets, or old payloads in the response.

## 7. Four Key-Processing States and Retry Semantics

A request-level idempotency mechanism typically tracks:

| Record state | Meaning | Response on retry with same key and fingerprint |
|---|---|---|
| **ABSENT** | No execution recorded within protection window | Claim then execute |
| **IN_PROGRESS** | Request currently processing or unresolved | Wait/`409`/`202`/`Retry-After` per contract; never run in parallel |
| **COMPLETED** | Final outcome reached with info to replay | Return saved outcome or reconcile resource; do not re-execute |
| **FAILED/RECONCILE_REQUIRED** | Error or uncertain whether external effect occurred | Follow verification/status-query policy; never create new effect blindly |

State transitions must reflect **actual effect reliability**. If a request times out after dispatching to a payment provider without getting a result, marking `FAILED` and permitting free retries can double-charge.

### Retry Flow After Lost Response

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant DB as DB / idempotency store
    C->>A: POST capture + key K
    A->>DB: Claim K, validate request
    A->>DB: Commit capture/result + K outcome
    DB-->>A: Committed
    A--xC: 201 Created (response lost)
    Note over C: Client does not know operation succeeded
    C->>A: POST capture + same key K
    A->>DB: Lookup K + fingerprint
    DB-->>A: COMPLETED, cap_810
    A-->>C: Replay outcome per contract
    Note over C: Still only one business capture
```

Replayed replies **may preserve the original status/body/key headers**, or provide an equivalent response per policy. Never promise byte-for-byte identity: `Date`, trace IDs, and operational headers may vary; if the API promises exact `201` and `Location` replay, store and honor that promise.

### Timeout in IN_PROGRESS State

When a second request arrives before the first finishes, **do not run concurrently** just because `COMPLETED` isn't there yet. Return a temporary `409 IDEMPOTENCY_REQUEST_IN_PROGRESS` with retry/backoff guidance, or wait for a bounded interval if the system tolerates it. Status/code names must stay consistent. `Retry-After` need not appear on every `409`; if used, document it.

## 8. Atomic Claim: Where Races Are Often Missed

A flawed implementation:

```typescript
// WRONG: two workers can both see the key absent.
if (!(await cache.exists(key))) {
  await processPayment();
  await cache.set(key, "completed");
}
```

If workers A and B check `exists` before either `set`s, both enter `processPayment()`. **Non-atomic read-then-write is not a reliable idempotency mechanism.**

### Claiming via Unique Constraints or Atomic Primitives

Example schema:

```sql
CREATE TABLE idempotency_requests (
  tenant_id TEXT NOT NULL,
  client_id TEXT NOT NULL,
  operation TEXT NOT NULL,
  idempotency_key TEXT NOT NULL,
  request_fingerprint TEXT NOT NULL,
  status TEXT NOT NULL,
  resource_id TEXT,
  http_status INTEGER,
  response_body JSONB,
  created_at TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (tenant_id, client_id, operation, idempotency_key)
);
```

A transaction attempts an INSERT relying on the unique constraint so at most **one claimant** wins for a `(scope, key)`. The transaction must also define conflict handling, in-progress states, timeouts, and recovery. Avoid holding database transactions open during network calls to a payment provider.

Illustrative PostgreSQL example:

```sql
INSERT INTO idempotency_requests (
  tenant_id, client_id, operation, idempotency_key,
  request_fingerprint, status, created_at, expires_at
)
VALUES (
  :tenant_id, :client_id, 'capture_payment', :key,
  :fingerprint, 'IN_PROGRESS', NOW(), :expires_at
)
ON CONFLICT DO NOTHING
RETURNING idempotency_key;
```

If the insert returns nothing, the server **reads the existing record within the right scope**, checks the fingerprint, and chooses replay/in-progress/conflict. This is **only part of the solution**, not atomicity for all side effects: combine with business transactions, state machines, and recovery.

### Is the Idempotency Store a Cache or a State Ledger?

Using only a Redis/TTL cache risks losing records on restarts/evictions, letting old requests re-run. Acceptable for low-consequence endpoints, yet money or critical assets demand **durable business protection** even if the idempotency cache vanishes. Many designs require durable stores or tying records directly to business transactions.

## 9. Business Deduplication: Invariants Must Outlive Request Keys

For a single full capture per payment intent:

> **Business invariant:** per `tenantId + paymentIntentId`, there may be **at most one successful capture record** of type full capture.

This is a **business-data rule**; it must protect against:

- A client resending with a new key.
- An internal service invoking the use case directly.
- Webhooks or queues reporting the same outcome repeatedly.
- A worker restarting after a crash.
- Two concurrent sessions hitting two instances.
- The idempotency record's TTL expiring.

Model this using a **unique business operation ID**, a state machine, and database constraints:

```sql
-- Illustration for a domain allowing at most one full capture per intent.
CREATE UNIQUE INDEX uq_full_capture_per_intent
ON captures (tenant_id, payment_intent_id)
WHERE capture_type = 'FULL'
  AND status = 'SUCCEEDED';
```

This constraint protects the **final state of one successful full capture** under the hypothetical schema. Yet **alone it cannot stop** two network commands from reaching the payment provider before either is marked `SUCCEEDED`. You need a **reservation/business operation record** atomically claimed before external side effects, governed by a state machine and provider idempotency/reconciliation.

### Avoid Using Request Keys Alone as Business Keys

`Idempotency-Key` is usually client-chosen and may change. Business keys are **established by the domain and system**:

```text
Business effect identity:
(tenant_id, payment_intent_id, full_capture_slot)
```

or a unique `captureOperationId` persisted with the capture intent and propagated across layers.

**Domain correctness beats key syntax.** Where partial captures are permitted, `paymentIntentId` alone is too coarse since multiple valid captures exist; model per-operation `captureOperationId`, capture counts/caps, and corresponding business rules.

## 10. Identical Payloads Do Not Mean Duplicate Business Intents

Suppose a customer buys the same product at the same price and quantity on two different days:

```json
{"sku":"SKU-51","quantity":1,"amount":250000,"currency":"VND"}
```

Two requests share identical payloads **yet represent two legitimate orders**. If the server hashes payloads and blocks every matching hash for 24 hours, the customer cannot place the second order.

Conversely, two requests:

```json
{"paymentIntentId":"pi_2048","amount":250000,"currency":"VND"}
```

```json
{"paymentIntentId":"pi_2048","amount":250000,"currency":"VND","note":"retry from mobile"}
```

have different payloads yet may both request **the very same full capture on `pi_2048`**. The domain must block duplicate effects even when request fingerprints differ.

### Rules for Choosing Business Keys

Ask:

1. Is “the same business action” defined by an **intent ID**, **partner reference**, **transaction slip**, or **data structure**?
2. How many executions are **valid** per entity? One or many?
3. Does an action span multiple stages (`authorize`, `capture`, `refund`)?
4. If amount/currency changes, is it editing the same intent or an invalid new action?
5. Must keys be scoped by merchant/tenant/provider/channel?
6. How long must uniqueness hold, and are there legal/reconciliation rules?
7. Once processed, should reusing the same business ID return the old outcome or a state-conflict error?

Without answering these, **“hash-based deduplication”** is usually an arbitrary guess.

## 11. Uniqueness Must Be Enforced at the Commit Point

Suppose two workers both receive `captureOperationId = capop_17`. Both read “unprocessed” and both create captures. Application-level checks:

```typescript
if (!(await db.captures.exists({ captureOperationId }))) {
  await db.captures.create({ captureOperationId, ...data });
}
```

can race. You need unique constraints/transactions or proven synchronization.

Example table:

```sql
CREATE TABLE capture_operations (
  tenant_id TEXT NOT NULL,
  operation_id TEXT NOT NULL,
  payment_intent_id TEXT NOT NULL,
  amount_minor BIGINT NOT NULL,
  currency TEXT NOT NULL,
  state TEXT NOT NULL,
  provider_reference TEXT,
  created_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (tenant_id, operation_id)
);
```

Notes:

- `amount_minor` is an integer in minor currency units per **the system's currency rules**; never use floats for exact monetary math.
- `operation_id` identifies **one business capture operation**.
- Uniqueness on `operation_id` is one layer; full-capture domains also constrain **at most one active or succeeded full-capture command per payment intent**.
- Depending on business rules, add uniqueness on `tenant_id, payment_intent_id, capture_type` or a reservation table keyed by intent ID.
- Schemas do not enforce authorization or state lifecycles automatically; still verify permissions and state transitions.

### Keeping Internal Writes in One Transaction

When using one consistent database, commit **in the same transaction**:

1. Claim the business operation or conditionally verify state.
2. Write the business ledger/record.
3. Write any outbox event to emit.
4. Write the related request idempotency outcome, if within the same data boundary.

When tables live in different databases, **never claim atomic commits across them** just because code calls two functions sequentially. Use protocols, sagas, or reconciliation.

## 12. A State Machine for Business Operations

Coding “if `SUCCEEDED` is not seen, call the provider” is rarely enough: an **in-progress** state might have already sent a charge request without knowing the outcome yet.

Example states:

```mermaid
stateDiagram-v2
    [*] --> RESERVED: Claim unique business operation
    RESERVED --> REQUESTED: Dispatch with stable provider key
    REQUESTED --> SUCCEEDED: Provider confirmed + ledger written
    REQUESTED --> FAILED_FINAL: Provider confirmed definitive failure
    REQUESTED --> UNKNOWN: Timeout / lost response
    UNKNOWN --> SUCCEEDED: Reconcile confirmed success
    UNKNOWN --> FAILED_FINAL: Reconcile confirmed failure
    UNKNOWN --> REQUESTED: Safe retry with same provider key
    SUCCEEDED --> [*]
    FAILED_FINAL --> [*]
```

This is an **illustrative state machine**, not guaranteed accurate for every provider or payment type. `FAILED_FINAL` applies only with definitive failure proof; mere timeouts require `UNKNOWN` or a reconciling state.

Define rules:

- Who may trigger which state transition under what conditions?
- May the same `operationId` be retried, and does the provider accept an idempotency key?
- What if a webhook callback arrives before the synchronous response?
- Are duplicate callbacks accepted as observations of the same state?
- Refunds and chargebacks are **new business operations** with their own IDs, never deleting capture history.
- Keep append-only audits/ledgers where needed; never silently edit money already moved externally.

## 13. Never Equate “One HTTP Response” with “One Final Effect”

In distributed systems, **no simple universal mechanism** guarantees every HTTP handler, database, queue, emailer, and payment provider executes literally once under all failures.

Common terms:

| Term | What can be guaranteed | Limitations |
|---|---|---|
| **At-most-once delivery** | Does not actively redeliver | Messages may be lost; does not guarantee business success |
| **At-least-once delivery** | Retries to raise processing likelihood | Consumers may receive duplicates |
| **Exactly-once processing** within a bounded scope | May be guaranteed within a specific system/transaction | Does not cover side effects in external systems |
| **Effectively-once business effect** | Despite repeated processing, final business state reflects one effect per invariant | Requires uniqueness, idempotent consumers, reconciliation, clear boundaries |

Describe **observable invariants** rather than slapping on marketing labels like “exactly once.”

A clearer contract example:

> Every capture request for the same `paymentIntentId` maps to at most one active or succeeded full-capture operation. If the provider response is lost, the system reconciles before executing further. Client retries with the same `Idempotency-Key` create no new capture requests within the published protection window.

This is a **testable promise**, unlike vague claims that “the system never processes anything twice.”

## 14. Webhooks and Queues: Duplicate Delivery Must Not Duplicate Business Effects

A payment provider may send a `payment.succeeded` webhook multiple times to ensure delivery.

Example:

```http
POST /v1/webhooks/payments HTTP/1.1
Content-Type: application/json
X-Provider-Signature: <signature>

{
  "eventId": "evt_771",
  "eventType": "payment.succeeded",
  "paymentIntentId": "pi_2048",
  "providerTransactionId": "txn_900",
  "amount": 250000,
  "currency": "VND"
}
```

Consumers should guard at two levels:

1. **Event-level inbox deduplication:** the same `provider + eventId` must not be processed as a brand-new event on each provider retry.
2. **Business-level uniqueness:** a provider might emit **two distinct event IDs** describing `txn_900` or the same intent transition. Never record two charges in the ledger merely because event IDs differ.

### Example Inbox Table

```sql
CREATE TABLE webhook_inbox (
  provider TEXT NOT NULL,
  event_id TEXT NOT NULL,
  tenant_id TEXT NOT NULL,
  received_at TIMESTAMPTZ NOT NULL,
  processed_at TIMESTAMPTZ,
  status TEXT NOT NULL,
  PRIMARY KEY (provider, event_id)
);
```

A unique inbox blocks duplicate event IDs. When handling:

- Verify signature, timestamp/replay window, and tenant mapping **before trusting the payload**.
- Atomically insert/claim the event.
- Apply state transitions and ledger writes per business invariants.
- Mark the inbox processed **in the same transaction** as internal effects when sharing a DB.
- ACK the provider per contract **after durably persisting as required**, avoiding ACKing and then losing the event.
- If processing asynchronously, ACK after **durable persistence to inbox/queue** and process in the background; waiting for entire business completion isn't always needed depending on provider contract.

**Wrong:** receive webhook, return 200 immediately, then enqueue into volatile in-memory queue; crashing in between drops the event without the provider retrying.

### Event ID Differs from Business Operation ID

`evt_771` identifies **an event emission**. `txn_900` identifies **the provider transaction**. `pi_2048` is the **payment intent**. They are not interchangeable:

```text
event ID       -> Prevents reprocessing the same event delivery
transaction ID -> Prevents writing two ledger entries for the same provider transaction
payment intent -> Enforces invariants of the payment intent
```

A sound system knows **which key protects which invariant**.

## 15. Idempotent Consumers and Transactional Inboxes

An at-least-once queue can deliver the same message twice when a consumer crashes before ACK. If a handler does:

```typescript
// WRONG: every delivery increments revenue.
async function onPaymentSucceeded(event: PaymentEvent) {
  await db.dailyRevenue.increment(event.amount);
  await message.ack();
}
```

two deliveries double the revenue counter. Instead of unguarded increments, insert a **ledger entry with a unique transaction ID** and compute totals from the ledger or update aggregates conditionally inside the same transaction.

Conceptual SQL example:

```sql
BEGIN;

INSERT INTO payment_ledger (
  tenant_id, provider_transaction_id, amount_minor, currency
)
VALUES (
  :tenant_id, :provider_txn_id, :amount_minor, :currency
)
ON CONFLICT (tenant_id, provider_transaction_id) DO NOTHING;

-- Update aggregate/outbox ONLY if the INSERT above actually created a row.
-- Check affected rows in application code or use an appropriate CTE.

UPDATE webhook_inbox
SET status = 'PROCESSED', processed_at = NOW()
WHERE provider = :provider AND event_id = :event_id;

COMMIT;
```

A prerequisite is that **the ledger has the matching unique constraint**. This snippet is incomplete on its own: you still need inbox claiming, race protection, payload verification, amount/currency checks, and single-consumer execution guards. With `ON CONFLICT DO NOTHING`, **never blindly proceed to increment aggregates** as if a new charge were inserted.

### Event Ordering Matters Too

A `payment.succeeded` webhook may arrive before `payment.processing`. Deduplication does not solve **out-of-order delivery**. You need a state machine or meaningful versions/timestamps from authoritative sources:

- Never regress from `SUCCEEDED` back to `PROCESSING` merely because an older event arrived late.
- Never use HTTP receipt time to infer business order.
- Query the provider's authoritative state when events appear missing.
- When distinct events represent the same transition, recording them must not duplicate effects.

## 16. Outbox: Committing State and Event-Emission Intent Together

Suppose the order service updates `order.status = paid` and then publishes `OrderPaid` to a broker. If the DB commits yet publishing fails, downstream consumers are never notified. If it publishes before DB commit and the transaction rolls back, the event describes a **non-existent** state.

**Transactional outbox** closes this gap within one database:

```mermaid
sequenceDiagram
    participant A as API / Domain Service
    participant DB as Database
    participant R as Outbox relay
    participant Q as Queue
    participant C as Consumer
    A->>DB: Transaction: update order + insert outbox row
    DB-->>A: Commit
    A-->>A: Return result / store idempotency outcome
    R->>DB: Read unpublished outbox rows
    DB-->>R: Event evt_881
    R->>Q: Publish evt_881
    Q-->>C: Deliver evt_881
    Note over R,Q: Relay/queue may retry<br/>so event is delivered twice
    C->>C: Inbox + business dedup
```

An outbox commits **data and event-emission intent** together; it **does not guarantee the broker or consumer sees the event only once**. A relay can crash right after publishing and before marking the row sent, republishing later. Consumers must still be idempotent.

### When Is an Outbox Enough?

An outbox guarantees not losing **message-emission intent** on DB commit when the relay operates properly. It does not replace:

- Business uniqueness.
- Permission and state checks.
- Consumer idempotency.
- Reconciliation with external payment providers / email / SMS systems.
- Monitoring backlogs or poison events.

## 17. Calling External Systems: Where Atomicity Splits

A payment collection API typically interacts with a PSP (Payment Service Provider). Ordinary SQL transactions cannot **atomically commit** both your database and an independent PSP's system.

Typical risk:

1. Server receives capture and claims `operationId`.
2. Server calls PSP.
3. PSP **captures funds successfully**.
4. PSP response times out.
5. Server assumes failure and sends a **new capture with a new provider key**.

The outcome can be **two charges** if the PSP permits it and your business invariants fail to block issuing the second command.

### Safer Design

- Create a **stable business capture operation ID** before calling the PSP.
- If the PSP supports request idempotency, pass **one stable provider idempotency key** for that operation. Never generate a fresh key on each retry.
- Persist `REQUESTED/UNKNOWN` status whenever the outcome is uncertain.
- Use transaction lookup APIs, webhooks, or reconciliation by `providerReference`/business ID.
- Never start another operation for the same full-capture intent before resolving the previous attempt's state.
- Write ledger entries keyed by unique provider transaction references once success is confirmed.
- Bound retries/backoff; distinguish definitive failures from network timeouts.
- Audit every attempt without turning attempt counts into multiple financial effects.

### Example Reconciliation Table

| Scenario | What can be concluded? | Right action |
|---|---|---|
| PSP returns success + clear transaction ID | Confirmed proof of success | Write/reconcile ledger under unique transaction ID |
| PSP returns definitive failure per contract | That attempt did not capture | Set failed state; business decides next step |
| PSP times out after accepting request | **Unknown** whether charged | Keep UNKNOWN, query/reconcile or retry with same provider key |
| PSP success webhook arrives before sync response | Business has confirmed proof | Sync state; late sync response must not create new effect |
| Two success webhooks with identical ID | Redelivered delivery | Inbox deduplication |
| Two webhooks with different IDs, same provider transaction | Same effect from two deliveries | Business ledger unique constraint |
| PSP allows partial captures | Multiple captures can be valid | Key per capture operation in domain, don't block all captures on intent |

**Never make external side-effect calls inside long-held database transactions** that lock rows indefinitely and cannot roll back the PSP. Use sagas/state machines to separate consistency boundaries.

## 18. Failure-Point Matrix: Where to Deduplicate?

| Failure point | Risk with API key alone | Additional defense layer needed |
|---|---|---|
| Client times out before sending request | May not have reached server | Retry same key; verify status afterward |
| Server commits DB, response lost | Retry gets wrong result if record missing | Persist outcome / reconcile with entity and key |
| API claims key then crashes before business effect | Key stuck `IN_PROGRESS` | Lease/recovery/safe state-based resumption |
| Two instances process key concurrently | Double execution if check-then-set | Atomic claim / unique constraint |
| Two different keys for same payment intent | Both requests pass API dedup | Business operation reservation / unique invariant |
| Idempotency record TTL expires | Old request may look new | Durable business uniqueness |
| DB commits then event publish fails | Consumers unaware of success | Transactional outbox |
| Relay publishes then crashes before ACK | Duplicate event published | Consumer inbox + business dedup |
| Consumer commits ledger then crashes before queue ACK | Event redelivered | Ledger uniqueness, inbox transaction |
| PSP charges yet response times out | May call PSP again | Stable provider key, UNKNOWN + reconciliation |
| Webhook different eventId, same transactionId | Each event passes inbox | Unique business transaction reference |
| Too many concurrent retries | Load spike, lock contention | Backoff/jitter, rate/concurrency budgets |
| Valid new business request with identical payload | False duplicate if hash-deduped | Explicit business ID/intent |
| Caller permissions revoked before replay | Exposes old response if keyed solely by string | Recheck authorization before replay |

The most important line: **no single cache key seals the entire path from HTTP through database, broker, and PSP.**

## 19. TTL: An API's Retry Window Is Not Business Lifetime

Suppose the API retains idempotency records for **24 hours** (illustrative threshold). A capture request is retried after 25 hours with the same key. The record may be gone, so request-level deduplication misses the earlier run. Relying **exclusively** on that record risks duplicate effects.

Business invariants such as “this full capture already succeeded” must generally be protected **at least as long as the business data's lifecycle and retention policies require**, never purged merely on the idempotency cache's TTL.

### What to Publish Explicitly in the Contract

| Question | Example API answer |
|---|---|
| On which endpoints must clients send keys? | Required on POST capture |
| What is the key scope? | By tenant + client + operation |
| At least how long is the key kept? | 24 hours per published policy |
| What happens afterward? | No old-response replay promised; business uniqueness still enforced |
| Can the same key carry a different payload? | No; returns a deterministic error code |
| Retrying while IN_PROGRESS? | Wait/backoff or defined transient error |
| What status/body does a successful replay return? | Saved status/result or current resource per contract |
| Are validation errors cached under the key? | Must be defined per policy |
| Are transient server errors cached forever? | No; define retry/recovery |
| When may expired records be purged? | Per TTL and audit/reconciliation rules |

**Never promise every `500` response will replay forever**, as a transient failure might occur before or after side effects. Systems must classify outcomes into *definitely unexecuted*, *executed*, and *uncertain*.

## 20. Response Contracts When Receiving Duplicates

An API may choose to **replay outcomes**, **return current state**, or **reject conflicts** depending on the situation. Request duplicates and business duplicates must be distinguished.

### Case A: Retry Same Key, Same Fingerprint, Already Completed

```http
POST /v1/orders HTTP/1.1
Idempotency-Key: create-order-a17
Content-Type: application/json

{"cartId":"cart_71"}
```

First call returned `201 Created`, `Location: /v1/orders/ord_71`. Retries can be specified to return **`201` with the same `Location` and stored body**; that is a valid contract.

Another API might return `200 OK` with the current resource indicating prior execution, provided it is **clearly documented**. No universal HTTP rule forces replay statuses to match byte-for-byte.

### Case B: Same Key, Different Fingerprint

Example response:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type":"https://api.example.test/problems/idempotency-key-reused",
  "title":"Idempotency key conflicts with an earlier request",
  "status":409,
  "code":"IDEMPOTENCY_KEY_REUSED"
}
```

Clients must **fix their key usage**, not retry endlessly.

### Case C: New Key, Yet Business Intent Already Processed

Illustrative response:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type":"https://api.example.test/problems/payment-intent-already-captured",
  "title":"Payment intent has already been captured",
  "status":409,
  "code":"PAYMENT_INTENT_ALREADY_CAPTURED",
  "paymentIntentId":"pi_2048"
}
```

Alternatively, the API may **return the existing entity** for consumer reconciliation if the operation is defined as “ensure captured.” **This is a business-contract distinction**; two instances must never randomly alternate between returning `201` and `409`.

### Case D: Request In Progress

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Retry-After: 2

{
  "type":"https://api.example.test/problems/request-in-progress",
  "title":"Request is still being processed",
  "status":409,
  "code":"IDEMPOTENCY_REQUEST_IN_PROGRESS"
}
```

This is an **illustrative policy**. Some APIs return `202 Accepted` with an operation resource to poll, or wait briefly. Never force clients to parse English prose; use stable statuses, codes, and headers.

## 21. Distinguishing Duplicates from Concurrency Conflicts and Validation

Several errors look like “request already exists” yet differ fundamentally:

| Situation | Underlying nature | Handling |
|---|---|---|
| Same key, same request, completed | Retry duplicate | Replay/reconcile; no new effect |
| Same key, different request | Key misuse | `409`/conflict code per contract |
| Different key, same business operation ID | Business duplicate | Reject second effect or return existing entity |
| Same resource, stale version | Optimistic concurrency conflict | `412 Precondition Failed` when `If-Match` mismatches |
| State forbids transition | Business state conflict | `409` with appropriate domain code |
| Schema-invalid payload | Validation error | `400` or `422` per contract |
| Invalid credentials | Authentication | `401` with proper challenge |
| Valid credentials lacking rights | Authorization | `403`/`404` per policy |
| Excessive retry quota | Rate limit | `429`, backoff/`Retry-After` |
| Unknown PSP outcome | Uncertain external outcome | UNKNOWN + reconciliation, never blindly label FAILED |

### `If-Match` Does Not Replace Idempotency-Key

`If-Match` with an ETag checks the **target resource's version** at request time, preventing lost updates. It cannot recognize “a retry of the same transaction-creation POST” if the target resource does not yet exist or uses no ETag.

Conversely, `Idempotency-Key` does not stop two different operations on the same resource from clashing on versions. **Both** may be required:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-rev-7"
Idempotency-Key: change-address-a17

{"shippingAddress":{"city":"Đà Nẵng"}}
```

If the PATCH committed yet the response was lost, retrying with the same key can replay the valid outcome; without a request record and with a changed ETag, the stale `If-Match` returns `412`, prompting the client to reconcile whether that was **its own commit or someone else's update**.

## 22. Security: Keys Do Not Grant Permissions and Duplicates Must Not Leak Data

An idempotency record may store order-creation responses, amounts, or personal data. If caller B guesses caller A's key, the server **must never return A's response** merely because the key matches.

### Protection Layers

- **Scope keys by tenant/client/principal/operation** per contract, never just the client-sent string.
- **Authenticate/authorize every request**, including replayed retries; never check only on the first call.
- **Return only data the caller is currently authorized to view**; if permissions were revoked, map responses appropriately.
- **Never log raw credentials, cards, passwords, or sensitive bodies** alongside keys.
- **Never treat payload hashes as secrets**; hashes leak info if inputs are guessable.
- Cap key length, body size, and number of new keys to prevent store exhaustion/DoS.
- Set TTL and privacy-compliant retention; do not retain all sensitive responses indefinitely just for replay.
- **Error codes must not leak existence** of another tenant's payment intents or orders.
- Separate provider-sent IDs from signature-verified IDs; never trust unauthenticated webhook bodies.

### Key Collisions and Cross-Tenant Data

If storage uses a global `Idempotency-Key`, client B sending `key=abc` can cause conflicts or expose processing state for client A. Proper scoping prevents this. For shared client credentials serving multiple end users, clarify whether replays follow **user or client** and how permission changes apply.

### Abuse Prevention

Attackers may flood millions of new keys to fill storage or leave requests `IN_PROGRESS` forever. Apply per-client/tenant quotas, rate limiting, protection against expensive fingerprinting, reasonable TTLs, cleanup, and concurrent-operation caps.

## 23. Performance and Cost: Durable Deduplication Is Not Free

Request-level idempotency and business uniqueness add overhead:

- Index reads/writes with unique constraints.
- Transaction contention under many same-key requests.
- Storing response bodies or resource references.
- Workers reconciling `UNKNOWN` states.
- Inbox/outbox retention and relay retries.
- Cache misses when state records sit far from request handlers.
- Querying PSPs to confirm external effects.

Optimize for the **right invariant**, not raw speed alone:

1. Use **clearly scoped unique keys** so indexes don't suffer meaningless collisions.
2. Keep stored responses minimal; large resources can replay via references and schema contracts.
3. Never hold database locks across slow network calls.
4. Partition worker processing by business key if helpful, yet **never rely solely on partitioning** for uniqueness.
5. Enforce timeouts/leases/recovery so `IN_PROGRESS` records never hang forever.
6. Run TTL cleanup without purging business ledgers requiring retention.
7. Set rate/concurrency limits against retry storms.
8. Measure claim latency, replay rates, conflicts, and backlogs.
9. Load-test multi-instance concurrency and races, not just single-process unit tests.

### Why Are In-Memory Locks Insufficient?

A mutex inside one process only guards requests hitting **that process**. With autoscaling, two instances have separate memories. For service-wide uniqueness, use shared durable uniqueness/transactions or proven distributed mechanisms paired with database constraints. Distributed locks can expire while workers keep running; **locks alone never replace DB invariants**.

## 24. Pseudocode: Separating Request Handling from Domain Invariants

Design-level TypeScript illustration, not a complete payment library:

```typescript
type CaptureCommand = {
  tenantId: string;           // Taken from authenticated context.
  paymentIntentId: string;    // Business intent, permission-checked.
  amountMinor: number;
  currency: string;
  captureOperationId: string; // Identifies business effect.
};

async function handleCapture(
  actor: Actor,
  idempotencyKey: string,
  command: CaptureCommand
) {
  authorize(actor, "payments.capture", command);
  validateCaptureCommand(command);

  const scope = {
    tenantId: actor.activeTenantId,
    clientId: actor.clientId,
    operation: "capture-payment"
  };
  const fingerprint = fingerprintCapture(command);

  // claimKeyAtomic is CAS/unique insert in a durable store.
  const claim = await claimKeyAtomic(scope, idempotencyKey, fingerprint);

  if (claim.kind === "MISMATCH") throw conflict("IDEMPOTENCY_KEY_REUSED");
  if (claim.kind === "IN_PROGRESS") {
    throw conflict("IDEMPOTENCY_REQUEST_IN_PROGRESS");
  }
  if (claim.kind === "COMPLETED") {
    // Recheck resource permissions/scope before replaying.
    return replayAuthorizedOutcome(actor, claim);
  }

  try {
    // reserveBusinessOperation must protect uniqueness across keys
    // and across instances via transactions/unique constraints.
    const op = await reserveBusinessOperation(command);
    const result = await processOrReconcileCapture(op);

    // Conceptual sketch only; outcome persists per chosen
    // transaction/saga and crash-recovery strategy.
    await finalizeRequestOutcome(scope, idempotencyKey, result);
    return result;
  } catch (error) {
    // Do not mark terminal FAILED if PSP outcome is UNKNOWN.
    await recordRecoverableState(scope, idempotencyKey, error);
    throw mapPublicError(error);
  }
}
```

What copy-pasting this pseudocode **does not automatically guarantee**:

- Atomic commits across the idempotency store and business DB.
- Atomic commits across DB and PSP.
- Recovery when a process crashes after side effects yet before `finalizeRequestOutcome`.
- Signature/webhook validation, full authorization, reconciliation.
- Queue exactly-once or accounting ledger updates.
- Response compatibility once keys exceed TTL.

Production systems need explicitly designed and tested state machines, transaction boundaries, unique constraints, outbox/inbox, and recovery processes.

## 25. Database-Layer Example with Clearer Atomicity

For operations **mutating data only within a single relational DB**, idempotent effects are easier to guarantee. Suppose the use case is “redeem a voucher once” with all state in one DB:

```sql
BEGIN;

-- Ensure operation ID can be used at most once per tenant.
INSERT INTO voucher_redemptions (
  tenant_id, redemption_operation_id, voucher_id, customer_id
)
VALUES (
  :tenant_id, :operation_id, :voucher_id, :customer_id
)
ON CONFLICT (tenant_id, redemption_operation_id) DO NOTHING;

-- ONLY when INSERT actually created a new row:
--   verify voucher is still valid/within quota
--   conditionally decrement voucher remaining_count
--   write outbox row if needed.
-- If conditions fail, roll back the entire transaction.

COMMIT;
```

This SQL deliberately **omits the full update step** because it would break without verifying affected rows, usage limits, ownership, and transaction isolation. Real implementations require:

- **Uniqueness** on operation ID to block repeating the same operation.
- **Conditional updates** on quotas (`remaining_count > 0`) or appropriate locking to prevent two valid operations from overspending remaining uses.
- **Rollback** when conditions fail; never keep a successful redemption record if quota update failed.
- **Outbox** inside the transaction if events must be emitted.
- **Idempotency response layer** so retries neither misreport nor cause secondary effects.

This example shows **operation deduplication** and **racing on remaining quota** are two distinct invariants that must be guarded simultaneously.

## 26. Observability: Counting Attempts vs. Counting Business Effects

If a client retries one transaction 5 times, telemetry may show:

- 5 HTTP requests.
- 1 idempotency key.
- 1 business operation.
- 1 posted transaction.
- 2 webhook deliveries.
- 1 final payment outcome.

A dashboard counting only HTTP requests misleads viewers into seeing 5 transactions. Layered telemetry is needed.

| Metric / log field | Meaning |
|---|---|
| `http_requests_total` | Requests received by endpoint |
| `idempotency_key_claimed_total` | New logical keys accepted |
| `idempotency_replay_total` | Retry responses served from stored results |
| `idempotency_conflict_total` | Key reuse attempts with mismatched fingerprints |
| `idempotency_in_progress_total` | Requests arriving while key is processing |
| `business_operation_started_total` | New business operations initiated |
| `business_operation_duplicate_total` | Domain detections of pre-existing effects |
| `business_effect_committed_total` | Final business effects committed |
| `webhook_duplicate_delivery_total` | Repeated event deliveries |
| `inbox_backlog` / `outbox_backlog` | Queued messages awaiting handling/publishing |
| `reconciliation_pending_total` | Unresolved PSP effects |
| `reconciliation_age_seconds` | Latency spent in `UNKNOWN` state |
| `duplicate_external_charge_incidents` | Actual business incidents needing investigation |

These are **example metric names**, not a mandatory standard set. Never use raw `Idempotency-Key`, transaction IDs, user IDs, order IDs, or sensitive payloads as **metric labels** due to cardinality and privacy. Controlled logs may carry **correlation references** for reconciliation under strict retention and access limits.

### Separating Request Logs from Business Audits

A successful replayed request should leave an audit trace that **the request was replayed**, without **recording a second business effect**. Audits may log “user retried at X” if needed, yet the payment ledger must never increment transaction counts just because retry counts rose.

## 27. What Must API Contracts and OpenAPI Publish?

A minimal contract specification for the capture endpoint:

```yaml
paths:
  /v1/payment-intents/{paymentIntentId}/captures:
    post:
      summary: Request a full capture for a payment intent
      description: >
        Requests with the same Idempotency-Key and matching payload
        are treated as retries during the documented retention window.
        Each payment intent permits at most one full-capture business
        operation. Different keys do not permit duplicate capture.
      parameters:
        - in: path
          name: paymentIntentId
          required: true
          schema:
            type: string
        - in: header
          name: Idempotency-Key
          required: true
          description: >
            Client-generated logical request key. Reuse the same key
            for retries, and never reuse it for a different payload.
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [amount, currency]
              properties:
                amount:
                  type: integer
                  minimum: 1
                currency:
                  type: string
      responses:
        '201':
          description: Capture resource created or replayed as documented
        '202':
          description: Accepted for asynchronous processing, if supported
        '409':
          description: Idempotency conflict or business-state conflict
        '422':
          description: Invalid capture request
        '429':
          description: Rate limited
```

This is an **illustrative excerpt**, not a complete OpenAPI document: it lacks security schemes, response schemas, other status codes, and detailed error bodies. In production, specify:

- Whether keys are required, format limits, scope, and TTL.
- How same-key/same-payload replies behave when completed vs. in-progress.
- How same-key/different-payload requests are handled.
- Once keys expire past TTL, which IDs clients use to reconcile.
- How business operations are identified and constrained for uniqueness.
- How business-duplicate errors differ from key-duplicate errors.
- Synchronous vs. asynchronous behavior, and where resource/operation status endpoints live.
- How PSP/webhook side effects are guarded and reconciled.
- Retry policy: timeouts, 429/503, jitter, max attempts, deadlines, idempotency.

Contracts need not expose database internals, yet must ensure clients **never accidentally create new requests when trying to retry old ones**.

## 28. Automated Testing Matrix

### Request-Level Contract Tests

| Test | Expectation |
|---|---|
| Send initial POST with key K | Executes per permissions, receives business result |
| Retry same K + fingerprint after success | No new effect; replays/reconciles exact result |
| Two concurrent same-K requests hit two instances | Only one claimant executes; the other follows policy |
| Same K with different amount | Rejects key reuse, creates no new capture |
| Same K across different clients/tenants | Scopes never mix or leak responses |
| Invalid or overlong K | Returns appropriate validation error |
| Retry during `IN_PROGRESS` | Never runs the same effect twice |
| Crash after claim before effect | Recovery/lease prevents duplicate runs |
| Crash after commit before response | Retry retrieves exact outcome, still one effect |
| Caller-side network error | Client retries with same key, not a new key |
| Replay after permissions revoked | No data leaked via cached response |
| Request exceeding rate limit | Creates no out-of-policy idempotency records/side effects |

### Business-Level Tests

| Test | Expectation |
|---|---|
| Two different API keys for the same full payment intent | At most one business full capture |
| Two different payment intents with identical amount | Two valid captures if policy permits |
| Identical payload creating two independent orders with distinct intent IDs | Not falsely merged in domain |
| Two workers claim the same business ID | Unique constraint/state machine blocks double effect |
| Webhook delivered twice with same event ID | Inbox processes once in terms of effects |
| Two distinct event IDs sharing one provider transaction ID | Ledger has at most one entry per transaction |
| Out-of-order events | Business state does not regress illegally |
| Queue redelivery after DB commit before ACK | Ledger/aggregates never increment twice |
| DB commit yet outbox relay has not sent | Relay resumes publishing safely |
| Outbox relay publishes twice | Consumer deduplicates |
| PSP timeout after real effect | `UNKNOWN`/reconciliation; never charges again under another key |
| PSP success webhook arrives early | Synchronous handler does not double commit |
| API key record exceeds TTL | Business invariants still hold |
| Partial captures permitted | Not falsely blocked by overly coarse keys |
| Two operations consume final quota unit | Conditional update prevents negative quota |

### Chaos / Fault-Injection Tests

Actively simulate crashes and timeouts at each boundary:

1. After receiving request, before claiming key.
2. After claiming key, before reserving business operation.
3. After reserving operation, before calling PSP.
4. After PSP succeeds, before API receives response.
5. After DB commit, before saving/replaying HTTP outcome.
6. After publishing event, before outbox ACK.
7. After consumer commit, before queue ACK.
8. While a worker reprocesses and tenant/permission policies change.

In each scenario, verify **business effect counts**, **recoverability**, **no lost required events**, and **callers not duplicating side effects**. Testing endpoints only without network failures is insufficient.

## 29. Scenario Exercises

Suppose a payment API retains request keys for 24 hours; each `paymentIntentId` allows only one full capture; provider events carry `eventId` and `providerTransactionId`. The API uses a database with unique constraints, outbox, and inbox.

**Q1.** A client sends a capture with key `K1`. The server collects the money, and the response is lost. Which key should the client retry with, and why?

**Q2.** Two requests use `K1` and `K2` for the same `paymentIntentId`. Is request-level deduplication enough to prevent charging twice?

**Q3.** Two independent orders share `amount`, `currency`, `sku`, and `quantity`. Should we deduplicate by hashing the entire payload?

**Q4.** A client reuses `K1` for 250,000 and then 350,000 VND. How should the server respond regarding key reuse?

**Q5.** Workers A and B both observe `cache.exists(K1) = false`, then both run processing. What is the design bug?

**Q6.** The idempotency record has a 24-hour TTL, and an old request retries after 25 hours. Which defense must still stop duplicate full captures?

**Q7.** The provider resends webhook `eventId = evt_1` three times. Which mechanism stops reprocessing the same delivery?

**Q8.** The provider sends two events `evt_1` and `evt_2` sharing `providerTransactionId = txn_9`. Is unique event ID in the inbox sufficient?

**Q9.** A consumer writes to the ledger successfully and crashes before ACKing the queue. The queue redelivers; how do we avoid double-counting revenue?

**Q10.** The API marks `FAILED` immediately upon PSP timeout, then re-calls the PSP with a new key. What is the primary risk?

**Q11.** The order service commits `Paid` state and crashes before publishing `OrderPaid`. Which pattern fixes potential message loss?

**Q12.** The outbox relay publishes an event and crashes before marking delivered. What must the consumer guarantee?

**Q13.** `If-Match` fails to match the new version. May the client conclude this exact request already committed?

**Q14.** Only one voucher remains for a product, and two valid business operations arrive simultaneously. Is anything needed besides unique operation IDs?

**Q15.** A user's permissions are revoked after the first request. The user retries the same `Idempotency-Key` to read the old response. What must the API do?

**Q16.** A PSP permits multiple partial captures on one intent. Is a `UNIQUE(paymentIntentId)` business constraint appropriate?

**Q17.** A client POSTs three duplicate calls, and the dashboard logs 3 HTTP requests. Does that prove 3 payment transactions occurred?

**Q18.** An API returns `409 IDEMPOTENCY_REQUEST_IN_PROGRESS`. How should the client retry?

### Suggested Answers

1. **Reuse `K1` and the same logical request** within the protection window. If uncertain, reconcile by operation ID; creating a new key can create a new logical operation.
2. **No.** Distinct keys bypass request-level deduplication. A **business operation reservation / unique invariant** keyed by payment intent and state is required.
3. **No.** Two identical-payload transactions can still both be valid. Use distinct intent/order IDs to separate them.
4. **Reject key reuse with differing fingerprint**, e.g., `409 IDEMPOTENCY_KEY_REUSED` per contract; never execute the new amount.
5. **Check-then-set race.** Atomic claiming via unique constraints/CAS and in-progress handling are needed.
6. Durable **business uniqueness / ledger / state machine**, never relying on request-idempotency TTL.
7. **Transactional inbox** with unique `(provider, eventId)` and durable-handling ACK policies.
8. **Not enough.** Two distinct event IDs describe one transaction; the ledger needs uniqueness on **provider transaction ID** / business identity.
9. Use a **unique ledger transaction key**, inbox/transaction, and update aggregates only when a new ledger entry is actually inserted.
10. The PSP may have **already charged successfully**. Timeout is `UNKNOWN`, requiring retrying with the same provider key or reconciling — never blindly creating new effects.
11. **Transactional outbox** recording event intent in the same transaction as `Paid` state, published later by a relay.
12. Tolerate **at-least-once delivery** via inbox and business deduplication; an outbox alone does not ensure consumers receive events only once.
13. **No.** `If-Match` only shows the resource version changed, possibly by another request. Reconcile via idempotency outcomes, operation status, or GET.
14. **Yes.** Unique operation IDs stop one operation from repeating; **conditional quota decrements / locks / isolation** stop two distinct operations from overspending remaining inventory.
15. **Recheck permissions before replaying**; keys do not grant permission to read old responses. Error per authz/privacy policy.
16. **No.** Overly coarse uniqueness blocks legitimate operations. Use distinct `captureOperationId`s plus total-amount and stage limits.
17. **No.** HTTP attempts, idempotency requests, business operations, and committed effects are separate metrics and must be measured separately.
18. **Backoff/jitter, honor `Retry-After` if provided**, keep the same key/fingerprint, cap attempts, and use operation status to reconcile.

## 30. Two-Layer Deduplication Design Checklist

- [ ] Clearly defined **request duplicate** vs. **business duplicate** for the domain.
- [ ] Clients preserve `Idempotency-Key` when retrying the same logical request.
- [ ] Key format, tenant/client/operation scope, retention, and collision policies are published.
- [ ] Same key with differing fingerprint returns a stable error; never quietly returns a misleading response.
- [ ] Atomic key claiming blocks two instances from executing the same effect.
- [ ] Tracks **IN_PROGRESS/COMPLETED/UNKNOWN** states with crash recovery.
- [ ] Replay/reconciliation responses specify status, headers, and bodies per contract.
- [ ] Business operations carry **stable IDs**, never merging all identical payloads blindly.
- [ ] Capture/order/refund count invariants are guarded by transactions, unique constraints, and state machines.
- [ ] Business uniqueness holds even after request idempotency records expire past TTL or caches fail.
- [ ] Domain actions enforce tenant, actor, resource, and state permissions, including on replay.
- [ ] Never treats `If-Match` as a substitute for `Idempotency-Key` or vice versa.
- [ ] External PSP operations use stable provider keys and reconciliation paths for `UNKNOWN` outcomes.
- [ ] Webhooks/queues use event-ID inboxes, while ledgers/business records use dedicated transaction/operation IDs.
- [ ] Inbox processed flags and business effects commit atomically when sharing a DB.
- [ ] Outboxes persist event intent within business transactions, while consumers guard against redelivery.
- [ ] Never promises “exactly once” across multiple systems without proven boundary guarantees.
- [ ] Never writes two charges or double aggregate increments from duplicate retries.
- [ ] Bounds key size, key counts, concurrency, and retry storms; keeps secrets/PII out of logs.
- [ ] Separately monitors HTTP attempts, key replays, business duplicates, committed effects, and `UNKNOWN` backlogs.
- [ ] Tested multi-instance concurrency, timeouts, crashes, and out-of-order/redelivered events.
- [ ] TTL, reconciliation, retention, and compatibility are treated as parts of the API contract.

**Conclusion:** **API request deduplication** allows clients to retry the same request without repeating effects within a published window; **business-level deduplication** ensures one business intent produces no second effect when arriving under another key, via queues/webhooks, or after API records expire. Reliable design needs both: `Idempotency-Key` and atomic claiming at the HTTP boundary, **business identity + unique constraints + state machines** at the commit point, and **outbox/inbox plus reconciliation** across external systems. Only by distinguishing send counts, execution counts, and final effect counts can integration APIs retry safely and preserve long-term consistency.
