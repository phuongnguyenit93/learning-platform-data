# Designing Idempotency Keys Scoped by Caller and Operation

A retail application calls `POST /v1/reservations` to reserve three items for an order. The API creates the reservation, but the response is lost due to a connection drop. The client does not know whether the operation **succeeded or not**, so it resends the request. If the server creates another reservation, inventory is deducted twice. Yet if the server simply blocks all requests with identical contents, two distinct orders sharing the same SKU and quantity are accidentally treated as one.

An **idempotency key** helps client and server agree on: *“Is this a retry of the same logical operation, or a new operation?”* Proper design is not merely accepting an `Idempotency-Key` header; it requires specifying **for which caller the key is valid, which operation type, which request content, for how long, and how the server behaves when two calls arrive concurrently**.

This lesson belongs to the **Idempotency, Concurrency, and Consistency** chapter in the **INTEGRATION_API_FUNDAMENTALS** module. The module builds the foundation of API design as a **communication contract between systems**, spanning request–response, data, and HTTP through errors, versioning, compatibility, security, reliability, and performance. This lesson focuses on **scoping the identity of a logical operation** and the technical guarantees needed for contractually safe retries.

Hostnames, IDs, error codes, TTLs, and status rules in this lesson are **illustrative designs**. `Idempotency-Key` is used by many APIs under their own contracts; do not assume merely sending this header makes every HTTP server automatically support or guarantee identical behavior.

## 1. Fundamental Scenario: Lost Response, Ambiguous Outcome

Example creating a reservation:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 7f419cea-2f50-4db4-956b-9db8788e42b8

{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [{"sku": "SKU-101", "quantity": 3}]
}
```

If the first call succeeds:

```http
HTTP/1.1 201 Created
Location: /v1/reservations/res_8472
Content-Type: application/json
Cache-Control: no-store

{
  "id": "res_8472",
  "externalOrderId": "order-1042",
  "status": "reserved"
}
```

Yet the client might only observe a timeout. It must distinguish three possibilities:

1. The request **never reached the server**.
2. The request arrived but **has not finished**.
3. The operation **committed**, and only the response failed to reach the client.

You cannot infer which possibility occurred from a plain timeout. If the API supports idempotency by contract, the client retries the **same logical operation with the same key**, and the server recognizes it so it **does not repeat completed side effects**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Retail App
    participant A as Reservation API
    participant D as Reservation DB
    C->>A: POST create + key K
    A->>D: Claim K and create res_8472
    D-->>A: Commit succeeded
    A--xC: 201 Created lost on network
    Note over C: Outcome unclear, do not create new key
    C->>A: Retry same POST + key K
    A->>D: Look up stored result for K
    D-->>A: Completed -> res_8472
    A-->>C: Return committed result
    Note over C,A: One logical operation, no second res created
```

### 1.1. Why Are Identical Request Bodies Insufficient?

Two customers may both order three units of `SKU-101`; one customer may also intentionally place **two independent orders with identical contents**. If a server deduplicates solely on the `JSON body`, it will reject legitimate operations.

Conversely, relying on a single system-wide `Idempotency-Key` string can cause **different callers to accidentally or maliciously collide**, especially if the server replays a cached response to an unauthorized caller.

Therefore, **keys must reside in a specific namespace**, and requests must have an equivalence check when a key is reused.

## 2. HTTP Idempotency vs. Application Idempotency Keys

Under HTTP semantics, a method is **idempotent** when multiple identical requests have the same **intended effect** as a single request. `GET` and `PUT` are defined as idempotent by semantics, whereas `POST` does not have that property by default. **Safe** and **idempotent** are not the same: `DELETE` is method-idempotent yet not safe because it alters state.

| Concept | Example | What to understand |
| --- | --- | --- |
| **HTTP method idempotence** | Resending `PUT /resource/7` with same representation | Intended effect equals one call per semantics; individual responses need not match byte-for-byte. |
| **Application idempotency key** | Resending `POST /reservations` with same key | Provider identifies **same logical operation** to prevent duplicate side effects per published policy. |
| **Request ID** | `X-Request-Id: req-981` | Identifies a single request transmission/observation; does not itself prevent duplicate transactions. |
| **Business ID** | `externalOrderId: order-1042` | Identifies a business entity; may be a separate uniqueness constraint, does not replace all idempotency keys. |
| **Concurrency validator** | `ETag`, `If-Match` | Prevents updates based on stale versions, solving **lost updates**; distinct from retry-duplicates. |
| **Message deduplication ID** | `eventId: evt-29` | Helps consumers reprocess events safely, requiring separate producer/event scoping. |

A `POST` creating a reservation with a key is **an additional endpoint commitment**, not something that makes `POST` HTTP-safe. The endpoint still mutates data, and retried responses may carry different timestamp/trace headers.

### 2.1. “Idempotent” Does Not Mean Zero Activity on the Second Call

On retry, the server still receives the request, authenticates, checks scope, queries the idempotency store, and returns a response. The system may write a **separate access log per attempt**. The commitment is not repeating the **business side effects within the protected boundary**, not ensuring CPU, network, or logging run only once.

### 2.2. Idempotency Keys Do Not Magically Create Exactly-Once

Over unreliable networks, requests or messages are often delivered **at least once**. Idempotency is how you achieve **non-duplicated business outcomes** despite duplicate deliveries, provided sufficient state storage and constraints exist.

If an API calls an external service lacking idempotency support and loses the connection after the external side committed, **the API's database cannot prove what happened at the other service**. You must design reconciliation via transaction IDs, forward keys to the provider if supported, or establish suitable recovery workflows.

## 3. Three Components Forming a Logical Operation Identity

A pragmatic design:

```text
logicalAttempt = (
  callerScope,
  operationScope,
  idempotencyKey
)
```

Attached to:

```text
requestFingerprint = H(canonicalSemanticRequest)
```

These values answer **two separate questions**:

- `callerScope + operationScope + key`: is the incoming request a **retry of the same operation identity**?
- `requestFingerprint`: is an already-used key being **reused for different content**?

### 3.1. Caller Scope (`callerScope`)

| Scope choice | When appropriate | Risk if chosen poorly |
| --- | --- | --- |
| **Verified Tenant ID** | All clients in a tenant share an operation namespace per business policy | Two apps in the same tenant may collide on keys or misread results if authz is lax. |
| **Verified Tenant + Client ID** | Each integrating app has its own namespace | Retrying the same action from a different client ID won't deduplicate. |
| **Tenant + stable Subject ID** | User-scoped actions across devices share one namespace | User account/identity linkage changes may shift scope; insufficient for object-level authz. |
| **Tenant + Client ID + Subject ID** | Strictly separates both application and user | When clients refresh/delegate differently or services act on behalf of users, key reuse rules must align. |
| **Partner/workload identity** | M2M API with distinct identity per partner | Never take self-reported `partnerId` from body; verify via token/mTLS/registry. |

No single formula fits every endpoint. **Choosing scope is a business and security decision**, not just picking unique index columns. This lesson uses:

```text
callerScope = (
  authenticatedTenantId,
  authenticatedClientId
)
```

Meaning two clients `sales-web` and `erp-sync` in the same tenant have **distinct** key namespaces, while `sales-web` refreshing its token under the same client identity does not create a new namespace.

A **user-facing** system may need `subjectId` in scope or finer-grained permissions on replay; publish that policy. Never use a **raw bearer token** as part of scope: tokens change on refresh even when the logical caller has not, and tokens should not be stored in the idempotency store.

### 3.2. Operation Scope (`operationScope`)

Examples:

```text
operationScope = "reservation.create.v1"
operationScope = "reservation.cancel.v1"
operationScope = "payment.capture.v1"
operationScope = "payment.refund.v1"
```

The goal is ensuring **the same key**, if reused by a client, never causes a create-reservation endpoint to be confused with a refund endpoint. You can use `HTTP method + route template + contract version`, or a **stable operation ID** from a registry.

| Operation identification method | Advantage | What must be managed |
| --- | --- | --- |
| `POST /v1/reservations` | Easy to understand, tied clearly to endpoint | Route redirects, aliases, versions, and path parameters may vary. |
| `reservation.create.v1` | Logical identity independent of physical route | Needs a registry, policy, and semantic versioning management. |
| `POST /v1/reservations/{id}/confirm` | Clear action type | Must decide whether the **specific resource ID** belongs in scope or fingerprint. |

**Do not use an arbitrary full raw URL** as the operation scope assuming it stays stable. Query parameter order, percent-encoding, trailing slashes, or hostnames can vary for the same task. Identify operations via **server-matched normalized routes**, never a client-asserted string.

### 3.3. Client-Generated Key (`idempotencyKey`)

The key is an **opaque identifier** for **one logical operation**. Clients typically generate it using a cryptographic PRNG or an appropriate UUID version, such as UUID v4:

```text
7f419cea-2f50-4db4-956b-9db8788e42b8
```

Principles:

- **New operation → new key.** Two distinct orders with identical bodies must not share a key.
- **Retry same operation → reuse old key.** Do not generate a new key simply due to an HTTP timeout.
- Keys should have high enough entropy to minimize collisions/guessing, with contract-defined length and character limits.
- Never embed access tokens, emails, phone numbers, or sensitive data into keys.
- Never rely on `Date.now()` or simple incrementing counters as “unique enough” across multiple devices/clients without reliable coordination.
- Clients must **persist the key** across retries or restarts if business requires; key retention itself must be time-bounded per policy.

A key **is not an authorization credential**. Knowing a key does not grant permission to read outcomes; the server must always enforce authentication/authorization during replay.

## 4. Why Combine Caller, Operation, and Key?

Suppose two tenants both use key `K`:

| Request | Caller scope | Operation scope | Key | Outcome per contract |
| --- | --- | --- | --- | --- |
| A1 | `tenant-A / sales-web` | `reservation.create.v1` | `K` | First time, processed as new. |
| A2 | `tenant-A / sales-web` | `reservation.create.v1` | `K` | **Same namespace**: check fingerprint and replay. |
| B1 | `tenant-B / sales-web` | `reservation.create.v1` | `K` | Different namespace, independent operation. |
| A3 | `tenant-A / erp-sync` | `reservation.create.v1` | `K` | Different client, independent operation per lesson policy. |
| A4 | `tenant-A / sales-web` | `reservation.cancel.v1` | `K` | Different operation, not conflated with creating reservation. |
| A5 | `tenant-A / sales-web` | `reservation.create.v1` | `K` with different body | **Key reuse error**; do not create a new operation under the same identity. |

**If keys are stored globally**, A1 and B1 can collide. That is not just a UX bug: a flawed implementation might return tenant A's reservation ID or body to tenant B. Checking caller without operation could cause a key `K` used for cancellation to return a completed creation result; that is a severe confusion.

### 4.1. Authorization Checks Before and After Lookup

A safe sequence to follow:

1. Authenticate the request, resolving **principal/tenant/client** from trusted sources.
2. Identify the routed operation and check **permission to invoke the operation**.
3. Validate key format/length and request limits.
4. Load or claim the record under the **full scope**; verify the fingerprint.
5. If the record is completed, **never return unauthorized data** even if the key matches. Permissions on the resulting resource may need rechecking against latest state.
6. If the record is new, execute business logic with corresponding consistency/authorization checks.

Never trust a `tenantId` in the JSON body or a self-declared `X-Tenant-Id` header as a secure namespace. If service-to-service calls propagate context through a gateway, header boundaries must be protected against spoofing.

### 4.2. Role/Permission Changes Between Calls

A retry may occur **after a user's permissions were revoked**. The idempotency store having cached a `201` response does not entitle the current caller to **bypass authorization** and read sensitive data.

The contract should clarify:

- Must the caller still hold permission to **invoke the endpoint** on every retry?
- If the resource was created yet the caller no longer has read permission, how is the replay response **denied/redacted**?
- Should the same `Location` be returned, or only a non-disclosing status?
- When a user switches tenant or client ID, does an old key remain in their namespace?

This requires **defining compatibility**: promises to “replay the exact old response” must be bounded by **security and reasonable dynamic headers**, never becoming a data-leakage vector.

## 5. Fingerprints: Preventing One Key from Serving Two Different Requests

If a client sends the same key for two requests:

```http
POST /v1/reservations HTTP/1.1
Idempotency-Key: 7f419cea-2f50-4db4-956b-9db8788e42b8
Content-Type: application/json

{"externalOrderId":"order-1042","items":[{"sku":"SKU-101","quantity":3}]}
```

followed by:

```http
POST /v1/reservations HTTP/1.1
Idempotency-Key: 7f419cea-2f50-4db4-956b-9db8788e42b8
Content-Type: application/json

{"externalOrderId":"order-1042","items":[{"sku":"SKU-101","quantity":7}]}
```

**this is not an equivalent retry**: the quantity changed from 3 to 7. If the server simply finds the key and replays success, the client may think 7 items were reserved; if the server quietly creates another reservation, the “same key” contract is broken.

The contract should **reject key reuse with non-equivalent requests** using a stable error code, such as `IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST`.

### 5.1. What Belongs in a Fingerprint?

Hashing raw body bytes alone is insufficient. Depending on the endpoint, “same operation” may depend on:

| Component | Example | Can it affect semantics? |
| --- | --- | --- |
| HTTP method and logical operation | `POST reservation.create.v1` | Yes, typically already in `operationScope`. |
| Resource/path params | `/reservations/res_8472/confirm` | Yes: confirming two different reservations is not equivalent. |
| Business query params | `?dryRun=true` | Yes if it alters behavior. |
| Body fields | SKU, quantity, currency, order ID | Yes, must be compared. |
| Business headers | `If-Match`, negotiated processing version | Yes if it affects conditions/behavior. |
| Raw `Authorization` token | Token changes after refresh | **Should not** hash token; use verified caller scope. |
| `User-Agent`, `X-Request-Id`, trace headers | Changes per attempt | Usually **no**, as they do not change the logical operation. |
| `Accept-Language` | May change response language | Policy choice: whether it affects fingerprint/response representation. |

In the `reservation.create.v1` example, a fingerprint could be constructed from:

```json
{
  "semanticVersion": 1,
  "method": "POST",
  "operation": "reservation.create.v1",
  "path": "/v1/reservations",
  "business": {
    "externalOrderId": "order-1042",
    "warehouseId": "WH-HCM",
    "items": [{"sku": "SKU-101", "quantity": 3}]
  }
}
```

The server validates/normalizes data against the schema and computes a digest, e.g., SHA-256 over the defined canonical representation. Choosing SHA-256 is a technical illustration for **fingerprint comparison**, not caller authentication proof.

### 5.2. JSON Has No Single Canonical Byte Form

These two JSON documents carry the same meaning:

```json
{"warehouseId":"WH-HCM","quantity":3}
```

```json
{"quantity":3,"warehouseId":"WH-HCM"}
```

Hashing **raw bytes** yields different digests despite identical keys/values. Conversely, arbitrary normalization can make two differently intended requests appear identical. Choose explicitly:

**Policy A — Compare raw body bytes.** Simple, predictable at the transport layer, but clients must resend exact bytes; changing key order, whitespace, or encoding may be treated as a different request.

**Policy B — Compare semantic canonical form.** Parse/validate, normalize in a defined manner (field order, decimals, timezones, default fields, array semantics), then hash. More complex, yet accommodates SDKs with varying JSON serializers.

This lesson selects a **versioned semantic fingerprint**. Key rules:

- **Object field order** may be normalized; **array order** may only be normalized if the domain treats the array as an unordered set.
- `null`, omitted fields, and default values may **mean different things**; do not merge them implicitly.
- `1`, `1.0`, and `"1"` may or may not be equivalent depending on decimal/integer/string schemas.
- Timestamps with different offsets representing the same instant may be normalized **if** the contract specifies an instant, not a calendar date.
- If the API changes default values or canonicalization rules, manage `fingerprintVersion` so in-flight retries do not falsely break.

**Do not canonicalize before validating permissions and schema.** Only permitted fields with clear semantics should determine request equivalence.

### 5.3. Should “Unimportant Changes” Be Ignored?

Suppose a customer message includes a display-only `note` field that does not alter stock-holding side effects. A provider **could** exclude it from the fingerprint, but must consider response replay: retrying with a new note will not update the stored note. If the client believes the new note took effect, misunderstandings still arise.

A safe, easy-to-explain policy is: **every field affecting side effects or promised responses must be included**. If any field is ignored, document it explicitly in the contract.

## 6. Lifecycle of a Key and Idempotency Record

An illustrative record:

```json
{
  "scope": {
    "tenantId": "tenant-A",
    "clientId": "sales-web",
    "operationId": "reservation.create.v1"
  },
  "idempotencyKey": "7f419cea-2f50-4db4-956b-9db8788e42b8",
  "fingerprintVersion": 1,
  "requestFingerprint": "sha256:<digest>",
  "state": "COMPLETED",
  "resourceId": "res_8472",
  "createdAt": "2026-11-27T09:00:00Z",
  "completedAt": "2026-11-27T09:00:01Z",
  "expiresAt": "2026-11-28T09:00:00Z"
}
```

This record is **internal storage data**, not a required API response. `expiresAt` is the **retention deadline for the idempotency outcome**, not when the reservation itself expires.

### 6.1. Illustrative State Model

```mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> IN_PROGRESS: Claim unique scope + key
    IN_PROGRESS --> COMPLETED: Business commit + stored outcome
    IN_PROGRESS --> TERMINAL_FAILURE: Definitive failure per policy
    IN_PROGRESS --> RECOVERY_REQUIRED: Crash / lease expired / outcome unclear
    RECOVERY_REQUIRED --> IN_PROGRESS: Reconcile and reacquire safely
    RECOVERY_REQUIRED --> COMPLETED: Discovered already committed
    TERMINAL_FAILURE --> [*]: Retention expired
    COMPLETED --> [*]: Retention expired
```

**Never treat `lease expired` as proof the old task failed to commit.** A worker might be slow, disconnected, or have called an external service successfully without recording the result. Before granting re-execution, verify via transactions/fencing/reconciliation or upstream idempotency keys.

### 6.2. States and Retry Responses

| Server record | Fingerprint | Typical behavior |
| --- | --- | --- |
| Does not exist | Valid | **Claim atomically** then execute the new operation. |
| `IN_PROGRESS` | Matches | Bounded wait, return `409` with code `IDEMPOTENCY_OPERATION_IN_PROGRESS`, or `202` with job status if async. |
| `COMPLETED` | Matches | Return **committed outcome** (same resource/decision), do not re-execute side effect. |
| `TERMINAL_FAILURE` | Matches | Return stored failure per policy, or published retry rule for that error. |
| Record exists | **Differs** | Return key reuse error; neither treat as retry nor create new operation. |
| `RECOVERY_REQUIRED` | Matches | Recover/reconcile, avoiding blind re-run when outcome is uncertain. |
| Record past TTL | No record left | May be treated as a new request **if no other constraints exist**; must document risks and reconciliation path. |

No HTTP rule mandates a single universal status code for `IN_PROGRESS` or mismatch across all endpoints. This lesson chooses **`409 Conflict` when concurrently in progress** and **`422 Unprocessable Content` when reused with a different request**. This is the **example API's mapping**.

## 7. Response Commitments on Retry: What Result Is Returned?

### 7.1. Replaying a Successful Result

Initial request:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 7f419cea-2f50-4db4-956b-9db8788e42b8

{"externalOrderId":"order-1042","warehouseId":"WH-HCM","items":[{"sku":"SKU-101","quantity":3}]}
```

First response (may be lost):

```http
HTTP/1.1 201 Created
Location: /v1/reservations/res_8472
Content-Type: application/json
Cache-Control: no-store

{"id":"res_8472","status":"reserved","externalOrderId":"order-1042"}
```

Retry with matching key/body/scope after commit:

```http
HTTP/1.1 201 Created
Location: /v1/reservations/res_8472
Content-Type: application/json
Cache-Control: no-store
Idempotency-Replayed: true

{"id":"res_8472","status":"reserved","externalOrderId":"order-1042"}
```

`Idempotency-Replayed` here is an **API extension header**, not a mandatory HTTP header. Specific commitments of this lesson:

- Retries return the **same HTTP status and stored business body**, with `Location` pointing to the **same reservation** if the caller still has permission.
- Headers generated **per HTTP response** (such as `Date`, request ID, trace ID) may differ; it is not “byte-for-byte identical response.”
- **No second reservation is created**, and inventory is not deducted again.
- If the caller loses access rights, enforce security policy before responding; replay may be denied rather than leaking old contents.
- The returned response is the **outcome of the original operation**, not a promise of the latest reservation snapshot at retry time.

If the client needs the **current** resource state, it should call `GET /v1/reservations/res_8472` per current permissions; do not treat replayed responses as the freshest read model.

### 7.2. New Key with Identical Body Is a New Operation

```text
POST /v1/reservations
  key = K1, body = B -> res_8472

POST /v1/reservations
  key = K2, body = B -> another creation operation
```

If business rules forbid two reservations for the same `externalOrderId`, the server needs a **unique business constraint** or independent domain check. **An idempotency key does not replace the rule that one order has only one reservation**, because a caller might accidentally send a new key.

### 7.3. Failure Responses

Some failures have deterministic outcomes:

- `422 VALIDATION_FAILED` occurring **before claiming the key** → API might not persist an idempotency result; client fixes payload and sends a new key per policy.
- `409 INSUFFICIENT_STOCK` decided **after processing a claimed operation** → provider may store it as a **terminal business outcome** so retrying the same key does not re-execute against changed stock.
- `503 DEPENDENCY_UNAVAILABLE` before any side effect → may allow retrying with the same key, with clean synchronized state transitions.
- Internal timeout or unknown third-party outcome → **do not delete the record and re-run**; reconcile the outcome.

There is no universal rule to “cache all 5xx” or “never cache errors.” Decide based on **where side effects occur**, outcome determinism, and recoverability.

## 8. Two Concurrent Requests Carrying the Same Key

A common problem: due to fast retries or double UI clicks, **two requests with the same key arrive concurrently before the first completes**.

If an implementation does:

```text
if (not exists(key)):
    createReservation()
    saveKey(key)
```

both workers may see “does not exist” and both create reservations. That is a **race condition**, and the idempotency record is written too late.

### 8.1. Claim Must Be Atomic

Within the same namespace, a mechanism must guarantee **only one execution acquires processing rights**:

```text
UNIQUE (tenant_id, client_id, operation_id, idempotency_key)
```

Use unique constraints/transactions/compare-and-set or a distributed primitive with **atomic and fencing guarantees**. Do not rely on a non-atomic check-cache then set-cache.

```mermaid
sequenceDiagram
    autonumber
    participant C1 as Client request 1
    participant C2 as Client retry 2
    participant A as API workers
    participant S as Idempotency store
    participant D as Reservation DB
    C1->>A: POST key K, fingerprint F
    C2->>A: POST key K, fingerprint F
    A->>S: Atomic claim (scope,K)
    S-->>A: One worker wins, one sees IN_PROGRESS
    A->>D: Winning worker creates reservation
    D-->>A: res_8472 committed
    A->>S: Store COMPLETED + outcome
    A-->>C1: 201 Created
    A-->>C2: 409 in progress or 201 replay once complete
    Note over A,D: Never two commits for the same operation
```

This diagram is an outline; in real implementations, **the idempotency claim and business side effect must be linked by commit/recovery guarantees**. If they live in two separate stores, a crash between steps can still leave an ambiguous outcome.

### 8.2. In-Progress: Wait or Return Error?

Three strategies:

1. **Wait briefly:** the second request waits up to a short duration; if the first finishes, replay. Simple for clients, but holds connections and workers.
2. **409 in-progress:** return Problem Details telling the client to retry the **same key** after backoff. Do not convert this error into a new reservation.
3. **202 with job status:** suited for async operations; server publishes `operationId`/`statusUrl` for polling, avoiding continuous retries.

Choose based on latency and execution model; you can combine a short wait with `409` or `202`. **Never treat `202 Accepted` as proof business work completed.**

### 8.3. In-Progress Example

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 2

{
  "type": "https://api.warehouse.example/problems/idempotency-in-progress",
  "title": "Operation with the same key is in progress",
  "status": 409,
  "code": "IDEMPOTENCY_OPERATION_IN_PROGRESS",
  "detail": "A prior request with the same key does not have a final outcome yet."
}
```

`Retry-After: 2` is a **timing hint**, not a guarantee the operation will finish in exactly two seconds. Clients must bound retry duration, use backoff/jitter, and respect quotas.

## 9. Same Key, Different Request: Must Error Clearly

Suppose `K` was claimed for quantity 3, and later the client sends `K` for quantity 7:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/idempotency-key-reused",
  "title": "Idempotency key already used for a different request",
  "status": 422,
  "code": "IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST",
  "detail": "Use a new key if this is a new operation."
}
```

In the illustrative contract, **clients must not automatically retry with the same key while keeping the new body**. They must decide:

- If this is truly a new operation → generate a **new key**, preserving business correctness.
- If the client accidentally altered the payload during retry → restore the **original operation's** payload or reconcile state.
- If uncertain whether the previous operation succeeded → look up by `externalOrderId` or the operation status endpoint before creating anew.

**Never return the original fingerprint, raw body, or other tenants' details** in a key-reuse error. The server may log reason codes/sanitized IDs to aid investigation.

### 9.1. A Key Must Not Act as a “Placeholder” for Mutating Payloads

An easy-to-get-wrong strategy:

```text
Create K for request A
If no response yet, mutate A to A' while keeping K
Server "updates" stored key content and runs A'
```

This violates the one-key ↔ one-logical-operation promise, especially since A might have already committed. Once claimed, **the key's fingerprint must be treated as immutable for the protection window**, absent a dedicated explicit migration mechanism.

## 10. Retention and TTL: Bounded Guarantees, Not Forever

Storing every key forever incurs storage costs, retains sensitive data, and complicates deletion requirements. Yet deleting too soon turns late retries into new operations.

An example policy:

```text
Idempotency retention:
  operation: reservation.create.v1
  successful/terminal outcomes: 24 hours after claim
  active operations: clean up only after outcome reconciliation
  stale in-progress records: recovery workflow, never blind deletion
  expired keys: may be accepted as new operations
  separate business uniqueness: externalOrderId per tenant
```

**24 hours is only an example.** Payments, refunds, or shipment creations may demand longer retention/evidence along with non-duplicate business ID rules.

### 10.1. TTL Must Match Actual Retry Behavior

When picking retention, examine:

- Maximum duration a client may hold requests in an offline queue.
- Network retry/backoff duration and business transaction deadlines.
- Worker delays, message queue lags, failovers, and post-incident replays.
- Business ID/transaction ID retention and reconciliation needs.
- Storage costs and data-retention policies.

An offline client re-sending a key after 3 days against a 24-hour TTL **is no longer fully protected by this store alone**. The contract must state this; clients may need to check operation status or business references before resending.

### 10.2. Upon TTL Expiry, Do Not Assume “Safe to Duplicate”

If creating a reservation for `externalOrderId = order-1042`, **business uniqueness** on `(tenantId, externalOrderId)` can prevent duplicates after the idempotency record expires. Yet the exact handling still needs clarity: whether to return `409`, fetch and return the old reservation, or create a new operation depends on domain rules.

Key retention and business uniqueness have **different scopes and lifetimes**; combine them when duplicate creation carries heavy consequences.

### 10.3. Never Let TTL Depend on Client Clocks

The server manages claim and expiration timestamps using trusted clocks/infrastructure. Never use a client-asserted `createdAt` to decide whether a record expired. In distributed systems, manage clock skew, storage TTLs, and cleanup mechanisms properly.

## 11. Atomic Binding Between Record and Side Effect

### 11.1. Single Database Transaction

If the idempotency ledger and reservation table share a transactional database, you can do:

```text
BEGIN TRANSACTION
  INSERT idempotency record (scope, key, fingerprint, IN_PROGRESS)
    -- unique constraint guards races
  CHECK quota, inventory, domain constraints
  INSERT reservation (id=res_8472, ...)
  UPDATE inventory with atomic condition
  UPDATE idempotency record SET state=COMPLETED,
    response_status=201, resource_id=res_8472, ...
COMMIT
```

This is **transactional pseudocode**. Avoid races between checking stock and updating stock, and ensure duplicate reservations cannot occur. If the ledger is only marked complete **after commit** in a separate transaction, a crash can leave the record uncompleted even though the reservation exists.

### 11.2. When Calling External Providers

Example of a payment API calling a payment provider:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Payment API
    participant L as Local idempotency ledger
    participant P as External payment provider
    C->>A: POST charge + key K
    A->>L: Claim K
    A->>P: Create charge, provider idempotency/ref ID
    P->>P: Charge committed
    P--xA: Response lost
    Note over A: Unknown whether charge committed
    A->>L: Mark RECOVERY_REQUIRED
    C->>A: Retry same K
    A->>P: Reconcile by provider transaction/reference
    P-->>A: Existing charge found
    A->>L: Store COMPLETED + provider charge ID
    A-->>C: Return existing charge result
```

Two systems do not share an atomic transaction merely by sharing a key. It is safer when the provider supports its own idempotency or lookups by a **stable business reference**, paired with reconciliation and no blind retries after timeouts.

### 11.3. Outbox and Message Consumers

An API might commit a reservation and emit `reservation.created` via a message broker. Publishing separately after the transaction means a crash can leave the **reservation created but the event lost**. Consider a **transactional outbox** to persist within the same transaction as the business write, then have a worker publish under controlled retries.

Message consumers must **deduplicate by event identity within the appropriate producer/topic namespace** since brokers may redeliver events. An HTTP idempotency key at API ingress **does not automatically prevent duplicate events** downstream unless event IDs or consumer state are managed.

### 11.4. Leases, Fencing, and Slow Workers

If worker A claims a key and hangs, the lease expires and worker B begins reprocessing. Later A wakes up and commits; both could cause side effects. For distributed workloads, use **fencing tokens / monotonic generations**, atomic state transitions, or equivalent checks at the target resource so **old workers cannot commit after losing processing ownership**.

A distributed lock does not guarantee safety after TTL expiry if the target resource never checks current ownership. That is why you cannot simply add a Redis lock and claim “exactly once.”

## 12. Idempotency in Asynchronous Operations

If reservation creation spans multiple steps and the API returns `202 Accepted`:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_5001
Content-Type: application/json

{
  "operationId": "op_5001",
  "status": "pending",
  "statusUrl": "/v1/operations/op_5001"
}
```

Retrying with the same key must return the **same logical operation** `op_5001`, not enqueue a new job. Clients poll `GET /v1/operations/op_5001` for `pending/running/succeeded/failed` per schema.

### 12.1. Distinguishing Enqueue Outcome from Business Outcome

| Event | Meaning | What must not be inferred |
| --- | --- | --- |
| Received `202` | API accepted the request for later processing | The reservation was definitely created. |
| Wrote `IN_PROGRESS` | Key was claimed for processing | Side effect definitely has not happened. |
| Worker created reservation, hasn't updated ledger | May have already committed | Safe to immediately re-run. |
| Operation `succeeded` | Business commit confirmed per contract | Resource will never change again. |
| Operation `failed` | Workflow reported terminal failure | Safe to skip reconciling all dependencies. |

On enqueue timeouts, idempotency at the **job-acceptance layer** binds to the same key/scope; on worker retries, **execution-layer** idempotency keys off operation ID/business ID.

### 12.2. Events and Callbacks

If the system sends a webhook upon success, recipients may receive duplicate events from retries. Separate event IDs and deduplication are required; never assume webhook delivery occurs only once merely because the initial request carried `Idempotency-Key`. Event contracts must specify ID scope, versioning, ordering, and retention.

## 13. Distinguishing Idempotency from Optimistic Concurrency

These are two distinct problems often appearing in the same API:

**Idempotency:** the same operation is re-sent → do not duplicate its effect.

**Concurrency control:** multiple **different** operations touch the same resource → prevent lost overwrites/invalid conflicts.

Suppose reservation `res_8472` is `reserved` with ETag `"v4"`:

```http
POST /v1/reservations/res_8472/confirm HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Idempotency-Key: e4d9a6fb-1c85-4e48-a423-d73d187829aa
If-Match: "v4"
Content-Type: application/json

{"confirmedBy":"operator-7"}
```

| Case | Issue | Illustrative outcome |
| --- | --- | --- |
| Retry **same key**, same fingerprint after confirm committed | Duplicate delivery | Return committed confirm result, do not confirm twice. |
| Request **new key**, `If-Match: "v4"` when resource is now `v5` | HTTP precondition failed | `412 Precondition Failed` per conditional request semantics. |
| Request new key, valid ETag, but status is `cancelled` | Business state conflict | `409 Conflict` per example contract. |
| Two different-key requests change state concurrently | Concurrency race | Needs atomic state transition/transaction, not just separate keys per request. |

**Do not use idempotency keys to replace `If-Match`**, and do not use ETags to stop two new-key requests from creating two orders. Both mechanisms can work together, but an order of evaluation must be chosen:

- If the key is already `COMPLETED` with the original request's fingerprint, a retry may replay the **old outcome** per contract, even if the resource now has a new ETag.
- If it is a **new operation**, the server evaluates `If-Match` against the **current** state and applies HTTP rules; do not replay simply because the body matches.
- If `If-Match` is included in the fingerprint, a client changing the ETag while keeping the old key hits a **mismatch**, rather than silently becoming a new operation.

### 13.1. Check Order Must Not Create Authorization Bypasses

No single trivial ordering suffices for every endpoint because idempotency replay, HTTP preconditions, and authorization interact. Durable principle: **authentication/authorization and tenant boundaries must be enforced on every request**, while replay decisions bind to the **same logical attempt** without sneaking in new writes.

The contract should illustrate retries after commit when `If-Match` no longer matches, so clients know whether they receive a replay or a new conflict response.

## 14. Security and Protection Against Key Abuse

### 14.1. Never Use Keys as Proof of Identity

Keys can appear in debug logs, crash reports, or observed retry traffic. They should be hard to guess, yet **carry no intrinsic authority**. When a caller supplies a valid key while no longer permitted to invoke the endpoint, the API must **reject** rather than return a response just because “the key matched.”

Never store raw tokens, cookies, passwords, or secrets in fingerprints, namespaces, or idempotency tables. `clientId` and `tenantId` must come from the **verified principal**.

### 14.2. Attackers Guessing Keys or Flooding New Keys

| Abuse | Consequence | Mitigation |
| --- | --- | --- |
| Guessing keys in a shared namespace | Could try finding/hijacking others' responses | Scope by caller and authz replay; high entropy; do not leak existence outside permissions. |
| Generating unlimited new keys | Ledger and side-effect bloat | Rate limits/quotas, retention, and request limits. |
| Sending overly long/unusual Unicode keys | Parser/store or log overload | Enforce length, encoding, grammar limits; reject clearly. |
| Using same key across two endpoints | Operation confusion if unscoped | Namespace by operation ID/method/normalized route. |
| Reusing old key after account/tenant change | Boundary bypass or duplicates | Scope from current identity, business uniqueness, and migration policies. |
| Keys containing PII/order numbers | Data leakage via headers/logs | Generate opaque random keys; record business IDs in separate fields. |
| Reusing key with different body | Can mislead client about side effects | Versioned fingerprint, return mismatch error. |

### 14.3. Logs and Metrics

Do not use raw keys, URL queries, or PII as **metric labels**, as they cause high cardinality and data leaks. Log **sanitized hashes/IDs** of keys for request-ID correlation with suitable access control and retention.

Useful metrics:

```text
idempotency_claim_total{operation="reservation.create.v1",result="new"}
idempotency_replay_total{operation="reservation.create.v1",result="completed"}
idempotency_conflict_total{operation="reservation.create.v1",reason="fingerprint_mismatch"}
idempotency_in_progress_total{operation="reservation.create.v1"}
idempotency_recovery_required_total{operation="reservation.create.v1"}
```

Monitor unusual mismatch rates, records stuck in `IN_PROGRESS` too long, post-TTL hits, hot keys, and lookup latency — not just HTTP `201` counts.

## 15. Error Contracts, Statuses, and Consumer Documentation

An idempotent endpoint should specify:

| Condition | Example HTTP status | Structured error code |
| --- | --- | --- |
| Missing key on required endpoint | `400 Bad Request` | `IDEMPOTENCY_KEY_REQUIRED` |
| Malformed or overlong key | `400 Bad Request` | `INVALID_IDEMPOTENCY_KEY` |
| First execution succeeds | `201 Created` | Not an error; returns resource ID. |
| Retry completed, fingerprint matches | `201 Created` replayed per contract | Not an error; same resource. |
| Key currently in progress | `409 Conflict` | `IDEMPOTENCY_OPERATION_IN_PROGRESS` |
| Key used for non-equivalent request | `422 Unprocessable Content` | `IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST` |
| Caller unauthenticated | `401 Unauthorized` | `AUTHENTICATION_FAILED`, appropriate challenge |
| Authenticated but forbidden to execute/replay | `403 Forbidden` or `404` per policy | `INSUFFICIENT_PERMISSION` or non-disclosing code |
| Idempotency store temporarily unreachable | `503 Service Unavailable` may fit | `IDEMPOTENCY_STORE_UNAVAILABLE`; **do not fail open** for dangerous side effects |
| Async operation accepted | `202 Accepted` | Not an error; provides operation status. |

These mappings are **consistent examples**, not universal status codes across all systems. Many APIs pick `409` for key mismatches; if changing mappings, providers must document them, test SDKs, and plan compatibility.

### 15.1. Missing Key Example

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/idempotency-key-required",
  "title": "Missing operation identifier key",
  "status": 400,
  "code": "IDEMPOTENCY_KEY_REQUIRED",
  "detail": "This endpoint requires Idempotency-Key for creating a reservation."
}
```

The body uses **Problem Details (RFC 9457)**: `type`, `title`, `status`, `detail` follow the standard model; `code` is an **application extension**, not a mandatory RFC field. Consumers branch on status and stable `code`/`type`, not by parsing translated messages.

### 15.2. Never Fail Open When the Store Errors

Wrong:

```text
Try lookup idempotency store
If timeout:
  skip dedup
  execute createReservation() anyway
```

If idempotency is mandatory to stop duplicate transactions, this breaks the contract right when the system degrades. **Reject temporarily**, or have a fallback that truly preserves the designed atomicity/business uniqueness. You cannot promise retry safety if the side-effect-protecting dependency is bypassed.

### 15.3. HTTP Caches Differ from Idempotency Stores

`Cache-Control`, `ETag`, HTTP proxy caches, and idempotency ledgers serve different purposes. Never rely on `Cache-Control: no-store` to prevent duplicate business operations. Conversely, storing a response in an idempotency ledger does not turn it into a publicly cached HTTP response.

For data containing user/order details, caching and replay policies must prevent cross-tenant leakage. `Idempotency-Key` is passed in request headers and managed by the application, not as a default shared HTTP proxy cache key.

## 16. Implementation Pseudocode with Namespace and Transaction

The example below is a **logical sketch**, not production code. It assumes a transactional ledger + business storage and a trusted authorization function.

```typescript
type Scope = {
  tenantId: string;
  clientId: string;
  operationId: "reservation.create.v1";
};

type RequestData = {
  externalOrderId: string;
  warehouseId: string;
  items: Array<{ sku: string; quantity: number }>;
};

async function createReservation(req: HttpRequest) {
  const principal = await authenticate(req);
  authorize(principal, "reservation.create", req.body);

  const key = parseAndValidateIdempotencyKey(
    req.headers["idempotency-key"]
  );
  const body = validateReservationBody(req.body);
  const scope: Scope = {
    tenantId: principal.tenantId,
    clientId: principal.clientId,
    operationId: "reservation.create.v1"
  };
  const fingerprint = computeSemanticFingerprint({
    version: 1,
    operation: scope.operationId,
    body
  });

  return transaction(async tx => {
    const claim = await tx.claimOrLoadIdempotency(
      scope, key, fingerprint
    ); // atomic unique claim, not SELECT then INSERT

    if (claim.fingerprintMismatch) {
      throw problem(422, "IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST");
    }
    if (claim.completed) {
      authorizeReplay(principal, claim.resourceId);
      return claim.storedOutcome;
    }
    if (claim.inProgressByAnotherWorker) {
      throw problem(409, "IDEMPOTENCY_OPERATION_IN_PROGRESS");
    }

    const reservation = await tx.createReservationAtomically(
      principal.tenantId, body
    ); // check inventory and domain constraints in DB

    const outcome = {
      httpStatus: 201,
      resourceId: reservation.id,
      body: {
        id: reservation.id,
        status: reservation.status,
        externalOrderId: reservation.externalOrderId
      }
    };
    await tx.completeIdempotency(scope, key, fingerprint, outcome);
    return outcome;
  });
}
```

Details to watch closely when implementing:

- `authorize` on new requests is not enough; **replays must also check permissions** on the actual outcome.
- `claimOrLoadIdempotency` requires unique constraints/atomic behavior; improper transaction isolation can still race.
- `inProgressByAnotherWorker` only occurs when the transaction/claim design separates waiting states; a long DB transaction does not necessarily expose an `IN_PROGRESS` row to other requests.
- Do not perform external side effects outside the transaction without recovery mechanisms; this example fits only when **business writes can commit together** with the ledger.
- If responses include sensitive data subject to changing permissions, `storedOutcome` may need re-rendering or policy-based masking instead of verbatim body replay.
- If response serialization fails after commit, the record must still hold enough outcome state for retries to yield a deterministic result.

### 16.1. Suggested Persistence Schema

```sql
-- Illustrative SQL; must be adapted to actual DB and schema.
CREATE TABLE api_idempotency (
    tenant_id          VARCHAR(128) NOT NULL,
    client_id          VARCHAR(128) NOT NULL,
    operation_id       VARCHAR(160) NOT NULL,
    idem_key           VARCHAR(128) NOT NULL,
    fingerprint_ver    INTEGER NOT NULL,
    request_digest     VARCHAR(128) NOT NULL,
    state              VARCHAR(32) NOT NULL,
    resource_id        VARCHAR(128),
    response_status    INTEGER,
    response_body      TEXT,
    created_at         TIMESTAMP NOT NULL,
    expires_at         TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, client_id, operation_id, idem_key)
);
```

The goal is illustrating a **unique namespace**. In practice, consider encryption/access controls on `response_body`, data minimization, retention, indexes, transaction/row locks, key length, query quotas, cleanup, and clients permitted to access multiple tenants. Do not assume `TIMESTAMP` stores timezones; pick appropriate timestamp types and normalization in real designs.

### 16.2. Do Not Store Huge Responses Unnecessarily

An endpoint returning large payloads might store only `resourceId + operationOutcome + response schema version` and reconstruct a controlled representation. However, if the API promises to **replay the exact body seen on the first call**, reconstructing from current state can produce differing results. This is a **trade-off among state storage, response compatibility, and security** that must be declared upfront in the contract.

## 17. What Must OpenAPI and Consumer Documentation Specify?

OpenAPI can declare headers, but it cannot enforce unique claims or atomic side effects.

```yaml
paths:
  /v1/reservations:
    post:
      operationId: createReservation
      summary: Create a reservation with retry protection
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          description: >
            Random key, max 128 characters, reused for retries of
            the same logical operation within 24 hours (example).
            Namespace: authenticated tenant + client + reservation.create.v1.
            Same key with a different payload is rejected.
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
              required: [externalOrderId, warehouseId, items]
              properties:
                externalOrderId: {type: string}
                warehouseId: {type: string}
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
        "201":
          description: Created successfully or replayed committed result
        "400":
          description: Invalid key/request
        "401":
          description: Not validly authenticated
        "403":
          description: Insufficient permissions
        "409":
          description: Same key currently being processed
        "422":
          description: Key already used with a non-equivalent request
        "503":
          description: Temporarily unable to guarantee safe processing
```

This is an **abbreviated example**: it omits response schemas, Problem Details schemas, security schemes, quotas, ETag, error extensions, and full canonicalization details. Real endpoints must specify:

1. Whether the key is required or optional, and for which methods/paths.
2. Key scope by **tenant, client, subject, operation, and version**.
3. What constitutes the **same request** and how the fingerprint is computed.
4. Retention/TTL and post-TTL behavior.
5. Statuses/codes returned for in-progress, mismatch, terminal business failures, and unknown outcomes.
6. How status/body/headers are returned on retry and how permissions are verified.
7. Whether operation lookup by business ID/status URL is supported on extended timeouts.
8. Which atomicity guarantees apply to databases, events, and external dependencies.
9. Quotas, security, monitoring, migration, and backward compatibility.

## 18. Contract Testing: Distinguishing Retries, New Tasks, and Conflicts

A good test suite observes **actual side-effect counts**, not just HTTP statuses. If two `POST`s return the same ID yet the database deducted inventory twice, idempotency still fails.

| ID | Scenario | Expectation |
| --- | --- | --- |
| IDEM-01 | First request with new key K, valid payload | One record claimed, one reservation created. |
| IDEM-02 | Retry K with same scope/body after commit | Returns old result; **does not create** a second reservation or deduct stock again. |
| IDEM-03 | First response lost but commit succeeded | Retrying same K retrieves the exact original reservation. |
| IDEM-04 | Client uses a **new key** with identical body | Treated as a new operation by idempotency; business unique constraints decide if duplicate orders are allowed. |
| IDEM-05 | Same K across different tenants | No namespace collision, no reading prior tenant's data. |
| IDEM-06 | Same K, same tenant, different client IDs | Separate namespaces per illustrative policy. |
| IDEM-07 | Same K for `reservation.create` and `reservation.cancel` | Does not confuse the two logical operations. |
| IDEM-08 | Same K, body changes `quantity: 3 → 7` | Error `IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST`, no extra side effects. |
| IDEM-09 | Same K, JSON object field order changes | Under semantic fingerprint v1, treated as equivalent if schema agrees. |
| IDEM-10 | Same K, array items change order | Per published semantics; do not blindly assume array order is irrelevant. |
| IDEM-11 | Same K, missing field replaced with null | Evaluated per schema; do not assume identical fingerprint by default. |
| IDEM-12 | Same K, bearer token refreshed while caller scope stays same | Replays under current permissions, does not create new namespace from raw token change. |
| IDEM-13 | Same K, user permissions revoked before retry | Does not replay unauthorized data; authz enforced. |
| IDEM-14 | Same K, two requests arrive simultaneously | Only one worker gets side-effect rights; the other waits/409/202 per policy. |
| IDEM-15 | Idempotency store errors or times out | Does not skip dedup and create reservation anyway. |
| IDEM-16 | Record is `IN_PROGRESS` and client retries | Returns in-progress code or same operation status, creates no new resource. |
| IDEM-17 | Worker crashes **before commit** | Safely reconciles/recovers; does not leave key stuck indefinitely. |
| IDEM-18 | Worker crashes **after commit but before saving outcome** | Detects committed side effect, does not repeat it. |
| IDEM-19 | Lease expires, old worker resumes | Fencing/transactions block old worker from duplicate commits. |
| IDEM-20 | External dependency commits but response times out | Relies on provider idempotency/reconciliation, not blind retries. |
| IDEM-21 | Request carries stale `If-Match` with a **new** key | HTTP `412` per precondition, not treated as a replay. |
| IDEM-22 | Retry completed key after resource ETag changed | Replays per contract and authz checks, not treated as a new operation. |
| IDEM-23 | Key sent after retention expires | Post-TTL behavior as documented; business uniqueness/lookup still applies. |
| IDEM-24 | Duplicate key, one request in staging, one in prod | No cross-environment data/namespace leakage. |
| IDEM-25 | Key contains credentials, PII, or exceeds max length | Rejected per policy / secrets kept out of logs. |
| IDEM-26 | Caller floods with many new keys | Quotas and storage limits prevent abuse. |
| IDEM-27 | Async endpoint retried with K | Same `operationId`/job, no new job enqueued. |
| IDEM-28 | Worker processes same event twice | Downstream dedup by event/business identity prevents duplicate transactions. |
| IDEM-29 | Missing key on required endpoint | `400` + code `IDEMPOTENCY_KEY_REQUIRED`. |
| IDEM-30 | Key reused with different body | `422` + structured code, no raw original body leaked. |
| IDEM-31 | Cache/gateway returns a response belonging to another tenant | Blocked; replay properly scoped and authorized. |
| IDEM-32 | Same request with different trace/request ID headers | Not treated as a new operation per fingerprint policy. |
| IDEM-33 | Fingerprint version changes during API upgrade | Old records still compared/migrated under stable rules. |
| IDEM-34 | Job completes but response stores excessive sensitive data | Appropriate storage/retention/encryption/access; replay does not leak. |
| IDEM-35 | Server returns `409` in-progress with `Retry-After` | Client backs off properly without generating a new key. |
| IDEM-36 | Two requests share `externalOrderId` with different keys | Business unique constraint handles properly, not relying solely on keys. |
| IDEM-37 | Validation error prior to claiming key | Not saved / allows fixing per published policy; doesn't burn keys needlessly. |
| IDEM-38 | Business failure saved as terminal | Retrying same key returns same error class, never silently re-executes. |
| IDEM-39 | Requests distributed across two regions/instances | Unique claim covers everywhere accepting the operation; no multi-region double side effects. |
| IDEM-40 | Replay sent after resource permissions change | Cached outcome never bypasses authorization. |

### 18.1. Given–When–Then Tests

```text
AC-IDEM-01: Retry does not duplicate side effects
Given tenant-A/client sales-web uses key K to create a reservation
And   the first attempt committed res_8472 but the response was lost
When  the client retries with the same key K and equivalent request
Then  the API returns res_8472 per contract
And   total reservations created for this operation equals 1
And   inventory is deducted exactly once

AC-IDEM-02: Namespace prevents tenant mixing
Given tenant-A/client sales-web completed an operation with key K
When  tenant-B/client sales-web sends the same key K for tenant-B's operation
Then  tenant-B does not receive tenant-A's response/resource
And   tenant-B's operation is evaluated independently per policy

AC-IDEM-03: Key reuse with different payload
Given key K was claimed with requestedQuantity = 3
When  the client resends K with requestedQuantity = 7
Then  the API returns a mismatch error with a stable code
And   creates no extra reservation and does not modify the old transaction

AC-IDEM-04: Two workers running concurrently
Given two requests with identical callerScope, operationScope, key, and fingerprint
When  two workers start simultaneously with no existing record
Then  only one worker succeeds in claiming execution
And   committed business side effects equal exactly one
And   the other worker receives in-progress or replay per policy

AC-IDEM-05: Unclear external outcome
Given the payment provider may have committed before a network timeout
When  the local worker receives a retry with the same key
Then  it reconciles via provider reference/idempotency
And   does not blindly send a duplicate charge command
```

When running tests, inspect **unique rows, business record counts, stock/charge deltas, events/outbox, audits, and traces**, not just responses. Use fault injection in authorized environments: dropped responses, crashes at commit points, network partitions, instance failovers, and concurrent requests.

## 19. Practical Scenarios and Solutions

### Scenario A — “Generate a New UUID on Every Retry”

An app sends POST, times out, and immediately generates a new key.

**Solution:** A new key marks a **new operation**, so the server cannot tell it is retrying the earlier request. Clients must **preserve the logical operation's key** across retries; if uncertain past TTL, look up business/operation status to reconcile.

### Scenario B — “Global Key Only Is Enough”

A server stores `key → response` and ignores tenant/client. Two partners both send `K`.

**Solution:** Unsafe namespace that can leak data. Use `callerScope` derived from the verified principal plus `operationScope`, enforce authorization on replay, and never treat keys as access credentials.

### Scenario C — “Same Key, Changed Quantity to Fix a Mistake”

A client wants to change 3 items to 5 items while keeping the old key because “it's still the same order.”

**Solution:** If side effects differ, it is not an equivalent retry. Return a mismatch error; use a **new update operation** or a new key per business rules. To modify an already-created reservation, call the update endpoint with concurrency control.

### Scenario D — “SELECT Then INSERT”

Two pods simultaneously run `SELECT ledger WHERE key=K`, both see empty, and both create reservations.

**Solution:** Check-then-act is non-atomic. Use unique constraints/atomic claims/transactions or distributed mechanisms with equivalent guarantees; test with real concurrent execution.

### Scenario E — “Redis Lock Expired so Worker B Redoes It”

Worker A stalls, the lease expires; B executes, then A wakes up.

**Solution:** Lease expiry does not prove A skipped the side effect. Use fencing tokens/atomic state transitions or provider idempotency, and reconcile before re-running. Never mistake TTL locks for exactly-once.

### Scenario F — “Retries After 24 Hours Must Still Execute Once”

Key records expire after 24 hours, yet the mobile app can be offline for 72 hours.

**Solution:** The idempotency guarantee has expired unless another layer protects it. Adjust retention/lookup capabilities, or enforce business-ID uniqueness to stop duplicates. Do not promise system-wide exactly-once from a 24-hour TTL alone.

### Scenario G — “Succeeded Earlier, User Permissions Now Revoked”

Initially a user created a reservation, then lost access; the user retries K to read the old response.

**Solution:** Apply current authentication/authorization; never return sensitive data solely because the key matches. The contract may reject the replay or return a minimal permitted result, never re-running the side effect.

### Scenario H — “Idempotency Key Replaces ETag”

Two requests with different keys concurrently update one reservation from `reserved` to two different states.

**Solution:** Each key only blocks **duplicates of that specific request**, not coordinating two distinct operations. Use `If-Match`/optimistic concurrency, transactions/atomic state transitions, and clear `412`/`409` handling.

### Scenario I — “POST Transferred Money, Provider Timed Out”

The Payment API missed the response after the provider processed a charge.

**Solution:** Do not fire a new charge with a new key. Use provider idempotency/references and reconciliation; keep the local record in an indeterminate state until evidence confirms the outcome. Audit actual events rather than recording two successful charges for two HTTP attempts.

### Scenario J — “Async Job Returned 202, Retry Created Another Job”

An API accepts an export request, returns `202`, the client times out and resends the same key; the server enqueues another job.

**Solution:** Idempotency must cover **job creation**, returning the **same operation ID** on same-key retries. Downstream workers also need deduplication and job status tracking, because `202` does not prove the export finished.

## 20. Checklist Before Publishing an API with Idempotency-Key

1. **Business effects:** which operations can cause side effects on retry, and what defines “the same operation”?
2. **Caller scope:** determined by tenant, authenticated client, subject, or partner/workload? Is cross-tenant isolation enforced?
3. **Operation scope:** are logical operation IDs/methods/routes/resources stable and distinct across create/cancel/refund?
4. **Key generation:** do clients generate keys with sufficient entropy, one key per operation, preserved across retries?
5. **Key validation:** are format/length restricted, PII/secrets excluded, and keys prevented from acting as auth credentials?
6. **Request fingerprint:** are semantically relevant fields/headers/queries, canonicalization, and versioning documented?
7. **Mismatch:** are same-key different-content requests clearly rejected without updating the fingerprint or causing new side effects?
8. **Atomic claim:** do unique indexes/transactions/CAS prevent two workers from processing one key simultaneously?
9. **Crash recovery:** can side effects and outcome records commit together, or are outbox/reconciliation/fencing in place?
10. **Replay response:** are status/body/Location, dynamic headers, fresher resource state, and replay permissions specified?
11. **In-progress:** is wait, `409`, or `202` published with deadlines, retry/backoff guidance, and operation status?
12. **Terminal failures:** how are validation errors, business conflicts, `5xx`, and unknown outcomes retained/retried?
13. **Retention:** are explicit TTL, cleanup, offline/late retries, and post-TTL business uniqueness clear?
14. **Consistency:** are `If-Match`, atomic state transitions, multi-region, and external providers coordinated within bounds?
15. **Downstream:** do events/webhooks/queues have separate deduplication rather than relying on ingress keys for system-wide exactly-once?
16. **Security/quotas:** is authorization checked on replays, and are outcome storage, key scoping, rate limits, and tenant isolation covered?
17. **Observability:** do replay/conflict/in-progress/recovery metrics, sanitized logs, and transaction audits exist?
18. **Compatibility:** do changes to fingerprints, operation versions, TTLs, error codes, or replay responses have client upgrade paths?
19. **Testing:** are there tests for post-commit timeouts, pre/post-commit crashes, concurrent duplicates, TTL, mismatches, and cross-tenant isolation?

## Takeaway

**An idempotency key is the name of a logical operation within a clearly defined namespace**, not a global string inherently capable of blocking duplicates. A safe design combines **authenticated caller scope + stable operation scope + client-retained key across retries**, then checks a **request fingerprint** to reject reusing the key for a new purpose.

For that promise to hold under flaky networks and parallel workers, the server must also **atomically claim, persist outcomes, handle in-progress/crashes, enforce permissions on replay, publish TTLs, and reconcile external side effects**. Idempotency complements HTTP semantics, optimistic concurrency, business uniqueness, and auditing — **it does not replace them**. Only when these boundaries are documented in the API contract and tested against real side effects can consumers retry confidently without accidentally duplicating transactions.
