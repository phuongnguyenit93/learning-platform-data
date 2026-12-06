# Putting Recent Deployment and Configuration Changes into Context

When an alert starts firing, one of the on-call responder's first questions is usually: "Has anything changed in the system recently?" A deployment, configuration edit, feature flag toggle, infrastructure change, or data migration can alter service behavior right before latency, error rate, or saturation rises. Without a reliable change history, responders have to ask multiple teams, search fragmented logs, and waste time piecing timelines together.

Change information helps narrow down the investigation scope, but proximity in time does not prove causation. A deploy happening before an incident may simply coincide with a dependency failure, a traffic spike, or an independent infrastructure outage. Use change context to form a hypothesis, then test it against the affected scope, running versions, before/after signals, and evidence from logs, metrics, and traces.

After this lesson, you can:

- Collect recent changes from CI/CD, GitOps, Kubernetes, cloud audit logs, configuration systems, and feature flags.
- Normalize change events into a timeline with timestamp, service, environment, version, actor, and scope.
- Correlate alerts with potentially related changes without concluding causation from timing alone.
- Compare workloads that received a change against workloads that did not.
- Assess blast radius, config drift, rollouts, migrations, and dependency changes.
- Decide when to pause a rollout, disable a feature flag, roll back, or keep investigating.
- Record evidence and decisions so incident reviews can reconstruct what happened.

## 1. Why Change History Matters During Triage

A service can degrade for many reasons: new code, misconfiguration, feature flags, schema changes, replaced nodes, dependency changes, expired certificates, or abnormal traffic. These changes typically occur across many different systems.

Example:

~~~text
14:02  Deploy checkout v2.18.0 starts in region A
14:04  25% of pods running the new version
14:06  Checkout error ratio rises from 0.2% to 4.8%
14:07  Alert CheckoutHigh5xx fires
14:08  Queue age starts climbing
14:10  Rollout paused
14:13  Comparing v2.18.0 and v2.17.4 pods shows errors appear only on the new version
~~~

This timeline produces a testable hypothesis: the new version may be causing the errors. If the database also underwent a failover at the same time, both possibilities must be checked. Responders should know exactly which pods received the new version, which regions are affected, and whether failures started before or after the rollout.

### What Questions Does Change Context Answer?

- Which changes occurred near the time the alert started?
- Which service, cluster, region, or tenant did the change apply to?
- Has the change completed or only just started?
- Which version is running on each replica?
- Where does the effective configuration differ before and after the change?
- Is there a control workload that has not received the change?
- Did any other change occur simultaneously in dependencies or infrastructure?
- Can the change be safely reversed?

Do not merely show a line saying "a deploy just happened." Provide enough metadata for responders to determine scope and inspect actual runtime state.

## 2. Classifying Changes to Include in the Timeline

A useful change timeline does not contain only application deployments.

| Change Group | Examples | Data to Store |
|---|---|---|
| Application deployment | Release version, image digest, commit SHA, artifact. | Service, old/new version, environment, rollout ID, start/end timestamps. |
| Configuration | Env var edits, ConfigMap, Helm values, runtime parameters. | Config revision, changed keys, change source, applied scope; never store secret values. |
| Feature flag | Flag toggled on/off, percentage or targeting rule changed. | Flag key, revision, before/after state, target audience or region. |
| Infrastructure | Node pool, instance type, network policy, load balancer, or autoscaling changes. | Resource ID, region/zone, operation, actor, status. |
| Dependency | Database upgrade, endpoint change, certificate, or provider setting change. | Dependency, non-sensitive endpoint identity, revision, scope. |
| Data/schema migration | Adding index, schema alteration, backfill, or data move. | Migration ID, version, phase, progress, and compatibility. |
| Security/identity | Certificate, policy, role, or secret reference rotation. | Change type, revision, and scope; never store credentials. |
| Operational action | Restart, node drain, manual scale, failover. | Actor or automation identity, reason, resource, and outcome. |

### Deployment Events vs. Actual Runtime State

CI/CD recording that a pipeline started or completed does not necessarily prove every replica is running the new version. There can be a stalled rollout, lingering old pods, an un-updated region, or a subset of instances that never received the artifact.

Distinguish between:

- **Requested:** the change has been requested.
- **Started:** application of the change has begun.
- **Applied:** the control plane or deployment tool reports it applied.
- **Observed:** the workload or target system has observed the new revision.
- **Completed:** the rollout met completion criteria per policy.
- **Failed/Rolled back:** the change failed or was reversed.

During triage, observed state and actual running versions on workloads are often more valuable than a pipeline "success" message. Keep both deployment events and runtime state to detect drift.

## 3. Data Sources for Change Context

No single source covers every kind of change. Combine event sources that have reliable ownership and timestamps.

| Source | Useful Information | Limitations to Note |
|---|---|---|
| CI/CD pipeline | Commit, artifact, image digest, rollout, actor, job result. | Pipeline success does not prove runtime updated completely. |
| GitOps controller | Git revision, sync status, drift, and reconciliation. | Desired state differs from actual state if reconciliation fails or is blocked. |
| Kubernetes API/events | Deployment generation, ReplicaSet, pod image, rollout status, events. | Events can expire; centralized storage is needed for longer history lookups. |
| Cloud audit log | Who changed a resource, API operation, timestamp, and resource scope. | May require separate permissions and normalization across providers. |
| Configuration management | Revision, diff, rollout, and config source. | Do not include secrets or sensitive values in events. |
| Feature flag platform | Flag revision, targeting, percentage, and actor. | Must distinguish flag config changes from actual users receiving the flag. |
| Database migration tool | Migration ID, version, phase, duration, and status. | A migration can run long and gradually impact load. |
| Service catalog/change management | Owner, maintenance schedule, change request, and dependencies. | A planned change record does not prove the change actually happened. |

### Prefer Verifiable Events

A change event should point to the original record such as a pipeline run, Git commit, audit event, or migration execution. Do not rely solely on a free-text line typed manually by an operator if you can link to the source of truth.

If multiple sources exist, preserve provenance: whether the event came from CI/CD, GitOps, Kubernetes, or audit logs. When data conflicts, responders know which source to check.

## 4. Normalizing Change Events

To query and display consistently, normalize change events into a common schema. Example:

~~~yaml
change_id: deploy-checkout-2026-12-01-0142
change_type: application_deploy
service: checkout
environment: production
region: ap-southeast-1
cluster: prod-a
started_at: "2026-12-01T14:02:00Z"
completed_at: "2026-12-01T14:05:30Z"
actor_type: pipeline
actor_ref: release-bot
revision_before: "v2.17.4"
revision_after: "v2.18.0"
artifact_digest: "sha256:example"
rollout_status: completed
source_system: ci-cd
source_ref: "pipeline-run-78421"
~~~

This is illustrative data. In real systems, use a consistent timezone, unique IDs, and access-controlled source links.

### Recommended Fields

- **change_id:** unique ID for referencing and preventing duplicate ingestion.
- **change_type:** change category from a bounded vocabulary.
- **service/component:** affected target.
- **environment:** production, staging, or corresponding environment.
- **region/cluster/zone:** applied scope where applicable.
- **started_at/completed_at:** start and end times; do not replace with a single ambiguous timestamp.
- **actor:** person or automation that executed the change, subject to privacy policy.
- **revision_before/after:** version, commit, config revision, or migration version.
- **status:** requested, started, applied, observed, completed, failed, or rolled_back.
- **source_system/source_ref:** origin and link to the source record.
- **impact_scope:** rollout percentage, workload subset, or user group targeted if permitted.

Not every change type needs every field. Use a flexible schema with required fields per change_type. For instance, application deployments need artifact version; feature flags need flag revision and targeting; database migrations need migration ID and phase.

### Protecting Sensitive Data

Change events must not become a secret-storage channel:

- Do not record secret values, passwords, tokens, private keys, or cookies.
- Do not record sensitive configuration contents; record only changed keys, revision, and status.
- Do not put emails, customer IDs, or personal data in change event labels.
- Do not embed credentials or signed tokens in source_ref URLs.
- Restrict actor identities per policy and expose details only to authorized groups.

For configuration, diffs should be filtered through an allowlist. For example, showing `payment.timeout_ms: 1500 -> 500` is fine if non-sensitive, whereas secret values or connection strings must not be displayed.

## 5. Building a Unified Timeline

A useful timeline combines alerts, changes, and health signals on the same time axis.

~~~text
14:00:00  Baseline checkout error ratio = 0.2%
14:02:00  Deployment checkout v2.18.0 started, region A
14:03:10  10% workload observed new image
14:04:40  Config revision cfg-318 applied to payment timeout
14:05:30  Deployment rollout completed
14:06:00  Checkout error ratio begins rising
14:07:00  CheckoutHigh5xx fires
14:08:20  PaymentProviderTimeout also fires
14:10:00  Rollout paused; 25% workload remains on new version
14:12:00  Error ratio is higher on new-version pods than old-version pods
14:15:00  Feature flag payment_fast_path disabled
14:18:00  Error ratio returns toward baseline
~~~

This timeline reveals at least two nearby changes: a deployment and a config revision. Both must be checked before attributing cause. Seeing the error ratio recover after disabling the feature flag supports a hypothesis, though you still need to check whether traffic or dependencies changed simultaneously.

### Time Alignment

To order events accurately:

- Store timestamps in UTC or one unified standard; display in the responder's timezone when needed.
- Distinguish event time from ingest time. An event can happen earlier yet arrive late in the system.
- Watch for clock skew across pipelines, clusters, databases, and monitoring.
- Store started_at and completed_at for long-running changes.
- Never assume the commit timestamp is the deploy timestamp.
- If an event lacks an exact timestamp, mark its confidence rather than inventing a time.

A late-arriving change event can still explain an earlier alert. Do not discard it just because its ingest timestamp is newer than the incident.

## 6. Determining the Change Lookback Window

"Recent" depends on the change type and service characteristics.

| Change Type | Initial Lookback Window | Rationale |
|---|---|---|
| Application rollout | From rollout start to present; also check previous version. | Impact usually appears during or right after workloads update. |
| Runtime config | From apply time and across the config's active lifetime. | Config may reload late or take effect only when a code branch runs. |
| Feature flag | From targeting or percentage edit; inspect by user cohort/region. | Impact may surface only when a specific cohort receives the flag. |
| Database migration | From migration start through completion and afterward. | Locks, backfills, index builds, or query plan shifts can cause delayed effects. |
| Infrastructure change | From resource operation start until workloads stabilize. | Draining, rescheduling, network convergence, or autoscaling happens in stages. |
| Certificate/identity change | Check before effective time and after clients refresh/reconnect. | Caches and connection pools can delay when the impact appears. |

These ranges are investigative guides, not fixed thresholds. If an incident drags on or has delayed effects, widen the timeline to cover the change lifecycle and cache/rollout intervals.

## 7. Correlating Alerts with Changes Without Jumping to Conclusions

Temporal proximity is a reason to inspect, not sufficient proof to roll back. Evaluate multiple dimensions.

### Signals Supporting the Hypothesis

- The alert started right after the change was applied.
- Impact appears only on workloads, regions, or cohorts that received the change.
- Workloads that have not received the change remain at baseline.
- The new version/config has changes directly related to the symptom.
- Logs or traces reveal a new code path, new dependency, or abnormal config value.
- Pausing the rollout or reverting the change reduces symptoms predictably.

### Signals Weakening the Hypothesis

- Errors started before the change timestamp.
- Old and new workloads show similar error ratios.
- An undeployed region suffers the same failure.
- An external dependency had an incident at the same time.
- Traffic mix or request volume changed substantially.
- Another change fits the symptom much better.

### Cohort Comparison Table

| Group | Version | Config revision | Error ratio | Latency p95 |
|---|---|---|---:|---:|
| Pod cohort A | v2.18.0 | cfg-318 | 4.8% | 820 ms |
| Pod cohort B | v2.17.4 | cfg-317 | 0.3% | 240 ms |
| Region B | v2.17.4 | cfg-317 | 0.2% | 230 ms |

If measurements come from the same window, same SLI definition, and sufficient traffic, this disparity supports the hypothesis that the change is involved. Still, rule out differences in traffic, dependencies, and infrastructure setup across cohorts.

## 8. Analyzing Each Change Type

### Application Deployment

Check:

- Commit SHA, image digest, and actual running release version.
- Rollout percentage across regions, clusters, and replicas.
- Changes in dependencies, libraries, runtime, or feature compatibility.
- Startup, readiness, liveness, and crashes/restarts after deploy.
- Filtered error types, stack traces, and trace paths on the new version.
- Differences between canary and stable cohorts.

Do not rely solely on mutable tags like `latest` or release names that can be overwritten. Image digests and commit SHAs pin down the actual artifact.

### Configuration Change

Check:

- Config revision and when the change was applied.
- Before/after values of non-sensitive fields.
- Which services, regions, or workloads received the configuration.
- Whether config reloads dynamically or only at process startup.
- Whether any pods are still using an old revision.
- Whether the change affects timeouts, retries, pool sizes, concurrency, caching, or routing.

A config update succeeding in the control plane does not guarantee the process reloaded it. Verify the effective config or revision reported by the workload, not just desired state.

### Feature Flag

Check:

- Flag revision and before/after state.
- Targeting rules, percentage rollout, and cohorts.
- Differences between new/old users, regions, or tenant tiers.
- Whether failures occur only on requests taking the new code path.
- Whether disabling the flag truly disables the path or requires a restart/reload.

Feature flags alter behavior without creating a deployment. Checking CI/CD alone misses a major source of changes.

### Database and Data Migration

Check:

- Migration ID, phase, and runtime.
- Lock waits, long transactions, replication lag, and connection pools.
- Query plans before and after index or schema changes.
- Backfill load and I/O impact.
- Compatibility between older code versions and the new schema.
- Impact of schema rollback; some migrations cannot be safely reversed.

Do not mechanically roll back the application if the schema changed and old code is no longer compatible. Establish a safe sequence across code rollback, forward fix, and migration.

### Infrastructure and Dependencies

Check node replacements, autoscaling, network policies, DNS, load balancers, firewalls, certificates, IAM policies, and provider status. An infrastructure change can hit many services at once; correlating by dependency and failure domain can be more useful than looking only for a single service's deploys.

## 9. Using Prometheus and Dashboards to Place Change Context Beside Alerts

Prometheus primarily stores time series. Change events can be surfaced via dashboard annotations, an event store, or a low-cardinality info metric. Do not turn every change ID, commit SHA, or request ID into labels on high-frequency numeric metrics.

### Dashboard Annotations

A dashboard can plot deploy markers, config revisions, or feature flag changes on the same charts as error ratio and latency. Responders see the timing relationship without mixing change events into SLI calculations.

Annotations should include:

- Service and environment.
- Change type.
- Short version or revision.
- Region/cluster or rollout scope.
- Status and link to the source record.

Never display secrets or sensitive configuration values.

### Low-Cardinality Info Metrics

If metadata must be exposed in Prometheus, an info metric per service, environment, and current revision can be used, provided series count is bounded and revisions do not create unbounded history.

Illustrative example:

~~~text
service_build_info{service="checkout",env="production",version="2.18.0"} 1
~~~

This metric describes the current version, not a complete changelog. When the version changes, a new label set is created; history is queryable within retention, but you should not put every commit SHA as a label across numerous request metrics. Detailed change events still belong in an event store or CI/CD metadata.

### Observing Gauge Changes

The `changes()` function counts how many times a gauge value changed within a window:

~~~promql
changes(kube_deployment_status_observed_generation[1h])
~~~

This is only a hint that the observed generation changed in the past hour. It does not say who made the change, which commit, what the diff was, or when the rollout completed. Scrapes can also miss intermediate states. Use CI/CD, GitOps, or audit logs as the primary source of change events.

### Comparing Cohorts by Version

If metrics already carry a bounded-cardinality `version` label, you can compare error rate by version:

~~~promql
sum by (version) (
  rate(http_requests_total{service="checkout",status=~"5.."}[5m])
)
/
sum by (version) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

This query is only helpful if `version` labels are attached consistently to request metrics and concurrent versions are bounded. If version is absent from metrics, use properly partitioned telemetry or query logs/traces by deployment metadata. Do not add high-cardinality labels just for an ad-hoc chart.

## 10. Assessing Blast Radius and Rollout State

When a change is implicated, find out how far it has reached:

- What percentage of replicas have received the new version or config?
- Which regions/clusters have rolled out?
- Is there any un-updated cohort to serve as a control?
- Which other dependencies or services share that configuration?
- Which tenants or user groups are targeted by the feature flag?
- Did any migration modify a shared schema?

Blast radius guides action selection. If errors appear only on a 10% canary, pausing the rollout may be enough to stop impact from growing. If all regions have received the change and the SLO is threatened, a faster rollback or mitigation must be considered.

### Interpreting Rollout States Properly

| State | Meaning During Triage |
|---|---|
| Pending | Change has not started or is waiting on conditions. |
| Progressing | Partially updating workloads; multiple versions may coexist. |
| Paused | Rollout is paused; inspect updated vs. remaining workloads. |
| Completed | Controller reports rollout finished; still verify runtime and health. |
| Failed | Rollout condition failed; inspect cause and current workload state. |
| Rolled back | Rollback requested or finished; verify every replica actually reverted to target version. |

Do not treat `Completed` as proof the service is healthy. Health checks may not cover every business flow; continue watching SLIs, synthetics, and business outcomes.

## 11. Triage Workflow When an Alert Follows a Change

1. **Identify the alert:** record alertname, service, severity, start time, and label scope.
2. **Establish baseline:** compare error ratio, latency, saturation, and business outcomes prior to the alert firing.
3. **Pull change timeline:** find deployments, configs, feature flags, infrastructure, dependencies, and migrations in the relevant window.
4. **Verify actual state:** running version, config revision, rollout state, and active cohorts.
5. **Compare scope:** regions/clusters that received the change vs. those that did not; new version vs. old version.
6. **Inspect detailed signals:** logs, traces, dependency metrics, and sensitive-data-filtered audit events.
7. **Form hypothesis:** document supporting evidence, refuting evidence, and unknowns.
8. **Choose safe action:** pause rollout, reduce percentage, disable flag, roll back, or shed load per runbook.
9. **Monitor post-action:** verify SLIs, error budget, traffic, and queues return to acceptable levels.
10. **Record timeline:** change ID, alert ID, decision, operator, outcome, and timestamps.

### Hypothesis Record Template

~~~text
Hypothesis:
Deployment checkout v2.18.0 may be causing elevated payment errors.

Supporting evidence:
- Error ratio increased after rollout started.
- v2.18.0 pods have higher timeout rates than v2.17.4 pods.
- Un-rolled-out region remains near baseline.

Refuting/unclear evidence:
- Payment provider had a latency spike around the same time.
- Config revision cfg-318 also changed timeouts.

Next checks:
- Compare traces by version and dependency.
- Verify effective config on each pod.
- Cross-check provider status and audit logs.

Interim action:
- Pause rollout at 25%.
- Hold off on database schema rollback until compatibility is confirmed.
~~~

Recording refuting evidence helps avoid tunnel vision—searching only for data that confirms the first hypothesis.

## 12. Deciding to Pause, Roll Back, or Continue Investigating

Not every change near an alert requires a rollback. The decision must weigh impact severity, hypothesis confidence, blast radius, and reversibility.

| Scenario | Candidate Action | Condition |
|---|---|---|
| Error rate spikes on new cohort while rollout is in progress | Pause rollout or reduce percentage. | Can quickly and safely stop impact from spreading. |
| New feature flag directly tied to failures | Disable or narrow flag audience. | Flag supports safe toggling and creates no inconsistent data state. |
| Config revision causes abnormal timeouts/pools | Revert config or apply known-good value. | Verify old value remains compatible and change can reload. |
| Application release clearly buggy, rollback schema-compatible | Roll back to known-good artifact. | Check migrations, data, and side effects before rolling back. |
| Migration holding locks and spiking latency | Pause/stop per migration runbook or apply specialized mitigation. | Do not kill transactions or migrations if data corruption risk exists. |
| External dependency degraded, deploy unrelated | Keep rollout if safe, handle dependency and reduce impact. | Evidence exists that the failure lies outside the service change. |
| Conflicting evidence, unclear blast radius | Pause high-risk changes and keep gathering data. | Do not take hard-to-reverse actions without understanding system state. |

### Pre-Rollback Safety Checks

- Is there a known-good previous artifact or revision?
- Are current schema and data compatible with the older code?
- Is the old config still valid for current dependencies?
- Are there irreversible side effects such as sent payments, emails, or data writes?
- Could rollback cause data loss or additional downtime?
- Can blast radius be reduced first via pause, canary, or feature flag?
- Who has authority to approve and execute the action?

For data changes, migrations, and security policies, rollback can be riskier than a forward fix. Always follow system runbooks and approval rules.

## 13. Designing Alerts with Change Context

Alerts should link to a change timeline or dashboard rather than stuffing full deployment history into annotations.

Example notification structure:

~~~yaml
labels:
  service: checkout
  team: checkout
  env: production
  severity: page
annotations:
  summary: "Checkout error ratio is elevated"
  description: "Error ratio exceeded threshold in cluster {{ $labels.cluster }}."
  dashboard_url: "https://grafana.example.internal/d/checkout-health"
  change_timeline_url: "https://changes.example.internal/services/checkout"
  runbook_url: "https://runbooks.example.internal/checkout/high-error-ratio"
~~~

URLs here are examples. In real deployments, links must be access-controlled, contain no credentials or personal data, and carry appropriate service/environment filters.

Change context should show:

- Most recent changes and actual state.
- Before and after versions/configs.
- Rollout scope.
- Actor or automation identity per access policy.
- Links to pipeline, diff, or audit event.
- Clear warning when change data is incomplete or ingestion is delayed.

Never automatically label an alert "caused by deploy" purely because timestamps are close. Use neutral phrasing like "change observed before alert" or "change candidate" until stronger evidence exists.

## 14. Testing Change Context Quality

A change timeline should be tested like any other part of the observability system.

| Scenario | Expected Result |
|---|---|
| Normal deploy completes | Timeline records version, artifact, scope, and completed status. |
| Partially successful rollout | Shows portion of workload updated and portion remaining. |
| GitOps desired revision differs from runtime | Dashboard flags drift and state sources. |
| Config update not reloaded by process | Applied event is not mistaken for effective config. |
| Feature flag targeting changed | Timeline logs revision and audience scope without personal data. |
| Audit event arrives late | Preserves event time and ingest time for accurate ordering. |
| Two simultaneous changes | Displays each change ID and provenance separately. |
| No change events present | Triage explicitly states "no events found in checked sources," not that no change occurred. |
| Secret appears in config diff | Filter strips sensitive values before storing or displaying. |
| Rollback requested but incomplete | Timeline distinguishes requested, started, and observed rollback. |

### Measuring Change Data Completeness

Track:

- Percentage of deployments with a change event and valid `source_ref`.
- Latency from event time to ingest time.
- Percentage of changes carrying service, environment, and scope.
- Percentage of events with observed runtime state.
- Count of config drifts between desired and effective state.
- Count of changes uncorrelatable with alerts due to missing metadata.
- Percentage of source links still accessible.

Absence of a change event does not prove the system did not change. A manual operation or out-of-band edit may not have been ingested. Monitoring data-source coverage is part of change context reliability.

## 15. Triage and Pre-Deployment Checklist

- [ ] Alert has clear start time, service, environment, and scope.
- [ ] Timeline covers deployments, configs, feature flags, infrastructure, dependencies, and migrations as applicable.
- [ ] Events include change ID, event time, ingest time, source, and status.
- [ ] Verified actual running version and config on workloads.
- [ ] Checked partial rollouts, drift, and un-updated control cohorts.
- [ ] Compared SLIs/SLI components before and after the change.
- [ ] Checked logs, traces, dependencies, and business outcomes.
- [ ] Hypotheses include both supporting and refuting evidence.
- [ ] Causation is not concluded from timestamps alone.
- [ ] Blast radius and reversibility have been assessed.
- [ ] Pause/rollback/feature flag actions follow runbooks and approval rules.
- [ ] Change metadata contains no secrets or unnecessary personal data.
- [ ] Notifications link to an access-controlled change timeline and runbook.
- [ ] Change event freshness, completeness, and provenance are tracked.
- [ ] Incident timeline records decisions, actors, change IDs, and outcomes.

## Conclusion

Putting deployment and configuration changes into context helps responders shorten investigation time and pinpoint potentially affected scope. Collect changes from CI/CD, GitOps, runtime, audit logs, feature flags, and migrations; normalize them into a timeline with provenance and actual state; and compare before/after cohorts to test hypotheses. Timing proximity is only a clue. Decisions to pause, roll back, or keep investigating must rest on SLIs, blast radius, technical evidence, and safe reversibility.
