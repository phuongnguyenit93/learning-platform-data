# Persisting Progress and Distinguishing Completed Steps from Incomplete Steps

A deployment process can consist of many steps: validating inputs, fetching artifacts, verifying configuration, requesting approval, updating workloads, waiting for readiness, and verifying via the live access path. If the pipeline is interrupted mid-way, operators need to know exactly which steps completed, which are running, which failed, and which have not run yet. If they only see a generic status such as “pipeline failed,” they might re-run the entire workflow and accidentally repeat actions that already succeeded.

Reliable execution automation must persist progress durably. Each run must have its own identifier; each step must have appropriate status, timestamps, attempts, outputs, and evidence. When resuming after an error, the system must rely on persisted state and verify external impacts before deciding to re-run.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this is the foundation for designing pipelines that can pause, resume, retry, and be investigated without confusing “started,” “request submitted,” and “completed.” Persisting progress properly reduces duplicate operations, maintains audit trails, and supports controlled recovery.

## 1. A Run Has Many Distinct States

Do not represent total progress with a single boolean such as `success` or `failed`. A deployment workflow may be waiting for approval, retrying, blocked due to insufficient resources, or have completed several steps without completing the entire release.

Concepts to distinguish:

- **Workflow run:** a specific execution instance of the process, with its own run ID.
- **Step:** a unit of work with defined inputs, actions, outputs, and completion criteria.
- **Attempt:** a single try at executing a step. A step may have multiple attempts.
- **Checkpoint:** durable state persisted at a safe boundary so execution can resume.
- **Output/artifact:** results produced by a step, such as digest, release manifest, test report, or deployment revision.
- **Evidence:** information proving a step met its completion criteria, such as an approval ID, rollout status, or smoke test results.

A workflow run is considered complete only when all mandatory steps have reached an appropriate terminal state and the completion criteria of the entire workflow are confirmed. A step having executed does not mean that step succeeded.

## 2. State Model for Workflows and Steps

A clear state model helps operators and automated systems understand the next step. State names may differ across tools, but their semantics must remain consistent.

| State | Meaning | Considered Successfully Completed? |
| --- | --- | --- |
| Pending | Scheduled, not yet started | No |
| Ready | Eligible to run, waiting for a worker | No |
| Running | Execution has started | No |
| Waiting approval | Waiting for a decision from an authorized person | No |
| Retry waiting | Waiting for the next retry window | No |
| Succeeded | Action completed and result verified/saved | Yes |
| Failed | Step failed with a known outcome | No |
| Blocked | Cannot proceed due to unmet conditions or dependencies | No |
| Skipped | Bypassed per defined rule with a recorded reason | Not automatically |
| Cancelled | Stopped by request or policy | No |
| Outcome unknown | Unclear whether an external action succeeded or not | No |
| Compensating | Executing a compensating action to handle prior impact | No |
| Compensated | Compensating action completed and verified | Not equivalent to workflow success |

The critical point is to mark `Succeeded` only when evidence proves completion criteria were met. A command returning exit code 0 may serve as evidence for the command execution step, but if that step aims to deploy to production, additional verification is required to confirm the actual workload updated to the right release.

### Overall Workflow States

A workflow run may have states such as:

- **Running:** at least one step is actively executing and not paused.
- **Waiting:** waiting for approval, schedule, lock, or dependency.
- **Succeeded:** all mandatory steps completed successfully or were validly skipped.
- **Failed:** workflow cannot continue per policy and has an identified error.
- **Cancelled:** stopped by request or policy.
- **Partially completed:** some effects occurred, but the overall goal was not reached.
- **Needs reconciliation:** a step has `outcome unknown` requiring external state reconciliation before resuming.

Do not lump `Partially completed` or `Needs reconciliation` into `Failed` and immediately restart from scratch. These states signal that progress must be inspected and handled before continuing.

## 3. Separating “Started” from “Completed”

A step typically has multiple milestones:

1. Scheduled.
2. Claimed by a worker.
3. Execution started.
4. External request sent or external effect initiated.
5. Response received.
6. Outcome verified.
7. Completion state persisted durably.

These milestones are not equivalent. For example, a pipeline sends a Deployment update command and loses connection before receiving a response. One cannot conclude the command failed merely due to a client timeout; Kubernetes may have accepted and executed the request. The step must be marked `outcome unknown`, then reconciled by reading the Deployment status.

Similarly, starting a smoke test does not mean the test passed. Creating an approval request does not mean it was approved. Downloading an artifact does not mean its digest was verified. Each step must clearly define its transition condition to `Succeeded`.

### Completion Rules

A step should transition to `Succeeded` only when:

- The action finished executing per the step contract.
- Outputs were collected.
- Success conditions were verified.
- Required outputs/evidence were persisted durably.
- The `Succeeded` state was written to the execution store.

If the external system changed state before the result could be saved to the execution store, reconcile before retrying. Otherwise, the workflow could repeat an action that already happened.

## 4. Persisting Progress Durably with Checkpoints

A checkpoint is a durable record of workflow state at a point from which execution can safely resume. Checkpoints should contain enough information to know:

- Run ID and workflow definition/version.
- Current step and status of dependent steps.
- Finalized inputs for the run.
- Outputs and artifact references.
- Attempt count, start/end timestamps, and worker identity.
- Received approvals or decisions.
- Evidence and verification status.
- Information needed to resume or reconcile.

Do not store only a step sequence number such as “at step 6.” If the workflow definition changes, step numbers may point to different work. Use stable step IDs and save the workflow version so checkpoints are interpreted against the definition active at runtime.

### Checkpoints at Safe Boundaries

Write checkpoints after a step completes and before dependent steps start. For long-running steps, sub-checkpoints can be saved per completed unit of work.

For example, a batch data backfill can save:

- Processed batch ID or key range.
- Number of records read/written.
- Next watermark or cursor.
- Checksum or reconciliation result.
- Batch timestamp and status.

When resuming, the worker processes only the incomplete portion after verifying the checkpoint and target data. Checkpoints do not replace idempotency; they identify where to resume, while idempotency ensures retries do not create unintended duplicate effects.

## 5. Example Execution Record Structure

An execution store can persist runs and steps separately. Condensed example:

~~~yaml
run:
  id: deploy-orders-prod-9032
  workflow: production-deployment
  workflowVersion: "7"
  status: partially_completed
  createdAt: "2026-12-02T09:00:00Z"
  updatedAt: "2026-12-02T09:18:00Z"
  input:
    releaseId: orders-api-prod-2026-12-02-021
    artifactDigest: sha256:4d3f...full-digest
    configRevision: 8f31a2c...commit
    target: prod-cluster-a/orders
  steps:
    - id: validate-release
      status: succeeded
      attempts: 1
      outputRef: evidence/validate-release.json
    - id: deploy-workload
      status: succeeded
      attempts: 1
      outputRef: evidence/deployment-revision.json
    - id: verify-public-route
      status: running
      attempts: 1
      startedAt: "2026-12-02T09:17:00Z"
    - id: expand-traffic
      status: pending
      attempts: 0
~~~

This example illustrates structure only. Digests, commits, and timestamps must come from real systems. Never store secret values in execution records; store only permitted secret references or version IDs.

For systems with high audit requirements, store state transitions as append-only events or keep change history. A current snapshot enables fast reads, while event history reconstructs why the workflow reached that state.

## 6. Storing Events and Snapshots

There are two common ways to persist progress:

**Snapshot state:** saves the latest state of the run and each step. Easy to query and resume, though overwriting without keeping history makes investigation harder.

**Event history:** stores events such as `StepStarted`, `AttemptFailed`, `ApprovalGranted`, `StepSucceeded`, and `RunPaused`. Current state is computed from the event sequence. This preserves detailed history, though ordering, deduplication, and storage growth must be managed.

Many systems combine both: event history as the audit trail, and snapshots as the current state for fast reads. Ensure snapshots and events are persisted consistently or include mechanisms to detect and repair divergence.

### Atomic State Persistence

When transitioning a step to `Succeeded`, the output reference and status should be written in the same transaction if backed by a single supporting database. If outputs are saved in object storage and state in a separate database, design write ordering and reconciliation:

1. Write outputs to durable storage.
2. Verify outputs are readable and checksums match.
3. Write the reference together with step status in the execution store.
4. If step 3 fails, treat the output as uncommitted data and reconcile before retrying.

Never mark `Succeeded` before critical outputs are saved. If state says succeeded yet evidence does not exist, a resume may skip a step that is actually incomplete.

## 7. Retries and Idempotency

Retrying means executing a step again after a transient error. However, safe retrying depends on the nature of the action.

**Idempotent** means executing the same operation multiple times yields a result equivalent to executing it once, within the operation's defined bounds. For example:

- Setting a Deployment's desired replicas to 5 can be designed to be idempotent.
- Creating a resource with a fixed name and handling the already-exists case can be idempotent.
- Writing a record with a unique idempotency key prevents duplicate creation.
- Sending emails or creating new payments is usually not automatically idempotent without deduplication mechanisms.

Before configuring retries, determine:

- Does the step create side effects?
- Is there an idempotency key or operation ID?
- Can operation state be queried before retrying?
- Is the error transient or permanent?
- What are the maximum attempts and wait intervals?
- When retries are exhausted, does the workflow transition to `Failed`, `Blocked`, or `Needs reconciliation`?

### Backoff and Retry Limits

For transient errors such as rate limits or service unavailability, use exponential backoff and jitter. Backoff gradually increases wait times between attempts; jitter adds randomness so multiple workers do not retry simultaneously.

Never retry indefinitely. Limit attempts, total duration, retryable error types, and retry budgets per dependency. Configuration errors, permission denials, or invalid inputs usually require fixing the root cause rather than repeated retries.

## 8. Handling Unknown Outcomes After Timeouts

A tricky scenario arises when a worker sends a command to an external system, the system executes it, but the response is lost. The worker sees only a timeout.

Do not automatically mark `Failed` and re-run. The appropriate status is `Outcome unknown` or `Needs reconciliation`.

Example:

1. Pipeline sends a request to update a Deployment's image digest.
2. API server receives the request and updates the Pod template.
3. Connection between pipeline and API server drops before the response reaches the worker.
4. Worker times out.
5. Workflow saves the attempt as `outcome unknown`.
6. Reconciliation reads the Deployment, checks the template digest and rollout status.
7. If target state is already reached, the step can be confirmed `Succeeded`.
8. If no effect occurred, the worker can retry per idempotency policy.
9. If state is inconsistent, transition to `Blocked` for operator review.

This avoids assuming “no response received” means “the system did not execute it.”

## 9. Resuming from Checkpoints Instead of Restarting from Scratch

When a workflow is interrupted, resuming should:

1. Load the run ID and workflow version.
2. Read the snapshot and event history.
3. Verify inputs, artifact digest, and target remain valid.
4. Classify each step: `succeeded`, `failed`, `running`, `pending`, `skipped`, or `outcome unknown`.
5. Reconcile steps with side effects or interrupted attempts.
6. Verify outputs/evidence of succeeded steps still exist.
7. Check that approvals remain valid and unexpired.
8. Compute eligible next steps based on the dependency graph.
9. Restart only incomplete steps or steps eligible for retry.
10. Record a resume event and continue monitoring until the workflow reaches a terminal state.

Do not re-run `Succeeded` steps simply because the overall workflow failed. If a succeeded step must be re-run because inputs changed, create a new execution or record an explicit intentional re-execution rather than altering history to pretend the step never completed.

## 10. Step Dependencies and Skip Conditions

Workflows typically have a dependency graph. For example:

- Validate release must finish before deploy.
- Deploy must finish before checking rollout.
- Smoke tests must pass before expanding traffic.
- Production approval must exist before modifying production.

A step should become `Ready` only when all mandatory prerequisites reach an allowed state. If a prerequisite is `Failed` or `Blocked`, dependent steps must remain `Blocked` or `Pending` per the model, along with a reason.

### Skipped Does Not Mean Succeeded

A step may be skipped when a condition does not apply, such as skipping migrations when a release makes no schema changes. Record:

- The rule or condition that triggered the skip.
- Input values used to evaluate the rule.
- Person or system making the decision.
- Timestamp and workflow version.

Do not mark a step `Succeeded` just to make a workflow green when the step did not run. Reports must clearly distinguish `Succeeded`, `Skipped`, and `Not applicable`.

If a skipped step is a mandatory prerequisite for a downstream step, the workflow definition must specify explicitly whether `skipped` satisfies the dependency condition.

## 11. Approval Is a Waiting State, Not a Completed Step

Production approval steps often span longer than a single runner session. When submitting an approval request, the workflow must persist `Waiting approval` along with:

- Approval request ID.
- Authorized approver person or group.
- Change scope and release ID.
- Content requiring review.
- Submission timestamp and validity expiration.
- Decision, decision maker, and rationale.

Only upon receiving a valid decision and verifying the exact approval request does the step transition to `Succeeded` or `Rejected`/`Failed`. Sending a notification or creating a ticket does not mean approval was granted.

If an approval expires, release inputs change, or the artifact digest changes after approval, re-evaluate and require a new approval if needed. Never reuse an old approval for different deployment content.

## 12. Persisting Outputs, Logs, and Evidence

Logs tell you what happened during a run; outputs are step results; evidence proves completion criteria were met. These three data types serve distinct roles.

| Data Type | Example | Storage Approach |
| --- | --- | --- |
| Log | Command output, errors, runtime | Log store with retention and access controls |
| Output | Digest, release manifest, deployment revision | Artifact/object store or execution store |
| Evidence | Approval ID, test report, rollout verification | Versioned and checksummed reference |
| State | Step status, attempt count, timestamps | Durable workflow database |
| Audit event | Actor, action, before/after, reason | Tamper-controlled audit store |

Store references to large outputs instead of embedding entire files inside state records. References must remain stable enough to retrieve during resume or audits.

Never store tokens, passwords, private keys, or secret contents in logs, outputs, or checkpoints. If a step needs secrets, store only secret references/version IDs and the identity used per policy.

## 13. Locks, Leases, and Preventing Two Workers from Running the Same Step

If a workflow engine has multiple workers, two workers may claim the same step due to retries, network partitions, or lease expirations. Coordination mechanisms are needed to avoid executing unsafe side effects concurrently.

Common techniques:

- **Lease:** time-limited permission to process a step; the worker must renew while continuing.
- **Lock:** prevents other workers from acting on the same resource for a period.
- **Fencing token:** monotonically increasing number enabling target systems to reject operations from workers with stale leases.
- **Compare-and-swap/version check:** updates state only if the current version still matches.
- **Idempotency key:** enables target systems to recognize duplicate calls for the same operation.

A lock alone is insufficient if an old worker can keep running after its lease expires. Fencing tokens or version checks on the target system prevent stale workers from overwriting newer results.

## 14. Workflow Cancellation and Compensating Actions

Cancelling a workflow does not make already-occurred effects vanish automatically. If a pipeline already created resources, shifted traffic, or ran migrations, decide on the follow-up action.

Some steps may have compensations:

- Creating a canary route can be compensated by setting weight back to 0.
- Scaling up replicas can be compensated by restoring desired replicas.
- Creating temporary resources can be compensated by deleting those resources.
- Data writes may require business compensation or roll-forward rather than arbitrary reverse deletion.

Compensation is a new action with its own state and evidence. Do not rewrite original step history to “never ran.” Keep both the original events and the compensating actions for auditability.

A workflow may sit in `Compensating` while executing compensating actions, then transition to `Compensated` once verified. If compensation fails, clearly report remaining impacts and require reconciliation or intervention.

## 15. Example: Resumable Orders API Deployment Pipeline

A production workflow contains the following steps:

| Step ID | Work | Succeeded Condition |
| --- | --- | --- |
| validate-release | Validate release manifest | Artifact/config/target valid, policy passes |
| verify-artifact | Verify image | Digest and signature/provenance pass |
| request-approval | Request approval | Valid approval ID matching release |
| deploy-workload | Update Deployment | Pod template contains desired digest |
| wait-available | Wait for rollout | New replicas reach available count |
| verify-public-route | Check live domain | Smoke tests pass and release ID matches |
| expand-traffic | Expand canary | Traffic policy updated and read back |
| record-release | Record release record | Metadata and evidence persisted durably |

Suppose the workflow finished the first four steps and was waiting on `wait-available` when the worker restarted. The execution store records:

~~~yaml
runId: deploy-orders-prod-9032
status: running
steps:
  validate-release: succeeded
  verify-artifact: succeeded
  request-approval: succeeded
  deploy-workload: succeeded
  wait-available:
    status: running
    attempt: 1
  verify-public-route: pending
  expand-traffic: pending
  record-release: pending
~~~

On resume, the workflow does not re-run build, verify artifact, or deploy simply because the old worker stopped. It reads the Deployment, inspects the digest and rollout status. If new Pods are already available, `wait-available` is confirmed `Succeeded` and the workflow proceeds to `verify-public-route`. If the rollout is still progressing, the workflow keeps waiting within its deadline. If the rollout failed, the workflow transitions to defined failure handling.

If the worker lost connection immediately after sending the deploy command, `deploy-workload` state must be reconciled before retrying. One cannot infer from a timeout that the Deployment was not updated.

## 16. Common Pitfalls

**Storing only overall workflow status:** impossible to tell which steps finished and prone to repeating effects. Persist state separately for every step and attempt.

**Marking `Succeeded` as soon as a command starts:** status does not reflect outcomes. Complete only after checking criteria and storing evidence.

**Retrying every error:** configuration or permission errors do not disappear on retry; side effects can be duplicated. Classify errors and design for idempotency.

**Treating timeouts as definitive failures:** external systems may have executed the request. Use `Outcome unknown` and reconciliation.

**Restarting from scratch on resume:** can repeat deploys, migrations, notifications, or resource creation. Resume from checkpoints after verifying prior steps.

**Omitting workflow version:** old checkpoints may be misinterpreted under new logic. Bind definition versions to each run.

**Treating `Skipped` as `Succeeded`:** hides the fact that a step never executed. Record skip reasons and rules separately.

**Storing secrets in checkpoints or logs:** creates extra credential copies. Store references/version IDs only and redact outputs.

**Lacking locks or fencing:** two workers may process the same step and overwrite results. Use appropriate leases, version checks, and idempotency.

**Cancelling workflows without handling side effects:** run status says `Cancelled` while resources or traffic remain altered. Require audited compensation/reconciliation.

## 17. Execution Progress Persistence Checklist

- [ ] Every workflow run has a unique ID and fixed workflow version.
- [ ] Every step has a stable ID, dependencies, and clear completion criteria.
- [ ] `Pending`, `Running`, `Waiting approval`, `Succeeded`, `Failed`, `Skipped`, and `Outcome unknown` are distinguished.
- [ ] Attempt counts, timestamps, and worker identities are recorded.
- [ ] Checkpoints are written at safe boundaries and are readable.
- [ ] Outputs/evidence are persisted durably before marking a step `Succeeded`.
- [ ] Retry policies classify transient/permanent errors and enforce limits.
- [ ] Side-effecting steps are idempotent or have reconciliation.
- [ ] Timeouts after external calls are not treated as failures by default.
- [ ] Resume executes only incomplete steps after verifying external state.
- [ ] Approvals are persisted as a waiting state and bound to exact release inputs.
- [ ] `Skipped` has its own rule and reason; it is not merged into `Succeeded`.
- [ ] Locks/leases/fencing prevent concurrent workers from making unsafe mutations.
- [ ] Compensations have dedicated steps, states, and evidence.
- [ ] Logs, checkpoints, and audits contain no secret values.
- [ ] Alerts exist for stuck runs, `outcome unknown`, and inconsistent checkpoints.

## Conclusion

Reliable progress persistence requires clearly distinguishing steps that have not started, are running, failed, were skipped, and completed with evidence. Durable checkpoints, stable step IDs, workflow versions, attempt histories, and output references enable workflows to resume after failures. For external actions, idempotency and reconciliation handle ambiguous timeouts; for already-applied changes, audited compensation is needed rather than erasing history. When these principles are applied, pipelines can resume from actual state and avoid repeating completed impacts.
