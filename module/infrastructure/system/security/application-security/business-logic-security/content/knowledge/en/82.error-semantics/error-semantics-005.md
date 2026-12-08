# Duplicate operation response

In the **Error Semantics** chapter, a duplicate operation response helps the client understand whether a command has already completed, is currently processing, has an undetermined outcome, or conflicts with an earlier request. This is a business logic security issue because a repeated request can issue additional refunds, consume promotions multiple times, or replay a step already completed in an approval workflow.

A proper response must go hand in hand with object-level authorization, invariants, a state machine, transactions, and server-side idempotency. Merely returning a “duplicate request” message cannot prevent repeated effects if state has already been updated twice.

This lesson focuses on classifying types of duplicates, designing responses, and defining safe recovery behavior. You must distinguish a single request submission from a business intent, and never treat a timeout as proof that a command was not executed.

## 1. Starting from a lost-response scenario

A user requests a partial refund for a transaction. The server commits the refund and persists the result, but the connection drops before the client receives the response. The user clicks again, or the application automatically resends the request.

If the server treats the resend as a new command, the system may issue an extra refund. If the server merely returns a generic error, the UI may display “failed” even though the first refund succeeded, prompting the user to keep trying.

The desired behavior is:

```text
First submission: execute one effect and store the outcome.
Resubmission of the same command: return the stored outcome, creating no new effect.
```

However, not every two similar-looking requests represent the same command. Two purchases of the same product or two transfers of the same amount can be two valid intents. The server needs an identity basis rather than inferring duplication merely from similar data or close timing.

## 2. Classify before choosing a response

| Situation | Meaning | Response direction |
| --- | --- | --- |
| Same idempotency key, same meaningful content, outcome completed | Replay of the same command | Return the old command's outcome under current permissions |
| Same key, different meaningful content | Command identity conflict | Reject the new payload; do not re-execute |
| Same key, command durably accepted but not yet finished | Command in progress | Return pending status and lookup reference |
| Different key, same business intent ID already protected by constraint | Duplicate at business level | Link to existing operation or return appropriate conflict |
| Different key, identical payload, no basis for same intent | May be two independent commands | Do not auto-merge solely because payloads match |
| Not yet reconciled whether old command committed | Undetermined outcome | Do not declare failure or advise minting a new key |

“Duplicate” is not a single execution state. A duplicate operation may reference a command that succeeded, is running, or has an unknown outcome. Responses must express that distinction.

HTTP status alone also does not explain everything. An API may return a success response for a completed replay, an accepted status for pending work, and a conflict code for same key with different payload. Do not collapse all of them into a generic 409 error and leave the client guessing.

## 3. Defining the right idempotency scope

### 3.1. A key identifies a command, not access rights

An illustrative key scope is:

```text
IdempotencyNamespace = (
    trustedTenantId,
    authenticatedPrincipalId,
    idempotencyKey
)
```

`trustedTenantId` and `authenticatedPrincipalId` must be resolved by the server from the authenticated context. Never take them verbatim from the request body. The same key string across two tenants must never leak one tenant's receipt to the other.

Principal identity should be stable for the same actor under the system's model—not tied by default to a short-lived access token. For a service acting on behalf of a user, clearly distinguish service identity, delegator, and scope; an arbitrary `requesterId` field is not sufficient to establish trusted context.

Knowing a key does not grant permission to read the outcome. Before returning a replay, the server must still check current permissions on the command, target object, and disclosed fields.

### 3.2. Comparing the fingerprint of command intent

The server can store a fingerprint computed from a canonical representation:

```text
fingerprint = digest(canonicalize(
    operationType,
    targetResource,
    businessIntentId if present,
    amountMinorUnits,
    currency,
    expectedVersion if part of command contract,
    business-relevant parameters
))
```

Cover every field capable of altering command semantics: target object, recipient, scope, amount, operation type, expected version, and related conditions. Do not hash just a convenient subset of the body.

Canonicalization requires explicit rules:

- JSON property ordering must not make two equivalent commands appear different.
- Default values and omitted fields must be interpreted under the same command schema.
- Monetary amounts must use the system's exact numeric representation, avoiding floating-point inaccuracy when testing equivalence.
- Do not arbitrarily sort arrays if element order has business meaning.
- Do not include per-attempt generated correlation IDs or timestamps in the fingerprint.

A digest supports comparing bound content; it does not grant permissions, replace unique constraints, or prove a command committed.

## 4. A successful replay response must clearly be the old command's outcome

Suppose a refund command succeeded. The response to a resubmission could be:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
```

```json
{
  "operationId": "op-refund-71",
  "operationState": "SUCCEEDED",
  "delivery": "REPLAYED",
  "result": {
    "code": "REFUND_COMPLETED",
    "refundId": "refund-482",
    "amountMinorUnits": 50000,
    "currency": "VND",
    "paymentVersionAtCompletion": 8
  },
  "correlationId": "srv-corr-retry-02"
}
```

Field names and values here form an illustrative contract. Preserve three distinct pieces of information:

| Information | Example | Meaning |
| --- | --- | --- |
| Command identifier | `operationId` | The same command across submissions |
| Execution outcome | `operationState = SUCCEEDED` | That command succeeded per the stored result |
| How this request was served | `delivery = REPLAYED` | This request created no new side effect |

In this example, the API may return 201 when creating the refund resource initially and 200 on replay. Another API might keep the original status. What must be documented is consistent semantics; the client must recognize the success outcome of the same command instead of treating a replay as a failure needing retry.

### 4.1. A receipt is not a current snapshot

`paymentVersionAtCompletion = 8` describes when the command completed. The transaction may have changed since then. Do not replace this field with the current version and present it as if it were the command's original result.

If the client needs the remaining refundable amount or latest status, it must read the current snapshot via an authorized API. Possessing an old success receipt does not allow bypassing current limits.

### 4.2. Do not blindly replay the entire raw HTTP response

Persisting a stable business result does not mean copying every byte and header of the old response. Elements that must be re-evaluated for the current request include:

- Correlation IDs or request-tracking metadata.
- Cookies, authentication headers, and session-bound data.
- Temporary download URLs or time-limited details.
- Fields filtered by current permissions.
- Wait or retry guidance dependent on current state.

Store a receipt or result projection designed for replay, then construct a safe response. Do not turn the idempotency store into a vault for tokens, one-time secrets, or unnecessary sensitive payloads.

A new correlation ID ties to the current retry attempt, while `operationId` preserves the link to the original command. Do not reuse the old correlation ID in a way that misleads observability into treating two requests as a single attempt.

## 5. Same key with a different payload is a conflict

If a key was bound to refunding 50,000 on transaction A, a request reusing the key to refund 100,000 or target transaction B is not an equivalent replay.

An illustrative response:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json
Cache-Control: no-store
```

```json
{
  "code": "IDEMPOTENCY_KEY_CONFLICT",
  "message": "The request key does not match the bound payload.",
  "requestOutcome": "REJECTED",
  "recovery": {
    "action": "CHECK_ORIGINAL_OPERATION",
    "automaticRetry": false
  },
  "correlationId": "srv-corr-conflict-03"
}
```

You do not need to return the entire original payload to explain the conflict. The response also does not claim the original command was not executed. It only refuses to bind the existing identifier to new content.

Never automatically advise “change the key and resend.” The original command may have completed; a new key can create an additional effect. The client must inspect the old command and generate a new key only when the user truly has a valid new intent per business rules.

If the old outcome is outside current permissions, the response must maintain a safe public projection. A key conflict is no reason to disclose the recipient, amount, tenant, or resource of an earlier command.

## 6. Commands in progress and undetermined outcomes

### 6.1. Return pending only when the command is known to be accepted

An async job that was durably persisted can return:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store
```

```json
{
  "operationId": "op-export-29",
  "operationState": "PROCESSING",
  "delivery": "EXISTING",
  "recovery": {
    "action": "CHECK_OPERATION_STATUS",
    "automaticRetry": false
  },
  "correlationId": "srv-corr-pending-04"
}
```

This state means the system knows a command was accepted and has no final outcome yet. Retrying does not spawn a new job. The client can poll status at the cadence and limits published by the API; not resending the command automatically does not forbid tracking progress.

The status endpoint must check tenant, actor, and permissions on the operation. An unpredictable operation ID does not replace authorization.

### 6.2. Do not turn lock wait timeouts into definitive proof

In synchronous designs, a receipt may be written in the same transaction as business mutations. Before the first transaction commits, a second request may block on a unique constraint and cannot yet read a committed receipt.

If it times out waiting, do not fabricate a `PROCESSING` status or operation ID the system has no basis to publish. You may need to report that the current outcome is undetermined and ask the client to check or retry with the same key per contract.

The first transaction might also have just committed or rolled back right as the second request timed out. Reconcile from an authoritative source before asserting a final outcome.

### 6.3. Unknown is not failed

Dropping a connection during commit or after sending an external instruction can lead to:

```text
operationState = UNKNOWN
recovery.action = CHECK_OPERATION_STATUS
```

Do not turn this into `FAILED_NOT_APPLIED` merely because no response was received. The client must not mint a new key to bypass this ambiguity.

If the client does not yet know an operation ID, the API must provide a lookup path or allow safe resending with the same key and payload within supported bounds. Never let one lost response force the client to guess and emit another unrelated command.

## 7. Different key, duplicate business intent

Idempotency keys protect against resending the same command identifier. An attacker can still send many different keys. Therefore, independent business identifiers and invariants are required where needed.

For example, an approved refund request carries a workflow-managed `refundIntentId`. You can enforce:

```text
UNIQUE (tenantId, paymentId, refundIntentId)

Total applied refund amount
    <= refundable amount of the transaction
```

Unique intent prevents executing the same intent twice even if the client swaps keys. The total-amount invariant prevents a user from creating multiple distinct intents to exceed the permitted refundable amount.

Do not use `paymentId` alone as the unique key if business rules allow multiple partial refunds. Keys must accurately reflect which intents may repeat and which may not.

Also never trust a client-generated `refundIntentId` as proof of a newly approved request. The server must verify the intent, target object, amount, and corresponding approval state.

### 7.1. Respond according to true equivalence

If a new key points to the exact same already completed intent, under current permissions, the system can return:

```text
operationState = SUCCEEDED
delivery = ALREADY_COMPLETED
operationId = operation that executed that intent
```

If the same intent has conflicting business parameters, return a conflict rather than copying the result as an equivalent replay.

The `ALREADY_COMPLETED` response denotes business-level duplication; `REPLAYED` in the illustrative contract denotes replaying the same key and fingerprint. Distinguishing them helps clients and operators see which control prevented duplication.

For two requests with different keys, same amount, and same recipient but no basis for sharing an intent, do not auto-deduplicate them using an arbitrary time window. That can drop legitimate operations. The system still applies permissions, limits, state, and invariants to each command.

## 8. Transactions must match what the response asserts

### 8.1. Synchronous design in a single database

Logical records can include:

| Component | Role |
| --- | --- |
| Receipt | Binds namespace, key, fingerprint, operation ID, and outcome |
| Business state | Transaction, total refunded amount, object version |
| Business event | Records the applied change |
| Outbox | Records intent to publish messages after commit |

On the success path, receipt, business mutation, event, and outbox must commit together if they fall within this transaction scope. Never update the transaction first and save the receipt in a separate transaction: crashing in between leaves retries unaware the effect occurred.

An illustrative algorithm:

```text
handle(command, trustedContext):
    namespace = resolveTrustedNamespace(trustedContext, command.key)
    normalized = normalizeCommand(command)
    fingerprint = fingerprintOf(normalized)

    authorizeCurrentAccess(trustedContext, normalized.target)

    result = withinTransaction:
        claim = claimUniqueReceipt(namespace, fingerprint)

        if claim.hasExistingCompletedReceipt:
            require claim.fingerprint == fingerprint
            authorizeCurrentResultAccess(trustedContext, claim.receipt)
            return replayProjection(claim.receipt)

        lockBusinessResource(normalized.target)
        checkCurrentPermissionsAndBusinessRules(normalized)
        checkExpectedVersion(normalized)
        enforceBusinessIntentUniqueness(normalized)

        applied = applyBusinessChange(normalized)
        insertBusinessEvent(applied)
        completeReceipt(claim, applied)
        insertOutbox(applied)
        return newResultProjection(applied)

    return result only after commit is confirmed
```

`claimUniqueReceipt` is an abstract step that must rely on a database unique constraint—not an unprotected `if not exists` followed by an insert. If two requests arrive with the same key, at most one executes as a new command.

How insert conflicts are handled depends on the transaction mechanism in use. Never catch a unique-constraint failure and continue running inside a transaction already marked for rollback. Use a valid handling path, potentially re-reading in a healthy transaction and fully verifying both fingerprint and permissions.

Do not map every unique-constraint error to “already executed.” The error could belong to another constraint or indicate bad data. Identify the exact constraint, read the corresponding operation under current permissions, and verify semantics before returning an old outcome.

### 8.2. Receipts must be checked before re-applying new-execution-only preconditions

A successful command can make its own request's expected version stale. If a retry checks the version before looking up the receipt, the system may return a conflict even though the command already succeeded once.

Distinguish current-permission checks from new-execution preconditions. Permission checks must never be skipped; meanwhile, state transitions, expected version, and effect limits apply when deciding to execute a new command, not to mask a valid replay's outcome.

The illustrative design above focuses on storing success receipts. If a rejection rolls back the entire transaction, any new receipt written inside that transaction also rolls back. If you wish to retain fingerprints or rejection outcomes across rollbacks, design a durable command ledger and publish its semantics; do not assume they persist automatically.

### 8.3. Success records are valid only after commit

If the framework commits after the business method returns, the response-building layer must observe commit failures. Never send success or increment completed refund totals merely because code reached the final line of the method.

If the commit outcome is undetermined, do not return a rejection claiming not applied. The response must route to the appropriate reconciliation branch.

## 9. Asynchronous design and external side effects

For background jobs, you can persist the operation in pending status, key binding, and outbox within a single transaction before returning the response. Afterward, a worker processes the stored operation.

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PROCESSING: Worker legitimately claims work
    PROCESSING --> SUCCEEDED: Verified completion
    PROCESSING --> REJECTED: Preconditions unmet, no effect applied
    PROCESSING --> RECONCILING: Effect outcome unclear
    RECONCILING --> SUCCEEDED: Reconciliation confirms success
    RECONCILING --> FAILED_NOT_APPLIED: Reconciliation confirms not applied
```

This is an illustrative model. `REJECTED` or `FAILED_NOT_APPLIED` is valid only when backed by evidence of no business effect within that scope. If side effects occurred and compensation is needed, the model must represent that workflow explicitly.

Workers may receive duplicate messages. Operation state, version, and claim ownership must prevent two workers from both producing side effects. If leases are used, an expired lease does not prove the old worker stopped; you need coordination and fencing actually enforced at the side-effect target where applicable.

For external systems:

- Keep the external operation identifier stable for the same operation.
- Use the external system's deduplication and lookup capabilities where available, per its real contract.
- If it is unknown whether an earlier send produced an effect, reconcile before creating a new intent.
- Do not assume an internal database row lock automatically prevents duplicate external side effects.

An outbox prevents losing message-publishing intent between the database and publisher. It does not by itself guarantee each message is published or delivered once. Consumers must deduplicate and enforce their own invariants; API responses must reflect actual completion levels.

## 10. Retention periods and current permissions govern replayability

### 10.1. Body expiration does not authorize re-execution

A system may not keep full responses forever. Yet purging all key traces too soon can make an old request look new and get executed again.

Explicitly define:

- The supported retry window.
- Retention lifetime for keys, fingerprints, operation IDs, and outcome references.
- Whether business intent constraints remain enforced after receipt bodies are purged.
- What to return when a key is known to have passed its result-serving window.
- How the client reconciles when full replay is no longer available.

You can retain a compact record of used keys to block re-execution even after pruning detailed result payloads, if aligned with storage requirements. Once all traces are purged, the system cannot tell whether an absent key is brand new or an old purged key.

Therefore, never promise to always return `IDEMPOTENCY_WINDOW_EXPIRED` when distinguishing data no longer exists. Document guarantee limits clearly alongside required invariants and business identifiers.

### 10.2. A receipt is not a permanent permission cache

Suppose a user had permission to create an export request but later loses audit-viewing permission. Retrying the same key must not return the file or data outside current permissions merely because a receipt exists.

The business result may still exist without needing re-execution, while the public projection of the retry is denied or restricted. Never turn lack of current permission into a reason to re-run the operation under another identifier.

Expired download URLs may need re-issuance behind a fresh authorization check. Never cache and blindly replay old URLs, nor loosen permissions just to make replays look identical to the initial response.

## 11. Which states guide client recovery?

| Observed outcome | Appropriate client behavior |
| --- | --- |
| `SUCCEEDED` and `REPLAYED` | Display the outcome for the same operation; create no further effects |
| `SUCCEEDED` and `ALREADY_COMPLETED` | Link to the executed intent; do not repeat the operation |
| Confirmed `PENDING` or `PROCESSING` | Track the operation per contract; do not create a new job |
| `UNKNOWN` or `RECONCILING` | Query or retry with the same identifier per guidance; do not change keys to re-run |
| Key and payload conflict | Inspect key-to-command mapping; do not auto-modify to bypass the error |
| Confirmed `FAILED_NOT_APPLIED` | Recover per command retry policy while preserving permissions and invariants |
| Denied under current permissions | Do not use old receipts or download paths to bypass controls |

Clients should keep keys stable for the same intent within the contract scope. If the user changes target object, amount, or intent, evaluate whether it is a new command; never reuse an already bound key.

Conversely, clients should not generate a new key on every retry after a timeout. A genuinely new operation must remain distinct from an old operation with an unknown outcome.

Disabling submit buttons improves UX but does not replace server protection. Users can open multiple tabs, clients can retry automatically, and attackers can call the API directly.

Also correlate responses to the exact submission attempt and operation. A late “processing” response must not erase an already confirmed success state in the UI for the same operation.

## 12. Testing responses and concurrent side effects

| Scenario | Response expectation | What must be verified |
| --- | --- | --- |
| Same key, same payload after success | Replays same operation's outcome | No extra side effects, business events, or new-execution outbox entries |
| Concurrent requests with same key | Responses converge on one operation or valid pending state | At most one side effect per design |
| Same key, altered amount or recipient | Payload conflict | Altered content is not executed |
| Same key, different JSON property order, same semantics | No false conflict | Canonicalization matches schema |
| Array order changed where meaningful | Not falsely treated as equivalent | Fingerprint protects exact command semantics |
| Different key, same already-completed intent | Already-completed outcome or conflict per contract | Unique intent and invariants prevent duplication |
| Different key, identical payload, two valid intents | Not merged without basis | System processes each intent within permitted limits |
| Client swaps keys to exceed refund limit | Rejected by invariant if exceeding rights or limit | Total refunded amount does not exceed permitted total |
| Timeout before commit outcome is known | Unknown or post-reconciliation outcome | No unfounded not-applied claim |
| Commit completes, response lost | Retry locates stored outcome | No second effect created |
| Confirmed transaction rollback | Response reflects known state | No partial changes or fake success receipts left |
| Waiting on unique constraint times out | Do not fabricate receipt or operation ID | Concurrent outcome reconciled per contract |
| Unique error on a different constraint | Do not return a false replay | Accurate cause identified; data errors not masked |
| Worker receives duplicate message | Consistent operation state | No repeated external effects from duplicate processing |
| Permissions revoked before retry | Out-of-scope old data not returned | Current permissions enforced on replay path |
| Identical key in another tenant | No cross-tenant receipt leak | Namespaces and queries preserve boundaries |
| Receipt body expired while key still protected | Response matches documented replay limits | Not re-executed merely because body was purged |
| Old response contains expired URL or cookie | Not replayed blindly | Dynamic fields rebuilt with appropriate authorization |
| Receipt from old version after object mutated | Old command outcome clearly marked | Receipt not presented as current snapshot |

For concurrency tests, use synchronization barriers so requests contend on the initial condition together. Count business operations, events, receipts, and outbox entries; checking HTTP statuses alone does not prove absence of duplicate effects.

For fault tests, inject failures before commit, while commit outcome is unknown, and after commit before sending the response. With external systems, also test lost responses after external acceptance. These boundaries require distinct responses.

Authorization tests must cover execution, status lookup, replay, and result-download endpoints alike. A well-protected operation-creation API can still suffer privilege escalation through its receipt-reading endpoint.

## 13. Completion criteria for a duplicate operation contract

A design should clearly answer:

- What basis establishes two requests as the same command or same business intent?
- How are keys bound to tenant, principal, and fingerprint?
- How do successful replays, payload conflicts, in-progress states, and unknown outcomes differ?
- Within what scope do receipts, business state, and events commit together?
- Does changing keys remain blocked by unique intents, state machines, and invariants?
- Are current permissions checked when returning old results and opening artifacts?
- When retention expires or connectivity drops, can the client reconcile without creating a new effect?

A duplicate operation response should let the client continue a single existing intent properly while preserving the ability to reject a different intent or an unauthorized call. Response correctness depends on the same data constraints and execution mechanisms protecting the business logic.
