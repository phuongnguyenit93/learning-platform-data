# API state transition

An API that changes state can trigger approvals, purchases, payments, or privilege grants. If it merely accepts a status string and saves it, the caller can skip steps, self-assert approval, or overwrite another command's outcome.

The problem is not solved simply by naming an endpoint `approve` or `execute`. The server must determine who may execute which command on which object, from which state, with which content version and evidence; then record the result alongside related side effects consistently.

This lesson belongs to the **API Business Rules** chapter in business logic security. The focus is on designing API contracts bound to a state machine and protecting them against direct endpoint calls, parameter tampering, stale data, duplicate requests, and asynchronous processing.

## 1. Start from intent and state transitions

A business state transition is not merely an assignment:

```text
request.state = input.state
```

It can be described as:

```text
Transition:
    command
    sourceState
    actor and permissions
    facts, evidence, and guards
    targetState
    accompanying changes
    side effects to coordinate
```

For example, executing an approved purchase request requires checking that content still matches the decision, the executor has permission, and no execution has already been accepted for that business round.

### 1.1. A command differs from a target state

| Fact | Meaning |
|---|---|
| Command `APPROVE` | Caller proposes recording an approval decision |
| State `APPROVED` | Workflow has met the conditions to be considered fully approved |
| Command `EXECUTE` | Requests starting a post-approval action |
| State `EXECUTING` | Execution has been accepted and does not yet have a final outcome |
| State `COMPLETED` | Completion evidence under the contract has been confirmed |

In a multi-approver workflow, an `APPROVE` command may record a decision while keeping the state `SUBMITTED`. Only when aggregate conditions are met does it transition to `APPROVED`.

Similarly, an execution-command endpoint must not say completed merely because a message was placed onto a queue.

### 1.2. Meaningful changes can occur within the same state

Editing a draft or recording an additional decision before reaching quorum may leave the state name unchanged, yet still change the version, content, or evidence.

Do not use a "before state equals after state" condition to skip permissions, auditing, or concurrency control for those actions.

## 2. Illustrative workflow model

Consider an internal purchase request:

| State | Meaning |
|---|---|
| `DRAFT` | Content is being drafted |
| `SUBMITTED` | Content is finalized for review |
| `APPROVED` | Sufficient approvals exist for specific content |
| `EXECUTING` | One post-approval execution has been accepted |
| `COMPLETED` | Final outcome confirmed per contract |
| `REJECTED` | Request rejected per workflow |
| `CANCELLED` | Cancelled at a policy-permitted stage |
| `EXECUTION_FAILED` | Deterministic failure outcome of execution per policy |

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: SUBMIT
    DRAFT --> CANCELLED: CANCEL
    SUBMITTED --> APPROVED: sufficient valid decisions
    SUBMITTED --> REJECTED: REJECT
    SUBMITTED --> CANCELLED: CANCEL
    APPROVED --> EXECUTING: EXECUTE
    EXECUTING --> COMPLETED: confirm completion
    EXECUTING --> EXECUTION_FAILED: confirm failure
```

This is an example workflow, not a mandatory state machine for every system. It does not yet define reopening, revoking approvals, or retrying execution after failure; if needed, explicit commands and conditions must be added.

### 2.1. An edge needs both guards and authority

Example:

| Command | Source | Target in example | Some conditions |
|---|---|---|---|
| `SUBMIT` | `DRAFT` | `SUBMITTED` | Submitter has permission, valid content, lock snapshot |
| `APPROVE` | `SUBMITTED` | `APPROVED` when conditions met | Right person, limit, revision, and independence |
| `REJECT` | `SUBMITTED` | `REJECTED` | Decision authority, reason per contract |
| `CANCEL` | `DRAFT` or `SUBMITTED` | `CANCELLED` | Right scope and cancellation policy |
| `EXECUTE` | `APPROVED` | `EXECUTING` | Execution permission, approval still valid, no conflicting execution |
| `CONFIRM_COMPLETION` | `EXECUTING` | `COMPLETED` | Authoritative result source, matching execution and content |

A powerful role does not automatically create a `DRAFT` → `COMPLETED` edge. A structurally valid command does not automatically carry its guards or authority.

### 2.2. Timeouts are not deterministic success or failure edges

An execution timeout may mean the action occurred externally without confirmation yet. Never transition automatically to `COMPLETED` or `EXECUTION_FAILED` just to clear a waiting state.

Persist operation status as unknown outcome in the execution model and reconcile via stable identifiers. Only take a terminal edge when evidence satisfies the contract.

## 3. Designing command-based API contracts

A set of endpoints could be:

```text
POST  /purchase-requests
PATCH /purchase-requests/{id}/draft-content
POST  /purchase-requests/{id}/submit
POST  /purchase-requests/{id}/approve
POST  /purchase-requests/{id}/reject
POST  /purchase-requests/{id}/cancel
POST  /purchase-requests/{id}/execute
```

Paths are merely expressive choices in the illustrative API. Rules must be enforced at the shared application or domain boundary, independent of route names.

### 3.1. Inputs express intent, not self-asserted outcomes

Example execution command:

```http
POST /purchase-requests/PR-410/execute
Idempotency-Key: execute-pr410-attempt-01
Content-Type: application/json

{
  "expectedVersion": 12
}
```

The server determines actor, tenant, source state, approved content, `executionId`, and target state.

The following facts must not be accepted as authoritative:

```json
{
  "fromState": "APPROVED",
  "toState": "COMPLETED",
  "approvedBy": "director-01",
  "role": "EXECUTOR",
  "skipApproval": true,
  "amount": 1
}
```

If an API truly accepts some of this information for other purposes, require clear schemas and permissions. They must not override the decision sources of the execution command.

### 3.2. Why generic status updates are error-prone

A `PATCH` endpoint for all entity fields might allow a caller to send `status` `APPROVED` or modify `approvedContentRevision`.

Validating enum membership only confirms the state name is known. It does not prove:

- An edge exists from the current state.
- The caller has authority to execute the edge.
- Content was properly reviewed.
- No conflicting execution or decision exists.
- Accompanying side effects were coordinated.

If a legacy generic API must be maintained, map state changes to controlled commands and run full policies. Never let a status setter become a side path that bypasses the state machine.

### 3.3. Responses state the exact accepted milestone

After accepting `EXECUTE`, a payload might be:

```json
{
  "requestId": "PR-410",
  "state": "EXECUTING",
  "version": 13,
  "executionId": "EXE-820",
  "executionStatus": "PENDING_DISPATCH"
}
```

This payload does not claim external purchasing or payment has finished. The client needs to track the outcome per contract.

If the API returns a command receipt, distinguish it from the current state of the overall workflow. An old receipt still represents the earlier processing milestone even after the current state has advanced further.

## 4. Centralize policy where every write path must pass

A transition decision can be described as:

```text
AllowTransition(actor, request, command, input) =

    right tenant and object scope
    AND actor has permission for action
    AND actual source state allows command
    AND version or preconditions still match
    AND business data and evidence are suitable
    AND edge guards are satisfied
    AND mechanism protects until write
```

All conditions must hold together. One layer allowing the request does not compensate for a missing check in another layer.

### 4.1. Controllers are not the sole point of protection

The same action may arrive from:

```text
HTTP controller ─────┐
Consumer ────────────┼──> Application command handler / domain policy
Admin tool ──────────┤                 ↓
Batch adapter ───────┘           Controlled persistence
```

If only the controller checks state, a consumer calling the repository directly can create a rule-breaking edge.

Repositories should expose meaningful write operations or sufficiently tight conditions. A public `setAnyStatus` method can allow the state machine to be bypassed whenever other code uses it for convenience.

### 4.2. Never use client state as the source of truth

A screen may still display `SUBMITTED` while the server is already `REJECTED` or `APPROVED`.

The client may send `expectedState` as a precondition if the contract allows. The server must compare it against authoritative state; that value never turns the object into the desired source state.

Similarly, an `allowedActions` list returned on an earlier read is not a future grant. Permissions, content, and guards can change before the user sends the command.

### 4.3. Evaluate permissions on the exact object being modified

An `APPROVER` role does not prove authority to approve every request. Tenant, unit, assignment, limits, and policy relationships are required.

Never check permissions against the path ID and then update a different ID in the body or message. Every layer must preserve the exact target and context that were verified.

Administrative or exception branches must also have explicit commands, scopes, and grounds. Never use an admin flag to skip all edge guards.

### 4.4. Enums and transactions do not create a state machine on their own

A constraint restricting state values to an allowed list does not stop `DRAFT` → `COMPLETED`, because both can be valid values.

A transaction containing a wrong assignment can still commit invalid state atomically. Both domain rules and consistency controls are required.

For multi-object invariants such as total limits or at most one active request, the coordination scope must cover related resources. Locking each request individually does not protect a shared total limit.

## 5. Bind state transitions to the exact content and workflow round

A state-transition API often needs multiple types of versions:

| Value | Purpose |
|---|---|
| `rowVersion` | Detects concurrent writes on the object |
| `contentRevision` | Identifies business content reviewed or executed |
| `workflowGeneration` | Distinguishes processing rounds when valid resubmission or reopening occurs |
| `policyVersion` | References the applicable rule set per contract |
| `activeExecutionId` | Links external outcomes to the active execution |

Do not use a single `status` field in place of all these facts.

### 5.1. Approval evidence must match content

Example:

```text
DRAFT, contentRevision 7
    → SUBMIT, lock snapshot revision 7
    → APPROVE, decisions meet conditions for revision 7
    → EXECUTE, plan uses exact snapshot revision 7
```

If another path edits the amount or beneficiary to revision 8 while keeping `APPROVED`, the execute command must detect missing grounds for the new content.

One option is freezing fields under review upon submission. If editing is allowed, require a command and workflow that invalidates or replaces evidence, preserves history, and resubmits per policy.

Never automatically set `approvedContentRevision` to the new revision just to pass the match check.

### 5.2. Decision validity and current permissions need clear semantics

The decision maker's permission at approval time and the policy keeping that decision valid until execution are related yet distinct facts.

Do not automatically use current roles to rewrite valid history; nor assume all old decisions stay usable regardless of expiration or content changes.

Execution guards must enforce the exact system policy on evidence, expiration, and permission changes.

### 5.3. Stale data should not be auto-corrected on the user's behalf

When `expectedVersion` no longer matches, the API must return a conflict per contract. The client reloads and re-confirms if needed.

Never swap in the latest version automatically and approve or execute. Doing so may accept content the caller never saw.

For retries of an already-completed command, the replay branch can return the saved receipt under proper access permissions. It must be distinguished from a new execution based on an old version.

## 6. Java example: APPROVED → EXECUTING

The example command contains only target, expected version, and retry identifier:

```java
record ExecuteCommand(
        String requestId,
        long expectedVersion,
        String idempotencyKey) {}
```

The following snippets are Java-syntax pseudocode. Transaction, authorization, and persistence ports must be implemented according to real contracts.

```java
ExecuteAccepted execute(
        ExecuteCommand command,
        VerifiedRequest verifiedRequest) {

    ActorContext actor =
            actorContexts.fromVerifiedRequest(verifiedRequest);

    return transactions.required(() -> {
        PurchaseRequest request = requests
                .findForUpdate(actor.tenantId(), command.requestId())
                .orElseThrow(ResourceNotFound::new);

        accessPolicy.requireMayInspectCommandContext(actor, request);

        CommandClaim claim = commandLog.claimOrReplay(
                actor, "EXECUTE_PURCHASE_REQUEST",
                command.idempotencyKey(), fingerprintOf(command));

        if (claim.isCompletedReplay()) {
            resultPolicy.requireMayRead(actor, claim.savedResult());
            return claim.savedResult();
        }

        PermissionSnapshot permissions =
                permissionResolver.resolve(actor, request);

        authorizer.requireMayExecute(actor, permissions, request);

        request.requireVersion(command.expectedVersion());
        request.requireState(RequestState.APPROVED);

        executionPolicy.requireEligible(
                actor, permissions, request);

        ExecutionPlan plan = executionPlanner.fromApprovedSnapshot(
                request, actor, clock.instant());

        int changed = requests.startExecutionIfUnchanged(
                request, plan);

        if (changed != 1) {
            throw new ConcurrentChange();
        }

        executions.insert(plan);

        transitionHistory.appendExecutionStarted(
                actor, request, plan);

        outbox.appendExecutionRequested(
                plan.executionId(), plan.eventId());

        ExecuteAccepted result = ExecuteAccepted.from(plan);
        commandLog.complete(claim, result);
        return result;
    });
}
```

Key contracts:

- `VerifiedRequest` is built from verified authentication sources, not deserialized from the body.
- Actor context determines tenant and valid principal; self-declared role or `actorId` cannot override it.
- The query loads within the right tenant and holds locking or coordination until the end of the transaction.
- Permission to read context or receipts must not be confused with permission to open a new execution.
- `PermissionResolver` uses authoritative assignments and policies. Sources that can change independently need appropriate validity mechanisms.
- `ExecutionPolicy` checks evidence, independence, limits, and conditions that cannot be skipped simply because state is `APPROVED`.
- The planner uses approved content and server sources, generating `executionId` and needed bounds. It does not call external systems.
- The write guards source state, version, generation, and reviewed revision.
- Object, execution, transition history, outbox, and idempotency result share the illustrative local transaction.
- `Transactions.required` only returns after commit; errors must roll back corresponding changes.
- An `EXECUTING` receipt does not prove execution has finished externally.

The replay branch is placed before guards meant only for a new run. The first successful run may have incremented the version and changed the state; a retry must not create another execution just because those facts changed.

If the endpoint uses an additional protocol-level conditional mechanism, design its interaction with replay under the corresponding contract. Do not assume caches can bypass all preconditions.

## 7. Atomic writes and handling concurrency

A conditional update statement can reinforce the handler's assumptions:

```sql
UPDATE purchase_request
SET state = 'EXECUTING',
    active_execution_id = :execution_id,
    row_version = row_version + 1
WHERE tenant_id = :authorized_tenant_id
  AND id = :request_id
  AND state = 'APPROVED'
  AND row_version = :expected_row_version
  AND workflow_generation = :expected_workflow_generation
  AND content_revision = :expected_content_revision
  AND approved_content_revision = content_revision;
```

Placeholders are bind parameters. Expected values must be bound to verified facts, not unverified claims.

- Exactly one row: write passed this condition; still awaits full transaction commit.
- Zero rows: failed to win transition authority under current snapshot and conditions; do not proceed to create side effects as if won.
- More than one row: faulty identity or query assumption; roll back and investigate.

The statement does not check all roles, quorums, or evidence in other sources on its own. Related facts still need appropriate consistency boundaries.

### 7.1. APPROVE competing with CANCEL

Suppose both commands are based on `SUBMITTED`, version 8.

If `APPROVE` wins and transitions to `APPROVED`, `CANCEL` must not overwrite it to `CANCELLED` when policy only permits cancelling from `DRAFT` or `SUBMITTED`.

If `CANCEL` wins, `APPROVE` must not record a decision that turns the request into `APPROVED` from `CANCELLED`.

Row locks or versions help establish a valid ordering. Putting two statements in transactions without protecting conditions can still allow overwrites.

### 7.2. Two EXECUTE commands

Two requests using the same key must be handled by the idempotency mechanism. Two requests using different keys remain subject to source state and business constraints.

In the example model, one workflow round has only one logical execution for the execute action. This can be reinforced with a unique constraint on tenant, request, `workflowGeneration`, and action type.

Technical delivery attempts reuse that execution. They do not become new business executions on their own.

If the business allows re-execution after a deterministic failure, require a defined command, basis, and generation or attempt model. Never increment generation arbitrarily just to dodge constraints.

### 7.3. Later-step failures must roll back the state transition too

If the root transitioned to `EXECUTING` but inserting the execution or writing the outbox fails, the illustrative transaction must roll back the root.

Never catch a constraint error and proceed to return success with another unverified execution. If an existing result needs to be returned, reconcile within an appropriate transaction state and verify permissions.

Similarly, an "executed" audit must not exist as a successful outcome if the transaction opening the execution rolled back.

## 8. Idempotency for state-changing commands

State machines and idempotency answer different questions:

| Mechanism | Question |
|---|---|
| State machine | Given current data, is this command allowed to run? |
| Command idempotency | Is this a resend of the same command already processed? |
| Version or precondition | Is the command still based on a suitable data foundation? |
| Business constraint | Is creating another logical outcome like this permitted? |

Never use one mechanism to replace all the others.

### 8.1. Scope and fingerprint

Key scope may include tenant, actor or appropriate subject, and command type.

The fingerprint needs to preserve target, `expectedVersion`, and fields affecting meaning. If the contract accepts generation preconditions, target choices, or other content, bind them accordingly.

Do not hash only the body and omit the path ID. Nor include a self-declared role in the fingerprint and treat it as an authority source.

Same key with different content must produce a clear response. While the first attempt is still executing, a later one must wait within bounds or receive status per contract, rather than running independently a second time.

### 8.2. Recognize replays before new-run guards

The first `EXECUTE` may have already changed state to `EXECUTING` and incremented version. Always checking `APPROVED` before recognizing replay can cause a valid retry to fail with an error misaligned with the command's intent.

The replay branch must be guarded by result-read permissions, then return the saved result per contract. It does not re-run the transition or append duplicate transition-success history.

A saved `EXECUTING` receipt can still be the valid receipt for the prior command even if the workflow is now `COMPLETED`. If the client needs current state, use an appropriately authorized read action.

### 8.3. Different failure modes behave differently

- Parse or binding failure: no valid command existed to execute.
- Permission or guard failure: no successful business change produced.
- Transaction rollback: retry requires current facts and corresponding handling policy.
- Commit succeeded but response lost: reconcile or replay the same command.
- External side effect timed out: keep the execution and resolve the unknown outcome.

Persisting error outcomes by key is a separate contract choice. Do not record an error as a success or reuse the same key for a different command without checking.

Expiring command log retention does not erase workflow invariants. An old request returning later still must not create a rule-breaking new execution simply because the key is no longer in the store.

## 9. Asynchronous state transitions and callbacks

A workflow may have two related state machines:

```text
Business request:
    APPROVED → EXECUTING → COMPLETED or EXECUTION_FAILED

Execution:
    pending dispatch → dispatched → confirmed, unknown, or deterministic failure
```

Not every system needs these exact names. What must be preserved is that infrastructure progress states do not automatically substitute for business outcomes.

### 9.1. Outbox only records an accepted intent

A flow can look like:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API handler
    participant D as Database
    participant W as Worker
    participant P as External service

    C->>A: EXECUTE + version + key
    A->>D: Write EXECUTING, execution, history, outbox
    A->>D: Commit
    A-->>C: Execution receipt
    W->>D: Read authoritative execution
    W->>P: Execute with stable operation identifier
    P-->>W: Result or unknown outcome
    W->>D: Apply controlled result command
```

Workers can retry or redeliver events. Preserve `executionId` and deduplication mechanisms per the integration contract.

Never call an external system before commit and expect a local rollback to undo the effect. If the external call succeeded before local recording, reconcile instead of creating a new business execution.

### 9.2. Results must match the active execution

A callback or message must be checked for:

- Authoritative sender and verified facts per contract.
- Operation identifier mapping to the right tenant and request.
- `executionId` matching the active execution attempt.
- `workflowGeneration` and related content matching.
- Outcome carrying sufficient meaning to cross the corresponding edge.
- Event not already applied as a new effect.

A `SUCCESS` string in the body alone is insufficient to move any request to `COMPLETED`.

Tenant or `requestId` in a callback are values to reconcile against server-side mappings. Never use them to arbitrarily attach an external outcome to any object.

### 9.3. Late or conflicting callbacks

An old execution's outcome must not complete a new workflow round.

If a failure arrives after `COMPLETED`, or success arrives after a recorded failure, do not apply a "last message wins" rule to arbitrarily flip states. Store the evidence and handle via authorized reconciliation, correction, or compensation mechanisms.

Do not discard meaningful results merely because they arrive late, yet never turn them into authority to bypass the state machine.

### 9.4. Execution permissions and deadlines

Define whether permissions are locked at acceptance or must be re-checked before significant effects. If an execution has a deadline or revocation condition, the worker must enforce that exact contract.

`ExecutionPlan` should not be a blank check for the worker to fetch extra IDs, change recipients, or use the latest price outside the approved snapshot.

If price conditions or evidence are no longer usable, follow an appropriate re-evaluation flow. Never silently change content while keeping the old decision.

## 10. Multiple API versions, batches, and administrative paths

### 10.1. All versions enforce the same invariants

An old status-updating route must not become a bypass around the new command route's guards.

Adapters may map old inputs to commands, but permission sources, state machines, and write conditions must remain intact. Compatibility should not be achieved by dropping version checks or approvals for old clients.

If a version cannot express a required precondition, define a migration or rejection policy rather than fetching the latest data and substituting it on the caller's behalf.

### 10.2. Public states and internal states

An API may expose a coarser public state than the internal model. Mappings must be clear and not mislead clients about what has completed.

An old client encountering an unknown state must not treat it as `DRAFT` or `APPROVED` and enable dangerous actions. The server remains responsible for validating commands.

Similarly, a server encountering an unrecognized state value must not guess an allowed edge. An error or authoritative compatibility handling is required.

### 10.3. Batches are not `setStatus` across all IDs

Every object in a batch needs proper tenant, permissions, source state, and version per contract.

If the batch is atomic, one invalid item must prevent all related changes. If partial results are allowed, each item remains a controlled unit with no half-saved transitions.

Use proper lock ordering when touching multiple objects. Never check permissions or state on the first item and apply them to the rest.

### 10.4. Administration and special data fixes

Troubleshooting needs may call for special actions, yet scope, authority, grounds, and audits must be defined.

Never equate an admin role with the ability to set any state without evidence. When an external outcome needs confirmation or correction, model that as a command with its own meaning rather than writing a `COMPLETED` string to silence alerts.

Data import tools, migrations, and scheduled jobs can also break invariants if they write directly. Establish explicit procedures for those paths instead of assuming they are safe because they are not public APIs.

## 11. Responses, UI, and state-transition history

The API must state clearly whether a command was rejected, accepted, or reached a final outcome. Never use a generic message that leads clients to treat command acceptance as workflow completion.

Domain error codes may include:

| Illustrative code | Meaning |
|---|---|
| `TRANSITION_NOT_ALLOWED` | No permitted edge from current state |
| `STALE_VERSION` | Command is based on a version that no longer matches |
| `APPROVAL_CONTENT_MISMATCH` | Evidence does not match content to execute |
| `EXECUTION_ALREADY_EXISTS` | Logical execution already exists within restricted scope |
| `EXECUTION_RESULT_UNVERIFIED` | Insufficient grounds to use outcome for state transition |
| `OUTDATED_EXECUTION_RESULT` | Outcome belongs to an execution attempt no longer valid |

HTTP response mappings must stay consistent with the contract. State details and causes should only be returned to the extent the caller is allowed to know.

### 11.1. Do not use errors to probe objects

If the caller is outside the tenant or lacks read permission, never return state, approvers, amount, or `executionId` of the object just to explain why the command failed.

Queries and replay results must both preserve scope. A matching key is no reason to disclose another user's receipt.

### 11.2. `allowedActions` is a UI guide

The API can return state, version, and allowed actions for the current actor.

The UI uses them to display appropriate buttons, while the server still re-verifies upon receiving a command. Permissions, quotas, or data may change between requests.

If a command conflicts, the client can reload. Never automatically resubmit `APPROVE` or `EXECUTE` on new content without necessary confirmation.

A lagging projection may be used for progress display per contract. Never use stale cached state as the sole source for sensitive writes.

### 11.3. Audits must tie to actual transitions

Success history should link:

```text
tenant, requestId, and workflowGeneration
commandId and action
actual actor along with represented subject if any
before and after states
version, contentRevision, and relevant policy
decisionId or executionId
decision timestamp and correlation
```

An action that does not change the state name may still need history because it recorded a decision or changed content.

Success audits must be transactionally consistent. Blocked attempts have their own observability path and must not become false success-transition events.

For callbacks, audits must capture origin and result grounds. Never log as if a user clicked an action that was actually confirmed by an integrated system.

Do not log raw credentials or full sensitive payloads when a protected reference suffices for verification.

## 12. Testing APIs by edges, permissions, and concurrency

### 12.1. Matrix of invalid call paths

| Scenario | Result to verify |
|---|---|
| Calling `APPROVE` while still `DRAFT` | Does not skip `SUBMIT` |
| Calling `EXECUTE` without sufficient approvals | Does not transition to `EXECUTING` |
| Client sends fake `fromState` or `toState` | Does not alter server's decision source |
| Caller has role but wrong tenant or scope | No reading or transitioning out-of-scope objects |
| Owner self-approves violating separation of duties | Ownership does not remove independence guard |
| Stale `expectedVersion` | Not applied to new content outside contract |
| Stale UI state | Handler uses authoritative data |
| Content changed after approval decision | Not executed using mismatched approval |
| Single decision before quorum | Does not treat whole request as `APPROVED` |
| Same key replays completed `EXECUTE` | Returns permitted receipt; no extra execution |
| Same key but changed target or content | Detected as a different command |
| Different key while current execution round already accepted | Business invariant still prevents duplicate execution |
| `APPROVE` and `CANCEL` competing | Only valid progression under protected ordering |
| Self-asserted `SUCCESS` callback | Does not transition to `COMPLETED` unverified |
| Valid-source callback for wrong execution or generation | Does not complete current round |
| Conflicting or late callback | Does not apply last-message-wins rule |
| Timeout with unknown outcome | Does not auto-finalize success or deterministic failure |
| Legacy route or different method invoking same business flow | Does not bypass policy |
| Batch mixing states or tenants | Enforces atomic unit and per-object permissions |
| Admin tool setting arbitrary status | No ungrounded edges in normal flows |
| Action records decision without changing state | Still checks permissions, version, and records history |

### 12.2. Synchronized concurrency tests

Command pairs worth testing:

1. `APPROVE` against `CANCEL` on the same `SUBMITTED` state and version.
2. Two `EXECUTE` calls with different keys on the same `APPROVED` round.
3. Editing content against `SUBMIT`.
4. Transferring ownership against an action depending on current owner.
5. Two contradictory results for the same execution.
6. Command replay while a callback advances the state further.

Use synchronization points to create real contention, then re-read committed sources. Sequential tests or mocks returning fixed states do not prove correctness of locks and write conditions.

If permission or policy facts live outside the local transaction, tests must follow published consistency guarantees. Do not assume locking the request resolves all concurrent modifications.

### 12.3. Fault injection between steps

Failure points to consider:

- After updating root but before inserting execution.
- After inserting execution but before history or outbox.
- After writing outbox but before commit.
- Commit succeeded but response lost.
- Worker called external system with unknown outcome.
- External result arrived but callback or consumer redelivered.
- Command log retention expired while old request returns.

For pre-commit failures, related local data must roll back. For post-commit lost responses, do not open another execution. For unknown external outcomes, preserve evidence for reconciliation.

Do not inspect only the response. Check root, decisions, execution, outbox, history, and related actual side effects.

### 12.4. Data must stay intact when transitions are blocked

```text
state unchanged by failed command
version and generation do not increment partway
content, price, owner, and tenant not altered to legitimize command
no rule-breaking new decision or execution
no fake success-transition history
no outbox requesting effects from blocked command
no external calls before acceptance gate
no deletion of valid data from prior commands
```

Denial logs and protective metrics may be written per policy. They must never be confused with a committed transition.

### 12.5. Command-sequence testing

Beyond individual edges, include sequences such as:

```text
SUBMIT → CANCEL → APPROVE
SUBMIT → rule-violating content edit → APPROVE
APPROVE → EXECUTE → retry EXECUTE
EXECUTE → timeout → callback redelivery
open valid new round → receive callback from old round
```

After each step, verify invariants and produced effects. A blocked step must not expose partial data to subsequent steps.

Preserve accurate history: a request once approved, rejected, or holding an unknown execution must not have its trail wiped just to create a clean happy path.

## 13. Practical exercise

Design an API for a purchase request with submission, independent approval, and asynchronous execution.

1. Write a table of command, source, target, permissions, and guards for each edge.
2. Distinguish actions that leave state unchanged from actions that cross an edge.
3. Design DTOs so clients cannot set actor, approval status, price, or `executionId`.
4. Choose `version`, `contentRevision`, and `workflowGeneration` to use.
5. Diagram the transaction opening execution and records that must commit together.
6. Define idempotency scope, fingerprint, and replay behavior.
7. Describe how callbacks are verified and bound to the active execution.
8. Show how the same invariants hold across legacy routes, batches, and admin tools.
9. Write test cases for `APPROVE` competing with `CANCEL` and an old callback arriving after opening a new round.
10. Specify responses, audits, and data to verify when an edge is rejected.

A secure state-transition API turns caller intent into an authorized decision with valid source state and business grounds. Outcomes must be recorded consistently with related effects so direct endpoint calls, out-of-order steps, duplicate sends, or late results cannot forge an unauthorized path.
