# Purpose of an Idempotency Key

## 1. Why Can One Request Produce Two Business Effects?

In business logic security, the system must protect rules such as: an order can only be paid in full successfully once, a refund request can only be recorded once, or an approval decision can only be applied exactly once. A request that is valid in terms of authentication and data can still violate these rules if executed repeatedly.

For example, a user pays for order `O42` using an internal wallet:

1. The client sends the payment request.
2. The server deducts the funds, records the payment, and commits the transaction.
3. The connection drops before the client receives the response.
4. The client does not know whether the operation succeeded and resends the request.

If the server treats the retry as a new payment, the wallet may be debited a second time. A similar situation occurs when a user clicks a button multiple times, an application retries automatically, a message is redelivered, or an attacker actively sends multiple concurrent requests.

**An idempotency key helps the server identify submissions belonging to the same operation intent so that retries do not create unintended additional business effects.** This is an important defense mechanism in the Business Logic Security module, alongside business invariants, state machines, object-level authorization, and transactions.

After this lesson, you should be able to explain what a key represents, the scope of its guarantees, how duplicate keys are handled, and why business rules must still be enforced independently of the key.

## 2. What Does Idempotency Guarantee?

An operation is idempotent when repeating the same operation produces no additional state changes beyond the result of the first execution. For APIs with an idempotency key, this property is typically bounded by an explicit contract:

> Within the same identity scope and validity window, requests using the same key and the same business intent are bound to the same processing execution; the server does not create additional executions of the protected effect.

The phrase "same scope" is crucial. A single key string alone is not enough to determine which requests are considered duplicates. Typically, the tenant, the acting subject, and the operation type are also required.

Idempotency should not be understood as every call returning identical bytes. One contract may return the stored result; another may return a resource identifier or an in-progress status. Whichever approach is chosen, the client must be able to recognize the same operation and must not cause additional side effects due to retries.

Idempotency also does not mean a request is guaranteed to succeed. If every attempt fails before committing, no effect may be created at all. This mechanism controls repetition, while completion of the work depends additionally on retries, recovery, and system state.

### Distinguishing Commonly Confused Concepts

| Concept | Primary Purpose | Limitation to Remember |
|---|---|---|
| Idempotency key | Links submissions to the same operation intent | Does not by itself prove authorization or validity of the operation |
| Request ID / trace ID | Tracks a single call or execution flow | Usually changes across retries; insufficient to prevent duplicate effects |
| Transaction | Commits or rolls back a group of changes atomically | Two separate valid transactions can still execute the same operation |
| Business invariant | Enforces rules that must always hold, e.g., an order has at most one successful full payment | Must be enforced even when requests use different keys |
| State machine | Controls valid state transitions | Does not by itself provide a mechanism to replay results for lost responses |
| Replay protection in authentication | Detects or rejects message replay per the authentication contract | Does not replace safe retry handling at the business layer |

Disabling the payment button in the UI only reduces accidental clicks. The API must still withstand directly crafted requests and concurrent requests.

## 3. One Key Represents One Operation Intent

The client generates a key **before the first submission**, retains that key while the outcome is uncertain, and reuses it for retries of the same operation.

Illustrative example:

```http
POST /v1/orders/O42/payments
Authorization: Bearer <access-token>
Idempotency-Key: 1b1f3c4a-8a62-4a84-9c26-8ec5c75b40d2
Content-Type: application/json

{
  "paymentMethodId": "wallet-main",
  "expectedOrderVersion": 12
}
```

The server retrieves the amount, currency, and payment eligibility from authoritative order data. An idempotency key does not make a client-supplied price field trustworthy.

If the response is lost, the client resends the same key and the same semantically meaningful payload. The server can return the same payment identifier:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "paymentId": "pay_901",
  "orderId": "O42",
  "status": "SUCCEEDED",
  "amountMinor": 250000,
  "currency": "VND"
}
```

Resource IDs and values here are illustrative only. The API must explicitly publish the response behavior for replay, in-progress processing, and payload mismatch.

### When to Keep a Key vs. When to Generate a New Key

| Situation | Key Handling |
|---|---|
| Timeout, connection drop, uncertain whether request committed | Keep the key of the pending operation |
| User retries the same intent after the app displays an indeterminate state | Keep the stored key for that operation |
| Creating a new business intent permitted by the system | Generate a new key |
| Changing payment method or order version while the previous result is still unknown | Look up and resolve the previous operation first; do not treat this as an identical retry |
| Seeing a network error and generating a new key for every retry | Incorrect: the server may treat the requests as independent operations |

Intent should not be inferred solely from a hash of the entire request. Two valid, independent transfers can have the same recipient and the same amount. Conversely, two requests belonging to the same intent may differ in trace ID or certain transport metadata.

Keys should have sufficient randomness to avoid accidental collisions, be persisted appropriately for the operation lifecycle, and have clear length and format limits. If the client only keeps the key in memory and loses it when the app restarts, safe retry capability may also be lost. Depending on the product, the client needs to persist both the key and the operation ID to continue polling after a restart.

## 4. Binding the Key to the Right Scope and Content

### 4.1. Identity Scope

A record can be identified by the tuple:

```text
scope = (tenant_id, subject_id, operation_name)
identity = (scope, idempotency_key)
```

In this example, `subject_id` is the identifier of the authenticated user or service performing the operation. `operation_name` is a normalized operation type, such as `order.pay.v1`, rather than an arbitrary client-supplied string.

The components of the scope must come from the authenticated context and trusted routing. If the tenant is taken solely from the request body without verification, an attacker could attempt to claim a key or replay another tenant's result.

This is a common scope design, not the only formula. A workflow allowed to be continued by multiple services or users may require scoping by a stable business identity. That design must still verify each caller's authorization. Conversely, per-user scoping will not automatically deduplicate two operations submitted by different users for the same order; a business invariant must handle that case.

### 4.2. Business Intent Fingerprint

The server also stores a fingerprint to distinguish:

- Same key, same intent: valid retry.
- Same key, different intent: conflict; must not be executed as a new operation.

Example input for generating a fingerprint:

```text
fingerprint = HASH(canonicalize({
    operation: "order.pay.v1",
    orderId: "O42",
    paymentMethodId: "wallet-main",
    expectedOrderVersion: 12
}))
```

Here, `HASH` represents an appropriate cryptographic hash function. The fingerprint is used to compare content, not as a signature proving the client is authorized to perform the operation.

Canonicalization should be based on the API schema:

- Normalize default fields according to the contract.
- For monetary values accepted by the API, represent amounts in minor units or an exact decimal type with clear rules; do not use floating-point inaccuracies to define intent.
- Do not treat JSON property order or whitespace as a business change.
- Preserve array order if that order is meaningful.
- Include the target object ID, expected version, or quote ID if they determine which operation is executed.
- Exclude metadata that does not affect intent, such as trace IDs.

Do not hash the raw HTTP request verbatim because access tokens, transport headers, and JSON serialization may vary across retries.

Conversely, do not omit critical fields. If the fingerprint only includes `orderId` without the payment method, a request reusing the key with a different payment method could be mistaken for the same operation.

### 4.3. Do Not Redefine an Old Operation Using Current Data

Suppose the first operation paid the server-verified amount. Later, the listed price or discount configuration changes. A retry of the old operation must be bound to the outcome and data finalized for that operation; it must not be recalculated as a new payment using the current price.

This does not mean skipping current authentication or authorization. Two concerns must be separated: checking whether the caller is still permitted to view or continue the operation, and deciding whether the request is replaying an existing result or requesting a new execution.

In the example above, `expectedOrderVersion` belongs to the original intent. Do not replace it with a newly read version and then conclude that a valid retry changed its content.

## 5. Required Behavior When Receiving a Key Again

An API contract should specify at least the following cases:

| Observed Server State | Expected Behavior |
|---|---|
| Key does not exist in scope | Atomically claim processing ownership, then validate and execute the business logic |
| Key exists, different fingerprint | Reject as conflict; do not overwrite the record and do not execute the new payload |
| Key exists, same fingerprint, completed | Check current authorization, then return the stored result or reference the same operation |
| Key exists, same fingerprint, in progress | Wait within a bounded limit or return an in-progress status per contract; do not spawn a second independent worker |
| Business rejection outcome stored | Return the stored rejection per the published policy |
| Uncertain whether external effect occurred | Keep linkage to the old operation, look up or reconcile; do not default to running a new execution |

For example, the API may return `409 Conflict` with error code `IDEMPOTENCY_KEY_REUSED` when the key matches but the fingerprint differs. For asynchronous processing, the API may return `202 Accepted` with an operation ID and a status lookup URL. These choices are illustrative contracts; not every API must use the same HTTP status codes.

Syntax errors must be distinguished from finalized outcomes. Invalid JSON requests can usually be rejected before claiming a key. A deterministic business error, such as insufficient approval eligibility, may be persisted so retries receive the same outcome. If state has changed and the user wants to try a new intent, the business policy for new operations must be followed.

Key lifecycle decisions cannot rely solely on HTTP status codes. A `5xx` error may occur before commit, after commit, or after an external system has already accepted the command. Deciding whether to retry execution or only replay/look up must be based on the durable state of the operation and its effects.

## 6. Protecting the Effect and the Idempotency Record Together

### 6.1. Why Separate Check-Then-Write Fails

The following pattern is unsafe:

```text
if key does not exist:
    debit_wallet()
    save_key_and_result()
```

Two requests can concurrently read that the key does not exist and both debit the wallet. Even with a single request, the process can crash after debiting the wallet and before saving the key.

If "completed" is saved before debiting the wallet, the opposite failure occurs: the server may return success for an operation that never produced an effect.

For data residing within the same transactional database, combine:

1. A unique constraint on the idempotency identity.
2. Locking or conditional updates protecting the business data.
3. A transaction encompassing both the business effect and the idempotency result.

### 6.2. Data to Store

A minimal model may include:

| Field | Role |
|---|---|
| `tenant_id`, `subject_id`, `operation_name`, `key` | Identifies the scope and key |
| `request_fingerprint` | Detects key reuse with different intent |
| `processing_state` | Represents request processing state per the chosen model |
| `business_operation_id` | Links to the payment, refund, or business decision |
| `response_status`, `response_payload` or result reference | Enables consistent response replay |
| `created_at`, `expires_at` | Manages retention and lifecycle |

In a scoped design like this, there must be a unique constraint equivalent to:

```sql
UNIQUE (tenant_id, subject_id, operation_name, idempotency_key)
```

These identifier columns must have appropriate non-null rules to avoid relying on how individual databases handle `NULL` values in unique constraints. Reading before inserting cannot substitute for a unique constraint at the write boundary.

Store only the necessary parts of the response. If full sensitive responses are stored, the idempotency record itself becomes data requiring access control and lifecycle management.

### 6.3. Synchronous Flow with an Internal Wallet

Assume the wallet balance, ledger, order, payment, and idempotency record all reside in the same database. The following pseudocode illustrates the order of operations, not directly runnable Java or SQL:

```text
principal = authenticate(request)
input = parseAndNormalizeUsingSchema(request)
key = validateKeyFormatAndLength(request.idempotencyKey)
scope = trustedScope(principal, "order.pay.v1")
digest = fingerprint(input, route.orderId, "order.pay.v1")

BEGIN TRANSACTION

claim = reserveWithUniqueConstraint(scope, key, digest)

if claim refers to an existing committed record:
    requireCurrentPermission(principal, route.orderId)

    if claim.fingerprint != digest:
        END WITHOUT BUSINESS EFFECT
        return KEY_CONFLICT

    result = claim.savedResult
    END WITHOUT BUSINESS EFFECT
    return result

order = loadOrderForUpdate(route.orderId)
requireCurrentPermission(principal, order)
require(order.version == input.expectedOrderVersion)
require(order.state == READY_FOR_PAYMENT)

amount = trustedPayableAmount(order)
paymentId = newPaymentId()

debitWalletAtomically(principal.wallet, amount)
insertLedgerEntry(paymentId, order.id, amount)
insertSuccessfulFullPaymentWithBusinessUniqueness(order.id, paymentId)
transitionOrder(order, READY_FOR_PAYMENT, PAID)

result = paymentResponse(paymentId, order.id, amount)
saveCompletedIdempotencyResult(scope, key, digest, result)

COMMIT
return result
```

`reserveWithUniqueConstraint` must be implemented using an atomic database mechanism. Do not replace it with an in-memory variable in a single instance. When another transaction holds the same uncommitted identity, the database may force subsequent requests to wait for the competing outcome. The application must bound wait times and handle timeouts or deadlocks according to the retry contract, without assuming another execution is permitted.

In this single-transaction model, the initial claim record and the completed state commit together. Other requests typically only read the completed record after commit; there is no need to assume a separately committed "in-progress" state. If the transaction rolls back before commit, both the business effect and the claim record are discarded.

Business checks or writes in the pseudocode can fail. Error branches must roll back uncommitted changes; if a deterministic rejection outcome is to be persisted, that persistence branch must be explicitly designed. Never swallow a ledger write error or unique constraint error and still commit a partial operation.

`debitWalletAtomically` must also enforce sufficient balance when different payments share the same wallet. An idempotency key for one operation does not resolve contention between multiple valid operations. When locking multiple records, maintain a consistent lock order and a deadlock-handling policy.

A side effect such as sending an email does not automatically become atomic just because the call sits inside a transaction block. The database can only roll back what lies within its transaction boundary.

### 6.4. Two Uniqueness Layers Protecting Two Different Rules

In an example allowing only one successful full payment per order:

- Uniqueness by scope and key prevents the same intent from being executed again.
- A business constraint on the successful payment record, combined with locked state transitions or conditional updates, prevents paying an order in full twice using different keys.

If the product allows split payments, multiple captures, or adjustments, do not mechanically copy a "one payment per order" constraint. Instead, the invariant must bind to the specific receivable or business operation ID while also protecting the total permitted amount.

## 7. Failure Points and Interpreting Outcomes

| Failure Point in Single-Transaction Model | Observable Durable Data | Handling Strategy |
|---|---|---|
| Before transaction starts | No effect yet | Safe to retry with the same key |
| Inside transaction, confirmed rollback | No effect or idempotency record from that transaction | Can retry with the same key and re-evaluate business checks |
| Commit succeeded, response lost | Both effect and idempotency result exist | Retrying with the same key returns the stored result |
| Client or app loses connection right at commit | Uncertain whether commit succeeded or failed | Retry with the same key or look up to resolve; do not generate a new key to guess |
| Effect already sent to another system | Depends on the state of both systems | Use a stable operation ID, look up, and reconcile |

In particular, an application-side exception does not always prove the transaction rolled back. Losing the connection while acknowledging a commit creates an indeterminate outcome. Keeping the same identity across retries is what resolves this window of uncertainty.

If keys are stored in a cache while balances reside in a separate database, the two stores do not share atomicity. Cache expiration, data loss, or unavailability can all open the door to re-execution. A cache may assist performance, but the final protection must match the durability and consistency requirements of where the business effect is stored.

## 8. When the Effect Resides at a Payment Gateway or External System

A typical internal database transaction does not span an HTTP call to a payment gateway. Dangerous scenario:

1. The payment gateway has already captured the funds.
2. The service loses connection or crashes before recording the internal result.
3. A worker retries and sends a new charge command.

Idempotency at the ingress API solves only part of the flow. For external effects, identity and recovery must be designed end-to-end:

1. Within the internal transaction, create a stable operation ID, a processing record, and an outbox event.
2. After commit, a worker reads the outbox to dispatch the command.
3. Every retry for the same operation uses the same provider-supported key or identifier within the right provider account and scope.
4. Persist the outcome or indeterminate state keyed by the operation ID.
5. When the outcome is unclear, query the provider using the stable identifier or reconcile through the defined workflow before deciding the next step.
6. If duplicate webhooks or result messages arrive, deduplicate by event or operation ID and transition state conditionally.

An outbox ensures that recording the work to be sent happens atomically with the internal transaction. It does not automatically make the receiving system immune to duplicate effects: the same outbox message can still be delivered multiple times.

If the ingress API returns `202 Accepted`, the idempotency result may be "accepted operation `pay_901`". That request-handling state differs from "payment captured successfully". The client uses the operation ID to poll subsequent progress; replay must not create a new operation.

Lease expiration must not be used as proof that a prior external call produced no effect. An old worker may still be running after a new worker is granted ownership. When allowing ownership takeover, use appropriate coordination or fencing; external effects still require stable keys and state recovery.

If the provider lacks sufficiently reliable idempotency or lookup, a failure gap remains that cannot be hidden behind an internal key table. Preserve the indeterminate state and establish an appropriate reconciliation process. Never claim end-to-end "exactly once" processing merely because the API accepts an idempotency header.

## 9. Idempotency Keys Do Not Replace Business Security

### 9.1. Does Not Replace Object-Level Authorization

A user who knows another user's key and payment ID must still not be allowed to view that user's result. The key is operation-identification data, not a bearer token granting access.

Every call, including replays, must authenticate and verify current access permissions for the target object. If permissions have been revoked, do not return a cached sensitive response merely because the fingerprint matches.

Error responses must also avoid resource disclosure. Do not expose details about another tenant's key or payment simply because a request happened to use the same key string.

### 9.2. Does Not Replace State Machines and Approvals

A new key does not allow transitioning an order from unapproved to paid. Transition preconditions must be checked and updated atomically for any new execution.

Conversely, when replaying a completed payment, do not require the order to still be in `READY_FOR_PAYMENT`: the initial execution already transitioned it to `PAID`. The replay path verifies authorization and returns the stored result; the new-execution path enforces all state transition preconditions.

### 9.3. Cannot Fix Trusting Client-Supplied Prices

If the server accepts a price tampered from 250,000 VND down to 1 VND, idempotency only prevents that flawed operation from repeating under the same key. Prices, discount eligibility, refund limits, and authorized approvers must still come from trusted data and rules.

### 9.4. Does Not Stop an Attacker from Rotating Keys

An attacker can send 100 different keys for the same order. The system must rely on invariants, business unique constraints, locks, or conditional updates to protect the order, and use rate limits and quotas to curb resource abuse.

A high-entropy key primarily prevents accidental collisions and hinders key guessing. It does not replace any authorization check.

## 10. Key Retention Is Part of the Contract

A key only helps identify retries while the server retains sufficient data to link it to the original operation. Retention policy must consider:

- How long clients may retry or resume after being offline.
- How long a job may sit in a queue or be redelivered.
- How long downstream providers retain their idempotency keys.
- Post-incident operation lookup and reconciliation needs.
- Storage costs and the sensitivity of stored data.

There is no single correct TTL for all operations. The system must publish the supported retention window and how overly late requests are handled.

**Deleting a key does not erase the past business effect.** When a very late retry arrives after retention expires, the server may no longer recognize the old key. Durable invariants, business operation IDs, or longer-lived processed markers must continue to prevent rule-violating effects.

For operations that legitimately allow repetition, such as multiple transfers of the same amount, an invariant like "same content can only be executed once" is incorrect. In such cases, define clear policies for long-lived business intent IDs, acceptance windows, or how clients query state before retrying outside the supported window. Never rely on client-supplied timestamps to prove a request is fresh.

Never delete an "in-progress" record merely because its TTL elapsed and allow re-execution. First determine whether the effect may have already occurred and which mechanism enables safe recovery.

## 11. Essential Business Logic Test Cases

Tests should assert the number of business effects and final state, not merely compare HTTP status codes.

| Scenario | Verification Target |
|---|---|
| Sequential requests with same scope, key, and fingerprint | One effect; responses reference the same operation ID |
| Concurrent requests with same key across multiple instances | One successful effect write; remaining requests replay, wait, or receive status per contract |
| Same key with changed target, method, or meaningful value | Reject as conflict; neither alters old result nor executes new payload |
| Retry after commit when first response was lost | No additional ledger entries or payments created |
| Process crash before commit in internal-transaction model | No partial effects left from rolled-back transaction |
| Connection drop during commit with uncertain outcome | Retry with same key resolves to one valid outcome |
| Multiple different keys attempting to pay the same order in full | Invariant still prevents multiple successful full payments |
| Two different valid operations debiting the same wallet | Wallet balance rules prevent overdraft |
| Identical key across two different tenants | Scopes isolated; no cross-tenant data leakage |
| Unauthorized user submits a known key | Cannot view or trigger unauthorized effects |
| Permission revoked after initial execution | Replay does not leak stored response against current authorization |
| Replay after order transitioned to `PAID` | Authorized caller receives stored result without creating a new payment |
| Retry after current pricing data changes | Stored result remains bound to data finalized in the original operation |
| Expired key replayed later | Late-request policy and invariants continue to hold |
| Outbound command worker stops after provider accepted command | Recovers using same identifier, lookup, or reconciliation; does not arbitrarily send a new command |
| Result webhooks arrive multiple times or out of order | No duplicate effect recorded; state transitions only when preconditions hold |

For the internal wallet example, key assertions include: only one debit corresponding to the operation; total balance change equals the payable amount; only one successful full payment for the order; and the idempotency result points to the committed payment.

## 12. Operating and Observing Without Introducing Vulnerabilities

Keys are untrusted input. Enforce limits on key length, payload size, in-flight record counts, and new key creation rate per user or tenant. Otherwise, an attacker can generate massive numbers of keys to exhaust storage or tie up lock-waiting resources.

Logs should correlate the request, scope, and business operation ID. When keys or payloads may contain sensitive data, apply appropriate masking or hashing and restrict log access. Do not log authentication tokens or sensitive payment method data solely to support replay.

Useful metrics include replay rate, fingerprint conflicts, same-key lock wait duration, operations in indeterminate states, and invariant rejections across distinct keys for the same target. Do not put high-cardinality keys or user IDs directly into metric labels.

If the idempotency store is unavailable, do not fall back to executing sensitive operations without deduplication. Return an error or wait status per design, allowing the client to resume with the same key once the system recovers.

## 13. Self-Check Questions

1. Why does a timeout not prove that a payment failed?
2. Why is one database transaction per request insufficient to prevent two concurrent requests from both debiting a wallet?
3. Why must the same key with a different fingerprint be rejected instead of overwritten?
4. When a user rotates keys for the same order, what mechanism must still protect the order?
5. Why must a replay request still perform object-level authorization checks?
6. Why does an outbox not automatically guarantee that a payment gateway charges only once?
7. What happens if a retry arrives after the server has deleted the key record?

A consistent answer distinguishes three responsibilities: the key identifies an intent being retried; transactions and execution coordination protect effect recording; while invariants, state machines, and object-level authorization decide which effects are permitted to occur. Secure design requires these responsibilities to work together, even when requests arrive concurrently or the previous call's outcome is unknown.
