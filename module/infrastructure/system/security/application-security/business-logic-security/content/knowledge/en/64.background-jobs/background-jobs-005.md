# Job Cancellation — Cancelling Background Jobs While Preserving Business Rules

> This lesson belongs to the **Background Jobs** chapter of the **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY** module. The focus is on designing cancellation permissions, states, transactions, and idempotency so stopping a job does not become a way to bypass authorization, skip controls, or create duplicate effects.

## 1. Cancelling a Job Is a Business Action

A background job might export reports, reserve inventory, issue refunds, send notifications, or process thousands of objects. When a user clicks "Cancel," the system must answer more than just whether a process is still running:

- Is the requester authorized to cancel the right job and right tenant?
- Has the job not started yet, is it currently running, or has it already sent a command to an external system?
- Does cancellation mean authorizing no further work, stopping remaining processing, or reversing what was already done?
- How are reserved funds, reserved inventory, and unknown outcomes handled?
- Can an old worker, retry, or late message continue producing effects?
- Does the final result reflect how much work completed before stopping?

**Job cancellation** should be understood as a controlled business protocol to halt remaining work under an explicit contract. It encompasses the cancellation request, acceptance decision, halting new step authorization, handling in-flight work, and confirming the final outcome.

Deleting messages from a queue, interrupting a thread, or terminating a container are merely technical operations. Those actions do not by themselves prove that the job stopped safely or produced no external effects.

## 2. Distinguish Meanings Often Lumped Under "Cancel"

| Concept | Meaning | What Cannot Be Inferred |
|---|---|---|
| Cancellation request | The system records the intent to stop | Worker has stopped or no effects are in flight |
| Cancellation acceptance | Cancellation permissions and conditions are valid; the system will stop authorizing remaining work per contract | All previously authorized steps disappear |
| Stop remaining work | No new business steps in the cancelled scope are started | Already-succeeded steps are undone |
| Process interruption | A thread or process is terminated | External transactions did not occur |
| DB transaction rollback | Uncommitted changes in that transaction are rolled back | An already-sent HTTP request is rolled back too |
| Compensation | Executing a compensating business action for effects that occurred | Old history is deleted or balances automatically revert |

Example: a job already sent 30 emails before receiving a cancellation request. The system can stop the remaining 70 emails; it cannot treat the first 30 emails as never sent.

For refunds, cancelling a job does not mean clawing money back from the customer. If an erroneously issued refund must be handled, it requires a separate business process, separate permissions, a separate identifier, and corresponding deduplication controls.

### Minimal Cancellation Contract

A practical contract may be:

> After a cancellation request is committed at the authoritative control point, the system authorizes no new business steps for that job. Steps already authorized before that cutoff may complete and must be tracked until an outcome is known. The job concludes only once the states of executed portions and stopped portions are determined per the contract.

This contract establishes a verifiable cutoff point. It does not promise that an external system stops accepting commands at the exact instant a user clicks a button.

If the business requires a stronger boundary—such as guaranteeing a provider never receives a command after a cutoff—a coordination mechanism at the provider boundary is required. A cancellation flag in an internal database cannot satisfy that requirement on its own.

## 3. Cancellation Permissions by Object and Tenant

Permissions to create, view, run, cancel, and compensate a job are distinct permissions. Someone allowed to view progress is not necessarily allowed to stop the work; even the job creator may not be allowed to cancel once objects enter a special business state.

A cancellation decision may require:

```text
mayCancel = authenticatedActor
            AND actorCanAccessJobTenant
            AND actorCanCancelThisJobType
            AND actorCanAffectTheseBusinessObjects
            AND cancellationAllowedInCurrentBusinessState
            AND requiredApprovalSatisfied
```

Conditions are derived from the authenticated actor, job record, and business objects on the server. Never trust `ownerId`, `tenantId`, `isAdmin`, or `force` merely because the client sent them.

### 3.1. Avoid System-Wide Authority via a Job ID

Illustrative API:

```text
POST /jobs/{jobId}/cancellation-requests
```

Knowing or guessing `jobId` is not proof of cancellation authority. The server must load the job within the permitted tenant scope, then verify specific permissions.

Hard-to-guess UUIDs only reduce ID discovery; they do not replace object-level authorization. Administrative endpoints, support tools, and internal workers also require the same appropriate permission boundaries.

### 3.2. Some Jobs Must Not Allow Arbitrary Stopping by the Subject

For example, a user may cancel their own report export, yet must not cancel a reconciliation job or fraud-check job reviewing their account. A job that has entered settlement may also require different permissions or approvals to halt remaining work.

Do not allow `force=true` to bypass all conditions. If the system supports emergency cancellation, clearly define the job types, objects, effects, authorized roles, deadlines, and required evidence.

Cancellation permissions can also be abused to cause disruption: repeatedly creating and cancelling jobs, stopping someone else's job, or preventing a mandatory workflow from finishing. Rate limits per subject and action type can supplement controls, but do not replace permission and state checks.

## 4. State Model: Separate Cancellation Request from Final Outcome

An illustrative model:

```mermaid
stateDiagram-v2
    [*] --> READY
    READY --> RUNNING: Worker validly claims job
    READY --> CANCELLED: Cancelled before any step authorized
    RUNNING --> CANCEL_REQUESTED: Cancellation request accepted
    RUNNING --> SUCCEEDED: All steps completed
    RUNNING --> FAILED: Confirmed failure
    RUNNING --> RECONCILING: Uncertain outcomes exist
    CANCEL_REQUESTED --> CANCELLED: Remaining work stopped and in-flight work resolved
    CANCEL_REQUESTED --> RECONCILING: Uncertain effects remain
    CANCEL_REQUESTED --> SUCCEEDED: All authorized steps completed the entire job
    RECONCILING --> CANCELLED: Cancellation in effect and outcomes resolved
    RECONCILING --> SUCCEEDED: Confirmed entire job completed
    RECONCILING --> FAILED: Failure confirmed per contract
```

The diagram does not cover every system; transition conditions must be defined per job type. In this example:

- `CANCEL_REQUESTED` means the cancellation request was accepted, not a confirmation that all effects stopped.
- `RECONCILING` means verifying previously authorized or dispatched operations; this state must not be used to keep starting new work after a cancellation request.
- `CANCELLED` means remaining work was stopped per contract and related attempts were resolved enough to conclude. It can coexist with partial completed work.
- `SUCCEEDED` can still be the final state after receiving a cancellation request if the entire job was already authorized and actually completed before anything could be stopped.
- `FAILED` must not be used to mask an uncertain effect and then permit retrying the entire job.

### 4.1. Store Effects Separately from Orchestration Status

A result record should additionally reflect:

```text
jobState
cancelRequestedAt
cancelRequestId
cancelRevision
completedCount
skippedCount
inFlightCount
unknownOutcomeCount
effectSummary
lastReviewedAt
```

`effectSummary` may describe no effect, partial effect, or full effect completed. Counters must have clear definitions and be computed over concrete work sets rather than summing potentially overlapping groups.

A message like "Cancelled; 32 items completed, 68 items not executed" is far more informative than a bare "Cancelled" label that misleads users into thinking nothing ran.

### 4.2. Never Re-Enqueue a Terminal Job via Retry

A late message must not transition `CANCELLED` back to `RUNNING`. If the business permits creating new work, use a new creation command with explicit permissions and scope.

Never simply reset a `cancelled=false` flag on the old job. Doing so can resurrect old messages, old attempts, and expired permissions.

## 5. Invariants to Protect

### 5.1. Authorization and Scope Invariants

- Only actors authorized for the job and related objects may request cancellation.
- After the cancellation-acceptance cutoff, no new business steps are authorized under the chosen contract.
- Workers must not execute against objects outside the job's tenant or object set.
- Cancellation never grants authority to bypass approvals, limits, or child-object permissions.
- Already-completed actions are not re-executed merely because the job stopped and was asked to resume via a new command.

### 5.2. Money and Reserved Resource Invariants

For a refund job:

```text
settledRefunds + reservedRefunds <= refundableLimit
```

Here, items already sent with unknown outcomes may still require holding reservations. Cancelling the job is not a basis for releasing those funds.

For inventory, an order already confirmed or sent to an external warehouse must not be treated like an unused reservation line. Return rules, reservation releases, and order updates must reflect actual state.

### 5.3. Outcome Invariants

- A verified successful outcome is never discarded just because the job received a cancellation request.
- Never report "not executed" for an operation that the provider may have executed.
- Never report cancellation complete merely because a lease expired while an old worker or in-flight request can still create effects.
- History, audit trails, and deduplication identifiers are preserved to handle retries, late callbacks, and reconciliation.

## 6. Decision Points Must Be Durable, Not Tied to One Process

A design storing cancellation flags only in one worker's memory is insufficient for multi-instance systems or systems capable of restarting.

A common layout:

```text
Cancel API
  -> check permissions and state
  -> write cancellation request to authoritative state store
  -> write audit / outbox in same transaction
  -> emit wake-up signal to worker if needed

Worker
  -> read authoritative state before authorizing a new step
  -> handle in-flight work per contract
  -> persist progress and outcome
```

Signals via queues or notification mechanisms help speed up reaction. They must not be the sole record of cancellation. If a signal is lost, the worker must still detect the cancelled state via the durable data store.

Deleting messages is insufficient because messages may already be consumed, temporarily locked, redelivered, or duplicated. Killing one worker also does not stop another instance from picking up the same work.

### 6.1. Recording Cancellation Requests Transactionally

The pseudocode below illustrates business ordering, not syntax for a specific framework or database:

```text
requestCancellation(actor, jobId, requestKey):
  BEGIN
  job = lockJobWithinAuthorizedTenant(jobId, actor)
  verifyCancellationPermission(actor, job)
  verifyRequestKeyMatchesOriginalIntent(requestKey, job)

  if this cancellation request was already recorded:
      return recordedRequestWithCurrentJobState

  if job is terminal:
      recordIdempotentNoOpOrConflictAccordingToContract()
      COMMIT
      return currentStateAndReason

  verifyBusinessCancellationRules(job)
  set cancellationRequested = true
  increment cancelRevision
  record request identity, actor, reason and accepted time

  if no step has been authorized and none can be concurrently authorized:
      mark unstarted work as skipped according to job contract
      release only reservations proven safe to release
      set job state = CANCELLED
  else:
      set appropriate cancellation or reconciliation state

  write durable audit and notification outbox
  COMMIT
```

Every path authorizing new steps must synchronize with this update. Locking the job row in the cancel API without corresponding locks or checks in the worker does not establish an effective boundary.

A repeated request should not create a new cancellation or increment the revision indefinitely. Idempotency rules for the cancel command must be explicit, while every result read still checks current permissions.

## 7. Synchronizing Cancellation with Per-Step Authorization

### 7.1. Check-Then-Execute Gap

Dangerous execution schedule:

```text
T1: Worker reads cancellationRequested = false.
T2: API accepts cancellation and commits.
T3: Worker uses stale data to start a new refund step.
```

Adding an `if` statement at the start of the job does not close this gap. Cancellation acceptance must be serialized with per-step authorization.

An algorithm for mutations within the same database:

```text
authorizeNextStep(jobId, workerToken):
  BEGIN
  job = lockJob(jobId)
  verifyWorkerOwnershipAndFencingToken(job, workerToken)

  if job.cancellationRequested or job is terminal:
      do not authorize new business work
      COMMIT
      return STOP

  step = lockNextEligibleStep(job)
  load authoritative business objects
  verify tenant, execution authority, state and approvals
  verify business limits and existing operation identity
  reserve resources if required
  record the authorized attempt and stable business operation ID
  mark the step as IN_FLIGHT
  COMMIT

  return authorization for that specific attempt
```

In this example, `IN_FLIGHT` includes a step already authorized even if not yet dispatched externally. The system cannot infer "not sent" solely because no response has been recorded.

The cancel API and workers must use a unified synchronization mechanism, such as locking the same job row or a provably correct conditional-update protocol. The choice must align with the actual database's isolation level, read behavior, and locking semantics.

If using versions for conditional updates, checking cancellation and recording step authorization must belong to the same atomic decision. A separate version read followed by an unconditional write still leaves a gap.

Processing paths also need consistent lock ordering—for example job, then step, then balance objects. Retries after deadlocks must preserve idempotency semantics and re-evaluate cancellation requests.

### 7.2. Two Valid Orderings

With a proper serialization boundary, there are two cases:

| Ordering | Outcome |
|---|---|
| Step authorization commits before cancellation | Step belongs to previously authorized in-flight set; handle under in-flight policy |
| Cancellation commits before step authorization | New step is not authorized |

This cutoff is more accurate than when the user sent the HTTP request. A cancel request still waiting on a lock has not taken effect like a committed command.

### 7.3. External Systems Create a Different Boundary

After committing authorization for an attempt, the worker may send a request to the provider. A cancel command can arrive right in between those two events.

Re-checking right before sending reduces reaction latency, yet a gap remains between the final check and the external effect. Never describe it as atomic with the cancel API.

Under this lesson's contract, attempts authorized before the cancellation cutoff may complete. If you must block even attempts authorized but not yet dispatched, design a dispatch-revocation mechanism and validity check on the dispatch path. An extra in-memory flag is insufficient across disconnects or hung processes.

Holding DB locks during network calls cannot roll back the provider if the process fails. It can also tie up resources for long periods; do not treat it as a default solution for cancellation.

## 8. Leases, Stale Workers, and Fencing Tokens

A lease indicates a worker is considered the job owner for a period. Lease expiration allows the system to consider handoff, yet does not prove the old worker died. The worker may simply be paused, disconnected, or waiting on an HTTP response.

A **fencing token** is an epoch number incremented whenever execution ownership is handed off. Updates must check the token so a stale worker cannot continue writing state with expired ownership.

Example:

```text
Worker A receives executionEpoch = 41.
A's lease expires.
Worker B receives executionEpoch = 42.
A resumes and tries to write progress with epoch 41.
State store rejects the stale orchestration update.
```

`executionEpoch` and `cancelRevision` serve different purposes:

- `executionEpoch` identifies the execution ownership generation.
- `cancelRevision` identifies the cancellation decision version.

A unified versioning model may be used if the design proves the required properties, yet never implicitly treat lease renewal as clearing a cancellation request or switching workers as restarting business obligations.

### Limits of Internal Fencing

Checking tokens in the DB blocks updates to that DB. It does not automatically block an HTTP request from an old worker if the provider or dispatch path does not check the corresponding token.

Therefore:

1. Every new step authorization must verify current ownership and cancellation state.
2. Previously authorized attempts must have dedicated identifiers and handling workflows.
3. Conclude cancellation only when no attempts remain capable of producing unmanaged effects per the contract.
4. If the state of an old worker or in-flight request is unproven, maintain an appropriate reconciliation state instead of relying on lease expiration to report success.

Never discard a valid payment result merely because it came from an attempt belonging to an old worker. The old worker must not overwrite orchestration state directly; result evidence may flow through an authenticated, deduplicated, object-bound ingestion and reconciliation pipeline. This mechanism records business truth without restoring the old worker's execution ownership.

## 9. Idempotency for Jobs, Cancel Commands, and Business Effects

There are three distinct layers:

| Layer | Purpose |
|---|---|
| Job creation or intake | Prevent creating multiple equivalent jobs from duplicate requests or messages |
| Cancellation request | Prevent turning retries of the same cancel intent into multiple control changes |
| Business effect | Prevent a refund, shipment, or ledger entry from executing multiple times |

Deduplication at one layer does not replace the other two.

### 9.1. Effect Identifiers Must Survive Retries

A step should keep its business operation ID stable across processing runs. Attempt IDs change on retries; they should not be used as deduplication keys for the same effect at the provider.

```text
Job J-70
  Step S-12
    Business operation R-991
      Attempt A-1 -> timeout
      Attempt A-2 -> query or retry per provider contract
```

If A-2 is a valid resend, it must use the proper deduplication identifier of R-991 while respecting the current cancellation decision. After cancellation, reconciliation must not silently turn into a fresh dispatch.

If a provider does not support deduplication or has no reliable way to verify outcomes, maintain an unknown state and corresponding workflow. An internal unique constraint does not guarantee exactly-once effects in an external system.

### 9.2. Late Messages Must Not Recreate Authority

Upon receiving a message, the worker reloads the job from the authoritative state store. Payloads must not decide on their own that the job still runs, the actor still holds permissions, or which tenant owns it.

An old message may be acknowledged without performing new business work if the job is already cancelled. Acking or routing to error streams must fit the queue system; never infinitely retry a valid halt outcome as if it were a network error.

Do not immediately delete job records or deduplication data after cancellation. Deletion can cause old messages to be treated as new jobs or break correlation between late callbacks and the original operation. Retention periods must cover retry lifetimes, callbacks, and business requirements.

### 9.3. Rerunning Is a Command with Explicit Semantics

If rerunning unexecuted portions is permitted, specify the exact step set to run and the conditions to re-evaluate. For steps already succeeded or with unknown outcomes, never generate new effects simply by creating another job ID.

If the business genuinely requires a new effect, require a separate request and authorization basis. Never use "rerun" as a backdoor past the old obligation's idempotency.

## 10. Resource Cleanup and Handling Late Results

### 10.1. Cleanup Based on State Evidence

| Step Status | Handling Upon Cancellation |
|---|---|
| Unauthorized, no external obligation | Stop step; release reservation if rules allow and no other consumer remains |
| Authorized, not proven unsent | Do not release by default; verify attempt and potential to still cause effects |
| Sent, outcome unknown | Continue reconciliation; retain necessary portion of obligation |
| Confirmed success | Retain outcome; compensate only via a separate authorized workflow if allowed |
| Confirmed failure, no further effect possible | Release per business conditions and atomic update mechanisms |

Cleanup also needs idempotency. Two workers must never double-release a reservation, double-return inventory, or delete a file still used by another job.

Reservations should bind to a business owner and conditional state transitions. A `cleanupDone` flag written after a non-atomic operation may fail to prevent duplicate handling if the process crashes between steps.

### 10.2. Callbacks Must Not Be Blocked Because of a Cancel Label

Typical mistake:

```text
if job is cancelled:
    ignore every provider callback
```

If a callback confirms a refund actually occurred, ignoring it corrupts internal ledgers and can lead to refunding again.

Result-ingestion paths must authenticate the source, verify object and tenant, deduplicate events, match the business operation ID, and update the corresponding obligation. They do not grant authority to restart already-cancelled work.

A callback is also neither implicitly trustworthy nor read-only. If processing a callback triggers a subsequent financial step, that step must still pass corresponding permission and cancellation checks.

### 10.3. Reconciliation Must Continue Operating

Cancelling a job must not block operations needed to learn the truth: status queries, result ingestion, and recording occurred ledger entries. Separate them from authority to create new effects.

For very late callbacks or conflicting information after closure, record the event, open a reconciliation case, or update results with versioned history per workflow. Never silently reopen a job or alter history to mask discrepancies.

## 11. Batch Jobs, Child Jobs, and Recurring Schedules

### 11.1. Partial Cancellation of a Batch

A batch can contain many different states. Storing only a batch-level flag without per-item outcomes makes it hard to know which items finished and which risk duplication.

Define the work set via a snapshot or explicit membership rules. If a job uses dynamic queries, cancellation must stop generating new steps too—not merely stop the worker consuming the current list.

For batches spanning multiple objects, verify cancellation permissions over the actual scope. One user must not cancel an entire batch merely because they hold permissions on one row inside it. If partial cancellation is allowed, identify that subset and evaluate permissions accordingly.

### 11.2. Cascading Cancellation to Child Jobs

A parent job may spawn many child jobs. Clearly define how cancelling the parent affects:

- Spawning new child jobs.
- Child jobs not yet authorized to work.
- In-progress steps in child jobs.
- Jobs sharing results or resources outside the parent job's cancellation authority.

Parent-child relationships must come from authoritative data. Never trust a client-sent list of child IDs and cancel all of them without checking tenant and relationships.

Cascading cancellation must be durable and idempotent. If a process stops halfway through updating child jobs, the system must resume the rest without reviving already-cancelled steps.

### 11.3. Cancelling One Run Differs from Disabling a Schedule

Cancelling today's run does not automatically stop the scheduler from creating tomorrow's run. Conversely, disabling a schedule may not halt an already-running occurrence.

APIs and UIs must distinguish cancelling a specific occurrence, pausing future runs, and stopping both. Each option has distinct permissions, scope, and evidence.

## 12. Running Scenario: Cancelling a Refund Batch

### 12.1. State Before Cancellation Request

Batch `J-70` of `shop-a` contains exactly 100 refund steps:

| Group | Step Count | Meaning |
|---|---:|---|
| Confirmed success | 30 | Effect occurred and recorded |
| Authorized, in flight | 2 | One awaiting response, one timed out with unknown outcome |
| Not yet authorized | 68 | Can be stopped before creating effects |

These counts represent steps, not attempts. Each step has its own refund identifier; totals must be tracked separately by currency and per-payment limits.

An authorized user requests cancellation after noticing part of the input data was wrong.

### 12.2. Correct Behavior

1. The API verifies actor, tenant, cancellation permissions, and state; durably persists the cancellation request and audit record.
2. The authorization boundary ensures the 68 unauthorized steps never start after the cancellation-acceptance cutoff.
3. Workers spawn no additional child jobs or new steps to replace stopped portions.
4. Both already-authorized steps continue being tracked. Reservations for the timed-out step are not released just because the batch is cancelling.
5. The response-awaiting step is confirmed succeeded. Progress becomes 31 succeeded, 1 unknown, 68 stopped.
6. The job stays in reconciliation while the final step remains unknown. Never report "fully cancelled" if completion criteria are unmet.
7. The provider confirms the remaining step also succeeded under the same operation code. The system records it exactly once.
8. Once no unresolved attempts remain under the contract, the job concludes as `CANCELLED` with 32 succeeded steps and 68 unexecuted steps.

This outcome does not mean the 32 refunds were reversed. If one of those items needs correction, create a separate handling workflow after evaluating permissions, basis, and idempotency.

### 12.3. Abuse Paths to Block

- An actor from `shop-b` calls the same job ID to disrupt operations: blocked by object-level and tenant permissions.
- Client passes `force=true` to turn cancellation into erasing trails: no such permission exists in the contract.
- A stale worker continues authorizing steps using pre-cancellation data: blocked at the transaction boundary and execution epoch check.
- Retrying spawns a new job for all 100 steps: must never re-execute the 32 completed obligations or the unknown step.
- Cleanup releases all reservations immediately on cancel request: blocked due to lacking evidence on the two in-flight attempts.
- Callbacks arriving after cancellation are ignored: must never lose the truth about an executed refund.

If in another case all 100 steps had already been authorized and ultimately succeeded, the system may conclude as `SUCCEEDED` with info noting the cancel request could not halt any work. An initial accepted-request response must never be read as a promise that the final outcome is guaranteed to be `CANCELLED`.

## 13. Designing API Responses, Progress, and Auditing

### 13.1. Responses Distinguish Request from Outcome

Example business response when cancellation is accepted but not yet finalized:

```json
{
  "jobId": "J-70",
  "cancellationRequestId": "C-19",
  "requestOutcome": "ACCEPTED",
  "jobState": "CANCEL_REQUESTED",
  "completedCount": 30,
  "inFlightCount": 2,
  "skippedCount": 68,
  "message": "Stopped authorizing new steps; processing already-authorized steps."
}
```

This is an illustrative structure, not a mandatory API standard. In real designs, counters should only be returned once determined consistently. If marking 68 steps happens asynchronously, the response must state that figures are still updating rather than presenting an inaccurate snapshot.

HTTP status codes indicating asynchronous acceptance may be used, yet HTTP codes do not replace business semantics. Clients need a way to read current state and see how many items occurred.

For duplicate requests, return the initial acceptance result alongside current job state. Do not serve a stale cached response that misleads clients into thinking the job is still running or definitively stopped based on an earlier state.

If the job already succeeded before cancellation, the response must indicate no work remained to stop or the request arrived too late per contract. Never relabel it `CANCELLED` just to make every button click look successful.

### 13.2. Auditing Consequential Decisions

At minimum, correlate:

- Job, tenant, task type, and affected object set.
- Requesting actor, execution identity, and authorization basis.
- Request ID, reason, request timestamp, and acceptance timestamp.
- State, `cancelRevision`, and `executionEpoch` at key decisions.
- Authorized steps, attempts, deduplication IDs, and external reference codes.
- Stopped portions, unknown outcomes, and held or released resources.
- Final outcome, reconciliation actions, and any compensating actions.

Writing the state transition and a durable audit or outbox record in the same transaction avoids cases where cancellation takes effect but the process crashes before recording the event.

Never log tokens, payment secrets, or unnecessary personal data. Cancellation permissions must not come with permission to delete job history.

### 13.3. Monitoring Latency and Uncertain States

Useful metrics:

- Time from receiving request to accepting cancellation.
- Time from acceptance until no in-flight work remains per contract.
- Jobs stuck in `CANCEL_REQUESTED` or `RECONCILING` beyond expected SLA.
- Steps erroneously authorized after the published cancellation cutoff.
- Attempts with unknown outcomes and associated obligation amounts by currency.
- Stale-worker updates rejected.
- Cancel commands rejected due to wrong tenant, missing permissions, or invalid state.

Never measure success solely by how fast the cancel API returns. A system that returns immediately while workers keep sending money has low response latency and a broken business contract.

## 14. Attack and Race Condition Testing Matrix

The following scenarios are recommended tests for your applied design, not test results already run in this lesson.

| Scenario | Outcome to Verify |
|---|---|
| User swaps job ID to another tenant | Cannot cancel or read out-of-scope results |
| Actor can view job but lacks cancel permission | Cancel rejected despite ability to view progress |
| Mandatory job prevents account owner from stopping it | Cancellation permission is not inferred from account ownership |
| Client sends `force=true` | Does not bypass approvals, state, or tenant |
| Cancel while job is `READY` | Blocks concurrent authorizations and finishes cleanly if no attempts exist |
| Step authorization races cancellation | Outcome matches defined commit ordering |
| Two duplicate cancel requests | One cancel intent properly recorded; resources not released twice |
| Stale message redelivered after cancellation | Does not return terminal job to running |
| Worker loses lease then resumes | Cannot update orchestration or authorize new steps with old token |
| Stale worker already dispatched command before losing lease | Real outcome recorded via safe path, not discarded |
| Provider times out then succeeds | Reservation not blindly released and no new payout created |
| Callback arrives after cancel request | Obligation updated accurately, deduplicated, stopped work not restarted |
| Process crashes after committing cancel before emitting signal | Worker still detects request via durable state |
| Process crashes between cleanup and recording outcome | Reserved funds or inventory not returned twice |
| Cancel batch while producer is spawning steps | No new steps created beyond accepted cancellation boundary |
| Parent cancel propagates only halfway | Remaining children handled durably without cancelling unrelated objects |
| Disable schedule while occurrence is running | Clearly separates disabling future runs from cancelling current run |
| Rerun with new job ID after cancellation | Does not re-execute already-succeeded or unknown-outcome obligations |
| Execution permissions revoked between queue and run | Obeys current-permissions or designed delegation contract; never uses service privileges to bypass controls |

For race tests, actively control execution order. For example, pause a worker right before the step-authorization transaction, commit the cancel command, and resume the worker; or let authorization commit first and send cancellation afterward to verify in-flight policy.

Provider tests should use simulators or sandboxes to induce timeouts, late results, and duplicate responses without transferring real money. Test assertions must distinguish dispatch counts, effect counts, and internal ledger state.

### Execution Authority After Waiting

A slow job may start after its creator's permissions have changed. Decide explicitly whether the job relies on the user's current permissions or on a separately issued, scoped, time-bounded business delegation.

If using a separate delegation, validate that delegation at execution time. Never use a broad service identity to turn a de-authorized request into a valid action. Conversely, do not assert that every role change automatically cancels all jobs if the delegation contract is not designed that way.

## 15. Designs to Avoid

- **Checking cancellation only once at the start:** long or multi-step jobs keep creating effects after cancellation.
- **Only deleting queue messages:** misses already-consumed messages, duplicates, and running workers.
- **Reporting cancellation complete immediately upon receiving request:** hides in-flight effects and unknown outcomes.
- **Treating timeouts or expired leases as no effect:** easily releases obligations and causes duplicate execution.
- **Releasing all reservations on cancellation:** breaks financial or inventory limits while prior steps may still complete.
- **Ignoring all callbacks on cancelled jobs:** loses evidence of real effects.
- **Changing operation IDs to retry:** breaks deduplication linkage to the original business operation.
- **Letting stale workers overwrite state just because they returned success:** breaks current ownership; real outcomes must be ingested through controlled boundaries.
- **Auto-executing compensations inside cleanup:** folds a new business operation into technical cleanup without permission and idempotency checks.
- **Immediately deleting jobs, audits, and deduplication keys:** leaves no basis to handle late messages or callbacks.

## 16. Self-Assessment Questions

1. Does the "Cancel" button in your system promise stopping new authorizations, halting remaining work, or reversing effects? Which cutoff point is verifiable?
2. Do the cancel API and all workers synchronize on a single authoritative state store?
3. Can anyone allowed to view or create a job automatically cancel every job type? Are permissions checked at tenant and child-object levels?
4. When a lease expires yet an old worker can still send requests, how does the system know and manage that risk?
5. Do sent items with unknown outcomes retain their obligations when the job receives a cancel command?
6. Can duplicate messages, late callbacks, or reruns resurrect stopped work or repeat already-completed work?
7. Does the UI inform users which portions succeeded, which stopped, and which are reconciling?

A proper cancellation mechanism must enforce the same rules as execution: right permissions, right objects, right state, and exact effect counts. Stopping a process has business meaning only when those conditions remain intact.
