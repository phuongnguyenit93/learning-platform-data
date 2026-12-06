# Distinguishing a Cancellation Request from Stopping All Side Effects

In an automated workflow, an operator may click **Cancel** while a deployment is running, a migration is processing, or a background task is taking too long. The system receives the cancellation request and may return a message confirming the request was accepted. However, that does not prove all activities have stopped, and even less does it prove that already-applied changes have been undone.

A deployment step may have already sent a command to a cloud provider; a database migration may have already committed; a message may have already been published by a broker; a DNS record may have already been updated; a payment request may have reached the provider before the response came back. Even if the workflow process terminates immediately afterward, external systems can continue processing the received request.

Distinguish three outcomes:

- **Cancellation request:** a signal instructing the workflow to stop subsequent work.
- **Confirmed cancellation:** the workflow has observed the request, stopped at safe checkpoints, and determined the state of in-progress operations.
- **Undoing side effects (compensation/rollback):** a separate process aimed at reversing or offsetting already-occurred changes, if possible and permitted.

A cancellation request is a control intent. It does not automatically stop all side effects and does not automatically return the system to its initial state. In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, understanding this distinction helps pipelines, job runners, and operational tooling report honest state, avoiding declaring full cancellation while external resources or data are still changing.

## 1. What Is Cancellation?

Cancellation is a mechanism requesting that pending or running work terminate early. Work can be a function, request, background job, CI/CD pipeline, multi-step workflow, child process, or an operation dispatched to an external service.

A cancellation request may originate from:

- An operator proactively halting a deployment.
- A user closing or leaving a processing session.
- A request exceeding its deadline and the caller no longer waiting for the result.
- An orchestrator stopping a workflow due to a guardrail condition.
- An earlier step failing so remaining steps should not proceed.
- A resource policy requiring termination of long-running or over-quota jobs.
- A newer version superseding an older job.

Cancellation can be cooperative, where work periodically checks a signal and stops itself at a safe point; or forceful, where the runtime or OS terminates the process or container. These two approaches carry different guarantees.

Cooperative cancellation lets the application finish cleanup, persist state, and close resources cleanly. Forceful termination is useful when a process hangs or stops responding, yet it can skip cleanup and leave behind locks, temporary files, running external requests, or unpersisted state.

## 2. A Cancellation Request Does Not Mean Cancellation Is Complete

When a user clicks Cancel, the system may have only recorded a request. The workflow needs time to propagate the signal to workers, wait for workers to reach checkpoints, stop downstream steps, and handle in-flight operations.

Distinguish these milestones:

| Milestone | Meaning | What Can Be Concluded |
|---|---|---|
| Cancel requested | System recorded the cancellation intent | Request was received |
| Cancel accepted | Orchestrator accepted handling the request | Workflow will execute cancellation per contract |
| Cancellation observed | Worker received or read the signal | Worker can begin stopping at a safe point |
| Cancelling | Stopping subtasks, waiting on in-flight operations or cleanup | Side effects may still complete |
| Cancelled | Workflow reached defined cancellation terminal conditions | Work per contract stopped; does not imply side effects were undone |
| Reconciliation required | External operations have undetermined outcomes | Reconciliation needed before concluding business state |

If an API returns `accepted` or `queued`, it typically only means the cancellation request was accepted for processing. The caller must track the operation ID or workflow ID until a terminal state.

A well-designed system does not display “Cancelled” immediately upon click. It shows “Cancellation requested” or “Cancelling” until the workflow actually reaches its committed terminal condition.

## 3. Defining the Cancellation Contract

Not every workflow has the same cancellation capabilities. Before building a Cancel button or cancellation API, describe precisely what the system guarantees.

A contract should answer:

1. Is the cancellation request persisted durably?
2. At what point does the system stop scheduling new steps?
3. At which points do workers check the cancellation signal?
4. Do subtasks and child processes receive the cancellation signal?
5. Are running external calls waited on, cancelled, or reconciled?
6. Can side effects complete after the cancellation request is sent?
7. Does the workflow clean up temporary resources?
8. When is the status allowed to transition to `Cancelled`?
9. Which side effects require separate compensation?
10. If safe stopping is impossible, what state does the workflow report and who handles it next?

Example contract:

> When a cancellation request is recorded, the orchestrator starts no new steps. Workers stop at the nearest checkpoint, propagate cancellation to subtasks, and wait for in-flight operations within the configured limit. Already-committed side effects are preserved and listed in the outcome. If an external operation's outcome is unknown, the workflow transitions to `Reconciliation required`. Cancelling does not automatically roll back databases or traffic routing.

This contract is far more concrete than “Cancel stops the deployment” because it specifies both boundaries and remaining state.

## 4. States of a Cancellable Workflow

A state machine keeps components aligned on state and blocks invalid transitions.

Reference states:

- **Queued:** work is waiting to execute.
- **Running:** workflow is executing one or more steps.
- **Cancel requested:** cancellation request has been recorded.
- **Cancelling:** worker is stopping the current step, subtasks, or running cleanup.
- **Cancelled:** workflow stopped per contract; side-effect outcomes have been recorded or classified.
- **Completed:** workflow finished normally.
- **Failed:** workflow failed due to an error.
- **Partially applied:** some changes took effect, though the workflow did not complete.
- **Reconciliation required:** operations remain with unknown outcomes or needing reconciliation.
- **Compensation running / Compensation failed:** compensating flow is executing or failed.

Not every product needs every state above. However, never collapse “cancellation requested,” “stopping,” and “stopped” into a single state.

~~~mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Cancelled: Cancel before start
    Queued --> Running: Worker claims job
    Running --> CancelRequested: Receive cancel request
    Running --> Completed: Completed
    Running --> Failed: Error
    CancelRequested --> Cancelling: Worker observes signal
    Cancelling --> Cancelled: Stopped and state determined
    Cancelling --> ReconciliationRequired: Side-effect outcome unclear
    ReconciliationRequired --> Cancelled: Reconciled, work stopped
    ReconciliationRequired --> CompensationRunning: Compensation requested
    CompensationRunning --> Cancelled: Compensation finished per policy
    CompensationRunning --> CompensationFailed: Compensation failed
    CompensationFailed --> [*]
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

Terminal states should be written only once the workflow satisfies the corresponding exit conditions. A workflow may have stopped producing new side effects yet still require reconciliation; reporting `Reconciliation required` is clearer than labeling it `Cancelled` and hiding uncertainty.

## 5. Cooperative Cancellation and Safe Stop Points

In cooperative cancellation, workers inspect the cancellation signal at pre-designed checkpoints. These points commonly lie between steps, between batches, or right before starting a new side effect.

Example:

1. Check cancellation request.
2. Verify preconditions and record operation intent.
3. Execute a time-bounded step.
4. Persist result durably.
5. Check cancellation request again.
6. Start the next side effect only if still permitted.

Long tasks should be split into stoppable units of work. For example, a backfill processing batches of 500 records can check cancellation between batches. If cancelled while a batch is running, the worker can finish the batch or halt at a point where the transaction rolled back safely.

Do not check cancellation only once at the start of the workflow. Requests can arrive later while the worker continues through dozens of steps.

### Pseudocode Example

~~~text
for each batch in migration_batches:
    if cancellation_requested():
        record_checkpoint()
        stop_before_next_batch()

    begin_transaction()
    apply_batch(batch)
    commit_transaction()
    record_batch_result(batch)

    if cancellation_requested():
        record_checkpoint()
        stop_before_next_batch()
~~~

The example assumes batches fit an appropriate transaction. If the operation cannot fit inside an atomic transaction, persist progress and design retries/idempotency to resume or reconcile safely.

## 6. Arbitrary Cancellation Is Not Possible at Every Moment

Some operations stop almost immediately; others stop only after completing the current step; others have no cancellation mechanism once a request is accepted.

Examples:

- Waiting in a queue: can be removed from the queue if no worker claimed the job yet.
- Downloading an artifact: can stop download and delete temp files.
- Building an image: can send a stop signal to the process, though child processes and workspaces must be cleaned up.
- Running a DDL statement: database may allow statement cancellation, though effects depend on engine and DDL type.
- Resource creation request sent to a cloud API: provider may continue provisioning after the client stops waiting.
- Email or message already sent: cannot recall messages already accepted or delivered to recipients.
- Payment already captured: requires a separate refund transaction; stopping the worker does not undo payment.

Thus, classify each step's cancellability and safe stop points. Labels such as `cancellable`, `cancellable-at-checkpoint`, `non-cancellable-after-commit`, or `outcome-may-be-unknown` can be used.

## 7. What Is a Side Effect?

A side effect is any change outside the pure local computation of a worker. It can affect data, resources, users, or another system.

In deployment workflows, side effects include:

- Creating or deleting cloud resources.
- Altering database schemas or data.
- Updating DNS records or load balancers.
- Shifting traffic to a new version.
- Creating deployments, rollouts, or cluster jobs.
- Publishing messages to a broker.
- Sending emails or notifications.
- Modifying secrets, credentials, or access permissions.
- Toggling feature flags.
- Creating snapshots or backups.
- Revoking certificates or decommissioning old resources.

A read operation typically causes no business side effects, yet can still consume resources, generate audit logs, or incur costs. Determine side-effect boundaries based on the real workflow rather than function names alone.

### Side Effects Can Occur Before the Worker Receives a Response

A common scenario:

1. Worker sends a request to create a load balancer.
2. Provider accepts the request and begins provisioning.
3. Network disconnects before the response returns.
4. Worker times out.
5. Operator submits a cancellation request.

The worker does not know whether the resource was created. Stopping the process cannot infer the result. Retrying creation with a new ID might create two load balancers. An operation ID or idempotency key is required to query and reconcile the outcome.

## 8. In-Flight Side Effects and Race Conditions

An in-flight external call is an operation that has been dispatched but has not returned a final result to the caller. Cancellation can arrive at that exact moment.

Three possibilities exist:

- **Not received by target system:** request may be dropped when the connection closes, though protocol behavior still requires verification.
- **Received and processing:** target system may continue to completion even if the caller cancelled.
- **Completed, response lost:** side effect occurred, yet the worker does not know.

Another race condition occurs when a worker sees cancellation is false, immediately receives a cancellation request, and still dispatches a new side effect. When strong guarantees are needed, an in-memory boolean alone is insufficient.

Safeguards include:

- Checking cancellation immediately before each side effect.
- Using operation IDs and durable state.
- Using conditional writes or compare-and-swap when updating workflow state.
- Using fencing tokens or generation numbers so resources recognize stale workers.
- Verifying lease ownership before performing operations.
- Letting target systems reject operations from expired workers or old generations if supported by the API.

Not all providers support fencing tokens. When unavailable, bound operation durations, query state after timeouts, and design reconciliation.

## 9. Stopping Work and Undoing Changes Are Different Processes

**Cancellation** stops the workflow from executing planned subsequent steps. **Rollback or compensation** executes new actions to reverse or offset some side effects that already happened.

For example, if a pipeline created a resource before shifting traffic, cancellation prevents subsequent steps. The created resource may still exist. A separate cleanup workflow can delete the resource if verified unused and permitted by policy.

With migrations, a cancellation request stops future batches. Already-committed batches remain. Dropping columns or restoring data is a separate schema/data change that may carry greater risk than leaving additive structures in place.

With DNS, stopping a pipeline does not restore prior records automatically. Reverting routing requires another DNS update operation with validation and propagation tracking.

Never label a button or message “Cancel and rollback” if the system only sends a cancellation token. If a product intends to perform both, explicitly represent both phases and the conditions for executing compensation.

## 10. Compensation and Sagas

In distributed systems, a single transaction spanning every service is not always available. A workflow may execute multiple steps across multiple systems. If a later step fails, the system can run **compensating actions** to offset effects of earlier steps.

This is the Saga pattern. Each business step can have a corresponding compensating action.

| Completed Step | Possible Compensating Action | Limitations |
|---|---|---|
| Reserve capacity | Cancel reservation | Succeeds only if capacity is not yet in use |
| Create cloud resource | Delete resource | May fail to delete if dependencies already attached |
| Schedule notification | Cancel schedule | Cannot recall notifications already sent |
| Authorize payment | Void authorization | Depends on state and provider |
| Capture payment | Refund | A new transaction; may take time and incur fees |
| Switch DNS | Write previous value | DNS caching prevents instantaneous effect |
| Create new schema | Retain schema or run compensating migration | Dropping schemas can cause data loss |

Compensation is not always a perfect inverse. A sent email cannot be “unsent”; a refund does not erase capture history; reverting DNS does not force every resolver to immediately forget cached entries.

Therefore, compensation must be designed as a business step with its own state, retries, and audit trail. It can fail and require manual intervention.

## 11. Transactions, Commits, and the Point of No Return

Inside an atomic database transaction, cancellation before commit typically allows transaction rollback; after commit, data is durably persisted. Exact behavior depends on the database engine, statement, and driver.

Distinguish between:

- Cancelling before the transaction starts.
- Cancelling while the transaction is executing.
- Cancelling after statements ran but before commit.
- Cancelling while commit is in progress.
- Cancelling after commit succeeded, when the response was lost.

Once commit succeeds, sending cancellation does not automatically reverse the transaction. Altering data requires a new transaction with appropriate compensating or recovery logic.

Certain DDL statements behave differently with transactions than DML depending on the DBMS. Some DDL operations auto-commit or cannot roll back as expected. Before allowing migration cancellation, know what the database engine supports and test on an equivalent environment.

### Defining the Commit Point

Every workflow should define the point after which a side effect is considered committed. Before that point, cancellation or transaction rollback is possible; after that point, separate compensation or recovery workflows are required.

If a workflow cannot identify its commit point, post-cancellation state becomes difficult to explain and reconcile.

## 12. Idempotency Helps Handle Retries and Ambiguous Cancellations

Idempotency is the property where repeating the same operation produces no extra effects beyond the single intended outcome. It is crucial when a worker times out or is cancelled while uncertain whether an external operation succeeded.

For example, a worker submits a deployment creation request with operation key `deploy-2026-12-02-abc`. If the response is lost, the worker can query or resend with the same operation key. The target system returns the previous operation's result instead of creating a second deployment, if the API supports those semantics.

For APIs without idempotency keys, use stable resource naming, check state before retrying, and reconcile to avoid duplicates.

Idempotency does not mean every retry is harmless. Define key scope, idempotency record retention, and how to reject the same key paired with a different payload.

## 13. Recording Intent and Outcome for Each Side Effect

Workflows should persist durable state before and after external side-effecting operations.

An operation record might include:

- Workflow ID and step ID.
- Operation ID or idempotency key.
- Side-effect type and target system.
- Pre-request state.
- Send timestamp and timeout.
- Returned result or error.
- Reconciliation status if outcome is unclear.
- Cancellation generation or workflow status when sent.
- Compensation details, if applicable.

A processing sequence could be:

1. Record intent “about to create resource” with an operation ID.
2. Check cancellation and execution permissions.
3. Send request to provider with a stable operation ID.
4. Record response if received.
5. On timeout, transition operation to `Unknown/Pending reconciliation`.
6. Query provider by operation ID or resource identity.
7. Decide the next step only after determining the outcome.

If a worker crashes after the provider created the resource but before recording the response, the durable intent tells a recovery worker to reconcile rather than create a new resource.

## 14. Propagating Cancellation to Subtasks and Child Processes

A workflow may launch multiple concurrent tasks: build, test, scan, deploy, or migration. Cancelling the parent workflow requires explicit policies per subtask.

Determine:

- Do subtasks receive a cancellation token or signal?
- Does the orchestrator wait for subtasks to stop?
- Do child processes spawn grandchild processes?
- Are cluster containers or jobs terminated?
- Do external service calls have operation IDs for reconciliation?
- Which tasks must complete for safe cleanup?
- Which tasks cannot be cancelled and must be awaited?

Stopping only the parent process does not guarantee child processes stop. On some systems, child processes continue independently after the parent exits. Manage process groups, job objects, containers, or task handles per platform.

If subtasks run on different workers, cancellation signals must be persisted durably or delivered via broker/orchestrator. Cancellation messages can be delayed or duplicated; workers must handle them idempotently and check latest state before initiating side effects.

## 15. Deadlines, Timeouts, and Cancellation

A deadline specifies when work is no longer permitted to continue per caller requirements or policy. A timeout is typically a wait limit for an operation. Cancellation is a signal requesting early termination.

The three concepts are related yet distinct:

- **Timeout:** a waiting period elapsed; does not necessarily prove the external operation failed.
- **Deadline:** the latest timestamp by which work is allowed to finish.
- **Cancellation:** a request to terminate early; may stem from a timeout, user action, or policy.

When a dependency request times out, check whether the result may have occurred. Never treat a timeout as proof that no side effect happened.

Propagate deadlines throughout the workflow so subtasks do not keep working after the caller stopped waiting. However, cleanup and reconciliation may require a separate time budget beyond the initial deadline.

Bound the cancelling phase. If a worker fails to stop within the limit, transition the workflow to an intervention-needed state or forceful termination per policy, clearly logging undetermined side effects.

## 16. Designing Cleanup Without Introducing New Risks

Once cancellation is observed, a worker may need to:

- Stop accepting new work.
- Close files and sockets.
- Cancel timers and subtasks.
- Stop build or test processes.
- Release locks and leases.
- Write checkpoints.
- Remove temporary files or workspaces.
- Record in-flight operations.
- Emit terminal state events.

Cleanup itself can create side effects. For example, deleting temporary resources might accidentally delete resources transferred to another workflow; releasing leases improperly can allow two workers to perform the same operation concurrently.

Therefore, cleanup requires ownership checks and idempotency. Delete resources only if the workflow still owns them and they carry the matching operation ID or label. Never delete based on fuzzy names or guesswork.

Give cleanup its own timeout and log errors. If cleanup fails, the workflow must not pretend it finished cleanly.

## 17. Cancellation in Deployment Pipelines

A deployment pipeline typically spans steps with varying impact levels. Cancellation must halt further expansion of changes and clarify already-occurred side effects.

| Stage | When Receiving Cancel Request | Potential Remaining Side Effects |
|---|---|---|
| Waiting in queue | Remove job before worker claim | No deployment changes |
| Build/test | Stop process at safe point, clean workspace | Temp artifacts or logs may remain |
| Artifact preparation | Stop download or subsequent publishing | Already-published artifacts may still exist |
| Migration expand | Stop before next step; handle current statement per engine | Additive schema or committed batches may remain |
| Rolling update | Stop creating new batches, observe running batch | Some instances may already run the new version |
| Traffic shifting | Stop further routing changes | Partially shifted traffic still hits new target |
| Feature flag enablement | Stop expanding scope | Users already exposed or side effects occurred |
| Cleanup | Clean only resources owned by the workflow | Cleanup may need continuation or manual handling |

A cancel-deployment action should have a clear meaning, such as “halt new deployment steps and hold current state for evaluation.” If the goal is reverting to the previous version, that is a rollback workflow and must be triggered and verified separately.

## 18. Example: Cancelling a Rolling Deployment Mid-Way

Suppose a pipeline is deploying version `2.8` across 10 replicas. Three replicas updated, two are terminating, and five remain on version `2.7`. The operator sends a cancellation request because p95 latency spiked.

A workflow with a solid cancellation contract will:

1. Record the cancellation request and requester.
2. Create no new rollout batches.
3. Ask the controller to pause rollout progression if supported by the platform.
4. Track the two terminating replicas and running Kubernetes operations.
5. Verify the actual state of all 10 replicas.
6. Record that three replicas are on `2.8` and five remain on `2.7`.
7. Confirm the service still has sufficient capacity and readiness.
8. Transition the workflow to `Cancelled` or `Partially applied` per contract.
9. Propose or trigger a separate rollback per defined permissions and policy.

The cancellation request does not automatically turn the three new replicas back into the old version. If a rollback is executed, it is a new update operation that can also fail and must be tracked.

~~~mermaid
sequenceDiagram
    participant Op as Operator
    participant WF as Deployment workflow
    participant K as Cluster controller
    participant Obs as Observability
    Op->>WF: Send cancel request
    WF->>WF: Record Cancel requested
    WF->>K: Stop creating new rollout batches
    K-->>WF: Running operation status
    WF->>Obs: Reconcile replicas and readiness
    Obs-->>WF: 3 new replicas, 7 old/transitioning
    WF->>WF: Record side effects and checkpoint
    WF-->>Op: Cancelled with partial rollout
    Op->>WF: Request separate rollback if needed
~~~

Final state names must match the system's contract. The key is clearly reporting that the rollout stopped while a subset of replicas already changed.

## 19. Example: Cancelling a Workflow During Migration

A pipeline added a new column and started backfilling data in batches. An operator sends a cancellation request while batch 20 is running.

A good design can:

- Refrain from starting batch 21.
- Let batch 20 finish its current transaction or roll back if uncommitted.
- Record the checkpoint and processed record count.
- Record the migration version and remaining record count.
- Keep the new column because old code remains compatible.
- Never automatically drop the column or delete already-backfilled data.
- Allow re-running the backfill idempotently once the cause is resolved.

If the driver reports query cancellation, the team must still inspect transactions and database state. A client-side error is insufficient to conclude the database stopped or rolled back.

## 20. When Is Compensation Needed?

Not every cancellation requires compensation. Compensation can introduce additional risk, cost, or downtime. Perform it only when business goals require reverting partial state and the compensating action has been designed and tested.

Before compensating, determine:

- Which side effects actually occurred?
- Are those resources or data still used by another workflow?
- Does the compensating action fully reverse or only offset at the business level?
- Can it be executed multiple times safely?
- Is separate approval required?
- Could compensation cause downtime or data loss?
- If compensation fails mid-way, how do we resume?
- Which systems require reconciliation before finishing?

For instance, if a pipeline provisioned an ephemeral preview environment dedicated solely to that workflow, deleting the resources may be a reasonable compensation. If a pipeline created a new database column and another application version already uses it, dropping the column could corrupt data and must never happen automatically.

## 21. Designing Clear Cancellation APIs and UIs

Cancellation APIs should distinguish accepting the request from the final outcome.

Illustrative API:

~~~http
POST /workflows/{workflow_id}/cancel
Content-Type: application/json

{
  "reason": "Latency exceeded threshold during canary"
}
~~~

Response may include:

~~~json
{
  "workflow_id": "wf-123",
  "cancellation": "accepted",
  "state": "cancel_requested",
  "status_url": "/workflows/wf-123"
}
~~~

This is an illustrative API contract only. Specific fields and status codes vary by product. Callers must use the status URL or operation ID to track progress rather than treating the initial response as confirmation of stoppage.

The UI can display:

- **Cancel requested:** request has been submitted.
- **Cancelling:** workflow is stopping at safe checkpoints.
- **Cancelled:** work stopped per contract.
- **Partially applied:** workflow stopped, but some side effects remain active.
- **Reconciliation required:** outcome of an external operation is undetermined.
- **Compensation running:** executing compensating actions.
- **Compensation failed:** compensating action failed and requires handling.

The final summary should list completed steps, skipped steps, remaining side effects, and recommended next actions.

## 22. Permissions, Auditing, and Preventing Duplicate Cancel Requests

Not every authorized user should be able to cancel every workflow. A cancellation can disrupt releases, leave migrations half-finished, or leave systems in partial state.

Define:

- Who can submit cancellations.
- Who can cancel production workflows.
- Who can request compensation or rollback.
- Whether extra confirmation is required for high-risk operations.
- How reasons and decision makers are recorded.
- How duplicate cancel requests or requests arriving after workflow completion are handled.

Cancellation requests should be idempotent: submitting the same request multiple times must not spawn multiple cancel flows or multiple compensations. If a workflow is already `Completed`, the system must return its current state rather than pretending to transition it to `Cancelled`.

Audit records should contain workflow ID, requester, timestamp, reason, before/after state, active step, related operation IDs, cleanup outcomes, and compensations. Never write secrets or tokens to audit logs.

## 23. Observing Cancellation and Side-Effect Status

To operate effectively, teams need visibility into how far cancellation progressed and which side effects remain undetermined.

Useful metrics:

- Cancellation requests by workflow type.
- Request acceptance rate.
- Time from `requested` to `observed`.
- Time from `requested` to terminal state.
- Workflows stuck in `Cancelling` too long.
- Subtasks that have not stopped.
- In-flight operations when cancellation arrived.
- Workflows ending in `partially applied` or `reconciliation required`.
- Compensation success and failure rates.
- Side effects discovered after a workflow reported terminal state.

Logs and traces should correlate workflow ID, step ID, operation ID, and correlation ID. Dashboards should display the last checkpoint, committed side effects, and undetermined operations so on-call engineers can distinguish a hung worker from an external provider still processing.

Alert when cancellation exceeds limits, subtasks stop responding, operations fail to reconcile, or cleanup fails.

## 24. Testing Cancellation Semantics

A test that only checks whether the Cancel button changes color or the API returns success is inadequate. Test behavior at multiple timings and under race conditions.

Key scenarios:

1. Cancel a job still in the queue, before a worker claims it.
2. Cancel immediately after a worker starts.
3. Cancel between two steps with no side effects.
4. Cancel while a batch transaction is executing.
5. Cancel after commit but before saving the checkpoint.
6. Cancel after sending an external request but before receiving a response.
7. Provider completes the side effect, yet the response is lost.
8. Cancel concurrently with the workflow transitioning to `Completed`.
9. Send multiple consecutive cancellation requests.
10. Cancel a parent workflow while subtasks are running.
11. Worker crashes after receiving cancellation.
12. Cancellation signal is delayed or misses one replica.
13. Cleanup fails or times out.
14. Compensation fails mid-way.
15. Provider continues processing after the caller stops waiting.

For each case, verify state transitions, operation ledgers, actual side effects, retry behavior, and operator notifications. Test using fault injection in suitable environments to simulate network drops, timeouts, and worker restarts.

## 25. Runbook When Cancellation Fails to Stop a Task

If a workflow keeps running after receiving a cancellation request, on-call operators should:

1. Confirm the workflow ID and current cancellation status.
2. Identify active workers, steps, and subtasks.
3. Check whether the worker observed the cancellation signal.
4. Identify external operations currently in-flight or with unknown outcomes.
5. Prevent creating new side effects if safe to do so.
6. Query target systems by operation ID or resource identity.
7. Record completed side effects and remaining state.
8. Force-terminate processes only after evaluating risk and when permitted by contract.
9. Perform reconciliation or compensation per policy.
10. Verify final state and clearly communicate what still needs handling.

Do not send repeated kill signals without knowing which step the worker is on. Doing so can lose checkpoints, bypass cleanup, or make external operations harder to reconcile.

## 26. Common Misconceptions

**“API returned accepted, so the workflow has stopped.”** Accepted only confirms receipt of the request. Track until a terminal state.

**“Killing the process cancels requests sent to the cloud provider.”** The provider may have received and continued processing the request. Query the operation or resource to determine the outcome.

**“Cancelled means zero side effects.”** A workflow may stop after some side effects already committed. Final status must list them.

**“Cancel is the same as rollback.”** Cancel stops subsequent steps; rollback or compensation is a new action to reverse part of the impact.

**“Timeout proves the operation failed.”** The response may have been lost after the operation succeeded. Reconcile before retrying.

**“Any worker can be force-killed immediately.”** Force termination can bypass cleanup and leave inconsistent state. Use cooperative cancellation first, force-killing per policy when needed.

**“Cleanup is always safe.”** Cleanup can delete resources shared or used by another workflow. Verify ownership and idempotency.

**“Cancelling repeatedly makes it stop faster.”** Duplicate requests do not speed up termination and can trigger multiple compensations in poorly designed systems. Cancellation must be idempotent.

**“If a migration is cancelled, the database reverts automatically.”** Some batches or DDL may have committed. Know transaction boundaries and inspect actual state.

## 27. Safe Cancellation Design Checklist

Before putting a workflow into production, teams should verify:

- Does the cancellation contract clearly state what is guaranteed?
- Does the system distinguish `Cancel requested`, `Cancelling`, and `Cancelled`?
- Do workers check cancellation at checkpoints prior to side effects?
- Is each step classified as `cancellable`, `checkpoint-only`, or `non-cancellable`?
- Do subtasks and child processes receive signals and get tracked?
- Do in-flight operations have operation IDs or status-query mechanisms?
- Are timeouts treated as unknown outcomes where appropriate?
- Are committed side effects recorded in an operation ledger?
- Are retries idempotent and do they prevent duplicate resources/transactions?
- Do fencing or ownership checks prevent stale workers from continuing?
- Does cleanup have time bounds and ownership checks?
- Is compensation defined as a dedicated workflow?
- Do cancellation and rollback have separate permissions, audits, and states?
- Are `Partially applied` or `Reconciliation required` states supported?
- Do dashboards display checkpoints and remaining side effects?
- Have races between cancellation and completion been tested?
- Does a runbook exist when workers or providers fail to stop as requested?

After every cancellation, persist outcomes so operators know what work stopped, which changes remain, and what next steps are needed.

## 28. Connecting Cancellation to the Deployment Lifecycle

In deployment automation, cancellation is an execution flow control mechanism. It stops subsequent steps when risk is detected, yet cannot automatically recall changes already sent to databases, clusters, DNS, cloud providers, or users.

A reliable design persists cancellation requests durably, propagates signals to workers and subtasks, halts at checkpoints, resolves outcomes of in-flight operations, and clearly reports remaining side effects. Changes requiring reversal must be handled through dedicated, verified, and tracked compensation or rollback workflows.

When contracts, state machines, operation IDs, idempotency, reconciliation, and audits are designed together, the Cancel button becomes an understandable and verifiable operational capability. Users know whether the request was merely accepted or work truly stopped; operations teams know which changes remain active and can select the appropriate recovery step.
