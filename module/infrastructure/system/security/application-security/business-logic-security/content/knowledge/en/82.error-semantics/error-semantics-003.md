# Conflict response — Business conflict responses

## 1. What must a conflict response explain?

A **conflict response** indicates that a requested operation cannot be applied under the current state or conditions of a resource or business command. Examples include a refund already approved by someone else, an order version that changed, or an idempotency key reused with different content.

In business logic security, the goal is more than picking an HTTP code. The response must help the client understand:

- Which condition no longer matches the submitted intent?
- Is the system certain the operation produced no side effects?
- Can the client read back an old result, must it reload data, or must it wait for processing?
- Does resending keep the same command or create a new command?
- Which information is the current caller permitted to see?

An unclear response can drive the client to retry indefinitely, automatically bump the version and overwrite a new decision, or change the idempotency key to create a duplicate effect.

A conflict response must work together with object-level authorization, a state machine, transactions, and idempotency. Returning the right error code does not make an uncontrolled operation safe.

## 2. Running scenario: two users approving the same refund

Suppose refund R-420 has the following data:

~~~json
{
  "id": "R-420",
  "tenantId": "t-a",
  "state": "PENDING_APPROVAL",
  "amountMinor": 750000,
  "currency": "VND",
  "requestedBy": "u-17",
  "version": 8
}
~~~

Invariants in this example:

1. Only a refund in PENDING_APPROVAL may be approved.
2. The actor must be authorized within the tenant and on the object.
3. The creator may not self-approve.
4. The decision must rest on the data and version the approver actually reviewed.
5. Each state transition may produce only the valid effect defined by the business model.

Two independent authorized users open the screen at version 8. User A approves first, transitioning the object to APPROVED at version 9. User B then submits a command based on version 8.

If the server simply reads the state and writes without an atomic condition, both requests may believe they are allowed to approve. If the server always returns success whenever it sees the object is already APPROVED, history may wrongly record who made the decision.

The response to B must reflect that B's command was not applied under its initial preconditions. The client should reload the data and understand the current outcome instead of automatically incrementing expectedVersion and proceeding to approve.

~~~mermaid
sequenceDiagram
    participant A as User A
    participant B as User B
    participant S as API
    participant D as Database
    A->>S: Read R-420
    S-->>A: PENDING_APPROVAL, version 8
    B->>S: Read R-420
    S-->>B: PENDING_APPROVAL, version 8
    A->>S: Approve with expectedVersion 8
    S->>D: Conditional update + outbox in same transaction
    D-->>S: Commit, version 9
    S-->>A: Success result
    B->>S: Approve with expectedVersion 8
    S->>D: Attempt conditional update for version 8
    D-->>S: No matching row
    S-->>B: Conflict, reload and review required
~~~

The diagram assumes both A and B passed appropriate authorization checks. Never use conflict detection to disclose state to someone not permitted to know the object exists.

## 3. Classify before choosing a response code

Not every rejection is a conflict.

| Situation group | Example | Response per API contract |
|---|---|---|
| Invalid request data | expectedVersion has wrong type or missing required field | Validation error, typically 400 per design |
| Unauthenticated | Missing valid credentials | 401 when appropriate for the auth mechanism |
| Unauthorized | Not allowed to approve object or self-approval violating policy | 403, or resource-concealing response per policy |
| Not found or existence must be hidden | ID outside visible scope | 404 per authorization and resource contract |
| Conflict with current state | Object cancelled or command version is stale | 409 for conflict types defined by the API |
| HTTP precondition failed | If-Match unsatisfied when preconditions apply | 412 for the corresponding precondition failure |
| System unable to execute | Database unreachable, outbox write failed | Appropriate server or infrastructure error; do not turn into 409 |
| Final outcome unknown | Timeout after external instruction may have been sent | Express undetermined status and lookup method; do not claim no effect |

This table is a classification aid for design. An API still needs per-endpoint specifications covering response payloads and retry rules.

### 3.1. 409 does not mean “retry immediately”

A stale-version conflict may be resolved by reloading and reviewing. A conflict due to a cancelled object may mean the action is no longer valid. Same key with different payload requires fixing idempotency usage.

A retry loop changing nothing only repeats the same conflict. A retry loop that automatically swaps the version can defeat the safeguard protecting user intent.

### 3.2. 412 ties to request preconditions

If an API uses If-Match, preserve the semantics of conditional requests rather than turning all precondition failures into a generic conflict code.

If an API uses expectedVersion in the body, that is an application-designed business contract. The API can use 409 for a no-longer-valid version. Avoid arbitrarily alternating between 409 and 412 for the same body field without clear rules.

Some cases of receiving an already completed operation can be served with a success outcome per idempotency or applicable conditional rules. Clients should not infer from an error code alone that the previous request definitely did not run.

### 3.3. Authorization errors must keep their true nature

A creator attempting self-approval is not simply “data has a newer version.” It is a violation of an actor rule in policy.

Do not return expectedVersion or current state to an unauthorized caller merely because the system wants to explain a conflict in detail. Error detail is bounded by permission to see the resource.

## 4. Common forms of conflict

### 4.1. Version conflict

The client decided based on version 8, but the resource is now at version 9.

Version checking protects against lost updates and accidentally applying a decision to data different from what was reviewed. In sensitive workflows, a changed amount can give the same “Approve” button a completely different meaning.

The response should direct the client to reload and review what changed. Do not instruct the client to simply swap 8 for 9 and resend automatically.

### 4.2. State conflict

The version might match, yet the action is invalid in the current state. For example, requesting approval for a refund already CANCELLED.

Permitted state transitions must be explicitly modeled:

~~~text
PENDING_APPROVAL -> APPROVED
PENDING_APPROVAL -> CANCELLED

APPROVED -> PAID
~~~

If the model forbids CANCELLED from transitioning to APPROVED, retries cannot fix that condition. Restoring or creating a new request requires a dedicated business action with its own permissions and invariants.

### 4.3. Conflict with a unique business constraint

For example, a reference code may produce at most one payment instruction within a tenant.

When two requests race, a data constraint can block the later request. The server must know which constraint was violated and what it means in the business domain.

Do not map every unique constraint error to the same 409. An internal constraint violated due to a programming bug may be a server error. Also never expose table names, constraint names, or SQL statements in public responses.

### 4.4. Idempotency conflict

The same key is reused in the same scope with a different payload. This is not a valid replay of the same command.

The response should make clear that the key is bound to different content per contract, without returning the sensitive payload or result of another subject. Key scoping must account for tenant, action, and identity appropriately.

### 4.5. Command in progress

A command may have been accepted without a final outcome yet. The API can use an async protocol with an operation reference, or a separately defined in-progress response.

If 409 is used for in-progress, the client needs to distinguish business code IN_PROGRESS from VERSION_CONFLICT. Retry behavior cannot be inferred from the number 409 alone.

Only return “accepted and in progress” when the system has durable evidence for that claim. A timeout or dropped connection does not prove a command was accepted.

## 5. Protecting intent with versions and preconditions

### 5.1. Versions must cover meaningful changes

If an amount changes without incrementing the version, a client could approve with the same version even though the content changed.

Define which changes increment the version. For approvals, decision-relevant facts such as amount, recipient, or state must be protected by an appropriate consistency mechanism.

A single row version does not automatically cover authorization policies in another system. If authorization conditions change independently, you need suitable checking and revocation mechanisms; do not claim optimistic locking on one row covers every type of change.

### 5.2. If-Match and ETag

An illustrative protocol flow:

~~~http
GET /refunds/R-420

HTTP/1.1 200 OK
ETag: "refund-R-420-v8"
Content-Type: application/json

{
  "id": "R-420",
  "state": "PENDING_APPROVAL",
  "amountMinor": 750000,
  "currency": "VND"
}
~~~

Client sends the precondition with the mutating action:

~~~http
POST /refunds/R-420
If-Match: "refund-R-420-v8"
Content-Type: application/json

{
  "action": "APPROVE",
  "reason": "Approved after review"
}
~~~

The API must map the validator to the resource's appropriate version and enforce the precondition atomically with the update—not check the header in a controller and then write data without concurrency protection.

If-Match uses strong comparison; a weak ETag is unsuitable as a validator for that comparison. In the example, the ETag has no W/ prefix.

An ETag is not an authorization token. Anyone who knows or guesses an ETag must still pass authentication, object-level authorization, and invariants.

If an endpoint evaluates preconditions against a different representation than the business object being mutated, explicitly define the relationship between them. Do not use a list's validator to arbitrarily guard an item without a matching contract.

### 5.3. expectedVersion in the command

An alternative design can send:

~~~json
{
  "expectedVersion": 8,
  "reason": "Approved after review"
}
~~~

The server enforces expectedVersion as a command precondition. The current version must come from an authoritative source, not from another header or field self-declared by the client.

If an API supports both If-Match and expectedVersion simultaneously, specify their relationship and how conflicts between them are handled. Having two mechanisms where different layers trust different values leads to unpredictable behavior.

## 6. Atomic updates so conflicts reflect reality

Conflict responses are only trustworthy when concurrency controls actually guard the update.

For a direct operation without delegation, an illustrative SQL statement might be:

~~~sql
UPDATE refund
SET state = 'APPROVED',
    approved_by = :verified_actor_id,
    version = version + 1
WHERE id = :refund_id
  AND tenant_id = :verified_tenant_id
  AND state = 'PENDING_APPROVAL'
  AND version = :expected_version
  AND requested_by <> :verified_actor_id;
~~~

Preconditions for this example:

- Actor and tenant are verified server-side.
- Approval permission on the object has already been checked.
- requested_by is authoritative data.
- Decision-affecting updates use a consistent versioning scheme.
- Delegated cases have a dedicated policy checking the actual human/caller, not only comparing an effective subject.
- Error handling and a transaction wrap the entire operation.

If one row is updated, the transaction can proceed to record events or outbox entries and commit. If zero rows match, no approval side effect may be created.

### 6.1. Zero matched rows does not pinpoint the exact cause

Zero rows could mean the version changed, the state changed, the object left the scope, or another condition failed.

Do not fabricate VERSION_CONFLICT solely from zero rows. Use a general code such as RESOURCE_CHANGED when appropriate, or perform a controlled re-read to classify more accurately after re-applying visibility authorization.

Detailed responses must not rely on unauthorized data or a stale read presented as certain current state.

### 6.2. Writing data and outbox in the same transaction

If the refund update succeeds but the outbox write fails, the transaction must follow the system's consistency contract. In a single-transaction design, that failure rolls back all changes.

This is an execution failure, not evidence of a business conflict. Do not catch all exceptions and return 409 to hide infrastructure errors.

In Java applications using an ORM, concurrency failures may surface only at flush or commit time. The response mapper must sit where it observes the real transaction outcome. Do not catch an error and keep using a transaction that can no longer commit.

### 6.3. Transaction retries must not alter intent

Certain storage-layer concurrency errors can be retried internally per policy. However, retries must preserve the original preconditions and invariants.

If a request asked to approve version 8, silently reading version 9 and approving it changes the command's preconditions rather than merely retrying the same transaction.

Which decisions may be re-evaluated automatically and which require user re-confirmation belong to the business contract.

## 7. Designing response payloads

An illustrative application envelope:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json
Cache-Control: no-store

{
  "code": "REFUND_CHANGED",
  "message": "The refund request has changed. Please reload and review before submitting a new command.",
  "requestId": "req-391",
  "commandReference": "cmd-882",
  "resultStatus": "NOT_APPLIED",
  "recovery": {
    "strategy": "REFRESH_REVIEW_RESUBMIT"
  }
}
~~~

This is an application-defined schema. It is not automatically a standard error format merely because it contains code and message fields.

### 7.1. Machine-readable codes must be stable

Clients should branch on code or contracted recovery fields, not parse human-readable message strings.

Use a finite set of codes:

~~~text
REFUND_CHANGED
REFUND_STATE_CONFLICT
IDEMPOTENCY_PAYLOAD_CONFLICT
COMMAND_IN_PROGRESS
~~~

Codes must be specific enough to guide client behavior without leaking internals. Messages may be translated or rephrased without changing the meaning of the code.

Never construct a new code containing object IDs, exception names, or client-supplied values.

### 7.2. Result status requires evidence

NOT_APPLIED is appropriate only when the system knows this command produced no effects within the asserted scope. For instance, the update condition failed to match and the transaction had no committed business changes.

If a payment system was called and timed out, do not use NOT_APPLIED merely because the internal API received no response. Use an undetermined status or a lookup/reconciliation workflow per design.

If a multi-step business process may have produced partial effects, a simple conflict response should not implicitly promise a rollback across all systems.

### 7.3. Return only details the caller is permitted to know

You may return currentVersion or current state if the caller has read permission and the API genuinely needs that information. Even so, that data is not a license for the client to auto-resubmit.

Do not return:

- Another tenant's data.
- Another approver's identity if the caller lacks permission to view it.
- Balances, limits, or out-of-scope grant details.
- Table names, SQL queries, stack traces, or internal constraint names.
- Original request contents of an idempotency key belonging to another subject.

Request IDs aid investigation, not access control. The server must generate or validate any forwarded value to prevent reflecting arbitrary data into logs or UIs.

### 7.4. Cache policies must fit the data

Conflict responses can contain user- and resource-sensitive data. For example, use Cache-Control: no-store to prevent caching through standard cache mechanisms.

If a system picks another policy, account for shared caches, authentication scope, and data lifetime. Never let one user's response be served to another solely because the URL matches.

## 8. Idempotency: valid replays are not new conflicts

### 8.1. Same key, same content, completed command

If the same valid command is resent after a timeout, the API can return the stored outcome per the idempotency contract. This is not a new approval.

Before returning the result, still verify the caller is authorized to receive it within the relevant scope. Knowing a key does not replace authentication and authorization.

Never overwrite the original decision's actor with the most recent resender. A lookup or replay may have its own audit entry, while the original effect preserves its true origin.

### 8.2. Same key, different content

For example, the first request used expectedVersion 8 and the later request used expectedVersion 9 with the same key.

If the API's fingerprint includes expectedVersion, this is a different payload and must be handled as an idempotency conflict. Fingerprints must be built from semantically significant fields per contract; do not hash raw JSON strings where field ordering creates random results.

Do not allow a client to mutate the contents of an in-progress command by resending with the same key. Also do not return unauthorized data from the original command to explain the conflict.

### 8.3. A new command after review

Suppose the API stores conflict outcomes as the final outcome of a command. Once the user reloads, understands the change, and confirms a new intent, the client can issue a new command and key per contract.

Do not change the key merely because the old request timed out. When the outcome is unknown, use the old key or operation reference to query status and avoid creating a second effect.

Distinguish:

| Known state | Client behavior |
|---|---|
| Old command completed successfully | Use the existing result; do not re-create the effect |
| Old command finally rejected and not applied | May prepare a new command after fixing conditions and obtaining proper confirmation |
| Old command in progress | Track the same command; do not generate a new key just to bypass in-progress |
| Old command outcome unknown | Look up or reconcile before considering a new intent |
| Same key, different content | Fix key usage; do not overwrite the bound payload |

### 8.4. Target state reached does not prove the same command succeeded

R-420 being APPROVED could have been performed by A. That does not prove B's command succeeded.

For an approval action that carries a distinct actor and evidence, never return “B approved” merely because the final state matches what B wanted. If an API defines an operation that strictly ensures a target state, specify that semantics clearly and still preserve the true origin of the effect.

## 9. Choosing a recovery strategy over a single retryable flag

A boolean retryable is usually insufficient. Retrying after reloading differs from retrying the exact request; polling differs from creating a new command.

| Strategy | When appropriate | What the client must not do on its own |
|---|---|---|
| REFRESH_REVIEW_RESUBMIT | Version or decision-relevant data changed | Automatically swap version and resend a sensitive decision |
| USE_EXISTING_RESULT | Result already exists for the same command and caller has read permission | Create another effect or overwrite original actor |
| POLL_EXISTING_COMMAND | Command durably accepted and still processing | Create multiple new commands for the same intent |
| FIX_REQUEST | Content or key usage violates contract | Keep resending the invalid request endlessly |
| ACTION_NO_LONGER_AVAILABLE | State machine no longer allows the action | Hunt for another endpoint to bypass state transitions |
| RESOLVE_OUTCOME_FIRST | Prior command's effect is unknown | Infer failure and re-execute with a different key |

If wait-time guidance is provided, separate it from safety conditions. Waiting a few seconds does not automatically make an unknown-outcome payment safe to resend under a new key.

### 9.1. UI must preserve decision context

After a data-change conflict, the UI should show the updated data the user is permitted to see and ask for re-review when the action is sensitive.

Do not merely display “Error, retry” and silently resend in the background. For price edits or refunds, the user may need to see the changed amount, target, or state before re-confirming.

### 9.2. Machine-to-machine integrations need the same contract

Automated clients must also distinguish errors allowing an identical command retry from conflicts requiring a new decision.

If a service is authorized to make automated decisions, re-evaluation must follow explicit policy and be logged as designed. Never use a generic retry loop to inadvertently give a client authority to alter business preconditions.

## 10. Object-level authorization and disclosure limits

A conceptual sequence:

~~~text
Validate request structure
    -> authenticate
    -> resolve verified tenant scope
    -> locate object within permitted scope
    -> check permissions and actor conditions
    -> evaluate version preconditions and state machine
    -> update with concurrency control
    -> determine transaction outcome
    -> map response
~~~

Actual execution order may vary by framework or architecture, but you must ensure HTTP preconditions and conflict details never become a bypass around authorization.

For example, someone not permitted to read R-420 must not receive “R-420 is APPROVED, version 9, approved by manager-42” simply because they sent version 8.

If the system uses 404 to conceal unauthorized resources, apply it consistently across read, update, and conflict paths. You need not promise identical wall-clock timings, but avoid clear message differences that allow probing existence.

With delegation, both the real actor and effective subject must be checked per policy. Switching the effective subject must not turn self-approval into a conflict “fixable” by retrying under another identity.

## 11. Conflicts, rollbacks, and effects outside transactions

### 11.1. Distinguishing pre-commit and post-commit failures

There are three distinct points:

1. **Not applied:** conditions blocked execution; no committed business changes.
2. **Committed:** data changed, though the client may not have received the response.
3. **Undetermined:** system boundary or connection failure leaves the final effect unknown.

If response serialization fails after commit, you cannot roll back in speech and say the command was not applied. If the client times out, it cannot tell which case occurred solely from not receiving a response.

This is why command references, idempotency, and outcome-lookup paths are necessary.

### 11.2. Do not execute irreversible effects before checking preconditions

If an application transfers money and only afterward checks the version, returning 409 does not undo the money already sent.

Design ordering and state machines so preconditions are protected before emitting side-effecting instructions. For systems outside the database transaction, you typically need durable intent, controlled delivery, idempotency at the appropriate boundary, and outcome reconciliation.

Never claim a local transaction can roll back all actions in external services unless the architecture actually provides that capability.

### 11.3. Audits must reflect true outcomes

An audit record can capture:

- Who submitted the command and the verified scope.
- Requested version and observable facts permitted to be logged.
- Internal reason code.
- Transaction outcome or undetermined state.
- Links between command, request, and original effect during replays.

Rejection records need an appropriate persistence path so they are not lost on rollback. Events asserting approval success must stay consistent with commit, such as via a transactional outbox.

Internal audits may be more detailed than public responses, yet still require explicit read permissions and data minimization.

## 12. Observing conflicts without confusing them with attacks

Conflicts can arise from:

- Two legitimate users acting concurrently.
- A client acting on stale data.
- Retries caused by timeouts.
- An integration bug misusing idempotency keys.
- Deliberate attempts to bypass state machines or enumerate objects.

Thus, a rising count of 409s is not enough to prove abuse. Classify by business code and correlate against operation, retries, latency, and deployments.

Aggregate metrics can use finite labels such as:

~~~text
operation = refund.approve
conflict_kind = VERSION | STATE | IDEMPOTENCY | IN_PROGRESS | OTHER
result_status = NOT_APPLIED | PENDING | UNKNOWN
~~~

Use only combinations that are meaningful per contract. Do not put user IDs, refund IDs, request IDs, or raw keys into metric labels. Those identifiers belong in detailed event logs with appropriate query permissions.

Also monitor infrastructure errors separately. If every exception is converted into 409, dashboards can appear full of normal conflicts while the database is actually failing.

Monitor recovery effectiveness too: whether clients reload properly, loop indefinitely, continually generate fresh keys, or produce duplicate effects after timeouts.

## 13. Test scenarios during implementation

The scenarios below serve to design tests for a real implementation; examples in this lesson are not executed production code.

| Scenario | Outcome to verify |
|---|---|
| Two different commands with the same expectedVersion | Do not produce two invariant-violating state transitions; responses match each command's outcome |
| Stale version in body | Conflict response per contract; version not auto-bumped |
| If-Match unsatisfied when applied | Appropriate precondition response; data not written |
| expectedVersion has wrong type | Validation error; not presented as version contention |
| Resource already CANCELLED | Not approved via retry or alternate endpoint bypassing state machine |
| Creator attempts self-approval | Blocked by actor policy; receives no unauthorized info |
| Cross-tenant caller sends valid ID | State, version, or actor of the object not leaked |
| Same key, same payload, result already exists | Replay outcome per permissions; no new effect created |
| Same key, different payload | Original command unchanged; appropriate idempotency conflict returned |
| Same key, command still running | Track same command; concurrency does not produce multiple effects |
| A's command succeeded, B calls later | Do not misrecord B as creating the earlier approval |
| Permission to read result revoked | Result not leaked merely because caller knows key |
| Outbox fails after update step in transaction | Roll back as designed; do not report a false business conflict |
| Contention error surfaces only at commit | Mapper still accurately reflects transaction outcome |
| Commit succeeds but response is lost | Retrying the same command creates no second effect |
| External service times out after possibly receiving command | Do not claim NOT_APPLIED without evidence |
| Client auto-swaps version on retry | Does not accidentally approve new data without a proper decision |
| Unrelated constraint fails | Not caught generically as 409 or leaking database details |
| Rejection record written before rollback | Audit path preserves evidence per contract |
| Cache or error message shared across users | One user's conflict details never served to another |

Cross-check responses against the database, outbox, idempotency store, and external effects if any. Checking only status codes fails to catch cases where 409 is returned yet money was transferred, or success is returned while actor history was misrecorded.

## 14. Conflict response design checklist

Before deploying price edits, approvals, money transfers, or permission changes, verify:

1. Is the conflict tied to version, state, constraint, or idempotency?
2. Which cases are actually authorization, validation, or infrastructure errors instead of conflicts?
3. Are preconditions enforced atomically with the update rather than checked beforehand and written later?
4. Does the system have evidence to say not applied, applied, or unknown outcome?
5. Are public codes and messages stable and free of unauthorized data disclosure?
6. Should the client reload, review, use the existing result, or track the same command?
7. Do retries preserve intent and preconditions, or silently fabricate a new decision?
8. Does key usage prevent replays from creating new effects and prevent differing payloads from overwriting old commands?
9. Can the error mapper observe commits, rollbacks, and effects outside the transaction?
10. Do audits and metrics distinguish legitimate contention, integration bugs, and rule-bypass attempts?

A conflict response is valuable when clients understand how to recover while business boundaries remain intact. Good design prevents overwriting data, approving the wrong version, and duplicate processing, while preserving object-level authorization, decision provenance, and actual outcomes.
