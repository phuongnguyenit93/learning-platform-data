# Idempotency Response Replay: Returning Results Without Re-Executing Business Logic

## 1. What Uncertainty Does Response Replay Resolve?

A request may have already produced a business effect even though the client never received the response. For example, a refund service recorded the transaction and credited a wallet, but the connection dropped before the response reached the app. If the retry runs the entire refund flow again, the system might credit the wallet twice.

**Idempotency response replay is identifying repeated requests and returning the finalized outcome for the same operation instead of re-executing the business effect.** That outcome can be a completed receipt, a persisted rejection, or confirmation that an asynchronous job was accepted.

In business logic security, this mechanism must simultaneously protect two properties:

- Do not create additional effects—such as issuing another refund, changing approval status, or dispatching another payment—when the client retries.
- Do not disclose stored results to anyone who no longer has access to the target object.

Response replay sits within the Idempotency topic of Business Logic Security. It works alongside transactions, business invariants, state machines, and object-level authorization; a cached copy of a response cannot enforce all those rules on its own.

This lesson focuses on the response contract, how to store replayable outcomes, processing order, and abuse scenarios. The goal is to design a clean replay path that never accidentally invokes the new-execution path.

## 2. Running Example: Refunding to an Internal Wallet

Suppose the system has an approved refund request identified as `rr_17`. An authorized staff member submits a command to refund 50,000 VND to the customer's wallet. In this example, the refund record, wallet balance, ledger, and idempotency data reside in the same database.

```http
POST /v1/payments/pay_42/refunds
Authorization: Bearer <access-token>
Idempotency-Key: 8d65542e-3be2-471b-8b85-727acbb86386
Content-Type: application/json

{
  "refundRequestId": "rr_17",
  "amountMinor": 50000,
  "currency": "VND"
}
```

The server does not blindly trust the amount in the request. It must verify the approved amount, refund authorization, payment state, and remaining refundable balance. Idempotency never legitimizes a tampered-price or limit-exceeding request.

First execution succeeds:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/refunds/ref_901
Cache-Control: no-store

{
  "refundId": "ref_901",
  "refundRequestId": "rr_17",
  "paymentId": "pay_42",
  "amountMinor": 50000,
  "currency": "VND",
  "status": "SUCCEEDED"
}
```

The transaction committed, but the response was lost. The client resends the same key and the same intent. After verifying the caller is still authorized to receive the outcome, the server returns receipt `ref_901`; it does not create `ref_902`, does not credit additional funds, and does not emit a new refund event.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Refund service
    participant D as Database
    C->>S: POST refund, key K
    S->>D: Transaction: refund + ledger + replay result
    D-->>S: Commit succeeded
    S--xC: Response lost
    C->>S: Retry with K and same content
    S->>D: Read finalized result for K
    D-->>S: Receipt ref_901
    S->>S: Check current replay permission
    S-->>C: Return receipt ref_901
```

Finding the record only provides data to process. The server must not send sensitive content to the client before completing authorization checks.

## 3. Distinguishing Three Behaviors: Replay, Lookup, and New Execution

| Behavior | Question Answered | Executes a New Business Effect? |
|---|---|---|
| Result replay | What outcome was recorded for the prior submission of this same intent? | No |
| Current status lookup | What state is the resource or job currently in? | No |
| Execute a new intent | Is this new request permitted to produce an additional effect? | Potentially, after all business checks |

All three behaviors may return similar-looking data, yet their execution paths must never be mixed.

For instance, an initial response may confirm creation of a pending refund request. When the client retries minutes later, the system might have finished processing the refund. If the contract is to replay the acceptance receipt, the server still returns that receipt and the same operation ID. Current status is retrieved through a dedicated lookup endpoint.

An API can also publish that retries return the current representation of the same operation. That is another valid option if documented clearly, still enforces authorization, and strictly never re-executes the effect. Do not promise "return the original response" while silently reconstructing responses from current state with different semantics.

In the remainder of this lesson, the primary design is **persisting the finalized outcome and replaying that outcome**, with an HTTP layer that may attach fresh per-call metadata.

## 4. What Must the Replay Contract Specify?

Not every byte on the wire should be copied from the first call. Separate the stable business outcome from per-transport metadata.

### 4.1. Stable Part of the Outcome

Typically retain:

- Identifier of the created operation or resource.
- Business outcome at the time of finalization.
- Amount, currency, and related receipt details.
- HTTP status code designated by the contract for replay.
- Content type and representation version used.
- Selected controlled headers, if needed to interpret or track the outcome.

In the example, replay can continue returning `201 Created` with the existing `refundId`. This status returns the resource-creation outcome of the original operation; it does not mean the server just created another refund. Another contract may choose a different replay status code, provided it is consistent with clients.

### 4.2. Per-Call Part

Details such as request ID, response timestamp, and trace ID for the retry should reflect the current call. The system may link the original operation or request ID for traceability.

To indicate a response was replayed, the API may define a dedicated header, for example:

```http
Idempotency-Replayed: true
```

This is an illustrative API-defined header name. Clients must not rely on an undocumented header to decide whether an operation needs retrying.

### 4.3. Do Not Blindly Copy All Headers

| Component | Appropriate Policy |
|---|---|
| Receipt body | Store a stable snapshot or reconstruct from immutable data per contract |
| HTTP status | Replay per published policy for stored outcomes |
| `Content-Type` | Keep compatible with stored representation |
| `Location` | Store or reconstruct only from trusted routing, pointing to the same resource |
| `Date`, request ID | Generate for the current response |
| `Set-Cookie`, auth tokens | Do not store and replay as part of a business receipt |
| Short-lived signed access URLs | Do not treat old URLs as stable outcomes; require proper authorization and URL issuance |
| `Content-Length`, compression, transport headers | Let the HTTP layer compute based on actual bytes sent |

Never construct `Location` from untrusted client-supplied hosts or URLs. Never replay expired headers or session-altering headers merely because they appeared in the original response.

`Cache-Control: no-store` in the example restricts caching sensitive responses in intermediate HTTP caches. It does not prevent the server from storing an idempotency record in a controlled internal data store. The two stores have different responsibilities and access policies.

## 5. Snapshot vs. Result Reference: Which to Store?

### 5.1. Storing a Response Snapshot

The server persists the status, body, and allowlisted headers as soon as the outcome is finalized.

The advantage is avoiding recomputation, immunity to subsequent data changes, and preserving the exact initial representation. The drawbacks are higher storage usage, potential duplication of sensitive data, and compatibility management across deployments.

If the contract guarantees byte-for-byte identical bodies, store raw bytes or a deterministic representation capable of regenerating exact bytes. Deserializing and re-serializing under new settings can change field ordering, number formatting, or timestamp serialization even when semantics match.

Do not promise byte-for-byte identity if the product only needs the same receipt and semantics. Commit only to the level clients actually require.

### 5.2. Storing a Reference to Immutable Result Data

The server stores `refundId` and enough version metadata to rebuild the receipt from an immutable outcome record.

This reduces body duplication, but only remains accurate when the referenced data is truly immutable. If the response builder reads current wallet balance, updated customer details, or latest payment status, it no longer reproduces the original outcome.

Storing `refundId` and reading a table subject to overwrites or separate retention lifecycles can also break replayability. Align the lifecycle and semantics of result data with the idempotency contract.

### 5.3. Never Recompute Business Decisions During Replay

Do not rerun fee calculations, pricing, discount eligibility, approver selection, or provider calls just to reconstruct an old response. Data and configurations may have changed; recomputing turns a retry into a different decision.

In the refund example, the receipt retains the refunded amount of operation `ref_901`. Current wallet balance, if displayed, should be queried under a separate contract rather than labeled as the original response's balance.

## 6. Identifying the Right Record Allowed for Replay

A key should not be looked up as a contextless global identifier. The example design uses:

```text
identity = (
    trusted_tenant_id,
    authenticated_subject_id,
    operation_name,
    idempotency_key
)
```

Here `operation_name` can be `payment.refund.v1`. Tenant and subject come from verified authentication context. If a business workflow requires multiple subjects to resume one operation, pick an appropriate scope while still verifying each caller's permissions.

The record also requires an intent fingerprint:

```text
fingerprint = HASH(canonicalize({
    operation: "payment.refund.v1",
    paymentId: "pay_42",
    refundRequestId: "rr_17",
    amountMinor: 50000,
    currency: "VND"
}))
```

The fingerprint must cover fields determining the effect and be built from schema-canonicalized data. Do not hash access tokens or trace IDs to define the operation, as they can change across retries. Defaulting and canonicalization rules must stay consistent across supported contract versions.

When the key matches but the fingerprint differs, the server must return a conflict error per contract. Do not return the old body and treat the new request as succeeded, do not overwrite the fingerprint, and do not execute the new payload under the same key.

In the example, using the same key while changing `amountMinor` from `50000` to `100000` is a conflict, even if the caller is authorized on the payment.

## 7. Data Model for Safe Replay

An illustrative record:

```text
IdempotencyRecord
  tenant_id
  subject_id
  operation_name
  idempotency_key
  request_fingerprint
  target_id
  business_operation_id
  processing_state
  response_status
  response_content_type
  response_schema_version
  response_body_or_immutable_reference
  replayable_headers
  created_at
  expires_at
```

Require a unique constraint on the identity tuple, with non-null rules on identity columns. `target_id` and `business_operation_id` support authorization checks, audit linkage, and outcome resolution; they do not replace the fingerprint.

States must be defined according to the specific processing model:

| Illustrative State | Meaning | Retry Response |
|---|---|---|
| `IN_PROGRESS` | An owner is processing or work is accepted without a finalized request outcome | Wait within a bounded limit or report in-progress; do not start parallel effects |
| `COMPLETED` | A stable outcome exists for replay | Check fingerprint, permissions, and retention policy before returning |
| `UNKNOWN` | Insufficient evidence to determine effect, often involving external systems | Look up or reconcile; do not reopen as a new request |

These are illustrative state names, not a mandate for exactly three values. A synchronous internal-transaction model might only expose `COMPLETED` records after commit. An asynchronous system might expose an accepted state beforehand.

Note that `COMPLETED` for a request does not necessarily mean "refund succeeded". If the finalized response was `202 Accepted`, the acceptance request completed, yet the refund job may still be running. Likewise, a stored rejection can also be a completed outcome for replay.

## 8. Processing Order So Replay Creates Zero Side Effects

### 8.1. Pseudocode for Same-Database Effects

The example below uses a transaction to finalize both the wallet refund and the receipt atomically. This is design pseudocode, not runnable Java or SQL.

```text
actor = authenticate(request)
requireEndpointAccess(actor)
input = parseAndNormalize(request, apiContractVersion)
key = validateKey(request.idempotencyKey)
scope = trustedScope(actor, "payment.refund.v1")
digest = fingerprint(route.paymentId, input)

outcome = inDatabaseTransaction:
    claim = reserveOrFindWithUniqueConstraint(scope, key, digest)

    if claim refers to an existing committed record:
        record = claim.metadata
        requireCurrentAccessToRequestedTarget(actor, route.paymentId)

        if record.requestFingerprint != digest:
            return KEY_CONFLICT_WITHOUT_CHANGING_ORIGINAL_RECORD

        requireCurrentReplayPermission(actor, record.targetId)
        requireReplayStillSupported(record)

        if record.processingState == COMPLETED:
            snapshot = loadAndValidateSavedResult(record)
            return REPLAY(snapshot)

        return EXISTING_OPERATION_STATUS(record)

    payment = loadPaymentForUpdate(route.paymentId)
    refundRequest = loadApprovedRefundRequestForUpdate(input.refundRequestId)

    requireCurrentExecutionPermission(actor, payment, refundRequest)
    requireRefundRequestBelongsToPayment(refundRequest, payment)
    requireApprovedAmountAndCurrencyMatch(refundRequest, input)
    requireRefundRequestNotAlreadyExecuted(refundRequest)
    requireRemainingRefundableAmount(payment, input.amountMinor)

    refund = createRefundWithBusinessUniqueness(refundRequest, payment, input)
    creditCustomerWalletAndWriteLedger(refund)
    updateRefundTotalsAndRequestState(payment, refundRequest, refund)

    snapshot = buildStableRefundReceipt(refund)
    saveCompletedIdempotencyResult(scope, key, digest, snapshot)
    return ORIGINAL(snapshot)

# Reached only after the transaction has committed successfully.
return renderHttpOutcomeWithCurrentRequestMetadata(outcome)
```

If a business step fails, the transaction must roll back uncommitted changes, or follow an explicitly designed branch to store a rejection outcome. Never catch an error and commit a partial refund or a success response without its corresponding effect.

`reserveOrFindWithUniqueConstraint` must resolve contention using an atomic write constraint. If another transaction owns the same uncommitted identity, the later request may have to wait, receive a retryable error, or re-query after the other transaction finishes. This function cannot be implemented as a "key not found" read letting every request execute.

### 8.2. Critical Separation Point

The `REPLAY` branch never invokes refund creation, wallet crediting, refund total updates, or new business event emission. It solely reads the finalized outcome and builds a response per contract.

Replay access audits may be logged for security monitoring, but must be distinguished from "a new refund was executed" events. Consumers must not interpret replay logs as refund commands or new successful refund events.

Reading and replaying must verify current access policies. However, do not re-run preconditions valid only before the first execution: once `rr_17` is executed, it is no longer "unexecuted". Applying that check to replay would prevent clients from retrieving receipts of their own successful operations.

### 8.3. Distinguishing Read Authorization from New Execution Authorization

Depending on product policy, replay may require endpoint access and current receipt-viewing permission; stricter systems may require specific permissions. Document this policy explicitly rather than treating a cache hit as the final authority.

If permissions were revoked, return an access error consistent with the API's resource-hiding policy. Do not overwrite the original outcome with the retry's access error. Current caller authorization and the original operation's durable outcome are two distinct facts.

## 9. Concurrency and Failures: Which Outcomes May Be Replayed?

### 9.1. Two Concurrent Requests with the Same Key

Two requests may hit different instances. One instance executes; the other must coordinate via a shared store or equivalent atomic mechanism.

If using a single transaction for all internal effects and the idempotency result, an uncommitted claim record is typically invisible as a completed record. The second request must resolve the contention before deciding what to return. Never return a provisionally built success body while the first transaction can still roll back.

If the design commits a separate `IN_PROGRESS` record, it must implement ownership, recovery, and effect management. An "in-progress" flag alone does not solve crashed workers or expired processing leases.

### 9.2. Process Crashes at Different Points

| Failure Point | Safe Handling |
|---|---|
| Before creating effects and transaction rolled back | Can re-execute with the same key per business preconditions at retry time |
| Inside internal transaction, before commit with confirmed rollback | No successful result to replay; uncommitted effects must be discarded |
| After commit, before sending response | Replay committed snapshot; do not re-execute |
| Connection dropped right while confirming commit | Keep same key to resolve; an exception does not prove rollback |
| After external system accepted command, before internal result saved | Keep stable operation ID and look up or reconcile |
| Completed record found, but body is missing or corrupted | Return result-recovery error; do not automatically rerun business logic |

The last row is easily mishandled: "cannot build response" is different from "business logic never ran". If the refund record and ledger already exist, re-initiating the refund just to produce a new response introduces major risk.

Rebuilding from durable data is only permissible when that data suffices to guarantee the same outcome per contract. Snapshot repair or recovery must be strictly controlled and must never silently alter the meaning of a committed operation.

## 10. Replaying Errors and Indeterminate Outcomes

Avoid simplistic rules like "store all errors" or "store only 2xx responses". Evaluate whether the outcome is finalized and whether an effect may have occurred.

| Response Type or Scenario | Illustrative Policy |
|---|---|
| Malformed JSON, invalid key format | Reject before accepting operation; typically do not create an idempotency record |
| Unauthenticated or unauthorized | Reject per current context; do not replay sensitive stored responses |
| Rate limited before acceptance | Return limit error; do not treat as proof the operation finalized |
| Duplicate key with different fingerprint | Return conflict; keep original intent's outcome intact |
| Business rejection stored as final outcome | Replay the same rejection per contract |
| Infrastructure failure before effect, confirmed no commit | May permit execution retry with the same key per policy |
| Network or `5xx` error with unknown effect outcome | Look up durable state; preserve link to original operation |
| Committed success, but proxy returned an error to client | Replay success from committed data |

For instance, if the system stored a rejection "refund request not yet approved", retrying with the same key can keep returning that outcome even if someone approves it later. Users wishing to submit a new intent after conditions change must follow the product's allowed workflow instead of editing payloads under the same key.

HTTP codes generated by proxies or transport layers are not necessarily the business outcome stored by the server. Therefore, "the first response the client observed" is not always what the server must persist for replay. The source of truth is durable state and the operation contract.

## 11. Response Replay with Asynchronous Processing and External Systems

Suppose refunds are sent to a payment gateway. A typical internal transaction does not cover outbound HTTP calls, so storing the body and external effect in a single transaction like an internal wallet is impossible for the entire chain.

A common contract finalizes acceptance:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/refund-operations/rop_901
Cache-Control: no-store

{
  "operationId": "rop_901",
  "accepted": true,
  "statusUrl": "/v1/refund-operations/rop_901"
}
```

The server persists operation `rop_901`, the outbox job, and the acceptance result atomically in the internal transaction. Retries with the same key receive the same operation without spawning a new refund job. Clients query current status via `statusUrl`.

The outbound worker must use a stable identifier for the same operation, including a provider key if supported, respecting provider scope and retention limits. The outbox can redeliver; it does not automatically make the gateway execute only once.

If the external call outcome is unknown, do not replay a "refund succeeded" response merely because the request was accepted. Also never delete the key and dispatch a new command. Query, await callbacks, or reconcile to update job status.

Webhooks and result messages can also arrive duplicated or out of order. Result persistence must deduplicate and enforce valid state transitions. Never emit a new business-success event every time a client triggers a response replay.

## 12. Replay-Specific Security Risks

### 12.1. Cross-User or Cross-Tenant Leakage

Looking up solely by key string can fetch someone else's response. Scope must be constructed from trusted context while verifying access permissions on the referenced object. Key unpredictability does not turn a key into an authorization credential.

If staff member A loses access to a payment after executing a refund, knowing the old key must not let A keep retrieving sensitive receipts. If policy permits separate historical access, that permission must be explicitly checked too.

### 12.2. Replaying Expired Credentials or Access Grants

Never include tokens, session cookies, or short-lived signed URLs in automatically replayed snapshots. To re-grant document access, enforce current permission checks and issue fresh access credentials separately from the immutable receipt.

If a user's data-visibility scope narrowed since the first call, do not automatically replay the full old snapshot. Under a verbatim-snapshot contract, you may need to deny replay and offer a separate authorized lookup flow. If choosing to return a view filtered by current permissions, disclose that it is semantically the same outcome rather than a verbatim copy of the original response.

### 12.3. Cache Poisoning and Tampering with Finalized Outcomes

Never let clients supply responses, `Location` values, success statuses, or trusted fingerprints without server verification. Replay outcomes must originate solely from properly finalized server processing.

Duplicate keys with different content must never overwrite records. Write permissions to the idempotency store must be restricted as tightly as the underlying business data; altering a receipt can mislead systems or operators about what actually happened.

### 12.4. Abuse of the Store and Replay Path

Limit key lengths, stored request and response sizes, in-flight operation counts, key creation rates, and lookup frequencies. Replaying does not debit funds again, yet it can still overload databases or exhaust storage.

Do not log full sensitive bodies on every replay. Logs should capture the operation ID, processing branch, and appropriately protected trace identifiers. Never use unbounded keys directly as metric labels.

## 13. Response Versioning, Retention, and Recovery

### 13.1. Contract Versioning

A new deployment must not turn an old record into a new command execution merely because a serializer changed. Maintain compatibility to read snapshots still within the support window, or store immutable representations.

If an endpoint supports multiple versions or content types, decide whether retries must use the same representation contract. You can bind version to operation type or reject incompatible representation requests. Never take a body formatted under an old contract and label it with a new content type or version.

Never put a continuously changing build or deployment version into scope and implicitly treat old keys as unseen after each deploy. Business contract versions and running build versions are two different things.

### 13.2. Replay Expiration Does Not Mean Effect Expiration

Once a snapshot expires, the refund and ledger remain in effect. Never conclude "the body expired, so we can refund again".

A design may retain markers indicating an operation occurred and its business references longer than the response body. When full replay is no longer possible, the API responds per published policy—such as directing to operation lookup—without pretending a fresh execution just succeeded.

In the `rr_17` example, the business constraint "an approved refund request executes at most once" must persist independently of idempotency TTL. Across multiple valid refund requests, the invariant that total refunded amount never exceeds total captured amount must also withstand concurrent updates.

If a product permits multiple identical operations, do not use payload matching to permanently block future operations. Use proper intent IDs or business request IDs and clear late-retry policies.

### 13.3. Missing, Corrupted, or Partially Restored Data

If the snapshot is gone yet evidence proves the operation executed, return an unreplayable status or use a controlled recovery flow. Never fall back to invoking the business logic again.

Backups and restores must preserve consistency across the ledger, business records, and idempotency results. If the key store and effect database are restored to different points in time, "key not found" may not reflect reality. When unresolved, rely on business data and reconciliation before allowing re-execution.

## 14. Response Replay Test Matrix

Tests must inspect both responses and actual side-effect counts. Two bodies sharing the same `refundId` do not prove the server did not accidentally credit the wallet or call an external service again.

| Scenario | Response Assertion | Business & Security Assertion |
|---|---|---|
| Sequential retry with same scope, key, and fingerprint | Same receipt per contract | One refund, one corresponding wallet credit |
| Multiple requests with same key hitting multiple instances | Replay or in-progress status per contract | No two owners commit effects |
| Commit succeeds, initial response lost | Finalized outcome retrieved | No new refund or outbox event created |
| Same key, changed amount or payment ID | Conflict error; no success for new payload | Original outcome not overwritten |
| Access token refreshed, same authorized user | Same operation recognized | Token excluded from intent definition |
| Same key in a different tenant | Does not receive prior tenant's response | No cross-tenant data leakage |
| Caller loses permission after first call | Access error per policy | Stored sensitive body not returned |
| Business state changed after initial success | Replays original receipt per contract | Does not rerun initial execution's state-transition preconditions |
| Data-view permissions narrowed | Denies or returns authorized view per contract | Sensitive fields from old snapshot not leaked |
| Finalized business rejection stored | Replays exact rejection | Does not alter intent to retry |
| Missing or corrupted snapshot deserialization | Explicit error or recovery flow | Does not re-execute effect to rebuild response |
| New software version deployed | Reads supported old snapshots properly | Does not treat old keys as new due to build change |
| Snapshot expired while old operation remains | Responds per late-request policy | Invariants and business request ID still block duplicates |
| Original response held cookies or short-lived URLs | Does not replay stale credentials outside policy | Does not grant access violating current context |
| External job outcome unknown | Returns same operation ID or unknown state | Does not issue a new refund command with a different ID |

In the internal wallet example, verify total wallet credit equals 50,000 VND, only one refund is linked to `rr_17`, total refunded amount does not exceed captured funds, and replayed receipts point to the committed operation. Additionally, "refund succeeded" events must not be re-emitted merely because a replay occurred.

## 15. Self-Check Questions

1. Why is rebuilding a response by re-calling the refund function wrong even if the final response looks identical?
2. Which parts of an HTTP response should remain stable, and which belong to the current call?
3. Why must a stored snapshot still undergo authorization checks before being sent?
4. When a snapshot is missing but the refund already exists, may the server re-run the operation?
5. Does a replayed `202 Accepted` response prove an external effect has completed?
6. If the key matches but the amount differs, how must the original record be handled?
7. When deployments occur or TTLs expire, what continues preventing duplicate effects?

A complete replay design must answer three questions: is this genuinely the same intent, is the current caller authorized to receive this outcome, and how was the outcome finalized atomically with the effect? Only when these answers are clear does the replay branch help clients recover from network errors while keeping business rules intact.
