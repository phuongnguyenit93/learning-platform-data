# Marking Deployment Timestamps and Linking to Artifact Identity

When latency spikes or error rates suddenly shift, operations teams need to know what events occurred around that time. A deployment, configuration change, migration, traffic switch, or feature flag toggle can alter system behavior. If dashboards do not record change markers and link them to the actual artifact, investigators must search across multiple pipelines, logs, and release calendars manually.

A **deployment marker** is an event that marks a deployment change on the observability timeline. A marker should show when the change started and ended, which service and environment it affected, which artifact and configuration were used, and what the outcome was. Linking markers to immutable artifact digests enables teams to compare metrics before and after the change, identify the running version, and trace runtime signals back to a specific release.

## 1. Why Mark Deployment Timestamps?

Metrics, logs, and traces are typically viewed along a timeline. Without accompanying change events, an error rate chart only shows when errors increased, not which version or operation changed just beforehand.

Deployment markers help:

- Place rollout start and completion times onto dashboards.
- Compare latency, error rate, throughput, and saturation before and after a release.
- Distinguish errors appearing right after cutover from pre-existing errors.
- Identify which service, region, cluster, or instance group was updated.
- Link anomalous metrics to artifact digest, source revision, and config revision.
- Evaluate canary or multi-stage rollouts.
- Record rollbacks, hotfixes, migrations, and config changes as distinct events.
- Support incident reviews and measure time from change to detection and resolution.

Markers provide temporal context for investigation. They do not prove by themselves that a deployment caused an incident; evidence must be combined from metrics, logs, traces, other changes, and actual blast radius.

## 2. Distinguishing Release, Deployment, and Execution

One logical release may be deployed multiple times or to multiple environments. One pipeline execution may build an artifact, run tests, or perform a single deployment. These identifiers must be kept distinct so different events are not collapsed into a single generic marker.

| Concept | Meaning | Example |
|---|---|---|
| Release | A version prepared/approved for release | `rel-orders-2026-12-02-04` |
| Artifact | Immutable built content package | `orders-api@sha256:...` |
| Deployment | A single application of an artifact to a specific target | `prod-orders-ap-southeast-1-042` |
| Execution | A single run of a pipeline/job/automation | `run-8421` |
| Rollout phase | A stage within a deployment | `canary-10-percent`, `full-traffic` |
| Change event | A specific change that can affect runtime | deploy, config update, migration, feature flag |

For example, release `2.5.0` may be deployed to staging and then production. These are two separate deployments even though they use the same artifact digest. If production deploys across two regions at different times, each region needs its own marker or a parent event with per-target child events. Do not use a single timestamp to describe an entire distributed rollout.

## 3. Linking Markers to Artifact Identity

Version names and tags help humans recognize releases, but tags can be moved or overwritten. To identify the exact content running, markers should contain the immutable artifact digest.

Metadata should include:

- Service name and artifact type.
- Human-readable artifact version/tag.
- Full digest, such as `sha256:...`.
- Source repository and commit/revision.
- Build execution ID and provenance reference if available.
- Config/manifest revision applied alongside the artifact.
- Release ID and deployment ID.

For OCI images, record image references by digest, for example:

```text
registry.example.com/orders-api@sha256:0123...abcd
```

If a marker only records `orders-api:2.5.0`, investigators may not know which exact content was deployed if the tag changed. Digests tie markers to the exact artifact that was tested and deployed. Source revisions add traceability back to code, while config revisions show which configuration affected runtime behavior.

## 4. Which Timestamps Should Be Recorded?

A deployment typically has multiple key milestones. Recording only when the pipeline started or when the job ended does not accurately reflect when traffic actually shifted to the new version.

Common milestones to capture:

1. `deployment.requested`: the deployment request was created.
2. `deployment.started`: the system began modifying the target.
3. `deployment.artifact_applied`: the artifact was applied to a workload group.
4. `deployment.ready`: the new workload reached readiness under defined criteria.
5. `deployment.traffic_shifted`: traffic shifted partially or completely.
6. `deployment.completed`: the rollout ended in a verified state.
7. `deployment.failed` or `deployment.cancelled`: the rollout stopped or failed.
8. `deployment.rollback_started` and `deployment.rollback_completed`: separate recovery milestones.

For canary rollouts, record each traffic weight change, such as 5%, 10%, 25%, 50%, and 100%. For rolling updates, record start time, major phases, and completion. For blue-green, record when green is ready, when cutover occurs, and when blue begins draining.

`started` is not synonymous with when users begin receiving the new version. During correlation analysis, the traffic switch timestamp or the moment instances begin serving is usually more meaningful than pipeline start time.

## 5. Designing a Schema for Change Markers

Change events need a consistent schema so dashboards, logging platforms, and analysis tools can process them automatically.

Recommended fields:

| Field | Purpose | Example |
|---|---|---|
| `event_id` | Unique event identifier | `evt-9f12` |
| `event_name` | Type of change | `deployment.traffic_shifted` |
| `event_time` | Time the event actually occurred | `2026-12-02T09:15:30Z` |
| `recorded_at` | Time the system received/recorded the event | `2026-12-02T09:15:31Z` |
| `service` | Affected service | `orders-api` |
| `environment` | Environment | `production` |
| `region` / `cluster` | Deployment scope | `ap-southeast-1` |
| `release_id` | Logical release | `rel-orders-2026-12-02-04` |
| `deployment_id` | Specific deployment | `prod-orders-042` |
| `execution_id` | Pipeline execution | `run-8421` |
| `artifact_digest` | Immutable artifact content | `sha256:...` |
| `source_revision` | Commit or source revision | `a1b2c3d` |
| `config_revision` | Configuration version | `orders-prod-r18` |
| `phase` | Rollout stage | `canary`, `full` |
| `traffic_weight` | Traffic percentage if applicable | `10` |
| `status` | Event outcome | `started`, `succeeded`, `failed` |
| `actor` | Initiating user or workload | `release-bot` |
| `change_reference` | Ticket/change record if applicable | `CHG-1042` |

JSON example:

```json
{
  "event_id": "evt-9f12",
  "event_name": "deployment.traffic_shifted",
  "event_time": "2026-12-02T09:15:30Z",
  "recorded_at": "2026-12-02T09:15:31Z",
  "service": "orders-api",
  "environment": "production",
  "region": "ap-southeast-1",
  "release_id": "rel-orders-2026-12-02-04",
  "deployment_id": "prod-orders-042",
  "execution_id": "run-8421",
  "artifact_digest": "sha256:example-digest",
  "source_revision": "a1b2c3d",
  "config_revision": "orders-prod-r18",
  "phase": "canary",
  "traffic_weight": 10,
  "status": "succeeded",
  "actor": "release-bot"
}
```

Actual schemas should be versioned. Identifier fields should maintain stable types and semantics; optional fields can be added without breaking older parsers. Do not place secrets, tokens, or user data in markers.

## 6. Distinguishing Event Time and Ingestion Time

In distributed systems, an event can happen on a runner or control plane and reach the observability platform seconds or longer afterward. Therefore, distinguish between:

- **Event time:** when the action actually happened at the source system.
- **Ingestion/recorded time:** when the platform received and stored the event.
- **Processing time:** when the system processed or displayed the event.

Using only ingestion time can cause events to appear on dashboards later than when traffic actually shifted. When comparing with metrics, use event time and also record ingestion time to recognize ingest lag.

Source systems should synchronize clocks appropriately, emit UTC timestamps, and preserve sufficient precision for analysis. Clock skew can cause markers to appear inaccurately before or after metrics. For measuring duration within a single process, use a monotonic clock; wall-clock timestamps are suited for correlating across systems.

## 7. Emitting Markers Automatically from CI/CD

Markers should be generated automatically by pipelines or deployment controllers based on actual state, rather than requiring operators to add manual notes after deploying.

An automated flow might look like:

1. The pipeline creates release/deployment IDs and records metadata for source, artifact digest, config revision, actor, and target.
2. When the deploy request is accepted, emit `deployment.started`.
3. When workloads are updated, emit an event with the count of applied replicas/targets.
4. When readiness is achieved, emit `deployment.ready`.
5. When routing changes, emit `deployment.traffic_shifted` with before/after percentages.
6. When verification completes, emit `deployment.completed` or `deployment.failed`.
7. Store events in the release record and send them to the observability platform.

Do not emit `completed` merely because a deploy command exited with code 0. Wait until workload state and post-deployment gates pass per policy. If the pipeline loses connectivity while the deployment continues on the control plane, reconcile actual state before emitting the final outcome event.

## 8. Example Pipeline Integration for Markers

Pseudocode illustrating event emission at milestones:

```text
deployment = create_deployment_record(
    service = "orders-api",
    environment = "production",
    artifact_digest = image_digest,
    source_revision = commit_sha,
    config_revision = config_revision
)

emit_change_event("deployment.started", deployment)

apply_artifact(image_digest)
emit_change_event("deployment.artifact_applied", deployment)

wait_until_ready()
emit_change_event("deployment.ready", deployment)

shift_traffic(weight = 10)
emit_change_event("deployment.traffic_shifted", deployment, weight = 10)

verify_runtime_and_business_signals()
emit_change_event("deployment.completed", deployment)
```

This is pseudocode, not the API of a specific CI/CD engine. In real implementations, each event needs a unique `event_id`, idempotent retries, and outcomes reflecting state read back from the target system. If event delivery fails, pipelines should use an outbox or reconciliation mechanism so change milestones are not lost.

## 9. Displaying Deployment Markers on Dashboards

Dashboards should display markers on the same timeline as the metrics teams use to evaluate releases. For example, error rate, request latency, throughput, CPU, memory, queue lag, and transaction success rate can be shown alongside traffic switch timestamps.

A useful dashboard should allow:

- Filtering by service, environment, region, and cluster.
- Viewing release ID, deployment ID, and artifact digest when selecting a marker.
- Inspecting source revision, config revision, and links to pipelines/evidence.
- Distinguishing deploy start, traffic switch, completion, and rollback.
- Comparing metrics before and after a deployment.
- Viewing multiple deployments when rolling out by region or tenant.
- Opening correlated logs and traces within the same time window.

Markers should not obscure metric data or overcrowd charts. Dashboards can group events per deployment and expand details on selection. For frequently deployed systems, provide filters by service/environment and limit marker density per panel.

## 10. Linking Markers with Metrics, Logs, and Traces

Each telemetry type provides part of the evidence:

- **Metrics:** show trends and magnitude of change, such as p95 latency or error rate rising after cutover.
- **Logs:** reveal specific errors and request/process context.
- **Traces:** show which components a request traversed and which span produced latency or errors.
- **Change markers:** show which deployment, config, or migration occurred at the corresponding time.
- **Release evidence:** links markers to digests, source, approvals, and test results.

Markers should carry IDs that allow opening release records or querying logs. Do not place every unique ID into metric labels, as that drives high cardinality. Metrics systems work best with bounded-value labels like service, environment, region, and version; deployment IDs can remain in events, logs, or annotations.

During investigation, start with metrics to identify the anomalous window, open the nearest marker to see what changed, and then query logs/traces by service, version, deployment, and request context. Verify whether the change actually affected the failing request group or merely coincided in time.

## 11. Embedding Version Identity in Runtime Telemetry

Beyond one-off markers, running workloads should emit version-identifying metadata so metrics, logs, and traces can distinguish old and new instances.

Commonly useful attributes:

- Service name and service namespace.
- Service version or release version.
- Deployment environment.
- Cloud region, cluster, namespace, and workload identity.
- Artifact digest or digest-based image reference in logs/resource metadata.
- Source revision and config revision where safely available.

Telemetry standards such as OpenTelemetry define semantic conventions for resource attributes. Use attribute names matching the active convention and SDK version; avoid inventing multiple names for the same concept. Not every attribute should become a metric label. Long digests or unique deployment IDs belong in logs, trace resources, or event metadata rather than high-cardinality metric labels.

If a service has replicas running multiple versions during a rolling update, runtime metadata lets teams separate error rate and latency by `service.version` or release group. This helps detect a buggy version even when aggregate service metrics still look normal.

## 12. Marking Config, Feature Flag, and Migration Changes

Not every runtime change is an artifact deployment. Configuration, secret references, feature flags, database migrations, and routing rules can alter behavior without changing the image.

Emit dedicated change events for:

- `configuration.changed`: before/after config revision, scope, and actor.
- `feature_flag.changed`: flag key, before/after state/variant, cohort, or applied scope.
- `database_migration.started/completed`: migration ID/version, target database, and outcome.
- `traffic_policy.changed`: before/after routing rule, weight, or target group.
- `secret_reference.rotated`: changed secret reference/version, without logging secret values.
- `infrastructure.changed`: updated infrastructure resources or policies.

Events should share the same identifier and timestamp schema so dashboards can display them together. However, keep the change type explicit so investigators do not confuse a config change with a new artifact deployment.

## 13. Markers for Canary and Multi-Stage Rollouts

For canaries, a single marker at the beginning and end of the rollout is insufficient to understand when each user group received the new version. Every change in traffic weight or cohort should emit its own event.

Example event sequence:

| Time | Phase | Traffic to new version | What to monitor |
|---|---|---:|---|
| T0 | Artifact applied | 0% | Readiness and startup errors |
| T1 | Canary | 5% | Error rate, latency, and business flows |
| T2 | Expanded canary | 10% | Divergence from baseline and control group |
| T3 | Progressive rollout | 50% | Capacity, dependencies, and per-version error rate |
| T4 | Full rollout | 100% | SLOs, transaction success, and backlog |
| T5 | Completed | 100% | Verification results and final status |

If a phase is halted, the marker should record `failed`, `paused`, or `cancelled` along with the reason. On rollback, emit new events linked to the original deployment rather than mutating old markers as if the rollout never occurred.

## 14. Markers for Multi-Region and Distributed Rollouts

Global deployments often proceed by region, cluster, or cell. A release may start in region A, be verified, and then advance to region B. Emitting only a single service-level marker risks missing that one region is still running an older version.

Designs should include:

- A shared `release_id` for the logical release.
- A distinct `deployment_id` per target or region.
- Artifact digest and config revision per target.
- Event timestamps for each start, traffic switch, and completion.
- Independent rollout status per region.
- Parent/child relationships or correlation IDs to aggregate across the release.
- Metrics broken down by region and version to compare impact.

If region B is delayed, overall release status should reflect `partially_deployed` or an equivalent state. Do not mark the release `completed` when only a subset of targets has finished.

## 15. Defining Before-and-After Comparison Windows

Comparing before/after metrics requires selecting a representative window. Too short a window can be skewed by random noise; too long a window can be confounded by traffic shifts, campaigns, or unrelated events.

Consider:

- Hourly/daily traffic cycles and seasonality.
- Warm-up time, cache cold starts, and autoscaling.
- Metric aggregation and ingestion lag.
- Batch jobs or scheduled tasks running after deployment.
- Sufficient duration to observe critical business flows.
- Differences between weekdays, weekends, and peak load events.
- Other changes occurring during the same period.

Use an equivalent baseline—such as the same time window or a control group—rather than comparing one point before and one point after. For canaries, comparing canary and control groups under identical conditions is more informative than comparing two windows with different traffic loads.

## 16. Using Markers in Alerts and Incident Response

Change markers can enrich alerts with information about the latest deployment. For example, a rising error rate alert can display the service's latest release ID, artifact digest, and deployment ID.

A response workflow might be:

1. Alert detects an SLO or metric threshold breach.
2. Dashboard identifies when the anomaly began.
3. Change timeline shows recent deploys, config changes, or migrations around that time.
4. On-call checks scope: affected service, region, version, and cohort.
5. Logs/traces verify whether errors cluster on the new artifact/version or a shared dependency.
6. Team decides to pause rollout, roll back, roll forward, or address the dependency.
7. Emit markers for recovery actions and verify post-action metrics.

Do not automatically roll back solely because an alert fired near a marker. An external dependency might fail at the same time; rolling back may not fix the root cause while introducing yet another change. Automated decisions must rely on validated signals, thresholds, and safety conditions.

## 17. Protecting Data in Change Events

Markers are often sent to logging/observability systems accessible to many users. Record only the metadata needed to trace changes.

Do not include in markers:

- Secret values, access tokens, private keys, or credentials.
- Config file contents containing sensitive fields.
- Request/response payloads or personal data.
- Internal details unnecessary for identifying the deployment.
- Shell commands that might contain passwords or tokens in arguments.

Instead, record config revisions, secret references/versions, resource IDs, or links to an access-controlled evidence store. Authenticate event emitters to prevent unauthorized users from forging markers or altering timelines. Restrict write permissions, audit changes, and enforce schema validation on change events.

## 18. Handling Missing, Duplicate, or Late Markers

Observability systems can receive duplicate events due to retries or delayed events due to network lag. Pipelines can also terminate abnormally before sending the final marker.

Mitigations:

- Use a stable `event_id` to deduplicate re-sent events.
- Record both `event_time` and `recorded_at` to identify late arrivals.
- Use an outbox or durable queue so events are not lost if a pipeline disconnects.
- Run a reconciliation job comparing deployment records against ingested markers.
- Emit `unknown`/`in_progress` when outcomes cannot be determined rather than assuming success.
- Keep original events immutable; if corrections are needed, emit a correction event linked to the prior event.
- Alert when deployment records exist without matching markers or when digests mismatch.

If `deployment.completed` arrives before `deployment.started` due to ingest delay, the system should order by event time or event relationship rather than relying solely on arrival order. Maintain late-event handling without corrupting change history.

## 19. Example: Detecting Errors After a Traffic Switch

Suppose `orders-api` version `2.5.0` is deployed to production. Canary starts with 10% traffic at 09:15 UTC. By 09:18 UTC, p95 latency rises from 180 ms to 620 ms and timeout rates increase in one region.

With markers, the team can:

1. Open the change timeline and identify `deployment.traffic_shifted` at 09:15 UTC.
2. Inspect the marker showing new digest `sha256:0123...abcd`, source revision `a1b2c3d`, and config revision `orders-prod-r18`.
3. Filter metrics by `service.version` and region to confirm errors concentrate in the canary.
4. Open traces to see the span calling the inventory service has increased latency.
5. Correlate logs and dependency markers to check for concurrent config changes or deploys.
6. Pause traffic increases, then decide whether to roll back or fix the dependency based on evidence.
7. Emit `deployment.rollback_started` and `deployment.rollback_completed` markers if rolling back.
8. Compare post-recovery metrics and document incident outcomes.

Markers narrow investigation time and pinpoint the artifact/config to inspect. They do not prove the new version caused the latency; traces and dependency metrics provide evidence of the actual execution path.

## 20. Checklist for Marking Deployments and Linking Artifacts

**Identity**

- [ ] Appropriate release ID, deployment ID, and execution ID are present.
- [ ] Marker includes service, environment, region/cluster, and affected target.
- [ ] Artifact is identified by immutable digest.
- [ ] Source revision and config revision are recorded.
- [ ] Actor or workload identity and change reference (if any) are included.

**Timing and status**

- [ ] UTC event time and recorded/ingestion time are captured as needed.
- [ ] Requested, started, ready, traffic shifted, and completed are distinguished.
- [ ] Canary/rolling/multi-region rollouts emit markers per phase/target.
- [ ] Partial success, failed, cancelled, and unknown states are clearly represented.
- [ ] Rollbacks create separate events linked to the original deployment.

**Observability integration**

- [ ] CI/CD or controllers emit markers automatically from actual state.
- [ ] Dashboards display markers alongside key metrics.
- [ ] Release evidence, logs, and traces are accessible from markers.
- [ ] Runtime telemetry identifies service version/environment.
- [ ] Unique IDs are not used as high-cardinality metric labels.
- [ ] Deduplication, outbox, or reconciliation handles duplicate, missing, or late events.

**Security and operations**

- [ ] Markers contain no secrets or sensitive payloads.
- [ ] Event emitters are authenticated and write permissions are restricted.
- [ ] Change event schemas are versioned and validated.
- [ ] Retention, auditing, and correction-event procedures exist.
- [ ] Operations teams know how to use the timeline during incident investigations.

## 21. Common Mistakes

- **Recording only pipeline start time:** hides when workloads or traffic actually switched versions.
- **Recording only tags:** tags can change and do not uniquely identify artifacts.
- **Using a single marker across all regions:** hides partial rollouts or regions still on older versions.
- **Marking completed when the deploy command succeeds:** ignores readiness, traffic switches, and verification.
- **Not marking config/migration/feature flag changes:** misses changes that can break production even when artifacts are unchanged.
- **Using deployment ID as an unbounded metric label:** creates high cardinality and increases metrics cost.
- **Treating markers as causal proof:** temporal proximity does not prove a change caused an error.
- **Editing old markers instead of emitting correction events:** destroys history and complicates auditing.
- **Not handling duplicate or late events:** timelines can appear out of order or duplicated.
- **Putting secrets or full configs into events:** turns observability into an information leak channel.
- **Not linking rollbacks to the original deployment:** makes it hard to identify which version was replaced and when recovery occurred.

Deployment markers are valuable when they accurately reflect when changes take effect and link to actual artifacts and configurations. Emit events automatically per phase, use immutable digests, record explicit targets and statuses, and display markers alongside metrics, logs, and traces. When the timeline captures deploys, config changes, traffic switches, and rollbacks, teams can investigate faster and evaluate releases using evidence scoped accurately to the affected targets.
