# Handling Concurrent Requests Using the Same Idempotency Key

In an integration API, clients frequently resend requests when connections drop, timeouts occur, or it is uncertain whether the server finished processing. If the operation **creates an order**, **records a payment**, or **transfers funds**, uncontrolled retries can create two entities or execute the same side effect twice.

A common solution lets clients send an **idempotency key**: a stable identifier for *one intent to execute an operation*. Upon receiving a request with the same key within the defined scope, the server must process it according to the contract so retries do not inadvertently duplicate side effects.

Difficulty arises when **two or more requests carrying the same key arrive concurrently**, before the first finishes. If both read “key does not exist” and both execute the operation, saving the key afterward is too late. Getting this right requires coordinating **request validation and matching, atomic ownership claiming, state management, replayable outcome recording, and failure recovery**.

This lesson belongs to the **Idempotency, Concurrency, and Consistency** chapter of the **INTEGRATION_API_FUNDAMENTALS** module. Its content aligns with viewing APIs as communication contracts between systems, linking request–response, HTTP, and errors with reliability, security, performance, and compatibility design.

After this lesson, you will be able to explain races involving the same idempotency key, design responses for in-progress or completed duplicates, distinguish content-matching duplicates from mismatched-content duplicates, build safe state-persistence models, and test genuinely concurrent scenarios.

## 1. Distinguishing Idempotency from “Each Request Runs Only Once”

Under HTTP semantics, a method is **idempotent** when repeating multiple identical requests has the same *intended effect on server state* as executing it once. For instance, `PUT` generally has idempotent semantics, `DELETE` is also defined as idempotent, while `POST` does **not by default** possess that property.

This does not mean every call returns the same HTTP status: two `DELETE` calls may return different codes depending on resource state, yet the intended effect is that the resource no longer exists.

With an idempotency key, applications seek a tighter guarantee on operations with side effects:

> Within the published scope and validity window, multiple calls with the **same key and same operation intent** do not create additional side effects for that operation; repeated requests are handled or answered according to the API's policy.

Distinguish carefully:

| Concept | Meaning | What it does not guarantee |
|---|---|---|
| Idempotent HTTP method | Repeating identical requests has the same intended effect | Does not force every response to be identical |
| API idempotency key | Binds multiple attempts to one operation intent | Does not automatically provide exactly-once across all systems |
| Unique constraint | Forbids two records with duplicate keys in a DB | Does not by itself prevent two calls to an external service |
| Retry | Trying again after transport/transient errors | Not automatically safe for POST without idempotency |
| DB transaction | Groups local changes into an atomic commit/rollback unit | Does not extend atomicity over HTTP calls to third parties |

**The key is only an input to the mechanism**, not a self-contained safeguard. The server must actively enforce deduplication, concurrency control, and recovery logic.

## 2. Example: Two Order-Creation Requests Arrive Simultaneously

A retail application sends a request:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: "ord-submit-7bf4c2d1"

{
  "currency": "VND",
  "items": [
    {"sku": "SKU-001", "quantity": 2}
  ]
}
```

In this example, the server specifies that `ord-submit-7bf4c2d1` identifies **one order-confirmation submission**, not every request from the same user. If the user genuinely wants to place another order, the client must use a new key.

Suppose the client hits a timeout and retries while the first request is still running:

```text
Time →
Client A: POST(key=K, body=P) ──────────── processing ─────→ 201
Client B:             POST(key=K, body=P) ── duplicate in progress → ?
```

If the server follows this unsafe flow, two orders can be created:

```text
Request A: SELECT key=K → not found
Request B: SELECT key=K → not found
Request A: INSERT orders → ord_101
Request B: INSERT orders → ord_102
Request A: save result for K
Request B: save result for K (or unique error, yet ord_102 already exists)
```

This is a **check-then-act race**. Checking key existence and executing business work in separate steps **is insufficient**, even if the key table has a unique constraint applied *after* side effects occur.

The objective is that **only one request wins execution rights**; remaining requests must observe the state of the active intent, wait up to a limit, receive an “in progress” response, or receive the saved outcome once complete.

## 3. Three Cases with the Same Idempotency Key

When a new request arrives, do not compare only the key string. Evaluate **key scope** and **operation content** too.

| Situation | Key / scope | Operation content | Previous state | Desired behavior |
|---|---|---|---|---|
| First time | K does not exist | P | None | Only one handler may start |
| In-progress duplicate | Same K | Same P | `PROCESSING` | Do not process twice; report in-progress or wait for result |
| Completed duplicate | Same K | Same P | `COMPLETED` | Return stored result per contract |
| Invalid reuse | Same K | P differs from Q | Any recorded state | Reject; do not turn Q into a new operation |
| New key | K2 differs from K | Same P | K2 absent | Treated as a new intent per contract |
| Different scope | Identical K, different tenant/operation | May match or differ | Two separate key namespaces | Process in independent scopes without cross-tenant leaks |

**Same key with different payload** is a particularly critical failure: replaying the old result may mislead the client into thinking the new request applied, whereas executing the new payload breaks duplicate protection. Reject it clearly at a safe boundary.

### 3.1. Example Request with Different Content

First request sends quantity `2`; second request reuses the key yet changes quantity to `3`:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: "ord-submit-7bf4c2d1"

{
  "currency": "VND",
  "items": [{"sku": "SKU-001", "quantity": 3}]
}
```

Since the system recorded the key with quantity `2`, the `quantity=3` request **is not an equivalent retry**, but a different intent. For example, an API may return `422 Unprocessable Content` or `409 Conflict` per published policy; this lesson picks `422` for **key bound to a different payload**, and `409` for in-progress duplicate requests.

This is an API design choice, not a rule saying every system must use these exact two codes.

## 4. Contracts Must Explicitly State Key Scope and Expiration

Before designing storage, the API must answer **within what scope a key is uniquely meaningful**.

For instance, a key namespace can be:

```text
scope = (
  authenticated_tenant_id,
  client_application_id,
  HTTP_method,
  canonical_operation
)

idempotency_record_identity = (scope, idempotency_key)
```

Components come from **trusted context**, never a client-supplied `tenantId` header. For an account allowed across multiple tenants, consistently define the active tenant and check authorization before accessing records.

Other options:

- Each tenant and operation type has its own namespace.
- Each identity/client application has a separate namespace when outcomes should not be shared across apps.
- Whether the same key may be reused across different endpoints must be published.
- Access permissions and scope must be checked **on every call**, even when merely replaying a response.

Keys must not contain passwords, emails, card numbers, or personal data. Clients can generate sufficiently unpredictable random values, like an appropriate UUID, or internal transaction codes unique per intent. Servers should limit length, character sets, and key creation rates to prevent memory/storage abuse.

### 4.1. Key Retention Is Not Infinite

An API might choose to retain key outcomes for **24 hours from receipt**, for example. That is an **illustrative figure**, not a universal retention standard.

If a client retries the same key **after the record expires and is purged**, the server may treat the request as a new operation. Contracts must state this explicitly. For financial operations, systems may need a unique business identifier outliving the idempotency record to avoid creating duplicate transactions outside the window.

If a record remains in `PROCESSING`, never delete it arbitrarily just because normal TTL elapsed. Incomplete records require dedicated recovery/reconciliation policies and lifecycles.

### 4.2. Representing the Key in HTTP

Lesson examples use the `Idempotency-Key` header as an **API-published contract**. The HTTP ecosystem has specification work around this header; do not assume every server, proxy, or client automatically enforces idempotency upon seeing it. Exact value syntax (such as quoted string vs. token) and length bounds must match the specifications/versions and HTTP tooling used by the service.

Avoid inventing mixed variants like `Idempotency-Key` in headers, `idempotencyKey` in body, and `requestId` in query without explicit precedence rules.

## 5. Request Fingerprints: Confirming “Same Intent”

To verify whether a new request truly matches the request that claimed the key, the server can store a **request fingerprint**:

```text
fingerprint = Hash(
  canonical_method
  + canonical_operation
  + canonical_relevant_request_fields
)
```

This is a conceptual formula only. Precisely define encoding/canonicalization and which inputs enter the fingerprint:

- Which HTTP method and operation/route produces side effects.
- Which path parameters, query parameters, or headers **affect business logic**.
- Body fields parsed, validated, and normalized per contract.
- Whether currency, amount, customer, items, address, discounts, version, and other effect-bearing properties are included.
- Disallowed client fields must be rejected prior to building the fingerprint.

For example, these two JSONs can be considered equivalent **if** canonicalization specifies object key order is insignificant:

```json
{"currency":"VND","quantity":2}
```

```json
{"quantity":2,"currency":"VND"}
```

Never assume all differences are equivalent automatically. For instance, `"2"` and `2` differ in type; arrays may have meaningful order; absent fields and `null` fields may differ in effect; different timestamps may signify a new intent. If requests carry secrets like payment tokens, review fingerprinting policies so raw requests or secrets are not stored solely for comparison.

**Hashing alone does not ensure security:** a hash function does not replace semantic matching, permission checks, or collision resistance. For sensitive data or small guessable input spaces, consider server-keyed HMACs rather than easily offline-guessable digests, guided by your threat model and data policy.

## 6. State Model for a Single Key

An idempotency record may have states:

| State | Meaning | Same key / same fingerprint request |
|---|---|---|
| **Absent** | No request has claimed processing rights | Compete for atomic record creation |
| `PROCESSING` | One execution holds rights; outcome not finalized | Bounded wait or return `409`/in-progress status |
| `COMPLETED` | Business outcome and response finalized | Replay published outcome |
| `FAILED_FINAL` (optional) | Failure determined to be final per contract | Replay or return stored error; never auto-re-execute |
| `UNKNOWN/RECONCILING` (optional) | Unclear whether external side effect occurred | Do not re-run blindly; reconcile before deciding |

A simple model for operations **writing only within one DB transaction** might not persist `PROCESSING` long-term; the pending claim lives inside the open transaction. For long-running work or external systems, durable states and recovery paths are required.

```mermaid
stateDiagram-v2
  [*] --> Absent
  Absent --> Processing: atomic claim
  Processing --> Completed: outcome finalized
  Processing --> FailedFinal: final error saved
  Processing --> Reconciling: timeout/crash, outcome unclear
  Reconciling --> Completed: confirmed effect occurred
  Reconciling --> FailedFinal: confirmed no dangling effect
  Completed --> [*]: safe retention window expired
  FailedFinal --> [*]: safe retention window expired
```

This diagram is an illustrative model; **never automatically reset `PROCESSING` to “absent” after a timeout** when side effects may have occurred. Long execution proves only that completion wasn't observed, not that the operation rolled back.

## 7. Atomic Execution Ownership Before Causing Side Effects

A broken flow:

```text
if not exists(idempotency_key):
    charge_card()
    insert_idempotency_record()
```

It has a race window between `exists` and `insert`. A unique constraint on the key table still cannot rescue double-charged funds if two requests call `charge_card()` before inserting.

### 7.1. Unique Constraints and Atomic Claims

An idempotency table might look like (illustrative SQL):

```sql
CREATE TABLE idempotency_requests (
    tenant_id         TEXT NOT NULL,
    client_id         TEXT NOT NULL,
    operation         TEXT NOT NULL,
    idempotency_key   TEXT NOT NULL,
    request_fingerprint TEXT NOT NULL,
    status            TEXT NOT NULL,
    response_status   INTEGER,
    response_body     JSONB,
    created_at        TIMESTAMPTZ NOT NULL,
    expires_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, client_id, operation, idempotency_key)
);
```

Records need uniqueness in a **DB or store offering linearizable conditional operations**, not merely locks in a single application instance's memory. With 10 instances behind a load balancer, each instance holding its own `Set` or `Mutex` will not stop two requests hitting two different instances.

A conceptually valid claim operation:

```sql
INSERT INTO idempotency_requests (
  tenant_id, client_id, operation, idempotency_key,
  request_fingerprint, status, created_at, expires_at
)
VALUES (
  :tenant_id, :client_id, :operation, :key,
  :fingerprint, 'PROCESSING', :now, :expires_at
)
ON CONFLICT DO NOTHING;
```

If the insert succeeds, that request is the winning claimant; otherwise, the app must **read the existing record and compare fingerprint and status** under suitable isolation. Do not assume `ON CONFLICT DO NOTHING` makes retries safe by itself — it only resolves record-creation races, not finalizing side effects or handling network failures.

### 7.2. Flow When a New Request Arrives

```mermaid
flowchart TD
  A["POST request with Idempotency-Key"] --> B["Authenticate, authorize, and validate"]
  B --> C["Determine scope and fingerprint"]
  C --> D{"Atomic claim by scope + key"}
  D -->|Claim won| E["Execute uniquely; manage state"]
  E --> F["Finalize effect and outcome; COMPLETED"]
  D -->|Record exists| G{"Fingerprint matches?"}
  G -->|No| H["422 per contract: key mismatched payload"]
  G -->|Yes| I{"State?"}
  I -->|COMPLETED| J["Replay stored outcome"]
  I -->|PROCESSING| K["409 in-progress / bounded wait"]
  I -->|UNKNOWN| L["Reconcile; do not auto-rerun"]
```

**Minimum invariant:** No two independent workers may ever hold rights to cause side effects for one `(scope, key)` without extra coordination. Achieving this requires linking locks/claims and execution via transactions, leases/fencing, or properly designed job models; a local mutex or check-then-insert is not enough.

## 8. Two Implementation Models: Local Transactions vs. Async Processing

### 8.1. Case A: Mutating Only One Database

If creating an order and saving the idempotency result happen **within the same database transaction**, atomic commits eliminate the gap where “order created yet result record not finalized.”

Pseudocode:

```text
BEGIN TRANSACTION

try claim (scope, key) via UNIQUE INSERT in transaction
if key exists:
    read committed record's fingerprint + status
    handle per state table
else:
    validate business constraints
    INSERT orders (...)
    build response from saved order
    UPDATE idempotency_record
      SET status=COMPLETED, response_status=201, response_body=...
    COMMIT

return HTTP response
```

In this variant, the initial claim **is not committed separately**; the transaction holds exclusive rights while performing local work and commits **both the order and the outcome**. A competing transaction on the same key waits on the unique constraint/lock; if it times out, the API returns an in-progress status or temporary error per contract.

Advantage: if the process crashes before commit, **both order and record roll back**, so a subsequent attempt can safely re-run locally. If commit succeeds yet the HTTP response is lost, the record already holds the outcome for replay.

Limitation: avoid holding a long DB transaction open while waiting on an HTTP call to an external payment service; long locks and transactions cause contention, deadlocks, or timeouts.

### 8.2. Case B: Side Effects Against External Services

Suppose creating a payment calls a payment gateway over HTTP. No ordinary DB transaction automatically bundles a DB commit and a payment-gateway transaction into one atomic operation.

A common design:

1. In a transaction, create a uniquely keyed request/job and matching **outbox event**; commit atomically.
2. Return `202 Accepted` with a job ID or processing status per contract.
3. A worker claims the job via claim/lease and processes it, attaching a **stable provider idempotency key/transaction reference** when supported by the provider.
4. Durably record the outcome and job status, emitting notifications / allowing client lookup.
5. On timeout, reconcile with the provider via transaction reference or status API before deciding whether to retry.
6. If a worker crashes, recovery resumes processing without causing uncontrolled extra side effects.

```mermaid
sequenceDiagram
  participant C as Client
  participant A as API
  participant D as DB + Outbox
  participant W as Worker
  participant P as Payment Provider
  C->>A: POST /payments (key K)
  A->>D: Claim K + write job/outbox (transaction)
  D-->>A: Commit
  A-->>C: 202 Accepted + jobId
  W->>D: Pick up job with valid claim
  W->>P: Create transaction (stable provider key/reference)
  P-->>W: Result or timeout
  W->>P: Reconcile when outcome unclear
  W->>D: Finalize state/outcome
  C->>A: GET /jobs/{id}
  A-->>C: succeeded/failed/processing
```

With multiple workers, a **timed lease** enables recovery when a worker dies, yet **lease expiry does not guarantee the old worker stopped dispatching side effects**. *Fencing tokens*, optimistic concurrency, unique business references, and provider-side idempotency may be needed. If the provider lacks idempotent/lookup operations, a local DB record alone cannot completely guarantee “call external service exactly once” across network failures.

**Core message:** Distinguish **one local recording of intent** from **one actual effect at an external system**. Correct in the DB yet wrong downstream is still an integration consistency bug.

## 9. Concurrent Requests Arriving Across Multiple Instances

In a distributed system:

```text
                Load balancer
                 /          \
                v            v
             API A          API B
             key=K          key=K
                \            /
                 v          v
               Shared idempotency store
                  UNIQUE(scope, key)
                       |
                       v
                  Business state
```

Requirements:

- Idempotency records live in a **shared store** with atomic claim primitives.
- State and fingerprints must be read with enough consistency to govern retries.
- Never rely solely on local caches or sticky sessions.
- Multiple same-key requests must yield exactly **one claim winner**.
- If the store fails, fail closed or apply a fallback policy that **never duplicates side effects**.

Using Redis with `SET NX`/TTL helps coordination, yet a **standalone Redis lock** does not protect DB transactions, crashes between side effects and saving outcomes, or a stale worker resuming after lock expiry. Understand the guarantees of your specific Redis deployment and combine with unique constraints/business state/transactions for high safety.

## 10. HTTP Responses for Same-Key Requests

Multiple valid designs exist; clients must know exactly which the API chooses.

### 10.1. Initial Request Succeeds

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_101
Cache-Control: no-store

{
  "id": "ord_101",
  "status": "created",
  "totalMinor": 240000
}
```

When the same key and fingerprint arrive **after COMPLETED**, the API may replay `201 Created` with the same business body and `Location`:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_101
Cache-Control: no-store
Idempotency-Replayed: true

{
  "id": "ord_101",
  "status": "created",
  "totalMinor": 240000
}
```

The `Idempotency-Replayed` header is an **illustrative extension** only; never assume it is a required HTTP header or universal standard. Some headers may change per call (such as `Date`, `requestId`). Contracts must specify which fields/headers are saved and replayed, without dropping crucial headers like `Location` if clients rely on them.

Some APIs return `200 OK` on replay rather than repeating `201`. That is also a clean design when explicitly documented, and must never vary randomly across retries.

### 10.2. Duplicate Request While First Is Running

If K remains `PROCESSING`, the API may **wait within bounds** for the outcome, or return an error/status signaling the client to retry with the same key.

Example policy choosing `409 Conflict`:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 2

{
  "type": "https://api.example.test/problems/idempotency-in-progress",
  "title": "Operation is being processed",
  "status": 409,
  "detail": "A request with this key is currently in progress. Do not resend with a different key.",
  "code": "IDEMPOTENCY_IN_PROGRESS"
}
```

`Retry-After: 2` is a retry wait hint per API policy **if supported by the server**; clients should not assume every `409` includes or requires `Retry-After`. If the server uses `202 Accepted` for an accepted job, clients can track via `Location`/status endpoint; `202` does not prove completion.

When waiting on another request, servers need timeouts and quotas so thousands of same-key connections do not tie up resources indefinitely.

### 10.3. Same Key, Different Payload

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/idempotency-key-mismatch",
  "title": "Key was already used for another request",
  "status": 422,
  "detail": "This key is already bound to different request content. Use a new key for a new intent.",
  "code": "IDEMPOTENCY_KEY_MISMATCH"
}
```

Never echo the original raw body or sensitive fingerprint in error responses. If key existence itself could be sensitive across identities, **scope and authorization must prevent one caller from observing another's records**.

### 10.4. Other Errors

| Situation | Common handling |
|---|---|
| Missing key on required operation | `400 Bad Request` per contract |
| Malformed or overlong key | `400`/`422` per policy |
| Invalid authentication | `401 Unauthorized`, without leaking idempotency record state |
| Missing operation permission | `403 Forbidden` or `404` per visibility policy |
| Payload validation error | `400`/`422`; policy must decide whether a record is created |
| Task already running | `409`, bounded wait, or `202` if job accepted |
| Server/downstream overloaded | `429`/`503` where appropriate; use controlled backoff |
| Internal error with uncertain outcome | Never reply claiming definitely unprocessed; reconcile/recover |

**No single HTTP status code solves every idempotency case.** What matters is maintaining a stable contract, clear docs, and enabling clients to decide retries without duplicating side effects.

## 11. Deciding Whether to Save Error Responses

An easily overlooked question: if the first request returns an error, should a retry with the same key receive that error again?

| Outcome | Applicable policy | Considerations |
|---|---|---|
| Committed success | Save and replay outcome | Never execute side effects a second time |
| Validation error before business processing | Usually do not occupy key; or per contract | Lets client fix payload and resend |
| Unauthenticated / unauthorized | Do not expose record state to unauthorized caller | Protects data and stops auth bypass |
| Definitive business denial (e.g., closed) | May finalize error and replay | Should the decision at time T be preserved? |
| Transient `5xx` before side effects | May allow retrying same key | Must know for sure nothing committed/acted externally |
| `5xx` or timeout after unclear side effects | Hold reconciling state | Never treat request as “new” and blindly re-run |

Some APIs save `500` errors too; others save outcomes only once execution started or after commit. **Both policies lead to different retry behavior.** Contracts must state which outcomes count as final, replay scope, and how clients handle uncertain errors.

If a server caches a `500` as final when the side effect actually succeeded, the client is misled. If the server deletes the key immediately after an uncertain error, retries can execute side effects twice. Proper design rests on actual commit confirmation, recovery, and reconciliation.

## 12. Client Retries: Same Key, Same Intent, Backoff

Clients should generate keys **before the first attempt**, persisting them stably across retries of **the same intent**. Never generate a new key on every timeout.

```text
User clicks "Confirm order" once:
    intent_id = checkout_928
    key = K1

Attempt 1: POST /orders, key=K1, payload=P -> timeout
Attempt 2: POST /orders, key=K1, payload=P -> 409 processing
Attempt 3: POST /orders, key=K1, payload=P -> 201 ord_101 (replay)

User places another new order:
    intent_id = checkout_929
    key = K2   (differs from K1)
```

If the first request timed out **after committing**, the client cannot tell from the timeout alone. Reusing the key lets the server locate the finalized outcome instead of creating another order.

### 12.1. Recommended Retry Policy

- Keep the exact key and semantically meaningful payload across all attempts of one intent.
- Do not retry infinitely on `401`, `403`, validation errors, or key mismatches.
- On `409 in-progress`, wait per guidance/backoff; if a status endpoint exists, prefer querying it.
- Use **exponential backoff with jitter**, capping total attempts and wait time to prevent load spikes.
- On `429`/`503` with `Retry-After`, honor that guidance alongside client retry policy.
- For timeouts on write operations, never switch to a new key just to “try faster.”
- When TTL expires with an uncertain outcome, **query/reconcile** via business reference; never assume retries are safe.

### 12.2. What Must the Client Persist?

At minimum, to retry durably across restarts:

| Field | Meaning |
|---|---|
| `intentId` | Application's intent identifier |
| `idempotencyKey` | Key sent to the API |
| `requestParameters` or local fingerprint | Preserves exact business data across retries |
| `attemptCount`, `lastAttemptAt` | Controls backoff and aids incident investigation |
| `resultId`/`status` | Outcome once confirmed |
| `createdAt` | Checks whether still within published TTL window |

Clients must protect sensitive data and store only what is needed. Avoid keeping raw payment tokens long-term; provider token/operation design may be needed for safe retries within payment system constraints.

## 13. Hard Races: Timeouts, Crashes, and Lease Expiration

### 13.1. Two Requests Waiting on a Unique Constraint

Simultaneously, A and B both try to insert `(scope, key=K)`. Because the DB has a unique constraint, only one transaction can commit that record. Depending on isolation level and conflict handling, the second request may block briefly, hit a conflict, or read the committed record.

Never write logic like “if insert affected 0 rows, the first request definitely finished”: the record might still be `PROCESSING`, or the first transaction may have rolled back and B needs to try claiming again. Inspect actual status and transaction conditions, with proper timeouts and exception handling.

### 13.2. Server Crashes After Writing Order Yet Before Saving Key

If the two writes are not in one transaction, this is a common duplication window:

```text
INSERT orders -> COMMIT
process crash
INSERT idempotency result -> never ran

Retry K -> no result record found -> creates another order
```

Local-DB solution: **same transaction** for writing the order and completing the record; or add a **unique business reference** tied directly to the order-creation intent. For external downstreams, use outboxes and target-side reconciliation/idempotency keys.

### 13.3. Client Times Out While Server Keeps Running

A client timeout **does not mean the server canceled**. A disconnected HTTP request can continue executing, commit to the DB, or complete a transaction at an external service.

Therefore, upon receiving a retry of K, the server must examine the real state of the prior execution, never treating a client network error as a safe signal to launch a new run.

### 13.4. Lease Expires While Old Worker Is Still Running

If worker A holds a lease to process K and stalls on the network, the lease may expire and worker B takes over. A may wake up and call the provider. With only a TTL lock, **two workers can trigger external effects**.

You may need monotonically increasing **fencing tokens** or a unique reference at the downstream system to reject late calls from the stale worker, combined with provider idempotency. A fencing token works only if the **sink/target checks** it; storing a token in a DB without validating it where side effects occur is not enough.

### 13.5. Redis/DB Unavailable

If the key store disconnects, choosing to “let business logic run anyway because we couldn't check idempotency” breaks the API's guarantee. For critical operations, usually **fail closed** with a transient error or safe queue, then retry with the same key.

Store timeouts and degradation behavior must be evaluated against side-effect severity; never trade payment safety for short-term `2xx` availability.

## 14. Idempotency Does Not Replace Resource-Level Concurrency Control

Two requests with **different keys** can still race while editing the same resource. Example:

```text
A: PATCH /accounts/acc_10, key=K1, set displayName="An"
B: PATCH /accounts/acc_10, key=K2, set displayName="Bình"
```

Idempotency keys stop each intent from running twice, **not deciding which update wins first or last**. To prevent lost updates, use `ETag`/`If-Match`, version columns, optimistic concurrency, unique constraints, and business-appropriate transactions.

Example:

```http
PATCH /v1/accounts/acc_10 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "v7"
Idempotency-Key: "profile-change-928"

{"displayName":"An"}
```

Here:

- `If-Match` enforces “update only if the representation is still version v7” per HTTP semantics.
- `Idempotency-Key` identifies the same intent across retries.
- Authorization still determines whether the caller can edit the account and `displayName`.

When the first request **succeeded** and is retried with the same key, the server should replay the finalized result **before re-evaluating the `If-Match` precondition as a fresh operation**, after performing required authentication/scope checks. Otherwise, the retry might fail with `412 Precondition Failed` because the first success bumped the version, even though that very request is what needs replaying. Document check ordering explicitly and implement consistently.

### 14.1. Risks Keys Do Not Solve Automatically

- Two valid requests with different keys both consuming the last item in stock.
- Transaction A debiting and transaction B concurrently crediting across two separate services.
- The same provider webhook delivered with a different event ID for the same transaction.
- A client deliberately creating many new keys to bypass a “one transaction per request” limit.
- Two different updates causing a lost update on the same record.

These situations require business constraints, rate limits, consistency/concurrency controls, and additional reconciliation.

## 15. Securing Idempotency Keys and Stored Data

Idempotency keys are not credentials, yet systems still must protect them because keys can become **references to business outcomes**.

### 15.1. Checking Permissions on Replay

When a caller resends K, the server must authenticate and enforce appropriate scopes/permissions. **Never return results solely on seeing the key**; doing so could expose orders, amounts, or personal info if keys are guessed/copied.

Replayed results must also obey privacy policies:

- Do not replay bodies with sensitive info to callers whose permissions were revoked if policy forbids it.
- Never disclose key existence across other tenants.
- Never trust client body/request headers to derive scope.
- If permissions may change between calls, publish how replays are handled and whether outcomes can be denied after revocation.

### 15.2. Storage Resources and Abuse Prevention

Systems can have their idempotency stores flooded with many new keys. Therefore:

- Limit key length and format.
- Enforce rate limits/quotas per tenant/client app.
- Create records only after appropriate validation checks, avoiding storing floods of junk errors.
- Apply TTLs and state-aware safe cleanup policies.
- Never store raw Authorization headers, payment tokens, or unnecessary PII in records.
- Encrypt sensitive data at rest and restrict read access to records.
- Monitor rates of new keys, replays, mismatches, in-progress, and unknowns to spot anomalies.

High-entropy keys reduce accidental collisions and key-probing attacks; they **do not replace** authentication/authorization.

## 16. Consistency of Replayed Responses

A real response may contain elements that change over time:

| Response part | How can it be replayed? | Notes |
|---|---|---|
| Business outcome `status code` | Store and return per contract | E.g., `201` for successful order creation |
| `orderId`, `Location` | Keep stable | Never generate a new ID on retry |
| Finalized values (price, currency) | Keep from initial outcome | Avoid recalculating against current prices |
| `Date`/`requestId` | May differ per response per policy | Separate call correlation from business outcome |
| Security/caching headers | Must apply accurately per response | Never blindly copy stale headers |
| Current resource status | May have changed since first call | State clearly whether replaying initial snapshot or latest state |

For example, an order created successfully returns `status="pending_payment"`; five minutes later a webhook updates it to `paid`. When retrying order creation with key K, if the API promises to **replay the original response**, it may continue returning `pending_payment` in the stored body. Clients must call `GET /v1/orders/{id}` for the **current** status. Never confuse “the creation call's outcome” with “the latest resource representation.”

If an API chooses “replay ID yet read latest state,” that is a different contract requiring clear documentation plus appropriate permission and caching checks.

## 17. Testing Real Races, Not Just Sequential Calls

A test sending A to completion and then B does not prove safety when A and B arrive **simultaneously**. Test with synchronization barriers / load generators so two requests contend for the claim nearly simultaneously across multiple instances.

| Test case | Setup | Invariant to verify |
|---|---|---|
| Two K/P requests simultaneously | A and B hit two different instances | Only one side effect, one business outcome |
| Many concurrent K/P requests | 50 requests sharing key | Does not create 50 orders; every response follows contract |
| Replay after COMPLETED | Re-send K/P | No new creation, returns finalized result |
| K/P in progress | Hold worker A slow; send B | B waits bounded / gets in-progress; does not execute |
| Concurrent K/P and K/Q | Two different payloads, same key | Does not apply Q as a new intent; mismatch handled |
| Same key, different tenant | Tenant A and B both send K | Never shares outcomes or leaks data |
| Same key, different operation | POST orders and POST payments share K | Scope/namespace behaves per contract |
| Missing key | Endpoint requiring key | Input error before side effects |
| Overlong key | Header exceeds limit | Safely rejected without bloating store |
| Crash before DB commit | Kill worker mid-transaction | Rolls back both business state and key outcome |
| Commit succeeds, HTTP response lost | Drop connection after commit | Retry same K recovers exact order ID |
| Crash after external side effect | Provider succeeds, API times out | Does not charge twice; reconciles |
| Lease expires | A stalls, B acquires new lease | Fencing/provider reference protects effect |
| Idempotency store unavailable | Disconnect DB/Redis | Does not process uncontrollably |
| TTL expired | Retry an old key | Follows contract; re-execution risk understood |
| Payload changes JSON key order | P and P' object-equivalent | Fingerprint behaves per published canonicalization |
| Payload changes business value | `quantity` 2 → 3 | Reports mismatch |
| Precondition `If-Match` | Retry after first call bumped version | Replays without re-evaluating as a new request |
| Revoked permission | Caller retries after revocation | Never exposes unauthorized response |
| Different keys, same resource | A and B update stale version | Concurrency control prevents lost updates |
| Retry overload | Many clients get `409`/`429` | Backoff and connection limits apply |
| Validation error | Schema-invalid body with K | Record saved/skipped per policy, zero side effects |

### 17.1. Testing Data Reconciliation, Not Just Status Codes

After concurrency tests, verify:

1. How many order/payment records were actually created?
2. How many times was inventory deducted or ledger posted?
3. How many events/outbox messages were emitted?
4. Did any downstream call create two side effects?
5. What state and fingerprint does `idempotency_requests` hold?
6. Does the replayed response match the exact resource ID and finalized values?
7. Can all lingering `PROCESSING/UNKNOWN` states be recovered?

A test observing “A returned 201, B returned 409” **is not enough**: B might have executed side effects before returning the error. Verify side effects in the system of record and relevant downstreams.

## 18. Common Design Mistakes

**Simply SELECTing to see if the key exists before executing.** Two concurrent requests can both see “not found”; atomic claim/unique constraint before side effects is required.

**Writing the idempotency record after calling the payment provider.** Timeouts/crashes lose the record even though money was charged. Use downstream references/idempotency and reconciliation.

**Locking only in one instance's memory.** Other instances still execute the same key; a shared store with proper atomicity is needed.

**Replaying blindly on matching key regardless of payload.** Misleads clients into thinking a different request applied; fingerprints and mismatch policies are needed.

**Switching to a new key upon seeing `409`.** Breaks retry protection for the same intent; wait/backoff and keep the old key.

**Deleting keys when processing takes too long.** The old worker may still be running; use unknown/reconciliation states and lease/fencing policies.

**Assuming a unique DB key protects the payment gateway too.** Unique constraints only govern local data; provider idempotency/reconciliation is still needed.

**Treating every `500` as “nothing happened.”** Side effects may have committed; never retry with a new key without verifying.

**Thinking idempotency fixes all concurrency bugs.** Different keys can still race on the same resource; versioning, constraints, and transactions are needed.

**Using keys as access tokens to fetch results.** Authenticate, authorize, and enforce tenant isolation before replaying.

**Not publishing TTL.** Clients won't know whether retrying the same key a day later is still protected.

## 19. Case Study Exercise: Concurrent Payment

Suppose a system has `POST /v1/payments`. A client wants to pay order `ord_500` for 450,000 VND, creates key `pay-ord500-attempt1`, and sends the request. Two connections simultaneously send K/P; one connection times out after the provider may have charged the money.

Questions:

1. Should both requests call the provider because both are properly authenticated?
2. If the server already sees K yet the second request changes amount to 500,000 VND, how must it respond?
3. When timing out before the provider responds, should K be deleted so the client can retry?
4. How do you detect whether the real payment already exists?
5. After 24 hours if record K expires, is the old request guaranteed not to create a new transaction?

**Solution outline:**

1. No. Claiming K must be arbitrated atomically; only one flow owns execution rights for the intent.
2. Reject the mismatch; amount is a field that must participate in the fingerprint.
3. Never delete blindly. Keep an unknown state and reconcile before continuing.
4. Use a unique business reference and the provider's status/idempotency API where supported, plus durable local persistence.
5. No automatic guarantee. Publish a clear TTL policy and rely on a more durable business identifier if duplicate-payment risk spans longer periods.

This exercise shows idempotency is **a contract over intent and processing mechanisms**, not merely a header field.

## 20. Checklist When Designing Concurrent Same-Key Handling

- [ ] Identified which operations need idempotency keys and what constitutes one **operation intent**.
- [ ] Published key format, length, generation method, scope, and TTL.
- [ ] Scope binds tenant/client/operation from trusted identity, not self-reported input.
- [ ] Fingerprint covers all business-affecting parameters with clear canonicalization.
- [ ] Same key with differing payload is rejected; never executed as a new intent.
- [ ] Atomic claim or unique constraint runs **before** side effects.
- [ ] Multiple instances share a consistent coordination/outcome store.
- [ ] Duplicate `PROCESSING` requests never run in parallel; bounded wait/timeout and clear in-progress responses exist.
- [ ] Duplicate `COMPLETED` requests receive finalized results per replay policy.
- [ ] Business writes and record finalization are atomic when sharing a DB; no post-commit lost-outcome window.
- [ ] External DB side effects use outbox/reference/target idempotency and reconciliation paths.
- [ ] Leases/timeouts/crashes cannot cause two workers to duplicate side effects; fencing exists where needed.
- [ ] Clients keep key/payload intact on retries, apply backoff/jitter, and know when to stop.
- [ ] `409`/`422`/`429`/`503` errors have stable semantics and structure.
- [ ] Policies for saving/replaying terminal failures and handling unclear outcomes are published.
- [ ] Replays still pass authentication/authorization and never leak cross-tenant data.
- [ ] TTL, store quotas, cleanup, and privacy impacts have been evaluated.
- [ ] Different-key intents updating the same resource have separate concurrency controls (ETag/version/transaction).
- [ ] Real concurrent race tests exist and verify **actual side-effect counts**, not just HTTP codes.
- [ ] Metrics exist for claim wins, duplicates, mismatches, processing timeouts, replays, unknowns, and reconciliations.

**Conclusion:** When two requests sharing an idempotency key arrive concurrently, the system must **accurately identify the same intent, arbitrate execution rights atomically, and prevent losing requests from causing side effects**. Once the operation completes, the server replays the outcome per contract; while state is uncertain, it reconciles rather than arbitrarily re-running. This design is trustworthy only when paired with transactions, concurrency control, downstream safeguards, and real recovery mechanisms.

### References

- **RFC 9110 — HTTP Semantics**: idempotent method semantics, `409 Conflict`, `422 Unprocessable Content`, `202 Accepted`, and `Retry-After`. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs**: `application/problem+json` error structure. https://www.rfc-editor.org/rfc/rfc9457
- **RFC 9111 — HTTP Caching**: distinguishing application replay from ordinary HTTP caching. https://www.rfc-editor.org/rfc/rfc9111
- **RFC 7232 — HTTP Conditional Requests** and updates in RFC 9110: update preconditions/ETags do not replace idempotency keys. https://www.rfc-editor.org/rfc/rfc7232
- **PostgreSQL — INSERT / ON CONFLICT**: atomic uniqueness and conflict behavior in PostgreSQL transactions. https://www.postgresql.org/docs/current/sql-insert.html
- **OWASP API Security Top 10 (2023) — API4: Unrestricted Resource Consumption**: quotas/rate limits and resource protection under retries. https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/
