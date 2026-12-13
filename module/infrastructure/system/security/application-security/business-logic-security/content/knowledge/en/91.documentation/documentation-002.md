# State transition documentation

This lesson belongs to the **Documentation** chapter of the business logic security module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`). It focuses on how to document object lifecycles and state transition conditions to protect business rules against step skipping, post-approval data tampering, unauthorized actions, or duplicate execution.

A diagram with boxes like `DRAFT → APPROVED → COMPLETED` provides an overview, but does not answer who may approve, which version was approved, when cancellation is allowed, or whether retries create additional effects. Undocumented parts often become differing assumptions among API developers, worker authors, testers, and operations.

**State transition documentation** must describe the contract of each state transition: source, target, actor, conditions, data changes, effects, errors, and evidence. Documentation is valuable when it is specific enough to implement, test, and explain incidents without guessing missing rules.

After this lesson, you should be able to:

- Define states based on business truth and object boundaries.
- Distinguish commands requesting action from events recording what has happened.
- Write state transition tables with object-level permissions, guards, and invariants.
- Specify transactions, execution acceptance points, and external side effects.
- Document retries, idempotency, concurrency, timeouts, and unknown outcomes.
- Turn rules into passing, blocked, and failure test cases.
- Maintain links across documentation, policy, code, migrations, and operational evidence.

## 1. State transition documentation is a security contract

A business object may pass through multiple steps, yet only a subset of paths is permitted. An abuser might call the final API directly, submit forged states, reuse an old approval, or run two commands concurrently.

Documentation must make clear which conditions are enforced server-side, rather than merely describing UI operation order.

OWASP Transaction Authorization recommends controlling allowed state transitions, preserving the order of approval workflows, and checking before execution. This lesson uses those goals to construct concrete transition contracts. [OWASP: Transaction Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

Example of an incomplete description:

~~~text
The user clicks Approve so the request transitions to APPROVED.
~~~

A clearer, testable statement:

~~~text
A checker with permission on the right tenant and request approves
a request currently in PENDING_APPROVAL at the read workflowVersion.
The checker must be independent from the maker per policy.
Approval binds to contentVersion and the reviewed critical data.
If a concurrent update changes the version, do not commit the stale approval.
~~~

The difference lies in the ability to determine valid decisions, cases that must be blocked, and effects permitted to occur.

## 2. Lock down boundaries and vocabulary before drawing diagrams

### 2.1. Identify the object that owns the lifecycle

In the running example, the primary object is the **refund request**. The original order, approval, provider dispatch attempt, and ledger relate to it, but do not necessarily share a single status enum.

Documentation should record:

| Attribute | Question to answer |
|---|---|
| Object | Does this state belong to the request, payment, or execution attempt? |
| Scope | Is the identifier unique per tenant or system-wide? |
| Authoritative source | Which service and data determine the business state? |
| Consistency boundary | Which records change in the same transaction? |
| External source | What does the provider confirm and how does the system verify it? |
| Version | Do content version and workflow version have the same meaning? |

Avoid using a provider's `status` directly as the internal state when both sides have different semantics. For example, a provider reporting "accepted" may only mean accepted for processing, not that the refund succeeded.

### 2.2. Distinguish commands, events, and transitions

~~~text
Command:
  ApproveRefund, RequestExecution, CancelRefund.
  A request; may be rejected.

Event:
  RefundApprovalCommitted, ProviderRefundConfirmed.
  Records an occurrence based on verified evidence.

Transition:
  Source state + command/event + context
  → decision + target state + permitted changes/effects.
~~~

Receiving an HTTP request does not mean the command was accepted. An event named "confirmed" from an unauthenticated source is also not yet considered business truth.

### 2.3. Separate three types of versions

| Type | Purpose |
|---|---|
| `contentVersion` | Identifies critical content such as amount, currency, and recipient submitted for approval |
| `workflowVersion` | Detects concurrent modifications of the aggregate and state transitions |
| `policyVersion` | Explains the rule set used for the decision |

A transition `APPROVED → QUEUED` may increment `workflowVersion` while preserving `contentVersion`. Do not invalidate approval merely by confusing these two versions; nor should an old content version be used to ignore workflow concurrency.

## 3. Define states by what has become true

The example below is a lesson contract, not a mandatory workflow for every refund system.

| State | What the state asserts | What must not be inferred automatically |
|---|---|---|
| `DRAFT` | Content is being drafted, no approval exists for execution | The maker already has permission to execute |
| `PENDING_APPROVAL` | A content version has been submitted for checker review | A checker has agreed |
| `APPROVED` | Approval exists for specific content per policy | Approval remains valid at all future times |
| `QUEUED` | Execution acceptance decision has committed with a durable intent | Command has reached provider or created an effect |
| `SUBMITTED` | Provider confirmed receipt of the operation, no final outcome yet | Refund has succeeded |
| `UNKNOWN` | Insufficient grounds to conclude the outcome of an execution that may have gone out | Definitely failed or definitely unsent |
| `SUCCEEDED` | Verified success outcome has been recorded | Can rerun the same operation to "sync" |
| `FAILED` | Final outcome confirms no refund effect created for this operation | Any HTTP error suffices to assign this state |
| `REJECTED` | Checker rejected the request under the workflow | Can bypass approval by editing status |
| `CANCELLED` | Request validly cancelled before execution acceptance boundary | A command already received by provider was also cancelled |

In this contract, `SUCCEEDED`, `FAILED`, `REJECTED`, and `CANCELLED` are terminal states. A new business operation, if permitted, requires its own identity and checks; do not reopen a terminal object by updating its status.

### 3.1. Do not let one enum hide multiple state dimensions

Separate tracking may be needed for:

~~~text
businessState: request lifecycle.
dispatchAttempt: claimed, sending, response received, or outcome lost.
operationalHold: whether temporarily held due to an incident.
evidenceStatus: whether outcome has sufficient evidence or awaits reconciliation.
~~~

For instance, a request may still be `QUEUED` while an operational hold is active. A hold does not mean the request is cancelled or the provider failed. Each dimension needs its own semantics and guards, avoiding a massive enum with every combination or losing critical facts.

## 4. Document invariants across the entire lifecycle

Before listing each edge, write what must always be protected in scope:

1. An actor may only act on objects within their permitted tenant and scope.
2. The checker is independent from the maker per the identity unit required by policy.
3. Approval applies only to the exact request, `contentVersion`, and approved critical data.
4. Refunded amount plus unfinalized reserved amounts must not exceed the original order's refundable value.
5. One business operation does not create duplicate effects due to retries or redelivered messages.
6. An unknown outcome must not be turned into a failure merely to resend.
7. Terminal states do not regress due to stale events or duplicate callbacks.
8. Successful state transitions, decision links, and event publication intents must remain consistent within the designed boundary.

If a valid edge violates an invariant on a related object, checking only the request's state is insufficient. For example, two different refund requests reserving against the same order require concurrency control at the shared limit source.

For each invariant, note where it is enforced: authorization service, aggregate, update statement, unique constraint, ledger, or provider adapter. Documentation must not imply that a UI guard protects all execution paths.

## 5. Overview diagram and diagram limitations

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> DRAFT: edit
    DRAFT --> PENDING_APPROVAL: submit
    PENDING_APPROVAL --> APPROVED: approve
    PENDING_APPROVAL --> REJECTED: reject
    PENDING_APPROVAL --> DRAFT: amend
    APPROVED --> DRAFT: amend
    APPROVED --> PENDING_APPROVAL: resubmit
    DRAFT --> CANCELLED: cancel
    PENDING_APPROVAL --> CANCELLED: cancel
    APPROVED --> CANCELLED: cancel
    APPROVED --> QUEUED: request execution
    QUEUED --> SUBMITTED: provider accepted
    QUEUED --> UNKNOWN: result uncertain
    SUBMITTED --> UNKNOWN: result uncertain
    QUEUED --> SUCCEEDED: verified success
    SUBMITTED --> SUCCEEDED: verified success
    UNKNOWN --> SUCCEEDED: verified success
    QUEUED --> FAILED: verified final no effect
    SUBMITTED --> FAILED: verified final no effect
    UNKNOWN --> FAILED: verified final no effect
    SUCCEEDED --> [*]
    FAILED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
~~~

The diagram shows the edges that may be considered. It does not grant permission to traverse an edge and does not contain enough guards to implement.

The direct `QUEUED → SUCCEEDED/FAILED` edges are intentional: a final outcome may arrive before the service persists the intermediate acknowledgement. The system must still correlate the exact operation, verify the source, and handle concurrency, rather than blocking a genuine outcome merely because an intermediate state is missing.

`UNKNOWN` applies only when there is basis that an execution attempt may have occurred with an unclear result. A job that has never been attempted and is only waiting in a queue does not automatically become `UNKNOWN` simply from waiting a long time.

## 6. The transition table is the detailed contract

Each row has an ID to link to code, tests, and evidence. In the table, maker/checker are business roles resolved from an authoritative identity; role names do not replace object-level permissions.

| ID | Source → target | Command/event | Actor and primary guards | Permitted changes/effects |
|---|---|---|---|---|
| T-01 | DRAFT → DRAFT | EditDraft | Authorized maker, matching version, valid data | Increment `contentVersion` and `workflowVersion`; no execution intent created |
| T-02 | DRAFT → PENDING_APPROVAL | SubmitForReview | Authorized maker; complete content, matching version | Record snapshot submitted for review |
| T-03 | PENDING_APPROVAL → APPROVED | ApproveRefund | Checker with object-level permission, independent from maker, matching snapshot/version | Record approval and decision basis; do not dispatch to provider |
| T-04 | PENDING_APPROVAL → REJECTED | RejectRefund | Authorized checker meeting workflow separation | Record rejection; terminate request |
| T-05 | PENDING_APPROVAL/APPROVED → DRAFT | AmendRefund | Authorized maker, execution not yet accepted, matching version | Update content, increment `contentVersion`, invalidate active approval link |
| T-06 | APPROVED → PENDING_APPROVAL | ResubmitForReview | Authorized maker, execution not yet accepted | Resubmit same content for fresh review; old approval cannot be used for this submission |
| T-07 | DRAFT/PENDING_APPROVAL/APPROVED → CANCELLED | CancelRefund | Actor with cancel permission, matching version, before execution acceptance boundary | Terminate request; do not send new command |
| T-08 | APPROVED → QUEUED | RequestExecution | Actor with execute permission; approval matches content and is still valid at decision point; sufficient limit | Reserve funds, bind operation/idempotency, consume approval usage right, and write outbox consistently |
| T-09 | QUEUED → SUBMITTED | ProviderAccepted | Trusted handler; acknowledgement belongs to right operation and no final outcome exists | Record provider reference; do not declare success |
| T-10 | QUEUED/SUBMITTED → UNKNOWN | ExecutionResultUncertain | Corresponding attempt exists and lacks final outcome grounds | Keep operation link and necessary reservation; require reconciliation |
| T-11 | QUEUED/SUBMITTED/UNKNOWN → SUCCEEDED | VerifiedRefundSuccess | Outcome verified, right scope/operation/amount, effect not yet recorded | Record completion, move corresponding reservation to refunded; emit event consistently |
| T-12 | QUEUED/SUBMITTED/UNKNOWN → FAILED | VerifiedFinalNoEffect | Authoritative final outcome proving no effect created for operation | Record final failure and release reservation per policy |

Any unlisted edge is denied by default or must be clarified before being permitted. Never assume an admin role may set any target state arbitrarily.

### 6.1. Self-transitions and no-ops differ

T-01 keeps the same state name while changing valid data, with corresponding versioning and audit. A duplicate success callback after `SUCCEEDED` may simply return the stored outcome without creating a new business transition or incrementing `workflowVersion` under this contract.

Do not use generic self-transitions like `ANY → ANY` to let all commands pass. Every case that stays in the same state must still specify whether data or effects change.

### 6.2. Source state does not replace all guards

T-08 is considered only from `APPROVED`, yet it still requires object permissions, matching-version approval, appropriate time source, limit availability, and deduplication. A request in `APPROVED` can still be blocked because the approval expired or the data mismatches.

Similarly, provider events may be applied only after source authentication, designed replay protection, and operation correlation. A client calling an endpoint and sending `state=SUCCEEDED` does not produce evidence to follow T-11.

## 7. Writing a complete transition specification

T-08 is a critical boundary: the system takes responsibility for executing an approved request. A specification may use the following template. This is a documentation example, not an executable configuration for a specific framework.

~~~yaml
transitionId: T-08
name: Accept refund execution
sourceState: APPROVED
targetState: QUEUED
trigger: RequestExecution
authority: refund-application-service
identityScope: authenticated tenant and authorized refund request
input:
  - requestId
  - approvalId
  - expectedWorkflowVersion
  - idempotencyKey
guards:
  - actor may execute this request in this tenant
  - stored state and workflow version match
  - approval binds the current reviewed content
  - approval is usable at the authoritative decision point
  - refundable balance can be reserved without violating the shared limit
  - a new operation is not created for an existing idempotent command
atomicChanges:
  - create the durable execution intent
  - bind and consume the approval for that intent
  - reserve the refundable amount
  - change request state and workflow version
  - store the idempotency result and outbox intent
externalEffects:
  - dispatched asynchronously using the committed operation identity
denialEffects:
  - no new execution intent or financial reservation
  - record the denied attempt according to the audit contract
recovery:
  - retry reads the existing operation for the same command
  - uncertain external outcomes are reconciled before any new send
~~~

Production documentation needs to bind actual field/statement/handler names and reason codes per the system's contract. The `guards` section must not turn into generic labels lacking enforcement points.

### 7.1. Commonly omitted fields

| Topic | Question the specification must answer |
|---|---|
| Critical data | Where do amount, currency, and recipient come from; can the client edit them in the command? |
| Time point | Must approval be unexpired at acceptance or until the external effect is created? |
| Contention | If the request or shared limit changes between read and write, who wins? |
| Dependency failure | If permissions, time, or policy cannot be verified, deny or hold? |
| Idempotency | How are same key/same payload, different payload, and in-flight keys distinguished? |
| Evidence | Which events are merely attempts, and which prove a committed decision? |
| Recovery | Who reconciles `UNKNOWN` and what grounds allow a final conclusion? |

In the example, the `RequestExecution` command does not allow changing the amount or recipient. API documentation must state how disallowed fields are handled: rejected per schema or defined policy; never mass-assign payloads into the aggregate.

### 7.2. Pinning down approval validity timing

The lesson contract chooses to check approval at the **execution acceptance decision point** in T-08. Approval is bound and consumed for the durable intent; the worker uses that intent to execute. This is not a promise that the provider finishes before the approval deadline.

The instant used for the guard is taken from an authoritative source per design; it is not automatically identical to the physical commit time. Documentation must record this limitation, the time source, and behavior when trust is insufficient.

If a real business requires permissions or approval to still be valid at external dispatch, an extra guard must be added at that boundary along with handling for post-T-08 expiration and impacts on the reservation. Do not let the API and worker silently use two different time contracts.

A validly accepted intent is not automatically erased just because a message is delivered late. New restrictions such as emergency locks or pre-execution revocations must have their own documented policy, enforcement point, and recovery path.

## 8. Documenting object-level permissions and guards

### 8.1. Permission matrices must include scope

| Action | Typical actor | Additional conditions |
|---|---|---|
| Draft/edit content before execution | Authorized maker | Right tenant, right object, permitted state, and matching version |
| Approve/reject | Authorized checker | Separated from maker and right resource scope |
| Accept execution | Caller with execute permission or delegated service | Valid approval, limit, and operation |
| Record provider outcome | Trusted technical handler | Verify evidence and match right operation |
| Reconcile | Recovery-authorized service/staff | Must not turn result lookup into a new command dispatch |
| Special data repair | Defined administrative workflow | Narrow scope, evidence, and controls per separate policy |

Do not write "admin can do everything" in place of a recovery contract. Administrative paths can create effects similar to normal paths and therefore also need invariant protection and proper audit.

### 8.2. Data sources for guards

~~~text
tenant/actor:
  from authenticated context and authoritative server data.

state, workflowVersion, contentVersion:
  from durable data read/written per chosen concurrency mechanism.

approval:
  from record bound to reviewed critical snapshot.

limit:
  from shared control source with protection against over-reservation.

provider outcome:
  from authenticated callback/lookup matched against content.
~~~

Client-supplied `tenantId`, `role`, `approved`, `state`, or `now` fields are not trustworthy grounds by themselves. An API may accept an object identifier, yet must still resolve permissions on that object server-side.

### 8.3. Guard errors are also a branch to document

Distinguish:

- Guard returns false: sufficient grounds to deny the specific business condition.
- Guard source unavailable or untrusted: insufficient grounds to decide.
- Technical error after commit: may need to return or look up an already existing operation.

Do not lump every exception into request `FAILED`. A policy-fetch failure before T-08 may leave the request in `APPROVED` with a deferred attempt; it does not prove an execution failed at the provider.

## 9. Transactions and concurrency must be described concretely

### 9.1. Separating pure checks from effective decisions

~~~text
Read request in APPROVED.
Check that approval is still usable.
Two concurrent requests both see the condition as true.
Both create different operations if there is no shared control.
~~~

A valid transition table does not prevent races. Documentation must specify whether the decision point is protected by versioning, locking, conditional updates, unique constraints, or an equivalent mechanism.

The following SQL only illustrates binding state/version on the request. Named parameters must be bound by the data access layer:

~~~sql
UPDATE refund_request
SET business_state = 'QUEUED',
    workflow_version = workflow_version + 1,
    execution_operation_id = :operationId
WHERE tenant_id = :tenantId
  AND request_id = :requestId
  AND business_state = 'APPROVED'
  AND workflow_version = :expectedWorkflowVersion;
~~~

If affected rows equal 0, execution must not continue to the provider as if it had won. The service must resolve the conflict, current state, or idempotency outcome per contract, after checking permissions.

The statement above does not yet check approval, limits, or duplicate operation creation. Those conditions must reside within an appropriate consistency boundary together with intent creation, reservation, and outbox. Do not copy the SQL snippet and assume all of T-08 is protected.

### 9.2. Describing conflicts between commands

| Contention | Outcome to enforce |
|---|---|
| Approve and amend | Do not create approval for content altered outside the reviewed snapshot |
| Cancel and request execution | Only one valid decision wins at the shared boundary; never both cancel successfully and accept new execution |
| Two execution requests with different keys on the same request | Only one operation accepted per once-only contract |
| Two different refund requests on the same order | Total reserved and refunded does not exceed shared limit |
| Success callback and timeout handler | Final outcome does not regress to `UNKNOWN` |
| Two differing provider outcomes | Do not overwrite arbitrarily; require verification and conflict resolution rules |

Documentation should state how version conflicts are handled: return error to caller, retry with re-checking, or look up existing result. Retries must not bypass the guard that just failed.

### 9.3. Internal transactions do not cover the provider

Committing data and outbox in the same transaction helps keep intent consistent. External dispatch still has crash windows, timeouts, and duplicate delivery.

Do not hold database transactions open while waiting for human approval or prolonged reconciliation. Do not describe an internal rollback as a way to revoke an effect already accepted by the provider. If compensation is needed, documentation must define a compensating business operation with its own identity, permissions, and invariants.

## 10. Asynchronous flows and unknown states

### 10.1. Every boundary needs a failure story

| Failure point | What may have happened | How recovery is documented |
|---|---|---|
| Before T-08 commit | No durable execution intent exists | Retry command per idempotency; do not guess it was accepted |
| Committed but HTTP response lost | Intent already exists | Look up by operation/key; do not create new intent |
| Outbox not yet dispatched | Request is `QUEUED` but not yet picked up by dispatcher | Redeliver committed intent keeping the same identity |
| Worker dies before dispatch verified as not started | No external effect created per existing evidence | Reclaim work per claim and deduplication mechanism |
| Worker dies or times out after point where send may have occurred | Provider may have acted but no result exists | Keep operation, transition to `UNKNOWN` when grounds suffice, reconcile before any new send |
| Provider acknowledged receipt without final outcome | `SUBMITTED` still awaiting conclusion | Poll/callback per contract; do not treat pending as failure |
| Outcome committed, consumer receives event again | Effect already recorded | No-op by event/operation identity; do not record extra effect |

It must be known how "point where send may have occurred" is identified—via an attempt record, dispatcher protocol, or specific evidence. A bare `QUEUED` state is insufficient to conclude no request went out if a worker can crash before saving an acknowledgement.

### 10.2. `UNKNOWN` is an investigation duty, not a license for fresh retries

Recovery documentation must state:

~~~text
Who owns the unknown operation?
By which identifier is the provider queried?
Which outcome is considered final and authoritative?
Is a missing record in one lookup enough to conclude no effect was created?
Are reservations/limits held or released while waiting?
When the provider cannot conclude, which workflow handles further resolution?
~~~

In the lesson contract, `UNKNOWN` holds the necessary reservation and does not automatically transition to `FAILED` on timeout. Taking T-12 requires appropriate final evidence, not merely "no result seen" from a potentially lagging source.

If the same operation must be resent, safety conditions and provider-side deduplication contracts must be explicitly described. Never assume an internal key automatically protects all external effects or lasts indefinitely at the provider.

### 10.3. Late-arriving and conflicting outcomes

After `SUCCEEDED`, duplicate callbacks with the same outcome are recognized and create no new transition. Stale callbacks reporting pending must not revert the request to `SUBMITTED`.

In this model, a late receipt acknowledgement arriving when the request is already `UNKNOWN` may add evidence, yet is insufficient for a final conclusion or to open an `UNKNOWN → SUBMITTED` edge. How that supplementary information is stored must be defined separately from `businessState` changes.

If a new outcome contradicts a stored terminal state, isolate, reconcile, and apply controlled remediation workflows. Do not silently ignore credible new evidence, nor allow callbacks to arbitrarily overwrite terminal states.

## 11. Idempotency and the meaning of repeated commands

| Situation | Contract to document |
|---|---|
| Same key, same content, outcome exists | Return/look up corresponding outcome after checking permissions; create no new operation |
| Same key, different content | Report conflict; do not modify old operation into a new intent |
| Same key, in progress | Return in-progress status or bounded wait/lookup instructions |
| Different key, same already-accepted request | State/business constraints still block a second acceptance |
| Key past retention | Do not infer the object may be re-executed; evaluate durable state and business identity |
| Message redelivery | Distinguish a new attempt from an existing business operation |

The command fingerprint should include scope-meaningful data: action, tenant, request, approval, and relevant content. Do not use a global key missing tenant or lacking payload binding.

Documentation must also distinguish "receiving the same outcome again" from "re-running current checks to create a new effect." For example, retrying T-08 after an approval expires may return a previously validly accepted operation; this does not authorize a new command using an expired approval.

Idempotency does not replace authorization. Someone who knows another's operation ID or key must still be blocked from unauthorized access and actions.

## 12. Explicitly listing denied paths and API contracts

Documentation containing only successful edges leaves many security behaviors unspecified. Deliberate invalid requests must be enumerated:

| Attempted operation | Reason to block per contract | Effects that must not occur |
|---|---|---|
| `DRAFT → QUEUED` via `RequestExecution` | Not yet approved | No operation, reservation, or execution outbox created |
| Setting `state` in payload to `APPROVED` | Client does not decide authoritative source state | No self-generated approval |
| Approve on stale snapshot | Version/content has changed | No approval created for data not reviewed by checker |
| `APPROVED → SUCCEEDED` via user API | No valid provider evidence | No success effect or forged completion event recorded |
| `CANCELLED → QUEUED` via retry with new key | Object already terminated | No new effect created |
| `UNKNOWN → FAILED` solely due to timeout | No final outcome proving no effect created | No releasing reservation and arbitrarily resending |
| `SUCCEEDED → SUBMITTED` from stale callback | Late event must not regress terminal state | Operation not reopened |
| Cancel after T-08 won | Past direct cancellation boundary of this contract | Do not return cancellation success while leaving old intent untracked |

APIs should accept meaningful commands like `ApproveRefund` or `CancelRefund`. A generic `PATCH /refunds/{id}` endpoint allowing `businessState` to be set requires special scrutiny because it easily turns a state machine into client-selectable values.

If special repair tools exist, documentation must specify permissions, conditions, data to verify, and audit; never use them as the default branch for a blocked regular command.

### 12.1. Reason codes and bounded responses

Example reason groups usable in a contract:

~~~text
STATE_NOT_ALLOWED
WORKFLOW_VERSION_CONFLICT
APPROVAL_CONTENT_MISMATCH
APPROVAL_NOT_USABLE
OBJECT_ACCESS_DENIED
IDEMPOTENCY_PAYLOAD_CONFLICT
OUTCOME_REQUIRES_RECONCILIATION
~~~

HTTP status and body mappings must be defined consistently for the application. Reveal state, version, or object details only after verifying the caller is permitted to know them; error messages must not become an oracle to probe another tenant's requests.

A command blocked before any business change produces no success event. Attempt audits may be stored under a separate contract; do not treat that audit as a committed business transition.

## 13. Evidence of each transition

Well-documented transitions must provide a way to observe actual outcomes. Illustrative record for a committed T-08:

~~~json
{
  "eventType": "REFUND_EXECUTION_ACCEPTED",
  "eventId": "event-example-81",
  "transitionId": "T-08",
  "decisionId": "decision-example-81",
  "tenantId": "tenant-T",
  "requestId": "refund-R",
  "fromState": "APPROVED",
  "toState": "QUEUED",
  "workflowVersionBefore": 12,
  "workflowVersionAfter": 13,
  "contentVersion": 3,
  "approvalId": "approval-A",
  "operationId": "operation-K",
  "actorRef": "actor-example-E",
  "authorizationRef": "authorization-example-81",
  "policyVersion": "policy-example-7",
  "commitOutcome": "COMMITTED"
}
~~~

This is a fixture; timestamps and source metadata must be added per actual design. Events must be bound to committed data through an appropriate mechanism; a log written before commit does not carry the same value as the record above.

Evidence should answer:

- Which state/version served as the precondition and which state/version was actually saved.
- Real actor, permission scope, and delegation basis if any.
- Approval, critical content, and policy used for the decision.
- Operation/idempotency and related outbox intent.
- Where external outcomes came from and how they were verified.
- Which category the denial, conflict, rollback, or recovery path belongs to.

Do not record tokens, OTPs, or full payment data in audit logs just for easier debugging. Use references and appropriate access controls for sensitive snapshots.

If a denial record is inserted inside a transaction and rolled back with that transaction, evidence can be lost. Documentation must specify a proper denial logging path, alerting on audit failures, and which conditions require blocking a successful transition when essential evidence cannot be saved.

Event ordering should rely on version/sequence, causal links, and appropriate time sources. Do not reconstruct an entire workflow merely by sorting timestamps across nodes and assuming that is the true order.

## 14. Turning documentation into test cases

OWASP WSTG-BUSL-06 recommends reviewing workflow documentation to find ways to skip steps or alter ordering and constructing corresponding misuse cases. Transition tables are useful inputs for building those test cases. [OWASP WSTG: Testing for the Circumvention of Work Flows](https://wstg.owasp.org/stable/4-Web_Application_Security_Testing/10-Business_Logic_Testing/06-Testing_for_the_Circumvention_of_Work_Flows/).

### 14.1. Per-transition coverage matrix

For each critical edge, there should be:

| Case category | What to verify |
|---|---|
| Valid path | Target state, version, data, and effects are correct |
| Wrong source state | Cannot shortcut past missing steps |
| Wrong actor/scope | Right role name on wrong object is still blocked |
| Guard false | Violating each critical condition causes no unauthorized effect |
| Guard source failure | Missing data is not automatically treated as allow |
| Replay | Same command/event creates no new effect |
| Contention | Commands cannot both win outside the contract |
| Crash/timeout | Durable state and recovery path are correct |
| Late-arriving outcome | Terminal state and effect count are not wrongly altered |
| Alternate paths | Admin, batch, worker, or legacy APIs do not omit guards |

Do not measure solely how many table rows have one happy-path test. It is necessary to know at which layer tests run: pure policy function, real repository, queue, adapter, or provider sandbox. A mock does not prove database concurrency conditions are properly enforced.

### 14.2. Example: modifying data after approval

~~~gherkin
Scenario: Old approval does not apply after maker edits content
  Given refund-R is APPROVED
    And contentVersion is 3 and workflowVersion is 12
    And approval-A is bound to contentVersion 3
  When an authorized maker edits the amount using AmendRefund with expectedWorkflowVersion 12
  Then the request returns to DRAFT
    And contentVersion is 4 and workflowVersion is 13
    And approval-A cannot be used to execute the new content
  When RequestExecution is sent with approval-A for the current request
  Then the command is blocked
    And no new operation, reservation, or execution outbox exists
~~~

The specific reason depends on the defined check order—for instance, disallowed state before reaching the approval check. Tests must enforce the contract on effects; do not require every system to expose all reasons at once.

### 14.3. Example: contention between cancellation and execution acceptance

~~~text
Fixture:
  R is APPROVED, workflowVersion 12, approval and limit valid.

Run concurrently:
  CancelRefund(expectedVersion=12)
  RequestExecution(expectedVersion=12, key=K)

Expected:
  Only one state transition decision wins per the chosen mechanism.

If cancel wins:
  R is CANCELLED, no new execution intent/reservation exists.

If execution wins:
  R is QUEUED, exactly one operation and corresponding reservation exist;
  cancel must not return success as if that intent had been cancelled.
~~~

Use barriers/latches or proper synchronization controls to reproduce the contention point; do not rely on sleep to guess ordering. Verify request data, limits, and outbox after all transactions complete.

### 14.4. Example: timeout after the provider may have processed

~~~text
Operation-K was accepted in T-08.
Worker dispatches command, provider may have created effect but response was lost.
System lacks a trusted final outcome.

Expected:
  Keep operation link and necessary reservation.
  Record UNKNOWN when T-10 conditions hold.
  Retry does not create a new operation or use a new key to resend arbitrarily.
  When success outcome is verified, follow T-11 exactly once.
  Duplicate callbacks record no additional effects.
~~~

State models can help generate test sequences such as submit, amend, approve, execute, and replay. Test models still need verification against business policy; if bugs are copied straight from code into the model, both sides matching does not prove the rule is right.

## 15. Keeping documentation, code, and policy consistent

### 15.1. Links sufficient to trace a rule

A managed document can record:

~~~text
Workflow ID and documentation version.
Business owner, technical owner, and security reviewer.
Policy version, effective time, and related design decisions.
Transition ID → command/event handler → data enforcement point.
Transition ID → test case → observable evidence.
Compatibility changes, migration plan, and recovery path.
~~~

In the example, T-08 can point to the application service accepting execution, the repository protecting version/reservation, and the race test suite. Do not point solely to a controller since effects may be triggered from workers or batches.

### 15.2. Process when changing a workflow

1. State the rule or invariant to change and the reason.
2. Update state definitions, transition table, and guard/effect specifications.
3. List existing data and pending messages impacted.
4. Adjust code, schema, policy, and corresponding execution paths.
5. Add/update tests for new behavior, forbidden edges, and recovery failures.
6. Review impact on authorization, idempotency, and evidence sources.
7. Record effective version, deployment, and how to detect post-deploy drift.

Never accept a new edge appearing only in code while documentation still marks it forbidden. Nor should a table be changed to "allowed" merely to legitimize an unevaluated bypass path.

### 15.3. Distinguishing contract from implementation details

The contract should remain stable at the business level: who may do what, which conditions, and which effects are permitted. Class, queue, or table names may change, but links to enforcement points must be kept updated.

If multiple diagrams and tables exist, state which is the canonical source of description and how the others are generated/updated. A diagram generated from an enum only shows the list of states and cannot auto-generate full permission and money guards.

## 16. Migrations, mixed versions, and recovery tools

Adding a new state can impact old consumers, mobile clients, dashboards, operational scripts, and in-flight data. Change documentation must consider periods when multiple application versions run concurrently.

| Situation | What must be documented |
|---|---|
| Old consumer encounters new state | Safe handling, data preservation, alerting, or holding per contract; never default to `DRAFT` |
| State renamed | Serialization/storage compatibility and how history is read |
| Splitting one state into multiple | Classification grounds for legacy data, cases with insufficient evidence |
| Adding an approval requirement | Handling of existing requests/intents and effective policy |
| Old messages arriving after deploy | Schema versioning, command/event semantics, and mapping |
| Repair scripts | Actor, scope, preconditions, transactions, audit, and post-run checks |

Do not map all legacy `UNKNOWN` records to `FAILED` just so a migration populates new enum values. Missing evidence about an effect remains missing evidence after a schema change.

If state data is stored as codes or ordinals, the storage contract must avoid shifting interpretations when declaration order changes. Mappings must carry clear meaning and be managed alongside migrations.

A compensating business operation after `SUCCEEDED` should not be described as "going back to `APPROVED`." Define a compensating object/operation, execution permissions, and linkage to the original effect. Preserving history helps distinguish intentional correction from unintended re-execution.

## 17. Common mistakes

| Mistake | Risk | How to improve |
|---|---|---|
| Happy-path diagram only | Unknown handling for forbidden and error paths | Add tables, guards, denials, and recovery |
| Defining states by screen names | Backend and worker interpret differently | Define by business truth |
| Letting client send target state to update | Bypasses commands and business rules | Accept commands, decide states server-side |
| Right role name treated as sufficient permission | Cross-tenant/cross-object manipulation | Specify scope and resource-level authorization |
| Approval as a boolean | Reusing approval for different price or recipient | Bind snapshot, `contentVersion`, and policy |
| Not separating content and workflow versions | Mis-invalidating approvals or missing races | Define each version type |
| Assuming transactions prevent all races | Contention still occurs on shared state or limits | Specify locks/CAS/constraints and matching tests |
| Assigning `FAILED` on HTTP timeout | Might resend an effect that already happened | Include `UNKNOWN` and reconciliation paths |
| Allowing stale callbacks to overwrite state | Terminal state regression or duplicate effects | Guard by operation/version and contract monotonicity |
| Treating a new retry key as a new business op | Re-executing the same object | Keep invariants and durable business identity |
| Treating internal cancel as provider cancel | False success reports or lost obligations | Pin down cancel boundary, verify effects, compensate when needed |
| Admin button to set any status | Uncontracted bypass path | Separate repair workflow, narrow scope, and audit |
| Changing docs without considering legacy data/messages | Different versions interpret differently | Plan compatibility and migration |

## 18. Practice exercises

### Exercise 1: Clarifying states

Choose an object such as an order, refund request, or privilege request. For each state, write what it asserts, what cannot yet be inferred, the authoritative source, and terminal states.

### Exercise 2: Writing a transition table

List commands/events, actors, object-level permissions, guards, effects, and denial reasons. Mark disallowed edges to uncover ways to skip steps or call APIs directly.

### Exercise 3: Specifying a critical boundary

Choose an edge that creates a sensitive effect. Write the decision point, time source, approval/content binding, transaction, limits, and idempotency. State which guarantees are not achieved with the external provider.

### Exercise 4: Races and late-arriving events

Construct two conflicting commands and a callback arriving after timeout. Lock down expected state, version, operation count, reservation, and effect count. Explain why asserting HTTP status alone is insufficient.

### Exercise 5: Changing a workflow

Suppose an approval layer is added while the system has `APPROVED` requests, `QUEUED` jobs, and `UNKNOWN` operations. Plan handling for each cohort, policy versions, old consumers, and evidence to retain; do not reset everything to `DRAFT`.

## 19. Documentation self-check

- Object, scope, and authoritative state source are clearly identified.
- Each state has business semantics, not just a display name.
- Commands, events, attempts, and transitions are distinguished.
- Invariants for permissions, approvals, money, and deduplication are explicitly stated.
- Overview diagram accompanies detailed edge, guard, and effect tables.
- Disallowed edges and error responses are described.
- Content, workflow, and policy versions have distinct meanings.
- Transaction boundaries, external effects, and cancellation points are pinned down.
- Races, retries, duplicate callbacks, timeouts, and `UNKNOWN` have recovery contracts.
- Effects and evidence are verified together in appropriate test cases.
- Links across docs, enforcement points, tests, and change history are traceable.
- Migrations and concurrent mixed versions are not overlooked.

Good state transition documentation helps both builders and operators know whether an action is permitted and why. When conditions, effect boundaries, and recovery paths are clearly written, exploitable workflow assumptions can become concrete rules to enforce and test.
