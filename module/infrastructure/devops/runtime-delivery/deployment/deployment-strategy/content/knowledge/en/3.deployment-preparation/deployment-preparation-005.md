# Establishing Criteria to Start, Pause, Abort, and Complete Deployment

> **Lesson Scope:** Deployment preparation in the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module. This lesson defines the Go, Pause, Abort, and Complete criteria for releases using Recreate, Rolling Update, Blue-Green, or Canary on Kubernetes and cloud platforms. The focus is on making decisions grounded in system health, traffic, resources, data compatibility, and rollback capability.

## 1. Why Do We Need Release Criteria?

A successful deploy command only indicates that the control plane accepted a change. It does not prove that the new version processes requests correctly, data remains uncorrupted, latency meets SLOs, or users were migrated safely to the new version.

Every release needs four pre-defined decisions:

- **START / GO:** Are all conditions met to begin changing production?
- **PAUSE / HOLD:** Should progress pause to preserve current state and gather more evidence?
- **ABORT:** Are signals severe enough to halt the release and execute rollback or a pre-defined mitigation plan?
- **COMPLETE:** Is there enough evidence to confirm the release is stable, hand off operations, and decommission old-version resources?

Without defining these criteria beforehand, deployment teams tend to make emotional decisions: pushing ahead because they are already halfway through, rolling back prematurely over a noisy alert, or deleting the old version before knowing whether the new one is truly stable.

A solid policy answers **who decides, based on which signals, within what time window, what the next action is, and who verifies the outcome**.

## 2. Release Lifecycle Model

A release can be structured as sequential control gates:

~~~text
PLAN
  |
  v
PRE-FLIGHT ── missing conditions ──> NO-GO
  |
  v
START / GO
  |
  v
DEPLOY + SMOKE TEST
  |
  v
OBSERVE
  |             \
  |              \ anomalous signal
  |               v
  |             PAUSE / HOLD
  |               |       \
  |         understood     \ severe failure
  |          and safe       v
  |               |        ABORT
  |               v          |
  |             RESUME       v
  |               |       ROLLBACK / MITIGATE
  |               v          |
  +----------> OBSERVE <------+
                  |
           criteria met
                  v
              COMPLETE
                  |
                  v
           CLOSE / HANDOFF
~~~

These states describe operational decisions, not necessarily the literal state names of a specific tool. Argo Rollouts, Flagger, CI/CD systems, cloud deployment services, or manual runbooks may use different terminology and representations.

### Distinguishing the Four Decisions

| Decision | Purpose | Typical Action | Condition to Proceed |
| --- | --- | --- | --- |
| **START / GO** | Authorize the change to begin | Open deployment gate, apply manifests, or start traffic shift | All mandatory gates PASS and an accountable owner is assigned |
| **PAUSE / HOLD** | Hold progress to investigate or await more data | Stop increasing traffic, pause rollout, retain old version | Root cause understood, signals back within acceptable range, or another safe decision made |
| **ABORT** | Terminate the release because risk exceeds threshold | Pull traffic off the new version, roll back the app, or apply mitigation | Service stability verified and data/impact controlled |
| **COMPLETE** | Confirm the release achieved its goals | Shift 100% traffic, close release, hand off, and clean up resources per plan | Sufficient observation time passed, SLOs met, post-deploy tasks done |

**Pause is not abort.** Pause holds the current state for deeper evaluation; abort terminates the release and triggers the recovery plan. **Complete also does not mean the deploy command finished**: traffic, data, background jobs, alerts, and the rollback retention window must still be verified.

## 3. Establishing START / GO Criteria

Before starting, prove that both the release package and the target environment are ready. Checks can be grouped into the following gates.

### 3.1. Scope and Decision Authority

- Clear release ID, service, environment, source version, and target version.
- Assigned change owner, operations observer, and authority to pause/abort.
- Deployment window aligned with business schedules, maintenance calendars, and support availability.
- Identified systems, APIs, jobs, consumers, tenants, or regions that could be affected.
- Related changes coordinated in order; no concurrent deploy altering baselines or schemas unexpectedly.

### 3.2. Artifact and Configuration

- Image/package built from an approved commit, bearing an immutable version or digest.
- Artifact downloadable from the production registry/repository; access, signatures, and provenance verified per organizational policy.
- Configurations, secrets, environment variables, certificates, and feature flags confirmed for the target environment.
- Manifests or deployment definitions reviewed; selectors, namespaces, ports, service accounts, resource requests/limits, and policies are valid.
- Previous artifact version and matching configuration available for recovery; never rely on mutable tags like \`latest\` to identify the rollback version.

### 3.3. Environment Health and Capacity

- Cluster/node pools, quotas, IPs, storage, registry, and network are operating normally.
- Sufficient CPU, memory, Pod capacity, and quotas exist for the coexisting-versions phase.
- Autoscalers, scheduling, topology spread, affinity/anti-affinity, and availability zones accommodate the rollout configuration.
- Databases, caches, queues, DNS, service discovery, and dependent services are in an acceptable state.
- No ongoing incidents or infrastructure changes elevating risk beyond acceptable limits.

In particular, capacity must be calculated for **peak transition load**, not just post-deployment steady state. Rolling Update with surge, Blue-Green, and Canary can all require running multiple versions simultaneously.

### 3.4. Application and Data Compatibility

- v1 and v2 can coexist during rollout if the strategy creates a parallel-execution phase.
- API contracts, event schemas, message formats, cache keys, sessions, and access permissions remain compatible with existing producers/consumers.
- Database migrations are compatible: the running version does not break when the schema expands.
- Backfills, dual-writes, or data conversions have a plan, metrics, load throttling, and safe re-run handling.
- Irreversible migrations and the point of no return for rolling back to the old application are clearly identified.

**The data gate is mandatory.** Never START if rollback is documented as a simple image revert while the migration would prevent the old version from reading newly written data.

### 3.5. Health Checks and Graceful Shutdown

- Readiness reflects real request-serving capability; unready Pods must not receive traffic.
- Liveness is not overly sensitive to brief dependency hiccups causing cascading restarts.
- Startup probes allow slow initialization within expected bounds.
- Application handles SIGTERM, stops accepting new work, drains in-flight requests, and exits within the grace period.
- Smoke tests and synthetic checks have exact endpoints, test data, and expected outcomes defined.

### 3.6. Observability and Intervention Capability

- Dashboards filter by version, traffic group, environment, or cohort.
- Metrics exist for request rate, error rate, latency, saturation, restarts, readiness, queue lag, and business KPIs.
- Alerts and alert recipients are active; log/metric/trace ingestion delay fits the observation window.
- Commands or actions exist to pause, switch traffic back to the old version, roll back, and verify post-rollback state.
- Operators hold required permissions and have verified cluster/cloud access paths.

### 3.7. Backup and Recovery

- Backups follow policy with known timestamp, scope, and retention.
- For critical data, restore capability has been verified or a rehearsed recovery procedure exists.
- Clear understanding of whether application rollback requires DB restore, event replay, or transaction compensation.
- RPO/RTO bounds match service requirements.

An untested backup is merely an assumption. If release safety relies on data recovery, concrete evidence of that recovery procedure is required.

### Sample Go / No-Go Table

| Gate | Required Evidence | GO Condition | When Unmet |
| --- | --- | --- | --- |
| Scope | Release ID, commit, owner, schedule | Complete and confirmed | NO-GO |
| Artifact | Image digest, registry access, provenance | Exact approved artifact | NO-GO |
| Infrastructure | Capacity, quotas, cluster health | Sufficient capacity for peak rollout | NO-GO or approved scope reduction |
| Data | Migration plan, compatibility matrix | v1/v2 compatible across phases | NO-GO |
| Health | Probes, smoke tests, shutdown | Verified with expected outcomes | NO-GO |
| Observability | Dashboards, alerts, owner | Version-level impact visible | NO-GO |
| Rollback | Artifact, routes, runbook, action permissions | Viable recovery path exists | NO-GO |
| Coordination | Decision maker, comms, timing | On-call coverage present with clear roles | NO-GO |

Not every gate needs the same type of evidence. For instance, image digest checks can be automated in CI; data compatibility and acceptable downtime usually require service-owner review.

## 4. Defining Observation Thresholds Before START

Thresholds are only meaningful when defined before the release. Never look at a dashboard after an error happens and pick a number afterward to justify continuing or rolling back.

### 4.1. Baseline and SLIs

The baseline is the service's normal behavior prior to release, sampled over a representative period under comparable load. At minimum, capture:

- **Availability / success rate:** proportion of successful requests or transactions.
- **Latency:** p50, p95, p99 for critical endpoints.
- **Traffic:** request rate, session count, transaction count, and distribution by region/cohort.
- **Errors:** HTTP 5xx, timeouts, retries, business errors, and dependency errors.
- **Saturation:** CPU, memory, connection pools, thread pools, queue lag, I/O.
- **Health:** Pod Ready/Available, restarts, OOMKilled, probe failures, and scheduling.

If the service has low traffic, percentages can swing wildly across just a few requests. Set minimum sample thresholds, synthetic checks, business checks, or longer observation windows. Never declare a release safe simply because zero errors appeared in a tiny sample.

### 4.2. Distinguishing Technical Signals from Business Signals

An API can return HTTP 200 while still creating orders in an invalid state. A worker may report zero HTTP errors while queue lag climbs steadily. Therefore, monitor both:

| Layer | Example Signals | Question |
| --- | --- | --- |
| Infrastructure | CPU, memory, disk, network, Pod scheduling | Is the new version exhausting environment resources? |
| Application | 5xx, exceptions, timeouts, latency, restarts | Are requests being handled reliably? |
| Dependencies | DB connections, cache hits, queue lag, downstream errors | Is the new version pressuring other systems? |
| Business | Successful payments, valid orders, logins, event processing | Are users receiving accurate outcomes? |
| Security | Unusual access denied errors, excessive privileges, secret/cert errors | Did the release introduce vulnerabilities or permission violations? |

### 4.3. Illustrative Threshold Examples

The table below provides **examples for crafting policy**, not universal default thresholds for every service. Teams must tune thresholds to their SLOs, baselines, traffic, criticality, and measurement noise.

| Metric | Example Warning / HOLD Condition | Example ABORT Condition |
| --- | --- | --- |
| v2 error rate | Significantly above baseline for 3–5 minutes with sufficient requests | Exceeds defined critical error limit or breaches SLO |
| p95 latency | Roughly 20% above baseline over an observation window | Continuously breaches SLO limit or causes widespread timeouts |
| Readiness | Subset of Pods unready or rollout slower than expected | Zero healthy backends, continuous Pod restarts, or rollout completely stalled |
| Resources | Rapid CPU/memory climb with low remaining headroom | OOM, saturation, or impact to critical workloads |
| DB/queue | Rising connection pool usage, lock waits, or queue lag | Data loss, duplicate side effects, queue unconsumable |
| Business | Drop in success metrics requiring investigation | Corrupted transactions, lost orders, wrong charges, or corrupted data |
| Security | Alert requiring verification | Secret exposure, authorization bypass, or unauthorized access |

When defining thresholds, specify **metric, comparison operator, time window, minimum sample size, version scope, and action**. For instance, "high error rate" is too vague; "v2 HTTP 5xx rate exceeds 2% over 5 minutes across at least 500 requests while stable remains under 0.5%" works as a concrete rule if tailored to the service. Numbers in examples only illustrate phrasing.

For critical failures such as data corruption, security breaches, or duplicate payments, never wait out a 5-minute window before stopping. Immediate stop conditions must be defined.

## 5. PAUSE / HOLD Criteria

Pause is used when progress needs more information or current conditions are not trustworthy enough to expand scope further. The goal is to hold the system in a controllable state.

### When to PAUSE?

- Metrics begin deviating from baseline, but sample size is insufficient to confirm a trend.
- Dashboards or telemetry pipelines are delayed, dropping data, or failing to separate versions.
- New Pods haven't reached Ready within the expected time, without signs of widespread impact.
- Capacity is nearing limits and the autoscaler hasn't caught up yet.
- A dependency shows elevated latency and it is unclear whether the release caused it.
- Canary just reached a traffic step and hasn't completed its soak duration.
- An alert requires verification, without enough evidence yet to mandate an abort.

### Actions When PAUSED

1. Freeze the current traffic ratio; do not expose additional users or tenants to the new version.
2. During Rolling Update, pause the rollout via tool controls; during Blue-Green, do not switch routes or hold current routing; during Canary, keep weights unchanged.
3. Record timestamp, revision, traffic split, Pod counts, metrics, and related alerts.
4. Assign investigators across application, infrastructure, data, or dependencies.
5. Set a review deadline and define the exact evidence required to resume or abort.

Pausing does not freeze every activity. In-flight requests, starting Pods, migrations, or background jobs may continue running. Verify the exact behavior of your tools and applications.

### RESUME Conditions

Resume only when:

- The root cause is identified or risk is contained.
- Metrics return within acceptable bounds or an approved mitigation is in place.
- Sufficient samples and observation time have elapsed per policy.
- The stable version remains healthy and the rollback path remains viable.
- The decision maker confirms the next step, traffic share, and observation window.

If the cause remains unknown, never raise traffic just because an alert briefly cleared. Confirm the signal does not recur and isn't masking underlying data errors.

## 6. ABORT Criteria and Choosing a Recovery Path

Abort triggers when continuing the release risks pushing impact past acceptable limits. This decision must link directly to a prepared runbook, an accountable owner, and post-recovery verification.

### 6.1. Signals That Warrant Immediate ABORT

- Data is written incorrectly, lost, duplicated, or inconsistent.
- Financial transactions or side-effecting tasks execute incorrectly.
- Access control vulnerabilities, secret leaks, or critical security issues are detected.
- Zero healthy backends remain or widespread user errors breach thresholds.
- The new version crashes shared dependencies, exhausts connection pools, or triggers cascading saturation.
- A migration breaks the old version with no safe compatibility path.
- The release cannot be observed or controlled while exposure continues growing.

### 6.2. ABORT Procedure

1. **Halt expansion:** stop promotion, hold or cut traffic per strategy.
2. **Protect the service:** route new requests back to the stable version if possible; disable identified faulty feature flags or code paths.
3. **Preserve evidence:** capture revisions, events, logs, traces, metrics, migration versions, and detection timestamps.
4. **Restore application:** revert to the known-good artifact/configuration, switch routes, or undo the rollout.
5. **Assess data:** identify data written by the new version; execute compensation, replay, restore, or an approved forward fix.
6. **Verify:** check health, real requests, business metrics, queues, and dependencies.
7. **Notify and document:** update release status, incident owner, impact, and follow-up decisions.

### 6.3. Rollback or Forward Fix?

| Situation | Recovery Option to Evaluate | Rationale |
| --- | --- | --- |
| v2 code bug, schema still compatible with v1 | Application rollback | Safe to revert to the stable artifact |
| v2 bug, but data already written in new format | Check compatibility; conditional rollback or forward fix | Reverting image may cause v1 to misread data |
| Destructive migration already ran | Forward fix or controlled data restore | Cannot assume old schema still exists |
| Bug caused by config/feature flag | Restore configuration or toggle flag off | Reduces impact quickly without changing images |
| External dependency failing | Pause or shed load, coordinate dependency recovery | Rolling back the app may not address the root cause |
| Security vulnerability | Stop affected flow, revoke secrets/permissions, and ship fix | Rollback may revert to an equally vulnerable version |

Application rollback does not automatically reverse database migrations, emitted messages, sent emails, processed payments, written files, or external system side effects. Before running an undo command, know precisely what it reverts and what it leaves untouched.

## 7. COMPLETE Criteria

A release is marked complete only with evidence across deployment, traffic, application, and business layers.

### 7.1. Technical Conditions

- Desired replicas reached; new Pods/instances are Ready and Available per policy.
- No stalled rollouts, image pull errors, crash loops, or abnormal restarts.
- Services, EndpointSlices, Ingress/Gateway, or cloud target groups point to intended backends.
- Actual traffic matches the target share, typically 100% for a full release.
- In-flight requests on old backends drained per policy; no lingering connections or jobs requiring retention unexpectedly.
- Technical metrics remain stable throughout the post-100% soak window.

### 7.2. Business and Data Conditions

- Smoke tests and representative transactions succeed.
- No signs of missing, duplicate, or corrupted data; critical reconciliations pass.
- Queue lag, scheduled jobs, consumers, and background tasks operate normally.
- Migrations/backfills completed per phase; consumers are compatible with zero serialization errors.
- Feature flags, caches, and sessions match planned state; no undocumented temporary workarounds remain.

### 7.3. Operational Conditions

- Dashboards and alerts handed over to the owning team.
- Runbooks reflect the new version, changes, thresholds, recovery steps, and contacts.
- Release ID, timestamps, traffic ratios, soak duration, decisions, and incidents recorded.
- Old resources decommissioned only after the rollback retention window closes and data compatibility is confirmed.
- Remaining open alerts have assigned owners and remediation timelines.

### 7.4. Post-100% Soak Window

Soak is the continued observation period after 100% of traffic has shifted to the new version. Duration depends on traffic volume, business cycles, criticality, and latency to defect manifestation.

Examples:

- High-traffic APIs may use a shorter window once request volume is sufficient and covers peak load.
- Hourly batch processors must wait through at least one representative batch cycle.
- Payment systems must observe settlement steps and transaction reconciliation.
- Daily or periodic jobs may require extended monitoring or a follow-up release gate after the cycle runs.

Never impose one fixed duration on every service type. If an important cycle hasn't run yet, the release can be marked **deployed but under observation** per internal convention rather than fully complete.

## 8. Adapting Gates to Deployment Strategies

The four strategies—Recreate, Rolling Update, Blue-Green, and Canary—have distinct control points. The general criteria above still apply, but specific evidence and actions must fit how versions swap and traffic shifts.

### 8.1. Recreate

**Before START**

- Downtime approved or maintenance window scheduled.
- Users and dependent systems notified as needed.
- Estimated time for stop, startup, readiness, and smoke testing.
- Old artifact, old configuration, and data recovery ready.
- Confirmed no critical requests or jobs will be dropped mid-flight when stopping the old version.

**During Deployment**

- Track duration with zero healthy backends.
- Do not reopen traffic until the new version is Ready and smoke tests pass.
- If startup exceeds limits, keep traffic in maintenance mode and evaluate rollback.

**ABORT / Recovery**

- Redeploy the old version if data-compatible.
- Verify Service has healthy endpoints and real requests succeed.
- Accept that rollback itself will introduce another downtime window.

**COMPLETE**

- New backend serves stably, traffic reopened, and business checks pass.

### 8.2. Rolling Update

**Before START**

- Lock `replicas`, `maxSurge`, `maxUnavailable`, `minReadySeconds`, and `progressDeadlineSeconds`.
- Capacity sufficient for surge Pods; quotas and scheduling verified.
- v1/v2 compatibility confirmed for coexistence.
- Probes, graceful termination, and drain duration tested.

**During Deployment**

- Watch Ready/Available Pod counts and old vs. new Pod counts.
- Inspect error rate and latency per version if supported by telemetry.
- Hold the rollout when readiness or metrics are anomalous; never push on solely because the controller keeps creating Pods.
- Define when conditions allow advancing to the next batch of Pods.

**ABORT / Recovery**

- Stop rollout expansion; revert via verified revision/manifest to the old version if data is compatible.
- Monitor rollback progress until old Pods are Ready and metrics recover.
- Note that Deployments can report `ProgressDeadlineExceeded` yet **do not auto-roll back** merely for exceeding `progressDeadlineSeconds`.

**COMPLETE**

- All target replicas Available, no stray old Pods remaining, traffic stable, and metrics within thresholds.

### 8.3. Blue-Green

**Before START**

- Blue serves healthily; Green provisioned with accurate configuration, secrets, networking, and dependencies.
- Sufficient resources for both environments to coexist.
- Smoke and synthetic tests can reach Green prior to traffic cutover.
- Handling of sessions, caches, connections, background jobs, and side effects defined to avoid duplicate execution.
- Blue retained long enough with compatible data in case route switchback is required.

**During Deployment**

- Shift traffic only once Green is Ready and tests pass.
- Post-cutover, verify endpoints/target groups and real requests.
- Observe connection draining, DNS/caches if applicable, error rates, and business metrics.
- Partial traffic shifting may be performed first if the routing layer supports it; that is an added control step, not an automatic property of Blue-Green.

**ABORT / Recovery**

- Switch route back to Blue while Blue remains healthy and data-compatible.
- Confirm new requests reach Blue; handle lingering connections on Green.
- Do not delete Green/Blue before evaluating background tasks and written data.

**COMPLETE**

- Green handles full load, passes soak, and decommissioning Blue is approved separately per rollback retention policy.

### 8.4. Canary

**Before START**

- Routing supports weighted traffic or explicit cohort targeting.
- Metrics separate Canary from Stable; sample sizes sufficient for comparison.
- Traffic ramp steps defined—for example 5% → 20% → 50% → 100%—with soak windows and guardrails per step.
- Sticky sessions, connection reuse, tenant distribution, and Canary capacity accounted for.
- Action ready to set Canary to 0% or route all traffic to Stable.

**During Deployment**

- Increase weights only when the current step satisfies guardrails.
- Hold weight if sample size is insufficient or metrics are unstable.
- Pause to investigate; abort if severe thresholds breach.
- Monitor both technical errors and business metrics specifically for the Canary cohort.

**ABORT / Recovery**

- Set Canary weight to 0 or remove the cohort from the new version.
- Confirm new requests stop hitting Canary; drain open requests and handle side effects.
- Reconcile written data before scaling down Canary.

**COMPLETE**

- Canary promoted to 100%, new version passes soak, and Stable retained or released per rollback retention policy.

### Quick Comparison Table

| Gate | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| Downtime condition | Maintenance/downtime window accepted | Aims to maintain available backends | Aims for fast route cutover | Aims to minimize blast radius |
| Peak capacity | May be lower without concurrent run | Requires surge per configuration | Often high due to two environments | Scales with Canary and Stable Pods |
| v1/v2 compatibility | Important for rollback or shared data | Mandatory during concurrent run | Mandatory if sharing DB/state | Mandatory during shared traffic |
| Pre-traffic evidence | New Pods Ready, smoke tests | Readiness and rollout health | Green tests pass, Blue healthy | Weighted routes, version-split metrics |
| Pause | Keep traffic closed/maintenance | Pause rollout | Hold route on Blue or current state | Hold current traffic weight |
| Abort | Hold traffic closed, rebuild v1 | Roll back revision/manifest | Switch route back to Blue | Set Canary traffic to 0 |
| Complete | Service reopened stably | New replicas Available | Green serves traffic and passes soak | Promoted to 100% and passes soak |

## 9. Applying to Kubernetes

Kubernetes provides status and commands to observe Deployments, yet Go/Pause/Abort/Complete decisions still require team policies or properly configured deployment controllers.

### 9.1. Pre-Deployment Checks

~~~bash
# Check namespace status and application resources
kubectl -n production get deployment,replicaset,pod,service
kubectl -n production get endpointslices

# View Deployment details and progression conditions
kubectl -n production describe deployment checkout

# Check current image and rollout revisions
kubectl -n production get deployment checkout \
  -o jsonpath='{.spec.template.spec.containers[*].image}{"\n"}'
kubectl -n production rollout history deployment/checkout

# View recent events for scheduling, image pull, or probe errors
kubectl -n production get events --sort-by=.lastTimestamp
~~~

These commands are a starting point only. Supplement them with quota, node capacity, PVC, ingress/gateway, dependency, and environment-specific dashboard checks.

### 9.2. Observing Rollout

~~~bash
kubectl -n production rollout status deployment/checkout --timeout=300s
kubectl -n production get pods -l app=checkout -w
kubectl -n production describe deployment checkout
~~~

`rollout status` confirms rollout state from the Deployment controller's perspective; it does not replace smoke tests, real request checks, or business SLIs.

### 9.3. Pause and Resume

~~~bash
# Pause Deployment rollout progression
kubectl -n production rollout pause deployment/checkout

# Check status before deciding next step
kubectl -n production rollout status deployment/checkout
kubectl -n production get pods -l app=checkout

# Resume only after HOLD gates are resolved
kubectl -n production rollout resume deployment/checkout
kubectl -n production rollout status deployment/checkout --timeout=300s
~~~

Pausing a Deployment does not freeze all cluster activity. Existing Pods keep serving, the application keeps handling requests, and independent operations like migrations or background jobs may continue. If the release uses a Gateway/Ingress to split traffic, hold or revert traffic rules via a separate action.

### 9.4. Deployment Rollback

~~~bash
# Review revision history before selecting recovery target
kubectl -n production rollout history deployment/checkout

# Revert to previous revision after confirming data compatibility
kubectl -n production rollout undo deployment/checkout

# Monitor recovery progress
kubectl -n production rollout status deployment/checkout --timeout=300s
kubectl -n production get pods -l app=checkout
~~~

To target a specific revision, use \`--to-revision=N\` after verifying history. Verify configurations, Secrets, ConfigMaps, and images for that revision; rolling back a Deployment does not guarantee external resources also revert.

### 9.5. progressDeadlineSeconds Is Not Auto-Rollback

Example configuration:

~~~yaml
spec:
  progressDeadlineSeconds: 300
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
~~~

If the Deployment makes no progress within the allotted time, Kubernetes may set condition \`Progressing=False\` with reason \`ProgressDeadlineExceeded\`. This helps detect stalled rollouts. **Kubernetes Deployments do not automatically roll back** simply because this condition appears. The CI/CD system, rollout controller, or operator must decide whether to pause, abort, or remediate.

## 10. Applying on Cloud and CI/CD Platforms

Cloud platforms may use instance groups, target groups, managed container services, or custom deployment controllers. Names differ, yet operational gates still require the same set of evidence.

| Platform Capability | Evidence to Verify |
| --- | --- |
| Deployment group / service | Correct application, environment, cluster, region, and desired capacity |
| Health checks / target groups | New targets Healthy, correct port/path, not deregistered from pool |
| Traffic shifting | Applied traffic weights and actual observed distribution |
| Deployment alarms | Alarms track exact metrics, version, and window |
| Automatic rollback | Trigger conditions, rollback scope, and behavior on missing alarm data |
| Artifact / configuration | Revision, image digest, task definition, secrets, and environment variables |
| IAM / permissions | Pipeline and on-call have exact permissions to deploy, pause, route, and roll back |
| Multi-zone / region | Reserve capacity and behavior when a zone is unhealthy |

### Pipelines with Manual and Automated Gates

A pipeline can be structured as follows:

~~~text
Build
  |
Unit / Integration / Security checks
  |
Package immutable artifact
  |
Deploy to staging
  |
Smoke + Compatibility checks
  |
Production pre-flight gate
  |
Manual or policy-based GO
  |
Deploy small scope / shift initial traffic
  |
Automated metrics + human observation
  |
  +---- HOLD: stop promotion and investigate
  |
  +---- ABORT: rollback / mitigation workflow
  |
  +---- PASS: promote next stage
  |
100% traffic + soak + business verification
  |
COMPLETE + handoff
~~~

Automated gates should govern measurable signals and safely repeatable actions. Manual gates suit decisions requiring business impact understanding, migrations, security, or cross-team coordination. An automated alarm should never be permitted to run data-destructive actions without explicit design and authorization.

### Designing Safe Auto-Rollback

Before enabling auto-rollback, verify:

- Alarms have sufficient data and avoid false positives from low traffic.
- Metrics are isolated by version/cohort so baseline errors aren't mistaken for release regressions.
- Rollback actions are idempotent and safely retryable.
- Concurrent rollbacks do not run simultaneously for the same release.
- Post-rollback verification and reporting steps exist.
- Clear escalation to on-call exists if rollback fails.
- Database migrations and external side effects have separate plans.

## 11. Roles and Decision Authority

When multiple teams participate in a release, document decision authority clearly to prevent delays or conflicting simultaneous actions.

| Role | Responsibility |
| --- | --- |
| Release owner | Coordinate timeline, confirm scope, and summarize status |
| Service owner | Own application behavior, SLOs, and technical decisions |
| Platform/SRE | Monitor cluster, capacity, routing, observability, and infrastructure recovery |
| Database/data owner | Assess migrations, consistency, backups, and data rollback |
| Security owner | Sign off on security gates for impactful changes |
| Incident commander / on-call | Coordinate when ABORT triggers or release causes an incident |
| Business stakeholder | Confirm acceptable downtime, timing, and business impact |

One person may wear multiple hats in smaller teams. Even so, there must be **one person authorized to call GO/HOLD/ABORT** and one person responsible for verifying COMPLETE.

## 12. Reusable Release Checklist Template

### Before START

- [ ] Release ID, commit, artifact digest, and environment defined.
- [ ] Changes reviewed with an assigned owner.
- [ ] Capacity sufficient for peak rollout with headroom.
- [ ] Cluster, nodes, network, storage, and dependencies healthy.
- [ ] Configuration, secrets, certificates, and feature flags checked.
- [ ] v1/v2 compatible during concurrent run.
- [ ] Migration, backfill, backup, and data plan reviewed.
- [ ] Readiness/liveness/startup probes and graceful shutdown verified.
- [ ] Smoke tests and synthetic checks ready.
- [ ] Dashboards, alerts, logs, traces, and per-version metrics active.
- [ ] Rollback/forward-fix runbook verified; operational permissions confirmed.
- [ ] On-call staff, decision maker, and comms channels confirmed.
- [ ] GO, HOLD, ABORT, COMPLETE conditions and soak window documented.

### During Release

- [ ] Baseline and start timestamp recorded.
- [ ] New Pods/instances verified Ready before raising traffic.
- [ ] Error rate, latency, saturation, and business metrics monitored per version.
- [ ] Traffic not increased with insufficient samples or unexplained alerts.
- [ ] Every promote, pause, resume, or route change logged.
- [ ] On ABORT, runbook executed and newly generated data audited.

### Before COMPLETE

- [ ] New version receives target traffic share.
- [ ] Soak window passed aligned with business cycles.
- [ ] SLIs/SLOs and technical metrics meet thresholds.
- [ ] No unresolved data, queue, or background job errors.
- [ ] Old endpoints drained per plan.
- [ ] Retention duration for old version/rollback path decided.
- [ ] Dashboards, runbooks, release record, and operational owner updated.
- [ ] Open alerts assigned owners and remediation deadlines.

## 13. Scenario Example: Canary for the Checkout Service

Suppose the `checkout` service runs v1, and the team prepares v2 with fee calculation changes. The service has availability and latency SLOs, a payment success rate business metric, and a Gateway supporting weighted routing.

**Before GO**

- v2 passed integration tests, security checks, and staging.
- New schema expanded so v1 can still read/write.
- Stable v1 and Canary v2 have separate Services, both Ready.
- Dashboards isolate error rate, p95, and payment success by version.
- The team sets baseline-derived thresholds—for example, v2 error rate under 1% across at least 500 requests in a 5-minute window, p95 within SLO, payment success not dropping below business-owner tolerance. These are illustrative exercise thresholds, not universal standards.
- On-call confirms Canary can be dialed to 0% with Stable taking 100% traffic.

**Phase 1: 5%**

Canary receives enough requests to observe. Error rate and latency stay within bounds, yet payment transaction count remains below the minimum sample size. The right decision is **HOLD** at 5% to gather more data, rather than promoting simply because dashboards show no errors.

**Phase 2: 5% Continued**

Once sample size is met, technical metrics pass, but payment success drops noticeably compared to Stable. The team stops raising traffic and inspects transaction traces. Discovering that v2 applies an incorrect price rounding rule constitutes a critical business bug: **ABORT**, dial Canary weight to 0, confirm Stable receives traffic, and reconcile affected transactions.

**After ABORT**

- Audit transactions processed while Canary was active.
- Identify any miscalculated transactions and run an approved adjustment workflow.
- Retain artifacts/logs/traces for root-cause investigation.
- Start a new release only after fixing the bug, passing regression tests, and re-verifying data gates.

This scenario shows that passing technical metrics alone cannot prove a release is safe; decisions must incorporate business outcomes.

## 14. Decision Log and Handoff

Every state transition must be recorded so other shifts understand why the release proceeded or stopped.

| Timestamp | Status | Version / Traffic | Signals and Evidence | Decision Maker | Next Action |
| --- | --- | --- | --- | --- | --- |
| 09:00 | GO | v1 100%, v2 0% | Pre-flight PASS | Release owner | Start Canary |
| 09:10 | HOLD | v1 95%, v2 5% | Insufficient sample size | Service owner | Hold 5%, await data |
| 09:25 | ABORT | v1 100%, v2 0% | Payment success dropped | Incident lead | Reconcile and investigate |
| — | COMPLETE | — | Recorded only when all gates pass | Release owner | Handoff |

Timestamps in the table only illustrate logging structure. Real logs require timezones, release IDs, revisions, dashboard/log links, and operator identities.

After complete or abort, hand off at minimum:

- Final serving version and traffic distribution.
- Status of migrations, backfills, queues, and related data.
- Metrics during the soak window or at abort time.
- Open alerts, known impacts, and assigned owners.
- Old-version retention window and when resource cleanup is permitted.
- Lessons learned and changes needed for the next release.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling GO based solely on green CI | CI does not prove production capacity, data compatibility, or route readiness | Add pre-flight gates and target-environment smoke tests |
| Not defining thresholds before release | Subjective decisions, hard to align | Document metrics, windows, minimum samples, and actions before START |
| Pausing rollout while still raising traffic at another layer | Blast radius keeps growing despite paused rollout | Check both Deployment and routing/controller layers |
| Using aggregate metrics for Canary | Errors in small cohorts get masked | Split metrics by version, endpoint, and business flow |
| Aborting by only rolling back the image | New data or side effects remain | Evaluate schemas, events, transactions, and compensation plans |
| Deleting old version immediately after traffic shifts | Lose rollback path when delayed bugs surface | Set explicit retention windows and cleanup conditions |
| Treating ProgressDeadlineExceeded as auto-rollback | Release stays stuck in failed state requiring intervention | Configure alerts and runbooks/controllers to decide action |
| Marking Complete right when deploy command exits | Misses defects surfacing under full traffic | Run soak windows, business checks, and formal handoff |
| Auto-rollback without checking data | Can revert app to a version unable to read current state | Design compatible migrations and data-rollback gates |

## 16. Knowledge Self-Check

1. A rollout shows no errors, yet the telemetry dashboard loses data for 3 minutes. Should you GO, HOLD, or ABORT? What evidence is needed before resuming?
2. Why can an image that built and passed tests successfully still fail START eligibility in production?
3. Canary shows low error rate, yet payment success drops. Which signal takes priority and why?
4. When should you PAUSE instead of ABORT? Give an example where enough data exists to resume after investigation.
5. What must be checked before running \`kubectl rollout undo\` if the release includes a database migration?
6. Why must Blue-Green retain the old environment after shifting traffic?
7. A batch job runs only once per day. Can you mark the release COMPLETE after a 10-minute soak? What extra evidence is needed?
8. Kubernetes reports \`ProgressDeadlineExceeded\`. Does that automatically revert the Deployment to the previous revision?
9. When auto-rollback dials Canary to 0%, what else must be verified before deleting Canary Pods?
10. Who has authority to call ABORT and who verifies COMPLETE in your team's workflow?

**Reference answers:** (1) HOLD due to lost observability; restore telemetry and confirm sufficient samples; (2) production has distinct capacity, permissions, configuration, dependencies, and data; (3) prioritize business metrics because transactions can fail despite HTTP success; (4) HOLD when signals are inconclusive yet the system remains controllable; (5) whether the new schema and data remain compatible with the old version; (6) preserve a return path if delayed defects emerge; (7) no, observe at least one representative batch cycle or add compensating checks; (8) no, a controller or operator must decide; (9) new traffic stopped, open requests drained, side effects and written data checked; (10) must be explicitly designated in the runbook without ambiguity.

---

**Operational principle:** a release is cleared to start when sufficient evidence and accountable owners exist; paused when state must be held to understand risk; aborted when impact breaches acceptable limits; and completed only when the new version is stable both technically and functionally. These criteria must be prepared upfront, tailored to the deployment strategy, data, and recovery capabilities of the service itself.
