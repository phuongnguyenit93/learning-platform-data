# Risk of Duplicate Creation When Retrying Operations After an Ambiguous Failure

## 1. The Problem: Failing to Receive a Response Does Not Mean the Operation Failed

Suppose an order-management system calls a shipping API to create a shipment for order `ORD-5831`. The application sends `POST /v1/shipments`, waits for a bit, and reports a **timeout**. A staff member clicks “Retry,” or the HTTP library automatically resends the request. A minute later, the system has **two shipments**, two shipping labels, and potentially two billing charges.

Why? **A timeout only states that the caller did not receive a result within the wait window**; it does not assert that the provider failed to process the request. The server might have:

- Never received the request.
- Received it and was still processing when the client timed out.
- Committed it to the database, but the response was lost.
- Created the resource in its own system without finishing a third-party service call.
- Completed every step, yet the gateway dropped the connection before forwarding the response to the client.

When the client does not know which case occurred, the outcome is in an **ambiguous outcome** state from the client's perspective. Resending **the same unsafe operation** can turn one business intent into multiple side effects.

Within the **Idempotency, Concurrency, and Consistency** chapter of the `INTEGRATION_API_FUNDAMENTALS` module, this lesson focuses on identifying duplication risks during retries and designing API contracts so callers can safely recover results. This relates directly to HTTP request–response, error codes, resource design, reliability, performance, and responsibilities between two systems.

> **Key takeaway:** *Not receiving an answer* is different from *the server replying that the operation did not happen*. When the outcome is unclear, **do not switch to a new creation intent just to retry**.

## 2. A Concrete Scenario: POST Create Shipment After Timeout

### 2.1. Sample Contract

An illustrative shipping API accepts:

```http
POST /v1/shipments HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: create-shipment-ORD-5831-01

{
  "orderId": "ORD-5831",
  "carrierId": "CAR-17",
  "serviceLevel": "STANDARD",
  "packages": [
    {"weightGrams": 1200}
  ]
}
```

This is a hypothetical example. `Idempotency-Key` is a header supported by many APIs under **custom contracts**, not evidence that every HTTP server automatically recognizes or handles it. The key in this example represents **one specific shipment-creation intent** by the client.

An initial successful response could be:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/shipments/SHP-9027

{
  "shipmentId": "SHP-9027",
  "orderId": "ORD-5831",
  "status": "CREATED"
}
```

`201 Created` indicates the resource was created. Yet the client might **never see this response**, even though the database recorded `SHP-9027`.

### 2.2. Duplicate Creation Timeline Without Deduplication

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway
    participant S as Shipments API
    participant D as Database
    C->>G: POST create shipment, intent X
    G->>S: Forward request
    S->>D: INSERT shipment SHP-9027
    D-->>S: COMMIT succeeded
    S-->>G: 201 Created, SHP-9027
    Note over G,C: Response lost / client timeout
    C->>G: Retry POST, still intent X
    G->>S: Forward second request
    S->>D: INSERT shipment SHP-9028
    D-->>S: COMMIT succeeded
    S-->>G: 201 Created, SHP-9028
    G-->>C: Client sees SHP-9028
    Note over C,D: Two resources for one intent X
```

If the client only stores the ID from **the retry**, it may never detect that `SHP-9027` already exists. The consequence is not just two database rows: the system might purchase two labels, book two pickups, send two emails, or emit events twice.

**Note:** this is one possible failure branch, not a claim that every timeout causes duplicates. The danger is that **the client lacks enough information to tell which branch occurred**.

## 3. Accurately Classifying “Ambiguous Failures”

| What the client observes | What the client knows for certain | Could side effects have occurred? |
| --- | --- | --- |
| Timeout waiting for response | Did not receive full response in time | **Yes** |
| Connection closed after sending body | Connection did not complete as expected | **Yes** |
| Gateway returns `504 Gateway Timeout` | Gateway did not get a timely response from upstream | **Yes** |
| Gateway returns `502 Bad Gateway` | Problem while gateway processed upstream response | **Yes**, depending on failure point |
| Receives `503 Service Unavailable` | Server/gateway reports temporary unavailability | **Cannot infer** whether processed unless contract guarantees |
| Receives `500 Internal Server Error` | Server-side error occurred | **May have written partially or fully** |
| Valid `201` with complete body | Server reports created per contract | No ambiguity about reported creation result |
| `409` “operation in progress with same key” per contract | Request has a conflict/incomplete status | Must follow published re-check procedure |
| Client knows for certain **no bytes were sent** | In this proven case, request did not arrive from that attempt | Can retry as first request, but must consider earlier attempts |

**Do not build rules like “any 5xx means the request was not executed.”** HTTP codes describe observed response outcomes, not exact transaction logs inside the server's database.

### 3.1. Three Facts to Separate

1. **Request sent:** the client attempted to transmit the message.
2. **Side effect occurred:** for example, the shipment was created in the system.
3. **Client knows the outcome:** the client received sufficient proof/response to decide the next step.

These three do not always happen together. Network paths can lose information about step 2 before step 3.

### 3.2. Client Timeout Does Not Cancel Server Transactions

An HTTP library may stop waiting or close the socket when a timeout expires. That **does not automatically roll back a transaction** already committed on the backend. Even if the server detects the client disconnected, it may already have completed the work or continue running an asynchronous task.

If an API supports **canceling an operation** via a separate endpoint, distinguish *cancellation request accepted* from *original side effect guaranteed not to happen*. Those two outcomes are not automatically equivalent.

## 4. Why Can Retrying a POST Create Duplicates?

### 4.1. HTTP Method Idempotency Is Not “Always Returning the Same Response”

A method is **idempotent** under HTTP semantics when **the intended server effect of multiple identical requests is equivalent to that of a single request**. This concept is about **intended effect**, not requiring status/body to match every time.

| Method / scenario | Relevant semantics | Behavior on retry |
| --- | --- | --- |
| `GET` | Safe and idempotent per HTTP; not designed to cause business side effects per client intent | Can retry per policy, but load must be controlled |
| `PUT /resources/{id}` | Idempotent per HTTP when replacing/setting the same target state | Re-sending the same representation should not create extra target resources |
| `DELETE /resources/{id}` | Idempotent in target effect | First may return `204`, later `404` while effect stays equivalent |
| `POST /shipments` create | **Not inherently idempotent** | Re-sending can create extra shipments if API lacks deduplication |
| `PATCH` | Depends on patch semantics | Setting a field to a value can be idempotent; “increment by 1” is not |

Key point: **`POST` can be designed to be idempotent for a given intent via explicit mechanisms**, such as an idempotency key, but that does not make every `POST` automatically retry-safe.

A `GET` read operation can still create logs, statistics, or minor technical effects; HTTP idempotency focuses on the **requested effect**, not forbidding the system from logging.

### 4.2. “Same Body” Does Not Necessarily Mean “Same Intent”

Two orders for the same item and quantity could be **two independent orders**. Conversely, one order that timed out and was resent is **one intent to recover**. Identical bodies alone cannot tell the two cases apart.

Therefore:

- **One business intent** needs an identifier that stays stable across retries.
- **Two genuinely independent intents** must have different identifiers, even with identical bodies.
- Do not blindly deduplicate every request with the same JSON over an arbitrary period, as this can block legitimate transactions.

### 4.3. “Clicking Again” and “Automatic Retries” Carry the Same Risk

Retry sources include:

- A user clicking the “Create Shipment” button again.
- An HTTP SDK automatically retrying on timeout.
- A reverse proxy/gateway or service mesh retrying upstream.
- A job scheduler re-running after a crash.
- A message queue redelivering an event at least once.
- A partner system re-sending a webhook after failing to receive confirmation.

Even when the **application client does not intentionally retry**, another layer in the system may send duplicates. When designing idempotency, examine the **entire call chain**, not just UI buttons.

## 5. Strategies to Reduce Duplicate Creation: Choose by Operation Contract

| Strategy | How to apply | Limitations to understand |
| --- | --- | --- |
| **Client-chosen resource ID + PUT** | Write to a deterministic URI like `PUT /v1/shipment-requests/REQ-7001` per contract | Cannot be applied mechanically to every action; still needs auth, version, and state-rule checks |
| **Idempotency key for POST** | Resend same intent with **same key**; server looks up previous outcome | Effective only if server implements atomicity, scope/TTL, and published guarantees |
| **Unique business key** | E.g., `clientRequestId` unique within tenant, or suitable unique constraint | Must not force `orderId` unique if one order may have multiple shipments |
| **Status query / reconciliation** | `GET /v1/shipment-requests/{clientRequestId}` or published lookup endpoint | Indexes and state may be asynchronous; “not found” does not prove “not processed” |
| **Transaction & concurrency constraints** | Write side effect + idempotency record atomically | Hard when an operation spans multiple services or external systems |
| **Outbox & consumer deduplication** | Reliably emit events and deduplicate downstream | Reduces duplicate effects, does not create system-wide “exactly once” |

Usually **multiple layers must be combined**: an idempotency key prevents duplicate request execution at the API, a business key protects long-term uniqueness, transactions ensure consistent writes, and downstream workers guard against reprocessing events.

## 6. Designing an Idempotency Key Contract for POST

### 6.1. What Is an Idempotency Key?

An **idempotency key** is a client-sent value representing **a single logical operation**. The server uses it to recognize retries of the same operation and return the appropriate outcome instead of executing the creation effect again.

Example:

```http
POST /v1/shipments HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: c8e0a32d-22d1-47fa-9c9a-c4e2d803f518

{
  "orderId": "ORD-5831",
  "carrierId": "CAR-17",
  "serviceLevel": "STANDARD",
  "packages": [{"weightGrams": 1200}]
}
```

The client must save the key before sending, bound to **this shipment-creation intent**; on timeout, reuse **that exact key**. If each retry generates a new key, the server treats them as independent operations and creates duplicates.

### 6.2. Required Details to Publish

| Contract property | Question to answer | An illustrative choice |
| --- | --- | --- |
| Placement | Which header is accepted? | `Idempotency-Key` |
| Required or optional | Does shipment creation POST require a key? | Required on shipment-creation endpoint |
| Format | How long is the key, what characters are allowed? | UUID or string with sufficient entropy; 1–128 chars limit |
| **Scope** | Do two callers using the same key collide? | Isolated by tenant/principal or application + operation |
| Payload scope | What if same key has a modified body? | Reject with a dedicated error code |
| Retry effect | Does server return old response, old ID, or current state? | Return old creation result, same `shipmentId` |
| Concurrency | What if two requests with same key arrive simultaneously? | Only one executes; the other waits or gets in-progress status |
| Retention period | How long is key deduplication valid? | E.g., 24 hours from first recording |
| Expiration | How is a same-key request handled after TTL? | No longer guaranteed key dedup; must reconcile via business ID |
| Errors | How are validation, transient, and committed errors remembered? | Explicit per-state policy; do not blindly cache all 5xx |
| Authorization | Can someone use another's key to fetch results? | No; check auth and permissions before disclosing results |

**24 hours in the table is only an example**, not a universal standard. If a client may retry days later, a 24-hour TTL **cannot protect** all retries; a more durable intent identifier or safe reconciliation process is required.

### 6.3. A Key Is Neither a Credential Nor a Resource ID

`Idempotency-Key` **does not prove identity** and does not grant permission to view a shipment. Never use it instead of access tokens, API keys, or tenant checks. Nor is the key necessarily the shipment's ID; it represents the **creation operation** that may yield a separate shipment ID.

Keys must have low collision risk across operations within scope, but **randomness does not replace consistent server-side storage and verification**.

## 7. Four Responses That Must Be Clearly Defined

### 7.1. Initial Successful Creation

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/shipments/SHP-9027

{
  "shipmentId": "SHP-9027",
  "orderId": "ORD-5831",
  "status": "CREATED"
}
```

The server records the mapping between scope, key, request fingerprint, and result `SHP-9027`. If the client receives this response, it can store the ID and proceed.

### 7.2. Retry with Same Key and Same Intent After Completion

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/shipments/SHP-9027
Idempotency-Replayed: true

{
  "shipmentId": "SHP-9027",
  "orderId": "ORD-5831",
  "status": "CREATED"
}
```

The example API chooses to **return the status and body recorded on the first successful attempt**, including `201` and the same `shipmentId`. Another service might return `200 OK` with the existing resource, or `202` if still processing; document this consistently. The `Idempotency-Replayed` header here is an **illustrative extension**, not a mandatory HTTP header.

The guarantee required is not “the second call must be `201`,” but **never creating `SHP-9028` for the same intent** and letting the client know the outcome corresponds to the old key.

### 7.3. Request with Same Key Currently Running Elsewhere

A policy might respond with:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Retry-After: 2

{
  "type": "https://api.example.test/problems/idempotency-in-progress",
  "title": "Operation in progress",
  "status": 409,
  "code": "IDEMPOTENCY_IN_PROGRESS",
  "detail": "An operation with the same key is currently being processed"
}
```

This is a **sample API choice**; another server could wait for the outcome and replay, or return `202 Accepted` with a progress check URL. If `Retry-After` is used in this convention, clients understand it as a **contractual retry hint**, not proof that one retry will definitely succeed.

Crucially: an in-progress duplicate request **must never create an extra shipment record**. Clients should cap status-polling attempts and keep the same key.

### 7.4. Same Key with Different Payload

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/idempotency-key-reused",
  "title": "Idempotency key reused with different request",
  "status": 409,
  "code": "IDEMPOTENCY_KEY_REUSE_DIFFERENT_REQUEST",
  "detail": "The key has already been used for different request content"
}
```

The client must not “fix” this error by **generating a new key and resending as-is** without knowing which intent completed. If a genuinely new operation with different content is desired, it requires a new business decision, a new key, and a check of the previous record.

**Payload comparison:** the server can compute a fingerprint from intent-defining fields, method, endpoint, and contract version. Define JSON canonicalization or normalized data comparison to avoid mistaking equivalent representations for different ones — while **not ignoring fields that can alter effects**. Do not treat an ill-defined hash as sufficient evidence when the comparison policy is unspecified.

## 8. Why Must the Server Process Atomically and Guard Concurrency?

### 8.1. Anti-pattern: Checking Then Creating Without Locking

Two concurrent requests with the same key hit two instances:

```text
Instance A: SELECT key -> not found
Instance B: SELECT key -> not found
Instance A: INSERT shipment SHP-9027
Instance B: INSERT shipment SHP-9028
Instance A: INSERT idempotency record
Instance B: INSERT idempotency record or unique error
```

Even if the idempotency record has a unique constraint and **one key INSERT ultimately fails**, the side effect creating `SHP-9028` may have already happened beforehand. **Checking existence before writing is insufficient** under concurrency.

### 8.2. A Usable Transaction Model

When side effects reside in the **same database**, the server can use a single transaction to claim key ownership and create the shipment:

```text
function createShipment(request, principal):
    authenticateAndAuthorize(principal, request)
    validateRequest(request)
    scope = (principal.tenantId, principal.clientId, "POST /v1/shipments")
    fingerprint = canonicalFingerprint(request)

    begin transaction
        record = tryInsertUniqueIdempotencyKey(scope, key, fingerprint)

        if record already exists:
            verifySameFingerprintOrReturnConflict(record, fingerprint)
            return existingResultOrInProgressAccordingToContract(record)

        shipment = createShipmentOnce(request, principal)
        saveResultForKey(scope, key, fingerprint, shipment.id, responseMetadata)
    commit transaction

    return createdResponse(shipment)
```

This is **illustrative pseudocode**, not production-ready code. In practice:

- You need a **unique constraint** or distributed synchronization mechanism with equivalent correctness for `(scope, key)`.
- Same-key requests must be **serialized/coordinated** so only one executes the side effect. Lock waits, timeouts, and contention errors must be designed.
- Permissions on tenant, order, and carrier must be checked under current policy; mutable conditions must be guarded at the **write boundary**.
- The key record, outcome state, and shipment creation should be recorded **consistently/atomically** within a controllable transaction boundary.
- When a database transaction **has not committed**, errors must roll back the corresponding business changes; when **committed**, retries must retrieve the result.

If the server writes the shipment but fails to write the key record due to crashing between two separate transactions, duplication risk persists. Thus, **operation ordering and transaction boundaries are core**, not just adding a header to the API.

### 8.3. Useful States of an Idempotency Record

| State | Meaning | What should a same-key retry do? |
| --- | --- | --- |
| `IN_PROGRESS` | One execution currently holds processing rights | Do not create anew; wait or return “in progress” |
| `SUCCEEDED` | Effect completed per contract | Return old result or exact query path |
| `FAILED_FINAL` | Deterministically rejected, no effect requiring recovery per rules | Return published final error or apply policy |
| `UNKNOWN/RECONCILING` | Must reconcile side effects to conclude | Do not auto-re-execute; transition to result check |

These state names **are not standard HTTP enums**. An implementation may name them differently. What matters is that the server must not “guess failure” when it does not know whether an external transaction succeeded.

### 8.4. Leases, Crashes, and Stuck Records

A request may write `IN_PROGRESS` and then its instance crashes. If all retries are permanently blocked, the system loses recoverability. Yet if any worker immediately re-runs upon lease expiry, duplicates can occur if the old worker is still alive or already called an external system.

You need a **reconciliation/recovery** process: determine whether the original transaction had an effect, use appropriate fencing tokens/locks/versions on contention, ensure expired workers cannot commit late results, and continue only after reliably recovering state.

## 9. Deduplication Is More Than Just Same Key: Business Uniqueness

### 9.1. Avoiding Wrong Unique Constraints

One order `ORD-5831` might legitimately be split into **multiple shipments**. Thus:

```text
UNIQUE(orderId)  // May be wrong in business logic if an order can split into multiple parcels.
```

A more suitable business key could be a **`clientRequestId` unique within the tenant** or a fulfillment command ID with a defined lifecycle:

```json
{
  "clientRequestId": "FULFILL-ORD-5831-PARCEL-1",
  "orderId": "ORD-5831",
  "carrierId": "CAR-17",
  "packages": [{"weightGrams": 1200}]
}
```

If `clientRequestId` is a **permanent identifier for one shipment-creation intent**, the server can place a unique constraint on `tenantId + clientRequestId` and support lookups. However, **do not assume** every client-side ID is stable; explicitly define its uniqueness semantics.

### 9.2. Key Scope and Lifetime

Suppose key `create-shipment-ORD-5831-01` is retained for 24 hours. After 48 hours, retrying with the same header may be treated as a new request if the record was purged. You must:

- Publish TTL and deduplication guarantee limits.
- Advise clients **not to retry indefinitely** after expiration.
- Maintain a **reconcilable business identifier** or durable uniqueness rule if longer duplicate prevention is required.
- Handle key expiration carefully when a related transaction is **still running**.

**An expired key does not mean the shipment was deleted.** The lifecycle of an idempotency record and that of a business resource are two different things.

### 9.3. Never Share One Key Across Different Intents

If a user intentionally creates two independent shipments for the same order, each action must have its own key. If a user edits the package weight after a timeout, that may be a **new intent** or a request to modify an already-created shipment; **reconcile the old result first**.

**Generating a new key to escape an in-progress error is not a safe retry strategy.**

## 10. Client Workflow When Outcomes Are Ambiguous

### 10.1. Application State Model

```mermaid
flowchart TD
    A["Create intent X and persist idempotency key"] --> B["Send initial POST"]
    B --> C{"Clear response received?"}
    C -->|"201/200 completed"| D["Record shipmentId and finish"]
    C -->|"202 Accepted"| E["Track operation/status per contract"]
    C -->|"Definite non-processing or validation error"| F["Fix data/close intent per contract"]
    C -->|"Timeout, disconnect, or ambiguous error"| G["Outcome state unknown"]
    G --> H{"Reconciliation API by key/clientRequestId?"}
    H -->|Yes| I["Query result / status"]
    H -->|No| J["Bounded retry, same key, if server guarantees dedup"]
    I --> K{"Effect observed?"}
    K -->|Yes| D
    K -->|"Not done/uncertain"| L["Wait/backoff within deadline"]
    L --> I
    J --> M{"Retry result?"}
    M -->|Result replayed| D
    M -->|"In progress"| L
    M -->|"Still ambiguous"| N["Stop when budget exhausted, move to reconciliation"]
```

This diagram is conceptually directional. **If a service neither supports idempotency nor provides a lookup mechanism**, retrying `POST` after a timeout is risky; the application should move the request to a **“needs verification”** state with reconciliation/manual review instead of silently creating a new request.

### 10.2. Recommended Operational Steps

1. When a user decides to create a shipment, generate **one key for the intent**, and persist it alongside the request data and `PENDING` status before sending.
2. Send the request to the contracted endpoint; use reasonable timeouts and distinguish transport, HTTP, and business errors.
3. On receiving a confirmed `201`/`200`, save `shipmentId` and transition local state to `CONFIRMED`.
4. On receiving `202`, poll/await the result via the operation API; **`202` only means accepted, not guaranteed shipment creation**.
5. If the response is lost or ambiguous, **keep state `UNKNOWN`**, preserving the same key and payload. Prefer reconciliation if the server provides a lookup endpoint.
6. Retry only when the API **publishes deduplication guarantees** or there is certainty the request was never sent; keep the same key, bound attempts and duration, and use backoff + jitter.
7. When deadline or TTL is exceeded, escalate to **reconciliation/manual review**, never generating a new key to retry blindly.

### 10.3. Clients Must Persist Keys Durably

If a key lives only in a browser tab's memory, refreshing the page or restarting a worker loses the key. The client might generate a new key and resend “create shipment” even though the first attempt succeeded.

For high-cost operations, persist the **intent, idempotency key, request fingerprint, and outcome state** in appropriate storage with access controls and retention limits. Avoid storing bearer tokens/secrets alongside the record unless strictly necessary.

### 10.4. Safe Retry Pseudocode

```text
operation = loadOrCreatePendingOperation(
    businessIntent = "create shipment for ORD-5831 parcel 1"
)
key = operation.idempotencyKey

for attempt from 1 to MAX_ATTEMPTS:
    response = sendPost(
        path = "/v1/shipments",
        body = operation.originalBody,
        idempotencyKey = key,
        timeout = REQUEST_TIMEOUT
    )

    if response confirms shipment created or replays success:
        saveConfirmedShipment(response.shipmentId)
        stop

    if response says operation accepted or in progress:
        waitAccordingToContractAndDeadline()
        continue with status check or retry same key

    if response is definitive validation/authorization failure:
        saveDefinitiveFailure(response.code)
        stop

    if response missing or ambiguous:
        if lookupByClientRequestId is available:
            reconcileExistingOperation()
        if safeRetryNotGuaranteed or deadlineExceeded:
            markNeedsReconciliation()
            stop
        waitWithBoundedBackoffAndJitter()

markNeedsReconciliationIfStillUnknown()
```

This is **pseudocode**, not production copy-paste code. Real implementations must manage cancellation, async states, multiple workers contending for one intent, and contract-specific definitions of “definitive” errors. **Do not treat every `400`, `409`, or `5xx` identically.**

## 11. Using HTTP Status Codes Properly During Retries and Reconciliation

| Response / situation | Implication for next attempt |
| --- | --- |
| `201 Created` | Resource created; save ID, do not create anew for same intent |
| `200 OK` on replay | May be an existing outcome per contract |
| `202 Accepted` | Request accepted for processing; must track progress, do not infer completion |
| `400 Bad Request` / `422 Unprocessable Content` | Usually requires data fix; treat as “not processed” only per explicit guarantee |
| `401 Unauthorized` | Refresh/fix credentials; if an earlier send had an ambiguous result, still keep the intent/key |
| `403 Forbidden` | Do not blindly retry unchanged hoping for access; review policy |
| `409 Conflict` | May mean key in progress, wrong payload for key, or business conflict; must read `code` |
| `412 Precondition Failed` | `If-Match`/version condition mismatched; inspect state before changing |
| `429 Too Many Requests` | Slow down, respect `Retry-After`; keep same key when retrying same intent |
| `502` / `503` / `504` | Do not conclude unexecuted; use key and reconciliation |
| Timeout or disconnect | **UNKNOWN** until confirmed evidence arrives |

### 11.1. `Retry-After` Guides Timing, Not Safety

`Retry-After` may contain **delay seconds** or an **HTTP-date** per HTTP. Upon receiving:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
```

the client may wait at least five seconds, yet **must not assume** the earlier `POST` had no effect. Retry safety comes from **operation semantics, idempotency contracts, and reconciled state**, not from this header alone.

### 11.2. Backoff and Retry Budgets Prevent Turning Incidents into Overloads

Example client-side policy:

```text
maxAttempts = 4
totalDeadline = 30 seconds
delays = jitteredExponentialBackoff(base=0.5s, cap=8s)
honor Retry-After when valid and within deadline
retries use original body + original idempotency key
on exhaustion -> NEEDS_RECONCILIATION, not NEW_OPERATION
```

This formula does not fit every API. A 15-minute job needs different deadlines and status polling; high-value payments may need stricter reconciliation rather than automatic retries.

## 12. When the Server Processes Asynchronously, Separate “Accepted” from “Completed”

An API may return:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/OP-731

{
  "operationId": "OP-731",
  "status": "PENDING"
}
```

The server might need to enqueue a job, call a third-party carrier, and generate a label before knowing whether shipment creation succeeded. `202` **does not promise** eventual success, and the Location in this example is an **API-defined tracking URI**, not a mandatory requirement of every `202` response.

A status endpoint:

```http
GET /v1/operations/OP-731 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

```json
{
  "operationId": "OP-731",
  "status": "SUCCEEDED",
  "result": {
    "shipmentId": "SHP-9027"
  }
}
```

The contract should publish states like `PENDING`/`RUNNING`/`SUCCEEDED`/`FAILED`, operation access permissions, and how transient errors differ from final failures. **A second request with the same key must reference the same operation**, never spawning a second job while the first is still running.

### 12.1. “Not Found Yet” Does Not Mean “Does Not Exist”

Suppose a shipment lookup API by `clientRequestId` uses a slowly updated search index. Immediately after a successful POST, a query might return an empty collection because the data has not been indexed yet. Clients must not treat this as definitive proof of non-creation unless the API **provides sufficiently strong consistency guarantees**.

A reconciliation endpoint should be backed by an **authoritative result source with clear semantics**, such as an operation/key status written in the same transaction as creation or another reliable result store. Relying solely on keyword search over an eventually consistent index may yield insufficient negative evidence.

## 13. One Database Transaction Does Not Solve Distributed Side Effects

### 13.1. What Happens After Writing to DB and Calling an External System?

Suppose creating a shipment involves:

1. Writing the internal shipment.
2. Calling the Carrier API to purchase a label.
3. Emitting a `shipment.created` event.
4. Sending a confirmation email.

A database transaction covers step 1, but **cannot automatically roll back a label purchased at the Carrier API**. If step 2 succeeds yet the carrier's response is lost, the system again faces an **ambiguous outcome** at the service-to-service boundary.

```mermaid
sequenceDiagram
    participant A as Shipments API
    participant D as Local Database
    participant C as Carrier API
    A->>D: Write shipment and PENDING state
    D-->>A: COMMIT
    A->>C: POST purchase label, key K-carrier
    C->>C: Create label LABEL-1
    Note over C,A: Response lost, A times out
    A->>C: Retry with same K-carrier
    C-->>A: Replay LABEL-1 result
    A->>D: Save label to shipment
```

This diagram is **only safe if the Carrier API also promises deduplication for key `K-carrier`**. If the carrier lacks such a mechanism, the Shipments API must use carrier order lookup, reconciliation, or manual workflows rather than repurchasing labels uncontrollably.

### 13.2. Transactional Outbox Helps Emit Events After Commit

One way to mitigate **database commit succeeding while the event is lost** is writing:

```text
Within the same local transaction:
  INSERT shipment SHP-9027
  INSERT idempotency_result(key -> SHP-9027)
  INSERT outbox_event(EVT-0192, shipment.created)
COMMIT

Outbox worker:
  publish EVT-0192 to broker
  mark delivered (may retry)
```

This technique avoids **losing the event-emission intent** between DB and broker, though the worker may publish the same event multiple times if it crashes after publishing and before marking delivered. Therefore consumers need an **inbox/deduplication** keyed by event ID or business-level idempotent handling.

### 13.3. Redelivered Events Are Also a Form of Retry

For example, the same `EVT-0192` is delivered twice:

```json
{
  "eventId": "EVT-0192",
  "type": "shipment.created",
  "shipmentId": "SHP-9027",
  "occurredAt": "2026-11-27T10:00:00Z"
}
```

If each event causes the system to send an email or deduct a quota again, duplicate processing causes side effects. Workers should identify **event ID and business meaning** plus deduplication scope, and persist processed status and side effects **consistently within feasible boundaries**.

Never reuse one client idempotency key mechanically across all downstream steps: each operation may need its own namespace (`create-shipment`, `purchase-label`, `send-notification`) to avoid confusing distinct intents.

### 13.4. Do Not Promise System-Wide “Exactly Once” with Just One Header

Distributed systems experience packet loss, timeouts, crashes, and multiple components owning different state. Some platforms provide **exactly-once guarantees within defined bounds**, but an `Idempotency-Key` header or one DB transaction **does not automatically ensure a single side effect across all external services**.

What an API should publish is a **scoped guarantee**, e.g.: “Within 24 hours of accepting a key, the same principal/operation/key and payload will create at most one internal shipment; label purchasing is deduplicated/reconciled under a separate policy.” Avoid unverifiable claims like “duplicates never happen under any circumstances.”

## 14. Consistency, Authorization, and Sensitive Data in Reconciliation

### 14.1. Results Returned by Key Still Require Authorization

If clients A and B accidentally send the same key string, the system **must not replay A's shipment to B**. Key scope must include tenant/principal/client and endpoint/operation per contract, while **verifying current permissions** before returning body, Location, or operation status.

Even a client that previously had permission and had it revoked must not read data merely by knowing the key. Idempotency records storing IDs or old responses may contain sensitive data; replay policies must never create a bypass around object-level authorization.

### 14.2. Business State Must Also Be Verified on Retry

An idempotency key prevents creating extra shipments, yet does not by itself resolve:

- An order canceled between calls.
- A carrier assignment changed.
- User losing permissions or session expiring.
- A shipment delivered/deleted after creation.

If an API replays the **response captured at creation time**, fields like `status: CREATED` may **no longer reflect current state**. The contract must clarify whether replay returns the **initial outcome** or **latest representation**; clients should call `GET /shipments/{id}` for live state if needed.

### 14.3. Keys, Fingerprints, and Logs

- Do not write access tokens or API keys to logs.
- Avoid logging full bodies containing addresses/phone numbers just to match retries.
- Fingerprints and minimal metadata may be stored, but must be designed to avoid leaking sensitive content or causing collisions/scope confusion per policy.
- Restrict length, characters, and the number of keys a principal can create to prevent abusing the idempotency store for overload.
- Do not treat keys as bearer credentials; a key alone is insufficient to access someone else's result.

## 15. Operations and Observability for Ambiguous Outcomes

To support investigations, distinguish **client-observed errors** from **actual transaction state**:

| Metric / log | Purpose |
| --- | --- |
| Count of requests with idempotency key | Detect clients not following the contract |
| Initial / replay / in-progress rates | Assess retry volume and retry-induced load |
| Key reuse rate with different payload | Detect key-generation bugs or misuse |
| Count of operations in `UNKNOWN`/`RECONCILING` | Gauge scale of ambiguous outcomes |
| Latency to persist result after commit | Spot windows causing ambiguous outcomes |
| Shipments duplicating `clientRequestId` | Verify business uniqueness guarantees |
| Outbox retried jobs and deduped events | Monitor async pipeline reliability |
| Manual reconciliation requests | Measure cost of ambiguity and prioritize API improvements |
| `429`/`503` and retry rate | Detect retry storms / resource exhaustion |

Request ID, trace ID, `clientRequestId`, and shipment ID aid reconciliation, each serving a **different role**:

- **Request ID:** one specific HTTP attempt; each retry may have a new request ID.
- **Idempotency key:** same intent across HTTP attempts.
- **Operation ID:** a potentially long-running processing task.
- **Resource ID:** the created shipment.

Do not use a request ID as an idempotency key if a new request ID is generated per retry. Do not create dashboard metric labels from raw arbitrary keys/IDs that explode cardinality; sanitize, bound, and control log access.

## 16. Testing Matrix for Duplication Risk and Recovery

To test properly, you need an environment capable of **simulating lost responses after commit**, parallel requests, worker crashes, event redeliveries, and downstream timeouts. Testing two sequential happy-path POSTs is not enough.

| Code | Scenario | What must be proven |
| --- | --- | --- |
| R01 | Send one POST with valid key | Creates exactly one shipment, returns ID |
| R02 | Same key + same payload after `201` | Returns same shipment/operation per contract, creates no extra |
| R03 | Response lost **after DB commit**, retry same key | Only one shipment exists; client recovers the ID |
| R04 | Timeout **before server accepts** | Processed once on retry; intent not dropped |
| R05 | Server processing, client times out and retries same key | No two workers both create side effects |
| R06 | Two concurrent POSTs with same key hitting two instances | Atomic/unique control; only one effect |
| R07 | Same key but different `carrierId` | Reports mismatch; creates no new shipment |
| R08 | Same key, different JSON field order, same semantics | Behaves per published fingerprint/canonicalization |
| R09 | Two different keys, two legitimate intents | Does not falsely block two shipments if business allows |
| R10 | Same key across two different tenants | No data mixing or returning other tenant's result |
| R11 | Valid key, caller lost read permission | Does not replay sensitive data beyond current permissions |
| R12 | Missing `Idempotency-Key` on required endpoint | Clear error; creates no non-compliant shipment |
| R13 | Key TTL expired and late retry arrives | Client understands guarantee limits; business reconciliation works |
| R14 | `IN_PROGRESS` record stuck after crash | Controlled recovery, no duplicates |
| R15 | Crash between writing shipment and saving key | Atomicity/rollback or recovery prevents duplicates |
| R16 | Server returns `202` then response lost | Client retrieves same operation, no second job |
| R17 | Slow search index lookup after commit | Does not infer “not found” as permission to create anew |
| R18 | Carrier API purchased label then timed out | Does not buy a second label on parent-service retry |
| R19 | Outbox published then worker crashes before marking | Event may redeliver; consumer deduplicates per contract |
| R20 | Retry storm when API temporarily overloaded | Backoff/jitter, retry budgets, and rate limits dampen load |
| R21 | Same key with validation-error data | Clear error retention/retry behavior per contract; no side effects |
| R22 | Key reused on a different operation | Namespace/scope prevents wrong collisions |
| R23 | Client reloads after timeout | Recovers **old key**, does not invent a new intent |
| R24 | Two client workers process one pending record concurrently | Client or server state sync prevents double side effects |

### 16.1. Gherkin Scenarios: Lost Response After Commit

```gherkin
Feature: Create shipment without duplicates when HTTP outcome is ambiguous

  Scenario: Server creates successfully but response is lost
    Given client creates intent X with idempotency key K
    And shipment creation body for ORD-5831 is durably persisted
    When client sends POST /v1/shipments with key K
    And server commits shipment SHP-9027
    And 201 response from server does not reach client
    And client retries same body and same key K
    Then server does not create a second shipment
    And client receives outcome bound to SHP-9027
    And only one shipment is counted for intent X

  Scenario: Two requests with the same key arrive concurrently
    Given requests A and B share principal, endpoint, key K, and body
    When A and B reach two API instances simultaneously
    Then no two independent shipment-creation transactions occur
    And responses to A and B follow completed or in-progress policy

  Scenario: Key is reused for a different body
    Given key K is bound to shipment request for CAR-17
    When client resends key K switching to CAR-18
    Then API returns code IDEMPOTENCY_KEY_REUSE_DIFFERENT_REQUEST
    And does not automatically create a new shipment
```

### 16.2. Verifying State, Not Just HTTP Status

In every test, count:

1. How many shipments were actually created?
2. How many carrier labels were purchased?
3. How many business events were successfully processed?
4. Was any action executed under the wrong tenant/permissions?
5. Did the client recover the exact ID of the original intent?
6. Are there lingering `UNKNOWN` records, infinite jobs, or stuck keys?

A test returning `201` on retry while silently creating two shipments still **fails**. Conversely, a retry response with a different status code from the first **is not necessarily wrong** if clearly specified in the contract and only one effect occurred.

## 17. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| “Timeout means the server never received the request.” | Server may have committed and the response was lost |
| “`504` means upstream rolled back.” | Gateway timeout does not assert rollback |
| “All `5xx` are safe for POST retries.” | Side effects may exist; requires contract/idempotency/reconciliation |
| “Duplicate-body POSTs should always be rejected.” | Two independent intents may share identical bodies |
| “On retry, just generate a new key to avoid 409.” | A new key can create an additional effect |
| “Having a key eliminates the need for unique constraints/transactions.” | Two concurrent requests can still duplicate if poorly implemented |
| “A unique constraint on the key alone is enough.” | If side effects are written before the constraint, duplicates still occur |
| “Idempotency key is an authorization token.” | Keys prove neither identity nor resource permissions |
| “`202` means the shipment is created.” | Only accepted for processing; final outcome unknown |
| “Empty collection GET proves POST never ran.” | Search/index may lag without negative guarantees |
| “Deleting a key after TTL deletes the shipment.” | Keys are deduplication metadata, separate from resource lifecycle |
| “A DB transaction makes every email/label/event exactly-once.” | External systems need their own deduplication/reconciliation |
| “`Retry-After` makes resending safe.” | The header guides wait duration, not side-effect safety |
| “Resources use UUIDs so they cannot be duplicated.” | Two different UUIDs can still represent one single intent |
| “`If-Match` replaces idempotency keys.” | `If-Match` controls versions/conditions; idempotency handles intent retries |

## 18. Case Study Exercise: Payments and Reservations

A customer clicks “Pay” for order `ORD-5831`. The application sends:

```http
POST /v1/payments HTTP/1.1
Host: payments.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: pay-ORD-5831-attempt-01

{
  "orderId": "ORD-5831",
  "amountMinor": 150000,
  "currency": "VND"
}
```

The gateway returns `504 Gateway Timeout`. The payment server may have already sent the charge command to the payment service provider without returning the result to the client. The user clicks again, the SDK retries automatically, and a reconciliation job also runs.

**Questions:**

1. From `504`, can the client conclude no money was charged? Why?
2. Should the client use the same `Idempotency-Key` or generate a new key when retrying **the same payment intent**?
3. What must the server store for `(principal, operation, key)` to prevent double charging? Where is concurrency control required?
4. If a new request uses the same key with `amountMinor = 200000`, how should the server handle it?
5. If the payment provider lacks idempotency support, can the intermediary server claim “exactly once” across every timeout?
6. Is `GET /v1/payments?orderId=ORD-5831` returning an empty array due to index lag enough to create a new payment?
7. If the key's TTL expired yet the charge might have happened last week, how do you reduce double-charge risk?
8. Two clerks click Pay simultaneously on two machines; what protections are needed at the API and business-data layers?
9. If the user's token loses access to the order after payment, should payment details be replayed merely because they know the key?
10. In a booking system, do “temporarily hold a seat” and “charge to buy the seat” need separate idempotency namespaces?

**Hints:** `504` does not prove business failure; retry with the same key and payload per contract, mapping one intent to one operation/result; the server uses atomic uniqueness, downstream lookup, and durable business identifiers; never treat eventually consistent search results as proof of non-existence; keys require authorization checks; distinct operations need separate scopes/keys.

## 19. Checklist Before Publishing an Operation with Side Effects

1. **State side effects:** which resources, charges, labels, emails, or events can the operation create?
2. **Define business intent:** how does a new request differ from a retry?
3. **Choose suitable HTTP semantics:** GET safe, PUT idempotent where appropriate, create-POST needs deduplication if retried.
4. **Publish Idempotency-Key details:** header, mandatory vs. optional, scope, format, TTL, payload matching, and replay policy.
5. **Protect concurrency:** unique constraints/locking/transactions, never separate `SELECT` then `INSERT`.
6. **Maintain reliable status records:** pending/in-progress/succeeded/unknown, bound to the right resource/operation.
7. **Provide reconciliation paths:** operation status or lookup by business intent; be explicit about data consistency.
8. **Don't shift failure onto consumers:** avoid forcing clients to guess whether a timed-out operation committed.
9. **Enforce permissions:** keys do not cross tenants/principals, and replays must not leak data after permission revocation.
10. **Stay safe under retries:** bound attempts/deadlines, backoff + jitter, honor `Retry-After` without treating it as an idempotency guarantee.
11. **Account for downstreams:** payment/carrier APIs, queues, outbox, webhooks, and consumer dedup need dedicated policies.
12. **Distinguish HTTP errors:** `201`/`202`/`409`/`429`/`503`/`504` do not inherently reflect every internal state condition.
13. **Manage TTL and recovery:** expired keys, stuck records, and crashes need reconciliation, not infinite retries.
14. **Run fault-injection tests:** lost response after commit, concurrent requests, crashes before/after commit, redelivered events, and delayed indexes.
15. **Measure real side effects:** count shipments, labels, transactions, and processed events — not only HTTP requests.
16. **Evaluate contract changes:** tightening TTL, changing error codes, or altering fingerprint/replay logic can impact clients' retry logic.

## 20. Summary

Duplication risk arises when **a client does not know whether a prior operation occurred yet still resends a command with side effects**. Timeouts, disconnects, `502`/`503`/`504`, or application errors are not reliable proof that the server wrote nothing. For operations like `POST` creating shipments or payments, blind retries can spawn duplicate resources, double-charge customers, or emit duplicate events.

A trustworthy API contract must help callers preserve **the same intent** across attempts, use **idempotency keys or durable business identifiers**, enforce server-side concurrency control and transactions, provide **result lookup/reconciliation** paths, and extend deduplication to downstream systems. Only when **guarantee boundaries, key lifetimes, HTTP errors, and retry limits** are explicit can two systems recover from network failures without turning one valid request into unintended duplicate side effects.
