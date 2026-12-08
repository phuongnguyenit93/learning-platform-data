# API error consistency: Keeping API error contracts consistent to uphold business rules

## 1. Lesson objectives

In the **API Business Rules** chapter of the **Business Logic Security** module (service code: SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY), **API error consistency** means maintaining an error contract with uniform meaning across endpoints and processing paths.

Consistency is not merely having a `message` field in every response. The client also needs to know what failure occurred, whether any business change was confirmed, whether it may resend, and whether it must reuse the same operation identifier or create a new intent.

If errors are misinterpreted, a client may submit duplicate payouts, show success after a rollback, retry with a new key when the previous attempt may have committed, or probe out-of-scope data via differing error messages.

After this lesson, you will be able to:

- Design stable error codes and response structures aligned with business semantics.
- Distinguish input, permission, state, conflict, dependency, and indeterminate-outcome errors.
- Tie error responses to transactions, idempotency, and operation states.
- Prevent errors from leaking tenants, objects, policies, or sensitive data.
- Apply consistent semantics across sync, async, batch, alias, and different clients.
- Test responses alongside committed data and client retry behavior.

## 2. Why are API errors part of business logic security?

Consider a refund approval command:

~~~text
Client sends approve.
Server records decision and commits.
Response is lost or response serialization fails.
Client receives timeout/500.
Client assumes unprocessed and resends with a new key.
~~~

If the backend also lacks state/idempotency guards, a result-reporting error can turn into an additional business effect.

Other inconsistencies:

| Inconsistent error | Possible consequence |
|---|---|
| Endpoint A returns 403, endpoint B returns 200 and an empty list when both block access | Client mistakes permission denial for empty data or skips controls |
| Same version error returns invalid input on one endpoint and suggests immediate retry on another | Client replays stale data instead of reloading |
| Every timeout states "no changes made" | New requests generated even though the effect may have occurred |
| Missing refund vs. cross-tenant refund differ in detail | Existence and information leakage of out-of-scope objects |
| Batch reports overall success despite failed items | Automates next steps on wrong outcomes |
| Dependency exception turned into an input error | User pointlessly edits request or flow bypasses failing check |
| Message string used as machine code | Changing language or wording sends client down wrong branch |

A clear error contract does not replace transactions and authorization. It keeps subsequent layers from breaking the guarantees of those controls.

## 3. Dimensions that need consistency

| Dimension | Question to answer |
|---|---|
| HTTP status | Which communication outcome group applies per endpoint contract? |
| Public error code | Which stable failure condition is published? |
| Safe message | What is the caller allowed and required to know to proceed? |
| Field violations | Which input errors can be safely pointed out? |
| Execution outcome | What does the server know about whether the command took effect? |
| Recovery | Should the client stop, reload, re-authenticate, wait, or query the operation? |
| Correlation | Which ID links request, command, and operation? |
| Disclosure | Does it reveal out-of-scope data or existence? |
| Atomicity | Does the response match the committed state? |
| Versioning | Will old codes/schemas still be interpreted properly? |

Not every error needs every field. Fields that appear must carry clear meaning and never assert facts the server does not know.

### 3.1. Same semantics do not require identical bytes

Vietnamese and English messages may differ. Request IDs, field paths, or operation IDs may differ.

An error code representing the same business condition should preserve stable meaning. Clients should not have to string-match messages like "State has changed" to decide whether to recreate a request.

HTTP status may also differ between a command response and a response reading a failed operation, provided the contract clearly distinguishes those two result types.

### 3.2. Do not collapse all failures into one business error

The following cases must be distinguished:

~~~text
Input cannot be decoded.
Input has valid types but breaks field rules.
Caller lacks permission.
Resource/version changed.
Shared quota is no longer sufficient.
Policy source is unreachable.
May have committed, outcome indeterminate.
~~~

If all cases become "Invalid request", clients cannot choose the right recovery behavior and the system loses visibility into control failures.

### 3.3. Command errors differ from negative business outcomes

`POST /requests/{id}/reject` may execute successfully and produce the `REJECTED` state. That is a success of the `reject` command, not an HTTP error simply because the result is not `APPROVED`.

Similarly, a payment operation created and completed with a declined result can be returned as an operation resource with a clear terminal state.

Never label every negative business state as "API error and nothing happened". Recording the operation/decision may itself be the requested effect.

## 4. An illustrative error contract

The example below is a lesson-specific schema, not a claim of one mandatory format for all APIs.

~~~json
{
  "requestId": "req-501",
  "error": {
    "code": "VERSION_CONFLICT",
    "message": "Data has changed. Please reload before submitting your decision.",
    "violations": []
  },
  "execution": {
    "outcome": "NOT_APPLIED"
  },
  "recovery": {
    "action": "REFRESH_RESOURCE"
  }
}
~~~

In the example, `NOT_APPLIED` is used only when the server has grounds that the command did not commit business changes for that attempt, such as being blocked before mutation or a confirmed transaction rollback.

Security logs, attempt logs, or denial records may still be persisted. `NOT_APPLIED` does not mean zero bytes were stored in any system.

### 4.1. Code and message serve different roles

`code` is the machine-readable contract for client branching. `message` is safe human-facing text that may be localized.

Never expose raw exception messages as public codes or public messages. They can contain SQL statements, table names, service accounts, internal policies, or sensitive data.

### 4.2. Outcome must be determined by the server

Never accept `execution.outcome` or `retryable` from the body and echo them back as authoritative conclusions.

Outcome must be grounded in processing boundaries, commit/rollback evidence, receipts, or known operation states. Inspecting exception type alone is not always sufficient to conclude.

When unknown, never fill in `NOT_APPLIED` just to make the response look simpler.

## 5. Semantic error code catalog

The table below is an illustrative contract choice. An API may choose another mapping, but must apply it deliberately and document it with matching semantics.

| Condition | Illustrative HTTP | Public code | Primary recovery guidance |
|---|---|---|---|
| Invalid JSON/type/contract field | 400 | `INVALID_REQUEST` | Fix request |
| Business input rule violation | 422 | `INPUT_RULE_VIOLATION` | Fix field / value combination |
| No accepted authentication | 401 | `AUTHENTICATION_REQUIRED` | Re-authenticate per protocol |
| Actor lacks action permission in disclosable context | 403 | `ACTION_FORBIDDEN` | Stop; do not try other identities/rights |
| Not found or existence not disclosable | 404 | `RESOURCE_NOT_FOUND` | Do not proceed with out-of-scope data |
| State does not allow command | 409 | `RESOURCE_STATE_CONFLICT` | Read valid state / processing path |
| Version no longer matches | 409 | `VERSION_CONFLICT` | Reload and review before new decision |
| Shared refund capacity insufficient | 409 | `REFUND_CAPACITY_EXCEEDED` | Reconcile current data; do not loop endlessly |
| Same idempotency key with different command | 409 | `IDEMPOTENCY_KEY_REUSED` | Look up original intent/result; do not swap keys |
| Rate limit exceeded | 429 | `RATE_LIMITED` | Wait per valid guidance |
| Dependency unavailable | 503 | `DEPENDENCY_UNAVAILABLE` | Recover per outcome and retry contract |
| Unclassified public system error | 500 | `INTERNAL_ERROR` | Rely on outcome/operation; do not assume rollback |
| Command outcome indeterminate | Situational, possibly 503 | `OUTCOME_UNKNOWN` | Query operation or safely retry same intent |

Status codes alone cannot replace `outcome`. The same 503 can occur before an effect or after an external effect has likely happened.

### 5.1. Validation and conflict need stable criteria

In the example:

~~~text
negative amount:
    INPUT_RULE_VIOLATION.

valid amount type, but remaining refundable funds
already consumed by another command:
    REFUND_CAPACITY_EXCEEDED.

stale expectedVersion:
    VERSION_CONFLICT.
~~~

Do not let one endpoint return "not found" for all validations while another returns an internal error from a database constraint for the same rule.

If multiple errors share one public code, keep that group's meaning clear enough that clients do not choose the wrong recovery path.

### 5.2. Duplicates are not always the same error type

Distinguish:

- Retry with same key and same completed command: return saved result under current view permissions.
- Same key, different fingerprint: key-reuse conflict.
- Different key while already `APPROVED`: handle per state/business-idempotency contract.
- Duplicate callback/event already applied: do not apply effect again; handle per event-ingestion protocol.

Never lump all cases under "duplicate" and sometimes return success while other times re-executing the operation.

If the API intentionally treats a repeated action as idempotent with the same result, define recognition criteria and effect bounds. Never return success for differing payloads simply because the resource reached a terminal state.

### 5.3. Do not disclose unnecessary details

`IDEMPOTENCY_KEY_REUSED` should not return the full old payload or details of an out-of-scope target.

`RESOURCE_NOT_FOUND` need not reveal which tenant owns the object. `VERSION_CONFLICT` should include only current data the caller is permitted to view.

Public codes may be coarser than internal reasons. For example, several internal object-access denial reasons may map to a single public error per policy.

## 6. Telling the truth about execution outcomes

### 6.1. Three states of knowledge about a command

A contract may use:

| Outcome | Required basis |
|---|---|
| `NOT_APPLIED` | Confirmed command did not commit business changes, or fully rolled back with no unresolved external effects |
| `COMMITTED` | Confirmed business change / command acceptance per contract is durable |
| `UNKNOWN` | Insufficient evidence to conclude command outcome within committed scope |

`COMMITTED` does not automatically mean every step of the entire workflow has finished. If the API only accepts work, the operation may still be `PENDING` or `RECONCILING`.

Endpoint contracts must state whether they promise accepting an intent or completing an effect. Never use the same word "succeeded" for both creating a job and completing a payout.

### 6.2. DB rollback does not always equal no effect

If an external system was called and then the local transaction failed, a payout may have already occurred.

Never attach `NOT_APPLIED` to the whole command solely because the local DB rolled back. Reconcile the operation and represent the uncertainty accurately.

A safer pattern in many workflows is persisting intent/operation durably before external effects, using stable identifiers and recovering outcomes per contract. That still requires idempotency and state checks at every boundary.

### 6.3. Response-delivery errors after commit

The server may commit and then fail while building or sending the response. If the server still has evidence and can respond, return/allow looking up the recorded result, or state clearly that the command committed instead of claiming nothing changed.

If only a transport error or non-standard infrastructure response remains, the client cannot infer a rollback. The client needs a safe lookup/replay path.

A catch-all turning every exception into `INTERNAL_ERROR` with `outcome=NOT_APPLIED` is wrong.

### 6.4. Already-accepted operations can return accepted instead of a generic error

If the server knows work was durably accepted and is awaiting results, an `accepted` response with `operationId` and `PENDING` state is clearer than "retry from scratch".

Reading an operation can return a successful query response where the operation is `FAILED` or `RECONCILING`. The query's HTTP success does not change the underlying business outcome.

When the outcome is truly unknown, never turn it into a fake success or a definite failure.

## 7. Retry guidance must come with conditions

### 7.1. A single `retryable` boolean is usually too little

Well-defined actions can be used:

~~~text
NONE:
  do not automatically repeat.

REFRESH_RESOURCE:
  re-read and require reviewing new data.

REAUTHENTICATE:
  handle authentication per protocol, then re-verify permissions.

BACKOFF_SAME_COMMAND:
  wait and resend the same intent;
  keep the idempotency key if the endpoint uses one.

QUERY_OPERATION:
  query the original operation/result under current permissions.
~~~

This is contract guidance, not permission for clients to bypass retry limits, permissions, or deadlines.

### 7.2. Retrying by status code alone is insufficient

~~~text
409 VERSION_CONFLICT:
    do not endlessly resend the stale payload.

409 IDEMPOTENCY_KEY_REUSED:
    do not swap keys to force a new request through.

503 before any effect:
    may wait and send the same command per contract.

Timeout when effect may have occurred:
    query or safely replay; do not create a new intent.
~~~

When providing wait guidance such as `Retry-After`, the client must still keep the same intent and respect the state machine. Waiting does not grant extra permissions.

### 7.3. Preserve the original intent's key and fingerprint

Clients must persist enough information about a pending command to avoid generating a new key on every retry click.

The server must scope keys appropriately by tenant/caller/action and compare fingerprints. Deduplication must never become an unauthorized receipt-reading path.

If a command has definitively failed and the user intentionally creates a new request after fixing data, that is a new intent per contract, not indiscriminate automatic retrying.

### 7.4. Missing error bodies are a supported scenario

Gateways can return differently formatted bodies, connections can drop, or responses may never reach the client.

Clients need handling branches for transport errors / unparseable responses. Never treat a missing `error.code` as success or as proof nothing was processed.

For sensitive commands, verification-pending states and operation lookup paths usually need to be designed from the start.

## 8. Check ordering and disclosure policy

### 8.1. Do not let business errors leak out-of-scope objects

An out-of-scope caller should not learn whether a refund exists, is `APPROVED`, or how much remains simply by choosing a different endpoint.

An illustrative logical ordering:

~~~text
Decode sufficiently to process request safely.
Authenticate and resolve tenant per contract.
Load/verify object within permitted scope.
Check action permissions.
Check version, state, and business conditions.
Apply effects within protected boundary.
~~~

Frameworks may organize differently. A syntax error caught early need not wait for every permission check. What matters is not using or disclosing sensitive facts outside authority.

### 8.2. Consistent concealment policy across entry points

If `GET` hides cross-tenant objects with `RESOURCE_NOT_FOUND`, `approve`, `attachment`, or operation-lookup endpoints must not return detailed information about that same object.

Check all of the following:

~~~text
status and public code
message and field violations
attached links/operationId
relevant response headers/metadata
counts, lists, and secondary lookup endpoints
~~~

Matching messages alone does not guarantee defense against all side channels. Caching, queries, and other observable behaviors also need appropriate design.

### 8.3. Choose the primary error deliberately

A request may simultaneously have a stale version and no longer be in `SUBMITTED` state. The contract should have a stable rule for choosing the primary code.

Do not rely on arbitrary iteration order of collection validators. Safe input errors may be aggregated, but do not dump every internal reason just to make the response look thorough.

Messages must reflect checks that actually ran. If the policy source could not be read, do not claim the actor definitely lacked the role or the input was definitely invalid.

## 9. Centralized error mapper, domain preserves business meaning

### 9.1. Avoid having each controller guess status and retry behavior

A design can separate:

~~~text
Domain/application:
  emits failures with defined reasons,
  preserving necessary facts and origins.

Error catalogue:
  defines public codes, status groups, and message keys.

Disclosure policy:
  selects information the caller is permitted to see.

Execution evidence:
  provides knowledge of commit/rollback/operation.

Transport adapter:
  builds responses and headers per protocol.
~~~

The domain does not need to know localized phrasing or specific HTTP structures. The HTTP adapter must also never infer financial outcomes solely from exception names.

### 9.2. Java illustration of a mapper

The code below uses hypothetical types and is not a standalone program or configuration for a specific framework.

~~~java
ApiErrorResponse toApiError(
        Failure failure,
        ErrorContext context,
        ExecutionEvidence evidence) {

    var outcome = evidence.forCommand(context.commandId())
            .verifiedOutcomeOrUnknown();

    var publicFailure = disclosure.toPublicFailure(
            failure, context);

    var definition = catalogue.forCodeOrInternalError(
            publicFailure.code());

    var violations = fieldErrors.forCaller(
            publicFailure, context);

    var operationReference = operations.referenceIfAllowed(
            evidence, context);

    var recovery = recoveryRules.choose(
            definition, outcome,
            operationReference, context);

    var body = new ErrorEnvelope(
            context.serverRequestId(),
            new ErrorBody(
                    definition.code(),
                    messages.safeMessage(
                            definition.messageKey(),
                            context.locale()),
                    violations),
            new ExecutionInfo(
                    outcome, operationReference),
            recovery);

    return new ApiErrorResponse(
            definition.httpStatus(), body);
}
~~~

Key points:

- `Failure` comes from trusted processing paths; never take public code/status self-declared by the client.
- `outcome` does not default to `NOT_APPLIED` when evidence is missing.
- Disclosure may collapse multiple internal access reasons into one generic public error.
- Messages use permitted data/parameters without interpolating raw exception text.
- Operation references appear only when the caller is allowed to know/query them.
- Recovery depends on `outcome`, not just the HTTP code.

If a code is unrecognized, the fallback must be a safe system error with an outcome matching what is known. Never reflect class names or stack traces.

### 9.3. Mappers must not contradict evidence

A `VERSION_CONFLICT` from an unwritten attempt that attaches a committed receipt from a different command indicates a binding bug.

Link evidence to the exact command/attempt. Never grab "the user's latest operation" to infer the outcome of arbitrary requests.

If data conflicts, log a protected diagnostic event and return an appropriately cautious outcome. Do not arbitrarily alter reasons or outcomes just to make them look consistent.

### 9.4. HTTP protocol contracts must still be respected

A common JSON structure does not mean every response has a body. For example, `HEAD` returns no response body; status and related metadata must still remain consistent with the protocol.

Adapters must also preserve headers required by the situation/protocol, such as authentication challenges, supported methods, or appropriate retry-wait instructions.

Error consistency does not mean forcing every endpoint and transport to emit the exact same JSON snippet regardless of semantics.

## 10. Errors must match transaction boundaries

### 10.1. Do not catch and return an error as a transaction's successful return value

Dangerous pattern:

~~~text
Begin transaction.
Modify entity.
Catch validation error and return error response normally.
Transaction wrapper sees no rollback signal.
Data may still be committed.
~~~

Choose a mechanism so failures trigger rollback when required by contract. Typically, responses are built after the transaction finishes with a known outcome.

Never rely on an error HTTP status to assume the DB will roll back automatically.

### 10.2. Check before writing and roll back when mandatory steps fail

Permissions, state, version, and invariants must be checked on protected data. If mandatory audit/outbox writes fail, all related local changes must roll back by design.

Only after knowing the rollback took effect and no unresolved external effects exist should `NOT_APPLIED` be declared.

A post-commit serialization error needs different handling from a pre-commit validation error, even if both appear as HTTP 500 to an outer layer.

### 10.3. Denial logs and success audits do not mean the same thing

Security/attempt events may need to be saved even when the command rolls back.

That does not contradict `NOT_APPLIED` defined for the command's business effect. However, the log must clearly record `denied`, `failed`, or `rolled back`; never create an `approved` audit merely because a check branch was reached.

If success evidence is mandatory, it must commit consistently with the change. A line received by a remote logger does not prove the DB committed.

## 11. Same semantics across sync, async, and batch

### 11.1. Synchronous commands vs. reading operations

Example of the same revision conflict:

~~~text
Synchronous command:
  response 409, error.code=VERSION_CONFLICT.

Asynchronously accepted job:
  POST returns accepted and operationId.
  GET operation returns query success,
  operation.state=FAILED,
  operation.error.code=VERSION_CONFLICT.
~~~

The two responses do not need the same HTTP status. Public code and interpretation of the business condition remain consistent.

Do not return a query HTTP error merely because the operation being read has a `FAILED` outcome, if reading the resource itself succeeded per contract.

### 11.2. Callbacks/messages have their own delivery outcomes

A message `ACK` or callback receipt response carries delivery-protocol meaning, not proof the whole workflow succeeded.

Acknowledge processing only under durable conditions required by the protocol. Business outcomes must be persisted to the related operation/event and not lost due to a retry.

Unauthenticated or misbound callbacks must not be recorded as valid business outcomes. Never "always return 2xx" to mask all errors and skip reconciliation.

### 11.3. All-or-nothing vs. partial batches must be explicit

If a batch is all-or-nothing:

~~~text
One error causes the batch to be rejected/rolled back.
Do not report succeeded items if the transaction did not commit.
~~~

If the batch allows partial outcomes:

~~~text
Each item has result/error/outcome and proper identifier.
Summary reflects counts of succeeded, failed, and indeterminate.
Client knows which items may be queried/retried.
~~~

A batch success envelope must not display "all items succeeded" when errors actually occurred. Never attach `NOT_APPLIED` to the whole batch if some items committed.

Do not return out-of-scope item/resource IDs just to explain errors. Scope must still be checked per target along with aggregate constraints.

### 11.4. Aliases, API versions, and clients

The same command via another REST route, mobile app, or internal tool should retain the same business error semantics, even with different transport adapters.

Changing status/recovery or reusing an old code for a new condition can alter client retry behavior. Manage these as contract changes, not simple wording edits.

Clients encountering an unknown new code must have a safe fallback: show an appropriate message, treat the outcome as unknown, and look it up when needed. Never treat an unrecognized code as success or automatically retry with a new key.

## 12. Testing error contracts and real consequences

### 12.1. Fixtures should establish clear boundaries

Prepare:

~~~text
Two tenants with isolated data.
Actor permitted to read but not approve.
Reviewer authorized on a subset of objects.
Resources across multiple states and versions.
A shared limit for concurrent requests.
Observable receipt/operation/audit/outbox records.
Simulated dependency able to commit an effect and drop the response.
~~~

Test both failures guaranteed to produce no effect and failures with unknown outcomes.

### 12.2. Scenario matrix

| Scenario | What must be verified |
|---|---|
| Invalid JSON or out-of-contract field | Code/status/field errors match catalog; no side effects |
| Valid input types breaking business rule | Classified by input rule, not raw DB error |
| Actor lacks action permission | State unchanged; public error leaks no out-of-scope policy/role |
| Non-existent object vs. cross-tenant object | Same concealment policy applied across endpoints |
| Disallowed state and stale version | Primary code follows specified precedence |
| Two requests compete for shared limit | Losing command receives proper conflict error; invariant intact |
| Same key / same payload after commit | Safely returns original result; no extra effects |
| Same key / different payload | `IDEMPOTENCY_KEY_REUSED`; no out-of-scope old payload disclosed |
| Policy/dependency fails before mutation | Does not become invalid input or default allow |
| Timeout after external system may have executed | Does not declare `NOT_APPLIED` without evidence |
| Confirmed transaction rollback, no external effect | Outcome accurately reflects `NOT_APPLIED` |
| Response failure after commit | Does not claim command rolled back; client has recovery path |
| Job accepted while processing still pending | Does not claim completed; operation queryable in scope |
| Failed operation read successfully | Distinguishes query HTTP success from operation result |
| Partial batch | Per-item error/outcome accurate; summary does not hide committed items |
| All-or-nothing batch with one failing item | No items commit outside contract |
| Message/locale changes | Public code and recovery retain same semantics |
| Exception containing internal data | Leaks no stack trace, SQL, secret, or out-of-scope object |
| Gateway returns non-schema body | Client does not treat as success or definitely unprocessed |
| Client encounters new public code | Safe fallback; does not create new key to retry |

### 12.3. Checking stable relationships

Not every request ID or message sentence has to be identical. Verify:

~~~text
public code matches disclosable condition
HTTP status matches catalog/transport contract
outcome matches evidence of the exact command
recovery does not recommend actions contradicting outcome
operation link appears only within permitted scope
field violations contain no out-of-contract data or internal fields
~~~

A test checking only that JSON has a `message` fails to catch retry or disclosure bugs.

### 12.4. Testing rollbacks by re-reading

For version, permission, or mandatory-step failures prior to external effects, re-read in a new transaction:

~~~text
state and version do not reflect a successful change
no decision/reservation from the blocked command
no outbox/job executing the rejected intent
no fake success receipt
no out-of-contract success audit
~~~

Attempt/security events may be stored separately.

Do not merely assert a 409 or 500 response. A handler can return an error yet still commit because an exception was swallowed.

### 12.5. Two failure points that must be tested separately

**Point A: pre-commit**

~~~text
Execute mutation inside transaction.
Inject failure at mandatory step.
Verify rollback and absence of external effects.
Command outcome may be NOT_APPLIED.
~~~

**Point B: post-commit before response reaches client**

~~~text
Command committed with receipt/operation.
Block or drop response.
Client executes lookup/replay path.
Verify no additional decision/operation/effect.
~~~

Never use the same "throw exception" mock to represent both without simulating committed state.

### 12.6. Dependency produced an effect but response was lost

Use a stateful fake provider:

~~~text
1. Server sends operation P with a stable identifier.
2. Fake provider records effect for P.
3. Connection drops before server concludes outcome.
4. Server preserves indeterminate/reconciling state per contract.
5. Client queries or retries the same intent.
~~~

Outcomes to verify:

- No definitive "not executed" message when evidence is insufficient.
- No new operation created solely because of timeout.
- Reconciliation links the exact `P` and authoritative data.
- One execution at the provider never turns into two effects because the client followed misleading error guidance.
- Once a final result arrives, operation and internal data update consistently.

Having a provider call throw an exception before recording anything fails to uncover this scenario.

### 12.7. Testing information hiding across paths

Using the same out-of-scope caller, attempt reading, editing, approving, fetching attachments, and querying operations tied to an object they are not permitted to know about.

Verify consistency of public code/status per policy, and confirm no tenant name, owner, amount, or state leaks in messages, violations, or links.

For callers with view permission who lack action permission, errors can be more specific per contract. Not every error has to look identical regardless of view access.

## 13. Practical scenario: retrying on an error changed the intent

A client sends a sensitive command with key `K1`. The server commits, but the response never reaches the client.

A client-side error handler has the rule:

~~~text
If timeout or 5xx:
    generate new key;
    resend same data.
~~~

If the business permits multiple independent requests, `K2` can look like a valid new intent. Key-based idempotency alone cannot tell that `K1` and `K2` came from the same original click.

Proper design:

1. Preserve `K1` and original command content while the outcome is unknown.
2. Query the operation/receipt through an authorized path.
3. If retries are supported, send the same intent and key per contract.
4. Only create a new intent after an explicit business decision, never automatically in a generic error handler.
5. The server still keeps state machines, invariants, and business keys for cases requiring business-level deduplication.

Error consistency helps clients behave properly; it does not by itself block every duplicate intent with a new key or replace server-side invariants.

### 13.1. A retry error does not cancel the original outcome

Suppose the client reuses `K1` yet accidentally modifies the payload. The server returns `IDEMPOTENCY_KEY_REUSED` and `NOT_APPLIED` for the mismatched attempt.

This does not say the original `K1` command never happened. The original result may have committed.

Response and recovery must guide toward inspecting the original intent; never advise changing the key to "fix the error" without knowing the prior outcome. The UI must also not overwrite a successful history with "nothing happened" based solely on the new attempt's error.

### 13.2. Version conflicts require review, not just updating the version number

If the server returns `VERSION_CONFLICT`, the client must not fetch the new version and blindly resend the same decision against content that may have changed.

The reviewer may have seen an amount of 10 million, while the new revision is 100 million. A business review/re-confirmation flow is required.

A stable error code is only useful when recovery guidance preserves the original decision's meaning.

## 14. Observing errors to detect anomalies

Errors can be aggregated by action, public code, internal reason, outcome, and processing stage.

Patterns worth investigating include:

- `NOT_APPLIED` outcome alongside a committed event/operation for the same attempt.
- Permission-denied command where data still changed.
- Spikes in version errors paired with continuous automatic retries.
- Many new keys appearing right after `OUTCOME_UNKNOWN`.
- Endpoint aliases returning different codes/recoveries for the same condition.
- Batch reporting success while items went unexecuted.
- Rising dependency error rates while clients receive `INPUT_RULE_VIOLATION`.
- Internal details appearing in public messages.

Correlation IDs must be governed and permission-checked during lookups. A `requestId` known to the caller is not permission to read logs.

Avoid turning every `resourceId`/`requestId` into unbounded metric labels. Structured logs and permission-gated lookup tools are usually better suited for detailed investigation.

## 15. Managing the error contract as part of the API

A catalog entry can record:

~~~text
Public code:
What the condition means:
Conditions not covered by this code:
HTTP mapping by endpoint type:
Message key and safe parameters:
Disclosable violations:

Possible accompanying outcomes:
Evidence required to select outcome:
Permitted recovery:
Operation lookup scope and permissions:
Compatibility when adding/modifying code:
Response and durable-data test cases:
~~~

Never change the meaning of an active code just to reuse its name. Never force every client to maintain per-endpoint exception lists without a business reason.

Clearly document which responses are application-controlled and how clients should handle transport or infrastructure errors outside the schema.

Documentation and tests should also cover forbidden behaviors, such as not retrying with a new key when the outcome is unknown.

## 16. Self-check questions

1. By what criteria does your API distinguish input, permission, state, and dependency errors?
2. Is an HTTP 500 or timeout enough to prove a command did not commit?
3. Based on what evidence is `NOT_APPLIED` chosen, and does it cover external effects?
4. Does `COMMITTED` on a command mean the entire workflow is finished?
5. Do clients automatically swap idempotency keys after generic errors?
6. How could an error on a retry be mistaken for the state of the original command?
7. Are cross-tenant objects leaked through error codes, field details, or operation links?
8. How are failed operations distinguished from failed operation-lookup queries?
9. Which tests prove error responses match committed data rather than just having valid JSON shape?

A reliable error contract keeps **the failure condition, known outcome level, and permitted recovery action** consistent. Clients can retry and continue workflows accurately only when the API never asserts more than the system actually knows.
