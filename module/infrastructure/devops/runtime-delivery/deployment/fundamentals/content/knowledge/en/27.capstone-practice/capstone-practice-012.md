# Simulating an Interrupted Process and Verifying State Before Resuming

A deployment pipeline can stop abruptly after creating resources, committing migrations, or altering traffic, yet before recording that step's result. When a worker restarts, the orchestrator's state may claim the step is incomplete while the target system already applied the change. Blindly rerunning the whole pipeline can create duplicate resources, run migrations twice, shift traffic by the wrong ratio, or delete components currently in use.

This capstone simulates a deployment workflow interrupted at different points. Learners inspect the operation ledger, reconcile actual target-system state, classify each step, and decide which steps can be retried, which need reconciliation, and which require separate compensation. The goal is proving a deployment can resume from verified state without duplicating side effects or losing track of committed changes.

The practice uses a simulated system named `orders-api`. Commands and data are lab-environment examples; never run them in production. Within **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, this integrates skills across artifacts, configuration, migrations, rollouts, traffic, cancellation, observability, and rollback readiness.

## 1. Learning Objectives

After this practice, learners will be able to:

1. Explain why a worker crash or timeout does not prove an external operation failed.
2. Distinguish recorded workflow state from the real state of resources, databases, and traffic.
3. Design operation IDs, idempotency keys, and durable journals for every side effect.
4. Reconcile an operation with an undetermined outcome before retrying.
5. Classify steps into Not started, In progress, Completed, Unknown, or Partially applied.
6. Verify system invariants before resuming rollout.
7. Resume from a safe checkpoint and skip completed steps.
8. Recognize cases requiring separate compensation, rollback, or rollforward.
9. Prevent two workers from resuming the same workflow simultaneously using leases and fencing tokens.
10. Record evidence so others can review resume decisions.

## 2. Capstone Scenario

The team is deploying `orders-api` from version 5.1.0 to 5.2.0 in a simulated production environment. Release 5.2.0 must add a data column, create a new deployment revision, and shift a fraction of traffic to the new version.

Planned workflow steps:

| Step | Operation | Target System | Side Effect |
|---|---|---|---|
| S1 | Verify artifact and config | Registry, release store | Does not mutate production state |
| S2 | Expand schema via migration | Database | Modifies schema |
| S3 | Backfill data in batches | Database | Writes data |
| S4 | Create workload revision 5.2.0 | Cluster | Creates/updates resources |
| S5 | Wait for readiness and smoke tests | Cluster, application | Sends test requests |
| S6 | Shift 10% traffic to 5.2.0 | Gateway | Modifies routing |
| S7 | Verify SLIs and business outcomes | Observability | Records verification outcome |
| S8 | Mark release complete | Workflow store | Updates workflow status |

Mid-execution, the worker terminates. The orchestrator spins up a new worker and sees the workflow halted at S4. However, the old worker might have already sent the workload revision creation request to the cluster before dying. The cluster may have applied the change even though the worker never wrote the result to the ledger.

The on-call responder does not know whether S4 was applied. Your task is determining actual state and resuming safely.

### Initial Simulated Data

- Workflow ID: `wf-orders-052`
- Release ID: `orders-api-5.2.0`
- Previous release: `orders-api-5.1.0`
- Artifact digest: `sha256:52ab...`
- Config revision: `cfg-prod-208`
- Database migration: `mig-orders-052`
- Target traffic: 10%
- Rollback target: `orders-api-5.1.0`
- Worker lease generation: 17

These values are illustrative identifiers. In real systems, IDs must be unique and durably stored.

## 3. Practice Principles

Throughout the exercise, follow four principles:

**Never infer side-effect outcomes from worker status.** A worker can die after the target system committed the operation. Process exit codes, timeouts, or lost heartbeats do not prove a resource was not created.

**Never rerun a step whose outcome is unknown.** First query the target system using operation ID, idempotency key, or stable resource identity.

**Never rerun completed steps solely to turn a workflow green.** Completed steps must be verified and marked `Completed` in the execution ledger.

**Never automatically undo side effects when continuing is all that is needed.** Compensation or rollback is a distinct action. Perform it only when recovery objectives require it and actual state has been determined.

A safe resume must start by reading durable state and reconciling live state, not restarting from S1.

## 4. State Model to Track

Every step must maintain its own state. Never rely on a single success/failure flag for the entire workflow.

| State | Meaning | Next Action |
|---|---|---|
| Not started | No intent to execute recorded | Can start after checking dependencies |
| Intent recorded | Intent and operation ID persisted | Check before sending request |
| In progress | Request sent or processing | Monitor operation on target system |
| Completed | Outcome verified and durably recorded | Skip on resume |
| Unknown | Unclear whether side effect occurred | Reconcile before retrying |
| Partially applied | Partial change took effect | Identify remainder and invariants |
| Failed | Verified failure outcome | Fix root cause or choose recovery action |
| Compensating | Executing compensating action | Track compensation separately |
| Compensated | Compensation verified complete | Do not rerun original side effect |
| Skipped by policy | Step deliberately skipped | Store rationale and deciding person/rule |

`Unknown` is not `Failed`. `Unknown` indicates missing evidence about the outcome. Retrying an `Unknown` operation can create duplicate side effects if the initial attempt succeeded.

~~~mermaid
stateDiagram-v2
    [*] --> NotStarted
    NotStarted --> IntentRecorded: Record operation intent
    IntentRecorded --> InProgress: Send request
    InProgress --> Completed: Verify and record outcome
    InProgress --> Unknown: Worker disconnected or crashed
    IntentRecorded --> Unknown: Unclear if request was sent
    Unknown --> Completed: Reconcile confirms applied
    Unknown --> NotStarted: Reconcile confirms not applied
    Unknown --> PartiallyApplied: Partial changes detected
    PartiallyApplied --> Completed: Complete remaining work
    PartiallyApplied --> Compensating: Compensation required
    Failed --> NotStarted: Fix cause, create new attempt
    Compensating --> Compensated: Verify compensation
    Completed --> [*]
    Compensated --> [*]
~~~

Real state machines may include additional states, yet must preserve the distinction between not started, running, completed, and unknown.

## 5. Durable Operation Ledger

The operation ledger stores intent, state, and outcomes for each side effect. The ledger must survive worker restarts and not live solely in process memory.

Each record should contain:

- Workflow ID and release ID.
- Step ID and attempt number.
- Operation ID or idempotency key.
- Expected resource identity.
- Target system.
- Intent timestamp.
- Request timestamp if sent.
- External operation ID if returned by provider.
- Current state.
- Verification outcome.
- Worker ID and lease generation.
- Error or `Unknown` reason.
- Checkpoint and evidence reference.

Example record:

~~~yaml
workflow_id: wf-orders-052
release_id: orders-api-5.2.0
step_id: create-workload
attempt: 1
operation_id: wf-orders-052-create-workload
idempotency_key: orders-api-5.2.0-prod
target:
  kind: deployment
  namespace: commerce
  name: orders-api
state: UNKNOWN
worker_id: worker-a
lease_generation: 17
intent_at: "2026-12-02T10:03:00Z"
request_sent_at: "2026-12-02T10:03:02Z"
external_operation_id: null
last_error: "connection lost before response"
evidence:
  - "cluster-readback-pending"
~~~

This structure is illustrative, not a mandatory schema. Never write secrets, tokens, or credentials into the ledger. Evidence should point to access-controlled logs, traces, resource versions, or records.

## 6. Why Record Intent Before Calling the Target System?

If a worker sends a request first and updates the ledger afterward, a crash in between leaves the next run unable to tell whether the operation occurred.

Safer sequence:

1. Generate a stable operation ID.
2. Write intent to the ledger and commit.
3. Verify lease/fencing token.
4. Send request to target system with idempotency key if supported.
5. Record external operation ID or response.
6. Read back actual resource state.
7. Record `Completed` once outcome is verified.

Even this sequence retains a failure window: the target system may commit while the worker crashes before step 5 or 7. Therefore, you need a way to query operations or resources by stable ID.

There is no distributed transaction spanning ledgers and all cloud APIs, clusters, or databases. Designs must embrace unknown outcomes and provide reconciliation.

## 7. Distinguishing Retry, Resume, and Reconciliation

These three operations carry distinct meanings:

- **Retry:** re-executing an operation confirmed incomplete or safely repeatable.
- **Resume:** continuing a workflow from a checkpoint after verifying prior steps.
- **Reconciliation:** comparing stored intent against actual target-system state to determine what happened.

Example:

- Ledger reports S1 Completed, S2 Completed, S3 Completed, S4 Unknown.
- Cluster shows Deployment `orders-api` already at revision 52 with the expected image digest and rollout completed.
- Reconciliation confirms S4 was applied.
- Worker updates ledger S4 to `Completed`.
- Workflow proceeds to S5 without creating another deployment revision.

If the cluster confirms the Deployment lacks revision 52 and no operation is pending, S4 can be retried using the same operation identity after checking lease and preconditions.

## 8. Preparing the Lab and Test Data

Set up a simulated environment or dedicated namespace. This lab does not require production access.

Prepare components:

- A workflow store persisting records across process restarts.
- An operation ledger per step.
- A simulated target system or test cluster.
- A test database with a migration ledger.
- A test gateway supporting traffic weight reads/writes.
- A way to inject failures at chosen points.
- A dashboard or log file containing workflow ID, step ID, and operation ID.

If using test Kubernetes, an example namespace is `lab-deploy-recovery`. If using a simulator, represent resources and states as JSON/YAML files or data tables. Crucially, target state and ledger must be separated so out-of-sync scenarios can be simulated.

### Safety Rules

- Use synthetic data.
- Never use production credentials.
- Never send traffic to real customer services.
- Never run destructive data migrations.
- Never delete resources without verifying ownership.
- Record before/after state for every fault injection.

## 9. Exercise A: Interruption Before Sending Request

At S4, the worker records intent in the ledger yet terminates before sending the Deployment creation request.

Ledger:

| Field | Value |
|---|---|
| Step | create-workload |
| State | Intent recorded |
| Operation ID | wf-orders-052-create-workload |
| Request sent | No evidence |
| External resource | Revision 52 not seen |

Tasks:

1. Read S4's record.
2. Query the cluster by namespace and Deployment name.
3. Confirm no corresponding revision or operation exists.
4. Verify no other worker holds a valid lease.
5. Send the request using the recorded operation ID.
6. Wait for controller convergence.
7. Read back the Deployment and verify image digest.
8. Record `Completed` with evidence.

Expected outcome: S4 executes effectively once. Operation ID does not change just because a new worker process was spawned.

Question: If a resource of the same name exists yet its image digest is still 5.1.0, does that prove S4 never ran? Not necessarily. Inspect resource version, rollout history, and operation metadata to tell whether a prior request created a revision without updating the Pod template.

## 10. Exercise B: Provider Received Request Yet Response Was Lost

The worker sends the workload revision creation request. The cluster receives and applies the spec, yet the connection drops before the worker receives the response. The ledger stays `In progress` or transitions to `Unknown`.

Tasks:

1. Mark the step `Unknown` if outcome cannot be determined.
2. Do not resend the request immediately.
3. Query the resource by namespace/name and operation label.
4. Read `generation`, `observedGeneration`, image digest, and rollout status.
5. Check whether a corresponding operation is still running.
6. If desired revision already exists and passes conditions, record `Completed`.
7. If the request was received and the controller is still processing, continue watching the same operation.
8. If confirmed the request was not applied, retry with the same operation ID.
9. Record evidence and reconciliation timestamp.

Decision table:

| Inspection Result | Classification | Action |
|---|---|---|
| Desired revision exists, rollout complete | Completed | Update ledger, skip creation |
| Desired revision exists, rollout running | In progress | Watch current operation |
| No revision, no pending operation | Not applied | Controlled retry |
| Resource exists with wrong digest or config | Partially applied/Conflict | Stop, investigate, and fix deliberately |
| API unreachable | Unknown | Wait or escalate to manual reconciliation |

Expected outcome: avoid creating duplicate revisions and avoid mistaking a lost response for a provider failure.

## 11. Exercise C: Migration Committed Yet Checkpoint Unrecorded

S3 backfill runs in batches. The worker committed batch 12 to the database yet terminated before updating the checkpoint. The ledger lists batch 12 as `In progress`.

The database includes a migration ledger and test data tables.

Tasks:

1. Check migration ID and schema version.
2. Query count of backfilled records.
3. Check batch markers or idempotency keys.
4. Verify whether batch 12 committed.
5. If committed, update the checkpoint instead of rerunning data-creation logic.
6. If uncommitted, retry the batch inside an appropriate transaction.
7. If partially applied, identify commit boundaries and how to resume.
8. Verify data invariants before marking `Completed`.

Backfills should be designed idempotently. For example, setting a column from an authoritative source by primary key is safe to rerun if the statement assigns a deterministic target value. Incremental operations like `balance = balance + delta` are not inherently idempotent; they require transaction ledgers, unique operation keys, or double-apply guards.

Checkpoint example:

~~~yaml
migration_id: mig-orders-052
batch_id: 12
range:
  from_id: 5501
  to_id: 6000
state: UNKNOWN
expected_rows: 500
committed_rows_observed: 500
idempotency_key: mig-orders-052-batch-12
~~~

If the database confirms 500 rows updated under the operation key, the worker can mark batch 12 `Completed` and continue to batch 13. Never rerun migration DDL or down-migrations merely to synchronize worker state.

## 12. Exercise D: Traffic Shifted Yet Ledger Unupdated

S6 began shifting 10% traffic to 5.2.0. The gateway applied 90/10 weights, yet the worker terminated before saving the checkpoint.

On resume, if the worker reruns a command to "increase by 10%", traffic could become 80/20. This bug stems from using relative operations instead of setting an absolute target state.

Tasks:

1. Read live traffic policy from the gateway.
2. Verify backend versions and release IDs.
3. Check current weights of 5.1.0 and 5.2.0.
4. Compare against the workflow's target of 90/10.
5. If live state is already 90/10, mark S6 `Completed`.
6. If the gateway is mid-transition, monitor the operation or re-read until stable.
7. If live state holds another value, stop and analyze who/which operation changed it.
8. When retrying, set weights to the absolute target using conditional updates or revision checks.
9. Re-read traffic after updating.

Example table:

| Live State | Target | Action |
|---|---|---|
| 100/0 | 90/10 | Apply target 90/10 |
| 90/10 | 90/10 | Mark Completed, make no changes |
| 95/5 | 90/10 | Check active operations and revision before adjusting |
| 80/20 | 90/10 | Halt, identify out-of-band change or duplicate run |
| Unreadable | 90/10 | Hold Unknown, do not send blind commands |

Expected outcome: traffic matches the exact target without drifting across resume attempts.

## 13. Exercise E: Old Worker Still Running When New Worker Starts

A worker loses connection to the workflow store yet keeps executing. The orchestrator grants a lease to a new worker and continues. Both workers may try to update traffic or resources simultaneously.

This is split-brain execution. Checking in-memory workflow state is insufficient to stop the old worker.

Use time-bounded leases and monotonically increasing fencing tokens/generations:

- Worker A receives generation 17.
- A's lease expires.
- Worker B receives generation 18.
- All subsequent mutations must prove the current generation.
- The target system or gateway operation service rejects commands bearing generation 17 once it has seen generation 18.

If a target system lacks fencing support, apply locks/leases at the orchestration layer, conditional updates, and ownership checks immediately prior to side effects. Still, a worker-side lease cannot guarantee safety if the target system has no awareness of the latest generation. Document this limitation in your design.

Tasks:

1. Identify worker ID and lease generation in the ledger.
2. Check current active lease.
3. Revoke or mark the old worker unauthorized to execute.
4. Check side effects the old worker may have emitted.
5. Reconcile operations currently `Unknown`.
6. Allow the new worker to proceed only after verifying fencing/ownership.

## 14. Safe Resume Procedure

When a workflow is interrupted, follow this sequence:

1. **Freeze:** stop creating new steps and prevent multiple workers from resuming concurrently.
2. **Acquire ownership:** obtain a new lease and new generation/fencing token.
3. **Load ledger:** read workflow, release record, step states, and checkpoints.
4. **Inspect live state:** query target systems for every step capable of side effects.
5. **Reconcile Unknown:** determine whether operations applied, are running, never ran, or partially applied.
6. **Check invariants:** verify data, resource, traffic, and identity states align.
7. **Build resume plan:** skip `Completed`, monitor `In progress`, retry `Not started` or verified-safe idempotent actions.
8. **Approval gate:** require approval for conflicts, destructive actions, or unclear states.
9. **Execute:** run remaining steps respecting dependencies and fencing tokens.
10. **Read back:** re-verify actual state after every side effect.
11. **Verify outcome:** run health checks, smoke tests, and business guardrails.
12. **Close:** record final results, evidence, and any lingering side effects.

~~~mermaid
flowchart TD
    A["Workflow interrupted"] --> B["Freeze and acquire new lease"]
    B --> C["Load ledger and checkpoints"]
    C --> D["Reconcile live state for side effects"]
    D --> E{"Outcome determined?"}
    E -->|No| F["Hold Unknown, investigate or wait"]
    F --> D
    E -->|Yes| G["Check invariants"]
    G --> H{"Conflict or risk?"}
    H -->|Yes| I["Halt, request decision/compensation"]
    H -->|No| J["Build resume plan"]
    J --> K["Skip Completed, run remaining steps"]
    K --> L["Read back after every side effect"]
    L --> M["Health and business verification"]
    M --> N["Record Completed and close workflow"]
~~~

Never skip freeze/ownership if workflows can run concurrently. Never flip `Unknown` to `Completed` merely because a resource looks roughly right; reconcile operation identity and release metadata.

## 15. Classifying Each Step Before Resuming

Use this table for each step:

| Step | Ledger State | Live State | Classification | Next Action |
|---|---|---|---|---|
| S1 Artifact validation | Completed | Valid digest/signature | Completed | Skip |
| S2 Schema expand | Completed | Schema version incremented | Completed | Skip |
| S3 Backfill | Unknown | Batch 12 committed | Completed after reconcile | Record checkpoint |
| S4 Create workload | Unknown | Revision 52 ready | Completed after reconcile | Record evidence |
| S5 Smoke test | Not started | Not run | Not started | Run |
| S6 Traffic shift | In progress | Gateway at 90/10 | Completed after reconcile | Record checkpoint |
| S7 SLI verification | Not started | Incomplete observation window | Not started | Run |
| S8 Mark release complete | Not started | Workflow incomplete | Not started | Run after S7 |

This represents simulated state from one drill run. In your work, record the exact live data you observed. If live state differs from the table, do not force results to match the example; update the classification and explain the evidence.

## 16. Verifying Invariants Before Continuing

Invariants are conditions that must always hold for the workflow to continue safely. Examples:

**Artifact Invariants**
- Workload digest matches release record.
- Signature/provenance is valid.
- Config revision matches environment.

**Database Invariants**
- Migration ID was logically applied exactly once.
- Schema is compatible with both running versions and rollback targets.
- Backfill produced zero duplicates or skipped rows.
- Checkpoints match committed data.

**Workload Invariants**
- Deployment selector and image are accurate.
- Replica readiness satisfies requirements.
- No old workers retain permission to execute side effects.
- Resources belong to the exact workflow/release.

**Traffic Invariants**
- Total weights are valid and sum to 100%.
- Backend targets exist and are healthy.
- Traffic targets were not doubly applied.
- Routing revision was not modified by another operator.

**Security Invariants**
- Identity matches principal.
- Network and authorization policies are enforced.
- Credentials revoked due to compromise are not restored.

If critical invariants cannot be verified, hold the workflow `paused`/`unknown`. Never push ahead just to finish the pipeline.

## 17. Idempotency: Making Retries Safe

Idempotency means repeating the same operation with the same identity produces no extra effects beyond the intended outcome. This property is essential for retryable workflows.

Resource creation can use deterministic names or idempotency keys. Configuration updates should assign target values rather than adding deltas. Backfills should use operation markers or safe repeatable assignments.

Example:

~~~text
Unsafe:
  replicas = replicas + 2
  traffic_weight = traffic_weight + 10
  balance = balance + adjustment

Safer:
  set replicas = desired_replica_count
  set traffic_weight = desired_weight_for_release
  apply adjustment only if transaction_id is not already recorded
~~~

Idempotency keys must bind to one logical operation, never generated fresh on each process restart. If each retry generates a new key, the target system treats it as a new operation and creates duplicates.

Define key retention periods, uniqueness scopes, and how to reject matching keys paired with altered payloads. If the payload changed, never silently reuse an old key.

## 18. Reconciliation When Target Systems Lack Idempotency Keys

Some APIs do not support idempotency keys. In those cases, use stable resource identity and query-before-retry.

Deployment example:

- Namespace: `commerce`
- Name: `orders-api`
- Label: `release-id=orders-api-5.2.0`
- Annotation: `workflow-id=wf-orders-052`
- Image digest: `sha256:52ab...`

Before creating or updating, the worker queries the resource and compares metadata. If the matching resource/release already exists, proceed from that state. If a resource shares the name yet bears a different release ID, stop to investigate the conflict.

Do not rely solely on resource names. The resource may have been altered by an operator or another workflow since the prior run.

For cloud APIs, use deterministic resource names, client tokens if supported, operation status endpoints, or audit logs. When no mechanism can determine outcome, escalate instead of blindly retrying.

## 19. Checking the Database Before Rerunning Migrations

Databases require dedicated reconciliation because committed operations do not vanish when a worker crashes.

Verify:

- Schema version or migration history.
- Migration ID and checksum.
- Transaction status if exposed by the database.
- Batch markers and checkpoints.
- Expected vs processed row counts.
- Unique constraints and duplicate keys.
- Lingering locks or open transactions.
- Replication lag and read consistency.
- Application versions actively reading/writing data.

Never infer migration completion from a single row count if data could have pre-existed. Use markers or conditions identifying the exact set of rows owned by the migration.

If migration state is inconsistent, stop the pipeline and build a dedicated repair plan. Never automatically drop columns, run down-migrations, or repeat writes before knowing exact commit boundaries.

## 20. Checking Kubernetes Workloads Before Rerunning Deploy Steps

If the lab uses Kubernetes, these read-only commands help reconcile state:

~~~bash
kubectl get deployment orders-api -n commerce -o yaml
kubectl rollout status deployment/orders-api -n commerce
kubectl get rs -n commerce -l app=orders-api
kubectl get pods -n commerce -l app=orders-api -o wide
kubectl get events -n commerce --sort-by=.lastTimestamp
~~~

Verify:

- Exact image digest or image reference.
- `generation` and `observedGeneration`.
- Desired, updated, ready, and available replicas.
- New ReplicaSet holds the right release metadata.
- Pods are Ready without abnormal restarts.
- Events show whether rollout is progressing or failing.
- Config/Secret references and ServiceAccount match.

These commands are read-only. Never run delete, scale, or apply commands before classifying steps and building a resume plan. In simulated labs, replace them with equivalent target-system query operations.

## 21. Checking Traffic Policies Before Rerunning Traffic Shifts

Traffic policies can be altered by controllers, operators, or other workflows. Before reapplying targets:

- Read current traffic weights.
- Read policy revision/ETag/generation.
- Check for pending operations.
- Identify the release ID tied to each backend.
- Verify total weight and backend health.
- Determine who owns the policy at this moment.

If the gateway supports conditional updates, write only when the revision still matches what was read. If the revision changed, re-read and reconcile. This reduces the risk of clobbering valid edits from another operator or workflow.

Use absolute targets, such as 90/10, rather than relative operations like "increase canary by 10%". On resume, absolute targets make repeated execution far more idempotent.

## 22. Handling Parallel Steps

A workflow may execute multiple steps in parallel, such as checking multiple regions or services. When a worker crashes, some branches may finish while others remain running.

Each child operation needs:

- Parent workflow ID.
- Child step ID.
- Dedicated operation ID.
- Region/service target.
- Independent state and lease.
- Dependencies and completion criteria.
- Independent evidence.

Never mark a parent step `Completed` just because one child finished. Verify all children per the step's criteria.

If one child is `Unknown`, hold the parent at `Partially applied` or `Reconciliation required`. Never re-launch the entire fan-out if some children completed and the operation is non-idempotent.

## 23. Retry Policy After Verification

Retries should occur only when an operation is known to be safely repeatable or confirmed unapplied from the prior attempt.

A policy might categorize:

| Error Type | Example | Action |
|---|---|---|
| Transient pre-side-effect | Brief DNS error before request left | Retry with backoff |
| Definitive rejection | API returns validation error | Do not retry until input is fixed |
| Rate limited | HTTP 429 | Honor `Retry-After` and cap attempts |
| Timeout, unknown outcome | Connection lost after provider received request | Reconcile first |
| Conflict | Resource modified by another actor | Stop, re-read, and resolve ownership |
| Permanent dependency failure | API no longer supports version | Rollforward or fix dependency |
| Partial commit | Subset of batches committed | Verify checkpoint, resume from safe boundary |

Use exponential backoff with jitter for appropriate transient errors. Cap attempts and overall deadlines so retries cannot run forever. Backoff never resolves side-effect ambiguity; reconciliation is the decisive step.

## 24. When Is Compensation Needed Instead of Resume?

If a workflow created side effects that no longer align with release goals, compensation may be required.

Examples:

- New workload revision created yet release is canceled and unused: clean up only after verifying ownership.
- Traffic partially shifted to a faulty version: shifting traffic back to a safe target is a separate recovery action.
- Backfill updated data: keep if schema is additive and data is valid; never blindly delete.
- Messages published: handle at consumers or emit corrective events; delivered messages cannot be unsent.
- Secrets rotated: verify old credentials remain safe before restoring.

Compensation requires its own operation ID, auditing, retry semantics, and verification. Never trigger compensation simply because a new worker sees the ledger did not mark `Completed`.

## 25. Closing the Workflow After Resuming

Once all steps are reconciled and executed, run final verification:

- Artifact digest and config revision match release record.
- Migrations and backfill satisfy invariants.
- Workload version and replica readiness are accurate.
- Traffic matches target.
- SLIs and business metrics stay within guardrails.
- Zero `Unknown` operations remain open.
- Zero old workers retain execution privileges.
- All child tasks are complete or in clear terminal states.
- Zero unexplained discrepancies remain between ledger and target systems.

Then record the workflow `Completed` with:

- Completion timestamp.
- Release ID and deployment ID.
- List of resumed steps.
- Steps skipped post-reconciliation.
- Retried steps and idempotency keys.
- Conflicts or side effects resolved.
- Evidence references.
- Deciding human or automation identity.

If any side effect remains unverifiable, do not mark `Completed`. Transition the workflow to `Reconciliation required` or `Paused` and document the blocker.

## 26. Fault Injection Test Suite

A resume design must be tested at multiple interruption points. Use fault injection in the lab to simulate:

| Interruption Point | Observable State | What to Prove |
|---|---|---|
| Before recording intent | No operation record | Step can start normally |
| After intent, before request | Intent recorded | Can confirm unapplied, then send |
| After request, before response | Unknown | Reconciles without blind resend |
| After external commit, before ledger update | Unknown | Detects completed side effect |
| After checkpoint, before next step | Completed | Skips completed step |
| Between batches | Partially applied | Resumes from uncommitted batch |
| After traffic shift, before checkpoint | Unknown | Reads live weight and sets exact target |
| Lease expires while old worker runs | Concurrent execution risk | Fencing stops old worker from writing |
| Mid multi-region fan-out | Partial completion | Resumes only incomplete children |
| Mid cleanup | Unknown/Partial | Verifies ownership before deletion |

For each test, record:

1. Fault injection point.
2. Ledger before interruption.
3. Live state after interruption.
4. Classification.
5. Resume decision.
6. Operation ID and attempt.
7. Live state after resume.
8. Verified invariants.
9. Duplicate side effects, if any.
10. Final outcome and evidence.

## 27. Observability and Alerting for Interrupted Workflows

Production systems must detect stalled or interrupted workflows before they cause uncontrolled mutations.

Metrics and events should include:

- Workflows `Running` longer than timeout.
- Expired leases whose workers still emit heartbeats.
- Count of steps in `Unknown` state.
- Age of unreconciled operations.
- Count of `Partially applied` workflows.
- Retry counts by step and target.
- Conflicts caused by stale fencing tokens.
- Count of resources out of sync with the ledger.
- Time from restart to resume.
- Resume success rate.
- Detected duplicate side effects or duplicate resources.
- Workflows closed while operations remain pending.

Logs and traces must carry workflow ID, release ID, step ID, operation ID, attempt, worker ID, and fencing generation. Never put secrets or tokens into logs. Dashboards should display ledger and live state side-by-side for responders.

## 28. Runbook When a Worker Is Interrupted Mid-Deployment

New responders or automation can follow this workflow:

1. Identify workflow ID, release ID, and environment.
2. Check worker heartbeats, leases, and fencing generations.
3. Prevent old and new workers from executing simultaneously.
4. Read durable ledger and last checkpoint.
5. List steps with side effects currently `Unknown`/`In progress`.
6. Query target systems by operation ID/resource identity.
7. Reconcile database migrations, workload revisions, traffic, and policies.
8. Record each step's classification alongside evidence.
9. Verify invariants and compatibility.
10. Build resume plan: skip, wait, retry, reconcile, or compensate.
11. Require approval for conflicts or potentially destructive actions.
12. Execute each step with a stable operation identity.
13. Read back after every side effect.
14. Run health checks and business verification.
15. Close the workflow only when zero `Unknown` states remain.

If target systems cannot be queried, hold `paused` and escalate to someone with proper access. Never rerun the entire workflow just "to see what happens".

## 29. Learner Submission

Complete the capstone with a reviewable evidence bundle, not just theoretical answers.

The submission must include:

**A. Workflow Map**
- Diagram of steps and dependencies.
- Highlight which steps produce side effects.
- Identify commit points or checkpoints per operation group.

**B. Operation Ledger**
- One record per step.
- Stable operation IDs/idempotency keys.
- Pre- and post-fault-injection states.
- Worker/lease generations.
- Evidence references.

**C. Reconciliation Report**
- Live state observed in database, cluster, and gateway.
- Classification for each step.
- Explanation of why each step was complete, unapplied, or Unknown.
- Unverifiable facts, if any.

**D. Resume Plan**
- Steps skipped.
- Steps continued via active operations.
- Steps retried and why retrying is safe.
- Steps requiring approval or compensation.
- Invariants required before opening traffic.

**E. Verification Report**
- Artifact/config revisions.
- Migration/checkpoints.
- Workload readiness.
- Traffic weights.
- SLIs and business outcomes.
- Remaining `Unknown` operations.
- Timestamp when workflow closed.

**F. Reflection**
- Which interruption point was hardest to reconcile?
- Which side effects lacked idempotency support?
- What ledger or API improvements are needed?
- If an old worker keeps running, what prevents it from overwriting state?
- When must rollforward be chosen over resume or rollback?

## 30. Evaluation Rubric

| Criterion | Points | Passing Evidence |
|---|---:|---|
| State classification | 15 | Clearly separates Completed, Unknown, Partial, and Not started |
| Operation ledger | 15 | Includes operation ID, attempt, state, lease, and evidence |
| Reconciliation | 20 | Checks live state before retrying; never infers from worker status |
| Idempotency | 15 | Retries use stable identities without duplicating side effects |
| Invariants | 10 | Verifies database, workload, traffic, and security before resuming |
| Concurrency/fencing | 10 | Prevents concurrent writes by old and new workers |
| Verification | 10 | Reads back post-action state and checks business outcomes |
| Reporting | 5 | Clear decisions, limitations, and evidence |
| **Total** | **100** | |

A submission fails if it reruns an `Unknown` step without reconciling, or marks a workflow `Completed` while side effects remain undetermined. Speed of completion never replaces correctness and explainability.

## 31. Common Capstone Mistakes

**Assuming a dead worker means the request never reached the provider.** The request may have been received or committed. Query target state.

**Rerunning the entire pipeline from the start.** Risks duplicate resources, repeated migrations, or wrong traffic shifts. Resume by step and checkpoint.

**Generating a new idempotency key per retry.** Providers treat each new key as a fresh operation. Keys must represent logical operations.

**Using resource names as sole proof.** Resources can belong to another release or workflow. Check operation IDs, labels, digests, and revisions.

**Marking Completed solely on a successful response.** Responses may not confirm controller convergence or actual traffic shift. Read back live state.

**Adding traffic weights on every run.** Repeated resumes push traffic past targets. Set absolute targets and use conditional updates.

**Rerunning incremental backfills.** Updates rows twice. Use transaction markers, unique keys, or idempotent assignments.

**Failing to fence old workers.** Two workers can execute side effects concurrently. Use leases and fencing while noting target-system limitations.

**Cleaning up resources simply because a workflow is incomplete.** Another release may already rely on them. Check ownership and dependencies before deleting.

**Marking a workflow Completed while Unknown states exist.** Unclear states need reconciliation or escalation, never concealment.

## 32. Extension: Resuming When a Release Was Superseded

While a workflow is interrupted, a newer release may be created or an operator may apply a hotfix. Resuming the old workflow now could overwrite newer state.

Before continuing, check:

- Is the current release ID still a valid target?
- Does a newer deployment now own the service?
- Did desired state in Git change revisions?
- Was the traffic policy modified by someone else?
- Did the database schema advance further?
- Did the Incident Commander order a freeze or cancellation of the old workflow?

If the old release was superseded, do not blindly continue the original plan. Mark the workflow `Superseded`, reconcile already-applied side effects, and construct a new workflow from current state.

Never delete the old workflow's ledger. It is evidence of what was already applied and prevents newer workflows from duplicating side effects.

## 33. Extension: Resuming When Some Regions Finished

In multi-region deployments, a worker may be interrupted after Region A completes yet before Region B starts.

Each region needs its own operation record and checkpoint. On resume:

- Read each region's release revision.
- Verify artifacts/configs and health in every region.
- Skip completed regions.
- Reconcile `Unknown` regions.
- Start undeployed regions only after checking dependencies and capacity.
- Check global traffic and data replication before expanding.
- Never rerun fan-out across all regions when only one region is incomplete.

An overall release is marked `Completed` only when all mandatory regions pass criteria or carry approved, documented exceptions.

## 34. Connecting Resume with Rollback and Rollforward

Resume continues the same workflow from verified state. Rollback reverts the service to a prior release. Rollforward applies a new release to fix current state. Reconciliation determines which side effects already occurred. Compensation performs reversing actions for confirmed side effects.

These actions can be combined, yet should never be collapsed into a single generic "rerun" command.

- If a step is unapplied and still valid, retry.
- If a side effect finished, record `Completed` and resume the next step.
- If a side effect is running, monitor that operation.
- If partially applied, identify boundaries and continue under control.
- If state is unclear, hold `Unknown` and reconcile.
- If the release target is no longer valid, stop the old workflow and plan anew.
- If changes caused faults, evaluate rollback or rollforward per data and dependency compatibility.
- If side effects must be undone, run separate audited compensation.

## 35. Capstone Completion Checklist

Before concluding a workflow resumed safely, confirm:

- Workflow ID and release ID are clearly identified.
- Old workers retain zero write permissions or are fenced.
- Current lease/generation is checked prior to side effects.
- Every side-effecting step has an operation ID.
- Ledger persists durably before calling target systems.
- All `Unknown` steps are reconciled.
- Zero blind retries on undetermined outcomes.
- `Completed` steps are skipped upon resume.
- Retries apply only to unapplied or idempotent operations.
- Database migrations and batch checkpoints match actual data.
- Workload revision and artifact digest match the release.
- Traffic weights are read back and hit exact absolute targets.
- Identity, network policies, and configs are compatible.
- Invariants are checked before and after resuming.
- Compensation is managed as a separate operation.
- Health checks and business verification pass.
- Zero unexplained `Unknown` operations remain.
- Evidence and decisions are saved in the report.

## 36. Connecting Simulation to Real Operations

An interrupted workflow has not necessarily failed completely. It may have executed several changes, be waiting on target systems, or have finished side effects without recording checkpoints. The key is never confusing worker status with system state.

Reliable designs persist intents and outcomes durably, assign stable operation IDs, enforce leases/fencing, reconcile actual state, and verify invariants before resuming. Completed steps are skipped; unapplied operations are retried; `Unknown` operations are reconciled; side effects requiring reversal are handled via dedicated compensation.

When responders can show what happened at every step, where evidence resides, and why resuming is safe, pipelines gain crash recoverability without compounding risk. That is the capstone's passing standard: not merely getting the workflow running again, but proving post-resume production state is accurate and verifiable.
