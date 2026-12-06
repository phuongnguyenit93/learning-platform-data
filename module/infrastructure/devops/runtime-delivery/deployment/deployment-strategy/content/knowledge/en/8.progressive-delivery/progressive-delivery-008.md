# Managing Workflow State When Orchestrators or Controllers Restart

**Chapter: Progressive Delivery**

This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module. Progressive Delivery orchestrates a release through multiple steps: deploying a new version, shifting partial traffic, observing metrics, awaiting approvals, ramping traffic percentages, completing, or rolling back. Workflows can span minutes to hours and typically depend on multiple systems such as the Kubernetes API, ingress, service mesh, metrics providers, approval systems, and CI/CD orchestrators.

If the orchestrator or controller restarts mid-flight, the workflow must resume from persisted state and actual system state. A newly started controller must neither assume earlier operations never happened nor blindly repeat side effects. This lesson covers durable checkpoint persistence, reconciliation-based recovery, handling repeated operations, coordinating multi-replica controllers, and verifying rollbacks after process restarts.

## 1. Why do release workflows need durable state?

A Progressive Delivery workflow may step through:

1. Creating the new version's workload.
2. Waiting for Pods to become Ready and Available.
3. Shifting a small percentage of traffic to Canary.
4. Collecting metrics and running Analysis.
5. Pausing for observation windows or approvals.
6. Stepping up traffic percentages.
7. Routing 100% of traffic to the new version.
8. Retaining the old version during the rollback window before closing the release.

While running, the orchestrator process can restart due to upgrades, out-of-memory errors, node disconnects, Pod rescheduling, or controller leader changes. If current step progress lives only in RAM, all of that state disappears when the process exits.

For example, the controller invokes the load balancer to shift Canary from 10% to 25%, then crashes before persisting the new step. Upon restart, internal state might still read 10%. Resending the traffic-shift command without inspecting actual state could cause misconfiguration or unintended transitions.

Workflow state must be persisted outside process lifetimes:

- Kubernetes API, via custom resources and their `status` subresources.
- A durable CI/CD orchestrator database.
- The state store of a progressive delivery system.
- An event/checkpoint store with reliable read/write semantics.

Never rely on in-memory variables, process timers, local container files, or single-worker message ordering as the sole source of truth.

## 2. Distinguishing desired state and observed state

A well-designed orchestrator separates **desired state** from **observed state**.

- **Desired state:** what users or pipelines ask the system to achieve, e.g., release 2.8.0, Canary weight 25%, waiting for Analysis success.
- **Observed state:** what the controller verifies from Kubernetes, load balancers, metrics providers, and auxiliary systems.
- **Checkpoint:** a durable marker showing how far the workflow has progressed, which revision was processed, and which operations await verification.

Examples of persistable state fields:

| Category | Example fields | Purpose |
|---|---|---|
| Release identity | release ID, image digest, commit SHA | Pinpoint the exact release being processed |
| Desired state | target version, target weight, strategy steps | Target the controller must converge toward |
| Progress | phase, current step, step attempt | Logical position in the workflow |
| Checkpoint | last completed step, operation ID, checkpoint time | Crash recovery and identifying executed operations |
| Observed state | observedGeneration, observed weight, Ready replicas | Record verified actual state |
| Analysis | query window, result ID, sample count, decision | Resume or verify evaluation steps |
| Pause/approval | pause reason, deadline, approval reference | Restore waiting states |
| Rollback | stable revision, rollback phase, result | Track recovery |
| Errors | condition, reason, message, retry count | Diagnose faults and decide retry or halt |

In Kubernetes custom resources, `spec` usually expresses desired state, while `status` reflects progress and observed state updated by the controller. `status.observedGeneration` tracks which `spec` revision the controller has processed. If `metadata.generation` exceeds `observedGeneration`, the controller knows pending spec changes remain unprocessed.

Never store secrets, tokens, or sensitive credentials inside `status`. Store only references to Secrets or credential managers.

## 3. State machine of a release

An explicit state machine tells the controller which transitions are legal next and what conditions halt the workflow.

Example phases:

| Phase | Meaning | Transition criteria |
|---|---|---|
| Preparing | Creating and validating new workloads | Workload exists, configuration valid |
| WaitingForReady | Waiting for new Pods to become ready | Readiness and availability met |
| ShiftingTraffic | Adjusting traffic ratios | Traffic provider confirms target weight |
| Analyzing | Collecting and evaluating metrics | Analysis passes thresholds or fails |
| Paused | Paused waiting for time or approval | Wait elapsed or valid approval received |
| Promoting | Ramping traffic or switching fully | Prior steps satisfied |
| Verifying | Post-cutover checks | SLOs and business indicators stable |
| RollingBack | Returning traffic to stable | Stable target verified |
| Completed | Release finished | Traffic, workloads, and exit criteria accurate |
| RolledBack | Release ended by restoring stable | Stable verified and new release halted |
| Failed | Workflow cannot proceed automatically | Requires human intervention or decision |

Illustrative diagram:

~~~mermaid
stateDiagram-v2
    [*] --> Preparing
    Preparing --> WaitingForReady
    WaitingForReady --> ShiftingTraffic: Pods meet criteria
    ShiftingTraffic --> Analyzing: Weight verified
    Analyzing --> Paused: Wait or approval needed
    Analyzing --> Promoting: Metrics pass
    Paused --> Analyzing: Resume evaluation
    Paused --> Promoting: Valid approval
    Promoting --> ShiftingTraffic: More weight steps remain
    Promoting --> Verifying: Full traffic shifted
    Verifying --> Completed: SLOs stable
    Analyzing --> RollingBack: Metrics failed
    Verifying --> RollingBack: Post-cutover fault
    RollingBack --> Failed: Rollback unverifiable
    RollingBack --> RolledBack: Stable restored
    Completed --> [*]
    RolledBack --> [*]
~~~

The state machine must enforce valid transitions. For example, it cannot jump straight from `Preparing` to `Completed` without evidence that workloads are ready and traffic points to the right version. When a controller restarts, it reads the saved phase, observes real resources, and continues reconciling toward the next valid state.

A phase name is not proof that an action succeeded. If `status` says `ShiftingTraffic`, the controller must still query the traffic provider to verify actual weights.

## 4. Saving checkpoints at the right moment

Checkpoints must be durably stored with enough context for a new process to resume. For every step with side effects, persist operation intent, execute idempotently, verify the outcome, and then record completion.

A standard sequence:

1. Read the release and current checkpoint.
2. Generate a deterministic operation ID for the step.
3. Persist the in-progress step state along with the operation ID.
4. Invoke the target system passing the operation ID or idempotency key if supported.
5. Read back actual state from the target system.
6. If actual state matches the target, persist the completed checkpoint.
7. If not yet matched, run bounded retries or transition to a failure state requiring handling.

Checkpoint example:

~~~yaml
status:
  phase: ShiftingTraffic
  releaseID: release-2026-11-30-042
  currentStep: 3
  lastCompletedStep: 2
  operation:
    id: release-2026-11-30-042-step-3
    type: SetCanaryWeight
    desiredWeight: 25
    state: AwaitingVerification
  observed:
    trafficWeight: 10
    stableRevision: "sha256:stable-image-digest"
    canaryRevision: "sha256:canary-image-digest"
  observedGeneration: 7
  conditions:
    - type: Progressing
      status: "True"
      reason: WaitingForTrafficVerification
~~~

This illustrates a custom resource layout; real fields must match your controller's schema. `desiredWeight: 25` represents the target, while `observed.trafficWeight: 10` indicates the controller has not yet verified the shift to 25%.

Never mark a checkpoint completed before verifying the operation. Conversely, recording a checkpoint only afterward without a deterministic operation ID leaves a restarted controller unsure whether to retry or skip after a mid-step crash.

In databases, use transactions and optimistic concurrency for checkpoint updates. With the Kubernetes API, status updates must handle `resourceVersion` conflicts by re-reading the latest resource, recomputing state, and retrying instead of overwriting another controller's status.

## 5. Reconciliation: how controllers resume after restarts

Kubernetes controllers operate via reconciliation. They do not depend on remembering which callbacks previously ran in memory; every reconcile reads desired state, observes actual state, and determines the required action.

General recovery loop:

1. New controller starts and registers watches or warms caches.
2. Controller reads custom resources or workflow records from durable storage.
3. Controller reads related resources such as Deployments, ReplicaSets, Pods, Services, Ingresses, or traffic routes.
4. Controller queries metrics systems and analysis state if an evaluation step is active.
5. Compare actual state against desired targets and persisted checkpoints.
6. If a previous action succeeded before its checkpoint persisted, recognize the target state and mark the step done.
7. If the action has not occurred, re-execute using the same operation ID.
8. If actual state conflicts or cannot be verified, pause with an explicit condition rather than taking unsafe actions.

Pseudocode:

~~~text
reconcile(release):
    desired = readDesiredState(release)
    checkpoint = readPersistedStatus(release)
    actual = observeKubernetesAndTrafficProvider(release)

    if desired.generation != checkpoint.observedGeneration:
        validateNewDesiredState(desired, actual)

    step = determineNextStep(desired, checkpoint, actual)

    if step.requiresExternalAction:
        operationID = stableOperationID(release.id, step.id)
        persistOperationIntent(operationID, step.target)

        applyIdempotently(operationID, step.target)
        actual = observeKubernetesAndTrafficProvider(release)

        if actual.matches(step.target):
            persistStepCompleted(operationID, actual)
        else:
            persistWaitingOrFailure(operationID, actual)

    scheduleNextReconcile()
~~~

Reconcile may run multiple times for the same release. Identical input state must converge toward the same goal without creating duplicate side effects.

Avoid writing logic shaped like "run callback A once, then callback B once." A process can crash after A creates a resource but before persisting completion. Reconciliation must detect already-created resources and resume safely.

## 6. Idempotency and external system mutations

The Kubernetes API and cloud systems do not share a distributed transaction with an orchestrator's database. You cannot assume updating local status and shifting external traffic succeed atomically.

Common scenario:

- Orchestrator logs operation intent: shift traffic to 25%.
- Load balancer accepts and applies the change.
- Orchestrator crashes before persisting the completed checkpoint.
- A new process starts and sees the operation still pending.

If the traffic provider API supports idempotency keys, pass the deterministic operation ID. If not, query actual weights before re-issuing commands. Never mint a fresh operation ID on every retry, or the target system may treat it as a brand-new mutation.

| Operation | Idempotent pattern |
|---|---|
| Create Deployment or Service | Use stable names/labels, apply desired manifest, verify owners |
| Create AnalysisRun | Use unique names per release and step, read existing results before recreating |
| Shift traffic weight | Persist operation ID, read actual weight, mutate only if target unmet |
| Create approval request | Key by `release ID + step ID` to prevent duplicates |
| Send notifications | Use notification ID and delivery status; avoid blind resends |
| Rollback | Pin target stable revision, read current traffic/workloads, converge to same target |
| Delete temporary resources | Verify owner references and release state before deletion |

Idempotency does not mean every call can be blindly repeated without checks. Sending emails, creating payments, or emitting events can trigger side effects per call. These require target-side idempotency keys or a uniquely keyed outbox/delivery log.

The standard pattern is **at-least-once execution with idempotent effects**: the controller may invoke an action again, while the target recognizes the shared operation ID and suppresses duplicate side effects.

## 7. Multi-controller coordination via leader election and fencing

Controllers often run multiple replicas for high availability. Without coordination, multiple replicas acting on the same release could shift traffic, write statuses, or spawn duplicate AnalysisRuns simultaneously.

In Kubernetes, leader election typically uses a Lease object:

- One replica acquires the Lease and performs orchestration.
- Other replicas watch the Lease and stand by.
- When the leader fails to renew the Lease, another replica takes over.
- The new leader reads durable state and resumes reconciliation.

Leader election reduces concurrent mutations, yet does not magically cancel in-flight requests from an old leader. An API call sent to a cloud load balancer might still arrive after its Lease expired.

Where supported, pass **fencing tokens** or monotonically increasing generations so target APIs reject stale-leader requests. When target APIs lack fencing, rely on operation IDs, generation checks, and reading actual state before every major side effect.

Guidelines:

- Never treat a local mutex as a distributed lock.
- Never assume one process runs only one reconcile at a time if worker queues allow parallel workers.
- Use optimistic concurrency when updating resource statuses.
- Limit active operations to one per release/step when ordering matters.
- New leaders must wait for cache sync or read directly from the API before performing risky mutations.

## 8. Recovering pauses, timers, and approvals

Progressive Delivery frequently includes wait steps. In-memory timers are lost whenever controllers restart or containers reschedule.

Instead of storing process-local timers, persist start timestamps and deadlines durably:

~~~yaml
status:
  phase: Paused
  pause:
    reason: AnalysisWindow
    startedAt: "2026-11-30T10:00:00Z"
    resumeAt: "2026-11-30T10:15:00Z"
    approvalRequired: false
~~~

When the controller restarts:

1. Read the `Paused` phase.
2. Read `resumeAt` from durable storage.
3. Compare against current UTC time.
4. If not yet due, schedule the next reconcile.
5. If due, re-verify relevant conditions before advancing.

Never rely solely on callback timers registered before a crash. Controllers must reconstruct schedules from persisted timestamps.

For manual approvals, persist approval references, approvers, timestamps, release IDs, and approved steps. When receiving an approval, verify it matches the current release and generation. Stale approvals must never carry over to a new release or changed configuration.

If a user cancels a release while `Paused`, persist cancellation as a durable state transition and reconcile to halt or roll back resources per policy.

## 9. Recovering Analysis and metrics after restarts

Analysis runs over an interval and depends on metrics providers. A controller restart should not arbitrarily reset an evaluation window, as that alters denominators or discards previously observed errors.

Analysis checkpoints should store:

- Unique AnalysisRun ID or resource name.
- Release ID and step index.
- Query, metric definition, or config version.
- Observation window start/end timestamps.
- Collected sample count.
- Latest evaluation result and timestamp.
- State (`Running`, `Successful`, `Failed`, `Error`, or `Inconclusive` per system).

Upon restart:

- If the AnalysisRun still exists and is running, keep watching that same run.
- If the run finished, read its persisted result rather than spawning a new run.
- If the run is missing despite recorded operation intent, check whether it can be recreated with the same deterministic identifier.
- If the metrics provider cannot be queried, mark the state undetermined and retry with backoff; never interpret query errors as success.
- Use the saved time window to avoid double-counting or skipping observation intervals.

Inconclusive results must retain their meaning. Never flip Inconclusive to Successful just because the process restarted or failed to read historical data.

## 10. Failure and recovery matrix

| Crash point | Possible state already reached | Action on controller restart |
|---|---|---|
| Before creating new workload | No new resources exist | Reconcile and create workload per desired state |
| After Deployment creation, before checkpoint | Deployment may already exist | Look up by release ID/owner; do not duplicate |
| While waiting for Pod Ready | Pods starting or failing | Read Pod conditions and events; keep waiting or report error |
| After shifting traffic, before status write | Traffic provider may have updated weight | Query actual weight; if matched, mark step complete |
| During Analysis | AnalysisRun may still be active | Attach to the same AnalysisRun and continue monitoring |
| While Paused | Deadline or approval still active | Read durable timestamp/approval and restore wait state |
| After promotion, before Completed write | Green may already serve full traffic | Verify routes, revisions, and metrics before completing |
| During rollback | Traffic or workloads partially reverted | Continue idempotent rollback toward stable target |
| During cleanup | Some temporary resources already deleted | Check owners and remaining resources, then finish cleanup |

Never infer system state from old process memory. When uncertain, observe the target system and hold the release in a verification-pending state.

## 11. Example checkpoint schema for a progressive release

A custom resource or workflow record might structure `status` illustratively as:

~~~yaml
status:
  phase: Paused
  release:
    id: checkout-2026-11-30-042
    stableImage: registry.example.com/checkout@sha256:stable
    canaryImage: registry.example.com/checkout@sha256:canary
  progress:
    currentStep: 2
    lastCompletedStep: 1
    observedGeneration: 4
  traffic:
    desiredWeight: 10
    observedWeight: 10
    operationID: checkout-2026-11-30-042-traffic-10
  analysis:
    runID: checkout-2026-11-30-042-analysis-2
    state: Successful
    sampleCount: 2400
    completedAt: "2026-11-30T10:10:00Z"
  pause:
    reason: ManualApproval
    approvalReference: approval-7842
    startedAt: "2026-11-30T10:10:00Z"
  conditions:
    - type: Ready
      status: "True"
      reason: CanaryHealthy
~~~

This is a conceptual example, not a universal CRD schema. In real designs:

- Use stable field names with schema versioning.
- Keep `status` concise; offload bulky history to log/event systems or separate databases.
- Store references to AnalysisRuns, approvals, or external operations instead of embedding full payloads.
- Update `status` using `resourceVersion` and avoid overwriting newer statuses.
- Persist UTC timestamps and release IDs consistently across metrics, logs, and traces.
- Ensure `status` can be reconstructed or cross-checked against actual state.

## 12. Controller restart recovery runbook

A foundational runbook:

**Step 1 – Verify controller is operational**

- Inspect controller Pods and current leader.
- Confirm connectivity to the Kubernetes API and required providers.
- Wait for informer/cache synchronization per controller design before making traffic-changing decisions.

**Step 2 – Read durable checkpoints**

- Retrieve release ID, phase, current step, and operation ID.
- Check current `generation` and `observedGeneration`.
- Check pause deadlines or approval references if waiting.

**Step 3 – Observe actual state**

- Read Deployments, ReplicaSets, Pods, and Services.
- Read actual routes/weights from Ingress, gateway, service mesh, or cloud load balancer.
- Read AnalysisRun and metrics provider state.
- Check release IDs on workloads to avoid confusing resources from another release.

**Step 4 – Reconcile**

- If actual state matches the target, mark the checkpoint complete.
- If unmet, run idempotent operations using the stored operation ID.
- If actual state conflicts with the checkpoint, hold the release for verification and emit a clear condition.
- Never skip mandatory Analysis or approval steps.

**Step 5 – Verify outcomes**

- Check actual traffic weights and backends.
- Check Pod Ready/Available states and revisions.
- Check error rates, latency, business metrics, and Analysis outcomes.
- Confirm no duplicate side effects occurred.

**Step 6 – Resume or roll back**

- Advance to the next step if conditions continue passing.
- Remain `Paused` if waiting on durations or approvals.
- Transition to `RollingBack` if guardrails fail.
- Transition to `Failed` and request intervention if a safe state cannot be verified.

## 13. Observing controllers and detecting stuck workflows

Telemetry must distinguish a busy controller from one waiting legitimately or stuck.

| Signal | Meaning | Investigation |
|---|---|---|
| Reconcile count and duration | Frequency and processing time per release | Spot tight reconcile loops or abnormal slowness |
| Queue depth | Releases waiting to reconcile | Check slow providers or under-provisioned workers |
| Last transition time | Timestamp of latest phase change | Detect releases lingering in one phase |
| Observed generation | Which spec revision was reconciled | Detect unreconciled spec changes |
| Operation retry count | Number of operation retries | Distinguish transient glitches from config bugs |
| Provider API errors | Errors from LB, metrics, or approval APIs | Check auth, quotas, networking, and rate limits |
| Active analysis | Running analyses and windows | Detect non-terminating analyses |
| Leader lease | Which replica holds coordination rights | Spot frequent leader flapping |
| Release age | Age of incomplete releases | Detect releases exceeding expected timelines |

Tag every log and trace with release ID, operation ID, step ID, controller instance, and generation. Never use controller Pod names as release identifiers since Pods get replaced on restarts.

Alerts should catch:

- Releases stuck in one phase past expected bounds.
- Operation retries exceeding thresholds.
- `observedGeneration` lagging behind `generation` for extended periods.
- Traffic providers diverging from desired weights.
- Analyses failing to return results.
- Missing or flapping leader leases.
- Releases staying `Paused` past deadlines without promote/cancel decisions.

## 14. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Storing current step only in RAM | Restarts lose progress | Persist checkpoints durably |
| Writing Completed before verifying the action | Status reports success while traffic never shifted | Read actual state before marking complete |
| Retrying API calls with new IDs | Creates duplicate resources or side effects | Use stable operation IDs and idempotency keys |
| Relying solely on Leases against duplicates | Old leader's in-flight calls can still complete | Use fencing/generation and target-state checks |
| Using process-local timers for pauses | Restarts lose resume times | Store UTC deadlines and reconstruct schedules |
| Creating new AnalysisRuns after every restart | Duplicates samples and results | Use unique IDs per release/step and reattach to prior runs |
| Overwriting status without `resourceVersion` checks | Loses newer checkpoints from peer controllers | Use optimistic concurrency and conflict retries |
| Treating metrics-provider errors as Analysis Pass | Ramps traffic without evidence | Use Error/Inconclusive states and hold rollout |
| Rolling back purely from stale status | Actual routes may differ from checkpoints | Read actual routes and revisions before rolling back |
| Deleting resources without owner checks | Impacts unrelated releases | Use owner references, release IDs, and proper finalizers |

## 15. Hands-on lab: restarting a controller mid-Canary rollout

Run in a lab or staging environment with a safely restartable controller, test traffic provider, and observable metrics.

**Step 1 – Create a release**

- Create Stable and Canary with distinct release IDs.
- Start a rollout at 5% weight.
- Persist checkpoints covering phase, step, operation ID, desired weight, and observed weight.
- Confirm state is stored outside the controller process.

**Step 2 – Checkpoint at the Analysis step**

- Allow Canary to receive traffic.
- Start an AnalysisRun keyed by release and step.
- Record query window, sample count, and AnalysisRun ID.
- Confirm Analysis is running or completed.

**Step 3 – Restart the controller**

- Restart the controller Pod in the lab environment.
- If multi-replica, observe leader election.
- Confirm the new controller reads the release and checkpoint.
- Verify the controller neither spawns duplicate AnalysisRuns nor shifts traffic unexpectedly.

**Step 4 – Simulate crash after side effect**

- In the lab, simulate the traffic provider applying the weight while the checkpoint remains uncompleted.
- Restart the controller.
- Verify the controller queries actual weight, recognizes the completed mutation, and updates the checkpoint without repeating side effects.

**Step 5 – Recover a pause**

- Put the release in `Paused` with a future `resumeAt`.
- Restart the controller during the wait.
- Verify the deadline is preserved and the controller advances only after the valid timestamp.
- Submit a stale approval belonging to another release and verify rejection.

**Step 6 – Test rollback**

- Inject a controlled fault causing Analysis to Fail.
- Confirm the controller enters `RollingBack`.
- Restart mid-rollback.
- Confirm the controller reads actual traffic, finishes reverting to Stable, and avoids duplicate side effects.
- Verify metrics, routes, Pods, and release status post-recovery.

### Lab worksheet

| Item | Result to record |
|---|---|
| Release ID | Recovered release identifier |
| Checkpoint | Phase, step, operation ID, and generation |
| Actual state | Pods, revisions, routes, and traffic weights |
| Restart | Timestamp and new controller/leader |
| Idempotency | Call attempts vs. actual side effects |
| Analysis | AnalysisRun ID, query window, and outcome |
| Pause/approval | Deadline, approval reference, and decision |
| Rollback | Phase, operations, actual routes, and outcome |
| Observability | Reconcile duration, retries, queues, and provider errors |

## 16. Completion criteria

A progressive delivery workflow is resilient to restarts when operations can demonstrate that:

- Desired state, observed state, and checkpoints are durably persisted.
- Releases and individual operations have stable identifiers.
- Controllers reconstruct progress via reconciliation against real state.
- Side-effecting operations are idempotent or guarded against duplication.
- Status updates enforce optimistic concurrency and handle conflicts.
- Multi-replica controllers coordinate via leader election, with generation checks or fencing on critical mutations.
- Pauses, deadlines, approvals, and Analyses recover cleanly across process restarts.
- Controllers never interpret undetermined states as success.
- Rollbacks resume cleanly after restarts and verify routes, workloads, metrics, and data.
- Logs, metrics, and traces carry release IDs, operation IDs, and step IDs for investigation.

A controller can restart at any moment without losing progress when every critical decision is persisted durably and every reconcile re-verifies real state. Progressive Delivery then becomes a resumable, verifiable, and recoverable workflow rather than a fragile callback chain tied to a single process lifetime.
