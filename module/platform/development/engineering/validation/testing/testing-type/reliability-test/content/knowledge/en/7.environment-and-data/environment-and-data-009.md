# Cleaning Up Environments Upon Test Completion, Failure, or Cancellation

## Lesson Objectives

Reliability testing can leave behind many temporary states: in-flight requests, queued messages, test data, active fault injections, adjusted replicas, held quotas, and dedicated infrastructure resources. Whether a test finishes normally, fails, or is canceled, teams must return the environment to a defined state, resolve unfinished data, and release resources within the exact scope.

Cleanup is part of the testing lifecycle. Skipping it can corrupt subsequent runs via stale backlogs, leftover fault configs, duplicate data, occupied quotas, or unreleased ephemeral resources. Cleaning up too early can destroy evidence needed to investigate failures or verify recovery.

After this lesson, you will be able to:

- Distinguish cleanup from service recovery and data restoration.
- Inventory resources, data, and configs created or modified during a run.
- Design cleanup sequences for completed, failed, and aborted runs.
- Write safely re-runnable cleanup procedures with ownership and scope checks.
- Handle in-flight requests, queues, failed messages, partial data, and ephemeral resources.
- Verify the environment has returned to expected state and store cleanup evidence.

## 1. Where Does Cleanup Sit in the Reliability Test Lifecycle?

A test run typically follows stages: prepare environment, verify readiness, drive workload, inject faults, observe impact, remove faults, verify recovery, and finally clean up test resources. Cleanup begins only after the team determines which evidence must be preserved and which states must be recovered.

### 1.1. Distinguishing Recovery and Cleanup

- **Recovery:** restoring functionality and data to healthy operation after an incident—for example, failing over to a standby replica, syncing data, and confirming end-to-end transactions.
- **Cleanup:** removing or releasing resources created solely for the test and reverting temporary changes—for example, deleting test namespaces, releasing quotas, stopping load generators, and deleting data tagged with Run ID.
- **Evidence preservation:** retaining logs, metrics, traces, snapshots, fault events, and reconciliation results needed for analysis or auditing.

These three tasks are related but not interchangeable. A service may have recovered while the environment still holds test topics, fault policies, or test data. Conversely, deleting temporary resources does not prove business data was properly recovered.

### 1.2. Why Cleanup Is Needed for Every Terminal State

| Run State | Risk Without Cleanup | Post-Cleanup Goal |
|---|---|---|
| Completed (`COMPLETED`) | Data, queues, or temporary resources skew subsequent runs | Save full evidence, release resources, and return environment to baseline |
| Failed (`FAILED`) | Faults may stay active; workers or generators may keep running | Halt ongoing impact, preserve evidence, recover, and resolve partial states |
| Aborted (`ABORTED`) | Some operations ran without finishing; cleanup itself may be interrupted mid-way | Stop safely, identify committed work, resume cleanup from checkpoint |
| Invalid (`INVALID`) | Actual config or conditions were wrong while provisioned resources remain | Document rationale, keep data for investigation, and clean exact scope |

Do not run cleanup only when tests pass. Every terminal state needs its own handling path and verification criteria.

## 2. Inventorying What Needs Cleanup

Before running a test, build an inventory of resources expected to be created or modified. Each item needs an owner, scope, identification method, reversion method, and retention policy.

### 2.1. Common Resource Categories

| Category | Examples | Potential Cleanup Actions |
|---|---|---|
| Workload | Load generators, schedulers, test workers | Stop traffic generation, cancel schedules, confirm processes terminated |
| Fault injection | Network rules, latency proxies, packet loss, process kills, CPU/memory limits | Remove faults, restore original configs, confirm zero residual impact |
| Compute | Namespaces, pods, containers, VMs, ephemeral nodes | Reclaim run-created resources and verify no active workloads remain |
| Data stores | Test databases/schemas/tables, buckets, snapshots, temp files | Reconcile, save needed evidence, then delete clearly scoped data |
| Messaging | Topics, queues, consumer groups, subscriptions, dead-letter queues | Handle remaining messages per policy; delete only run-owned resources |
| Configuration | Feature flags, timeout overrides, autoscaling overrides, routing rules | Revert to original values and record verification outcomes |
| Capacity/quotas | Reservations, leases, connections, rate limits, or temp quotas | Release reservations and verify capacity returned |
| Identity/access | Test accounts, tokens, temporary credentials, role bindings | Revoke credentials and permissions granted solely for the run |
| Observability | Temporary dashboards, alert rules, log filters, trace sampling overrides | Restore shared configs; retain required snapshots and artifacts |
| Coordination | Locks, test markers, maintenance flags, run leases | Release matching exact owner and confirm no lingering lock state |

### 2.2. Tagging and Identifying Resources

Resources should carry metadata linking them to the exact experiment and run. Useful fields include:

- `experiment_id`: overall experiment identifier.
- `scenario_id`: scenario identifier.
- `run_id`: identifier of the run that created the resource.
- `owner`: responsible team or service.
- `created_at`: creation timestamp.
- `expires_at`: expected expiration timestamp if applicable.
- `purpose`: intended usage.

Tagging example:

```yaml
metadata:
  experiment_id: REL-EXP-2026-014
  scenario_id: ORDER-FAILOVER-02
  run_id: RUN-20261210-00127
  owner: reliability-test-team
  purpose: isolated-reliability-test
```

Names and values above are illustrative. Real conventions must align with the resource management system. Never rely solely on name prefixes if resources can be shared or names can collide.

### 2.3. Classifying Before Deletion

Group resources into three categories:

1. **Temporary and run-owned:** generally safe to delete after evidence is saved and verified.
2. **Shared or pre-existing:** revert only run-made changes; never delete original resources.
3. **Evidence to retain:** logs, traces, snapshots, reports, reconciliation data, or artifacts per retention policy.

Never add shared resources to a deletion list simply because they appear in the test diagram. For pre-existing configurations, save initial values and revert only modified settings.

## 3. Preparing Cleanup During Planning

Safe cleanup must be designed before execution, not improvised at the end when deciding how to delete data or release resources.

### 3.1. Writing a Cleanup Plan

The plan should define:

- Which resources will be created, modified, retained, or deleted.
- How ownership and scope are identified by Run ID.
- Ordering for stopping workloads, removing faults, resolving in-flight actions, and deleting resources.
- Evidence that must be saved before deletion or reset.
- Conditions permitting cleanup to begin.
- Conditions halting cleanup if resources outside the run are detected.
- How to retry when a cleanup step fails.
- Responsible owner and escalation when automated cleanup cannot finish.

### 3.2. Capturing Initial State

For shared resources or configs to be modified, save a pre-test snapshot:

- Initial config values and version/hash if available.
- Replica counts, routing, autoscaling, and quotas.
- Relevant network rules or fault policies.
- Initial queue, consumer, and backlog states.
- Reference data snapshots/checksums.
- Dashboards, alerts, and telemetry configs that may be overridden.

Without knowing initial state, proving accurate reversion is difficult. Never invent "default" values to replace original configurations.

### 3.3. Defining Retention Periods and Policies

Test resources may be retained temporarily for investigation or deleted right after inspection. The plan should separate:

- Evidence retention period required by the team.
- Retention period for snapshots or reconciliation data.
- Deletion timing for ephemeral infrastructure resources.
- Revocation timing for test accounts, tokens, and permissions.

Never delete logs, traces, or snapshots before reports and reconciliation outcomes are stored per policy. At the same time, never keep sensitive data longer than necessary.

## 4. Safe Cleanup Sequence

Ordering may vary by architecture, but must ensure evidence and recovery-critical data are never deleted prematurely. A general flow follows these steps.

### 4.1. Step 1 — Block New Work and Stop Workloads

- Stop load generators, schedulers, and load-producing jobs.
- Prevent runners from starting additional requests or fault events.
- Record stop timestamp and counts of requests sent, completed, failed, or timed out.
- Confirm no run-owned generators/workers continue producing traffic.

If a generator fails to stop, terminate its process or revoke run-specific credentials per defined operational procedure. Never delete infrastructure before confirming load sources have stopped.

### 4.2. Step 2 — Remove Faults and Revert Temporary Changes

Remove network impairments, process pauses, CPU/memory limits, fault proxies, or run-created rules. Revert timeouts, retries, routing, feature flags, and autoscaling overrides per initial snapshots.

Record both the removal request timestamp and the verification timestamp confirming faults ceased taking effect. A command returning success is insufficient if rules persist on other nodes or network paths.

If faults rendered the environment unsafe, prioritize system recovery per runbooks. Isolating and retaining certain resources for investigation may be necessary; document owner and retention limit explicitly.

### 4.3. Step 3 — Resolve In-Flight Requests and Tasks

After halting new load and removing faults, inspect running requests, transactions, workers, and background tasks. Identify:

- Committed operations with deterministic outcomes.
- Uncommitted operations that can be safely canceled.
- Operations where caller timed out but server may have committed.
- Messages received but not yet acked.
- Jobs started without recorded completion state.

Do not blindly retry operations with ambiguous outcomes. Use operation IDs, idempotency keys, or status queries to determine outcomes before resending. Log remaining stalled tasks and handle per business policy.

### 4.4. Step 4 — Preserve Evidence and Reconcile

Before deleting test data or queues, save required artifacts:

- Logs, metrics, traces, and fault event timeline.
- Run manifest, effective configurations, and deviations from plan.
- Pre/post snapshots/checkpoints or checksums if required.
- Lists of relevant operation IDs, transaction IDs, and message IDs.
- Reconciliation counts, missing/duplicate records, and downstream states.
- Measured RTO/RPO with marker timestamps.

Then reconcile data to verify every operation reached a final outcome or is explicitly recorded as unknown. Delete test data only once sufficient evidence is preserved and data is no longer needed for recovery or investigation.

### 4.5. Step 5 — Handle Queues, Messages, and Backlogs

Do not purge entire queues by default. Determine whether queues/topics are run-dedicated or shared.

- For run-dedicated queues, record message counts and states before handling; replay, dead-letter, or delete per cleanup plan.
- For shared queues, process only messages tagged with Run ID or sufficiently precise identifiers; never delete other workloads' messages.
- Inspect consumer groups, offsets, retries, and dead-letters after fault removal.
- Confirm backlogs drained or record retention decisions with explicit owner and expiry.

If messages caused business side effects, reconcile downstream data before deleting messages. Purging messages cannot fix corrupted persisted data.

### 4.6. Step 6 — Delete Run-Owned Data and Resources

Delete only resources proven to belong to the run. Prefer an allowlist of IDs recorded in the manifest or `run_id` labels; verify environment and resource type before each action.

Deletion order should respect dependencies. For instance, stop consumers before deleting dedicated queues; delete workloads before deleting containing networks or namespaces; revoke credentials after processes using them have stopped.

Avoid broad wildcard deletions or fuzzy name matching without proven scope. For data, prefer deleting by test ID sets or dedicated partitions, checking counts before and after.

### 4.7. Step 7 — Release Quotas and Coordination State

Release dedicated reservations, leases, locks, quotas, worker slots, temporary routes, and test accounts. Confirm these states returned and no processes still hold resources.

If leases have TTLs, do not merely wait for expiration when active release is possible. Record lease IDs and release outcomes to prevent resources from staying locked until unintended expiry.

### 4.8. Step 8 — Verify Environment Post-Cleanup

Run final checks:

- No unplanned fault rules or overrides remain.
- No generators or workloads belonging to the run remain.
- Temporary resources are deleted or have documented retention rationale.
- Shared configurations match initial snapshots.
- Queues, consumers, replicas, and backlogs are in expected states.
- Baseline data was not altered out of scope.
- SLIs and smoke test transactions return to baseline.
- Required artifacts are saved and retrievable.

Mark cleanup complete only once mandatory conditions are verified or exceptions are logged with owners and remediation plans.

## 5. Handling Each Terminal State

### 5.1. When a Test Completes Normally

A `COMPLETED` run means execution and evaluation steps reached their defined terminal state. Cleanup follows the standard sequence:

1. Stop workloads on schedule and record final metrics.
2. Confirm faults were removed.
3. Wait within deadline for remaining requests/tasks to complete.
4. Save logs, metrics, traces, reports, and artifact manifest.
5. Reconcile data, queues, and downstream states.
6. Delete run-owned data/resources per policy.
7. Revert configurations and release quotas/leases.
8. Run smoke tests and confirm environment returned to baseline.

Do not delete datasets or namespaces immediately just because workloads stopped. Confirm evidence and reconciliation are finished first.

### 5.2. When a Test Fails

A `FAILED` run may fail due to system, runner, telemetry, or test conditions. Prior to cleanup, document the failure category and system state.

1. Stop new load generation to limit impact.
2. Remove active faults or transition the environment to a safe state per runbook.
3. Preserve logs, traces, metrics, configs, and fault timeline before deleting resources.
4. Identify requests and transactions with ambiguous outcomes.
5. Reconcile data, resolve unfinished messages, and recover dependencies.
6. Clean temporary resources only once no longer needed for investigation or recovery.
7. Record uncleaned resources, reasons, owners, and next steps.

If cleanup cannot complete because the environment remains unstable, transition the run to a `cleanup pending` or equivalent state per convention; never mark `CLEANED` merely because stop commands were sent.

### 5.3. When a Test Is Aborted

An `ABORTED` run typically terminates mid-stage. Fault events may still be active, some data committed, and some requests ambiguous.

- Stop generators and schedulers first to halt new work.
- Remove faults or execute predefined safety actions.
- Record the exact aborted stage, abort trigger, and completed steps.
- Reconcile generated operation IDs; never assume unfinished operations did not commit.
- Resume cleanup from saved checkpoints rather than blindly re-running steps with side effects.
- Retain evidence explaining the abort reason and final state.

If aborted for safety, protecting the system takes precedence. Remaining resources must be documented and assigned to owners; never increase risk just to force resource deletion.

## 6. Designing Safely Re-Runnable Cleanup

Cleanup frequently hits partial failures: delete APIs time out after deleting resources, runners crash mid-list, or credentials expire. Therefore, procedures must be idempotent and checkpointed.

### 6.1. Idempotency

An idempotent cleanup operation can be rerun without creating additional erroneous side effects. For example, "ensure the namespace for Run ID no longer exists" is safer than an unchecked delete command.

Handling pattern:

1. Read resource state by exact ID.
2. Verify owner/run ID and environment.
3. If already absent, log `ALREADY_ABSENT` and continue.
4. If present and ownership matches, execute delete or revert.
5. Re-read state to confirm.
6. If outcome is ambiguous, re-query before retrying the action.

Do not treat every `not found` error as success without verifying the exact resource ID and environment. Never auto-retry non-idempotent actions when the prior outcome is unknown.

### 6.2. Checkpoints and Cleanup Journal

Persist step-by-step state so execution can resume if a runner stops:

| Field | Contents |
|---|---|
| Run ID | Test run requiring cleanup |
| Cleanup ID | Unique identifier of cleanup execution |
| Resource ID | Exact target resource |
| Owner check | Result of ownership verification |
| Action | Delete, revert, release, or retain |
| Status | Pending, in progress, completed, skipped, or failed |
| Attempt | Execution attempt count |
| Timestamp | Start/end and verification times |
| Evidence | Artifact or output proving outcome |
| Error/owner | Failure reason and next owner |

Store the journal independently of resources being deleted. Keeping the journal inside a namespace scheduled for deletion risks losing cleanup state altogether.

### 6.3. Handling Partial Failures

Do not rerun the entire cleanup if only one resource failed. Read the journal, inspect current state, and resume from pending/failed entries. Before retrying, check whether the prior operation actually succeeded despite the client missing the response.

If a step depends on a prior step, do not advance while the prior state is unknown. For example, never revoke consumer credentials before confirming consumers stopped if doing so would prevent finishing or inspecting messages.

## 7. Safely Cleaning Business Data and State

Data carries the highest stakes if cleanup scope errs. Deleted infrastructure can be rebuilt; deleted shared data or messages may be irreversible.

### 7.1. Data Tagged with Run ID

Design test data for exact identification:

- Use dedicated tenants or namespaces where appropriate.
- Tag records/messages with `run_id` or test markers if schemas permit.
- Use dedicated operation IDs and idempotency keys for test transactions.
- Separate tables, schemas, buckets, or partitions when isolation is needed.
- Save reference snapshots or checksums pre-test.

Avoid broad deletion filters like "delete all records created today." Time filters can overlap user data or other runs. Prefer exact ID sets recorded in the manifest.

### 7.2. Ambiguous-Outcome Transactions

Client-side timeouts or cancellations do not prove transactions failed to commit. Before deleting or retrying:

1. Look up operation IDs or idempotency keys.
2. Check commit status at the authoritative data store.
3. Check side effects in downstream systems.
4. Classify transactions as committed, not committed, or unknown.
5. Apply defined reconciliation/compensation workflows for unknown states.

Never delete committed records solely to reset metrics if doing so breaks integrity or audit trails. Use isolated test data and designed business cleanup workflows.

### 7.3. Queues, Retries, and Dead-Letters

Messages may be queued, processing, acked, or sitting in dead-letters. Save counts and identifiers before modifying anything. For run-owned messages, determine whether to replay, compensate, or delete per test objective. For shared queues, never purge entire queues to clean one run.

After handling, reconcile counts of published, consumed, acked, retried, and dead-lettered messages. Inspect consumer offsets and ensure messages were not lost by stopping consumers or deleting subscriptions prematurely.

### 7.4. Caches and Derived Data

Caches, search indexes, and read models may retain run data after the authoritative source resets. Define invalidation or rebuild procedures. Post-cleanup, verify cache reads and origin reads return compatible results per consistency expectations.

Do not flush shared caches without evaluating impact on other workloads. Delete only keys bearing test markers or allow scheduled TTL expiration when safe.

## 8. Reverting Shared Configurations and Resources

Tests may alter pre-existing resources. Cleanup must revert exact changes without deleting underlying resources.

### 8.1. Recording Before and After Values

For each modified configuration, record:

- Resource/config ID and environment.
- Initial value and version/hash.
- Value applied during the run.
- Change timestamp and actor/automation.
- Value to restore and post-reversion read-back result.

If another process modified the configuration during the test, do not blindly overwrite it with the stale snapshot. Compare versions and coordinate with the owner to avoid reverting legitimate changes from other systems.

### 8.2. Autoscaling, Routing, and Quotas

Restore min/max replicas, scaling policies, traffic weights, maintenance flags, rate limits, and quotas to recorded values. Verify runtime state rather than reading only desired config. Wait for controllers to converge and check actual replica counts if needed.

### 8.3. Network Rules and Fault Proxies

Inspect rules at every applicable layer: host, container, service mesh, gateway, cloud network, and fault proxy. Removing a rule on one node does not prove all paths are clear of impairment. Use probes or telemetry at exact boundaries to confirm.

### 8.4. Temporary Credentials and Permissions

Once test processes stop and required artifacts are saved, revoke temporary tokens, test accounts, role bindings, or secrets. Confirm credentials are no longer used by background jobs. Never delete shared secrets or alter service account permissions beyond run scope.

## 9. Verifying Cleanup Completion

Cleanup needs explicit verification criteria, not merely logging that delete commands ran.

### 9.1. Technical Criteria

- No run-owned load generators, schedulers, or workers remain.
- Fault injection rules and temporary overrides have been removed.
- Run-owned resources are gone or have documented retention rationale.
- Quotas, leases, locks, and reservations are released.
- Shared configurations match permitted post-run state.
- Queues, consumers, replicas, and backlogs are in expected states.
- No test data remains outside intentionally retained sets.
- Artifacts and cleanup journal are saved and retrievable.

### 9.2. Business and Data Criteria

- End-to-end smoke test transactions succeed.
- Baseline data was not altered outside defined scope.
- No unexplained missing/duplicate records remain.
- State between authoritative stores and downstreams converged or carries accepted deviations.
- Relevant SLIs returned within baseline thresholds over a defined stability window.
- RTO/RPO and reconciliation outcomes were saved before deleting test data.

### 9.3. Confirming Retained Resources

Not every resource needs immediate deletion. Snapshots, namespaces, or data may be kept for investigation. Each exception requires:

- Resource ID and owning Run ID.
- Retention rationale and related evidence.
- Responsible owner.
- Review/deletion deadline.
- Access permissions and data protection policy.

Retained resources must be distinguished from orphaned resources. Explicitly mark `RETAINED_FOR_ANALYSIS` or equivalent team convention.

## 10. Example: Cleanup After a Failover Test

Suppose the team runs a failover test for Order Service. The run provisioned a test namespace, order dataset, dedicated topic, load generator, and a fault rule blocking traffic to one replica.

### 10.1. Upon Normal Completion

1. Stop load generator and record requests sent/completed.
2. Remove fault rule and confirm replica returns to expected state.
3. Wait within deadline for in-flight requests to finish; look up operation IDs for timed-out requests.
4. Confirm failover and routing stabilized; save traces, metrics, logs, and timestamps.
5. Reconcile orders, `OrderCreated` messages, consumer offsets, and inventory state.
6. Save RTO/RPO results, reference snapshots, and artifact manifest.
7. Stop test consumers and handle remaining messages per cleanup plan.
8. Delete datasets and topics belonging solely to Run ID once confirmed no longer needed for analysis.
9. Delete namespace and release quotas.
10. Run smoke tests, verify baseline configuration, and write cleanup report.

### 10.2. When the Runner Fails While Faults Are Active

1. Mark run state as failed or aborted and preserve available logs/telemetry.
2. Stop load generator via independent control mechanism.
3. Remove fault rules or restore environment to safe state per runbook.
4. Inspect ambiguous requests/transactions; do not delete datasets immediately.
5. Reconcile data and resolve backlogs or unfinished messages.
6. Save runner error evidence, fault events, and system state.
7. Resume cleanup from journal; flag uncleaned resources with owners.
8. Close cleanup only when mandatory criteria pass or exceptions are managed.

## 11. Cleanup Plan and Journal Templates

### 11.1. Cleanup Plan

```yaml
cleanup_plan:
  run_id: RUN-20261210-00127
  owner: reliability-test-team
  preserve_artifacts_before_delete: true
  stop_workload_first: true
  release_faults: true
  reconcile_operations: true
  resource_scope:
    - resource_id: test-namespace-order-001
      type: namespace
      ownership: run-scoped
      action: delete
    - resource_id: order-events-test-001
      type: topic
      ownership: run-scoped
      action: reconcile_then_delete
    - resource_id: order-api-timeout-override
      type: configuration
      ownership: shared
      action: restore_snapshot
    - resource_id: run-metrics-export-001
      type: artifact
      ownership: evidence
      action: retain
  verify:
    no_active_faults: true
    no_active_load_generators: true
    data_reconciled: true
    shared_config_restored: true
    end_to_end_smoke_passed: true
```

Resource IDs and values are illustrative. In actual plans, use exact IDs recorded at creation time. Never set verification flags to `true` before obtaining evidence.

### 11.2. Cleanup Journal

```text
Cleanup ID:
Run ID:
Run terminal state: COMPLETED | FAILED | ABORTED | INVALID
Started at:
Owner:

Step ID:
Resource ID:
Ownership verified:
Action:
Status: PENDING | IN_PROGRESS | COMPLETED | SKIPPED | FAILED
Attempt count:
Started at / finished at:
Verification evidence:
Error and next owner:

Artifacts preserved:
Data reconciliation result:
Active fault check:
Active workload check:
Shared configuration check:
Final smoke test:
Retained resources and expiry:
Cleanup decision: CLEANED | PARTIAL | BLOCKED
```

The journal must reflect actual state. If cleanup is partial, record `PARTIAL` or `BLOCKED` per convention, along with remaining resources and handling owners. Never mark `CLEANED` simply because main steps ran.

## 12. Common Mistakes

- **Cleaning up only when tests pass:** leaves active faults and resources behind when runs fail or abort.
- **Deleting data before saving evidence:** destroys reconciliation and investigation capability.
- **Purging shared queues:** deletes messages belonging to other workloads or runs.
- **Deleting by time window or wildcards:** scope may sweep in data not owned by the run.
- **Treating timeouts as uncommitted:** can delete or recreate an already-committed transaction.
- **Stopping only the generator:** fault rules, schedulers, or other workers may keep running.
- **Blindly reverting shared configurations:** overwrites valid changes made by other processes.
- **Non-idempotent cleanup:** reruns can introduce extra side effects or wrong deletions.
- **Not saving checkpoints:** mid-run runner crashes leave teams unsure which steps finished.
- **Marking clean while resources still exist:** skips read-back or runtime verification steps.
- **Deleting artifacts alongside the test namespace:** wipes out report-critical evidence.
- **Confusing cleanup with recovery:** resources are deleted while data or functionality remains broken.

## 13. Completion Checklist

- [ ] Resource and data inventory tagged with Experiment ID/Run ID exists.
- [ ] Dedicated resources, shared resources, and evidence artifacts are classified.
- [ ] Initial configuration and state snapshots were saved pre-run.
- [ ] Cleanup paths are defined for `COMPLETED`, `FAILED`, and `ABORTED`.
- [ ] New workloads stopped and run-owned generators/workers confirmed terminated.
- [ ] Faults removed and zero unplanned impairments verified.
- [ ] Ambiguous requests, transactions, messages, and jobs resolved.
- [ ] Logs, metrics, traces, fault timeline, and reconciliation results saved prior to deletion.
- [ ] Cleanup executed by exact ID/owner without impacting shared resources.
- [ ] Cleanup procedure supports idempotency, checkpoints, and partial-failure handling.
- [ ] Configurations reverted, quotas/leases released, and temporary permissions revoked.
- [ ] Data, queues, backlogs, smoke tests, and baseline verified post-cleanup.
- [ ] Retained resources have clear owner, rationale, and expiry.
- [ ] Cleanup journal/report and exact final status saved.

Cleanup is complete when workloads and faults have stopped, run-owned resources are handled within scope, shared configurations are reverted, data is reconciled, and the environment meets post-test criteria. Preserving essential evidence and documenting every exception allows the next run to begin from an explainable, controlled, and reproducible baseline.
