# Approval rejection handling: handling approval rejections safely

In the **Approval Workflows** chapter, handling an approval rejection is more than setting `status = REJECTED` and sending a notification. A rejection decision must block the right business action, apply to the exact round and exact content, and never be overwritten by a late request or a worker.

In the business logic security module, this is a critical control to prevent approval bypass, post-decision content edits, unauthorized execution, and replayed requests that alter outcomes. A system might display "Rejected" in the UI yet still disburse funds if its execution gate relies on stale data or an unverified message.

This lesson uses a payment request with two mandatory approval groups. Actual monetary tiers and organizational rules must be defined by real business requirements; the example focuses on decision enforcement mechanics.

After this lesson, you will be able to:

- Distinguish business rejections from authorization errors, technical failures, and requests for additional information.
- Determine the effect of a rejection decision in multi-approver workflows.
- Bind decisions to review rounds, content snapshots, and authorized subjects.
- Design rejection, resubmission, and execution within explicit transaction boundaries.
- Test concurrent operations, retried requests, and stale events after rejection.

## 1. Rejections must produce deterministic business consequences

Consider the flow:

```text
Draft request → Submit for approval → Business & finance approval → Execute payout
```

Suppose the finance reviewer rejects because payee details mismatch. Consequences must be clear:

- The current request is ineligible for payout execution.
- Unfinished approval tasks in the same round are closed per policy.
- An older approval vote cannot restore execution authority.
- The creator can read publishable reasons and know the next step.
- If edited and resubmitted, the system opens a new review round with appropriate evidence.

If the application only flips a UI label while leaving `approved=true`, keeping a scheduled payout command, or letting a generic update API flip status back to `APPROVED`, the rejection has not been properly enforced.

The design question is:

> Once a rejection is committed, what guarantees the rejected content cannot pass through that round's execution gate?

The answer must reside in authoritative data, execution guards, and concurrency controls—not merely in emails or notification screens.

## 2. Distinguishing outcomes often conflated

| Outcome | Meaning | State handling |
|---|---|---|
| Business rejection | An authorized person decides not to accept the reviewed content | Record `REJECT` decision and close round per policy |
| Change request | Not yet accepted; allows supplementation along a defined path | Use a separate state or action such as `CHANGES_REQUESTED` |
| Unauthorized to reject | Caller is not permitted to decide on this task | Reject the request; do not create a business decision |
| Version conflict | Caller is deciding on non-current data | Do not apply decision to new version; require reload |
| Expired or cancelled | Round is no longer open under another rule | Record the corresponding closure cause, never fake a reviewer rejection |
| Technical error | Outcome undetermined or could not be persisted | Roll back or preserve safe state for retry; never fabricate a decision |

For example, a limit-checking service timing out does not mean a reviewer rejected. The system may block proceeding to execution while data is missing, while preserving the fact that no business decision has been established.

Similarly, a successful rejection request may return HTTP `200` with business result `REJECTED`. It is not HTTP `403`: `403` typically indicates the caller is unauthorized to perform the action. Use of `404`, `409`, or other codes must align with the API contract and resource-disclosure policy.

Never turn every error into "Rejected successfully" to simplify UI logic. Users and automated workers must distinguish a committed decision from an ineffective attempt.

## 3. Define multi-approver policy before writing code

In this example, a request requires two tasks:

1. Business approval, denoted `BUSINESS`.
2. Finance approval, denoted `FINANCE`.

Policy for each round:

- Both tasks must approve for the round to become `APPROVED`.
- One valid rejection decision suffices to end the round as `REJECTED`.
- Creators cannot approve or reject their own request as reviewers.
- The two tasks must be decided by two distinct individuals, even if one person holds both roles.
- Each task has at most one effective decision in that round.
- New decisions are accepted only while the round is `OPEN` and the task is `PENDING`.
- After a round ends, normal rejection commands cannot alter finalized outcomes.

This is a veto policy while the round is open. Never assume every system works this way. Other workflows may use minimum vote counts, sequential tiers, or a designated group with exclusive veto rights.

| Policy | When one rejection vote occurs |
|---|---|
| All required groups must agree; any group may veto | Round closes rejected when valid vote commits |
| Minimum number of approvals required | Needs dedicated rules for opposing votes and remaining available votes |
| Sequential approval by tiers | Only tasks currently open at the active tier may decide |
| Designated special veto group | Cannot simply sum total yes and no votes |

In particular, "nobody has rejected yet" does not equal "approved". If no decisions exist yet or a mandatory group is missing, the round remains ineligible for execution.

## 4. Review round and content snapshot define decision scope

A request can be submitted for approval multiple times. Separate:

- **Request**: the business entity persisting across edits.
- **Content snapshot**: immutable data that reviewers actually viewed.
- **Review round**: a collection of decisions gathered under a specific policy.
- **Approval task**: requirement for a designated group or authorized person to decide.
- **Decision**: acceptance or rejection event by an eligible subject on that task.

Example:

```text
Request PR-42
  ├─ Content S3, round R8: REJECTED due to wrong payee
  └─ Content S4, round R9: OPEN after edit and resubmission
```

R8's decision remains preserved to explain history. It is not counted toward R9. Conversely, a late approval vote from R8 must never apply to S4.

A decision must bind to:

```text
tenantId
requestId
approvalRoundId
approvalTaskId
contentSnapshotId
reviewerId
outcome
reasonCode and appropriate reason details
server-recorded decidedAt
```

The content snapshot must cover decision-affecting fields such as amount, currency, payee, receiving account, payment purpose, and cost center per the system model. Never alter the receiving account post-approval while preserving old decisions.

A snapshot ID is meaningful only if backing content is immutable or protected by an equivalent versioning mechanism. A client sending `snapshotId` does not prove anyone approved that snapshot.

## 5. State machine for the rejection branch

A simple flow:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: submit content and open round
    PENDING_APPROVAL --> REJECTED: one valid rejection
    PENDING_APPROVAL --> APPROVED: all mandatory approvals met
    REJECTED --> DRAFT: open revision per permission
    APPROVED --> EXECUTION_QUEUED: pass execution gate
    EXECUTION_QUEUED --> EXECUTING: claim execution authority
    EXECUTING --> EXECUTED: confirm success
```

`REJECTED → DRAFT` here is preparing a revision of the request. It does not reopen the rejected round. Upon resubmission, the system creates a new round and recomputes required tasks under the applicable policy.

Forbidden transitions in this model:

- `REJECTED → EXECUTION_QUEUED`: executing content not re-approved.
- `REJECTED → APPROVED` via status-edit API: bypassing the approval round.
- `PENDING_APPROVAL → EXECUTING`: skipping full approvals and execution claim.
- Writing `REJECTED` via normal rejection command once `EXECUTING`: creates a label contradicting active side effects.

If the business needs to revoke approval after `APPROVED`, model `REVOKE_APPROVAL` or a dedicated stop request alongside stop boundaries and compensation rules. Never silently expand `REJECT` into an action capable of reversing every state.

## 6. Rejection APIs express intent, not permission to overwrite state

Example:

```http
POST /payment-requests/pr-42/approval-rounds/r8/tasks/finance/reject
Idempotency-Key: reject-pr42-r8-finance-01
Content-Type: application/json

{
  "expectedRequestVersion": 17,
  "expectedRoundVersion": 4,
  "reasonCode": "PAYEE_MISMATCH",
  "reviewerNote": "Payee details do not match reconciled records"
}
```

The server must verify:

1. Identity comes from the authenticated context, never `reviewerId` declared in the body.
2. Request, round, and task belong to the same organization and link together.
3. R8 is the current round eligible to accept decisions for PR-42.
4. Caller holds permission to decide this finance task, within scope, without violating separation of duties.
5. Task is still open; caller has no existing decision precluding a new one per policy.
6. Content snapshot bound to the task matches the one under review in the current round.
7. Client-viewed versions still match.
8. Reason code and note meet data validation rules.

Someone allowed to read a request is not necessarily allowed to reject it. Having a finance role likewise does not automatically grant access to every request in every unit or tenant.

A successful response may return:

```json
{
  "requestId": "pr-42",
  "roundId": "r8",
  "decisionId": "d-91",
  "requestState": "REJECTED",
  "roundState": "REJECTED",
  "requestVersion": 18
}
```

These values are returned as success only after commit. If permission is denied, versions conflict, or persistence fails, never fabricate a dummy decision just to match response shape.

## 7. Persisting decision and closing the round in one transaction

A data model may include:

| Component | Responsibility |
|---|---|
| `payment_request` | Request state, current content snapshot, active round, and version |
| `approval_round` | Snapshot, policy version, state, and round-closed timestamp |
| `approval_task` | Required group, eligible deciders scope, and task state |
| `approval_decision` | Persisted decision, acting subject, and reason |
| `outbox` | Commit-bound intent to emit events or notifications |
| Idempotency record | Identifies a command and its committed outcome |

Recorded decisions should not be mutated via normal update paths. If corrections are needed, record an authoritative amendment event preserving history; never directly overwrite the decider or outcome of an old round.

Rejection processing flow:

```text
BEGIN TRANSACTION
  claim idempotency key processing right
  if same command already completed: verify read access and return prior result

  load and lock request within access scope
  load and lock current round, then tasks in consistent lock order
  check object-level permission and separation of duties
  verify versions, round OPEN, task PENDING, and snapshot
  validate reason code, length, and note data

  record REJECT decision for the task
  transition that task to REJECTED
  transition round to REJECTED per veto policy
  transition request to REJECTED if still on current round
  close remaining PENDING tasks of the round as closed due to round end
  handle resource holds per scope and applicable policy
  write audit, outbox, and idempotency result
COMMIT
```

If any mandatory step fails, roll back local changes. Never leave a saved rejection decision while the request remains eligible for execution because half the update was dropped.

Remaining tasks can carry `CLOSED_BY_ROUND_REJECTION`. Never mark them `REJECTED` by people who never made a decision. History must accurately reflect who decided and whose task was simply closed.

A unique constraint per task within a round prevents two valid decisions for the same task. Relational constraints must block cross-organization, cross-request, or cross-round references. They reinforce permission checks, never replace them.

## 8. Java illustration: resolving the current round's outcome

The code below illustrates the two-required-group policy where any valid rejection closes the round. It aggregates validated decisions loaded from server-side data. It is not a client-facing vote-intake API. The example uses Java 16+ records.

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

record DecisionScope(
        UUID tenantId,
        UUID requestId,
        UUID roundId,
        UUID snapshotId) {
}

enum DecisionOutcome {
    APPROVE, REJECT
}

enum RoundResult {
    OPEN, APPROVED, REJECTED
}

record RecordedDecision(
        DecisionScope scope,
        String taskKey,
        UUID reviewerId,
        DecisionOutcome outcome) {
}

final class RoundDecisionPolicy {
    private RoundDecisionPolicy() {
    }

    static RoundResult resolve(
            DecisionScope current,
            Set<String> requiredTasks,
            List<RecordedDecision> decisions) {
        Objects.requireNonNull(current);
        Set<String> required = Set.copyOf(requiredTasks);
        require(!required.isEmpty(), "REQUIRED_TASKS_EMPTY");

        Map<String, RecordedDecision> byTask = new HashMap<>();
        Set<UUID> reviewers = new HashSet<>();

        for (RecordedDecision decision : List.copyOf(decisions)) {
            require(current.equals(decision.scope()),
                    "DECISION_SCOPE_MISMATCH");
            require(required.contains(decision.taskKey()),
                    "UNEXPECTED_TASK");
            require(decision.reviewerId() != null,
                    "REVIEWER_REQUIRED");
            require(decision.outcome() != null,
                    "OUTCOME_REQUIRED");
            require(byTask.putIfAbsent(decision.taskKey(), decision) == null,
                    "DUPLICATE_TASK_DECISION");
            require(reviewers.add(decision.reviewerId()),
                    "DISTINCT_REVIEWERS_REQUIRED");
        }

        boolean rejected = byTask.values().stream()
                .anyMatch(d -> d.outcome() == DecisionOutcome.REJECT);
        if (rejected) {
            return RoundResult.REJECTED;
        }

        return byTask.keySet().containsAll(required)
                ? RoundResult.APPROVED
                : RoundResult.OPEN;
    }

    private static void require(boolean condition, String code) {
        if (!condition) {
            throw new IllegalStateException(code);
        }
    }
}
```

In this example, `requiredTasks` comes from the policy bound to the round, such as `Set.of("BUSINESS", "FINANCE")`. Never let clients supply an empty set of required tasks to turn an unvoted round into approved.

Understand the code's boundaries:

- It does not verify the voter holds permission for the task group. That must happen before recording the decision.
- It does not verify reviewer != creator because it does not receive creator data; that rule belongs to decision acceptance.
- It evaluates only decisions of the exact round and snapshot. Cross-scope data triggers an error rather than being miscounted.
- It detects structurally invalid data; the application must roll back or block execution, never catch errors and default to `APPROVED`.
- It does not prevent concurrent updates. Vote acceptance and outcome persistence must use transactions with concurrency control.

Aggregation functions must not reopen a closed round whenever a new event arrives. Terminal states and acceptance of further decisions remain governed by round guards.

## 9. Execution gates must check authoritative outcomes

A worker must never rely on weak conditions such as:

```text
no REJECT vote found
or previously received an Approved event
or approved field in projection equals true
```

Before claiming execution authority, ensure:

```text
request is APPROVED per authoritative data
AND referenced round is the request's current round
AND that round closed APPROVED under its policy
AND execution snapshot matches approved snapshot
AND all mandatory tasks met, with no valid rejection in the round
AND not expired or revoked under applicable rules
AND subject holds execution permission on this object
AND other guards like budget and duplicate-execution prevention hold
```

Rejections in an old round do not permanently block future rounds. Conversely, approvals in an old round do not authorize the current round. Decision queries must be tightly scoped, never `WHERE request_id = ...` counting across all history.

Checking and transitioning into claimed-execution state requires an appropriate atomic boundary. Reading from cache and sending external commands before persisting claimed authority can allow a stale decision to cause side effects.

Messages should only identify the target object and operation ID, never act as permanent passes bypassing current data. Workers must verify a message still applies to the right round and snapshot before producing new side effects.

## 10. Contention across approval, rejection, and execution

### Two decisions for the same task

A reviewer opens two tabs: one approves, the other rejects. Both submit nearly simultaneously. Under the example policy, only one decision commits for that task; the other receives a conflict or the result of the same intent if truly a retry.

Never use "last write wins". If decisions overwrite each other depending on request arrival order, audits and aggregate state can diverge.

### Rejecting while another group approves

If the round is open and a valid rejection commits, the round finishes `REJECTED`. An approval request from the other group must re-check the round upon acquiring the update lock and must not transition it to `APPROVED`.

Once a final decision closes a round, late requests cannot automatically alter the outcome. In the two-task model, someone who already submitted an approval vote cannot send a new rejection vote to replace it after the round closes. If decision revocation is needed, provide a separate action and policy.

### Rejecting while a worker prepares payout

In this model, workers claim execution only from an `APPROVED` round; normal rejections are accepted only while the round is `OPEN`. Guards on the same authoritative data and transaction protocol must make both succeeding mutually exclusive.

If extending the system to allow post-approval revocation, define a point of no return. Before that point, pending intents can be blocked or cancelled atomically. Once external effects may have occurred, reconcile or compensate; never just flip the label to `REJECTED`.

Sending another "rejected" message does not guarantee an earlier payout message was not already processed. Queue ordering and arrival order between services do not replace execution-claim locking.

## 11. Rejection reasons: explanatory enough and properly scoped

Reasons should pair a structured code with appropriate explanation:

| Component | Example | Purpose |
|---|---|---|
| Reason code | `PAYEE_MISMATCH` | Consistent handling, metrics, and fix guidance |
| Shareable note | "Re-check payee details in record" | Helps creator know what to do next |
| Internal note if needed | Reconciliation details visible only to authorized groups | Preserves basis without over-disclosing |

The server must verify the code belongs to supported values, explanations are provided when policy requires, and lengths stay bounded. Never let callers inject a special code that waives checks or alters next-round reviewers.

Free-form text is data, not trusted HTML or worker instructions. When displaying in web UIs or notifications, apply context-appropriate output encoding so note text cannot become executable code.

Do not expose full internal notes, sensitive details, or abuse-detection signals to everyone viewing the request. Permission to view status does not automatically include permission to view all investigative bases.

Enforce note visibility permissions directly in APIs and response payloads. Hiding a UI block while the API still returns full details provides no access boundary.

## 12. Resubmitting after rejection without inheriting invalid approvals

An edit-and-resubmit workflow may work as follows:

1. Preserve the rejected round and its decisions for audit.
2. Allow authorized users to create a draft edit of the request.
3. Recompute values and validate content server-side upon submission.
4. Create a new snapshot if content changed and open a new approval round.
5. Re-determine required groups, reviewers, and limits per policy chosen for this submission.
6. Create new tasks; never copy old approval votes over as valid votes.
7. Update current round along with request data in an appropriate transaction.

Even if content did not change, opening a new round does not automatically grant approvals. Policy must define who may request reconsideration and under what limits to prevent repeated submissions aimed at finding an easier reviewer.

If business rules allow inheriting partial checks, specify exactly which evidence may be reused, what data it depends on, and how long it remains valid. Never accept a client-sent `keepPreviousApprovals=true` flag to bypass mandatory groups.

Data affecting routing—such as unit, payee, amount, or spend category—must be verified. Systems should also watch for transaction splitting or repeated minor edits meant to evade policies when in product scope.

## 13. Idempotency and late-arriving decisions

After a rejection commits and the connection drops, the reviewer may retry the exact command. The server must return the old outcome without creating another decision or a second success notification.

| Scenario | Desired handling |
|---|---|
| Same key, same round, task, and meaningful payload | Return recorded decision; do not re-execute |
| Same key but altered reason, snapshot, or task | Reject key reuse for a different intent |
| Different key while task already decided | Task rules and unique constraint block unauthorized new decision |
| Command from old round arrives after new round opens | Do not apply to current round; report appropriate status or conflict |
| Rejection event redelivered | Consumer does not re-apply side effects |

Key scope may consist of organization, subject, and operation type. Fingerprints must bind to request, round, task, and meaningful data. Acquiring key-processing rights must be protected by durable constraints, not just a cache check before running.

The replay branch must still verify the caller has permission to read the outcome. Keys are not authorization tokens. Once idempotency records expire, the one-decision-per-task constraint must still hold via the data model and retention policy.

An event may carry `decisionId`, `roundId`, `snapshotId`, `requestId`, and event version. Consumers use those identifiers to match scope, deduplicate, and detect stale data—never merely reacting to `ApprovalRejected` by updating whichever round is on the request.

## 14. Resources, notifications, and post-rejection side effects

A request may have reserved budget, inventory, or limits prior to approval completion. Rejection must handle those holds per ownership and actual state.

If holds and rounds share a database, release atomically upon round closure, provided only holds still active and bound to that exact round are released. In another service, write release intent to an outbox and track until acknowledged.

Specifically, a release message from R8 must never wipe out a fresh hold created for R9. Reference exact reservations or owner identifiers rather than issuing a blanket "release all resources for PR-42".

Rejection notifications should be emitted from committed intent. If sent before commit and the transaction rolls back, the creator could receive a rejection email for a decision that never took effect. If delivery fails after commit, retry sending without reverting the decision.

With inbox/outbox, record processed events and update local side effects inside an appropriate atomic boundary. Outbox ensures sending-intent durability; receivers still need deduplication for their effects.

If funds already moved or an irreversible side effect occurred, handle via dedicated reconciliation, cancellation, or compensation workflows. Deleting approval rows and setting `REJECTED` cannot undo external transactions.

## 15. Testing rejection decisions as a security boundary

### Permissions, scope, and content

| Test case | Guarantee to uphold |
|---|---|
| Eligible reviewer rejects an open task | One decision exists; round and request end per policy |
| Creator holding an extra approver role self-handles | Blocked by separation of duties |
| Reviewer in another unit or tenant | No decision recorded and no out-of-scope data leaked |
| Using R8's task on a route pointing to R9 | Rejected due to relationship mismatch |
| Body spoofs `reviewerId` or target state | Cannot override server-managed identity or outcome |
| Payee or amount edited after round opened | Cannot apply old snapshot or votes to new content |
| Missing mandatory approval group despite zero rejections | Still ineligible for execution |
| One person attempts to decide two independent tasks | Blocked; never counted as two approvers |

### Concurrency, failures, and retries

| Scenario | Guarantee to uphold |
|---|---|
| Approve and reject on same task from two tabs | At most one valid decision commits |
| Group A rejects while group B approves | Rejected round is never overwritten as approved |
| Error after decision insert before closing request | Transaction rolls back; no half-updated state left |
| Rejection committed but response lost | Retry with same key returns old decision, no duplicate effects |
| Same key with altered reason or task | Does not create another decision under same key |
| Closing remaining tasks | Never creates fake rejection votes for undecided people |
| Resubmission after rejection | New round does not automatically inherit old round approvals |
| Old approval message arrives after rejection | Does not reopen or approve a closed round |
| Old release message arrives after new round | Does not mistakenly release new round's resources |

### Execution gate and display

- Call execution API directly on a `REJECTED` request: no payout command, execution outbox entry, or new execution claim is created.
- Deliver a stale message to a worker after round closure: worker re-checks authoritative round and snapshot.
- Delay status projections: execution gate does not rely on stale cached flags to pass through.
- Simulate approval service or policy data outage: never default to treating as approved.
- Deliver late external callbacks or results: never misattribute to current round and never hide real effects that occurred.
- View request as user with status-only read access: receives no restricted internal notes.
- Submit note content containing special characters: rendered strictly as data in the appropriate context.

Check secondary records, not just HTTP codes: decisions, tasks, round states, resource holds, audits, and outboxes. Concurrency and rollback tests require integration tests against an actual database; mocking successful updates does not prove constraints or locks work.

## 16. Audit and operational observability

A rejection audit should capture:

```text
who made the decision and under which permission scope
which request, round, task, and snapshot were reviewed
outcome, reason code, server timestamp, and decision ID
before and after versions of relevant records
which tasks were closed as a consequence of the round
which resources were released or await release
correlation ID and related event or operation identifiers
```

Clearly separate "attempted rejection without permission", "conflict when submitting decision", and "committed rejection decision". Only the last constitutes business rejection evidence.

Observable signals include attempts to execute rejected requests, stale decisions targeting wrong rounds, repeated resubmissions with unchanged content, and mismatches between request state and round state. These aid investigation; they do not replace hard blocks right at the execution gate.

Never log tokens, auth secrets, or full receiving account details merely to trace decisions. Keep necessary evidence in appropriately access-controlled storage and return fields matching viewer scope.

## 17. Designing the rejection branch for your system

1. Determine whether rejection closes the task, tier, or whole round; document multi-approver policy explicitly.
2. Distinguish rejection, change request, expiration, cancellation, and technical error.
3. Bind every decision to exact organization, object, round, task, and immutable content.
4. Check object-level permission, separation of duties, and task status before accepting decisions.
5. Close the round, update the request, and write mandatory records inside an explicit transaction or consistency flow.
6. Design execution gates to check active authoritative outcomes rather than absence of rejections.
7. Open a new round upon resubmission per policy; keep history and never automatically inherit old approvals.
8. Guard retries, late events, resource releases, and notifications with identifiers and deduplication.
9. Test decisions concurrently against content edits, round closure, and execution claims.

A rejection is effective when it alters what actions the system permits on the exact reviewed scope. Persisting the right decision, closing the right round, and verifying the right evidence at execution gates ensure that outcome continues to be respected across retries, resubmissions, and asynchronous processing.
