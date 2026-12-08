# Concurrency conflict message

## Lesson objectives

A concurrency conflict message informs the caller that an operation cannot be processed under its initial assumptions because underlying data, state, or a related request changed during execution.

In business logic security, conflict messaging is part of the execution contract. It must state which outcome has been confirmed and which next step is safe. A generic "An error occurred, please try again" can cause users to resubmit an already-committed command, approve unviewed content, or overwrite someone else's changes.

After this lesson, you can:

- Distinguish version conflicts, state conflicts, in-progress requests, and unknown outcomes.
- Design machine-readable error codes along with clear user-facing messages.
- Assert "not applied" only when backed by sufficient evidence from the execution flow.
- Provide recovery guidance aligned with version checking, transactions, and idempotency.
- Avoid leaking out-of-scope data through conflict details.
- Test messages alongside business effects, rather than merely asserting display strings.

## 1. Conflict messages must protect business intent

Suppose a user opens an order at version 12 to edit a quantity. Another person changes the content and saves version 13. The first request still sends `expectedVersion=12` and is rejected by the update condition.

An appropriate message must help the user understand:

1. The order changed since they opened it.
2. This edit command was not applied, provided the transaction actually rolled back or never produced effects.
3. They need to reload to view the new state before deciding to submit another command.
4. Local input can be preserved for comparison, but must never overwrite the new data automatically.

If the UI only shows "Could not save, try again," the user may click repeatedly. If the frontend automatically reads the new version and resubmits the whole form, lost-update prevention is defeated at the UX layer.

Messages do not replace server-side checks. Even if the UI disables buttons or displays warnings, the server must still enforce permissions, state, version, and idempotency on every effect-producing operation.

## 2. Start from known outcomes, not from exceptions

A technical error does not always correspond to a single business outcome. In particular, dropping a connection near commit time is insufficient to conclude data was not persisted.

Four outcome groups can be used:

| Outcome | Meaning | What may be communicated |
|---|---|---|
| `NOT_APPLIED` | Confirmed that the command in question made no business changes, or all its changes rolled back | May state "This change was not applied" |
| `COMMITTED` | Durable result proves the command committed | Return success result or stored idempotency result |
| `IN_PROGRESS` | System holds a reliable record showing the operation is currently processing | Guide to wait or check progress, do not create arbitrary replacement commands |
| `UNKNOWN` | Cannot determine whether the command committed or not | Explicitly state outcome is unconfirmed and guide lookup by operation ID |

`NOT_APPLIED` applies to the described business command; it does not mean every temporary resource vanished. For example, a candidate file might still sit in a staging area even though the version-activation operation rolled back.

`UNKNOWN` is not a type of version conflict. Never return `STALE_VERSION` merely because an error occurred inside concurrency-handling code.

A rollback confirmed prior to commit can prove that execution attempt produced no effects in that transaction. Conversely, if the connection drops during commit, issuing rollback on another connection or after reconnecting does not prove the earlier transaction failed to commit.

## 3. Classify causes and recovery paths

| Situation | Illustrative business code | Outcome of current command | Recovery guidance |
|---|---|---|---|
| Expected version no longer matches | `STALE_ORDER_VERSION` | `NOT_APPLIED` after confirmed non-write or rollback | Reload, review differences, decide again |
| Order transitioned to non-editable state | `ORDER_STATE_CHANGED` | `NOT_APPLIED` | Load new state; use action valid for that state |
| Quota changed before reservation | `LIMIT_CHANGED` | `NOT_APPLIED` if unreserved | Review conditions; never choose on user's behalf |
| Same idempotency key with different content | `IDEMPOTENCY_KEY_REUSED` | Command with new content not applied | Stop and resolve intent mismatch or integration bug |
| Same operation still processing | `OPERATION_IN_PROGRESS` | `IN_PROGRESS` | Wait or inspect that exact operation |
| Transient contention, attempts rolled back | `TEMPORARY_CONTENTION` | `NOT_APPLIED` | Bounded retry of same command allowed per contract |
| Lost response or connection at commit | `OPERATION_OUTCOME_UNKNOWN` | `UNKNOWN` | Look up durable outcome or retry same key per idempotency protocol |
| Retry of already-committed operation | Not a new conflict error | `COMMITTED` | Return stored result after permission and fingerprint checks |

For `IDEMPOTENCY_KEY_REUSED`, never interpret "this command was not applied" as "no operation ever succeeded with this key." Earlier different content may have committed. Never reveal that content if the caller lacks permission to view it.

The codes above are examples for an API contract. When choosing real code names, keep semantics stable so frontends and clients never depend on human-readable wording.

## 4. Every message should answer four questions

### 4.1. What changed?

State only confirmed causes the caller is allowed to know. For example: "The order has changed since you opened it" or "The record has been submitted for approval and cannot be edited right now."

Avoid saying "Someone else just edited this" when the change might come from a background job or an earlier request from the same user. Never reveal the editor's name, new amount, or new content just to make the message sound specific.

### 4.2. Was this operation applied?

Messages must distinguish clearly:

- "This change was not applied" when backed by matching confirmation.
- "Request is currently being processed" when backed by reliable processing state.
- "Outcome could not be confirmed" when the system does not know whether commit completed.

Never use a definitive negative statement for an `UNKNOWN` outcome. This is especially critical for approvals, reservations, order creation, and operations with hard-to-reverse effects.

### 4.3. What should the user do next?

Guidance must match actions actually available in the product:

- Reload to view and compare changes.
- Keep local draft to copy needed inputs.
- Check progress or outcome by operation identifier.
- Retry the same command when contract permits.
- Use a withdrawal, edit-request, or adjustment flow if state changed.

Never instruct generating a new idempotency key to "retry" a command whose outcome is unknown. Doing so can create a new intent and cause duplicate effects.

### 4.4. What information should be kept for support?

Return a request ID or non-secret support reference. If an operation ID is included, the server must still enforce permissions when querying results; knowing an identifier does not grant access.

Never include stack traces, table names, SQL statements, tokens, signed URLs, or another tenant's data in public messages.

## 5. API contract: separate stable codes from prose

A version conflict response can look like:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
```

```json
{
  "type": "https://api.example.test/problems/stale-order-version",
  "title": "Data has changed",
  "status": 409,
  "code": "STALE_ORDER_VERSION",
  "detail": "The order has changed since you opened it. This change was not applied. Please reload to review before saving.",
  "instance": "/request-errors/err-a12",
  "requestId": "req-a12",
  "outcome": "NOT_APPLIED",
  "recovery": {
    "mode": "REVIEW_REQUIRED",
    "actions": ["RELOAD", "KEEP_LOCAL_DRAFT"]
  },
  "expectedVersion": 12
}
```

The `type` URI is an example identifier belonging to the service contract; it is not an endpoint to call to determine operation outcomes. Likewise, `instance` should only be a lookup path if the service genuinely implements it with proper access controls.

Fields have distinct responsibilities:

| Field | Responsibility |
|---|---|
| `code` | Stable code for clients to select handling branches |
| `title` | Short, translatable summary |
| `detail` | Explanation of the specific case in user language |
| `status` | Matches the HTTP status of the response |
| `outcome` | Confirmation level regarding the command's effects |
| `recovery.mode` | Recovery pattern supported by the service |
| `recovery.actions` | UI action hints, not newly granted permissions |
| `requestId` | Correlates a single call with internal logs |
| `operationId`, if present | Links to a business intent that may span multiple calls |
| `expectedVersion`, if needed | Version the command used, not a version to overwrite |

Never force clients to parse `detail` strings to recognize conflicts. Wording can change or be localized while codes and handling semantics must remain stable.

Never include `currentVersion` in the response as a value for the frontend to swap in automatically and resubmit the whole form. If permitted to return, it is merely a point-in-time observed version; data may still change again before the next call.

## 6. HTTP status must accurately reflect the contract

Common choices must be used deliberately:

| Status | Suitable case in a well-designed contract |
|---|---|
| `409 Conflict` | Command conflicts with current state, such as stale body version or invalid state transition |
| `412 Precondition Failed` | HTTP precondition such as `If-Match` was not satisfied |
| `202 Accepted` | Request accepted asynchronously, final outcome not yet available |
| `503 Service Unavailable` | Service temporarily unable to finish processing; body must state whether outcome is known or undetermined |
| `403` or `404` per policy | Access denied or hiding existence of out-of-scope resources |
| `500 Internal Server Error` | System error not classified into a known business cause |

Never map every database-layer exception to `409`. Connection errors, bad queries, programming bugs, and unrecognized constraint violations do not automatically become business conflicts.

An update count of 0 also does not automatically prove the version is stale. The statement might have failed tenant, object, state, or permission conditions. Only report a specific cause when the service has sufficient facts and is allowed to disclose them.

`202` must come with a real tracking mechanism. Never return "processing" just because the system does not know what happened. Conversely, do not treat a validly accepted operation as an error simply because the result is not immediate.

HTTP status alone is insufficient to decide retries. For the same `503`, one case may have a confirmed rollback while another has an unknown commit outcome. Clients must follow the corresponding outcome and idempotency contract.

## 7. Never leak out-of-scope data via conflict messages

A message like "Company B's order is currently at version 18, total 50 million" leaks information even though the update was rejected.

Principles to uphold:

1. Determine tenant from authenticated context, not arbitrary payload fields.
2. Check permissions on the object and operation result before returning details.
3. Do not distinguish non-existent objects from out-of-scope objects if policy requires hiding existence.
4. Only return version, state, editor, or diff data within authorized read scope.
5. Never return full current data merely for error-handling convenience; use a dedicated access-controlled read API.

If permission was just revoked, querying an operation may be denied even if the earlier operation succeeded. An access-denied response is not proof that the old operation failed to commit. The UI must never infer `NOT_APPLIED` merely from a lookup returning `403` or `404`.

Request IDs and operation IDs must be validated for length, format, and usage rights across systems. Never reflect arbitrary client-sent correlation header content into logs or HTML.

## 8. Distinguish conflicts needing review from retryable contention

### 8.1. Review required when decisions depend on a snapshot

For example, an approver viewed the total amount and documents at version 12. Later, data changes to version 13. The message should require review; never provide an "Approve again now" button that swaps the version without displaying the new content.

Similarly, saving a stale form can overwrite multiple changed fields. The frontend can preserve user-entered inputs, yet must clearly label them as an unapplied local draft.

Illustrative message:

> The order has changed. This approval decision was not applied. Please open the new version and review before approving.

Use this phrasing only once the service has confirmed this decision did not commit.

### 8.2. Retry the same command when safe by contract

A transient contention error can be retried if the prior attempt rolled back and the system has an appropriate effect-protection protocol.

Illustrative message:

> The system is processing multiple concurrent changes. This operation was not applied. You may retry the same request.

"Same request" means keeping the exact intent, payload, and idempotency key per contract. The server must still re-check permissions, state, and all invariants. If data changed, the retry may turn into a review-required error.

Never turn `retryable=true` into a promise that resubmitting is guaranteed to succeed. Describe recovery modes more clearly, such as `RETRY_SAME_COMMAND`, `REVIEW_REQUIRED`, or `CHECK_OPERATION`.

### 8.3. Wait when the same operation is running

If the system records an in-progress operation, the response can advise checking that same operation after an interval. The wait duration is a system-load hint, not a guaranteed completion time.

Clients need polling frequency and duration limits, clear waiting states, and must never generate a new key on each poll. Closing the browser must not be assumed to cancel a business operation still running on the server.

## 9. When outcome is unknown: never use conflict messages instead of recovery

Consider the execution schedule:

```text
Client sends command with idempotency key K.
Server executes and commits transaction.
Connection drops before client receives response.
Client does not know whether command succeeded.
```

On the client side, a timeout does not prove the operation failed. On the server side, failing to send the response does not undo a committed transaction.

Appropriate message:

> The request outcome could not be confirmed. Please check status before creating a new request.

The recovery protocol must rely on durable outcomes, such as:

- Idempotency outcome written in the same transaction as business data.
- Operation ID established so the caller can perform an authenticated lookup.
- Retries with the same key matched by fingerprint at the service to return the stored result.

A single read seeing no result is not enough to conclude `NOT_APPLIED`: the request might still be running, the read might not have observed the authoritative source, or the outcome may still be undecided. The system needs mechanisms establishing terminal state, execution authority, and recovery before letting a new run produce effects.

If the operation committed, return the original result rather than re-running the old version condition and reporting a conflict. If data changed afterward, the old operation result still describes that execution; it has no authority to roll back current state.

## 10. Design a safe message-mapping layer

Processing should separate responsibilities:

```text
Repository / transaction coordinator
    -> determines whether update matched and transaction committed/rolled back
Business service
    -> determines cause, permission scope, and valid recovery mode
Response mapper layer
    -> builds stable code, wording, and appropriate HTTP status
Client
    -> displays and executes supported actions
```

The messaging layer must not guess outcomes solely from exception names. For example, a recognized optimistic locking exception still needs proper transaction handling before asserting no business data was persisted.

Only map a constraint violation to a business code when the exact constraint and context are identified. Never return internal constraint names to callers.

### Java 17 example

The following illustrates mapping from a service-verified decision. `VerifiedDecision` is internal data, never bound directly from a request or constructed solely by looking at an exception name. Permission checks and disclosure filtering already happened prior to mapping.

```java
import java.util.Objects;

public final class ConflictMessageMapper {
    public enum Outcome {
        NOT_APPLIED, IN_PROGRESS, UNKNOWN
    }

    public enum Reason {
        STALE_VERSION,
        STATE_CHANGED,
        IDEMPOTENCY_KEY_REUSED,
        TEMPORARY_CONTENTION,
        UNCLASSIFIED
    }

    public enum Recovery {
        REVIEW_REQUIRED,
        WAIT_FOR_OPERATION,
        RETRY_SAME_COMMAND,
        CHECK_OPERATION,
        STOP
    }

    public record VerifiedDecision(
            Outcome outcome,
            Reason reason,
            String requestId,
            String operationId,
            Long expectedVersion) {}

    public record ClientMessage(
            int httpStatus,
            String code,
            String title,
            String detail,
            Outcome outcome,
            Recovery recovery,
            String requestId,
            String operationId,
            Long expectedVersion) {}

    public static ClientMessage map(VerifiedDecision decision) {
        Objects.requireNonNull(decision.outcome());
        Objects.requireNonNull(decision.reason());
        Objects.requireNonNull(decision.requestId());

        // Never assert definitive failure when outcome is still undetermined.
        if (decision.outcome() == Outcome.UNKNOWN) {
            return message(decision, 503, "OPERATION_OUTCOME_UNKNOWN",
                    "Outcome not yet confirmed",
                    "Please check status before creating a new request.",
                    Recovery.CHECK_OPERATION, null);
        }

        if (decision.outcome() == Outcome.IN_PROGRESS) {
            if (decision.operationId() == null) {
                throw new IllegalArgumentException("Operation ID is required");
            }
            return message(decision, 202, "OPERATION_IN_PROGRESS",
                    "Request is being processed",
                    "Please track the current request before submitting a new request.",
                    Recovery.WAIT_FOR_OPERATION, null);
        }

        // Remaining branches run only when NOT_APPLIED is confirmed.
        return switch (decision.reason()) {
            case STALE_VERSION -> message(decision, 409,
                    "STALE_ORDER_VERSION", "Data has changed",
                    "This change was not applied. Please reload to review before saving.",
                    Recovery.REVIEW_REQUIRED, decision.expectedVersion());
            case STATE_CHANGED -> message(decision, 409,
                    "ORDER_STATE_CHANGED", "State has changed",
                    "This operation was not applied. Please check the new state.",
                    Recovery.REVIEW_REQUIRED, null);
            case IDEMPOTENCY_KEY_REUSED -> message(decision, 409,
                    "IDEMPOTENCY_KEY_REUSED", "Request key already used",
                    "This key is already bound to different content. The content sent this time was not applied.",
                    Recovery.STOP, null);
            case TEMPORARY_CONTENTION -> message(decision, 503,
                    "TEMPORARY_CONTENTION", "Unable to complete right now",
                    "This operation was not applied. You may retry the same request as guided.",
                    Recovery.RETRY_SAME_COMMAND, null);
            case UNCLASSIFIED -> message(decision, 500,
                    "INTERNAL_ERROR", "Unable to complete request",
                    "Please keep the reference code to check or get support.",
                    Recovery.STOP, null);
        };
    }

    private static ClientMessage message(
            VerifiedDecision decision,
            int status,
            String code,
            String title,
            String detail,
            Recovery recovery,
            Long expectedVersion) {
        return new ClientMessage(status, code, title, detail,
                decision.outcome(), recovery, decision.requestId(),
                decision.operationId(), expectedVersion);
    }
}
```

Limitations and applicability conditions of the example:

- This is an illustrative mapper for an API carrying version in the body. If using HTTP preconditions like `If-Match`, the matching branch should map per that contract.
- `COMMITTED` is handled in the success or idempotency-replay flow, not passed into this error mapper.
- A `202` response represents normal processing status, not automatically using the same error media type as `409`.
- `RETRY_SAME_COMMAND` may only be emitted when the service genuinely supports a safe retry protocol; never infer it from a lock timeout error alone.
- Operation ID and request ID must be identifiers verified safe to disclose. `expectedVersion` does not replace the real version in the database.
- The mapper contains no commit, rollback, permission-query, or current-state-lookup logic. Those need separate sources of truth.

## 11. Preserve user input without overwriting new changes

When a conflict appears on a form, the UI can retain three pieces for comparison:

```text
Original copy the user viewed
Unapplied local edits
Reloaded current copy with access control
```

Only display or merge data the user still has permission to access. If permission was lost, never load and display the current copy to support a merge convenience.

Do not automatically merge business-meaningful fields merely because their names differ. For example, one person edits quantity while another edits discount; both changes affect the same total and may require re-confirmation.

For approval documents, prices, limits, or states, prefer requiring review of the resulting content. If auto-merge is supported for certain safe fields, define clear rules, server-side invariant checks, and a version condition for the new write.

Buttons must accurately reflect actions. "Reload" must not simultaneously auto-save the local copy. "Resubmit" must not silently swap the idempotency key. "Keep draft" must not display as a successful server save.

## 12. Prevent retry storms and duplicate effects

A message offering a retry action also generates system load. If all clients immediately resend upon contention, they can repeatedly collide and increase wait times.

Retry contracts should specify:

- Maximum attempt count or retry duration.
- Exponential backoff and jitter where appropriate.
- Preserving the idempotency key and fingerprint of the same intent.
- Re-checking permissions, state, and version conditions upon execution.
- Stopping retries when encountering review-required or permission-denied codes.
- Querying results instead of issuing new commands when outcome is unknown.

If the server returns a wait hint or `Retry-After` header per contract, the frontend should honor it. That hint is not a guarantee that data will remain unchanged after the wait.

A lost response can still trigger a retry, so "the previous attempt definitely rolled back" does not fully replace protocol idempotency. Account for the next call committing and then losing its response too.

Notifications, emails, events, and callbacks triggered by commands also need deduplication design. Version checking only protects data-change conditions; it does not stop sending notifications twice after retries or message redelivery.

## 13. System observability and audit

Counts can be tracked by error code, operation type, and confirmed outcome, such as:

| Metric | Diagnostic question |
|---|---|
| `STALE_ORDER_VERSION` rate | Are users working off overly stale snapshots or is an aggregate heavily contended? |
| `IDEMPOTENCY_KEY_REUSED` rate | Is a client reusing one key for multiple different intents? |
| `IN_PROGRESS` duration | Are workers slow or operations stuck? |
| `UNKNOWN` count and recovery time | Are there issues at commit, network, or saving idempotency outcomes? |
| Retry rate ending in success vs review required | Does the retry policy fit the business workflow? |

Avoid using order ID, user ID, or request ID as unbounded metric labels because they create excessive label cardinality. Detailed identifiers belong in access-controlled logs or traces.

Internal logs should distinguish technical causes from published codes. Identified constraints, expected version, transaction state, and correlation ID can be logged within allowed bounds, without exposing them directly in responses.

Successful audits must align with business effects. A rolled-back conflict can be recorded as a failed attempt on a separate channel, never leaving a fake approval decision or success record.

Do not treat every conflict as an attack. However, a client continuously rotating versions, idempotency keys, or target objects to evade errors should be reviewed under the system's abuse-monitoring rules.

## 14. Test matrix for messages and business effects

Tests must confirm the response reflects actual state, not merely that it contains expected wording.

| Scenario | What must be verified |
|---|---|
| Two commands edit same version, one wins | Loser does not overwrite; message requires review and says not applied only once confirmed |
| State changed to non-editable before write | Does not emit blind retry message; guides action appropriate for state |
| Update count 0 due to wrong tenant | Does not return current version or content of out-of-scope resource |
| Unrecognized SQL error | Not auto-mapped to a specific business conflict |
| Error after first update but before commit | Full rollback; response does not hide a leftover change |
| Connection dropped during commit | Does not assert unsaved without proof |
| Operation committed yet response lost | Retry with same key returns saved result, does not report stale version on new run |
| Operation lookup sees no terminal record yet | Does not auto-conclude failure if operation may still be running |
| Same key with changed payload or expected version | Reports fingerprint conflict; does not auto-generate new key and execute |
| Same operation running | Real tracking path exists, creates no parallel effects |
| Permission revoked before outcome lookup | No data leaked; access error not interpreted as failure of old operation |
| Messages translated to another language | Client still branches on stable codes, not strings |
| User chooses reload | Does not auto-write local copy over new version |
| User keeps draft | Does not display that data was saved on server |
| Retry hits review-required conflict | Stops retry loop and enters right recovery flow |
| Data changes again after conflict response | Does not treat returned version as guaranteed write permission next time |
| Many clients receive transient errors | Retry caps and backoff exist, no infinite loops |
| Error payload contains sensitive input | Does not reflect stack traces, tokens, other tenant info, or signed URLs |

For concurrency testing, use two independent transactions and a synchronization point after reading the snapshot to create genuine contention. Never call twice sequentially and conclude conflict handling was tested.

For unknown outcomes, simulate a lost response after commit or failure at the commit boundary, then verify the idempotency recovery path. A mock throwing an exception before touching the database cannot represent "committed yet unknown to client."

## 15. Messages and behaviors to avoid

| Message or behavior | Problem | Suitable phrasing or handling |
|---|---|---|
| "Error, try again" for everything | Fails to state effects and safe actions | Classify outcome and recovery mode |
| "Not saved" after a timeout near commit | May be false, leading to duplicate commands | State unconfirmed and look up outcome |
| "Click again to approve new version" | Can approve unviewed content | Reload and review before approving |
| "Generate a new request ID and retry" on unknown outcome | Can bypass idempotency and double effects | Preserve intent ID or use outcome lookup path |
| Returning full current record in error | Can leak data or bypass field permissions | Disclose only authorized data, use controlled read API |
| Swapping expected version and resending | Defeats snapshot checking | Require review or merge under explicit rules |
| "Processing" when outcome is merely unknown | Sets wrong expectations and may wait forever | Use `UNKNOWN` with verification mechanism |
| Parsing `detail` text to decide retries | Breaks easily when wording changes or translates | Use contracted code, outcome, and recovery |
| Returning constraint name or stack trace | Exposes internal structure, confusing message | Stable business code and support request ID |

## 16. Designing messages for a new operation

Before publishing a conflict message, answer:

1. Which intent is the command representing, and which identifier links retries of the same intent?
2. What evidence does the service have for `NOT_APPLIED`, `COMMITTED`, `IN_PROGRESS`, or `UNKNOWN`?
3. Which cause was identified, and which details is the actor allowed to know?
4. Should the caller review, wait, retry the same command, or look up the outcome?
5. Could the message inadvertently cause the frontend to swap versions, generate new keys, or approve unviewed content?
6. Are data effects, audits, outbox, and idempotency results consistent with what the response claims?
7. Which tests prove the message stays accurate under competing transactions or lost responses?

A good conflict message helps users and clients take their next step based on confirmed outcomes. It preserves permission boundaries, version conditions, and business intent during recovery, rather than turning "retry" into a path that bypasses those controls.
