# Business rejection response

In the **Error Semantics** chapter, a business rejection response describes a request that the system understood but does not allow to execute because of permissions or business rules. For example: insufficient approvals to confirm an order, a price sent from the client that does not match a valid quote, an object already in a terminal state, or the same idempotency key reused with a different payload.

This is part of business logic security. An ambiguous response can cause the client to resend an already executed command, bypass an approval step on its own, or disclose information about an object outside its authorization scope. A semantically clear response must go hand in hand with object-level authorization, a state machine, transactions, and proper server-side idempotency.

This lesson focuses on the response contract: what the system knows for certain, what it is allowed to disclose, and what the client should do next. A well-written error message does not replace invariant enforcement.

## 1. Business rejection is an intentional outcome

Suppose the `CONFIRM_ORDER` command is only valid when:

```text
actor is authorized to confirm the specific order
AND order belongs to the right tenant
AND order.state == APPROVED
AND order.version == command.expectedVersion
AND the quote is accepted by the server
```

If the order has not yet been approved, the system must block confirmation. This is an expected outcome of the business model—not necessarily a software bug, nor does it by itself prove an attack.

A good rejection response should help an authorized caller understand which condition has not been met, within the bounds of permissible disclosure. It should not put the client in a position of having to guess whether the order has already been confirmed.

Two questions must be distinguished:

- **How was the current request handled?** Rejected, replayed with a previous result, accepted for processing, or completed successfully.
- **Has the business command produced an effect?** Not applied, committed, in progress, or undetermined.

These two questions do not always have the same answer. A user may be denied permission to read back a result because their access was just revoked, while the corresponding command was already executed earlier. Do not infer from “the current request was rejected” that “that command was never executed.”

## 2. Distinguishing rejection, technical failure, and undetermined outcome

| Situation | What the system knows | Response semantics to preserve |
| --- | --- | --- |
| Missing approval, blocked before being applied | Rules do not allow the command at check time | Business rejection |
| Insufficient permissions on the object | This access attempt is not permitted | Access denial; do not disclose extra out-of-scope state |
| Database error with confirmed rollback, no external side effects | This execution attempt produced no committed business effect | Technical failure with known execution state |
| Connection lost right at commit, not yet reconciled | The transaction may or may not have committed | Execution outcome is undetermined |
| External payment instruction sent without receiving a result | External side effects may have occurred | Undetermined or reconciling; do not claim not applied |
| Job persisted and scheduled to run in the background | The system accepted it, no final outcome yet | In progress, not final business success |
| Retry returns the success receipt of the same command | That command already completed per the receipt | Replay result, do not re-execute |

A timeout does not prove a rollback. A connection exception also does not always tell whether a transaction committed. Only return a “not applied” status when there is evidence from the execution boundary and the side effects within the command's scope.

Similarly, “unable to evaluate permissions because the authorization service failed” is different from “policy determined this actor lacks permission.” Both may cause the operation to be blocked, but they need distinct internal codes and traces so clients, operators, and alerting systems do not misinterpret the cause.

## 3. Designing a structured response contract

A response should have a small, stable set of server-generated fields. The example below is for a caller who already has permission to view the order's approval status:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json
Cache-Control: no-store
```

```json
{
  "code": "ORDER_APPROVAL_REQUIRED",
  "message": "The order must be approved before confirmation.",
  "requestOutcome": "REJECTED",
  "operationState": "NOT_APPLIED",
  "recovery": {
    "action": "REFRESH_STATE",
    "automaticRetry": false
  },
  "correlationId": "srv-corr-7f2a"
}
```

This is an illustrative contract for an API, not a mandatory format for every system. What matters is that fields do not contradict one another and preserve their documented semantics.

| Field | Role | Design constraint |
| --- | --- | --- |
| `code` | Machine-readable code for client branching | Semantically stable; not derived from dynamic exception names |
| `message` | Human-readable message | Localizable; not the sole basis for programmatic decisions |
| `requestOutcome` | Outcome of handling this request attempt | Do not conflate with the command's execution history |
| `operationState` | Execution state if known and allowed to be disclosed | May be omitted when evidence or permission is lacking |
| `recovery` | Supported next handling guidance | Guidance only; does not grant permission or bypass guards |
| `correlationId` | Reference to support investigation | Contains no secrets; does not replace log access permissions |
| `operationId` if present | Look up an in-progress or unresolved command | Must enforce authorization on lookup |
| `details` if needed | Details specific to the error code | Allowlisted fields; do not serialize arbitrary internal data |

### 3.1. Error codes are part of the business contract

Examples of stable codes:

```text
ORDER_APPROVAL_REQUIRED
ORDER_STATE_CONFLICT
OBJECT_VERSION_CONFLICT
QUOTE_NOT_ACCEPTED
IDEMPOTENCY_PAYLOAD_CONFLICT
RESOURCE_UNAVAILABLE
EXECUTION_STATE_UNKNOWN
DEPENDENCY_UNAVAILABLE
```

A code should express semantics clear enough for the client to choose a recovery behavior. Do not use a single `BUSINESS_ERROR` code for every case if different cases require different handling.

Conversely, do not build codes by concatenating order IDs, tenants, or exception messages. Those values make codes unstable and can leak data. Permitted details, if needed, belong in a separate controlled structure.

### 3.2. Execution state appears only when backed by evidence

`operationState = NOT_APPLIED` is a commitment about the scope of business impact of the command in question. It does not mean the system skips writing a security log, incrementing counters, or updating anti-abuse rate limits.

For authorization errors, the response may return only:

```json
{
  "code": "RESOURCE_UNAVAILABLE",
  "message": "Unable to perform the request on this resource.",
  "requestOutcome": "REJECTED",
  "recovery": {
    "action": "NONE",
    "automaticRetry": false
  },
  "correlationId": "srv-corr-82d1"
}
```

There is no `operationState` here: the caller must not infer whether a previous command succeeded, failed, or exists. The response only states that the current request could not be performed under existing access rights.

If the state is `UNKNOWN`, state it explicitly per the contract rather than ambiguously omitting the field and expecting the client to guess. Omitting it for authorization reasons versus knowing that the outcome is undetermined may require different public projections.

## 4. Choosing HTTP status by semantics, without inferring outcome from status alone

HTTP status supports classification at the protocol layer; business codes and execution state add detail. For example, a project might choose:

| Situation group | Illustrative status | What the contract must preserve |
| --- | --- | --- |
| Malformed request or basic input validation failure | 400 | Do not confuse with a fully evaluated business command |
| Authentication required per the API's mechanism | 401 | Fully comply with the authentication contract; do not substitute an arbitrary business code |
| Not authorized to perform the action | 403 | Do not return extra details about out-of-scope objects |
| Non-existent or existence hidden by contract | 404 | Apply resource disclosure policy consistently |
| State, version, or idempotency payload conflict | 409 | Client needs to resolve the conflict, not merely resend verbatim indefinitely |
| Structurally valid input failing rules classified by the API in this group | 422 | Business code explains the rejected condition |
| Request rate limit exceeded | 429 | Do not assume all business limits are rate limits |
| Dependency or infrastructure unavailable | Appropriate 5xx | Do not infer that the command was not executed |
| Accepted for asynchronous processing | 202 | Do not assert that the business outcome already succeeded |

This table is an illustrative choice, not a rule that all business rejections must use 409 or 422. Choose a consistent mapping for the specific API and uphold the requirements of the corresponding protocol.

Do not return a response that looks like success when the effect was rejected, unless the API has an explicit fine-grained result contract such as a batch endpoint. Clients and intermediaries should not have to parse the `message` string to know whether the request succeeded.

A 5xx code alone is also not enough to enable safe retries. You must consider the execution state and the idempotency mechanism of the command itself. Simply configuring “on server error, change the key and retry” can create duplicate payments or refunds.

## 5. Grounding invariants and transactions in response meaning

Consider an order confirmation command. For `ORDER_APPROVAL_REQUIRED` to truly mean that confirmation was not applied, the execution flow can be designed as follows:

1. Authenticate the actor, validate basic input, and resolve the tenant from trusted context.
2. Begin a transaction; locate and lock the right order within the tenant, or use an equivalent version-control mechanism.
3. Enforce object-level authorization before disclosing state details.
4. Check idempotency per contract, expected version, approval, state, and valid quote.
5. If a rejection condition applies, make no confirmation change; roll back all business changes from the attempt that must be rolled back.
6. If valid, update state, record the event, and store the success receipt in the same transaction.
7. If external work must be dispatched, write to the outbox in the same transaction; process only after commit.
8. Construct the success response only after commit is confirmed.

Rules are not just about the ordering of lines of code. If state is read first, another transaction mutates it, and the command still executes based on the stale read, the response may no longer be accurate. Locks, expected version, and conditional updates must protect the actual decision boundary.

For quotes, the server must determine valid prices from its own data and rules. Do not accept an arbitrary client price and only return an error if someone spots an anomaly. Likewise, an `approved = true` field in the body does not replace a controlled approval record.

### 5.1. Avoid producing side effects before knowing whether the action is allowed

A dangerous flow is calling the payment provider first, then checking approval afterward and returning `NOT_APPLIED` because the order was not approved. A local transaction rollback does not claw back money already accepted by an external system.

Pre-checkable conditions must be checked before producing side effects. For multi-system workflows, you need durable command state, anti-duplication identifiers, and an appropriate reconciliation or compensation protocol.

If partial effects have occurred and compensation is underway, do not describe the situation as a simple unapplied rejection. The client needs to see the appropriate workflow state, such as in progress or reconciling per the contract. Only declare compensation complete once there is evidence.

### 5.2. Atomic and partial must be distinguished

A rejected atomic command must not leave behind partial business changes from that same command. If a batch endpoint allows per-item outcomes, the response must clearly represent both item-level and overall outcomes.

Do not return `NOT_APPLIED` for the entire batch when three items committed and two were rejected. Each item needs an identifier, status, and appropriate recovery guidance. If the batch is defined as atomic, the entire batch must roll back in accordance with that design.

## 6. Mapping errors outside the execution boundary

The pseudocode below illustrates the responsibilities of the response-building layer:

```text
handleRequest(input, trustedContext):
    try:
        result = commandService.executeAndCompleteTransaction(
            input, trustedContext
        )
        return successOrReplayProjection(result, trustedContext)

    catch BusinessRejection rejection:
        if not rejection.hasKnownExecutionState:
            return unresolvedProjection(rejection, trustedContext)

        return safeBusinessRejectionProjection(
            rejection.code,
            rejection.knownExecutionState,
            trustedContext
        )

    catch CommitOutcomeUnknown unknown:
        return unresolvedProjection(unknown, trustedContext)

    catch TechnicalFailure failure:
        return safeTechnicalFailureProjection(
            failure.knownExecutionStateIfAny,
            trustedContext
        )
```

This is an illustrative algorithm, not complete Java code. Several points require attention during implementation:

- `executeAndCompleteTransaction` returns success only after the actual commit boundary. If proxy-based transactions are used, the response-building layer must observe commit errors that occur after the business method returns.
- Do not map every exception to `BUSINESS_REJECTED`. Programming errors, dependency failures, and unknown commit outcomes need separate branches.
- Do not use `exception.getMessage()` as the public body. Internal messages can contain SQL, stack traces, service names, or other objects' data.
- The list of public codes, message templates, and detail fields should be managed by the server. Unrecognized codes must fall back to a safe response accompanied by an appropriate investigation trace.
- Whether rollback is confirmed must come from the execution mechanism, not a flag the client is allowed to send.

A centralized error handler keeps responses consistent, but it must not become a place that guesses business semantics from exception text. Rules should produce structured domain outcomes or errors; the boundary layer only publishes permitted projections.

## 7. Do not let error responses become an information-probing channel

Someone without permission to view an order should not receive a message like “order pending approval by team lead A, value 800 million.” Even though the operation was blocked, data was still leaked.

Ordering and detail level must follow the disclosure policy:

```text
If not authorized to know the resource exists:
    return a public projection that does not reveal existence or state
If allowed to view the resource but not perform the action:
    return a reason within the permitted scope
If allowed to perform the action but business conditions are not met:
    return the appropriate code and recovery guidance
```

You must control all of the following:

- Error codes, messages, and field-level details.
- Current version, balance, price, limits, and approval conditions.
- Approver names, document IDs, evidence paths, and related objects.
- Headers, response schemas, and metadata that may differ between existing and non-existent resources.
- Logs or support links referenced by the response.

External responses can use generic codes while internal logs store specific reasons for authorized investigators. However, log read permissions must be protected; moving sensitive data from responses into logs does not solve the problem if logs are open to everyone.

Measures such as rate limiting and resource-enumeration detection can supplement this. Do not promise that simply using the same message eliminates all timing or behavioral inference channels.

## 8. Recovery guidance must be safe and actionable

Instead of a contextless `retryable` flag, use a finite set of recovery actions:

| Illustrative recovery action | Meaning | What the client must not do on its own |
| --- | --- | --- |
| `REFRESH_STATE` | Re-read data under current permissions | Do not modify state on its own to bypass guards |
| `REFRESH_AND_REVIEW` | Read the latest version and ask the user to review intent | Do not automatically increment expected version and resend a sensitive operation |
| `REQUEST_APPROVAL` | Go through the approval workflow if the actor has permission | Do not attach an approved flag to the request itself |
| `REFRESH_QUOTE` | Fetch a fresh quote and re-confirm if needed | Do not accept arbitrary prices on the user's behalf |
| `CHECK_OPERATION_STATUS` | Look up a command that already has an identifier | Do not change the idempotency key to re-execute while the outcome is ambiguous |
| `RETRY_SAME_COMMAND` | Retry the same command under documented conditions | Do not alter the payload or create additional payment intents |
| `NONE` | No automatic action is supported | Do not loop the request indefinitely |

Only advertise `REQUEST_APPROVAL` if the caller is allowed to know about and use that workflow. A recovery action is not an authorization token. The server must still re-verify permissions, state, version, and invariants when the next request arrives.

For technical failures known to be safe to retry, the contract can allow resending the same key and payload with backoff and a retry limit. Do not infer this solely from a “transient error” label. You must know how the command handles idempotency and to what extent effects have been determined.

For state-based rejections, the exact same request will typically not become valid simply by waiting a few milliseconds. Re-reading state and re-confirming intent may be a prerequisite before creating a new command.

## 9. Idempotency and rejection responses

### 9.1. Same key, different payload is a conflict

Suppose key `K1` was bound to a command to refund 100 currency units for transaction A. The client resends `K1` but changes it to 200 or switches to transaction B. The system must handle this per the idempotency conflict contract, not treat it as an equivalent retry.

An `IDEMPOTENCY_PAYLOAD_CONFLICT` response should not return the entire original payload. The caller must be authenticated and authorized before receiving metadata of the stored command. Key scoping must prevent cross-talk between unrelated tenants or actors.

Messages should not unconditionally advise “change the key and resend.” If the original command may have committed, doing so can create duplicate effects. First, determine the outcome of the old command and whether the new intent is genuinely independent.

### 9.2. An old receipt does not describe current object state

A confirmation command succeeded at version 12. Later, the order transitions to another state. Retrying the old command may return the success receipt of that specific command—not a new confirmation, nor does it mean the order is still at version 12.

Clients must distinguish command outcome information from the current snapshot. To display current state, read via the appropriate API under current permissions.

### 9.3. Explicitly document whether rejection results are stored

Two contracts can lead to different behavior after business conditions change:

- **Store the rejection as a final command outcome:** retrying with the same key and payload may return the stored rejection. After a rejection confirmed not to have been applied, the user may need to create a new intent per product rules.
- **Allow re-evaluating certain state-dependent rejections:** once approval is granted, the same command may be re-evaluated. Conditions, fingerprint binding, expiration, and concurrency handling must be clearly specified.

Do not mix the two approaches randomly across endpoints. If storing rejection receipts, design durable persistence across business rollbacks and do not confuse them with success receipts. If not storing them or not retaining key bindings after rejection, publish the guarantee boundaries for recognizing previously rejected payloads.

Whichever approach is used, every access to a result must still check current permissions. A past rejection or approval does not become a permanent privilege for the caller.

## 10. When outcomes are undetermined or in progress

Suppose the server sent a payment request to an external system and then lost connectivity before learning the outcome. A safe response for an authorized caller might be structured as:

```json
{
  "code": "EXECUTION_STATE_UNKNOWN",
  "message": "The outcome of the command could not be determined. Check status before submitting a new command.",
  "requestOutcome": "UNRESOLVED",
  "operationState": "UNKNOWN",
  "operationId": "op-4c7e",
  "recovery": {
    "action": "CHECK_OPERATION_STATUS",
    "automaticRetry": false
  },
  "correlationId": "srv-corr-b302"
}
```

Only provide `operationId` when the system has a reference durable enough to look up. The status endpoint must verify tenant, actor, and permissions on the command; knowing the command ID is not enough to read the outcome.

If work was clearly accepted and is still running, the response should indicate a pending state along with a suitable tracking mechanism. Do not use “in progress” to mask the fact that the system actually does not know whether the command exists or was accepted.

Lookups may continue returning an unknown state until reconciliation finishes. Clients should not treat “no result yet in the projection” as “definitely not executed,” especially when state projections update asynchronously.

In workflows with compensation, distinguish compensating from having restored state per commitment. A final rejection response must not erase the trace that external side effects previously occurred.

## 11. Client behavior and observability

### 11.1. Clients branch on codes and states, not prose

Human-readable messages may be reworded for clarity without changing error code semantics. Clients should branch on `code`, `requestOutcome`, and documented fields—not check whether the message contains the word “approval.”

Behaviors to avoid:

- Automatically altering price, limits, or approval flags and resending to get past an error.
- Automatically incrementing expected version without reading and reviewing the new state.
- Changing the idempotency key on every timeout.
- Assuming a disabled button is sufficient to prevent duplicate submissions.
- Clearing the current success state just because a late response from an older request arrives.

The UI should correlate responses with the exact user action and command. If responses arrive out of order, prevent an older attempt's error from overwriting a newer outcome. When an outcome is unknown, display a pending-check status rather than inviting the user to click pay again.

### 11.2. Record enough investigation data without duplicating sensitive data

Internal traces may include decision code, correlation ID, trusted actor, tenant, action, internal reason, rule version, and known transaction state. Only store object references and details necessary under authorization and retention policies.

Do not put raw tokens, cookies, or stack traces into responses. Do not dump the entire request body into logs merely because a request was rejected. Free-form reason inputs must be handled structurally to avoid log injection or polluting observability systems with unnecessary data.

A normal business rejection is not necessarily a high-severity incident. However, a sustained sequence of requests trying to bypass approvals, switch target objects, or trigger idempotency conflicts may warrant alerting. Metrics should use a finite set of reason codes; identifying data for investigation belongs in appropriately access-controlled logs or audit stores.

Denied records must reflect actual decisions, and successes must reflect actual commit boundaries. Do not log a business success event merely because a handler prepared an intended response before the transaction completed.

## 12. Testing response contracts alongside abuse scenarios

Tests must inspect the response as well as database state, receipts, events, outbox, or external side effects. A clean response paired with unauthorized state modification is still a security vulnerability.

| Scenario | Response expectation | What must be verified in the system |
| --- | --- | --- |
| Calling confirm without approval | Approval-required code, no guidance to skip steps | Not confirmed; no unauthorized execution outbox |
| Tampering with price from client | Quote-not-accepted code | Server does not use arbitrary client price |
| Accessing another tenant's object | Projection discloses nothing out of scope | Does not leak price, state, version, or approver |
| Knowing an ID without action permission | Rejected per contract | Knowing the ID does not become access permission |
| Two commands with the same expected version | One wins, the other conflicts | Newer change not overwritten; response matches commit result |
| Guard rejects after temporary changes in transaction | Claim not applied only when rollback is confirmed | No partial business changes left behind |
| Error occurs at commit | Technical failure or undetermined based on evidence | No success before commit; do not guess rollback |
| Response lost after commit | Retry replays prior result per current permissions | No second side effect created |
| Same key, changed payload | Idempotency conflict, original payload not leaked | New content not executed under the bound key |
| Permissions revoked before retry | No out-of-scope data returned | Receipt does not re-grant old permissions |
| Conditions change after a rejection | Behavior matches policy for storing or re-evaluating rejections | No silent discrepancy between documentation and execution |
| Timeout after sending external instruction | Do not claim `NOT_APPLIED` before reconciliation | Suitable lookup path and anti-duplication in place |
| Job only enqueued | Pending state, not faked final success | Operation ID can be queried under current permissions |
| Batch with partial outcomes | Clear per-item outcomes | Do not report whole batch not applied when part committed |
| Exception contains SQL or sensitive data | Filtered public response | Raw exception or entity not serialized |
| Switching message language | Codes and recovery semantics stay unchanged | Client does not depend on wording |
| Old response arrives after newer response | UI binds to the right operation attempt | Does not prompt user to re-run a completed command |
| Unauthorized user looks up operation | Safe response per disclosure policy | Outcome not leaked via status endpoint |

Transaction tests must cross the actual transaction boundaries in use. Calling a method directly and assuming an annotation will roll back or commit properly can miss bugs in proxies, callbacks, and response-building timing.

With fault injection, place failures at specific points: before commit, while commit outcome is unknown, after commit before sending the response, and after external side effects have been accepted. These points carry distinct semantics and should not be collapsed into a single “server error” case.

## 13. Completion criteria for a response design

A business rejection contract should answer:

- Which codes represent rejected rules, which represent technical failures, and which represent undetermined outcomes?
- Does the response speak to the current request attempt or the execution state of an identified command?
- What evidence justifies claiming not applied or committed?
- Which reasons and object details is the caller permitted to know?
- Should the client refresh state, request approval, check the old command, or form a new intent?
- Do retries with the same key, different payloads, and stored rejections behave consistently?
- Do transactions, outbox, receipts, and observability traces match what the response asserts?

A proper rejection response helps users fix valid conditions, helps clients avoid duplicate effects, and helps operators investigate with real evidence. That commitment is only trustworthy when backed by object-level authorization, invariants, state machines, and the business's own transaction boundaries.
