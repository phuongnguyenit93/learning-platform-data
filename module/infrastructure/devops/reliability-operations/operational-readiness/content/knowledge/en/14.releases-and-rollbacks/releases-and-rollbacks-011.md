# Recording Serving Versions and Accountable Monitoring Owners

When a release deploys, the question "which version is production running?" sounds simple, yet the answer is rarely a single version string. A rolling deployment may serve two versions simultaneously. A canary receives only a slice of traffic. A worker might run a new image while the API still runs the old image. One region might complete rollout while another has not started. Some instances might be updated yet not ready for traffic.

During an incident, the team needs to know which version is genuinely serving requests, which commit built that artifact, which configuration and schema accompany it, who is monitoring the rollout, and who holds authority to halt or roll back. Without clarity on these facts, investigations rest on assumptions, alerts may miss the right people, and a release may be abandoned as soon as the pipeline exits.

Recording serving versions means maintaining a verifiable description of actual runtime state. Assigning accountable monitoring owners ensures someone watches SLIs, receives alerts, handles anomalies, and executes a clean handover when the release observation window closes.

## 1. Distinguishing Built, Deployed, and Serving Versions

These three states are not synonymous:

- **Built:** the artifact was produced by a build run. It may sit in a registry without being deployed.
- **Deployed:** the artifact was pushed to an environment or workload. A deployment might not yet be ready or receiving traffic.
- **Serving:** instances or workloads are actively processing production requests, messages, or tasks.

A release can deploy successfully yet not serve because readiness checks fail. An old instance can remain serving while new instances boot. A canary can serve 5% of traffic while most traffic still hits the prior version.

Therefore, release records must separate deployment intent from actual state. Pipeline manifests describe requested artifacts; runtime inventory, orchestrators, or telemetry reveal which artifacts run and whether they receive traffic.

| State | Required Evidence | Interpretation |
|---|---|---|
| Built | Build ID, source commit, artifact digest, build result | Eligible for release; does not prove deployment |
| Deployed | Deployment ID, environment, desired artifact, rollout status | Applied or currently being applied |
| Ready | Instance health/readiness and dependency checks | Capable of receiving traffic per readiness policy |
| Serving | Actual traffic or workload attached to instance/version | Actively processing production work |
| Draining | Instance stopped accepting new work while finishing in-flight tasks | Should not count as normal serving; keep monitoring until drain completes |
| Retired | Zero remaining traffic/workloads and removed from runtime inventory | Can be removed from active serving version lists after verification |

Never mark a release complete solely because the pipeline returned success. Confirm which version is serving in each relevant region, cluster, workload, or traffic group.

## 2. Identifying a Version with Traceable Identity

A string like `2.4.1` helps humans yet may fail to uniquely identify an artifact. Two builds can share a version if the pipeline permits rebuilding; container tags can also be overwritten if the registry does not enforce immutable tags.

Release records should combine these fields:

| Field | Purpose |
|---|---|
| Service name | Identifies the service or component |
| Application version | Product version, e.g., `2.4.1` |
| Artifact digest | Immutable identifier of the deployed image/package |
| Source commit | Source commit or revision that built the artifact |
| Build ID | Pipeline execution that produced the artifact |
| Release ID | Release or change record identifier |
| Environment | Production, staging, or corresponding environment |
| Region/cluster/namespace | Defines deployment scope |
| Workload/role | API, worker, scheduler, consumer, or specific component |
| Config revision | Applied configuration revision, containing no secrets |
| Schema version | Associated migration or schema version |
| Runtime/platform | Impacting runtime, base image, or platform |
| Deployed at | Timestamp when application started |
| Serving since | Timestamp confirmed receiving traffic or workloads |
| Rollout state | Pending, progressing, canary, completed, paused, rolled back |
| Owner/on-call | Team and person/shift responsible for monitoring |

For containers, record both image reference and digest. Tags aid quick reading; digests identify exact artifact content. For packages or VM images, use corresponding checksums, package versions, or image IDs.

Never store secrets, tokens, passwords, or sensitive configuration values in release records. Record only config revisions, secret references/versions if permitted, and non-sensitive metadata.

## 3. Sources of Truth for Serving Versions

No single source fits every platform. Define which source answers which question:

- **CI/CD release manifest:** which artifact was approved and intended for deployment by the pipeline.
- **Deployment controller/orchestrator:** desired state, rollout status, replicas, and applied revisions.
- **Runtime inventory:** actual running containers, processes, packages, or workloads.
- **Traffic telemetry:** which version actually receives requests or messages.
- **Artifact registry:** artifact digest, metadata, signatures, and origin.
- **Change/release record:** who approved, timestamp, scope, and change rationale.

A manifest in Git alone does not prove every instance runs the right version. A dashboard displaying only self-reported application version labels can also mislead if labels were not updated alongside the binary.

Reconcile at least two layers of evidence:

1. Desired deployment state: which artifact the system intends to deploy.
2. Actual runtime state: which digest/version instances actually run.
3. Serving evidence: whether traffic or workloads flow through those instances.

When sources disagree, record an `unknown` or `drift` state for investigation. Never cherry-pick the most convenient source and assume the entire environment matches.

## 4. Recording Versions by Deployment Scope

A production service can comprise multiple workloads:

- API deployment.
- Background worker.
- Scheduler or cron job.
- Message consumer.
- Migration job.
- Admin or internal tools.
- Sidecar, agent, or integration adapter.

Do not record only a single service-level version if components have independent release lifecycles. Release inventory must show which component runs which version.

Depending on architecture, recording scope can include:

- Environment and region.
- Cluster, namespace, or node pool.
- Deployment, StatefulSet, VM group, or task group.
- Replica/instance identity.
- Workload role and traffic class.
- Tenant or ring for segmented rollouts.

In multi-region systems, distinguish rollout completion in one region from global rollout completion. For canaries, record traffic percentages or user cohorts routed to the new version. For workers, record consumer groups and worker counts per version.

A service-level record should aggregate cleanly into a detailed table by workload and region. Writing only `production = 2.4.1` while a critical worker still runs `2.3.8` leaves on-call responders without enough context to diagnose faults or decide rollbacks.

## 5. Release Manifests and Deployment Records

A release manifest is a structured document describing the contents and scope of a release. It links artifacts, environments, configurations, schemas, owners, and monitoring plans.

Illustrative example:

~~~yaml
release:
  id: rel-2026-12-01-042
  service: order-api
  application_version: 2.4.1
  source_commit: 8f31a2c
  build_id: pipeline-18452
  artifact:
    image: registry.example.internal/order-api
    digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
  target:
    environment: production
    regions:
      - ap-southeast-1
    workloads:
      - order-api
      - order-worker
  compatibility:
    schema_version: 0187
    config_revision: order-prod-r42
  rollout:
    strategy: canary
    initial_traffic_percent: 5
    observation_window_minutes: 30
  ownership:
    service_team: commerce-platform
    release_owner: oncall-commerce
    observer: primary-release-observer
    escalation: commerce-oncall
~~~

Values merely illustrate structure. In real deployments, never use placeholder people or teams; pull owners and on-call routes from organizationally verified service profiles or shift-management systems.

Manifests should not be overwritten on every deploy. Retain release IDs and event histories to trace:

- Who requested and approved the release.
- Which artifact was selected.
- When rollout started and ended.
- When each region/workload transitioned states.
- Who confirmed the start of the observation window.
- Which alerts or guardrails triggered.
- Whether pauses, retries, rollbacks, or roll-forwards occurred.
- Who closed monitoring and accepted handover.

## 6. Distinguishing Service Owner, Release Owner, and Release Observer

Multiple roles can participate in a service's release. Separate responsibilities so everyone does not assume someone else is watching.

| Role | Primary Responsibility |
|---|---|
| Service Owner | Long-term accountability for service quality, risk, and operations |
| Release Owner | Coordinates release, checks start preconditions, decides progression, aligns teams |
| Release Observer | Monitors SLIs, dashboards, alerts, and version behavior during the observation window |
| On-Call Responder | Receives and handles shift alerts, investigates incidents, executes runbooks |
| Change Approver | Approves changes per authority and change management workflows |
| Dependency Owner | Supports when incidents or changes touch dependencies owned by their team |
| Incident Commander | Coordinates response when an event escalates into a centrally led incident |

In small teams, one person may hold several roles, yet records must clearly state which role they are acting in. Release Owner does not automatically equate to 24/7 on-call responder after the release ends.

### Monitoring Owners Must Be Explicitly Assigned

Ownership records should specify:

- Team/service owner.
- Primary observer or release owner during monitoring.
- Backup observer if the primary is unavailable.
- Post-observation on-call rotation or escalation route.
- Start and end times of accountability.
- Alert channels and contact details.
- Who holds authority to pause, roll back, or request support.

Naming only a single individual without a backup or after-hours route risks leaving releases unmonitored if that person steps away. Naming only a generic team without a rotation or alert queue can likewise leave accountability orphaned.

## 7. Defining Post-Release Observation Windows

An observation window is the intentional duration a release is monitored after starting to serve production traffic or workloads. Duration should reflect service characteristics and change risk.

Factors to consider:

- Traffic arrival rate and sufficient sample volume for evaluation.
- Business cycles, such as hourly batches or end-of-day settlements.
- Frequency of background jobs and message consumption.
- Downstream data or outcome latency.
- Peak hours, traffic bursts, or special load windows.
- Severity of schema, dependency, or security changes.
- Time needed to detect rare bugs or cumulative states.

A low-risk UI release may warrant a shorter observation window than a release altering payments, migrations, or queue processing. Still, durations should not rest purely on gut feel. Define exit criteria based on sample volume, business cycles, and guardrails.

### Observation Windows Need Exit Criteria

Do not end monitoring merely because 30 minutes elapsed. Check:

- Has representative traffic or workload volume arrived?
- Are error rates, latency, and saturation stable?
- Do critical business metrics pass?
- Have background jobs, queues, and downstream systems cleared related backlogs?
- Are any open alerts or unexplained errors remaining?
- Have all regions and workloads reached expected states?
- Do remaining action items have owners and due dates?

If traffic is too low to evaluate, extend the observation window or add synthetic tests and supplemental evidence. Never declare a release stable based on a period of zero requests.

## 8. Monitoring SLIs and Business Metrics by Version

When multiple versions serve simultaneously, service-level metrics can mask regressions isolated to the new version. Segment measurements by release/version within acceptable cardinality bounds.

Signals to track:

- Request rate, success rate, and error rate by version.
- p50, p95, p99 latency by route or operation group.
- Timeouts, retries, and dependency failures.
- CPU, memory, throttling, connection pools, and queue saturation.
- Readiness, restarts, crash loops, and serving instance counts.
- Consumer lag, dead-letters, and job completions.
- Business metrics like order completion, payment success, login success, or data freshness.
- Config/schema mismatches and unsupported event versions.

Compare the new version against baselines or prior versions under equivalent conditions. Distinguish release regressions from changes in traffic mix, regions, dependencies, or business campaigns.

### Cardinality-Controlled Metric Labels

Stable labels like service, environment, region, version, and release ID can be used when value counts stay bounded. Never put user IDs, request IDs, raw commit messages, or unbounded free-form strings into metric labels.

Instance IDs, pod names, or trace IDs fit logs/traces or detailed inventory better. For aggregate metrics, restrict segmentation dimensions to control costs and avoid overloading monitoring systems.

### Reconciling Serving Versions

Dashboards should display:

- Desired version per deployment controller.
- Actual version/digest per runtime inventory.
- Count of ready and serving instances per version.
- Traffic share per version or ring.
- Instances still running the old version.
- Deployed instances not yet ready.
- Draining or un-updated workloads.

If desired state is `2.4.1` while runtime still contains `2.3.8` instances, verify whether those instances still accept traffic and fall within the permitted rollout window.

## 9. Tracking Rollout Progress and Version Skew

Version skew is the coexistence of multiple versions. It can be acceptable temporarily, yet requires clear limits.

Release plans should stipulate:

- Which version pairs may coexist.
- Maximum instances or traffic permitted on the old version.
- Maximum allowed duration to complete rollout.
- Which consumers/workers must upgrade before producers.
- When the old version must drain.
- Conditions halting rollout if version skew persists too long.

Not every workload must share an identical absolute version. An API and worker can release independently if contracts are compatible. What matters is knowing which combinations are supported and which require action.

A version skew report may include:

| Workload | Serving Version | Share/Instances | Status | Action |
|---|---|---|---|---|
| API | 2.4.1 | 90% traffic | Canary/expanding | Continue monitoring |
| API | 2.3.8 | 10% traffic | Previous version | Drain per rollout plan |
| Worker | 2.3.8 | 4 workers | Not yet upgraded | Await consumer compatibility confirmation |
| Scheduler | 2.4.1 | 1 instance | Ready | Monitor next job run |

This is an illustrative example. Actual percentages must derive from deployment and telemetry data. Never infer traffic share solely from replica counts if load balancers distribute unevenly.

## 10. Assigning Responsibilities Across Release Phases

Ownership must attach to specific milestones and states.

### Before Rollout

The Release Owner confirms:

- Release manifest and artifact digest.
- Service Owner, observer, backup observer, and on-call route.
- Compatibility matrix and dependency readiness.
- Dashboards, alerts, runbooks, and synthetic checks.
- Observation window and exit criteria.
- Who holds authority to pause/roll back or pivot to roll-forward.

### During Rollout

The Release Observer monitors:

- Serving version and traffic share.
- SLIs/SLOs, business metrics, and dependency health.
- Error logs, traces, and version-specific alerts.
- Version skew and unready workloads.
- Impact by region, tenant, or ring.

The Release Owner coordinates decisions:

- Continue expanding rollout.
- Pause to investigate.
- Roll back if the old version remains compatible.
- Roll forward if rollback is unsafe.
- Trigger the incident process if impact exceeds release scope.

### After Rollout

The Observer confirms exit criteria and logs outcomes. The Service Owner or on-call rotation assumes monitoring of ongoing alerts after the observation window closes. Action items require owners, due dates, and priorities.

Never end ownership with a single "deploy done" line. Require explicit handover confirmation so everyone knows who owns operations from that moment onward.

## 11. Sample RACI for Release Monitoring

RACI distinguishes Responsible (executes), Accountable (final owner), Consulted, and Informed.

| Activity | Service Owner | Release Owner | Observer | On-Call | Change Approver |
|---|---|---|---|---|---|
| Define risks and SLIs | A | C | C | C | I |
| Prepare release manifest | C | A/R | I | I | I |
| Confirm dashboards and alerts | A | C | R | C | I |
| Monitor rollout | I | A | R | C | I |
| Pause rollout | C | A/R | R (under delegated authority) | C | I |
| Decide rollback/roll-forward | A or delegate | R | C | C | C |
| Handle incident | C | C | R or C | R | I |
| Post-observation handover | A | R | R | R | I |

Adapt RACI to organizational structure and actual permissions. Never assign rollback authority to an Observer whose mandate is strictly monitoring without production change permissions.

## 12. Alerts Must Reach the Right People

Alerts must bind to services and impact severity. Version/release details help responders scope faults, though personal names should never be hardcoded into alert rules.

A well-crafted alert should include:

- Service, environment, region, and workload.
- Associated version/release ID if identifiable.
- Violated SLI or signal and start timestamp.
- Impact scope and affected instance/traffic counts.
- Relevant dashboards and traces/logs.
- Runbook or initial investigation steps.
- On-call/escalation route configured through the paging system.

Route alerts to primary on-call or team rotations. While a release is in its observation window, add the observer to monitoring channels or notifications per workflow. Once the window closes, alerts return to standard operational routing.

Avoid sending alerts solely into unowned chat rooms. Also avoid blasting every alert to the entire organization; that dilutes responsiveness and causes alert fatigue.

## 13. Recording Release History and Audit Trails

Release history answers who deployed what, when, where, and with what outcome. It serves as vital evidence when investigating regressions or auditing changes.

A release event should store:

- Release ID and change ticket.
- Service and environment scope.
- Artifact version, digest, and source commit.
- Requester, approver, and executor.
- Start, stage transition, and completion timestamps.
- Deployment controller revision.
- Serving status by region/workload.
- Observation outcomes and guardrails.
- Pause, retry, rollback, or roll-forward events.
- Handover giver and recipient.
- Action items, owners, and due dates.

Audit trails must resist tampering outside workflow controls and maintain suitable retention. When updating a release record's status, append state-change events rather than overwriting only the final state.

Release histories must exclude secrets, tokens, or sensitive production payloads. When linking logs or incidents, use IDs and internal access-controlled URLs.

## 14. Example: Monitoring a Canary for Order API

Order API release `2.4.1` deploys to production. Image digest and commit are approved. The canary receives 5% traffic in the first region; version `2.3.8` serves the remainder.

Prior to rollout, the Release Owner designates an observer for the first 45 minutes and confirms commerce on-call as the escalation route afterward. Dashboards display request rate, p95 latency, error rate, payment success, dependency timeouts, and serving versions by release.

Within the first 10 minutes, canary error rates climb from 0.2% to 2.1%, clustered on calls to Payment API. The observer logs release ID, version, region, sample traces, and start timestamp. The Release Owner pauses traffic expansion and coordinates investigation with the Payment Owner.

If the fault is identified as a code regression while schemas/configs stay compatible with the old version, the Release Owner can decide to roll back under approved authority. If data has already been written in a new format old code cannot read, the team must evaluate roll-forward or an adapter instead of blindly rolling back.

After remediation, the observer confirms traffic reverted to stability, payment success recovered, and no new instances receive traffic. Release history records the decision, executor, final serving artifact, and action items. The Service Owner accepts handover of remaining items.

## 15. Handover of Responsibilities After Observation Window

A release may be stable yet still carry follow-up monitoring items such as backlogs, rare faults, dependency issues, or action items. Handovers must clarify:

- Final serving versions per workload/region.
- Remaining old versions and rationale.
- SLIs/business metrics during the observation window.
- Fired alerts and how they were handled.
- Related incident or change records.
- Open action items, owners, and due dates.
- Active risks/exceptions.
- Runbooks or dashboards needing updates.
- Post-release accountable person/team.
- Effective handover timestamp.

The handover recipient must acknowledge receipt. Without an acknowledging recipient or active on-call route, the release is not operationally complete.

## 16. Handling Undetermined Serving Versions

Instances might fail to emit telemetry, agents might malfunction, version labels might be wrong, or runtime inventory might lag. In those moments, serving version status is incomplete.

Actions to take:

1. Identify the unobservable scope: instances, regions, workers, or traffic classes.
2. Reconcile the deployment controller against runtime/container inventory.
3. Inspect image digests or binary metadata directly from workloads.
4. Check traffic/access logs to determine whether instances accept requests.
5. Record an `unknown` status and assign an investigation owner.
6. Never declare rollout complete until critical scope is verified or formally risk-accepted.

Do not assign versions based on desired tags without verifying actual digests. If version telemetry is broken, fix instrumentation and mark the timeframe where data is unreliable.

## 17. Pre-Production Checklist for Version Recording and Ownership

1. Release ID and manifest bound to an approved artifact exist.
2. Application version, digest/checksum, source commit, and build ID recorded.
3. Schema version, config revision, and relevant runtime/platform recorded.
4. Scope recorded across environment, region, cluster, workload, and tenant/ring if applicable.
5. Built, deployed, ready, serving, draining, and retired states distinguished.
6. Data sources verify desired state, actual runtime state, and serving traffic.
7. Dashboards display instance counts and traffic share per version.
8. Version skew and maximum retention duration for old versions controlled.
9. Metrics/traces/logs carry release/version metadata with bounded cardinality.
10. Service Owner, Release Owner, primary observer, and backup designated.
11. On-call rotation, escalation route, and pause/rollback authorities defined.
12. Observation window defines duration, traffic sample, and exit criteria.
13. Alerts carry service, version/release context, dashboards, runbooks, and routing.
14. Release history stores approvals, deployment events, observation outcomes, and decisions.
15. Post-release handover specifies recipient, effective time, and action items.
16. Unknown states or telemetry gaps have owners and prevent marking rollout complete.

Recording serving versions ensures the team knows exactly which artifact handles production work. Binding every release to monitoring owners, on-call routes, and handover criteria guarantees alerts reach accountable responders, rollout decisions have clear authority, and operational state remains traceable post-release.
