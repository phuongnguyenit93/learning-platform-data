# Rehearsing Mid-Stage Pauses, Resumes, and Rollbacks

**Chapter: Strategy Testing**

This lesson belongs to service DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY. In Kubernetes or cloud release workflows, operations teams must verify how to halt a rollout upon spotting anomalies, resume from a checkpoint after resolving root causes, or roll back to a stable version. These procedures must be rehearsed across Recreate, Rolling Update, Blue-Green, and Canary because each strategy differs in workload state, traffic handling, and recoverability.

A successful pause command does not mean traffic stopped. A cancelled pipeline does not mean Pods, migrations, or workers stopped. A completed rollback command does not prove data and business workflows recovered. Rehearsals must inspect the release controller, routing, workloads, dependencies, data, background jobs, and recovery evidence together.

The goal is building a repeatable drill: define checkpoints, inject controlled faults, pause at the right layer, protect traffic and side effects, decide between resume or rollback, and verify outcomes through defined gates.

## 1. Distinguishing Pause, Stop, Abort, Resume, and Rollback

These terms are often conflated yet trigger very different behaviors:

| Action | Meaning | What May Keep Running |
|---|---|---|
| Pause rollout | Temporarily halts the controller from advancing to later rollout steps | Existing Pods stay running; traffic and jobs may continue |
| Stop pipeline | Stops unexecuted CI/CD steps | Created resources, hooks, and out-of-pipeline processes may keep running |
| Stop traffic / freeze exposure | Prevents new requests from reaching Candidate or isolated workloads | In-flight requests, old connections, and workers may keep running |
| Abort release | Declares the current release will not proceed as planned | Remaining workloads, routes, and side effects still require cleanup |
| Resume | Continues rollout from current state per controller/orchestrator | Does not automatically re-validate prior stale gates |
| Rollback | Reverts code/config/traffic to a chosen target | Does not automatically undo persisted data or external side effects |
| Roll-forward | Proceeds with a compatible fix or forward migration | Requires re-running all release gates |

Pausing affects only one layer. For instance, Kubernetes `Deployment` pause stops the Deployment controller from advancing that Deployment's rollout; it does not block traffic to running Pods, pause database migrations, stop CronJobs, pause message consumers, or halt another pipeline.

Therefore, rehearsals must explicitly state which layer is being paused: pipeline, Deployment, traffic routing, workers, migrations, or overall release orchestration.

## 2. Defining Checkpoints and Release States

Before starting, break the release into observable checkpoints from which you can resume or roll back.

A reference checkpoint sequence:

1. **C0 – Prepared:** artifacts, manifests, configs, and rollback plan ready.
2. **C1 – Candidate created:** new workload created without receiving production traffic.
3. **C2 – Health verified:** startup/readiness, dependencies, and smoke tests pass.
4. **C3 – Exposure started:** Candidate begins receiving traffic or jobs.
5. **C4 – Progressive observation:** traffic ramps in waves; metrics evaluated.
6. **C5 – Cutover complete:** Candidate serves primary traffic or Stable is replaced.
7. **C6 – Stabilization:** monitor SLOs, data integrity, and background processing.
8. **C7 – Old version retired:** old version scaled down or retired after the rollback window.

At every checkpoint, record release ID, image digest, config revision, schema version, routing weights, replica state, job ownership, timestamp, and evidence. Logging merely "step 4 done" without actual values makes safe resumption difficult.

~~~mermaid
stateDiagram-v2
    [*] --> PREPARED
    PREPARED --> CANDIDATE_CREATED
    CANDIDATE_CREATED --> HEALTH_VERIFIED
    HEALTH_VERIFIED --> EXPOSURE
    EXPOSURE --> OBSERVING
    OBSERVING --> CUTOVER
    CUTOVER --> STABILIZING
    STABILIZING --> RETIRED
    CANDIDATE_CREATED --> PAUSED
    HEALTH_VERIFIED --> PAUSED
    EXPOSURE --> PAUSED
    OBSERVING --> PAUSED
    PAUSED --> RESUME_CHECK
    RESUME_CHECK --> OBSERVING: gates still valid
    RESUME_CHECK --> ROLLBACK: target unsafe
    PAUSED --> ROLLBACK: abort decision
    EXPOSURE --> ROLLBACK
    OBSERVING --> ROLLBACK
    CUTOVER --> ROLLBACK
    ROLLBACK --> RECOVERY_VERIFY
    RECOVERY_VERIFY --> STABILIZING: recovery gates pass
    RECOVERY_VERIFY --> INCIDENT_OPEN: evidence incomplete or failed
~~~

This is a reference state model. Production tooling may use different state names; what matters is that the release owner knows the current state and valid next actions.

## 3. Defining Stop Triggers Before Running Drills

A good drill defines quantitative stop criteria and clear decision authority. Do not wait for a full outage to practice pausing.

Example pause/freeze triggers:

- Error rate exceeds hard threshold across two consecutive windows.
- p95/p99 latency breaches SLO or spikes sharply vs. Stable.
- Readiness failures or abnormal restarts/OOMs.
- Database connections, lock waits, or replication lag exceed limits.
- Oldest queue message age or consumer lag climbs continuously.
- Synthetic transactions fail.
- Data invariant breach or duplicate side effect confirmed.
- Mandatory telemetry turns stale or loses coverage.
- Candidate exceeds resource budgets or degrades Stable.
- Migration threatens backward compatibility with older versions.

Distinguish hard safety events from statistical metrics. A single confirmed duplicate payment capture may demand immediate freeze without waiting for error-rate windows to fill. Conversely, a 0% error rate with zero denominator is never evidence of `PASS`.

## 4. Preparing a Safe Drill Environment

Run in a lab or staging environment using synthetic traffic, test data, and sandbox dependencies. Never inject intentional production faults without dedicated change approval and blast-radius controls.

Preparation checklist:

- Stable and Candidate with distinct image digests.
- Identifiable release IDs and config revisions.
- Routing controls to adjust traffic weights or targets.
- Configured health/readiness/liveness probes.
- Versioned dashboards and synthetic transactions.
- Test database with compatible migrations.
- Test queues/topics and pausable/drainable workers.
- Snapshots/backups if the lab exercises data recovery.
- Pipeline run IDs and pause/resume permissions.
- Recorded rollback targets independent of mutable image tags.
- Assigned observers and evidence recorders.
- Resource caps and post-drill cleanup plan.

Use test tokens and sandbox payment/email providers. Never let drills trigger real charges, real emails, or shared data deletion.

## 5. Building Release and Rollback Manifests

Before execution, capture manifests and metadata for Stable and Candidate:

| Attribute | Stable | Candidate |
|---|---|---|
| Release ID | `stable-4.8.1` | `candidate-4.8.2` |
| Image | Immutable digest | Immutable digest |
| Config | `config-184` | `config-185` |
| Schema | `migration-47` | `migration-48-expand` |
| Replicas | 6 | 2 |
| Traffic | 100% initial | 0% initial |
| Worker ownership | active | disabled initially |
| Health baseline | Recorded | Pre-exposure |
| Rollback target | Yes | N/A |

Manifests must pinpoint the exact artifacts and configs to restore. With GitOps, record desired-state commits; with Helm, record release revisions; with Kubernetes Deployments, record ReplicaSet revisions. These belong to separate systems and must be logged individually.

Never store plaintext Secrets in drill manifests, logs, or change records. Store only secret references/versions.

## 6. Rehearsing Pausing a Kubernetes Deployment

For Deployments using `RollingUpdate`, pause controller progression:

~~~bash
kubectl rollout pause deployment/catalog-api -n staging
kubectl get deployment catalog-api -n staging -o wide
kubectl get deployment catalog-api -n staging -o yaml
kubectl get rs -n staging -l app=catalog-api
kubectl get pods -n staging -l app=catalog-api -o wide
~~~

Observe:

- Deployment shows paused status.
- Replica counts across ReplicaSets.
- Which Pods are Ready, Available, Pending, or Terminating.
- Which versions currently receive traffic.
- Whether Candidate continues receiving requests.
- Whether workers or migrations keep running.

**Key takeaway:** pausing a Deployment does not shut down Pods, drain traffic, or pause other controllers/resources. If Candidate already receives traffic, manipulate routing separately to stop exposure. If Candidate runs workers, manage consumer ownership independently.

Expected drill outcome: the controller halts rollout steps while running Pods keep serving in their current state. Verify using version labels in access logs/traces rather than checking Deployment status alone.

## 7. Rehearsing Resumption and Pre-Resume Checks

Never resume simply because a transient alert cleared. Before resuming, confirm:

- Root cause of the pause is understood and mitigated.
- Image digests and config revisions remain accurate.
- Candidate Pods experienced no unintended drift or changes.
- Health and dependency gates remain fresh.
- Traffic weights and worker ownership align with the checkpoint.
- Database migrations did not stall mid-way.
- Active jobs hold valid checkpoints/idempotency.
- Capacity suffices for remaining rollout steps.
- No competing release/pipeline is overwriting resources.

In Kubernetes:

~~~bash
kubectl rollout resume deployment/catalog-api -n staging
kubectl rollout status deployment/catalog-api -n staging --timeout=5m
~~~

Upon resuming, the Deployment progresses toward current desired state. Monitor each step rather than merely awaiting command exit.

If pause duration exceeded metric or config freshness windows, re-run required gates. A readiness `PASS` recorded before a 40-minute pause does not prove Candidate remains healthy after isolation or dependency changes.

## 8. Rehearsing Rollback After Pausing a Deployment

Kubernetes does not treat Deployment pause as a traffic freeze. When rolling back, first shift Candidate traffic back to safe levels and handle workers/jobs before touching the Deployment.

With `kubectl rollout`, undoing a paused Deployment may be rejected depending on state/version; the standard sequence resumes first and then undoes. Because resuming can restart forward progression, lock routing safely, hold the pipeline, and coordinate desired state with GitOps/controllers so Candidate is not re-applied, then execute the tested sequence:

~~~bash
kubectl rollout resume deployment/catalog-api -n staging
kubectl rollout undo deployment/catalog-api -n staging --to-revision=7
kubectl rollout status deployment/catalog-api -n staging --timeout=5m
kubectl rollout history deployment/catalog-api -n staging
~~~

Revision 7 is illustrative. Verify exact revision, image digest, and config references beforehand. Under GitOps, update the desired-state repository per review workflow instead of letting controllers revert manual fixes.

Post-rollback, verify ReplicaSets/Pods, actual traffic, business transactions, schema compatibility, and worker ownership. Deployment undo restores only the saved Pod template; it does not revert databases or external side effects.

## 9. Rehearsing Mid-Pipeline Stops

Pipelines typically span build, scan, publish, deploy, health check, traffic shift, observation, and cleanup stages. Cancelling a pipeline stops only future steps; already-provisioned resources linger.

Drill stopping at each stage:

| Stop Point | Scenario | Evidence to Verify |
|---|---|---|
| Post-build | Image built, not deployed | Artifact exists; production untouched |
| Post-publish | Image pushed | Registry digest and retention |
| Post-Candidate deploy | New Pods running at 0% traffic | Candidate healthy; Stable still serving |
| Post-smoke test | Pipeline cancelled before traffic shift | Zero automatic traffic increase post-cancel |
| At 10% Canary | Pipeline runner disconnects | Route remains at confirmed weight; no auto-ramp |
| Post-cutover | Pipeline cancelled before cleanup | Old pool retained for full rollback window |
| Mid-cleanup | Cleanup job interrupted | Rollback-critical targets/volumes remain intact |

Design pipelines with explicit, re-runnable cleanup/compensation steps. Never rely solely on shell traps for cleanup, as runners can be killed, lose nodes, or time out.

## 10. Rehearsing with Recreate

Recreate stops the old pool before creating the new pool. Stopping mid-rollout risks having zero serving capacity.

Drill:

1. Record Stable replicas, image digest, routes, and health baseline.
2. Enter maintenance mode or route to failover if architecture supports it.
3. Start Recreate in staging.
4. Halt after the old pool stops while Candidate is not yet Ready.
5. Verify traffic behavior, synthetic failures, and volume/session states.
6. Proceed with Candidate or rebuild Stable as decided.
7. Run synthetic transactions and verify data invariants.

Testing questions:

- Is there a failover path when neither version is running?
- Does stopping the pipeline leave the service with zero Pods?
- Who holds permission to recreate Stable?
- Are PVCs and sessions preserved?
- Did background jobs stop/checkpoint cleanly or lose work?
- Does actual recovery time stay within RTO?

Never assume Recreate offers instant rollback. Once the old pool is deleted, restoring it requires old images/configs and compute capacity.

## 11. Rehearsing with Rolling Update

Rolling Update swaps Pods per `maxSurge`/`maxUnavailable`. Pausing mid-rollout leaves two ReplicaSets active simultaneously.

Drill:

1. Record desired replicas, `maxSurge`, and `maxUnavailable`.
2. Start Candidate rollout.
3. Wait for at least one batch of new Pods to become Ready.
4. Pause the Deployment.
5. Record Stable/Candidate Pod counts and Terminating Pods.
6. Inject Candidate health failures or slow dependencies.
7. Practice resuming after remediation in one drill.
8. In a separate drill, isolate/freeze and roll back to the Stable revision.
9. Verify PDBs, capacity, connection draining, and SLOs.

Testing questions:

- Does node capacity cover surge Pods?
- Does `maxUnavailable` drop capacity below SLO?
- Do old Pods stop receiving traffic when readiness fails?
- Does readiness accurately reflect serving capability?
- Does rollback restore exact images and configs?
- Do Terminating Pods or old connections hold resources too long?

PDBs do not replace Deployment `maxUnavailable`. Monitor ReplicaSets, Deployment conditions, and node schedulers together.

## 12. Rehearsing with Blue-Green

Blue-Green maintains two pools and a traffic switcher. Pausing one pool does not automatically secure traffic; routing is a separate control layer.

Checkpoints:

- Green deployed at 0% traffic.
- Green passes health checks and smoke tests.
- Traffic partially shifted to Green.
- Green at 100% while Blue retains rollback capacity.
- Rollback window expires and Blue scales down.

Drill:

1. Deploy Green at 0% traffic.
2. Fail a pre-cutover health gate and confirm Blue remains at 100%.
3. Reset Green and pass the health gate.
4. Shift partial traffic and pause the pipeline.
5. Verify route weights, request labels, and session affinity.
6. Route traffic back to Blue; check SLIs and synthetic transactions.
7. Practice rollback after Green writes test data.
8. Confirm Blue can read data created by Green.

Testing questions:

- Does Blue retain enough capacity for 100% traffic?
- Are route updates atomic/consistent per requirements?
- Do lingering connections or sessions keep hitting Green?
- Are databases/schemas/events bidirectionally compatible?
- Is Green running competing background workers?
- Does cleanup wait for rollback window expiration and approval?

## 13. Rehearsing with Canary

Canary steps across waves requiring tight control over both weights and capacity. Pausing a pipeline does not return traffic to Stable.

Example waves:

~~~text
0% -> 1% -> 5% -> 10% -> 25% -> 50% -> 100%
~~~

Each wave requires:

- Minimum observation window.
- Minimum request/sample count.
- Availability, latency, error, and business success checks.
- Candidate resource consumption checks.
- Dependency/queue health checks.
- Clear conditions to advance, hold, reduce, or roll back weights.

Drill:

1. Deploy Candidate at 0%.
2. Run smoke tests.
3. Shift 5% traffic.
4. Pause pipeline while Candidate serves traffic.
5. Confirm traffic stays at 5% and metrics continue collecting.
6. Set route weight to 0% in a separate drill.
7. Confirm new requests stop hitting Candidate while checking for lingering connections/jobs.
8. Drain workers/connections and confirm Stable handles 100%.
9. Resume from checkpoint if gates stay fresh; otherwise re-run the wave from an approved checkpoint.

Testing questions:

- Does the pipeline auto-advance waves upon runner reconnect?
- Is route state persisted durably?
- Does Candidate receive sufficient samples for evaluation?
- Does Stable retain rollback capacity reserves?
- Were requests/transactions in-flight when weight hit 0?
- Does an independent telemetry source confirm traffic share?

## 14. Migrations and Data During Mid-Stage Stops

Database migrations often run outside Deployment lifecycles. Stopping a pipeline does not halt a running migration; cancelling a job does not guarantee transaction rollback.

Migration categories:

| Type | When Interrupted | How to Proceed |
|---|---|---|
| Transactional DDL/DML | Commits fully or rolls back depending on DB | Inspect migration table and transaction state |
| Non-transactional DDL | May leave partial objects/indexes | Inspect actual schema before retrying |
| Batched backfill | May have committed some batches | Resume from checkpoint/watermark ensuring idempotency |
| Data transformation | May have modified a subset of rows | Use progress markers, reconciliation, and compensation |
| Destructive contract migration | May have dropped old schemas/data | Do not assume rollback works; restore or roll-forward |

Principles:

- Use expand-contract to keep old and new code compatible across rollout windows.
- Long or locking migrations require timeouts and monitoring.
- Batched backfills need checkpoints and idempotency keys.
- Never run two migration runners concurrently without locking support.
- Never auto-run down-migrations simply because a pipeline cancelled.
- Record schema version and migration state prior to resuming.
- Validate data with invariants rather than migration exit codes alone.

If a migration contracted schemas or lost data, code rollback is unsafe. Use controlled roll-forward, compensation, or restore.

## 15. Background Jobs, Queues, and Side Effects in Drills

Workers generally bypass HTTP traffic routing. Even at 0% Candidate HTTP weight, Candidate workers can still consume queues.

When pausing or rolling back:

1. Stop isolated workers from picking up new jobs.
2. Let in-flight jobs finish or checkpoint per policy.
3. Verify lease/lock/consumer ownership.
4. Check ack/commit and retry behavior.
5. Inspect DLQs and duplicate side effects.
6. Enable Stable workers only once ownership is clear.
7. Enforce idempotency keys on side-effecting operations.

Key side effects to watch: charges/refunds, emails, webhooks, inventory reservations, order statuses, and emitted events. A release can roll back code but cannot "unsend" emails or uncapture payments. Drills must run in sandboxes and verify compensation paths.

## 16. Testing Idempotency and Checkpoint Resumption

Resuming is safe when re-running a step creates no unwanted duplicate effects.

For each pipeline/job step, define:

- Input identity and release ID.
- Where checkpoints persist.
- Whether the step finished or merely started.
- Whether retries create duplicate resources.
- Whether APIs accept idempotency keys.
- Whether migrations/backfills are resumable.
- Whether cleanup can run multiple times safely.
- How unknown states reconcile.

Example logic:

~~~text
if checkpoint == "candidate-created":
    verify candidate resource exists and matches digest
    if valid:
        continue with health gate
    else:
        reconcile or recreate candidate

if checkpoint == "traffic-shifted":
    read actual route state
    compare with recorded intended weight
    if state is unknown:
        freeze further progression and reconcile
    else:
        continue only after health gates pass
~~~

Do not trust pipeline state alone. Query real cluster state from Kubernetes, routing controllers, and dependencies. Runners can lose connectivity right after an API call succeeds before saving checkpoints.

## 17. Testing GitOps and Multi-Controller Ownership

In GitOps, direct `kubectl` edits can be reverted by controllers reconciling back to Git. Drills must verify this interaction.

- Clarify whether Git or live cluster state holds temporary control.
- Check auto-sync/self-heal settings and reconciliation intervals.
- Pause sync using controller-native mechanisms per tested runbooks.
- Update Git desired state during rollbacks through review workflows.
- Prevent pipelines, GitOps, and operators from concurrently mutating the same resource.
- Record commit SHAs and reconciliation statuses.
- Confirm controllers do not re-introduce Candidate after route rollback.

With Argo Rollouts, Flagger, or service meshes, separate controllers manage traffic progression. Pausing a standard Kubernetes Deployment does not pause custom rollout controllers. Rehearse against the exact controller owning the release.

## 18. Recovery Gates After Resume or Rollback

After resuming, re-run any gates whose evidence became stale. After rollback, verify live service health.

| Gate | Evidence | Condition |
|---|---|---|
| Artifact | Image digest and release ID | Matches target |
| Control plane | Deployment/ReplicaSet/rollout state | Matches desired state |
| Routing | Route weights and requests by version | Matches traffic owner |
| Health | Readiness, restarts, dependency probes | Within thresholds |
| User-facing | Synthetic transactions, availability, latency | Meets SLO |
| Data | Schema version, business invariants, reconciliation | Zero unresolved drift |
| Async | Queue lag, oldest age, retries, DLQs | Within limits |
| Capacity | Ready replicas, node headroom, dependency caps | Covers load and rollback reserve |
| Telemetry | Freshness, coverage, denominators/samples | Sufficient evidence |
| Stability | Metrics across recovery/observation window | Continuously stable |

Gate states should be `PASS`, `FAIL`, `UNKNOWN`, `STALE`, or `INCONCLUSIVE`. Never treat missing telemetry as `PASS`. If any mandatory gate is `UNKNOWN` or `INCONCLUSIVE`, keep the release on hold and gather evidence.

## 19. Integrated Rehearsal Matrix

| Scenario | Recreate | Rolling Update | Blue-Green | Canary |
|---|---|---|---|---|
| Stop before Candidate Ready | Verify downtime/failover | Pause while surge creates | Blue holds 100% | Candidate at 0% traffic |
| Stop post-health check | Proceed or rebuild Stable | Resume after recheck | Green awaits cutover | Hold at 0% or start wave |
| Stop mid-exposure | May require failover | Pause and assess Pod mix | Route back to Blue | Weight to 0 / lower exposure |
| Runner disconnects | Read live workload state | Read Deployment/ReplicaSet | Read live route state | Read live wave/weight |
| Migration interrupted | Inspect schema/data | Check dual-version compatibility | Inspect Green writes | Inspect Candidate writes |
| Worker mid-job | Drain/checkpoint | Stop accepting new jobs; finish in-flight | Switch consumer owner | Prevent rogue Candidate workers |
| Rollback | Rebuild Stable | Undo/apply Stable manifest | Route to Blue | Route to Stable |
| Cleanup | Only post-recovery | Only post-rollout window | Post-rollback window | Post-observation and sign-off |

Convert each cell into an executable drill with preconditions, fault injection, actions, expected outputs, and archived evidence. Never treat this matrix itself as proof that a specific system passed testing.

## 20. Pause, Resume, and Rollback Drill Runbook

**Step 1 – Record Baseline**

- Record release ID, digest, config, and schema version.
- Record replicas, route weights, health, and SLIs.
- Record worker ownership, queue lag, and in-flight jobs.
- Archive dashboard/query snapshots and synthetic results.

**Step 2 – Start Rollout**

- Select strategy and checkpoints.
- Verify capacity and rollback reserves.
- Launch Candidate waves in staging.
- Timestamp every step.

**Step 3 – Inject Controlled Fault**

- Trigger readiness failures, elevated latency, or dependency errors in sandbox.
- Or disconnect the pipeline runner at a chosen checkpoint.
- Create zero real-world side effects.
- Log fault start time and scope.

**Step 4 – Pause/Freeze at the Correct Layer**

- Stop pipeline progression.
- Pause workload controllers as appropriate.
- Shift Candidate traffic to safe levels if needed.
- Stop accepting new jobs and drain workers.
- Confirm pause commands are not mistaken for traffic freezes.

**Step 5 – Decide Resume vs. Rollback**

- If root cause is resolved and state stays consistent: re-run gates, verify checkpoints, and resume.
- If Candidate is unsafe: keep traffic/workers isolated and roll back to the verified target.
- If data is incompatible: invoke roll-forward/compensation/restore plans rather than auto-undoing schemas.

**Step 6 – Verify**

- Inspect control plane and data plane.
- Run synthetic transactions.
- Check data invariants, queues, and dependencies.
- Evaluate SLIs/SLOs across the observation window.
- Archive evidence per gate.

**Step 7 – Close Drill**

- Confirm all resources returned to desired state.
- Clean up test data and sandbox resources.
- Log actual RTO and pause/resume/rollback durations.
- Document runbook bugs, automation gaps, and action items.
- Close only with full evidence and owner sign-off.

## 21. Lab Exercise: Pausing, Resuming, and Rolling Back a Canary Rollout

Execute in staging with a sample service, Stable/Candidate, routing controller, and test data.

**Step 1 – Preparation**

- Deploy Stable and capture baseline.
- Deploy Candidate at 0% traffic.
- Record image digests, config revisions, and schema versions.
- Enable release-filtered dashboards.

**Step 2 – Start Canary**

- Shift 5% traffic to Candidate.
- Wait for adequate samples and observation window.
- Confirm readiness, latency, errors, and synthetic transactions.

**Step 3 – Mid-Stage Pause**

- Pause pipeline or rollout progression.
- Do not immediately alter route weights in the initial pause exercise.
- Observe live traffic holding at 5%.
- Inspect whether Pods, workers, connections, and migrations keep running.
- Record checkpoint and timestamp.

**Step 4 – Resume**

- Remediate the simulated fault.
- Verify artifacts/configs and checkpoint.
- Re-run stale gates.
- Resume pipeline and advance to the next wave.
- Confirm the controller does not bypass gates.

**Step 5 – Rehearse Rollback**

- Inject a controlled Candidate fault.
- Freeze progression.
- Set Candidate traffic to 0%.
- Drain connections/workers and verify in-flight jobs.
- Restore Stable routing/workloads.
- Execute synthetic transactions and data reconciliation.

**Step 6 – Reconcile Outcomes**

- Compare detection, pause, freeze, resume, and rollback durations.
- Confirm zero duplicate/lost jobs.
- Confirm zero real user data or secrets in logs.
- Verify Stable capacity handles 100% traffic.
- Log lessons learned and action items.

### Log Sheet

| Item | Evidence to Record |
|---|---|
| Release | ID, image digest, config, and schema version |
| Strategy | Recreate / Rolling / Blue-Green / Canary |
| Checkpoint | C0–C7 and timestamps |
| Fault | Type, timestamp, scope |
| Pause | Which controller/pipeline paused |
| Traffic | Weights pre/post-freeze and observed request share |
| Workload | Ready/terminating Pods, workers, and in-flight jobs |
| Resume | Re-run gates, checkpoint, and duration |
| Rollback | Target revision, route, and workload states |
| Data | Migration, invariants, duplicates/losses, compensation |
| Recovery | SLIs/SLOs, synthetic results, observation window |
| Result | `PASS` / `FAIL` / `INCONCLUSIVE` and action items |

## 22. Completion Criteria

A pause, resume, and rollback drill succeeds when operations demonstrates:

- Pause, stop, freeze exposure, abort, resume, and rollback are cleanly distinguished.
- Checkpoints record release, artifact, config, schema, routing, and workload states.
- Deployment pause is never mistaken for traffic freeze or job pause.
- Cancelled pipelines never silently continue ramping traffic.
- Each strategy undergoes tailored drills at critical stages.
- Rolling Update is tested with ReplicaSet mixes, `maxSurge`/`maxUnavailable`, and Terminating Pods.
- Blue-Green is tested with route switches and Blue rollback reserves.
- Canary is tested with waves, samples, pauses, resumes, and weight rollbacks.
- Recreate is tested for downtime, failover, and rebuilding Stable.
- Migrations/backfills include checkpoints, idempotency, and interruption recovery.
- Queues, workers, sessions, and side effects are handled cleanly during stops/rollbacks.
- GitOps/controller ownership never overrides operator interventions.
- Recovery gates re-run whenever evidence grows stale or states shift.
- Real RTO, evidence, and sign-offs are archived.
- Drills are repeatable and cleanup leaves shared environments untouched.

Drills hold value only when proving the system stops in a controlled state, exposes exactly what continues running, and safely resumes or rolls back from verified checkpoints. Across Recreate, Rolling Update, Blue-Green, and Canary, rollout pausing, traffic steering, worker handling, and data recovery remain distinct layers requiring coordination. Only by validating every layer through fault injection and recovery gates can operations trust that releases survive mid-flight interruptions without compounding incidents.
