# Storing Outcomes, Retention Periods, and Handling Same Key with Different Content

## 1. Why Accepting an Idempotency-Key Alone Is Not Enough

A retail application sends a payment request for 250,000 VND. The bank or Payment Service creates the transaction and deducts the funds, but the response is lost to a gateway timeout. The client does not know whether the operation finished.

If the client creates a new request and the Payment Service executes it again as an independent transaction, the customer could be charged twice. Even if the client keeps the **same idempotency key**, if the server neither stores outcomes nor verifies request contents, that key will not reliably prevent duplicate effects.

Example initial request:

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: checkout-order-771-v1
Content-Type: application/json
Accept: application/json

{
  "orderId": "ord_771",
  "amountMinor": 250000,
  "currency": "VND"
}
```

Upon receiving a request, the system must answer three critical questions:

1. **For which intent was this key already used?** Scope includes tenant, client, operation, and relevant data.
2. **Is that intent in progress, succeeded, or in another final state?** Does the server hold state and outcomes to recover?
3. **What if the key is the same yet the content changed?** Should it reject the conflict or execute as a new transaction?

The lesson **“Storing Outcomes, Retention Periods, and Handling Same Key with Different Content”** belongs to the **Idempotency, Concurrency, and Consistency** chapter of the `INTEGRATION_API_FUNDAMENTALS` module. The module approaches API design as a communication contract between systems, spanning request–response, HTTP, data exchange, and error codes through security, reliability, performance, versioning, and compatibility. For idempotency, details like **key scoping, request matching, outcome storage, TTL, races, and uncertain states** are an integral part of the integration contract.

**Learning outcomes:** Learners will be able to design idempotency record schemas, define request fingerprints, select expiration points, return responses on retry, handle multiple concurrent requests sharing a key, and protect business operations from duplicate execution within promised bounds.

## 2. Distinguishing Idempotency, Retries, and Exactly-Once

**Idempotent** means executing the same operation multiple times has the **same intended effect** as executing it once within a defined scope. It does not necessarily mean every response, log, timestamp, and network packet is identical.

**Retry** is the client behavior of re-sending a request after connection errors, timeouts, retryable responses, or uncertain outcomes.

**Exactly-once** is often a misleading phrase. A distributed system may receive a message multiple times, log multiple times, or reconnect; what must be guaranteed is that **one business intent does not create duplicate effects outside defined rules**. Merely sending an `Idempotency-Key` header does not turn the entire network, database, and partner services into an “exactly-once” platform.

| Concept | Meaning | What must not be inferred |
|---|---|---|
| HTTP method idempotency | `PUT`, `DELETE` are defined idempotent under HTTP semantics | Does not mean responses always match; does not guarantee unintended side effects vanish |
| Idempotency for POST | Server provides a contract preventing duplicate processing of one intent | Not automatic for all POSTs; requires storing and verifying state |
| Safe retry | Client may try again under contractually permitted conditions | Does not mean the prior request definitely failed |
| Idempotency key | An identifier for an intent within a defined **scope** | Not an access token, resource ID, or globally unique key |
| Request fingerprint | A digest of semantically meaningful data portions | Not authorization proof or a user signature |
| Retention/TTL | Duration the server retains the ability to recognize retries | Does not mean the transaction stays valid or duplicate-protected forever |
| Business uniqueness | Constraints like one payment per order or external transaction ID | Cannot be wholly replaced by short-lived idempotency result caches |

**Key distinction:** If two requests use different idempotency keys yet share one `orderId`, they could be two distinct intents **or** a business-level duplicate. Preventing double charges for the same order requires both **per-request idempotency** and appropriate **business constraints**.

## 3. Determining Which Intent a Key Represents

A key like `checkout-order-771-v1` only carries meaning when the server defines **the scope within which it is compared**.

For example, a multi-tenant system might choose:

```text
Idempotency scope =
    authenticated tenantId
  + authenticated client/application identity
  + operation = POST /v1/payments
  + client-provided idempotencyKey
```

This is a contract choice, not a mandatory HTTP formula. A system may use a broader or narrower namespace as long as it is clear and avoids collisions or privilege escalation.

### 3.1. Why Are Namespaces Necessary?

Suppose both tenant A and tenant B send `Idempotency-Key: import-batch-001`. If the server stores only one record keyed by the string, B's request could receive A's result — a **severe data isolation bug**.

Lookups must use tenant and client identities from **verified sources**, never trusting a self-declared `tenantId` from the client as secure partitioning. When a key is used across different endpoints, the policy must state whether they are independent or share one namespace.

### 3.2. Never Confuse Keys with Access Permissions

Knowing or guessing an idempotency key **grants no permission** to view a transaction's outcome. The server must authenticate and authorize the current request, even when returning a stored response. Never return another tenant's invoice, transaction ID, or customer details merely because the key matched.

### 3.3. Keys Should Be Generated Before the First Send

The client must create a stable key **before the first request can possibly be sent**, and persist it alongside the intent. If the client generates a new key after a timeout, the server may treat it as a new intent and execute again.

```text
Correct:
  Checkout intent #771 → key K
  Initial POST (K)
  timeout
  Retry POST (still K, same meaningful content)

Risky:
  Checkout intent #771 → key K1
  Initial POST (K1)
  timeout
  Retry POST (key K2)
  → May create a second payment
```

An **Idempotency-Key is not an Order ID**: a client may keep the same `orderId` while creating separate intents, such as an additional payment or a partial refund, if business rules allow.

## 4. Four Core Scenarios to Distinguish

Suppose the endpoint is `POST /v1/payments` and the key is normalized within a valid scope.

| Scenario | Record state | Content | Desired target behavior |
|---|---|---|---|
| **New key** | Does not exist | Valid request | Claim processing rights, record state, execute business logic once |
| **Retry same key, same content, completed** | `COMPLETED` | Fingerprint matches | Return committed result, do not re-execute business logic |
| **Retry same key, same content, in progress** | `IN_PROGRESS` | Fingerprint matches | Do not run a second time in parallel; return waiting status / recoverable conflict error per contract |
| **Same key, different content** | Record still active | Fingerprint mismatches | **Reject**; neither treat as editing old request nor create new transaction |

There is also the **expired record** scenario. Then the system may no longer remember the key, and a new request could be processed as initial. TTL policies and business constraints decide what happens; this crucial detail must not be omitted.

## 5. Structure of an Idempotency Record to Store

A conceptual data model:

```json
{
  "scope": {
    "tenantId": "tenant_9",
    "clientId": "checkout-app",
    "operation": "POST /v1/payments"
  },
  "key": "checkout-order-771-v1",
  "requestFingerprint": "sha256:...",
  "state": "COMPLETED",
  "resourceRef": "/v1/payments/pay_901",
  "result": {
    "statusCode": 201,
    "headers": {
      "Location": "/v1/payments/pay_901",
      "Content-Type": "application/json"
    },
    "body": {
      "id": "pay_901",
      "orderId": "ord_771",
      "status": "SUCCEEDED"
    }
  },
  "createdAt": "2026-11-27T08:00:00Z",
  "completedAt": "2026-11-27T08:00:02Z",
  "expiresAt": "2026-11-28T08:00:02Z"
}
```

These fields are an **internal API example**, not a standard RFC 9110 schema. An implementation might store only `resourceRef` and reconstruction metadata instead of the entire JSON body; either choice must uphold retry commitments.

### Fields Worth Considering

| Group | Examples | Role |
|---|---|---|
| **Namespace/key** | `tenantId`, `clientId`, `operation`, `key` | Prevents collisions across customers, apps, and endpoints |
| **Request matching** | `requestFingerprint`, canonicalization algorithm version | Detects same key with meaningfully different content |
| **State** | `IN_PROGRESS`, `COMPLETED`, `FAILED_FINAL` | Distinguishes in-flight work from final outcomes |
| **Effect identifier** | `resourceRef`, `businessOperationId` | Links outcome to actual resources/side effects |
| **Response** | Status, preserved headers, body or reference | Returns contractual result without re-executing |
| **Timestamps** | Created, updated, completed, expires | Recovery, TTL, auditing |
| **Coordination** | Lease owner/fencing token, attempt/version | Stops stale workers from overwriting after ownership changes |
| **Observability** | Initial trace ID, replay count, error class | Diagnostics without logging secrets or sensitive payloads |

**Do not store full access tokens or entire request bodies unnecessarily.** Typically store only the fingerprint and minimum required metadata, encrypting/protecting outcome data if it contains payment or personal details.

## 6. Fingerprint: What Counts as “The Same Request”?

**Idempotency keys identify intents**; **request fingerprints** confirm that a retry repeats **that exact intent**. If a request keeps the old key while increasing the amount from 250,000 to 350,000, the server must never silently return the old result as if the new amount were processed.

First request:

```json
{
  "orderId": "ord_771",
  "amountMinor": 250000,
  "currency": "VND"
}
```

Second request using the **same key** yet different values:

```json
{
  "orderId": "ord_771",
  "amountMinor": 350000,
  "currency": "VND"
}
```

This is a **different business meaning**. The proper outcome is typically a **key reused with different request** error per policy, neither charging more nor altering the old transaction.

### 6.1. Selecting Meaningful Fields for the Fingerprint

A policy might compute the fingerprint from:

```text
versionFingerprint = "v1"

canonicalInput = canonicalSerialize({
  operation: "payments.create",
  orderId: "ord_771",
  amountMinor: 250000,
  currency: "VND",
  paymentMethodId: "pm_16"
})

requestFingerprint = SHA256(versionFingerprint + canonicalInput)
```

This pseudocode illustrates the concept. In practice, **precisely define byte concatenation**, lengths, delimiters/encoding, or use a normalized structured representation before hashing to avoid ambiguous encodings. Never treat ad-hoc string concatenation as canonical serialization.

### 6.2. Fields Commonly Included

- Semantically meaningful method + operation/route.
- Fields impacting write decisions: `orderId`, amount, currency, payment method, recipient, destination.
- API version or schema version if request semantics change.
- Significant parameters from path/query/headers absent from the body.
- Authenticated context like tenant/client — may reside in namespace rather than fingerprint, yet must enforce equivalent isolation.

**Never include the full `Authorization` bearer token in the fingerprint**: tokens change upon refresh while the intent stays identical. Likewise, trace IDs, technical request timestamps, User-Agent headers, or network correlation IDs are usually not transaction parameters.

### 6.3. Fingerprints Do Not Replace Authorization

A request with a matching fingerprint whose caller **no longer has permission to access the outcome** may still have to be rejected. Replay must never become a backdoor to read data the current caller is unauthorized to see under policy.

## 7. Matching Raw Bytes vs. Semantic JSON?

These two JSON bodies hold the same data under standard JSON object interpretation:

```json
{"orderId":"ord_771","amountMinor":250000,"currency":"VND"}
```

```json
{
  "currency": "VND",
  "amountMinor": 250000,
  "orderId": "ord_771"
}
```

Hashing **raw bytes** yields different fingerprints due to whitespace and key order. If the server normalizes the **JSON object** before hashing, they can be treated as the same request. **Both are valid contract options**, but must be documented and tested consistently.

### Canonicalization Pitfalls

| Case | Why clear definition is needed |
|---|---|
| Whitespace and JSON key ordering | Should not accidentally reject a retry using a different serializer if the contract claims semantic matching |
| JSON numbers `1` and `1.0` | May represent the same numeric value in some models and differ in others; do not assume equality blindly |
| Missing field vs. `null` | Often mean different things in PATCH; never normalize together when domain distinguishes them |
| Empty string vs. missing field | Can mean “clear value” vs. “no change” |
| Reordered arrays | Matters if element ordering carries meaning |
| `"VND"` vs. `"vnd"` | Never auto-lowercase if codes require exact enum/case |
| Timezones `+07:00` vs. `Z` | May denote the same instant, yet requires normalization and precision rules |
| Differing Unicode representations | If normalizing Unicode, specify algorithm and scope; avoid client–server divergence |
| Changed Content-Type or API version | Can alter body interpretation despite identical bytes |
| Multipart, binary files | Must specify rules over bytes, per-part hashes, field names, order, and meaningful metadata |

**Do not blindly pass a JSON object through `JSON.stringify` and call it cross-platform canonicalization.** When canonical JSON is needed, study specifications like RFC 8785 (JSON Canonicalization Scheme) or define a strongly typed business structure. Still distinguish **domain semantics** from pure JSON syntax normalization.

### 7.1. With PATCH and Null Values

For example, JSON Merge Patch:

```json
{"nickname":null}
```

is completely different from:

```json
{}
```

In JSON Merge Patch, `null` can signify deleting a property, whereas an absent property means leaving it untouched. Fingerprints must not strip null fields and treat both requests as identical when the endpoint follows those semantics.

### 7.2. With File Uploads

A file sent via multipart may use a different boundary on each retry while having **identical file content**. Hashing the whole HTTP body differs even though the user's intent is unchanged. You can define fingerprints from **file content hashes, meaningful part order/names, and business metadata** rather than random boundaries. Policies must still block swapping a different file under the same key.

## 8. Same Key, Different Content: Never “Pick One”

A common design mistake:

```text
if key exists:
    return saved result
```

Omitting fingerprint verification lets a client that accidentally keeps a key after changing the amount receive the old payment's response, leading it to wrongly believe the new amount was processed.

Another mistake:

```text
if key exists and payload differs:
    execute again with same key
```

This breaks the “one key equals one logical intent within retention” goal. When two concurrent requests share a key with different payloads, behavior becomes even more unpredictable.

**Policies should clearly publish:**

- Within the same namespace, an accepted key binds to an **immutable fingerprint**.
- Retries with matching fingerprints consult state/outcomes.
- Retries with differing fingerprints are rejected; never mutate an in-flight record or create another side effect.
- To perform new business logic, the client must create a **new intent with a new key**, still subject to business constraints (not automatically permitting another payment for the same order).
- Key binding duration and post-expiration behavior must be published.

### Example Error for Differing Payload

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/idempotency-key-mismatch",
  "title": "Idempotency key was reused with different request data",
  "status": 422,
  "detail": "Use the original request data for a retry, or create a new intent with a new key.",
  "code": "IDEMPOTENCY_KEY_MISMATCH"
}
```

`422` is an **illustrative contract choice**; another API might pick `409 Conflict` with a clear error code. HTTP does not mandate a single status code for every idempotency key mismatch. Never return the full prior payload or sensitive PII in the error body to explain the discrepancy.

## 9. Record States: In Progress, Completed, Terminal Failure

A useful state machine:

```mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> IN_PROGRESS: Atomic reserve(key, fingerprint)
    IN_PROGRESS --> COMPLETED: Business commit + record result
    IN_PROGRESS --> FAILED_FINAL: Non-retryable rejection per policy
    IN_PROGRESS --> UNKNOWN: Worker lost signal / lease expired
    UNKNOWN --> IN_PROGRESS: Recovery/resume after reconcile
    UNKNOWN --> COMPLETED: Found already committed
    UNKNOWN --> FAILED_FINAL: Verified not executed, end per policy
    COMPLETED --> EXPIRED: Retention elapsed per policy
    FAILED_FINAL --> EXPIRED: Retention elapsed per policy
    EXPIRED --> [*]: Safe record cleanup
```

These are **illustrative application states**, not HTTP extensions. In real systems, `UNKNOWN` should not be resolved by timeout alone: workers/recovery must reconcile databases and downstreams before reprocessing.

### Meaning of Each State

| State | Provable condition | Retry behavior with same key/fingerprint |
|---|---|---|
| `ABSENT` | No record in retention window | May claim processing rights |
| `IN_PROGRESS` | A worker/operation holds ownership | Do not run in parallel; let client track/backoff |
| `COMPLETED` | Business outcome committed and linked | Return committed response, do not re-execute |
| `FAILED_FINAL` | Final outcome with policy not to re-execute | Return stored error/final outcome per contract |
| `UNKNOWN` | Uncertain whether side effects occurred | Reconcile before retrying business work |
| `EXPIRED` | No longer committed to recognize/replay from old record | May treat as new request if business constraints permit |

**Do not treat every `500 Internal Server Error` as `FAILED_FINAL`.** A server error might happen after side effects committed; clear policies on storing/replaying errors and reconciliation mechanisms are essential.

## 10. Outcome Stores Must Outlive a Single Process

Storing `idempotencyKey → response` in one instance's memory may work in a demo, but fails when:

- A load balancer routes a retry to another instance.
- The process restarts.
- A node disconnects before sending the response.
- Two concurrent requests hit two different workers.

A shared, durable, or suitably consistent store matching the guarantee level is required. Options include transactional databases, key-value stores supporting conditional writes, or a dedicated idempotency service. Select technology based on **atomicity, consistency, TTL, partitioning, permissions, and recoverability**, not lookup speed alone.

### 10.1. Unique Constraints at the Right Scope

An illustrative SQL schema:

```sql
CREATE TABLE idempotency_records (
    tenant_id          VARCHAR(80) NOT NULL,
    client_id          VARCHAR(100) NOT NULL,
    operation          VARCHAR(120) NOT NULL,
    idempotency_key    VARCHAR(200) NOT NULL,
    fingerprint        CHAR(64) NOT NULL,
    fingerprint_version SMALLINT NOT NULL,
    state              VARCHAR(30) NOT NULL,
    resource_id        VARCHAR(100),
    response_status    INTEGER,
    response_body      TEXT,
    created_at         TIMESTAMP NOT NULL,
    updated_at         TIMESTAMP NOT NULL,
    completed_at       TIMESTAMP,
    expires_at         TIMESTAMP,
    PRIMARY KEY (tenant_id, client_id, operation, idempotency_key)
);
```

This is a **hypothetical explanatory schema**; data types, encryption, indexing, PII protection, timezones, and response storage must be adapted to the target database. For example, `TIMESTAMP` does not imply timezone awareness; real systems should choose consistent absolute-instant types.

### 10.2. Reserving Must Not Be Unprotected “SELECT Then INSERT”

Two workers can both see no key and both invoke the payment service:

```text
Worker A: SELECT key → ABSENT
Worker B: SELECT key → ABSENT
Worker A: charge payment
Worker B: charge payment
Worker A: INSERT record
Worker B: INSERT fails with duplicate error
```

A trailing unique constraint **cannot undo a side effect that already ran twice**. You must **reserve the key atomically before executing**, via insert-if-absent/unique key/transactions and properly managed execution ownership.

## 11. Conceptual Reserve–Compare–Replay Algorithm

```text
handle(request):
    principal = authenticate_and_authorize(request)
    scope = derive_namespace(principal, operation)
    fingerprint = calculate_validated_semantic_fingerprint(request)
    key = validate_idempotency_key(request)

    record = atomic_reserve_or_get(scope, key, fingerprint)

    if record.fingerprint != fingerprint:
        return KEY_MISMATCH, perform no effects

    if record.state == COMPLETED:
        authorize_access_to_saved_result(principal, record)
        return replay_saved_result(record)

    if record.state == FAILED_FINAL:
        return replay_final_failure_according_to_policy(record)

    if record is being processed by another worker:
        return IN_PROGRESS_RESPONSE or tracking status

    if record needs recovery:
        reconcile_original_operation_before_any_new_effect()

    execute_business_logic_once_under_reservation()
    atomically_commit_or_reconcile_result()
    return committed_result()
```

This is **protocol pseudocode**, not ready to copy into production. You must address DB errors, lease expiration, transaction boundaries, external side-effect idempotency, outboxes, comparison conflicts, and restart resilience.

**Crucial:** Enforce authorization even on retries; never expose stale outcomes if user/client permissions were revoked or tenant changed. If obligated to return the exact old body yet it contains data no longer permitted, the API needs an explicit balancing policy between replay semantics and privacy.

## 12. Writing Business State and Idempotency Results: The Atomic Commit Problem

The hardest part is usually not storing the key, but **synchronizing the key record with the business effect**.

### 12.1. Dangerous Failure Window

```text
Step 1: INSERT idempotency row IN_PROGRESS
Step 2: INSERT payment into database and COMMIT
Step 3: UPDATE idempotency row COMPLETED
Step 4: HTTP 201 to client
```

If the server crashes **after step 2 yet before step 3**, the record remains `IN_PROGRESS` while the payment already exists. Another worker seeing the lease expire and **re-executing the payment** creates a duplicate, even though the key was reserved beforehand.

### 12.2. When Possible, Commit Data and Result in the Same Transaction

If payment records and idempotency records live in one transactional database, you can design:

```text
BEGIN TRANSACTION
  verify key ownership and fingerprint
  create or update payment/business entity with proper uniqueness
  save response/status/resourceRef into idempotency record
  set state = COMPLETED
  INSERT outbox event if needed
COMMIT
```

Via the transaction, **the idempotency outcome and payment commit together or roll back together** within that database boundary. Verify isolation levels, unique constraints, and concurrency to prevent races.

**Never wrap an external payment API call inside a database transaction imagining cross-system atomicity.** A database transaction cannot automatically roll back a charge already executed by a bank.

### 12.3. When Side Effects Live in External Systems

For payment gateways, email, queues, or partner APIs:

- Bind a durable **businessOperationId** to the intent.
- Send a **partner-side idempotency key** if supported, matching their scope/TTL.
- Store status and partner-issued correlations/references.
- After timeouts, **query original transaction status** or reconcile with the partner before re-calling.
- Use outbox/inbox, consumer deduplication, and at-least-once processing where appropriate.
- Never promise **end-to-end exactly-once** based solely on one local table.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Payment API
    participant D as DB + Idempotency
    participant P as External Provider
    C->>A: POST payment, key=K
    A->>D: Atomic reserve K + fingerprint F
    A->>P: Charge with provider-key mapped to intent K
    P-->>A: Charge succeeded, providerRef
    A->>D: Commit result + providerRef (reconcile if needed)
    A--xC: Response lost on network
    C->>A: Retry key K + fingerprint F
    A->>D: Read record K
    D-->>A: COMPLETED, original result
    A-->>C: Replay result, do not charge again
```

This diagram assumes state persistence matching the provider contract and a reliable ledger. If the server dies after the provider charges yet before saving `providerRef`, recovery must **reconcile via provider-key, businessOperationId, or external transaction records**; never initiate a fresh charge.

## 13. Retry While In Progress: Never Let Two Workers Execute Together

Two requests sharing key and content can arrive **concurrently**, not just sequentially.

```text
T0: Client sends POST K
T0+20ms: Gateway auto-retries POST K
T0+25ms: Two requests hit two API instances
T0+30ms: Only one instance holds execution rights
T0+35ms: Other instance must wait/check status/temporarily reject
```

Never rely on an `isProcessing` boolean in an individual instance's RAM to stop duplicates; a shared coordination mechanism is required.

### 13.1. Choosing IN_PROGRESS Behavior

Options include:

- Return `409 Conflict` with code `IDEMPOTENCY_REQUEST_IN_PROGRESS`, instructing clients to wait and retry.
- Return `202 Accepted` if the endpoint **has an operation-status contract** and provides a meaningful tracking URI.
- Wait briefly for the result and then replay; wait duration and connection usage must be bounded.
- Return status via `GET /v1/operations/{id}` or a client-intent lookup endpoint if designed with matching resources.

There is no **single universal HTTP status** for a duplicate request still `IN_PROGRESS`. The semantic requirement is **not executing a second effect for the same intent merely because a second request arrived**.

### 13.2. Leases and Fencing Tokens

A worker may hold a 30-second lease and pause for a long time; worker B takes over after lease expiry; worker A wakes up and keeps writing results. Without a **fencing token or version check**, worker A can overwrite newer state.

An illustrative mechanism:

```text
record K:
    state = IN_PROGRESS
    leaseOwner = workerB
    leaseVersion = 7

Every commit/transition must compare against current valid leaseVersion.
WorkerA carrying leaseVersion = 6 is rejected from overwriting.
```

**Fencing protects state within storage that checks versions**, and cannot halt an external bank transaction already dispatched. That is why business IDs and reconciliation remain essential for non-rollbackable side effects.

## 14. Returning Stored Outcomes: What to Save and How to Replay?

An initial successful response:

```http
HTTP/1.1 201 Created
Location: /v1/payments/pay_901
Content-Type: application/json
Cache-Control: no-store

{
  "id": "pay_901",
  "orderId": "ord_771",
  "amountMinor": 250000,
  "currency": "VND",
  "status": "SUCCEEDED"
}
```

When retried with the same key, the server can return the **same status, Location, and body** without charging again:

```http
HTTP/1.1 201 Created
Location: /v1/payments/pay_901
Content-Type: application/json
Cache-Control: no-store
Idempotency-Replayed: true

{
  "id": "pay_901",
  "orderId": "ord_771",
  "amountMinor": 250000,
  "currency": "VND",
  "status": "SUCCEEDED"
}
```

`Idempotency-Replayed` here is an **illustrative application header**, not a default HTTP requirement. `201` is replayed because it was the result of the **initial creation**; it **does not mean a new payment was just created** on retry. Contracts must clarify how clients can distinguish if needed.

### 14.1. Two Result-Storage Strategies

| Approach | What is stored | Benefits | Trade-offs |
|---|---|---|---|
| **Result snapshot** | Status, selected headers, original body | Replays exact committed response | Uses storage; may hold PII; older schemas may be returned |
| **Resource reference** | `paymentId`, operation status, version, reconstruction metadata | Compact, easy to align with business records | Rebuilt response may differ from first if resource changed |
| **Hybrid** | Minimal outcome + ref + immutable record | Balances replay fidelity and cost | Must explicitly specify which response fields are preserved |

If a contract promises to **replay the exact original response**, merely storing an ID and calling GET on the current resource can violate that promise: payment status, display fields, timestamps, or schema might have changed.

### 14.2. Which Headers Should Not Be Stored Blindly?

Some headers belong to an individual exchange: `Date`, trace/request IDs, connection headers, set-cookie, auth tokens, or expiring signed URLs. Never store and replay everything as a raw blob when expired tokens could be re-issued or info leaked.

The contract must define which **status/body/Location/resource ID** are replayed verbatim, and which headers are regenerated appropriately. `Content-Length` must match actual bytes returned, never copied blindly if the body is re-encoded.

### 14.3. What If the Resource Was Deleted After the First Call?

Suppose `pay_901` was originally created, then deleted or redacted per policy. On retry, returning the stale body might conflict with current data policies. The API should specify behavior: sanitized response, restricted outcome, resource-unavailable error, or replay within an approved retention window. **Never use idempotency as an excuse to retain PII indefinitely.**

## 15. Store Failures or Only Successes?

Suppose the initial request fails:

- Schema-invalid input, no business work executed.
- Payment definitively declined.
- Server returns `500` due to temporary database outage.
- Timeout occurs after dispatching to provider without receiving an outcome.
- Caller quota/permissions invalid.

There is no single rule saying cache every error as final. **The contract must classify them.**

| Outcome class | Policy direction to consider | Risk if stored wrongly |
|---|---|---|
| **Validation error before accepting intent** | May skip reserving key; let client fix input per published rules | If key was already reserved, fixing the request under same key triggers mismatch |
| **Definitive business denial** | May save as `FAILED_FINAL` and replay within window | Continuous retries cause unwanted work or audit noise |
| **Transient server error before side effect** | May allow retry/recovery with same key if proven unwritten | Caching `500` forever strands the intent even after backend recovers |
| **Unclear external outcome** | Keep `UNKNOWN` state and reconcile | Treating as failed and issuing a new call creates duplicates |
| **Authentication/authorization error** | Usually handled before reserving; do not store tokens/sensitive replies for replay | Bypassing authz during replay leaks data |

An API may choose to persist even a **`500` response of an already-started run** to ensure identical replay; that is a **specific policy** requiring recovery for cases where actual side effects remain uncertain. Never infer from `500` whether a transaction was created.

## 16. TTL: Key Retention Duration Must Be Published

Idempotency records cannot consume unlimited storage arbitrarily. The **retention window / TTL** specifies how long the server retains enough evidence to detect retries and replay outcomes.

Example contract:

```text
POST /v1/payments
- Requires Idempotency-Key for payment creation.
- Within namespace (tenant, client, operation), key binds to one fingerprint.
- Server keeps terminal outcomes for at least 24 hours from completedAt.
- IN_PROGRESS is not considered expired merely for exceeding 24 hours;
  governed by a separate lease/recovery policy.
- After retention, server may delete the record; reusing the key may be
  treated as a new request, still subject to business constraints.
```

**24 hours in this example is an instructional assumption**, not a universal figure for every Payment API.

### 16.1. Where Does TTL Start?

At least three anchor points exist:

- **At first reservation**: `createdAt + TTL`.
- **At final outcome**: `completedAt + TTL`.
- **At most recent replay**: sliding TTL, if policy allows.

Choices lead to different behavior:

| TTL anchor | Pros | Risks / trade-offs |
|---|---|---|
| From `createdAt` | Easy to bound maximum lifetime | Long-running requests may nearly expire right upon completion |
| From `completedAt` | Client gets full retry window after outcome | In-progress records require separate lifecycle management |
| Sliding TTL | Prevents losing replay capability during long client retries | Buggy clients can keep records alive indefinitely; needs absolute cap/quota |

Never let a cleanup job inspect only `createdAt` and delete an **`IN_PROGRESS` record holding unreconciled side effects**. Nor assume rows vanish at the exact millisecond of `expiresAt`: TTL in many stores marks **eligibility for expiration**, while physical cleanup lags. Request-handling logic must evaluate effective state consistently with policy.

### 16.2. Publish Minimum Guarantees, Not Vague Minutes

Instead of “cached for roughly a day,” specify:

- Minimum duration from which anchor timestamp.
- Whether clients may retry after that window.
- Which terminal outcomes are retained: successes, definitive failures, unknowns?
- Whether lookups by business ID work after key expiry.
- How clock skew, data archiving, and cleanup behave.

**Do not force clients to guess TTL from response timestamps** if the endpoint has not explicitly published retention rules.

## 17. After TTL Expiry: Idempotency Is Not Permanent “Duplicate Insurance”

Suppose the server retains keys for 24 hours. On day two, an old client resends `checkout-order-771-v1` after the record was purged. If the API treats it as a new key, another charge **may** be created despite the identical original key.

For payments, orders, and hard-to-reverse actions, distinguish:

1. **Request-level idempotency**: stops replays in a short window.
2. **Business-level uniqueness**: forbids multiple invalid charges for the same order/intent.
3. **Ledger/audit/reconciliation**: provides durable proof of which transactions executed.
4. **Partner idempotency/retention**: external systems' own limits.

Example adding a business constraint:

```sql
-- Pseudocode: unique key per approved charge intent
CREATE UNIQUE INDEX uq_payment_intent
ON payments (tenant_id, payment_intent_id);
```

This is a **hypothetical domain constraint**, not a claim that every order allows only one payment. An order might have installments, genuine retries, or refunds; choose `paymentIntentId` rather than slapping an overly broad unique rule onto `orderId`.

### TTL and Data Policy

Longer retention windows increase costs and the volume of data requiring protection. If records hold responses with customer names or tokens, multi-month retention may violate privacy/retention rules. You can retain **fingerprints and immutable references** longer than sensitive bodies, provided the contract still recovers enough information.

## 18. Three “Response-Loss Windows” Requiring Explicit Design

A distributed system cannot rely solely on whether the client received `201`.

| Failure point | Server reality | What client sees | What to do |
|---|---|---|---|
| **Before reserve/commit** | No effect yet | Timeout/connection error | Retry with old key if safe |
| **After reserve, before side effect** | `IN_PROGRESS`, no business effect yet | Timeout | Recovery/lease allows single continuation, no parallel runs |
| **After side effect, before saving result/response** | Effect may have committed | Timeout/`5xx` | Reconcile via business ID/provider reference; no blind execution |
| **After saving result, before client receives** | `COMPLETED` with stored result | Timeout | Retry same key → replay |
| **After record expires** | Old side effect may still exist | Client sends old key | Business uniqueness / authoritative state check is the next defense |

**Principle:** Missing a response **is insufficient to conclude an operation failed**. Clients should keep the key and use status endpoints, stored outcomes, or authoritative references to determine the result before creating a new intent.

## 19. HTTP Responses in an Idempotency Contract

HTTP defines method/status semantics, yet does not automatically define every business detail of `Idempotency-Key`. APIs must document and explain them consistently.

An example matrix:

| Scenario | Example response | What needs clear explanation |
|---|---|---|
| Initial payment creation succeeds | `201 Created` + `Location` | Payment resource ID and business status |
| Retry same key/fingerprint already done | Replay `201` and same resource ref | No new effect; optional replay indicator |
| Request same key/fingerprint still running | `409 Conflict` or `202` with operation | Backoff/lookup; do not run twice |
| Same key, different fingerprint | `422 Unprocessable Content` or `409` | No effect; fix key/intent |
| Missing key when required | `400 Bad Request` | Key generation rules and limits |
| Malformed/overlong key | `400 Bad Request` | Allowed characters, length, normalization rules |
| Invalid token | `401 Unauthorized` | Challenge and auth, never replay PII |
| Caller lacks permission on intent/resource | `403 Forbidden` or masked `404` | Never disclose another tenant's outcome |
| Exceeded rate limit | `429 Too Many Requests` | Limits/backoff, `Retry-After` if provided |
| Internal failure/unknown downstream | `5xx` or operation pending per contract | Never infer uncommitted from status alone |

### 19.1. Distinguishing “Different Payload” from “In Progress”

These are two different situations:

```json
{
  "code": "IDEMPOTENCY_KEY_MISMATCH",
  "message": "The same key was used for different request data."
}
```

```json
{
  "code": "IDEMPOTENCY_REQUEST_IN_PROGRESS",
  "message": "The original request is still being processed."
}
```

A key-reuse-with-different-payload error means the client **must not retry the new payload with the same key**. An `IN_PROGRESS` error can guide the client to **wait and retry the exact original payload** or query status.

### 19.2. Never Turn 409 into a Hot Retry Loop

If an API uses `409` for in-progress requests, clients should apply **bounded exponential backoff**, jitter, and a total time limit. `409` may have other non-retryable causes; clients must check the **application error code** and contract guidance rather than unconditionally retrying every `409`.

### 19.3. Problem Details Alone Do Not Resolve Uncertain State

`application/problem+json` per RFC 9457 represents structured errors. However, a crisp error body only reflects **what the server asserted when responding**, not proof of whether downstream side effects happened. When outcomes are truly indeterminate, expose operation status/reconciliation rather than baselessly claiming “failed.”

## 20. Sequence of Initial Request, Retry, and Mismatch

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Orders/Payment API
    participant S as Idempotency Store
    participant B as Business Store
    C->>A: POST /payments, key=K, body=F1
    A->>S: Reserve K + fingerprint F1
    S-->>A: New reservation
    A->>B: Commit pay_901 + result linked to K
    B-->>A: Commit succeeded
    A->>S: Record COMPLETED + response R1
    A--xC: HTTP 201 lost
    C->>A: Retry K + body=F1
    A->>S: Lookup K
    S-->>A: COMPLETED, fingerprint=F1, R1
    A-->>C: Replay R1; no extra charge
    C->>A: POST K + body=F2 != F1
    A->>S: Lookup K + compare fingerprint
    S-->>A: MISMATCH
    A-->>C: 422 or 409; do not run business logic
```

This diagram highlights the semantics without guaranteeing atomicity across separate stores `S` and `B`. Across distinct databases or external side effects, implement outbox/reconciliation and handle crash windows as analyzed.

## 21. OpenAPI Design and Contract Documentation

An abbreviated **OpenAPI 3.1** specification for payments:

```yaml
openapi: 3.1.0
info:
  title: Payment API
  version: 1.0.0
paths:
  /v1/payments:
    post:
      summary: Create a payment intent with idempotency protection
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 128
          description: >
            Unique for one intent within the authenticated tenant,
            client and operation. Reuse with different semantic input
            is rejected. Terminal results are retained at least 24
            hours after completion in this example.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [orderId, amountMinor, currency]
              properties:
                orderId:
                  type: string
                amountMinor:
                  type: integer
                  minimum: 1
                currency:
                  type: string
                  enum: [VND]
      responses:
        "201":
          description: Created payment or replayed original creation result
          headers:
            Location:
              schema:
                type: string
        "400":
          description: Missing/invalid idempotency key or request
        "401":
          description: Authentication required
        "403":
          description: Not authorized for this order
        "409":
          description: Original intent still in progress or another conflict
        "422":
          description: Same key used with different request data
        "429":
          description: Rate limit reached
        "500":
          description: Internal error; final business effect may be uncertain
```

**Values like maxLength=128 and 24-hour retention are examples only**, not HTTP standards. OpenAPI describes header shapes and errors; the following guarantees still need clear documentation:

- Exact key namespace; whether case-sensitive.
- When clients generate and store keys.
- Which fields enter fingerprints; how JSON null/ordering/metadata are handled.
- Which responses are saved/replayed; which headers are exceptions.
- While in progress, whether clients wait, poll, or retry.
- Start timestamp and duration of key retention; post-TTL behavior.
- Handling same key/different payload, expired keys, rate limits, auth changes.
- Path to look up payment/operation if responses are lost.
- Responsibility boundaries with external providers and historical data.

Never advertise `Idempotency-Key` as **permanent proof against duplicate payments**. Clearly state the existence and lifetimes of business constraints.

## 22. Security and Privacy of the Outcome Store

An idempotency store can become a repository of sensitive data if it stores raw requests, bearer tokens, transaction outcomes, or card numbers.

### Protection Principles

- Derive namespaces from authenticated tenant/client and enforce permissions on replay.
- Never store raw `Authorization` headers, tokens, secrets, or unnecessary payment details in records.
- Avoid putting PII-bearing keys into URLs unnecessarily; keys should be opaque, unguessable values revealing no personal info.
- Limit header length/characters to prevent HTTP header injection or storage exhaustion.
- Protect databases with least privilege, encryption at rest, network policies, and auditing.
- Set appropriate retention; delete or scrub sensitive bodies once no longer needed.
- Prevent other tenants from probing key existence via statuses, response timings, or error details.
- When hashing/fingerprinting, remember **hashing does not guarantee anonymization**; low-entropy inputs can be guessed via dictionary attacks if an attacker has enough context.
- When protecting internal fingerprints, consider keyed hashes/HMACs per threat model, managing secrets and versioning to avoid breaking comparisons after key rotation.

**Never substitute idempotency keys for access tokens.** Keys only link attempts of one intent; authentication/authorization must still be enforced independently.

## 23. Performance Optimization and Storage Management

High POST volumes create many idempotency records, especially when each request carries a unique key. Performance choices must weigh reliability:

| Topic | Approach | What to measure |
|---|---|---|
| **Atomic reserve** | Unique constraints/conditional inserts over check-then-act | Collision/race rate, transaction latency |
| **Indexing** | Keyed by namespace + key, TTL query support | p95 lookup, bloat, write amplification |
| **Response storage** | Store minimum body/ref satisfying contract | Storage per record, PII retention |
| **TTL cleanup** | Clean only expired terminal records, watchdogs for stuck states | Expired record count, cleanup backlog |
| **Hot keys** | Many retries on a single intent | Lock contention, repeated lookups, client backoff |
| **External recovery** | Provider ref, outbox/inbox, reconciliation jobs | `UNKNOWN` duration, duplicate side effects |
| **Sharding/multi-region** | Route same key through a consistent authority | Split brain, conflicts, latency |
| **Audit/metrics** | Record sanitized namespace, outcome | Mismatch rate, replay rate, data leakage |
| **Rate limits** | Limit users/clients/tenants and new keys | Abuse, cost, impact on valid traffic |

### 23.1. Never Let TTL Cleanup Delete In-Flight Business Work

A batch job purging `expiresAt < now` can delete an `IN_PROGRESS` record if TTL is set too short. Use state predicates, leases/reconciliation, and proper cleanup boundaries. **Business ledgers must never be purged on the idempotency cache's TTL** when payment data is still required by business rules.

### 23.2. Multi-Region Distribution Needs a Single Authoritative Source

If Region A and Region B concurrently receive the same key while writing to unsynchronized local stores, both can reserve successfully and both dispatch charges. Sensitive operations require a **single logical authority** for the key or sufficiently strong cross-region synchronization/unique constraints matching consistency needs. Checking a local Redis instance alone **does not guarantee cross-region deduplication**.

## 24. Operational Observability and Error Classification

Important metrics:

- `new_intent_count`: number of new keys reserved.
- `replay_count`: number of same-key/fingerprint requests returning stored results.
- `in_progress_collision_count`: retries arriving while original is still running.
- `payload_mismatch_count`: occurrences of same key with different fingerprint.
- `unknown_outcome_count` and mean time to resolve `UNKNOWN`.
- `duplicate_business_operation_count`: detections of multiple policy-violating effects for one business intent.
- `terminal_record_retention` and cleanup backlog.
- Requests rejected due to cross-tenant/authz errors, timeouts, downstream `5xx`.
- Reserve/commit/replay latency and lock contention.

### Logs Need Not Contain Raw Payloads

```json
{
  "requestId": "req_901",
  "tenantAlias": "tenant-opaque-9",
  "operation": "payments.create",
  "keyFingerprint": "sha256:short-safe-diagnostic",
  "requestFingerprintVersion": 2,
  "decision": "REPLAY",
  "resourceRef": "pay_901",
  "state": "COMPLETED"
}
```

This is an **illustrative log**. Control log correlation with PII, avoid logging raw keys if they may contain sensitive data, and never log bearer tokens, full request bodies, or card numbers. For forensics, business audits should stay separate from the idempotency cache with independent retention.

### When Mismatch Spikes Unexpectedly

Causes may include clients mis-reusing keys, serializer differences across two versions, a retrying device modifying amounts, or inconsistent sync requests. Investigate using key namespace, fingerprint version, and traces — **never replay payment transactions** just to debug.

## 25. Idempotency Contract Testing Matrix

A test suite that sends two identical POSTs and verifies two `201` responses is **insufficient**: you must inspect actual database/provider effects, concurrency, and TTLs.

| Scenario | What must be proven |
|---|---|
| New key, valid request | One idempotency record + one payment/operation created |
| Retry same key + content + tenant after completion | Replays same business outcome; no extra charge |
| Retry differing in JSON whitespace/key order | Behaves per published fingerprint rules |
| Retry same key with different `amountMinor` | Returns mismatch error, does not alter/charge differently |
| Retry same key with different `orderId` | Returns mismatch error, does not reference wrong order |
| Retry same key with `null` vs. absent field | Not wrongly normalized if semantics differ |
| Two concurrent same-key requests, identical payload | Only one worker runs effect; other waits/replays |
| Two concurrent same-key requests, differing payloads | At most one reserves; other mismatches, never two effects |
| First request commits, response lost | Retry reads record/ledger, does not re-execute |
| Crash after reserve, before business logic | Recovery does not leave stuck record forever |
| Crash after business commit, before result record | Reconciliation detects business effect and does not re-call provider |
| Crash after result commit, before HTTP response | Retry returns saved result |
| Lease expires while old worker wakes up | Fencing/versioning prevents old worker overwrite |
| Retry with freshly refreshed token | Does not mismatch just for new access token; current permissions checked |
| User permissions revoked after success | Sensitive result not leaked merely for matching key |
| Same key in two different tenants | Namespaces isolated; no cross-tenant data replayed |
| Same key in two different operations | Per namespace policy, outcomes never mixed |
| Same key with different Content-Type/API version | Per fingerprint rules, body not misinterpreted |
| Client sends overlong/invalid characters key | Validation error, does not bloat storage |
| Request still `IN_PROGRESS` | Client receives status/409/202 per contract, effect not re-run |
| Terminal failure after business denial | Stored/replayed per policy, never flips to surprise success |
| `500` error with unclear provider side effect | Held unknown/reconciled, not assumed failed |
| Terminal record within TTL | Replays accurately within promised window |
| TTL expired while business intent still exists | No duplicates violating business uniqueness policy |
| Cleanup running during retry | Never lets two workers simultaneously reserve an active key |
| Multi-region receives same key concurrently | No double effect despite replication lag |
| Stored response has dynamic headers | Does not replay expired tokens/cookies/URLs against policy |
| Outcome contains personal data | Retention, encryption, auditing, and replay authz verified |
| Rate limits and replay storms | Prevents overload, clients receive backoff guidance |

### 25.1. Testing with curl

Using test credentials, same key, and same body:

```bash
curl -i --max-time 15 \
  -H 'Authorization: Bearer <test_token>' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: checkout-order-771-v1' \
  --data '{"orderId":"ord_771","amountMinor":250000,"currency":"VND"}' \
  'https://api.example.test/v1/payments'
```

Resend the **exact same request** with the same key, inspecting the resource ID, response, and actual payment count. Then test **same key with a different `amountMinor`** in the test environment:

```bash
curl -i --max-time 15 \
  -H 'Authorization: Bearer <test_token>' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: checkout-order-771-v1' \
  --data '{"orderId":"ord_771","amountMinor":350000,"currency":"VND"}' \
  'https://api.example.test/v1/payments'
```

`example.test` is an example domain, not a real payment service. Never run this test with real money or production accounts. **201/422 statuses alone do not prove double charges were prevented**: verify against the business store, external provider stub, and audit logs.

## 26. Case Study: Interrupted Payment and Cart Changes

A food delivery app has `POST /v1/payments`, taking `Idempotency-Key`, order ID, amount, and currency. Current state:

- The client generates a key when the user clicks “Pay,” yet generates a new key after a timeout.
- The server stores keys in a single pod's RAM without syncing to other pods.
- Server code checks `key exists` and returns the old result **without checking amount**.
- The payment provider has its own idempotency API retaining keys for a finite window per its policy.
- The server writes the payment and the idempotency outcome in **two separate commits**, with no reconciliation.
- The key table has a 24-hour TTL from `createdAt`; cleanup deletes even in-progress records.
- Users can edit the cart after clicking Pay and resend the same key with a new amount.
- Another request from tenant B accidentally uses the same key as tenant A.
- Support wants to log every request/response along with bearer tokens “for easier debugging.”
- A job after 3 days automatically retries payment requests if it never received `201`.

### Questions

1. Identify at least **eight design flaws** across client, namespace, fingerprint, outcome storage, TTL, security, and concurrency.
2. When should the client generate/save the key and which key should it keep when retrying after a timeout?
3. If the same key has a changed amount from cart edits, what should the server return? Why must it not execute the new amount?
4. Which fields should form the primary/unique key in the key store?
5. How do you stop two pods from running the same payment when requests arrive concurrently?
6. If the provider charged successfully yet the server crashed before saving the outcome, how must recovery work?
7. What drawback does a 24-hour TTL from `createdAt` have if a payment hangs for a long time?
8. When a job retries after 3 days and the key has expired, which layer prevents duplicate charging?
9. Should you store the full response or only a resource reference? What replay promises and privacy rules guide this?
10. Propose at least **ten contract tests**, verifying both the payment provider stub and the business ledger.

### Suggested Solutions

- **(1)** New key after timeout, local RAM cache, missing fingerprint, non-atomic commit, no reconciliation, cleanup deleting `IN_PROGRESS`, missing tenant scope, logging tokens/PII, post-TTL replays, and mutated cart payload are clear risks.
- **(2)** Client creates the key before the initial request, binds it to the finalized payment intent, and reuses it across retries of that intent.
- **(3)** Return a mismatch error such as `422` or `409` per contract; never charge the new amount under the old key. Charging a new amount requires an approved intent and new key, still bounded by business constraints.
- **(4)** Key by namespace such as `(tenantId, clientId, operation, idempotencyKey)` from trusted identity.
- **(5)** Reserve atomically with unique constraint/conditional insert; competing requests do not run effects, using leases/fencing/recovery across workers.
- **(6)** Use stable provider keys, transaction references, and reconciliation; never issue a new charge while the outcome is unknown.
- **(7)** TTL from creation can expire while the request is still running; separate lease/recovery from terminal result retention.
- **(8)** Durable business payment-intent uniqueness/ledger and provider policies; expired key caches cannot stop duplicates alone.
- **(9)** Store status/body/Location when exact replay is promised, or ref + immutable outcome; strip tokens, excess PII, and dynamic headers, and apply suitable TTLs.
- **(10)** Test same key/same body, same key/different amount, two-pod concurrency, crash windows, cross-tenant, revoked auth, fingerprint canonicalization, TTL, 500 unknown, log privacy, and provider idempotency.

**Extension exercise:** Design an idempotency record table, write transaction pseudocode, and draw two sequence diagrams: (a) response lost after commit; (b) provider charged yet server crashed. In each diagram, mark the **point where outcome evidence exists** and the conditions permitting retries without a second charge.

## 27. Checklist Before Publishing an Idempotency Contract

- [ ] Defined which operations require keys, and who generates and stores them.
- [ ] Key namespace binds to tenant, client/workload, and operation per policy.
- [ ] Keys are never used as credentials or resource IDs.
- [ ] Request fingerprints have clear normalization rules, meaningful fields, and explicit versioning.
- [ ] Same key/different payload is rejected without performing new effects.
- [ ] Same key/same payload/`COMPLETED` replays per the response contract.
- [ ] `IN_PROGRESS` is handled with a clear decision (409/202/status) and never runs twice.
- [ ] Outcome store is durable, with unique constraints/atomic reservations across the full required scope.
- [ ] Appropriate transactions synchronize business commits with idempotency outcomes where possible.
- [ ] Side effects outside transactions use provider idempotency, references, and reconciliation.
- [ ] Leases/stuck states, crash windows, and fencing are designed.
- [ ] TTL has a clear start anchor, minimum retention, and cleanable states.
- [ ] Cleanup never deletes in-flight records or business ledgers requiring retention.
- [ ] After TTL, business uniqueness/ledgers still block policy-violating duplicate effects.
- [ ] Stored results capture only necessary status/body/headers/refs for replay without excess tokens/PII.
- [ ] Authorization/tenant isolation is still verified on replay.
- [ ] HTTP error contracts clearly cover missing keys, mismatches, in-progress, rate limits, and unknowns.
- [ ] Clients have a way to query results after timeouts, never inferring “no response = unexecuted.”
- [ ] Retries are bounded/backed off and never swap keys for the same intent.
- [ ] Multi-instance/multi-region concurrency is tested instead of assuming database caches handle it automatically.
- [ ] Metrics track replays/mismatches/unknowns alongside business audits and security-compliant retention.
- [ ] Contract tests verify real side effects, not just HTTP status codes.

## 28. Takeaway

**Idempotency is not just accepting a header string.** To prevent duplicate effects when clients retry, an API must bind **key + scope + request fingerprint + processing state + stored outcome**, alongside concurrency contention and crash recovery.

- **Same key, same content, completed:** return the outcome per contract and do not run business logic again.
- **Same key, same content, in progress:** prevent two workers from running simultaneously; return waiting status or a recoverable error.
- **Same key, different content:** reject clearly; never map old transactions to new data.
- **Expired key:** replay guarantees may end, yet old business effects remain; uniqueness/ledgers/reconciliation are needed to prevent dangerous duplicates.

A reliable system must properly handle **response-loss and crash windows** — especially when business state committed before the idempotency result was saved. The outcome store, TTL, fingerprints, transactions/outboxes, security policies, and error contracts are all parts of the **API integration contract**, not mere cache configuration. Those provisions enable systems to retry safely, handle concurrency, and continue operating after failures while preserving correctness.

**References:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (idempotent methods, retries, conditional requests, and statuses); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (error structure); [RFC 8785 — JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785) (canonical JSON); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) (distinguishing HTTP caches from idempotency result stores); [RFC 7232/RFC 9110 — HTTP Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110) (`If-Match`, `If-None-Match`); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (describing headers and responses); [RFC 9530 — Digest Fields](https://www.rfc-editor.org/rfc/rfc9530) (digest checks when request/file bytes apply).
