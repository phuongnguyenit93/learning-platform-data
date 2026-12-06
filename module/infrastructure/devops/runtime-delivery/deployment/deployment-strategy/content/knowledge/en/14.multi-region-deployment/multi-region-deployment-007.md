# Pausing an Entire Campaign When One Region Detects an Incident

> **Chapter:** Multi-Region Deployment  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; practice traffic shifting, health checking, release observation, ensuring data compatibility, and rolling back on Kubernetes or cloud platforms.

A multi-region deployment campaign typically upgrades the same release across multiple regions sequentially or in parallel waves. If one region detects a fault after receiving the new version, continuing promotion in other regions can expand the blast radius and make investigation harder. Therefore, the campaign needs a **global pause** mechanism: preventing new deployment steps across all regions when an incident meets defined conditions.

A global pause is a release orchestration operation. It stops starting new targets, ramping traffic, promotions, or subsequent migrations within the campaign. It does not by default shut down applications, drain traffic from every region, or roll back the entire fleet. Serving workloads continue operating in their current state unless runbooks require separate actions to protect users.

After this lesson, learners can:

- Distinguish pausing a campaign from stopping a service, freezing releases, and rolling back.
- Design triggers based on regional health, SLOs, business metrics, and signal reliability.
- Halt global promotion even while other regions remain healthy.
- Safely handle in-flight operations and pending deployment commands.
- Maintain consistent state between the control plane and regional controllers.
- Decide to resume wave by wave or roll back an appropriate scope.
- Rehearse regional incidents, control plane failures, telemetry loss, and duplicate pause requests.

## 1. Why Can One Region Halt an Entire Campaign?

In a multi-region campaign, regions typically receive the same artifact, configuration, or migration, just at different times. An error appearing in only one region can still signal a common issue:

- The new image is incompatible with a specific instance type, kernel, CPU architecture, or network configuration.
- Schema/event changes cause failures when data or consumers in one region differ from test environments.
- Migrations raise locks, replication lag, or database load beyond thresholds.
- IAM, secret, certificate, or DNS configurations are incorrect in one region.
- Code bugs surface only with traffic, tenants, locales, or dependencies unique to that region.
- The release increases business errors or latency beyond SLOs even though Pod health checks remain green.

If the campaign continues promotion, additional regions may hit the same error or add load onto a weakening dependency. Global pause buys time to determine whether the incident is localized or a sign of a regression in the release.

### 1.1. Campaign Pause Differs From Single-Region Pause

| Action | Scope | Impact |
|---|---|---|
| Pause a target | One cluster, cell, or tenant | That target stops advancing; other targets may continue if policy allows |
| Pause a region | All targets in a region | Prevents new rollouts in that region; other regions may continue per policy |
| Pause entire campaign | All targets belonging to the release campaign | Halts starting or promoting across all regions |
| Freeze release | A time window or group of releases | Prevents starting new releases per schedule/policy |
| Stop service | A workload or service | Can cause downtime or reduce serving capacity |
| Rollback | One target, region, or entire campaign | Reverts workloads/traffic to a safe version if compatible |

Pausing the entire campaign preserves rollout state. It does not replace incident response and does not fix the failing region on its own.

### 1.2. When Should You Pause the Entire Campaign?

Consider a global pause when evidence suggests the failure may be release-related or risks spreading to other regions:

- A regression of the same version appears in one or more regions.
- Critical business metrics drop beyond thresholds.
- Schema, migration, event contract, or data errors could affect un-upgraded regions.
- Shared dependencies are overloaded or risk losing consistency.
- Release artifacts, configs, secrets, or provenance are suspect.
- Telemetry is lost to a degree that prevents safely evaluating subsequent waves.
- The incident commander or release authority orders a stop per runbook.

If the fault is proven localized, you can keep that region paused and let independent regions continue. This decision must rely on architecture, dependencies, data, and evidence; do not assume one healthy region means another region is safe.

## 2. Defining Campaign and Regional Rollout States

To pause correctly, the system must know what state the campaign is in and which step each region has reached. A single `paused: true` field is insufficient to coordinate distributed operations.

### 2.1. Campaign-Level State Machine

Suggested states:

| State | Meaning | Orchestrator behavior |
|---|---|---|
| Draft | Campaign not yet approved | Sends no deployment commands |
| Preflight | Checking artifacts, configs, capacity, and compatibility | Runs authorized checks only; no promotion yet |
| Running | Campaign executing waves | Can start targets per policy |
| Pausing | Pause request received, blocking new commands and syncing controllers | Accepts no new promotions; handles pending commands |
| Paused | Pause confirmed at control plane and regional controllers | Holds current state, awaits investigation or decision |
| PauseUnconfirmed | Some regions/controllers have not acknowledged or commands have unknown outcomes | Keeps scheduler locked, alerts owner, and continues reconciling; does not declare pause complete |
| Resuming | Checking gates and restoring orchestration | Resumes only authorized targets wave by wave |
| Rolling back | Reverting selected scope to a safe version | Does not promote new release |
| Completed | Targets have valid dispositions and campaign ended | Release record is read-only |
| Aborted | Campaign canceled; release will not continue | Does not auto-restart |

`Pausing` and `Paused` must be distinct. Right when a command arrives, workers may still be dispatching commands or regional controllers may not have received the new state yet. Report `Paused` only after the system confirms no new promotion actions can start.

### 2.2. Per-Region/Target States

Each region may have targets in different states:

- `NotStarted`: not started yet.
- `Preflight`: running pre-release checks.
- `Deploying`: creating or updating workloads.
- `Verifying`: waiting for health checks, smoke tests, or bake time.
- `Promotable`: passed gates but not yet promoted.
- `Completed`: reached target version.
- `Paused`: stopped by campaign or region policy.
- `Failed`: rollout failed.
- `RollingBack`: rolling back.
- `RolledBack`: confirmed back at previous safe state.
- `Deferred`: postponed by schedule or policy.

When a campaign pauses, do not overwrite every region's state to the same single value. Preserve the pre-pause state so you know which targets finished, which were running, and which had not started. You can store `paused_from_state` or event history to restore accurately.

### 2.3. Recording Reason, Scope, and State Version

A pause record should contain:

| Field | Purpose |
|---|---|
| `campaign_id` | Paused campaign |
| `release_id` / `artifact_digest` | Related release and artifact |
| `pause_id` | Unique ID for the pause operation |
| `reason_code` | Regional health, SLO breach, data risk, telemetry loss, or manual |
| `trigger_region` | Region that first detected the incident |
| `affected_regions` | Scope suspected of being impacted |
| `trigger_evidence` | Incident ID, metric window, alert, or change record |
| `requested_by` | Automation or operator issuing the command |
| `requested_at` | Timestamp request was received |
| `campaign_generation` | State version to prevent stale commands from overwriting |
| `regional_acknowledgements` | Regions/controllers that confirmed the pause |
| `resume_conditions` | Conditions required to resume |
| `decision_owner` | Incident commander/release authority |

Do not include tokens, secrets, or payloads with sensitive data in pause records. Store only references to incident and metric systems with proper access controls.

## 3. Designing Triggers to Detect an Incident in One Region

### 3.1. Use Multiple Signal Layers

Do not pause the entire campaign over a single flapping health check. Triggers should combine technical, business, dependency, and telemetry-reliability signals.

| Signal group | Examples | Meaning |
|---|---|---|
| Workload health | Pod crash loops, readiness failures, unhealthy instances | Candidate is not ready to serve |
| Traffic | 5xx, timeouts, resets, dropped requests | Requests impacted after cutover |
| Latency | p95/p99 elevated vs. same-region baseline | Performance degradation |
| Business | Payment failures, checkout completion drops, duplicate orders | User-facing regression |
| Dependencies | DB connections/locks, replication lag, queue lag, upstream errors | Failure could propagate via shared systems |
| Data integrity | Schema mismatches, event decode failures, replication conflicts | Risk of data corruption or loss |
| Observability | Metrics/logs/traces missing or stale | Insufficient evidence to proceed safely |
| Capacity | CPU/memory saturation, quotas, node pressure | Region lacks capacity to roll out or roll back |

### 3.2. Triggers Need Windows and Thresholds

A rule should define:

- Metric and data source.
- Filtered region, release, version, and target.
- Baseline and absolute/relative thresholds.
- Observation window and consecutive violation count.
- Minimum request/transaction volume.
- Severity and action: alert, hold region, or pause campaign.
- Clear conditions and who has authority to resume.

Illustrative policy example:

```yaml
regionalGuardrails:
  - name: candidate-5xx
    scope: region
    window: 5m
    minRequests: 500
    condition: candidate_5xx_rate > 2 * stable_5xx_rate
    consecutiveWindows: 2
    action: pause-campaign
  - name: checkout-success
    scope: region
    window: 10m
    minTransactions: 200
    condition: checkout_success_rate < business_slo_floor
    consecutiveWindows: 1
    action: pause-campaign
  - name: telemetry-stale
    scope: region
    window: 3m
    condition: critical_metrics_stale == true
    action: hold-region-and-alert
```

This is a conceptual policy, not standard Kubernetes or cloud provider syntax. Thresholds must derive from real SLOs and baselines. Do not use `2 * stable_5xx_rate` when the baseline is 0 without defining a minimum absolute floor; handle small samples and missing-data metrics.

### 3.3. Distinguishing Release Faults From Independent Regional Outages

A region may suffer an outage unrelated to the release, such as an ISP outage or cloud control plane failure. The orchestrator should collect:

- Are both candidate and stable affected equally?
- Do other regions running the same release exhibit similar behavior?
- Does the failing region use unique dependencies or infrastructure?
- Did the incident begin before or after the target version was promoted?
- Which metrics changed in correlation with the rollout?

When evidence is still inconclusive, pausing the campaign is a reasonable risk-reduction measure if continuing could expand blast radius. After triage, the release authority can maintain the global pause or narrow it to holding only the affected region.

### 3.4. Preventing False Positives and Alert Storms

To avoid pausing on noise:

- Use sufficiently long windows and minimum sample counts.
- Combine technical metrics with business metrics for critical flows.
- Exclude scheduled maintenance or known incidents if policy permits.
- Deduplicate alerts sharing a root cause into one incident/pause event.
- Use hysteresis: activation thresholds and recovery conditions differ.
- Do not auto-resume merely because an alert self-clears; evaluate root cause and resume conditions.

For severe faults such as corruption, security exposure, or erroneous transactions, do not wait across multiple windows just to cut down false positives. Define emergency triggers that pause immediately and page the incident commander.

## 4. How Does a Campaign-Wide Pause Execute?

### 4.1. Orchestration Sequence

A safe pause flow can proceed in this order:

1. **Receive trigger.** Alert or authorized operator creates a pause request tied to the campaign and evidence.
2. **Persist state atomically.** Control plane transitions the campaign from `Running` to `Pausing`, increments generation, and records the pause ID.
3. **Block new commands.** Scheduler creates no new targets, opens no new waves, and promotes no candidates.
4. **Cancel or hold queued commands.** Unstarted commands are marked canceled/held; already-sent commands must have their actual status checked before retrying.
5. **Notify regional controllers.** Send the pause event to every region in the campaign, including regions that have not started.
6. **Per-region acknowledgement.** Controllers record the new generation, halt next steps, and report target/in-flight state.
7. **Handle in-flight operations.** Allow safe operations to finish or stop at checkpoints; do not abruptly interrupt migrations/transactions arbitrarily.
8. **Aggregate acknowledgements.** Record acknowledged regions, unreachable regions, and targets with unknown status.
9. **Mark `Paused`.** Only when policy confirms controllers have blocked promotions; if any region is unreachable, remain in `Pausing`/`PauseUnconfirmed` and alert clearly.
10. **Open incident workflow.** Attach owner, runbook, evidence, and resume/rollback decision criteria.

### 4.2. Sequence Diagram

```mermaid
sequenceDiagram
    participant M as Regional monitor
    participant C as Campaign control plane
    participant Q as Release scheduler
    participant R1 as Controller region A
    participant R2 as Controller region B
    participant I as Incident commander
    M->>C: Trigger regional incident
    C->>C: CAS Running -> Pausing; generation++
    C->>Q: Block new target/promotion commands
    C->>R1: Pause(campaign, generation)
    C->>R2: Pause(campaign, generation)
    R1->>R1: Stop next step; inspect in-flight work
    R2->>R2: Stop next step; inspect in-flight work
    R1-->>C: Ack + target states
    R2-->>C: Ack + target states
    C->>C: Reconcile acknowledgements
    C-->>I: Campaign paused / pause unconfirmed + evidence
    I->>C: Decide investigate, resume or rollback
```

If region B loses connectivity right during a pause, the control plane cannot assume B stopped. Maintain the unconfirmed state, block new commands on the control plane side, and use leases/fencing generations so the regional controller cannot execute stale commands once connectivity returns.

### 4.3. Pause Must Be Idempotent

Alerts can fire repeatedly, multiple regions may detect the same outage, or operators may click pause multiple times. For the same campaign generation/pause ID, repeated calls must converge the system to the same state without side effects.

Measures:

- Use a unique `pause_id` and idempotency keys on commands.
- Use compare-and-swap (CAS) or transactions to update campaign state.
- Increment generation/fencing tokens whenever campaign state changes meaningfully.
- Regional controllers reject commands carrying a generation older than their applied state.
- Persist an event log for restart recovery and auditing.

Write campaign state and the pause event into a transactional outbox inside the same transaction if the control plane uses a database. Publishers may deliver events multiple times; regional controllers handle them idempotently by `pause_id` and generation. Thus, a restart after writing `Pausing` does not lose the pause command before the event emits.

Do not rely on client timestamps as the sole ordering mechanism for distributed commands; clocks across regions can drift.

## 5. Handling In-Flight Operations During a Pause

Pausing should not interrupt every running process identically. Classify operations by how safely they can stop.

| Operation | Action on campaign pause | Reason |
|---|---|---|
| Target not started | Do not launch | Avoid expanding blast radius |
| Pod creating, not yet taking traffic | Keep candidate as-is or stop per policy | Avoid continuing promotion while keeping debug info |
| Canary receiving partial traffic | Hold current weight or revert to stable per severity | Traffic decisions are separate actions, not automatic from pause |
| Blue-Green with green created, not cut over | Keep green off traffic and await decision | Preserves artifact for investigation |
| Migration not started | Block new migration | Avoid unplanned schema changes |
| Migration in progress | Stop only at safe checkpoint or complete atomic step per runbook | Interrupting mid-way can leave schema/data inconsistent |
| Drain/termination in progress | Allow completion within safe bounds | Avoid cutting off in-flight requests/jobs |
| Backup/snapshot | Allow completion if needed to protect data, or stop per consistency policy | Prevent incomplete backups from being mistaken as valid |
| Reconciliation or backfill job | Pause at checkpoint, save progress and lease | Avoid duplicate runs or lost progress |

### 5.1. Do Not Confuse Campaign Pause With Traffic Reduction

When a region detects an error, it may be necessary to reduce traffic or fail over out of that region. That is a service-protection operation governed by routing/traffic management and incident runbooks. Campaign pause only stops release progression.

Examples:

- Region A has a broken candidate while stable is healthy: hold or revert candidate traffic to stable in A; pause the entire campaign so the release does not expand.
- Region A loses all infrastructure: execute traffic failover per runbook; pause the campaign so other regions do not upgrade further.
- Region A has data corruption: preserve traffic and write paths per data-preservation procedures; may need to restrict writes or enter maintenance mode per the incident commander.

Do not automatically shift global traffic solely because a campaign paused. Failover can overload remaining regions or violate data residency; capacity and consistency checks are required first.

### 5.2. Managing Dispatched Commands With Unknown Outcomes

In distributed systems, the control plane may send a command and time out before receiving a response. Not knowing whether a command ran does not mean it failed.

When pausing:

1. Mark the command as `OutcomeUnknown` if unconfirmed.
2. Query actual status from the regional controller or target.
3. Use command ID and generation to verify whether the command remains valid.
4. Never resend a migration or non-idempotent operation before verifying the outcome of the first attempt.
5. Record the final state before allowing resume.

## 6. Designing the Control Plane for Multi-Region Pause

### 6.1. Control Plane as Campaign Decision Authority

The control plane manages campaign state, release policies, and promotion commands. Regional controllers execute actions in-region based on received state/generation.

A reliable design requires:

- Durable campaign state storage with transactions or CAS.
- Emitting events through durable queues/outboxes so pauses survive control plane restarts.
- Regional controllers periodically reconciling against desired state rather than relying solely on a single webhook.
- Heartbeats/leases to detect disconnected controllers.
- Generations/fencing tokens to prevent stale commands from running post-pause.
- Storing acknowledgements and target states for investigation.
- Handling offline regions and controller reconnection.

### 6.2. Fail-Safe When the Control Plane Is Unreachable

If a region cannot reach the control plane, the regional controller needs a clear policy:

- Do not start new waves based on stale commands with expired leases.
- Do not promote when unable to verify the current campaign generation.
- Continue serving normally running workloads.
- Hold rollout state at the nearest safe step.
- Upon reconnection, fetch the latest campaign state and reconcile before executing any commands.

For commands that mutate critical state, do not check generation only upon receipt. Controllers need time-bounded leases or fencing tokens; promotion actions must validate lease/generation immediately before committing. This lowers the chance that a command received pre-pause proceeds after the lease expires or generation changes.

Do not let controllers continue promotions indefinitely by default when disconnected from the control plane. Conversely, do not shut down serving workloads simply because the control plane temporarily disconnects. Release desired state and application serving state must be managed separately.

### 6.3. Eventual Consistency and Pause Confirmation

Pause events may reach regions at different times. Thus, campaign state may transition through:

- `Pausing`: control plane blocked new commands, awaiting regional acknowledgements.
- `Paused`: all reachable controllers acknowledged and unreachable regions are handled per policy.
- `PauseUnconfirmed`: some regions have not acknowledged; the campaign remains blocked from promotions at the control plane, while unknown regional state must be resolved.

Do not report fully `Paused` if a region could still execute stale commands. If a region is network-partitioned, you may need to revoke deploy permissions at the credential/lease layer or wait for controller recovery to verify.

## 7. Deciding to Resume After an Incident

Resuming is not just flipping `paused=false`. Before reopening the campaign, know the root cause, impact scope, and state of every region.

### 7.1. Mandatory Conditions

- The incident has an owner and clear investigation status.
- The pause-triggering region has recovered or been intentionally excluded from the campaign.
- Candidate artifacts and configs are confirmed safe; any change requires a new release revision.
- Health, SLOs, and business metrics are stable across an appropriate observation window.
- Dependencies, capacity, replication lag, and queue backlogs are within thresholds.
- Migrations and in-flight operations have reached final states; no `OutcomeUnknown` remains.
- Regional controllers have reconciled the new campaign generation.
- The release authority/incident commander approves resuming.

### 7.2. Resume All or Per Region?

| Decision | When appropriate | Conditions |
|---|---|---|
| Resume entire campaign | Root cause identified, fixed globally, and all regions qualify | All gates and compatibility pass |
| Resume selected regions | Fault is isolated; remaining regions are independent and share no affected dependency | Blast radius analysis and clear approval exist |
| Keep one region paused | That region still has an incident, lacks capacity, or awaits maintenance | Campaign policy permits excluding the region from waves |
| Create new campaign revision | Artifacts/configs changed or deployment order shifted | New release record, gates, and compatibility re-run |
| Abort campaign | Cannot proceed safely or release is superseded | Record disposition for every target and start a new campaign if needed |

### 7.3. Resume From Checkpoint, Not Blindly From Scratch

Before resuming, snapshot state:

- Which regions have completed the target version.
- Which regions run candidate but have not promoted.
- Which regions hold stable/candidate traffic at what ratios.
- Which migrations have committed and current schema version.
- Which targets have not started.
- Which commands have unknown outcomes.
- Which regions are unreachable or under maintenance.

Resume from a verified checkpoint. Do not rerun the entire campaign from the start if some regions already finished; doing so can repeat migrations, emit duplicate events, or clobber rollout state.

### 7.4. Safe Resume Sequence

1. Verify the trigger region is stable or excluded from the campaign.
2. Reconcile completed regions to verify versions and schemas.
3. Re-run preflight for in-progress regions.
4. Pick one small canary/resume region with representative workloads.
5. Monitor health, business metrics, and dependencies across a bake window.
6. Promote in small waves; do not immediately restore old maximum concurrency.
7. Expand to remaining regions when gates pass.

## 8. When Should a Pause Lead to a Rollback?

Pause preserves state; rollback returns workloads or traffic to a prior state. Not every pause requires rollback.

### 8.1. Decision Matrix

| Situation | Initial action | Next decision |
|---|---|---|
| Noisy metrics, insufficient sample size | Pause/hold and inspect telemetry | Resume once sufficient data exists and gates pass |
| One region fails from independent infra; stable still serves | Pause campaign, hold failing region | Resume healthy regions if independent; handle failing region per incident plan |
| Candidate causes reproducible regression | Pause campaign and cap candidate traffic in failing region | Roll back candidate within affected scope; evaluate other regions |
| Migration causes incompatible schema | Pause campaign, protect data | Roll forward or run compensating migration; do not blindly roll back binaries |
| Artifact has critical security flaw | Pause campaign immediately | Abort release, build patched artifact, and launch new campaign |
| Shared dependency overloaded | Pause campaign, shed load per runbook | Restore dependency then decide resume or rollback |
| One region loses data or has replication conflict | Pause campaign and protect write path | Execute data recovery/consistency procedure before any promotion |

### 8.2. Scoped Rollback

Rollback can target:

- A single target or tenant if the bug stems from dedicated config.
- A single region if the bug affects only that region and data permits.
- All regions that received the release if it is a common regression.
- No binary rollback, instead executing roll-forward or data repair if schemas/side effects are irreversible.

Un-upgraded regions do not need rollback. However, they must continue receiving compatible control plane/config/events for their current version.

### 8.3. Data and Replication Compatibility

In multi-region architectures, data may use active-active, active-passive, database-per-region, or asynchronous replication. Before rollback/resume, verify:

- Schema versions and applied migrations in each region.
- Replication lag and unresolved conflicts.
- Whether events/messages emitted by the new version are understood by old consumers.
- Whether requests committed in the failing region were replicated or need reconciliation.
- Whether idempotency, deduplication, and fencing tokens prevent duplicate writes on failover.
- Whether data residency restrictions prevent moving data to another region.

Do not equate shifting traffic to a healthy region with data recovery. Routing and data recovery are two separate procedures.

## 9. Example Pause Policy and Orchestration

The example below is a conceptual structure for a release orchestrator:

```yaml
campaign:
  id: payments-2026-11
  generation: 42
  state: running
  artifactDigest: "sha256:VERIFIED_DIGEST"
  pausePolicy:
    onCriticalRegionalIncident: pause-all
    onTelemetryLoss: hold-region-and-alert
    requireRegionalAck: true
    acknowledgementTimeout: 90s
    staleCommandPolicy: reject-by-generation
  resumePolicy:
    requireIncidentOwner: true
    requireReleaseApproval: true
    restartAtVerifiedCheckpoint: true
    maxConcurrentRegionsAfterResume: 1
  regions:
    - name: ap-southeast-1
      state: completed
    - name: eu-west-1
      state: paused
      pausedFromState: verifying
    - name: us-east-1
      state: not-started
```

These fields merely describe desired policy, not a standard Kubernetes schema. Proper transactions/state stores, command queues, controller reconciliation, and auditing must be implemented. Placeholder digests must be replaced with verified artifact digests.

### 9.1. Pseudocode for Idempotent Pause

```text
pause_campaign(campaign_id, pause_id, reason, evidence):
    campaign = load_campaign_for_update(campaign_id)

    if pause_id already recorded:
        return current_pause_status(campaign_id, pause_id)

    if campaign.state in [completed, aborted]:
        return reject_with_terminal_state()

    if campaign.state == running:
        campaign.generation += 1
        campaign.state = pausing
        campaign.pause_id = pause_id
        campaign.pause_reason = reason
        campaign.pause_evidence = evidence.reference
        persist_atomically(campaign)

    block_new_scheduling(campaign_id, campaign.generation)
    publish_durable_pause_event(campaign_id, campaign.generation, pause_id)
    return pausing
```

Regional controller upon receiving event:

```text
reconcile_campaign(campaign_id, generation):
    desired = read_authoritative_campaign_state(campaign_id)

    if generation < desired.generation:
        reject_stale_command()

    if desired.state in [pausing, paused, aborted]:
        stop_new_targets_and_promotions()
        inspect_in_flight_operations()
        persist_regional_checkpoint()
        acknowledge_pause(desired.generation, regional_state)
```

This is pseudocode; add store/queue error handling, retries, leases, transaction boundaries, and access controls. `block_new_scheduling` must take effect immediately at the control plane; regional acknowledgements confirm actual state in each region.

## 10. Applying on Kubernetes and Cloud

### 10.1. Kubernetes

The Kubernetes Deployment controller has no built-in resource called "multi-region campaign pause." Campaign pauses are typically managed by GitOps, CI/CD, Argo Rollouts orchestration, fleet managers, or custom release controllers.

At the workload level, corresponding mechanisms can be used:

- Argo Rollouts can pause a Rollout or wait for promotion; operating in one cluster does not automatically pause Rollouts in other clusters.
- GitOps can block syncing new revisions or hold promotions, though you must check whether the controller continues reconciling old desired state.
- A fleet controller can persist campaign state and dispatch commands to each cluster.
- Regional controllers should reject promotions if the campaign generation is stale or state is no longer `Running`.

Illustrative commands to inspect each cluster/namespace:

```bash
kubectl -n prod get deployments
kubectl -n prod get rollouts.argoproj.io
kubectl -n prod get pods -o wide
kubectl -n prod get events --sort-by=.lastTimestamp
kubectl -n prod rollout status deployment/payments-api
```

These commands are read-only. There is no standard `kubectl pause all regions` command; pause commands depend on the release controller and must be invoked via the designed fleet mechanism. Before running mutating actions, verify context/cluster, campaign ID, and scope.

### 10.2. Cloud and Multi-Cluster

In the cloud, campaigns can orchestrate deployment groups, target groups, clusters, or regions via provider APIs. Separate:

- Release campaign state at the control plane level.
- Per-region deployment state.
- Traffic routing/failover state.
- Database replication and migration state.

Pausing a campaign must stop the scheduler or deployment orchestration. It does not necessarily stop health checks, autoscaling, or traffic failover. Those systems can continue operating to keep services healthy under their own policies.

### 10.3. Multi-Region Control Plane

If the control plane exists in only one region and that region suffers an outage, the system may fail to emit pause events. Maintain durable state and let regional controllers reconcile autonomously when connectivity returns. For high availability, design the control plane with quorum/leader election or backup control endpoints, while preventing two control planes from issuing conflicting promotion commands.

A safe pause mechanism should fail closed for **new promotions** when generation cannot be verified, yet fail safe for **serving workloads** by preserving current desired state. Do not treat control plane disconnection as a trigger to shut down serving applications.

## 11. Incident Runbook: One Region Detects a Regression

Suppose release `payments-2026-11` is rolling out in order APAC → EU → US. APAC has completed, EU is at Canary 10%, US has not started. EU detects payment failure rates rising past guardrails.

### 11.1. Initial Response

1. Alert opens an incident and issues a campaign pause request.
2. Control plane transitions state `Running` to `Pausing`, increments generation, and blocks unstarted US.
3. EU halts promotion; holds or reduces candidate traffic per incident runbook.
4. APAC keeps the completed version without auto-rolling back before regression evidence exists.
5. Regional controllers in all three regions acknowledge status and in-flight operations.
6. Incident commander checks metrics by version, dependencies, payment providers, schemas, and events.

### 11.2. Investigation and Decision

If the failure is solely an EU payment provider issue unrelated to the release:

- Keep the campaign paused until the dependency stabilizes.
- APAC/US may resume by decision if regions are independent and do not share the failing dependency.
- EU stays paused or reverts to stable per runbook.

If the failure comes from new code misprocessing payments across all regions:

- Keep the campaign paused.
- Roll back candidate in EU and evaluate the completed release in APAC.
- If APAC shares the exposure, roll back APAC within approved scope.
- US has not started and stays on the old version.
- Build a fixed artifact and a new campaign revision after testing.

### 11.3. Controlled Resume

After remediation:

1. Verify root cause and confirm the fix has been reviewed.
2. Verify data consistency, payment reconciliation, and event backlogs.
3. Reconcile APAC/EU/US state against the new campaign generation.
4. Re-run preflight and smoke tests in EU.
5. Resume one small region or observable wave.
6. Monitor business metrics and technical guardrails through a bake window.
7. Open US or the next wave only upon release authority approval.

Do not automatically resume the whole campaign when the alert clears. Confirm the bug is resolved, data is reconciled, and controllers hold no stale commands.

## 12. Observability and Auditing of Paused Campaigns

Dashboards must answer: which campaign is paused, which region triggered it, which regions acknowledged, which targets are running, which commands have unknown outcomes, and who is accountable.

Suggested metrics:

| Metric | Meaning |
|---|---|
| `campaign_state{campaign}` | Overall campaign state |
| `campaign_pause_total{reason,trigger_region}` | Pause count by reason and trigger region |
| `campaign_pause_ack_total{region,state}` | Regional controllers acknowledged |
| `campaign_pause_ack_latency_seconds` | Time from request to acknowledgement |
| `campaign_unconfirmed_regions` | Regions that have not acknowledged pause |
| `campaign_inflight_operations{region,type}` | Running or unknown-outcome operations |
| `campaign_resume_total{scope}` | Global or per-region resume counts |
| `campaign_rollback_total{scope,reason}` | Rollbacks by scope and reason |
| `regional_release_state{region,state}` | Per-region rollout status |

Avoid placing unbounded tenant IDs, request IDs, or campaign IDs in metric labels causing high cardinality. Use log/event stores for granular lookups; metrics should stick to bounded dimensions like region, state, and reason.

Pause events to audit:

- Who/what automation triggered it and based on what evidence.
- State/generation before and after pause.
- Acknowledged regions, unreachable regions, and ack latencies.
- In-flight operations completed, halted, or left with unknown outcomes.
- Decisions to hold, resume, abort, or roll back and the approvers.
- When the campaign resumed and the first wave/target after resume.

## 13. Practice: Pausing a Campaign When One Region Fails

Run in staging with at least three simulated regions or three independent clusters. Use a test release and non-critical data; never pause a production campaign.

1. **Build the campaign.** Create a release with three regions, each having its own target state, release controller, and health metrics.
2. **Set up waves.** Have region A complete, region B in Canary, and region C in `NotStarted`.
3. **Configure triggers.** Set guardrails on 5xx, latency, business metrics, and telemetry freshness; verify min samples and windows.
4. **Induce an incident in B.** Introduce controlled candidate errors; verify the trigger sends one pause request despite repeated alerts.
5. **Inspect campaign state.** Verify state transitions `Running` → `Pausing` → `Paused`, generation increments, and the scheduler does not start C.
6. **Inspect in-flight work.** Create one queued deployment command, one already-running operation, and one lab migration with checkpoints; verify each obeys policy.
7. **Disconnect one controller.** Disconnect region C or A during the pause; verify state shows unconfirmed rather than falsely reporting full `Paused` without full acknowledgements.
8. **Replay stale command.** Try replaying a promotion with an old generation; verify the regional controller rejects it.
9. **Analyze scope.** Determine whether the bug is localized or a common regression; decide to hold the campaign, exclude one region, or roll back the candidate.
10. **Resume.** Restore the controller, reconcile checkpoints, and resume one region in a small wave; do not rerun committed operations.
11. **Reconcile.** Verify schemas, events, queues, replication, and business metrics after resume/rollback.
12. **Report.** Record detection time, pause request, acknowledgements, promotion-block time, decision, and recovery time.

Record table:

| Indicator | Result |
|---|---|
| Campaign ID / release digest | … |
| Triggering region | … |
| Trigger metric and window | … |
| Time from alert to `Pausing` | … |
| Time to block scheduler | … |
| Per-region acknowledgement time | … |
| Unconfirmed regions and cause | … |
| In-flight targets/operations at pause | … |
| Stale commands rejected by fencing | … |
| Schema/data/replication state | … |
| Hold/resume/rollback decision and scope | … |
| First region/wave after resume | … |
| Recovery time and business check outcome | … |

**Completion criteria:** learners demonstrate that an incident in one region blocks promotions across the entire campaign; in-flight operations obey checkpoints; disconnected regions do not report false pause success; stale commands are fenced; and resume/rollback starts from verified state.

## 14. Global Campaign Pause Operations Checklist

- [ ] Campaign has a clear state machine: `Running`, `Pausing`, `Paused`, `PauseUnconfirmed`, `Resuming`, `RollingBack`, `Completed`, and `Aborted`.
- [ ] Per-region/target states are stored separately with pre-pause checkpoints.
- [ ] Triggers specify metrics, baselines, windows, min samples, and reason codes.
- [ ] Emergency triggers exist for critical data, security, or business errors.
- [ ] Pause requests carry unique IDs, idempotency, and audit evidence.
- [ ] Campaign state and pause events are persisted durably; event delivery has retries/idempotency (e.g., transactional outbox).
- [ ] Control plane blocks scheduler/promotions immediately upon entering `Pausing`.
- [ ] Regional controllers reconcile desired state and confirm acknowledgements.
- [ ] Generations/fencing tokens exist to reject stale commands.
- [ ] Unreachable regions are recorded as unconfirmed, never assumed paused.
- [ ] In-flight migrations, deployments, drains, and backups have dedicated stop/checkpoint policies.
- [ ] Campaign pause is separated from traffic failover and service stops.
- [ ] Resume has an owner, health conditions, data consistency checks, and approval.
- [ ] Rollback scope is selected by blast radius and compatibility.
- [ ] Dashboards exist for campaign/region state, pause latency, and in-flight operations.
- [ ] Duplicate alerts, control plane disconnects, stale commands, and checkpoint resumes have been rehearsed.

**Operational principle:** when one region detects an incident potentially tied to a release, block new promotions across the entire campaign first, confirm per-region status, and preserve in-flight operations. Once the cause is understood, decide whether to resume from checkpoints, hold only the failing region, or roll back the proper scope; never use a single pause flag as a substitute for managing traffic, data, and workload state.
