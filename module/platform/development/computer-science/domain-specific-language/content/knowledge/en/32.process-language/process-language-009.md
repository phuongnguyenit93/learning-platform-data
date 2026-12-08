# Progress Tracking

In a Domain-Specific Language for processes (Process DSL or Workflow DSL), a definition typically describes steps to execute, branching conditions, parallel tasks, deadlines, and human wait points. When a process starts, the engine creates a concrete execution and orchestrates steps according to that model. Users and operational systems need to know where the execution currently stands, what parts have finished, what work remains, whether it is waiting on data or approval, and when the process might conclude.

**Progress tracking** is the capability to record, compute, and present the execution state of a process instance over time. It links the process definition to the runtime execution, steps, tasks, events, checkpoints, and results to answer questions such as: is the process running, completed, failed, or suspended; which steps are done; which branches are waiting; by what rule is overall progress determined; and who or what component must act next.

Example of an order-fulfillment DSL:

~~~text
process FulfillOrder(order: Order) {
    step ValidateOrder {
        validate order;
    }

    step ReserveInventory {
        reserveInventory(order);
    }

    parallel Fulfillment {
        branch Payment {
            capturePayment(order);
        }
        branch Shipment {
            createShipment(order);
        }
    }

    humanTask ConfirmDelivery {
        assign to order.owner;
        wait for deliveryConfirmation;
    }

    step CompleteOrder {
        markCompleted(order);
    }
}
~~~

While the process instance runs, a tracking view can report that `ValidateOrder` and `ReserveInventory` are complete, the `Payment` and `Shipment` branches are running or one has finished, and `ConfirmDelivery` is waiting for the owner's confirmation. Only after confirmation is received and `CompleteOrder` finishes does the instance move to completed.

Progress tracking is not merely rendering a percentage bar. Processes can contain branches, loops, optional steps, retries, human wait tasks, and unpredictable wait times. A figure like 70% is meaningful only when the DSL or runtime clearly defines how it is calculated. In many cases, current status, waiting steps, and completed milestones are more informative than an ungrounded percentage.

## 1. What is progress tracking?

Progress tracking is observing a process instance throughout its execution lifecycle and maintaining a queryable representation of its current state and state transition history.

A progress tracking system typically needs to:

- Identify the process definition and version that created the instance.
- Identify each process instance and its child steps/tasks.
- Record statuses of the instance, steps, branches, and tasks.
- Collect events when executions start, transition, complete, or fail.
- Compute progress according to the structure and semantics of the process.
- Persist state durably enough to continue tracking across restarts.
- Expose APIs, dashboards, or notifications for users and other systems.
- Retain history for investigation, auditing, and processing-time analysis.

### Progress vs. status

Status indicates which state an object is in, such as `RUNNING`, `WAITING`, or `COMPLETED`. Progress describes the completion level of multi-part work. A `RUNNING` instance could be at 20% progress, 80%, or an indeterminate percentage.

### Progress vs. duration

Duration tells how much time has elapsed or is expected to remain. A process running for 10 minutes is not necessarily 50% complete if a final step could take several hours. Elapsed time is not a progress metric unless the process model explicitly defines an estimation rule.

### Progress vs. health

Health reflects whether execution is operating normally—for example, whether there are errors, backlogs, stale heartbeats, or disconnected dependencies. An instance might be at 80% yet unhealthy due to a continuously retrying branch; conversely, it might be healthy while waiting for human approval.

## 2. Why do process DSLs need progress tracking?

### Displaying status to end users

Process initiators want to know whether their request was received, is being processed, needs extra info, or is finished. This reduces manual inquiries and creates a transparent experience.

### Coordinating operations

Operators can spot tasks waiting too long, failing branches, workers with missing heartbeats, or abnormal queue growth in order to intervene.

### Managing SLAs and deadlines

Processes can have overall deadlines or per-task deadlines. Tracking supplies the data to tell whether an instance is at risk, has breached an SLA, or needs escalation.

### Recovery and resuming execution

When the engine restarts, checkpoints and state show which steps finished, which are waiting, and which can resume. Progress tracking is therefore directly tied to persistence and recovery.

### Bottleneck analysis

State histories and timestamps reveal which steps consume the most time, which queues back up, or which task types retry frequently.

### Audit and accountability

For critical business processes, organizations need to know who approved, who executed tasks, when states changed, and which process definition version was used.

## 3. Levels of objects to track

A process typically has multiple structural levels. Tracking only at the instance level may be insufficient to explain progress.

| Level | Object | Typically tracked information |
|---|---|---|
| Definition | Process definition | Name, version, structure, and progress policy. |
| Instance | One process run | Status, start/end times, progress summary. |
| Scope | Group of steps or block | Aggregated status, child scopes. |
| Step | A step in the definition | Status, start/end, retries, output reference. |
| Task | Assigned or executed work | Assignee, queue, deadline, completion. |
| Branch | Branch in parallel/race flow | Individual branch statuses and join condition. |
| Event | Runtime event | Sequence, timestamp, source, and correlation. |
| Checkpoint | State persistence point | State version, position, and recovery data. |

### Definition and instance

A definition is the process model declared in the DSL. An instance is a specific run of that definition. One definition can spawn thousands of instances; each instance needs its own ID tied to the right definition version.

### Step and task

A step is a structural element in the process definition. A task is runtime work executed by a worker, service, or user. One step can generate multiple tasks—for instance, calling multiple systems or assigning work to multiple people.

### Scope

A scope groups part of a process, such as a transaction scope, subprocess, or parallel block. Scopes can aggregate statuses from child steps and carry their own error-handling rules.

### Events and checkpoints

Events record what happened; checkpoints store the state needed for recovery. Event history and checkpoints complement each other rather than replacing one another.

## 4. Process instance lifecycle

A process instance typically transitions through several states from creation to completion.

Example state model:

~~~text
CREATED -> READY -> RUNNING -> COMPLETED
                       |
                       +-> WAITING -> RUNNING
                       |
                       +-> FAILED
                       |
                       +-> CANCELLED
                       |
                       +-> SUSPENDED -> RUNNING
~~~

Suggested statuses:

| Status | Meaning |
|---|---|
| `CREATED` | Instance created but orchestration has not started. |
| `READY` | Eligible to start or placed into a queue. |
| `RUNNING` | Engine is executing one or more steps. |
| `WAITING` | Waiting for an event, timer, external response, or human task. |
| `SUSPENDED` | Paused by request or policy. |
| `COMPLETED` | Process ended successfully per definition semantics. |
| `FAILED` | Process ended due to an unhandled error. |
| `CANCELLED` | Instance canceled by request or policy. |
| `TIMED_OUT` | Overall deadline or execution limit expired. |
| `COMPENSATING` | Running compensating steps after error or cancellation. |
| `COMPENSATED` | Compensation process completed. |

Real state models may merge or add states. Clearly specify which terminal states cannot transition further and which states can resume.

### State transitions

Every state transition should have clear conditions. For example, `WAITING -> RUNNING` happens only when the awaited event is received and validated. `FAILED -> RUNNING` should not happen automatically unless the system defines explicit retry/restart semantics.

### Terminal states

`COMPLETED`, `FAILED`, and `CANCELLED` are typically terminal. `COMPENSATING` is not yet terminal because the engine still has work to run. If reopening or restarting is allowed, distinguish the old instance from a new attempt or execution.

### Pause and suspend

Pausing may only halt the scheduler briefly; suspending may persist state to resume later. The DSL/runtime needs to define whether timers keep running while suspended.

## 5. Step and task lifecycle

Each step has its own state machine. An instance can be `RUNNING` while one step is `WAITING` and another step in a parallel branch is `COMPLETED`.

Example:

~~~text
PENDING -> READY -> RUNNING -> COMPLETED
                       |
                       +-> WAITING -> RUNNING
                       |
                       +-> RETRYING -> RUNNING
                       |
                       +-> FAILED
                       |
                       +-> SKIPPED
                       |
                       +-> CANCELLED
~~~

Common statuses:

- `PENDING`: not yet eligible to run.
- `READY`: dependencies finished and the step can run.
- `RUNNING`: worker is executing.
- `WAITING`: waiting for an event, resource, or human input.
- `RETRYING`: preparing to re-execute after failure.
- `COMPLETED`: step finished per contract.
- `FAILED`: step failed with no automatic retries left.
- `SKIPPED`: step skipped due to branch condition or policy.
- `CANCELLED`: step canceled.
- `COMPENSATING`: running compensating action.

### One step can have multiple attempts

If a task fails and retries, do not overwrite old attempt history. The step can have an overall status of `RUNNING` or `RETRYING`, while each attempt has its own ID, start/end times, error, and result.

### User-assigned tasks

Human tasks can transition from `READY` to `ASSIGNED`, `CLAIMED`, `IN_PROGRESS`, `COMPLETED`, or `EXPIRED`. Record the assignee, group, deadline, and completion timestamp.

### Completion contract

A step is marked `COMPLETED` only when its completion criteria are satisfied. A worker returning without error may not suffice if committed data or external confirmation is still required.

## 6. Data model for progress tracking

A runtime model can include these records:

~~~text
ProcessInstance
  instanceId
  definitionId
  definitionVersion
  status
  startedAt
  updatedAt
  completedAt
  progress
  currentScopes[]
  stateVersion

StepExecution
  stepExecutionId
  instanceId
  stepDefinitionId
  parentScopeId
  status
  startedAt
  completedAt
  attemptCount
  outputReference

TaskExecution
  taskId
  stepExecutionId
  taskType
  assignee
  status
  dueAt

ProgressSnapshot
  instanceId
  completedUnits
  totalUnits
  percentage
  calculationPolicy
  calculatedAt
~~~

This is a conceptual model. It can be stored as relational tables, document records, event streams, or a hybrid. What matters is separating definition identity, runtime execution identity, and attempt identity.

### Stable IDs

Step definition IDs must remain stable across deployments if history needs to be linked. Do not rely solely on step position in a list, since inserting a step earlier shifts indices. Step execution IDs identify specific executions; attempt IDs identify single tries.

### State version

`stateVersion` increments whenever instance state updates. It supports optimistic concurrency and lets clients know if a snapshot is newer.

### Progress snapshots are derived data

Percentages can typically be computed from step states and progress policies. If snapshots are cached for fast queries, record the calculation policy/version and timestamp; never treat snapshots as an independent source of truth separate from events/state.

## 7. Event model for progress tracking

A common way to preserve history is recording events whenever a process or step changes.

Example events:

~~~text
ProcessCreated
ProcessStarted
StepReady
StepStarted
StepWaiting
StepCompleted
StepFailed
StepRetryScheduled
TaskAssigned
TaskClaimed
TaskCompleted
BranchJoined
ProcessSuspended
ProcessResumed
ProcessCompleted
ProcessFailed
ProcessCancelled
~~~

An event should include:

- `eventId`: unique ID.
- `instanceId`: related process instance.
- `stepExecutionId` or `taskId` where applicable.
- `sequence`: ordering within the instance or partition.
- `eventType`: event category.
- `occurredAt`: when the event occurred.
- `recordedAt`: when the event was persisted.
- `actor` or `source`: user/worker/service generating the event.
- `correlationId` and `causationId`: linking the business flow.
- `payload`: data required by the event.

### Event time and processing time

`occurredAt` can originate from a worker or external system; `recordedAt` is when the event store received it. The two timestamps can differ due to network delays, clock skew, or queues. Use sequence numbers or causal ordering when logical order is required.

### Append-only events

Historical events are normally not edited in place. If mistakes occur, emit a correction or administrative event. This preserves the audit trail and supports rebuilding projections.

### Duplicate events

Workers or message brokers may resend events. Event consumers need idempotency keyed by event ID or operation ID so progress is never incremented twice.

## 8. Calculating progress percentage

Progress percentages are useful when users need an overview signal, yet the calculation must match process structure.

### Counting completed steps

For a sequential process with equally weighted steps:

~~~text
progress = completedSteps / totalSteps * 100
~~~

For example, 3 of 5 steps finished yields 60% progress. This is intuitive but unsuitable when small and large steps involve vastly different effort.

### Step weights

Weights can be assigned to steps:

~~~text
step ValidateOrder weight 1;
step ReserveInventory weight 2;
step CapturePayment weight 3;
step CreateShipment weight 4;
~~~

As earlier steps finish, progress equals completed weight divided by total weight. Weights are estimates provided by designers or process owners; they do not automatically reflect real elapsed time.

### Milestone-based progress

A process can define business milestones like `OrderValidated`, `PaymentCaptured`, `ShipmentCreated`, and `Delivered`. Milestones can be more informative than percentages because they convey outcomes users understand.

### Work-unit progress

For batch processes, calculate processed records out of total records—for instance, 800/1,000 orders imported. Distinguish processed, succeeded, failed, and skipped.

### Sub-process progress

A step can contain nested subprocesses. Parent progress can aggregate child progress by weight, while avoiding double-counting the same work across levels.

### Unknown total work

For unbounded streams or processes waiting on a stop condition, total units are unknown. In these cases percentages are meaningless; display status, processed item count, or throughput metrics instead.

## 9. Weighted progress and choosing weights

A general formula:

\[
P = \frac{\sum_i w_i c_i}{\sum_i w_i} \times 100\%
\]

Where:

- \(w_i\) is the weight of work unit \(i\).
- \(c_i\) is the completion fraction of the unit, typically from 0 to 1.
- \(P\) is the aggregated percentage.

For example, three steps have weights 1, 3, and 6. The first step is done, the second is 50% done, and the last has not started:

\[
P = \frac{1(1) + 3(0.5) + 6(0)}{1+3+6} \times 100 = 25\%
\]

### Choosing weights by effort

Weights can reflect estimated effort, work-item counts, processing cost, or milestone value. Pick one meaningful basis and apply it consistently within a process version.

### Avoid arbitrary weights

If step weights lack justification, percentages can create an illusion of false precision. Users might interpret 80% as 80% of time or effort completed even when the formula is only a rough estimate.

### Runtime data weights

In batches, weights can come from actual record counts. If total records grow while the process runs, progress can drop even though no work was undone. Define whether the denominator may change and how the UI explains it.

### Pinning progress policies

Progress calculation policies should be pinned to the process definition version. Changing weights while instances are running could shift historical percentages without any new work events. Pin the policy at instance start or emit an explained migration event.

## 10. Progress in conditional branches

Processes often contain `if/else` branches, switches, or gateways. Not every step in the definition executes in a single instance.

Example:

~~~text
if order.total >= 1000 {
    requireManagerApproval;
} else {
    autoApprove;
}
~~~

If `order.total` is 500, `autoApprove` is chosen while `requireManagerApproval` is bypassed. If the denominator still counts both branches as required steps, progress will never reach 100%.

### Eligible work units

The denominator must count only work units actually selected or eligible to participate under the instance's semantics. Steps on unselected branches can have status `NOT_APPLICABLE` or `SKIPPED`.

### Skipped is not failed

A step skipped because a condition evaluated to false can be a valid outcome. Never treat it as an error or incomplete work.

### Branch selection events

Emit an event recording which branch was chosen and the deciding condition. This tells the progress projector which branches belong to the instance's scope.

### Re-evaluation

If the process allows mutating data that causes branches to be re-evaluated, define whether an already-started branch can change. Switching branches may require compensation and progress correction.

## 11. Progress in loops

Loops create multiple iterations of the same step definition. Distinguish step definitions from per-iteration step executions.

Example:

~~~text
for each item in order.items {
    processItem(item);
}
~~~

If there are 100 items and 65 are finished, item-based progress can be 65%. However, each item may take different durations and errors may be retried.

### Iteration identity

Each iteration needs a stable ID or key, such as item ID. Avoid using indices if the list can be reordered or have elements inserted.

### Dynamic collections

If items are added while the process runs, total work units can increase. Specify whether the collection is snapshotted at start or read dynamically.

### Unbounded loops

For `while` loops or event-driven loops, there is no fixed denominator. Displaying iteration counts, throughput, or current condition status is usually more sensible than a percentage.

### Retrying an iteration

An item that fails and retries must not be counted as two items. Progress must reflect logical work units while attempts are tracked separately.

### Partial completion

A batch may have some items succeeded, some failed, and some waiting. Progress should display the breakdown rather than only a single aggregate number.

## 12. Progress in parallel tasks

A parallel block executes multiple branches concurrently. A parent scope finishes only when its join condition is satisfied.

Example:

~~~text
parallel Fulfillment {
    branch Payment {
        capturePayment(order);
    }
    branch Shipment {
        createShipment(order);
    }
    branch Notification {
        sendConfirmation(order);
    }
}
join all;
~~~

### Aggregating across branches

If three equally weighted branches have two finished, that can correspond to 66.7% of the parallel block. If branches differ in effort, apply weights or a dedicated progress policy.

### Join all

The parent completes only when all required branches finish. A failed branch can fail the parent or trigger compensation per policy.

### Join any

The parent can proceed when one branch completes. Remaining branches may be canceled or continue in the background. Progress must mirror join semantics rather than waiting on canceled branches.

### Quorum join

Some processes require at least \(k\) of \(n\) branches to succeed. Progress can reflect branches meeting quorum alongside remaining branch states. Clearly display the completion requirement.

### Branch failures

If one branch fails while others keep running, the parent may be `RUNNING`, `DEGRADED`, or `FAILING` depending on the model. Do not automatically mark the parent failed before the join/error policy resolves.

### Races and cancellation

In a race gateway, the winning branch may cancel other branches. A canceled branch is not necessarily a failure. Progress projections must recognize cancellation as a valid outcome of a race.

## 13. Progress of human tasks

Human tasks generally have long wait times and different states compared to service tasks.

A lifecycle can look like:

~~~text
CREATED -> READY -> ASSIGNED -> CLAIMED -> IN_PROGRESS -> COMPLETED
                         |          |
                         |          +-> RELEASED -> READY
                         +-> EXPIRED
~~~

### Assignment

Tasks can be assigned to a user, role, or group. Progress views need to show who or which group holds the task, respecting access permissions.

### Claim and start

In some systems, tasks sit in an inbox before being claimed. Once claimed, the task has a specific owner; once started, that person begins work. These milestones can measure wait time versus active work time.

### Completion

Human tasks can require form submission, attachments, approval, or a decision. Tasks complete only when data is validated and durably saved.

### Delegation and reassignment

Tasks can transfer owners. History must record prior/new assignees, actors, and reasons. Reassignment should not reset accumulated wait time.

### Deadlines and escalations

Tasks can have `dueAt`, reminders, and escalation policies. Dashboards can distinguish on-track, due soon, and overdue.

### Privacy

Not everyone viewing process progress may see handler names or form contents. Progress APIs must enforce permissions per task and data field.

## 14. Progress of timers, event waits, and external callbacks

A process can pause to wait on time or external events.

Example:

~~~text
wait for paymentConfirmation timeout 24h;
~~~

While waiting, the process can be `WAITING`. Useful info includes the awaited event, wait start time, deadline, estimated time remaining, and timeout behavior.

### Timer states

Timers can be scheduled, fired, canceled, or expired. Record scheduled and actual fire times, timezone, and clock source.

### Event correlation

External events must match the right process instance and wait state. Correlation keys should be stable and not rely solely on fields that can collide.

### Duplicate callbacks

External systems can send callbacks multiple times. Event consumers need idempotency so one callback does not complete a task or advance progress twice.

### Late events

Events can arrive after a timeout. The DSL must define whether late events are ignored, manually reviewed, or trigger a compensating branch.

### Waiting is not infinite idleness

A `WAITING` process can still be healthy if waiting on a valid condition. Distinguish normal waiting from a stuck state where an event should have arrived within limits.

## 15. Milestones and stage-based progress

A milestone is a business marker representing a meaningful outcome in a process. It is often easier to understand than step-completion percentages.

Example:

~~~text
milestone OrderAccepted;
milestone PaymentConfirmed;
milestone ShipmentDispatched;
milestone DeliveryConfirmed;
~~~

A timeline can display:

~~~text
Order accepted       [Completed]
Payment confirmed    [Completed]
Shipment dispatched  [In progress]
Delivery confirmed   [Pending]
~~~

### Milestone semantics

Milestones need explicit achievement criteria based on events, outputs, or scope states. Do not mark a milestone complete merely because a similarly named step ran.

### Non-sequential milestones

Some processes reach multiple milestones in parallel or in varying orders. UIs should reflect dependencies rather than forcing milestones into an artificial linear list.

### Stages

Stages group multiple steps into phases like `Validation`, `Approval`, `Fulfillment`. Stage progress aggregates child steps or milestones per policy.

### Milestone rollback

If a process runs compensation or reopens, a milestone can be invalidated or marked compensated. History must keep the initial achievement timestamp alongside the event that changed its state.

## 16. Estimating time remaining

Estimated Time Remaining (ETR) can be helpful, though it is inherently uncertain.

A simple estimation formula:

\[
ETR = \frac{1-P}{P} \times T_{elapsed}
\]

Where \(P\) is progress as a ratio from 0 to 1. This formula assumes a roughly constant progress rate, so it can be inaccurate for processes with long final steps or unpredictable wait times.

### Historical duration

Individual step durations can be estimated from prior instances of the same process version, resource type, and similar workloads.

### Queue time vs. execution time

Separate time spent waiting in queues, worker execution time, and external/human wait time. Aggregating only total duration makes it hard to pinpoint bottlenecks.

### Percentile estimates

Instead of a single number, present an estimated range based on historical p50/p90. Make clear this is an estimate, not a guaranteed deadline.

### Insufficient history

For new process versions or rare input classes, ETR may be unreliable. The UI should display "insufficient data to estimate" rather than fabricating false precision.

### Waiting time

Human approvals or external callbacks often dominate elapsed time and are hard to predict. Estimation models need to separate waiting time from active processing time.

## 17. Progress that increases, decreases, or is indeterminate

A traditional progress bar rises from 0 to 100%, yet real processes can be more complex.

### Monotonic progress

Monotonic progress only increases or stays flat. It fits fixed work-unit sets without rollbacks.

### Non-monotonic progress

Progress can drop when new items are added, work is rediscovered, or a step rolls back. If allowed, the UI needs to explain why the value changed.

### Indeterminate progress

When total work is unknown or waiting on an unscheduled event, show an active/waiting indicator rather than a percentage.

### Can progress reach 100% before a terminal state?

If all business work units finished while the process still runs cleanup or auditing, progress could reach 100% before the instance becomes `COMPLETED`. Define 100% as reached only upon terminal success, or separate `workProgress` from `lifecycleStatus`.

### Failed processes

An instance failing at 80% does not mean 80% of the process succeeded. Display `80% work completed before failure` alongside status `FAILED`, rather than showing a plain green 80% bar.

## 18. Progress in subprocesses and hierarchical processes

A process can invoke subprocesses or create nested scopes.

Example:

~~~text
process FulfillOrder {
    call ValidateCustomer;
    call ProcessPayment;
    call PrepareShipment;
    call NotifyCustomer;
}
~~~

Each subprocess has its own instance or execution scope, while the parent must aggregate status.

### Parent-child linkage

Subprocesses must store parent instance ID and parent step execution ID. This enables navigating from parent to child and querying overall progress.

### Aggregate status

The parent can be `RUNNING` while a child runs, `WAITING` while a child waits on a human task, or `FAILED` when a child hits an unhandled error. Aggregation rules must be defined.

### Aggregate progress

The parent can compute progress from subprocess weights or milestones. Never add parent step progress and all child step progress together if they represent the same work, as that double-counts.

### Deep nesting

For deeply nested processes, APIs can return summaries at the parent level and support drilling into child details on demand. Avoid loading massive entire execution trees on every dashboard request.

## 19. Retry, timeout, and compensation in progress

Retries and compensation change how progress is interpreted.

### Retry

A step failing transiently can retry. The logical step remains incomplete until an attempt succeeds or policy concludes terminal failure.

Progress can display:

~~~text
ReserveInventory
  status: RETRYING
  attempts: 2
  lastError: INVENTORY_SERVICE_TIMEOUT
  nextRetryAt: 10:05:30
~~~

### Timeout

Timeouts can apply to steps, tasks, or the entire process. On timeout, the engine can fail, retry, escalate, run fallback, or compensate. Tracking must show which timeout occurred and how policy handled it.

### Compensation

In sagas or side-effecting processes, a later failure can trigger compensating actions for earlier steps. Progress can then transition to `COMPENSATING`; it should not continue displaying as moving normally toward completion.

### Attempt progress vs. logical progress

Attempt progress reflects the current try. Logical progress reflects whether the step as a whole finished. If a step retries three times and succeeds, it contributes only one completed work unit.

### Retry delays

During backoff, a step can be `RETRYING` or `WAITING_RETRY`. The UI should display the next retry timestamp and attempt count if the viewer has permission.

## 20. Checkpoints and progress recovery

Progress tracking must survive restarts, crashes, or new deployments. Checkpoints store sufficient state so the engine knows where to resume.

A checkpoint can hold:

- Process instance ID and definition version.
- Applied state version or event sequence.
- Current scope and program counter/workflow position.
- Step/task/branch statuses.
- Variables or references to process data.
- Active timers and pending subscriptions.
- Retry metadata and deadlines.
- Pending external operation IDs.
- Compensation state, if any.

### Snapshots and event history

Periodic snapshots can be saved and events replayed from the snapshot up to the present. Snapshots shorten recovery time; event history preserves auditability and reconstructability.

### Exactly-once is not a default assumption

Messages or workers may reprocess after a crash. Steps with side effects need idempotency keys or operation ledgers. Progress events must deduplicate so an action is never counted complete twice.

### Checkpoint consistency

Checkpoints must be persisted consistently with related events or operation state. If the engine records `StepCompleted` without persisting required output, recovery may skip the step and leave the process missing data.

### Definition version pinning

Running instances normally need to continue under the semantics of the definition version active at launch. Migrating to a new version requires an explicit migration plan and an audit event recording the change.

## 21. Persistence and event projection

A tracking architecture can use an event log as the historical source and build projections for querying.

~~~mermaid
flowchart TD
    A[Process Engine] --> B[Execution Events]
    B --> C[Durable Event Store]
    C --> D[Progress Projector]
    D --> E[Instance State View]
    D --> F[Step / Task View]
    D --> G[Metrics and Timeline]
    E --> H[Progress API]
    F --> H
    G --> H
    H --> I[Dashboard / Client]
~~~

### Event store

The event store persists events append-only per instance or partition. It serves as the foundation for auditing and rebuilding projections.

### Projection

Projectors consume events and update tables or documents holding current state. Dashboards query projections instead of replaying all events on every request.

### Eventual consistency

Projections can lag slightly behind the engine. APIs should return `asOfSequence`, `updatedAt`, or state version so clients know how fresh the data is.

### Rebuilding projections

If a projection corrupts or its schema changes, it can be rebuilt from event history. Projectors must be idempotent and safe to rerun.

### Snapshot retention

Not every technical event needs to be kept forever. Retention policies should differentiate audit events, detailed traces, progress snapshots, and aggregated metrics.

## 22. Progress tracking APIs

APIs need to provide both summaries and details, supporting queries for both latest state and history.

Example summary response:

~~~json
{
  "instanceId": "proc-1042",
  "definition": {
    "id": "FulfillOrder",
    "version": "7"
  },
  "status": "RUNNING",
  "progress": {
    "mode": "WEIGHTED",
    "completedUnits": 5,
    "totalUnits": 8,
    "percentage": 62.5,
    "calculatedAt": "2026-11-15T10:05:00Z"
  },
  "currentSteps": [
    {
      "stepId": "CapturePayment",
      "status": "RUNNING"
    },
    {
      "stepId": "ConfirmDelivery",
      "status": "WAITING"
    }
  ],
  "stateVersion": 42
}
~~~

This is an illustrative response. Production contracts must define timezones, numeric precision, nullability, pagination, and how indeterminate progress is represented.

### Summary endpoint

Returns status, progress, current steps, start time, deadline, and last update. Fits list views or dashboards.

### Detail endpoint

Returns step trees, branches, tasks, retries, and milestones. Can paginate or load scoped subtrees.

### Timeline endpoint

Returns event history by cursor or sequence. Never load an entire unbounded event stream in one request.

### Subscribe/push updates

Clients can receive updates over WebSockets, Server-Sent Events, or message subscriptions. Include sequence/cursor tokens so clients can recover after disconnects.

### Conditional requests

APIs can support ETags or state versions so clients fetch new payloads only when state changed. This lowers polling overhead and server load.

### Cancellation and control APIs

Tracking is a read operation; pause, resume, cancel, or retry are control operations. Separate endpoints, permissions, and auditing for control commands from progress-reading APIs.

## 23. Progress visualization UIs

UIs must choose presentations suited to the audience and process structure.

### Progress bar

Fits processes with fixed total work units and stable calculation policies. Pair with labels like `5/8 steps` so users understand the percentage's basis.

### Step list

Displays each step with status, start/end timestamps, owner, and error details. Helpful for clearly ordered processes.

### Timeline

Displays events chronologically: start, wait, retry, completion, approval. Timelines help investigate issues and understand wait times.

### Workflow graph

For branches and parallel flows, graphs highlight which branches finished, are running, or failed. Large graphs need manageable presentation techniques.

### Milestone view

Suits business users who care about major checkpoints rather than runtime internals.

### Task inbox

Human tasks can appear in an inbox with assignee, due date, priority, and status.

### Unknown/indeterminate state

When percentage cannot be computed, the UI should display `Awaiting confirmation` or `Processing` rather than a misleading 0% or 100%.

### Accessibility

Never rely solely on color to distinguish completed, failed, and waiting states. Provide icons, text labels, keyboard navigation, and screen reader descriptions.

## 24. Real-time notifications and updates

Progress updates can be pushed to clients when significant events occur.

Events worth notifying on:

- Process started or completed.
- Process failed or timed out.
- Human task assigned or approaching deadline.
- Task awaiting user input.
- Critical branch failed.
- Process entering compensation.
- SLA at risk of breach.

### Avoiding notification fatigue

Do not notify on every internal step or heartbeat. Batch events, notify only on key transitions, or allow subscriptions scoped by instance, owner, and severity.

### Ordering and replay

Clients may receive events late or duplicated. Messages need sequence numbers and event IDs; clients can deduplicate and request replay from their last cursor.

### Notification preferences

Users can choose email, in-app, or webhook per event type. Keep notification delivery status separate from process status; a failed email does not mean the process failed.

## 25. SLAs, deadlines, and escalations

A process DSL can declare SLAs at the instance, stage, or task level.

Example:

~~~text
humanTask ManagerApproval {
    assign to role.Manager;
    due within 4 hours;
    escalate to role.Director when overdue;
}
~~~

### Business calendars

Deadlines may follow working hours, holidays, and timezones rather than continuous wall time. Specify calendar versions and timezones used.

### SLA clocks

An SLA clock can pause while waiting on a customer or while the instance is suspended. Policies must define which states pause the clock.

### Warning thresholds

Warnings can emit when 80% of SLA time is consumed or when estimated completion crosses the deadline.

### Escalations

When tasks run overdue, the system can send reminders, reassign, or open an incident. Escalation events must be logged in history.

### SLA outcomes

SLAs can be met, breached, or indeterminate due to missing data. Do not infer an SLA breach merely from long wall-clock runtime without accounting for calendars, pauses, and policy.

## 26. Progress and workflow orchestration

Progress tracking is part of the orchestration runtime, yet must not replace the scheduler or execution state machine.

### Scheduler

The scheduler decides which steps are eligible to run and which workers receive work. Tracking records ready/start/complete events and wait durations.

### Worker

Workers execute tasks and emit results/events. Workers must authenticate execution tokens, step identities, and attempts so events attach to the right instance.

### Queue

Queue time can become a bottleneck before a task even begins. Tracking should separate `READY` or `QUEUED` from `RUNNING`.

### External services

Steps calling external services may wait for callbacks. Recording external correlation IDs links progress to downstream systems.

### State machine

The runtime state machine enforces valid transitions. Progress projectors consume transitions or events to build summaries. Never let the UI infer statuses from step names or declaration order in the DSL.

## 27. Progress observability and runtime telemetry

Progress tracking focuses on the business state of an instance. Observability provides technical telemetry on runtime performance and errors.

### Logs

Logs record detailed events, errors, and context. Include `instanceId`, `stepExecutionId`, `attemptId`, and `correlationId` for queries.

### Metrics

Useful metrics:

- Instances by status.
- Running or waiting steps count.
- Throughput of instances completed per minute/hour.
- Queue depth and queue wait time.
- Step execution duration by type.
- Retry and failure rates.
- Human task age and overdue count.
- SLA compliance rate.
- Progress update lag.
- Event processing lag.

### Distributed tracing

Traces can link the process engine with service calls, databases, and workers. Spans should carry instance/step identities without putting personal data or sensitive payloads into attributes.

### Business observability

Business metrics include orders processed, records awaiting approval, or on-time completion rates. Separate these from runtime metrics like CPU, latency, and queue depth.

### Stuck detection

An instance may be stuck if it emits no progress events for an unusual duration despite remaining `RUNNING`. Detection can inspect last progress event, heartbeats, expected duration, and current wait reason.

### Heartbeats

Workers or long-running activities can send heartbeats to prove liveness. A heartbeat does not mean progress increased; it only confirms the worker is alive and still owns the execution.

## 28. Security and access control for progress data

Process progress can expose customer details, transaction statuses, approvers, internal data, or business logic.

### Instance-level authorization

Callers may only view instances belonging to their authorized tenant, project, or scope. Knowing an instance ID never suffices to grant read access.

### Field-level visibility

A user may view status without being permitted to see input payloads, secrets, internal errors, or handler names. APIs must enforce field-level policies on the server.

### Control permissions

Permission to read progress differs from permission to pause, resume, cancel, retry, or reassign tasks. Control operations require separate authorization and auditing.

### Sensitive payloads

Do not store full process variables in event logs when references or summaries suffice. Apply redaction, encryption, access logging, and retention policies.

### Multi-tenant isolation

Partition keys, event queries, caches, and subscriptions must ensure one tenant's instance data never leaks to another tenant.

### Auditing

Log who viewed or controlled processes where policy demands, especially for workflows handling sensitive data or critical approvals.

## 29. Consistency and handling race conditions

Multiple workers can update steps simultaneously. Progress projections must avoid lost updates or double counting.

### Optimistic concurrency

Each instance carries a state version. Updates apply only if the current version matches the expected version; otherwise, the transaction reloads and retries.

### Event sequences

Per-instance or per-partition sequence numbers detect out-of-order or missing events. When out-of-order events arrive, projectors can buffer or rebuild affected state.

### Idempotent projection

Projectors must store processed event IDs or manage offsets transactionally so duplicates never increment completed counts twice.

### Concurrent branches

Two branches finishing nearly simultaneously may both update parent progress. Use atomic updates or sequential projection per event stream.

### Read consistency

Dashboards may read eventually consistent projections. UIs should display the last-updated timestamp or state version so users know a snapshot could lag behind the engine.

### Terminal state races

A `ProcessCompleted` event can race against `ProcessCancelled` or a timeout. The state machine must pick the winning transition deterministically via sequences, compare-and-set, or cancellation policy; final state must never depend on random races.

## 30. Query APIs and pagination

Processes can accumulate thousands of step executions or millions of events. APIs must support hierarchical queries and pagination.

### List instances

Filter by status, definition, owner, creation time, tenant, and SLA state. Enforce page size limits and support cursors.

### Get instance summary

Return overall status, progress summary, current steps, and timestamps.

### Get step tree

Return the step/scope hierarchy. Support `depth`, `includeBranches`, or `includeTasks` flags to bound payload sizes.

### Get event timeline

Return events by sequence or time range, with cursors for subsequent pages.

### Subscribe

Subscriptions can filter by instance ID or predicates. Enforce authorization both at subscription creation and when emitting each event.

### State version and ETag

Clients can send `If-None-Match` or expected versions to reduce payload transfer when state has not changed. Ensure returned versions accurately reflect returned snapshots.

## 31. DSL example declaring tracking policies

A process DSL can allow declaring milestones, weights, visibility, and SLAs.

~~~text
process FulfillOrder(order: Order) {
    progress {
        mode = weighted;
        expose = [status, milestones, currentStep, percentage];
        milestone OrderValidated after ValidateOrder;
        milestone PaymentCaptured after CapturePayment;
        milestone ShipmentCreated after CreateShipment;
        milestone Delivered after ConfirmDelivery;
    }

    step ValidateOrder weight 1 {
        validate order;
    }

    step ReserveInventory weight 2 {
        reserveInventory(order);
    }

    step CapturePayment weight 3 {
        capturePayment(order);
    }

    step CreateShipment weight 3 {
        createShipment(order);
    }

    humanTask ConfirmDelivery weight 1 {
        assign to order.owner;
        due within 48 hours;
    }
}
~~~

This is illustrative syntax, not the syntax of a specific engine. An implementation must define:

- Does `weight` apply to skipped steps?
- Can milestones be invalidated?
- Do human tasks begin contributing progress when ready, assigned, or completed?
- Do percentages count partially running steps?
- Does `expose` enforce API visibility or serve purely as UI metadata?
- Which calendar calculates SLAs, and do clocks pause while waiting?

### Separating progress policy from execution logic

Progress policies should describe observation and aggregation. Never let percentage calculations change process orchestration semantics. The scheduler still executes steps by dependencies and conditions; the progress projector simply reads runtime events to compute summaries.

## 32. Example computing progress from runtime data

Suppose a process has these work units:

| Step | Weight | Status | Completion fraction |
|---|---:|---|---:|
| ValidateOrder | 1 | COMPLETED | 1.0 |
| ReserveInventory | 2 | COMPLETED | 1.0 |
| CapturePayment | 3 | RUNNING | 0.5 |
| CreateShipment | 3 | PENDING | 0.0 |
| ConfirmDelivery | 1 | PENDING | 0.0 |

Total weight is 10. Weighted progress:

\[
P = \frac{1 + 2 + 3(0.5)}{10} \times 100 = 45\%
\]

If a running step lacks a reliable completion fraction, binary step status can be used instead: only completed steps count. That gives 30% progress. Both numbers are valid under different policies; the UI must indicate which method is in use.

### Completion fraction

A step can report internal progress if it processes many work units—for instance, importing 250 out of 500 records gives a completion fraction of 0.5. The runtime must clamp fractions to valid bounds and know whether the denominator is stable.

### Do not double-count nested progress

If step `ImportData` has weight 5 and its child subprocess contains tasks totaling weight 5, the parent must not count both the step's 5 and the children's 5 as independent work. Child progress can determine the parent step's completion fraction.

## 33. Java: modeling progress snapshots

A Java implementation can represent step statuses and progress policies cleanly.

~~~java
enum ExecutionStatus {
    PENDING,
    READY,
    RUNNING,
    WAITING,
    RETRYING,
    COMPLETED,
    FAILED,
    SKIPPED,
    CANCELLED
}

record StepProgress(
    String stepExecutionId,
    String stepDefinitionId,
    ExecutionStatus status,
    double weight,
    double completionFraction
) {}

record ProgressSnapshot(
    String instanceId,
    String definitionVersion,
    double completedWeight,
    double totalWeight,
    Double percentage,
    long stateVersion
) {}
~~~

`percentage` uses nullable `Double` to represent indeterminate progress. Production APIs can use `BigDecimal` or integer basis points to control rounding and avoid floating-point artifacts.

### Calculating weighted progress

~~~java
static double weightedProgress(List<StepProgress> steps) {
    double total = 0.0;
    double completed = 0.0;

    for (StepProgress step : steps) {
        if (step.status() == ExecutionStatus.SKIPPED) {
            continue; // valid only if policy excludes skipped steps from denominator
        }

        double weight = step.weight();
        double fraction = Math.max(0.0,
            Math.min(1.0, step.completionFraction()));

        total += weight;
        completed += weight * fraction;
    }

    if (total == 0.0) {
        return 0.0;
    }

    return completed / total * 100.0;
}
~~~

This is an illustrative example. Rules for excluding `SKIPPED`, handling failed/canceled steps, unselected branches, and dynamic denominators must come from the process's progress policy rather than being arbitrarily hard-coded in a generic helper.

### Updating snapshots safely

Progress projectors should process events by ID and sequence, persisting state and version inside a single transaction or equivalent mechanism. If an event is duplicated, `completedWeight` must not be added again.

## 34. Testing progress tracking

Progress tracking must be tested across state machines, event processing, calculations, and APIs.

### State transition tests

Test valid state transitions and rejection of invalid transitions. For example, `COMPLETED -> RUNNING` must not occur if the definition does not support reopening.

### Sequential process tests

Verify steps finish in order, progress increases per policy, and the instance completes only when all terminal conditions are satisfied.

### Branch tests

Test selected branches, unselected branches, join-all, join-any, quorum, and cancellation.

### Loop tests

Test iteration identity, dynamic collections, retrying a single item, and changing denominators.

### Parallel concurrency tests

Have multiple branches complete simultaneously and verify parent status and progress neither drop updates nor double-count.

### Human task tests

Test assignment, claim, reassignment, completion, expiration, escalation, and view permissions.

### Event idempotency tests

Send the same event multiple times and confirm the projection applies it only once.

### Recovery tests

Restart the engine mid-step, after side effects before checkpointing, during retries, or while waiting on callbacks. Verify the process resumes accurately and progress never regresses erroneously.

### Progress formula tests

Test weights, skipped steps, failures, indeterminate states, partial steps, branches, and rounding. Compare snapshots against expected policy outcomes.

### API and authorization tests

Test pagination, cursors, ETags, state versions, tenant isolation, and field-level visibility.

## 35. Common design mistakes

**Using completed steps divided by total steps for all processes.** This breaks on branches, loops, optional steps, and subprocesses. Progress policies must understand runtime structure.

**Treating elapsed time as percentage complete.** Processes vary in wait times and step durations; elapsed time does not measure work done.

**Counting unselected branches in the denominator.** Instances could never reach 100%. Use `NOT_APPLICABLE` or branch-aware denominators.

**Counting retries as new work.** A step retrying several times remains one logical work unit. Track attempts separately.

**Treating skipped as failed.** A step legitimately bypassed by a condition is not an error.

**Marking the parent complete when a worker returns.** Wait for required commits, join conditions, or postconditions.

**Not tagging events with instance/step versions.** Stale or misrouted events can corrupt progress.

**Not preventing duplicate events.** Broker redeliveries can inflate progress multiple times.

**Storing percentages without storing the policy.** When formulas change, historical figures become unexplainable.

**Letting progress decrease without explanation.** Dynamic denominators or rollbacks can lower percentages; surface the cause and policy.

**Returning all events in a single API response.** Large instances produce massive payloads. Separate summaries, details, and paginated timelines.

**Confusing waiting with stuck.** Waiting on callbacks or approvals can be valid; use deadlines and heartbeats to distinguish them.

**Conflating process status with notification delivery.** A failed email does not mean the process failed.

**Letting anyone control an instance just because they can view progress.** Separate read permissions from control permissions.

## 36. Process for implementing progress tracking in a process DSL

A practical implementation sequence:

1. **Identify viewers:** initiators, performers, operators, managers, and auditors.
2. **Define execution identities:** process instance, scope, step execution, task, and attempt IDs.
3. **Define state machines:** instance/step/task states, transitions, and terminal states.
4. **Design event contracts:** event types, sequences, timestamps, actors, correlation, and idempotency.
5. **Define progress semantics:** step count, weighted, milestone, work-unit, or indeterminate.
6. **Handle flow constructs:** branches, loops, parallel joins, subprocesses, skips, and compensation.
7. **Design human tasks:** assignment, claim, due dates, escalation, and completion.
8. **Design persistence:** event store, snapshots, checkpoints, projections, and recovery.
9. **Build progress APIs:** summaries, step details, timelines, subscriptions, and state versions.
10. **Design UIs:** progress bars, step lists, graphs, milestones, timelines, and task inboxes.
11. **Integrate SLAs/notifications:** business calendars, deadlines, escalations, and delivery tracking.
12. **Design observability:** logs, metrics, traces, heartbeats, and stuck detection.
13. **Design security:** tenant isolation, field visibility, read/control permissions, and retention.
14. **Test:** concurrency, duplicate events, branches, retries, recovery, calculations, and APIs.

## 37. Checklist for a running process instance

When inspecting or investigating an instance, it should be possible to determine:

- Which definition and version does the instance belong to?
- What is the current status and when did the latest transition happen?
- Which steps/scopes are running, waiting, retrying, or failed?
- Are any parallel branches unjoined?
- Are any steps skipped or not applicable?
- Who holds any open human tasks and what are their deadlines?
- Which events or callbacks are being awaited?
- Under what policy is progress percentage computed?
- Are total work units fixed or dynamic?
- Up to which sequence is the progress snapshot updated?
- Have any retries, compensations, or timeouts occurred?
- Is the latest checkpoint sufficient for recovery?
- Does the instance have recent heartbeats or progress events?
- How much SLA time remains or has it been breached?
- Which data and control actions is the viewer authorized to access?
- Can one trace from summary down to individual steps, events, and logs?

## 38. Expected deliverables after designing progress tracking

A complete progress tracking system for a process DSL typically provides:

- **Execution identity model:** definition/version, instance, scope, step, task, and attempt identities.
- **State machines:** lifecycles for processes, steps, branches, and human tasks.
- **Event contract:** event IDs, sequences, timestamps, actors, causality, and idempotency.
- **Progress policies:** count, weighted progress, work-unit progress, milestones, and indeterminate mode.
- **Flow semantics:** branches, loops, parallel joins, subprocesses, skips, retries, and compensation.
- **Checkpoint/recovery model:** snapshots, event replay, state versions, and definition version pinning.
- **Persistence/projection:** event store, current-state views, timelines, and rebuild strategies.
- **API contract:** summary, detail, timeline, subscriptions, pagination, and conditional reads.
- **User experience:** progress bars, step lists, graphs, milestones, task inboxes, and notifications.
- **SLA model:** deadlines, business calendars, pauses, warnings, and escalations.
- **Observability:** logs, metrics, distributed traces, heartbeats, and stuck detection.
- **Security/governance:** authorization, tenant isolation, redaction, auditing, and retention.
- **Test suite:** state transitions, concurrency, duplicate events, branches, loops, recovery, formulas, and API security.

Progress tracking turns a running process instance into observable, explainable, and manageable state. Good designs separate lifecycle status from percentage, clearly identify instances/steps/tasks/attempts, record ordered events while deduplicating, and define progress policies suited to branches, loops, parallel flows, and human tasks. Checkpoints and persistence ensure progress survives faults; APIs and UIs present summaries, milestones, timelines, and waiting steps according to permissions. When progress is computed from versioned, evidenced runtime data—rather than guessed from elapsed time or line counts in the DSL—users know accurately where a process stands and operations can catch bottlenecks, errors, and SLA risks early.
