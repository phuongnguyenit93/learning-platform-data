# Testing Idempotency, Update Contention, and Concurrent Requests

## 1. Two Simultaneous Requests Can Trigger Bugs That Sequential Tests Miss

An inventory system has 5 units of product `sku_19` available to reserve. One staff member clicks “Reserve 4 units for packing,” the connection drops, and the app retries the request. Simultaneously, another staff member reserves 3 units.

```http
POST /v1/stock-reservations HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: reservation-intent-901
Content-Type: application/json

{
  "orderId": "ord_401",
  "sku": "sku_19",
  "quantity": 4
}
```

If both copies of the **same intent** execute, the server might reserve 8 units instead of 4. If two **different intents** both read “5 remaining” and each writes an independent decrement, total reservations can hit 7, exceeding 5.

These are two distinct failure modes:

- **Duplicate intent:** two requests sharing `Idempotency-Key` represent **one** reservation and must not create two reservations.
- **Resource contention:** two requests with **different keys** are each individually valid yet must not jointly violate the reservable stock invariant.

A test sending POST once and receiving `201 Created` **proves neither property**. Sending two POSTs sequentially still fails to prove correctness when they arrive **concurrently**, when workers crash, or when the first response is lost.

**API design quality is not judged by JSON schemas alone.** Contracts must specify retry semantics, commit ordering, conflict outcomes, and how consumers recover from network faults.

The lesson **“Testing Idempotency, Update Contention, and Concurrent Requests”** belongs to the chapter **Contract Testing and Design Quality Evaluation** of `INTEGRATION_API_FUNDAMENTALS`. The module focuses on designing APIs as **communication contracts between systems**, from request–response, exchanged data, and HTTP to errors, versioning, compatibility, security, reliability, performance, and practical integration needs.

After this lesson, you will be able to:

1. Distinguish idempotency, optimistic concurrency, atomicity, isolation, and delivery.
2. Design and test `Idempotency-Key`, fingerprinting, retention, replay, and in-flight requests.
3. Test races with identical keys, distinct keys, and identical resources with differing payloads.
4. Use `ETag`, `If-Match`, `412`, `428`, and `409` accurately by semantics.
5. Simulate post-commit timeouts, crashes, retries, multi-instance setups, and upstream side effects.
6. Write contract tests verifying both **HTTP responses and business invariants**.

## 2. Define Idempotency by Effect, Not by Response Bytes

An operation is **idempotent** if executing semantically identical requests multiple times yields the **same intended effect** on the server as executing once. It does not require every byte of the response to match identically.

Example setting a value:

```http
PUT /v1/user-preferences/theme HTTP/1.1
Content-Type: application/json

{"theme":"dark"}
```

Resending this request keeps `theme = dark`. Conversely, “increment quantity by 1” is typically non-idempotent:

```json
{"incrementBy": 1}
```

Sending it twice can add two units.

| HTTP Method | Relevant Semantics | Testing Focus |
|---|---|---|
| `GET`, `HEAD`, `OPTIONS` | Safe and idempotent per HTTP semantics | No caller-requested business mutations; auxiliary logs/metrics do not break the concept |
| `PUT` | Idempotent intended effect for identical requests | First/subsequent response status may differ; still needs concurrency control |
| `DELETE` | Idempotent intended effect | `204` first time, `404` next time may fit contract |
| `POST` | Not idempotent by default | API-level idempotency can be designed via keys/intents |
| `PATCH` | Not idempotent by default | Depends on patch operation, semantics, and preconditions |

Distinguish:

- **Idempotent effect:** retrying one intent never duplicates its effect.
- **Response replay:** server may return the originally committed status/body/`Location`; this is an **additional policy**.
- **Exactly-once execution/delivery:** not automatically guaranteed by HTTP or a header key alone; network/queue layers can redeliver.

Real APIs generally aim for **one business effect per identifiable intent**, achieved via deduplication, transactions, unique constraints, and reconciliation.

## 3. Idempotency and Update Contention Are Two Distinct Problems

```text
A. Two requests with same key and same payload:
   reserve(ord_401, sku_19, qty=4), key=K
   reserve(ord_401, sku_19, qty=4), key=K
   → One intent, multiple transmissions.

B. Two requests with different keys:
   reserve(ord_401, sku_19, qty=4), key=K1
   reserve(ord_402, sku_19, qty=3), key=K2
   → Two independent intents contending for the same 5 units of stock.
```

Idempotency keys prevent **duplicate intent A**; they do not prevent K1 and K2 from jointly violating stock invariants. Solving B requires **atomic conditional writes/transactions, version guards, locks, or invariant constraints**.

Conversely, even a strict inventory transaction can still deduct twice if two requests represent one intent and the server fails to recognize the duplicate.

| Property | Verification Question |
|---|---|
| Deduplication | Sent N times, how many side effects does one intent produce? |
| Atomic transition | Do two operations competing for one resource break invariants? |
| Optimistic concurrency | Are updates using stale versions rejected? |
| Durability | After a crash post-commit, can outcomes still be retrieved? |
| Isolation | Can two tenants collide on keys or read each other's outcomes? |
| Recovery | Can a client look up/reconcile after a timeout? |
| Availability | When ledger/lock/store fails, does the server fail safely or duplicate effects? |
| Ordering | Where is request/event ordering guaranteed? |

## 4. Designing the Idempotency-Key Contract for Reservation POSTs

Request:

```http
POST /v1/stock-reservations HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: reservation-intent-901
Content-Type: application/json
Accept: application/json

{
  "orderId": "ord_401",
  "sku": "sku_19",
  "quantity": 4
}
```

On creation success:

```http
HTTP/1.1 201 Created
Location: /v1/stock-reservations/res_901
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "res_901",
  "orderId": "ord_401",
  "sku": "sku_19",
  "quantity": 4,
  "state": "ACTIVE"
}
```

**The header here is an API-level agreement**: naming `Idempotency-Key` alone does not define namespace, retention, fingerprinting, replay behavior, or in-progress handling.

Publish explicitly:

- Which endpoints/commands require keys.
- Key format, length, generation rules, and scope.
- Criteria for **two payloads sharing the same meaning**.
- Behavior for same key/same payload vs. same key/different payload.
- Behavior when the initial intent is still in progress.
- Which statuses/bodies/headers replay vs. recompute.
- Which outcomes persist (success, business error, uncertain 5xx).
- Dedup record TTL and when TTL starts ticking.
- How to look up outcomes by resource ID/business intent when responses drop.

Never write simply “supports idempotency” and leave every SDK guessing.

## 5. Key Scope Must Enforce Identity and Tenant Boundaries

A ledger must never key solely by:

```text
key = "reservation-intent-901"
```

when multiple tenants or clients might send the same string. An internal namespace:

```text
dedupScope = (
  verifiedTenantId,
  verifiedApplicationOrPrincipalScope,
  operationName,
  idempotencyKey
)
```

Actual scope follows the business contract: per tenant, client, principal, or business intent. Derive scope from **authenticated identity**, never trusting self-declared `X-Tenant-Id` headers.

Three required tests:

1. **Same tenant, same client, same key and payload:** one intent.
2. **Different tenant, same key string:** never replays each other's responses; treated as two independent intents.
3. **Same tenant, different app/user:** applies published dedup scope without leaking outcomes across callers.

Keys should avoid collisions and **stay constant across retries of the same intent**. Never use raw bearer tokens as keys or log values. **Knowing a key is not proof of permission** to read the created reservation.

## 6. Fingerprinting: Same Key, Same Request Meaning?

```json
{"orderId":"ord_401","sku":"sku_19","quantity":4}
```

and:

```json
{"orderId":"ord_401","sku":"sku_19","quantity":5}
```

differ in intent. Returning a reservation of 4 for a request asking for 5 misleads the client; creating a second reservation under the old key breaks deduplication.

Fingerprints can be computed as:

```text
fingerprint = hash(
  operation + normalizedMeaningfulInput + trustedScope
)
```

Design decisions required:

- Does JSON property order matter?
- Are `4` and `4.0` equivalent when the schema specifies integer?
- Do `null` vs. missing fields differ semantically?
- How are defaults accounted for?
- Are currency, locale, filters, or result-affecting headers included in the fingerprint?
- For file uploads, which digest and object version apply?
- Is Unicode normalization applied?

No single normalization suits every API. Hashing **raw bytes** may treat two semantically identical JSONs as distinct, whereas overly aggressive normalization can merge two meaningfully different requests. Pick a policy, publish it, and test it.

Never log full raw bodies containing tokens or PII to debug fingerprints. Log match/mismatch codes and safe hashes/identifiers per policy.

## 7. State Machine of an Idempotency Ledger

```mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> IN_PROGRESS: Atomic claim key
    IN_PROGRESS --> COMPLETED: Persist outcome
    IN_PROGRESS --> RECOVERING: Crash / uncertain outcome
    RECOVERING --> COMPLETED: Reconcile committed effect
    RECOVERING --> FAILED_FINAL: Verified terminal failure
    IN_PROGRESS --> FAILED_FINAL: Terminal error per policy
    COMPLETED --> [*]: End retention
    FAILED_FINAL --> [*]: End retention
```

This is an **illustrative application model**, not HTTP states. `FAILED_FINAL` must never be assigned automatically to every HTTP 500 before verifying whether side effects committed.

Pseudocode:

```text
authenticate, authorize, validate input
scope = deriveTrustedScope()
fingerprint = normalizeAndHashIntent()

entry = atomicCreateOrRead(scope, key)

if new entry:
    perform recoverable intent
    persist outcome + corresponding ledger result
    return contract response

if entry.fingerprint != fingerprint:
    reject key reuse mismatch

if entry is IN_PROGRESS:
    wait / return 202 status / 409 in-progress per policy
    NEVER execute duplicate effect

if entry is COMPLETED:
    recheck access and return agreed result/status
```

When the ledger and side effects live in separate transactional systems, outbox/inbox/reconciliation is also needed; this pseudocode does not magically provide cross-system atomicity.

## 8. Retry Responses Require Explicit Policies

| Situation | Example Response Option | Mandatory Invariant |
|---|---|---|
| New intent succeeds | `201` + `Location` + resource body | Creates one reservation |
| Same key/payload after completion | Replay `201` or return `200`/resource per contract | Zero new resources created |
| Same key/payload while in flight | `202` + status URI, `409` in-progress, or bounded wait | Never runs a second effect |
| Same key/different payload | `409`/validation error per contract | Never merges two intents |
| Missing key on required endpoint | `400` per contract | Never silently invents a key |
| Key past retention | May be treated as new intent | Client understands duplicate risk |
| Outcome uncertain after crash | Processing/reconciling status | Never falsely reports definitive failure |

No single HTTP status fits every duplicate branch. Each API must define behavior so SDKs never guess.

### Replay Need Not Replay Every Header

An API may replay:

```http
HTTP/1.1 201 Created
Location: /v1/stock-reservations/res_901
Content-Type: application/json
Cache-Control: private, no-store

{"id":"res_901","orderId":"ord_401","sku":"sku_19","quantity":4}
```

`201` on a retry is a replay of the saved outcome, **not meaning a new creation occurred**. `Date`, trace IDs, or short-lived download URLs may differ; define fixed vs. recomputed parts in the contract.

If the underlying business resource changed state after the first request, specify whether retries return the **initial snapshot** or **current representation**; never let clients mistake a stale replay for live state.

## 9. Two Concurrent Requests with Same Key: Atomic Claim on Shared Storage

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API A
    participant B as API B
    participant DB as Shared ledger DB
    C->>A: POST reserve key K
    C->>B: POST reserve key K
    A->>DB: Atomic insert K + fingerprint
    B->>DB: Atomic insert K + fingerprint
    DB-->>A: A wins unique constraint
    DB-->>B: Key exists / IN_PROGRESS
    A->>DB: Commit one reservation
    A-->>C: 201 res_901
    B->>DB: Check K result/status
    B-->>C: Replay or in-progress response
```

An in-memory map per API instance **is insufficient** if a load balancer routes retries to another instance. Atomic claims must cover the multi-instance/multi-region scope promised by the contract.

Tests must verify:

- At most one owner gains permission to execute the effect.
- Same key/payload never creates two reservations or two inventory deductions.
- A second request arriving while the first runs never executes the intent.
- Crashes/lease expirations prevent old and new workers from both committing (fencing/versioning).
- Authorization is never skipped during replay, even if keys collide across tenants.

**Two sequential POSTs test only post-completion replay**, never proving atomicity under concurrent key contention.

## 10. Same Key, Different Payload Arriving Concurrently

```text
Request A: key=K, quantity=4
Request B: key=K, quantity=5

Requirements:
- At most one intent is accepted.
- The other request receives mismatch/conflict.
- Never create both reservation 4 and 5 under the same key.
- Fingerprint is never overwritten by the losing request.
```

Race bugs arise when servers do:

```text
if key not found:
    perform business effect
    insert ledger record
```

Both requests can read “not found” and run the effect. **Atomic key claiming** must precede or tightly couple with execution/recovery by design.

Schedulers do not guarantee A always beats B. Tests should accept **either A wins/B conflicts or B wins/A conflicts** as long as invariants hold. To force A to win, control commit timing via a barrier/hook rather than `sleep(100)`.


## 11. Lost Response After Commit: Uncertain Differs from Failed

A request can commit cleanly while its `201` response disappears in transit. The client sees only a timeout, **with zero proof** the server rolled back.

```mermaid
sequenceDiagram
    participant C as Client
    participant API as Reservation API
    participant DB as Business and ledger DB
    C->>API: POST key=K
    API->>DB: Commit res_901 + ledger K
    DB-->>API: Commit success
    API--xC: 201 response lost
    Note over C: Outcome unknown
    C->>API: Retry same key K, same payload
    API->>DB: Lookup ledger K
    DB-->>API: res_901 already committed
    API-->>C: Replay res_901 or current status per contract
```

**Never mint a new key for the same intent merely because HTTP timed out.** Doing so causes the server to treat it as a second reservation.

### Test Different Failure Windows

| Disruption Point | What to Verify |
|---|---|
| Before request reaches server | Zero effects; retry with same key may execute |
| After atomic claim, before business commit | Recovery detects intent in-flight or aborted |
| After business commit, before ledger completion | Never deducts stock twice; reconciliation path exists |
| After ledger completion, before sending response | Retry retrieves stored outcome |
| After response sent, client missed it | Client still resolves outcome with same key |
| After dedup key expires retention | Infinite dedup not promised; business ID/lookup may still guard |

To test “timeout after commit,” tests must **use a hook/failpoint confirming commit occurred** before dropping the response; cutting connections at random times proves nothing about this window.

## 12. Dedup Key Retention Differs from Resource Lifecycle

Example policy:

```text
Reservation resource:
  persists per reservation business and audit policies.

Idempotency record:
  retained 48 hours from initial intent acceptance.

Business uniqueness:
  at most one active reservation for
  (tenantId, orderId, sku, purpose), if required by domain.
```

These durations are **design assumptions**, not HTTP mandates. Past TTL, reusing the same key may count as a new intent unless other constraints block it.

Tests needed:

- Retries before TTL and right at the TTL boundary.
- Retries after TTL with same key/payload; outcome may differ per contract.
- Resource already cancelled while ledger remains: replay original outcome or current state?
- User lost read permissions before retrying: never replay sensitive data unlawfully.
- Physical ledger cleanup lags logical TTL: is behavior consistent?
- Clock skew across instances: keys never expire early/late per node beyond published policy.

Use a **controlled fake clock** rather than waiting two real days or altering production clocks.

## 13. Atomicity Between Ledger and Business Effects

A dangerous implementation bug:

```text
Transaction 1: write ledger K = COMPLETED
Transaction 2: create reservation + deduct availableUnits

Crash between transactions:
ledger says completed while reservation does not exist.
```

The inverse bug:

```text
Transaction 1: create reservation + deduct availableUnits
Transaction 2: write ledger K = COMPLETED

Crash between transactions:
retry creates a second reservation unless reconciled.
```

When ledger and inventory share a suitable transactional database, **creating the resource, decrementing stock, and recording the ledger outcome** can occur in one transaction:

```text
BEGIN TRANSACTION

  claim idempotency key under unique constraint
  validate stock row and business permissions
  atomically check availableUnits >= quantity
  decrement availableUnits
  insert reservation with unique business intent
  persist committed outcome to ledger

COMMIT
```

This pseudocode illustrates the **atomic boundary**, not exact SQL for every DB engine. Locking, deadlocks, isolation levels, row counts, and transaction retries must be engineered for the actual technology.

If an `IN_PROGRESS` record must commit before a long operation, the claim can separate provided a **recovery state machine** prevents crashes from losing or duplicating effects.

### Post-Retry Checks

Do not assert only that the response returned `res_901`. Reconcile:

- One business resource tied to the intent.
- Stock decreased by `quantity` exactly once.
- Ledger links exact fingerprint, resource ID, and outcome.
- Outbox/events emitted no duplicate business effects.
- Audits distinguish “two HTTP attempts” from “one business execution.”

## 14. External Side Effects: One Database Transaction Is Not Enough

Suppose reserving stock also calls a carrier API to create a shipping label:

```text
1. Reserve stock in database
2. Call carrier to create shipping label
3. Persist external label ID
4. Return result
```

The carrier may create the label yet drop its response. If the system blindly retries `POST /labels`, it may create two labels. The Reservation API's ledger only knows the reservation ran once; **it does not automatically deduplicate at the carrier**.

Controls include:

- Pass a business/idempotency key to the carrier if supported.
- Persist external intent/correlation IDs durably.
- Reconcile outcome when outbound calls time out instead of assuming nothing was created.
- Use outbox/recovery jobs with proper claiming and fencing.
- Design compensation or cleanup for reversible side effects.
- Expose `PENDING_RECONCILIATION` when outcomes remain uncertain.

**Never promise cross-system exactly-once solely from one idempotency table.** State the exact guarantee scope: “at most one reservation per intent in this database” is verifiable, whereas “the entire multi-party flow runs strictly once” requires broader proof.

## 15. Outbox, Inbox, and Duplicate Webhooks

A producer may emit:

```json
{
  "id": "evt_901",
  "type": "stock-reservation.created",
  "data": {
    "reservationId": "res_901",
    "sku": "sku_19",
    "quantity": 4
  }
}
```

If the producer crashes after committing the reservation yet before sending the event, notifications can vanish. If sent yet the ACK drops, the event may redeliver.

- **Transactional outbox:** write events to emit in the same transaction as business state where suitable.
- **Inbox/dedup record:** consumer persists event ID and processing state to avoid duplicate effects.
- **At-least-once delivery:** deliveries can repeat; receivers must obey idempotency contracts.
- **Ordering/sequence:** if an older event arrives after a newer one, use version guards/authoritative GETs to prevent stale overwrites.

Tests:

1. Crash after business commit, pre-publish; event still delivers after recovery.
2. Publish succeeds, ACK lost; redelivering same event causes zero duplicate side effects.
3. Two workers compete for one outbox row; only one valid claim commits per policy.
4. Duplicate event ID with different payload; never silently alters prior meaning.
5. Invalid webhook signature; consumer rejects prior to processing.

**Event IDs enable deduplication; they do not magically create exactly-once delivery.**

## 16. Two Different-Key Intents Contending for the Same Inventory

With 5 units of `sku_19`, simultaneously:

```text
A: key=KA, order=ord_401, quantity=4
B: key=KB, order=ord_402, quantity=3

A and B are distinct intents, each valid on its own.
Invariant: total active reservations never exceed available stock.
```

A lost-update bug:

```text
A reads availableUnits = 5
B reads availableUnits = 5

A sees 5 >= 4 → PASS
B sees 5 >= 3 → PASS

A writes availableUnits = 1
B writes availableUnits = 2

Both create reservations successfully
→ Total reserved 7 despite initial stock 5.
```

Checking `availableUnits >= 0` alone **misses this bug**; the final column reads 2, still non-negative even though the reservation ledger over-allocated stock.

### Atomic Conditional Update with Appropriate Mechanisms

```sql
UPDATE stock
SET available_units = available_units - :requested_quantity
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND available_units >= :requested_quantity;
```

In the same transaction, create the reservation only when **affected rows = 1**; if 0, create zero effects and return an “insufficient stock” error per contract. Behavior depends on the real DB engine, constraints, and isolation level; run tests in production-like environments.

Expectations for two concurrent requests reserving 4 and 3:

- **At most one** intent succeeds with only 5 in stock.
- The other receives a clear business error (`409` or `422` per contract).
- Total reserved and remaining units uphold the invariant.
- Retrying the winning intent reserves no extra stock; retrying the losing intent does not silently mutate into a different intent.
- Never treat idempotency keys as a substitute for atomic stock checks.

## 17. Lost Updates, Write Skew, and Other Concurrency Bugs

Not every race is a duplicate POST.

| Phenomenon | Illustration | Control |
|---|---|---|
| **Lost update** | Two PUTs from stale version; later overwrites earlier | Version guard, ETag/If-Match |
| **Double effect** | Retried POST creates two reservations | Dedup ledger/business uniqueness |
| **Over-allocation** | Two intents deduct same stock past zero | Atomic conditional write/transaction |
| **Write skew** | Two transactions edit different rows yet break a shared invariant | Isolation/constraints/locks matching invariant |
| **Duplicate event** | Same event ID redelivered | Inbox/dedup + idempotent handlers |
| **Out-of-order event** | Old event updates state after newer event | Version/sequence + reconciliation |
| **Stale read** | Client reads lagging replica then decides | Freshness policy, authoritative check |
| **ABA/version reuse** | State goes A→B→A, client thinks unchanged | Monotonic versions/strong validators |

A transaction by itself does not guarantee the strongest isolation level. Tests must target **business invariants**, not merely verify individual operations commit error-free.

### Testing Write Skew

Suppose policy states “at least one on-call engineer must remain `ON_CALL`.” Two engineers simultaneously toggle **themselves** to `OFF_CALL`. Each transaction reads “the other is still `ON_CALL`” and updates its own distinct row. Unless isolation protects set-level invariants, **nobody ends up on call**, despite zero row-level overwrites. Simple unique constraints on single rows do not prevent all multi-row invariants.

## 18. ETag and If-Match: Optimistic Concurrency at the HTTP Interface

Client reads a resource:

```http
GET /v1/orders/ord_401 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

```http
HTTP/1.1 200 OK
ETag: "ord_401-v5"
Content-Type: application/json
Cache-Control: private, no-store

{"id":"ord_401","status":"READY","packingNote":"Standard box"}
```

Client updates against the version it read:

```http
PATCH /v1/orders/ord_401 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
If-Match: "ord_401-v5"
Content-Type: application/merge-patch+json

{"packingNote":"Use shockproof box"}
```

If state is still `v5`:

```http
HTTP/1.1 200 OK
ETag: "ord_401-v6"
Content-Type: application/json
Cache-Control: private, no-store

{"id":"ord_401","status":"READY","packingNote":"Use shockproof box"}
```

If already at `v6`, precondition fails:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/version-mismatch",
  "title": "Resource version is no longer current",
  "status": 412,
  "code": "ETAG_MISMATCH"
}
```

`code` is an extension member per RFC 9457.

### Design Notes

- `If-Match` uses **strong comparison** per HTTP; weak ETags do not satisfy strong version checks.
- ETags must bind to the exact selected representation or resource version per contract.
- Servers must evaluate preconditions **atomically with updates**; separate check-then-write still races.
- `ETag` is not an authorization token; check authn/authz before writing.
- `If-Match: *` asserts resource existence only, **not matching a specific previously read version**.
- Policies can rely on internal optimistic lock versions, provided HTTP behavior matches published validators consistently.

## 19. Two Concurrent Updates Using the Same Stale ETag

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant API as Orders API
    participant DB as Database
    A->>API: GET order
    B->>API: GET order
    API-->>A: ETag v5
    API-->>B: ETag v5
    A->>API: PATCH If-Match v5
    B->>API: PATCH If-Match v5
    API->>DB: Atomic version check/update for A
    DB-->>API: A wins, v6
    API-->>A: 200 + ETag v6
    API->>DB: Atomic version check/update for B
    DB-->>API: B detects stale v5
    API-->>B: 412 Precondition Failed
```

If scheduling flips, B may win and A gets `412`. Tests **must not hardcode A winning** unless controlled via a test hook.

Invariants:

- For two competing updates from `v5`, both must never commit as updates from v5 when single-version CAS is required.
- Losing request never overwrites winning state or emits a success event.
- Post-commit version reflects the winning update.
- Subsequent GET returns the new body and ETag accurately.

Tests must ensure both requests **genuinely contend on the same version**; firing in parallel does not automatically guarantee both reach the check before one completes.

## 20. Do Not Mix 409, 412, and 428

| Status | Applicable Semantics | Client Action |
|---|---|---|
| `409 Conflict` | Domain state conflict; e.g., order already SHIPPED forbids edit | Re-read state, adjust intent, or inform user |
| `412 Precondition Failed` | `If-Match`/precondition provided yet unmet | GET current version, decide merge/retry |
| `428 Precondition Required` | API requires precondition yet request omitted it | Fetch validator and resend with `If-Match` |

`428` is defined in RFC 6585; contracts can adopt it to require version-guarded updates.

```http
PATCH /v1/orders/ord_401 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/merge-patch+json

{"packingNote":"Keep dry"}
```

For an endpoint mandating version guards:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/precondition-required",
  "title": "A resource version is required",
  "status": 428,
  "code": "IF_MATCH_REQUIRED"
}
```

Never lump all concurrency failures under `409`; clients must separate **business conflicts** from **unmet preconditions**, especially for automated retry logic.


## 21. PATCH, PUT, and DELETE: Idempotent Effects Do Not Eliminate Lost Updates

Two clients read an order and want to edit it:

```text
T0: A reads {status=READY, packingNote="A"}, version v5
T0: B reads {status=READY, packingNote="A"}, version v5
T1: A changes packingNote="Use shockproof box"
T2: B changes status="PACKING"
```

If A and B send **full-representation PUTs** from v5 DTOs, the second write can wipe out the first's change. Even though PUT is idempotent when repeating the same payload, **two distinct payloads sent concurrently still cause lost updates**.

### 21.1. PATCH Does Not Automatically Prevent Every Race

JSON Merge Patch:

```http
PATCH /v1/orders/ord_401 HTTP/1.1
Content-Type: application/merge-patch+json

{"packingNote":"Use shockproof box"}
```

typically touches only specified fields, reducing cross-field overwrites. Yet if two clients both edit `packingNote`, or a business rule couples multiple fields, conflict policies/version guards are still needed.

A JSON Patch:

```json
[
  {"op":"replace","path":"/quantity","value":4}
]
```

differs from an `incrementBy` command. JSON Patch specifies exact operations; idempotency depends on content and current state. JSON Patch's `test` operation can check preconditions inside a patch, yet never replaces authorization or write isolation.

### 21.2. DELETE and Retries

```http
DELETE /v1/stock-reservations/res_901 HTTP/1.1
Authorization: Bearer <access_token>
```

If the contract specifies deleting an active reservation releases exactly 4 units, retrying DELETE **must never release 4 units a second time**. Subsequent calls may return `204` or `404` per semantics. If deletion triggers external side effects like refunds, business idempotency/reconciliation is still needed.

### 21.3. Practical Evaluation

Never label a request “safe to retry” purely from its HTTP method. Ask: does it carry conditional headers? Where do business effects happen? Could the first attempt's outcome be uncertain? Are there external side effects? What versions and expiries apply?

## 22. Conditional Resource Creation: If-None-Match and Uniqueness

An API letting callers choose resource URIs can use conditional creation:

```http
PUT /v1/client-requests/intent_901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
If-None-Match: *
Content-Type: application/json

{"orderId":"ord_401","sku":"sku_19","quantity":4}
```

`If-None-Match: *` requests applying the operation only when **no current representation exists for the target resource** per HTTP precondition semantics. If the target already exists, the response is typically `412 Precondition Failed`.

Distinguish:

- **URI-based conditional create:** prevents overwriting an existing resource at that URI.
- **POST idempotency key:** identifies the same business intent across submissions by namespace/fingerprint/retention.
- **Business unique constraint:** prevents multiple resources with the same business identity or duplicate active reservations.
- **Conditional stock update:** protects inventory quantity invariants.

These four mechanisms complement each other; **never equate `If-None-Match: *` with an idempotency-key ledger**. A client generating two different URIs can still create two business intents unless constrained otherwise.

### Key Test

Two concurrent PUTs to the same URI with `If-None-Match: *` must never create two independent resources at that identity. One may succeed; the other receives a precondition failure per contract. Verify outcomes in data, not just HTTP status.

## 23. Testing Correctness Requires More Than Checking Status Codes

A common anti-pattern test:

```text
send 100 requests concurrently
assert all responses are 2xx
```

This can be an **anti-test** under contention: with only 5 units in stock and 100 intents each requesting 4, every response returning `2xx` signals a critical bug.

Instead, define **invariants** beforehand:

```text
Given stock.totalUnits = 5
Given stock.availableUnits = 5
When 100 independent reservation intents request 1 unit concurrently
Then successful reservations <= 5
And sum(activeReservations.quantity) <= 5
And availableUnits + sum(activeReservations.quantity) = 5
And every rejected intent leaves no side effect
And all business records are queryable/reconcilable
```

### Invariants by Scope

| Level | Example |
|---|---|
| HTTP | Responses carry right status/Location/headers and body schema |
| Resource | No two active reservations share a forbidden business identity |
| Accounting/stock | Available + reserved + committed movements balance |
| Idempotency | One dedup scope/key/fingerprint maps to at most one business intent |
| Concurrency | Two writes from the same version never overwrite each other |
| Security | Tenant B requests never read/replay tenant A outcomes |
| Messaging | Duplicate events never trigger two business effects |
| Recovery | Crashes/timeouts never create extra unintended effects |

### Never Check Only Final Counts

If an effect ran twice and rolled back once before final inspection, the final count looks right yet two emails or shipping labels were emitted. Inspect **business event ledgers, upstream mocks, or correlation IDs** to catch duplicate effects.

## 24. Designing Reproducible Concurrency Tests: Barriers Over Sleeps

Sending “concurrently” via `Promise.all`, multiple threads, or goroutines **helps generate load**, yet never guarantees both requests entered the critical section before one committed.

### 24.1. Test Barriers at Contention Points

```text
Test setup:
  stock availableUnits = 5
  pause worker A and worker B
  right after reading state yet before writing.

Step 1: start request KA (qty=4)
Step 2: start request KB (qty=3)
Step 3: await both workers reaching barrier
Step 4: release both simultaneously
Step 5: await outcomes and durable state

Assert:
  only one can commit
  total reserved <= 5
  no orphan idempotency/stock records
```

A **test-only hook** can sit right before atomic updates/commits, strictly confined to test environments. Never ship arbitrary pause hooks in public production APIs where they create DoS or internal exposure risks.

### 24.2. Place Barriers at the Exact Right Spot

If the barrier sits before **reading stock**, worker B might read updated state after A commits, failing to force a stale-read race. To reproduce check-then-write bugs, place hooks **after both workers read/check stale data, before commit**, or use controlled database concurrency schedules.

### 24.3. Repeatability and Timeouts

- Every barrier needs a deadline; if a worker stalls, fail loudly instead of hanging CI.
- Either ordering may win; assert invariants instead of arbitrary winner order.
- Reset DB/queues/ledgers before every case or use isolated namespaces.
- Run at least one test tier against a production-like DB engine and isolation level.
- Repeat runs to surface scheduling bugs, yet **never let random loops replace deterministic failpoints**.

## 25. Provider Test Example: Same Key Across Multiple HTTP Requests

TypeScript/Node.js example against an isolated test server. The snippet illustrates **test flow**, not a self-sufficient race test: two requests fire together, while forcing critical-section overlap still requires the barriers/hooks described above.

```typescript
import assert from "node:assert/strict";
import { test } from "node:test";

const baseUrl = process.env.API_TEST_BASE_URL;
const token = process.env.API_TEST_TOKEN;

test("same idempotency key creates one reservation", async () => {
  assert.ok(baseUrl && token, "Use isolated test environment");

  const idempotencyKey = "fixture-reservation-901";
  const requestBody = JSON.stringify({
    orderId: "ord_test_401",
    sku: "sku_test_19",
    quantity: 4
  });

  async function send() {
    return fetch(baseUrl + "/v1/stock-reservations", {
      method: "POST",
      headers: {
        Authorization: "Bearer " + token,
        "Idempotency-Key": idempotencyKey,
        "Content-Type": "application/json"
      },
      body: requestBody
    });
  }

  const [first, second] = await Promise.all([send(), send()]);

  const acceptedStatuses = new Set([200, 201, 202, 409]);
  assert.ok(acceptedStatuses.has(first.status));
  assert.ok(acceptedStatuses.has(second.status));

  // Allowing 409/202 depends on the chosen in-progress contract.
  // Crucially: inspect ledger/business state after terminal completion.
  const final = await readReservationByIntentFromTestHarness(idempotencyKey);
  assert.equal(final.reservationCount, 1);
  assert.equal(final.totalReservedUnits, 4);
});
```

`readReservationByIntentFromTestHarness` is an **unimplemented test fixture helper in this snippet**; replace it with an authorized lookup API or test-DB helper. If the contract strictly replays `201`, assert exact `201` rather than **keeping a wide status set just to force tests to PASS**. The point here is separating transport observations from business invariant verification.

### When In-Progress Returns 409

Do not treat a second `409` as “idempotency failed.” It is valid when `code = REQUEST_IN_PROGRESS` and the API creates no duplicate effect. Poll/GET status to terminal state per policy and confirm the single resource.

### Never Use Production Credentials

These POST tests mutate stock; run in isolated sandboxes/namespaces, clean up reliably, and never log real tokens.

## 26. Deterministic Test Specification with a Fault-Injection Harness

A clearer test specification/pseudocode for contention bugs:

```text
scenario "duplicate key across two API instances":
  setup:
    tenant = test_tenant_9
    key = K
    payload = reserve(sku_19, 4)
    stock = 5
    instances = [apiA, apiB]
    barrier = after_idempotency_key_lookup_before_claim

  run:
    launch A(K, payload) and B(K, payload)
    await both reach barrier (bounded timeout)
    release both
    wait until outcome terminal

  assert:
    count(reservations for K) == 1
    total_reserved == 4
    count(business_effect_events for intent K) == 1
    both responses follow documented replay/in-progress policy
    no cross-tenant leakage
```

This is a **test specification**, not executable framework code. In architectures using single-statement atomic claims, `after_lookup_before_claim` exists only in simulation; substitute a barrier right before the atomic DB operation. Test across states and schedules rather than shipping race-prone check-then-write code to production just to expose a hook.

### Injection at Commit Points

| Failpoint | What to Verify |
|---|---|
| Post-validation, pre-key claim | Zero effects |
| Post-claim, pre-business write | Recovery/leases clean up without locking intent forever |
| Mid-business transaction, pre-commit | Clean rollback, safe retry |
| Immediately post-commit, pre-response | Proper replay, zero extra effects |
| Post-outbox write, pre-event publish | Event delivers after recovery |
| Post-external call success, pre-result persist | Upstream reconciled, no blind duplicate calls |
| While two workers race for ownership | Fencing/unique constraints hold |
| During expired-key cleanup | No duplicate window outside policy |

Each failpoint needs proof it actually fired and a fixture reset, otherwise outcomes are mere timing luck.

## 27. Testing Optimistic Concurrency: Two Clients on the Same Version

Test scenario:

```text
Given order ord_401 with version v5, packingNote="A"
When client A GET -> ETag v5
And  client B GET -> ETag v5

And A PATCH If-Match v5, packingNote="B"
And B PATCH If-Match v5, packingNote="C"
And both updates hit atomic comparison in overlapping schedule

Then exactly one update succeeds
And  the other typically gets 412 Precondition Failed
And  final packingNote equals the winner's value
And  final version is v6 according to versioning contract
And  no event is published for the losing update
```

### Additional Cases to Test

- Omitting `If-Match` when required: `428` per contract.
- Sending weak tag `W/"ord_401-v5"` in `If-Match`: fails strong matching; handled per semantics and policy.
- Sending an ETag from a different resource: precondition fails, no data written.
- Sending `If-Match: *`: checks existence only without preventing lost updates; endpoint policy may be stricter.
- Updating a deleted resource: error/semantics per contract; never resurrects records.
- Retrying PATCH after lost response: look up state/current version or use command idempotency where applicable; never assume 412 means the first request never committed.

**Specifically:** if the initial PATCH succeeded yet its response dropped, retrying with `If-Match: v5` can return `412` because the version is now v6. That does not prove the update failed—reconcile current state or use suitable request identities.

## 28. Test Matrix for Multiple Clients, Multiple Payloads, One Resource

A **two-dimensional** matrix: same/different keys and same/different resources.

| Key | Payload | Resource | Core Expectation |
|---|---|---|---|
| Same K | Same payload | Same target | Single intent; replay/status per contract |
| Same K | Different payload | Same target | Fingerprint mismatch; never duplicates or mutates intent |
| Same K | Same payload | Different tenant | Never shares ledger/outcomes; scoped per policy |
| Different K | Same payload | Same business identity | Domain uniqueness rules; may conflict |
| Different K | Different payload | Same stock row | Atomic invariant, zero oversell |
| Different K | Different payload | Two independent stock rows | Concurrent success, avoid coarse locks |
| Missing K | Command requiring K | Any | Clear error, zero side effects |
| Same K post-TTL | Same payload | Same target | Published post-retention semantics |
| Same K post-crash | Same payload | Same target | Recovery creates zero duplicates |
| Different K | Same stale ETag | Same order | Single winner under CAS contention |
| Different K | Distinct valid ETags | Same order | Updates sequentially against new version, no lost update |
| Same K | Same payload | Two regions | Atomic owner/global scope matching deployment |

### Check Authentication and Authorization Too

If two requests share a key yet one caller lacks permission, the server must never replay the authorized caller's body. Seeing “both returned 200” could be an **authorization vulnerability**, not proof of working idempotency.

## 29. Testing Retry Clients: Libraries Must Not Worsen Outages

An SDK may auto-retry on:

- Connection resets, timeouts, `502`, `503`, `504`.
- `429` with `Retry-After`.
- Unreceived or unparseable responses.

However, callers **do not know whether a POST committed**. Contracts/SDKs must distinguish:

| Situation | Handling |
|---|---|
| Safe/idempotent GET on transient error | Retry with backoff, jitter, budget, and deadline |
| POST with supported idempotency key | Retry **same key/same meaning** within window; reconcile if uncertain |
| POST without dedup/recovery | Never auto-retry blindly |
| `409` from business conflict | Do not retry immediately like network error; adjust state/intent |
| `412` from stale ETag | Re-GET, merge, or prompt user |
| `428` from missing precondition | Supply appropriate ETag on new request |
| `429`/`503` with Retry-After | Honor per policy, avoid multi-layer retry stacking |
| Request cancelled post-commit | Do not assume cancel succeeded; GET status |

### SDK Bugs to Test For

- Generating a new `Idempotency-Key` **on every retry**.
- Retrying POST after timeout while **changing payload** (e.g., recomputing timestamps/defaults).
- Reusing expired raw request bodies (signed URLs, non-rewindable streams).
- Client, gateway, and service each retrying 3 times and amplifying attempts.
- Ignoring `Retry-After` or retrying without limits.
- Dropping `If-Match` when retrying PATCH.
- Treating `412` as a terminal failure without checking if the prior attempt already succeeded.
- Changing credentials/tenants between retries while reusing old idempotency scope.

## 30. Proving Correctness via Operation Histories, Not Single Snapshots

Advanced concurrency tests can record a **history** containing:

```text
operationId, intentKey, resourceId,
callStart, callEnd, status, businessResult,
beforeVersion, afterVersion, observedEffect,
instanceId, regionId
```

With 5 units in stock, after all operations settle, verify:

1. At most 5 units are actively reserved.
2. Every key within retention binds to one intent matching its fingerprint.
3. Competing distinct intents serialize/resolve within invariants.
4. Responses reporting success correspond to **committed business outcomes**.
5. No successful reservation lacks a queryable ID.
6. No failed request deducted stock against semantics (unless the contract defines uncertain outcomes needing reconciliation).
7. Zero duplicate downstream effects occurred where promised.

### Linearizability and Weaker Models

**Linearizability** requires operations to appear to take effect atomically at some point between invocation and response while preserving real-time ordering of non-overlapping calls. This makes sense for **strong-consistency** operations.

However, many APIs use eventual consistency or read replicas. Never demand linearizability on every GET if the contract makes no such promise. Specify:

- **Write authority:** where reservation commits are decided.
- **Read consistency:** how far replica status/reports may lag.
- **Visibility guarantees:** after POST succeeds, can GET at the URI read immediately?
- **Reconciliation:** how clients handle reads that do not yet reflect a recent write.

A history checker is only valid against the actual committed semantics and consistency model. Never call a passing load test “proof of linearizability.”


## 31. Multi-Instance, Multi-Region, and Failover Testing

An implementation can pass single-process unit tests yet break in distributed environments:

```text
API instance A → database primary region A
API instance B → database replica region B
Background worker C → queue consumer in another region
```

If idempotency keys live only on node A or in an asynchronously replicated store, two requests routed via a load balancer can both observe the key as `ABSENT`.

### Mandatory Scenarios to Consider

- **Cross-instance duplicate:** two same-key requests hit two different API nodes.
- **Cross-region duplicate:** retry fails over to another region after timeout.
- **Failover after claim:** key-owning node dies before business commit.
- **Failover after commit:** primary dies after commit before response/replication syncs.
- **Lease expiry:** a new worker picks up work while the old worker hasn't truly stopped.
- **Network partition:** two sides lose contact with the authoritative store.
- **Clock skew:** TTLs and leases interpreted consistently across machines.
- **Rolling deployment:** old and new versions share ledgers/schemas per contract.
- **Database read replica lag:** GET/retries may miss effects just committed on primary.
- **Gateway retry:** proxy silently replays side-effecting requests unbeknownst to clients.

### Define Commitment Scope Explicitly

Not every API promises **global strong idempotency across regions**. If guaranteed only within one region, publish routing/failover constraints and retry impacts. If advertising **zero duplicates across full-system failover**, test against infrastructure with matching commit/quorum authority.

### Fencing Tokens for Stale Workers

When worker A loses its lease and worker B takes over, A may wake up and resume. A monotonic fencing token/version lets the DB/upstream reject late writes from A after ownership moved to B, **provided the target store actually checks the token**. Lock TTLs alone without fencing or ownership checks can still allow two workers to commit.

## 32. Concurrency Tests Must Verify Permissions and Tenant Isolation

A test can establish two sessions:

```text
User A in tenant_9, allowed to read ord_401.
User B in tenant_10, forbidden from ord_401.

A sends POST reservation key=K.
B sends POST reservation key=K with identical payload.
```

Disallowed outcomes:

- B receives A's body or `Location` due to dedup key collision.
- B modifies tenant_9's inventory merely by sending the same resource ID.
- Retrying after A loses permissions still leaks sensitive data from the ledger cache.
- Events/results from one tenant appear in another tenant's dashboard.

### Authorize Before and After Ledger Reads

Depending on architecture, reading the ledger may sit inside the authorization path, yet **never emit resource content** before confirming the caller remains authorized. Possessing a key never grants permission. Seeing “both callers got 201/body” can be a **security breach**, not idempotency success.

### Permission Contention Over Time

A client creates a reservation while authorized; between the first call and retry, its role changes. The API must document whether retries return **minimal metadata**, an authorization denial under current permissions, or a restricted lookup path. Never blindly replay raw PII responses solely because the key remains within retention.

## 33. Performance and Abuse Resistance Under Concurrency

A global lock across all requests prevents overselling yet crushes throughput and creates severe bottlenecks. Design-quality tests must measure both **correctness** and **adequate speed under realistic load**.

| Metric | Interpretation |
|---|---|
| Requests/second per endpoint/tenant | Throughput capacity and fairness |
| p50/p95/p99 latency | Tail latency under key/row contention |
| Lock wait/transaction duration | Serialization bottlenecks |
| Duplicate attempts per business intent | Retry rates and connection errors |
| Unique-key conflicts | Duplicate submission/collision frequency |
| Precondition failures `412` | Version contention frequency |
| Business conflicts `409` | Stale/invalid intent frequency |
| In-progress ledger age | Intents at risk of stalling |
| Recovery/compensation backlog | Healing capacity |
| Outbox retry count and duplicate effects | Delivery vs. business effect counts |
| Redis/DB write contention | Hot-key/hot-row failures |
| Quota/rate limiting | Preventing concurrent request floods |

### 33.1. Do Not Choose Locking Strategies from Single-User Benchmarks

A global mutex flies with 1 client yet collapses when 1,000 clients update **independent** resources. Tests should compare:

1. N requests same key/same resource (true contention).
2. N requests different keys/same resource (demands concurrency control).
3. N requests different keys/different resources (should parallelize).
4. Multiple tenants, enforcing fair quotas.
5. Cold starts, failovers, and DB pool saturation.

### 33.2. Rate Limiting Does Not Replace Idempotency

`429 Too Many Requests` sheds load, yet **never prevents two duplicate requests from slipping through before quotas trip**. Systems still need rate limiting, backoff/jitter, deduplication, and atomic business writes where required.

### 33.3. Prevent Retry Storms

If gateway, SDK, and worker each retry up to three times, one intent multiplies attempts. Use shared retry budgets/deadlines by design, retry only eligible failures, and honor `Retry-After`. Attempt counts can rise while **business effects stay strictly one per intent**.

## 34. OpenAPI 3.1 Illustrating Idempotency and Optimistic Concurrency Contracts

A condensed spec declaring required idempotency keys, reservation creation responses, and preconditions for order updates:

```yaml
openapi: 3.1.0
info:
  title: Inventory and Orders Integration API
  version: 1.0.0
servers:
  - url: https://api.example.test
paths:
  /v1/stock-reservations:
    post:
      operationId: createStockReservation
      summary: Create a stock reservation intent with idempotency key
      description: >
        A repeated request with the same key, scope and meaningful payload
        must not create an additional reservation.
        Key scope, fingerprint and retention are defined by this API contract.
      security:
        - bearerAuth: []
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          description: Stable key for retries of the same business intent
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateReservation"
      responses:
        "201":
          description: Reservation created or replay outcome as defined
          headers:
            Location:
              description: URI of the reservation
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Reservation"
        "202":
          description: Intent is accepted or still processing per API policy
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OperationStatus"
        "400":
          description: Invalid input or missing key under this contract
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "401":
          description: Authentication required
        "403":
          description: Not authorized for the stock or operation
        "409":
          description: Business conflict or idempotency mismatch/in-progress
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "422":
          description: Business validation failure if the API uses 422
        "429":
          description: Too many requests; retry policy must be documented
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      summary: Read a versioned order
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: orderId
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Order representation
          headers:
            ETag:
              description: Strong validator for optimistic concurrency
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "401":
          description: Authentication required
        "403":
          description: Not authorized
        "404":
          description: Not found or hidden by privacy policy
    patch:
      operationId: updateOrder
      summary: Update an order with a version precondition
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: orderId
          required: true
          schema:
            type: string
        - in: header
          name: If-Match
          required: false
          description: >
            Required by application policy; absence returns 428.
            Must be a validator acceptable for the selected representation.
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              properties:
                packingNote:
                  type: string
                  maxLength: 1000
              additionalProperties: false
      responses:
        "200":
          description: Order updated
          headers:
            ETag:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "400":
          description: Invalid patch
        "401":
          description: Authentication required
        "403":
          description: Not authorized to edit this order
        "404":
          description: Order not found or hidden
        "409":
          description: Business state conflict
        "412":
          description: If-Match precondition failed
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "428":
          description: Precondition required by this API
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CreateReservation:
      type: object
      required: [orderId, sku, quantity]
      properties:
        orderId:
          type: string
        sku:
          type: string
        quantity:
          type: integer
          minimum: 1
          maximum: 1000
      additionalProperties: false
    Reservation:
      type: object
      required: [id, orderId, sku, quantity, state]
      properties:
        id:
          type: string
        orderId:
          type: string
        sku:
          type: string
        quantity:
          type: integer
        state:
          type: string
          enum: [ACTIVE, RELEASED, EXPIRED]
    OperationStatus:
      type: object
      required: [id, state]
      properties:
        id:
          type: string
        state:
          type: string
          enum: [QUEUED, PROCESSING, SUCCEEDED, FAILED]
    Order:
      type: object
      required: [id, status, packingNote]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [READY, PACKING, SHIPPED]
        packingNote:
          type: string
    Problem:
      type: object
      required: [type, title]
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

This is a **training contract**, omitting full `/operations/{id}`, refresh/recovery, TTL/dedup ledgers, outboxes, detailed error schemas, and key-lookup endpoints. Production systems must include those.

### 34.1. What Schemas Leave Unsaid

OpenAPI cannot prove on its own that:

- Two concurrent same-key requests create only one reservation.
- Transactions commit atomically.
- What normalization fingerprinting uses.
- How long keys persist and what happens on expiry.
- `If-Match` is checked inside the same atomic write.
- Multi-region consistency guarantees.
- Whether an intent triggers side effects at a carrier.
- Clients keep keys stable on retry without duplicating effects.

These require **behavioral specifications, conformance tests, and operational evidence**.

### 34.2. Never Treat Descriptions as Verified Guarantees

OpenAPI descriptions help state expectations, yet if provider tests never simulate races or crashes, “must not duplicate” remains unproven. Link each commitment to test IDs and supporting test environments.

## 35. Comprehensive Contract Test Matrix

A complete suite covers **data, HTTP, permissions, timing, failures, and consistency**.

| # | Case | Expectation |
|---|---|---|
| 1 | Fresh POST with key, valid payload | One reservation; proper `201`/`Location` |
| 2 | POST same key/payload after completion | Replay/status per contract; zero new effects |
| 3 | Concurrent POST same key/payload on one node | Never creates two reservations |
| 4 | POST same key/payload across two nodes | Shared atomic claim holds |
| 5 | POST same key/payload across two regions | Matches multi-region commitment scope |
| 6 | POST same key with different quantity | Mismatch/conflict; no duplicates |
| 7 | POST same key with reordered JSON fields | Fingerprinted per normalization policy |
| 8 | POST `null` vs. missing field | Never conflated semantically |
| 9 | POST missing required key | Input error; zero side effects |
| 10 | POST oversized/invalid-char key | Error per schema/validation |
| 11 | POST same key across tenants | Never leaks/replays cross-tenant responses |
| 12 | POST same key after permissions revoked | Enforces current authorization |
| 13 | Lost response after commit | Retry same key resolves single intent |
| 14 | Crash before commit | Zero ghost reservations; clean recovery |
| 15 | Crash post-commit, pre-ledger response | Reconciles outcome, never deducts stock twice |
| 16 | Retry after TTL | Matches retention/uniqueness contract |
| 17 | Two distinct keys against stock 5, asking 4 and 3 | At most one commits; zero oversell |
| 18 | Two distinct keys with same business ID | Domain unique constraint enforced |
| 19 | Two requests on distinct SKUs | Parallel execution, avoid coarse locks |
| 20 | Two PATCHes with same `If-Match` | One wins, one gets `412` under contention |
| 21 | PATCH missing `If-Match` | `428` if required by contract |
| 22 | PATCH sending weak ETag | Never accepted as strong match |
| 23 | PATCH stale version after lost response | Client never assumes prior update failed |
| 24 | PATCH unauthorized field | Data unchanged; authorization error |
| 25 | PUT from stale DTO | Never silently drops fields against contract |
| 26 | Repeated DELETE reservation | Never releases stock twice |
| 27 | `If-None-Match: *` when resource exists | Precondition failure per semantics |
| 28 | Write skew across two linked rows | Aggregate invariant holds per isolation policy |
| 29 | Worker lease expires, old worker wakes up | Fencing/version blocks stale commit |
| 30 | Duplicate outbox event delivery | Consumer effects never duplicate |
| 31 | External provider times out post-commit | Reconciliation prevents second label/charge |
| 32 | `429`/`503` and `Retry-After` | Client backs off per policy, no retry storm |
| 33 | DB/ledger disconnected | Fails safely, never falls back to duplicates |
| 34 | Read replica lag post-POST success | Visibility/consistency contract honored |
| 35 | Version change during rolling deploy | Compatible ledger/schema prevents duplicates |
| 36 | Cache hit when role changes | Never bypasses permission checks |
| 37 | Error body per RFC 9457 | Valid code/status/path, leaks no PII |
| 38 | Concurrent stress with 100/1000 requests | Invariants hold, latency/quotas bounded |
| 39 | Cleanup/retention race | Keys never evicted early against contract |
| 40 | Multi-layer retries | Bounded total attempts, single business effect per intent |

### 35.1. Where Must a Passing Test Verify Side Effects?

- **Wire-level:** HTTP status, headers, body, and schema.
- **Persistence:** reservation rows, stock movement ledger, unique keys, and versions.
- **Async:** queue/outbox/inbox records, terminal states.
- **External:** calls to carrier/payment test doubles with correlation IDs.
- **Consumer:** UI/SDK outcomes after timeouts, `412`, and `409`.
- **Security:** principal, tenant, object permissions before cache/ledger replay.
- **Reliability:** post-crash recovery and outcome lookup.

Never treat a `201` response assertion as proof inventory stayed accurate.

## 36. Full Test Scenario Example Across Two Concurrent Flows

A test suite should exercise both idempotency and optimistic concurrency together:

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant API as Integration API
    participant DB as Authority DB
    A->>API: POST reservation key KA qty 4
    B->>API: POST reservation key KB qty 3
    API->>DB: Atomic stock check and reserve
    DB-->>API: KA wins or KB wins
    API-->>A: Success/conflict per outcome
    API-->>B: Success/conflict per outcome
    Note over API,DB: Only one intent reserves stock
    A->>API: Retry POST same KA after lost response
    API->>DB: Lookup idempotency outcome KA
    API-->>A: Creates no new reservation
```

Final outcomes **must be verified in data**:

```text
initialStock = 5
sum(activeReservations.quantity) <= 5
availableUnits >= 0
availableUnits + sum(activeReservations.quantity) = initialStock
reservationIds per committed intent = 1
```

If the contract includes stock movements, releases/expiries, or inventory adjustments, expand the invariant formula per ledger: **never force a simplified formula onto domains with other stock movements**.

## 37. Scenario Exercise: Trying to Break the Reservation and Order Update API

A multi-tenant system has these characteristics:

- `POST /v1/stock-reservations` takes `Idempotency-Key` and returns `201`.
- `GET /v1/orders/{id}` returns an ETag like `"order-v7"`.
- `PATCH /v1/orders/{id}` requires `If-Match` per docs.
- Each SKU receives hundreds of requests/second during flash sales.
- Keys are stored in per-region Redis with asynchronous replication.
- Server currently reads stock then updates in two separate SQL statements outside a transaction.
- SDK generates a fresh UUID on every post-timeout retry.
- Gateway auto-retries `503` without preserving/publishing full idempotency semantics.
- A worker creates a carrier shipping label before persisting the result.
- System uses at-least-once queue delivery, and the consumer lacks event deduplication.
- QA has only 10 sequential unit tests asserting 2xx statuses.
- Users A and B in the same tenant have different permissions; some responses cache solely by order ID, ignoring user.
- One team plans to put `sleep(100)` between two requests to “ensure concurrency.”

### Questions

1. Identify at least **eight risks** across duplicate effects, lost updates, authorization, and concurrency.
2. Explain why `Idempotency-Key` does not prevent overselling when two requests use different keys.
3. Draw a state machine for the idempotency ledger, covering in-progress, completed, recovery, and retention.
4. Propose a namespace and fingerprint; which fields from the authentication context must enter the scope?
5. Design a test for two concurrent requests with the same key/payload across two instances. Where goes the barrier?
6. Design a test for two requests with the same key/different quantities. What are valid outcomes regardless of winner order?
7. Design a test for two different keys reserving 4 and 3 against stock 5. Which invariants do you check?
8. For two PATCHes using the same ETag `v7`, which HTTP responses and final state prove CAS works?
9. Distinguish `409`, `412`, and `428` in these scenarios.
10. Which failpoint must a “timeout after commit” test control to prove the intent does not repeat?
11. If the carrier created a label yet the response dropped, how do you avoid creating two labels?
12. When a stale worker wakes up after lease expiry, what stops it from committing duplicate results?
13. If a client retries past key TTL, what risk must the contract publish?
14. Propose a provider/consumer/gateway test matrix and at least five operational metrics.
15. Why does adding more `sleep` calls fail to make concurrency tests reliable?

### Solutions

- **(1)** Per-region local Redis, replica lag, check-then-write, fresh key per retry, gateway retries, non-idempotent carrier calls, duplicate queue deliveries, un-scoped caches, and sequential tests are all active risks.
- **(2)** Keys deduplicate **one intent**; two independent intents require atomic stock invariants.
- **(3)** Atomic claim, in-progress, terminal outcome, recovering, and TTL; never assume every 500 is failed-final.
- **(4)** Use verified tenant/client scope + operation + stable key; fingerprint normalized meaningful payload.
- **(5)** Run two nodes sharing the authoritative store; use a barrier/fault injection to force claim contention.
- **(6)** Only one payload owns the key; the other hits mismatch/conflict. Never hardcode winner order unless controlling the scheduler.
- **(7)** At most one reservation succeeds; total reserved ≤ 5 with zero phantom side effects.
- **(8)** When both contend on v7 in atomic CAS, one commits, the loser receives `412` per contract without overwriting.
- **(9)** Domain conflict vs. failed precondition vs. missing required precondition.
- **(10)** Commit succeeds, block response, retry same key, inspect ledger/resource.
- **(11)** Upstream idempotency/correlation ID, lookup/reconcile prior to retry; outbox where applicable.
- **(12)** Fencing/version/ownership checks at the commit target, not lock TTLs alone.
- **(13)** Finite retention: reusing keys past TTL may be treated as new; business uniqueness/lookup compensates where needed.
- **(14)** Combine schema/HTTP, invariants, authz, fault injection, consumer retry, and multi-region tests; measure conflicts, duplicates, tail latency, recovery backlog, and retry attempts.
- **(15)** `sleep` never guarantees two workers meet in the critical section and causes flaky tests.

**Extension exercise:** Write transactional claim pseudocode for the ledger and conditional stock update; add a deterministic test hook prior to the atomic write. Run 100 contending request pairs and log history: call timestamps, statuses, fingerprints, reservation IDs, effect ledger, and versions. Prove or falsify the invariants under real DB engine/isolation conditions.

## 38. Design and Testing Checklist

- [ ] Distinguished HTTP method idempotency, business intent idempotency, and response replay.
- [ ] Key scope defined via trusted tenant/client/principal and operation.
- [ ] Fingerprint covers all factors altering request meaning.
- [ ] Same key/different payload never silently merged.
- [ ] Concurrent same key/same payload has at most one execution owner/effect.
- [ ] Ledger and business effects have appropriate transactions/recovery.
- [ ] In-progress and uncertain outcomes handled explicitly.
- [ ] Defined replay status/body/headers, exceptions, and retention.
- [ ] Post-timeout/lost-response clients retain the same key and have a lookup path.
- [ ] Idempotency keys never accepted as proof of authorization.
- [ ] Distinct keys contending on one resource protected by atomic invariants.
- [ ] Used ETag/If-Match/version guards where preventing lost updates.
- [ ] Semantically distinguished `409`, `412`, and `428`.
- [ ] PATCH/PUT/DELETE tested for side effects, not just status.
- [ ] Tested two updates sharing a stale version and updates after newer versions appear.
- [ ] Tested conditional create with `If-None-Match: *` where applicable.
- [ ] Tested write skew/cross-row constraints when domain invariants span rows.
- [ ] SDK retries preserve keys/payloads and avoid multi-layer retry amplification.
- [ ] Outbox/inbox/webhook consumers enforce deduplication and recovery.
- [ ] External provider timeouts use correlation/reconciliation properly.
- [ ] Worker leases/fencing prevent stale commits after ownership shifts.
- [ ] Multi-instance/region/failover tested across committed scope.
- [ ] Tests use barriers/failpoints to force races rather than `sleep`.
- [ ] Test cases enforce deadlines and cleanup without hanging CI or touching production data.
- [ ] Assertions inspect business ledgers, final state, and downstream effects.
- [ ] Never accept all 2xxs as success when concurrent intents genuinely conflict.
- [ ] Cross-tenant, account switches, and permission revocations leak zero replayed data.
- [ ] Load/concurrency tests measure p95/p99, locks, backlogs, and resource pressure.
- [ ] OpenAPI documents idempotency keys, preconditions, statuses, and errors.
- [ ] Docs guide consumers on recovering from uncertain outcomes.
- [ ] Contract tests run against real HTTP implementations/gateways, not mocks alone.
- [ ] Monitored duplicate attempts, conflicts, in-progress age, and reconciliation.
- [ ] Never equate technical test execution with complete academic/production QA sign-off.

## 39. Takeaways

**Idempotency, concurrency, and atomicity address related yet distinct problems.** An `Idempotency-Key` lets servers recognize **retried submissions of the same intent**; it does not prevent two independent intents from over-allocating a shared resource. Conversely, tight transactions/locks protecting stock do not eliminate duplicate intents when a client retries under a new key.

**Trustworthy testing starts from business invariants.** With 5 units in stock, two intents reserving 4 and 3 must never both commit regardless of arrival order. With two requests sharing one key, only one effect establishes. With two PATCHes sharing a stale ETag, neither may blindly overwrite a newer version without precondition checks. Inspect ledgers, resources, events, and side effects—not just HTTP `200`/`201`.

**Network failure windows matter as much as races:** post-commit timeouts do not mean uncreated; retries must preserve intent, durable state, and lookup paths. Systems with queues, multiple regions, and upstreams need outbox/inbox, fencing, downstream idempotency, or compensation within contract scope—never promising global exactly-once without design proof.

**Testing techniques determine conclusion reliability.** Two calls in `Promise.all` or two threads do not guarantee hitting critical races; use barriers/failpoints, fake clocks, fault injection, multi-instance tests, and invariant assertions. Test security and authorization on replays too, never treating keys or caches as access tokens.

This is how **Contract Testing and Design Quality Evaluation** advances `INTEGRATION_API_FUNDAMENTALS`: API contracts must hold not only in schema/HTTP on a single clean call, but also in **reliability, compatibility, security, and behavior when the real world duplicates, races, or drops connections**.

**References:**

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): safe/idempotent methods, conditional requests, `If-Match`/`If-None-Match`, `409`/`412`.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required`, `429 Too Many Requests`.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789): PATCH semantics and concurrent update implications.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902): patch operations, `test`, and paths.
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396): merge patch and `null` semantics.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured error bodies and extension members.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): describing headers, requests, responses, and security contracts.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): object-level authorization and abuse/resource consumption risks.
