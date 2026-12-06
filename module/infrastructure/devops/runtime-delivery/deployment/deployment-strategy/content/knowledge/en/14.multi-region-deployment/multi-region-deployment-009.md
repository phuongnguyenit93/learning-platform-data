# Tracking Version Drift and Verifying Post-Deployment Convergence

**Chapter: Multi-Region Deployment**

This lesson belongs to service `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. When deploying a release across multiple regions, each region has its own cluster, workloads, gateways, caches, and dependencies. Updates do not happen instantaneously everywhere: some regions finish early, while others are pulling images, waiting on capacity, hitting health check failures, or paused per release schedule.

Therefore, a multi-region deployment must track two separate questions: **which version is each region running compared to the requested version**, and **has the entire system reached convergence according to policy**. Looking only at pipeline status or GitOps configuration is insufficient; desired state must be reconciled against actual workloads, traffic, configs, and data in every region.

## 1. What Are Version Drift and Convergence?

**Version drift** is the difference between the actual running version and the version mandated by release policy for a given region or workload.

**Convergence** is the state where all in-scope regions have reached their respective targets defined in the release policy while satisfying health, configuration, traffic, and data compatibility conditions.

Example of a release across three regions:

| Region | Desired version | Running version | State |
|---|---|---|---|
| ap-southeast-1 | 4.8.2 | 4.8.2 | Updated |
| ap-northeast-1 | 4.8.2 | 4.8.1 | Deploying |
| eu-west-1 | 4.8.2 | 4.7.9 | Not started |

At this moment, regions have not converged. However, drift is not necessarily an error: if the rollout schedule designates `ap-southeast-1` as Wave 0, `ap-northeast-1` as Wave 1, and `eu-west-1` as Wave 2, this state can simply reflect expected progress.

Distinguish between:

- **Expected drift:** divergence permitted during rollout or under an approved exception.
- **Unexpected drift:** region off-schedule outside its wave, past deadline, running the wrong artifact, or violating policy.
- **Unknown state:** insufficient fresh data to determine actual version, e.g., disconnected cluster or stale telemetry.
- **Converged:** all required regions have reached the target and all necessary gates are verified.

Do not mark convergence solely because desired manifests have been updated. Convergence must be grounded in observed state from the data plane.

## 2. Desired State and Observed State per Region

The control plane may hold a global target release, yet each region needs its own observed state.

| Component | Desired state | Observed state |
|---|---|---|
| Release | Release ID and release sequence | Actual release ID reported by workloads |
| Image | Immutable image digest | Digest of images running in Pods/tasks |
| Configuration | Desired config revision or checksum | Actual config revision mounted/loaded by application |
| Workload | Replica count, rollout strategy, and target version | Updated/ready/available replicas and Pod conditions |
| Traffic | Regions permitted to receive traffic and target weights | Routes, target health, and actual traffic |
| Data | Schema version, replication policy, and compatibility range | Current schema, replication lag, and migration status |
| Health | SLOs, readiness, and smoke-test requirements | Metrics, probes, synthetic checks, and actual errors |

A global release can have different targets per wave. For instance, Wave 0 regions target `4.8.2`, while Wave 2 regions are still permitted to run `4.8.1` until their start time. Policies should store targets per region or wave instead of treating every transient difference as error drift.

The Kubernetes Deployment controller manages rollouts inside one cluster. It does not automatically orchestrate all clusters across regions. A higher-level orchestration layer, GitOps controller, or release manager must monitor each cluster and aggregate results.

## 3. Version Identifiers Must Be Precise Enough

Do not rely solely on tags like `4.8.2` or `latest` to confirm a release.

A release should carry these identifiers:

- **Release ID:** identifier of the release campaign across regions.
- **Image digest:** immutable identifier of the deployed image.
- **Build ID / commit SHA:** source code that produced the artifact.
- **Config revision:** applied configuration version.
- **Schema version:** associated schema or migration version.
- **Policy revision:** version of the release policy and region/wave list.
- **Deployment generation:** generation of the controlling resource, if supported by the platform.

Two Pods reporting tag `4.8.2` with different image digests are not treated as the same artifact. Tags can be overwritten if the registry does not enforce immutable tags. When checking convergence, compare digests or verified release manifests.

Illustrative release manifest example:

~~~yaml
release:
  id: catalog-2026-11-30-042
  sequence: 20261130042
  service: catalog-api
  artifact:
    image: registry.example.com/catalog-api@sha256:abc123...
    version: "4.8.2"
    commit: "7f3c91a"
  configRevision: "catalog-config-118"
  schemaCompatibility:
    minimum: "v12"
    maximum: "v13"
regions:
  - name: ap-southeast-1
    wave: 0
    required: true
  - name: ap-northeast-1
    wave: 1
    required: true
  - name: eu-west-1
    wave: 2
    required: true
~~~

This is an illustrative structure for a release orchestrator, not a standard Kubernetes manifest. Release ID and sequence help compare release order; do not subtract semantic version strings directly to calculate how many releases behind a region is.

## 4. Common Types of Drift

| Drift type | Example | Possible causes |
|---|---|---|
| Artifact drift | Some Pods run an old image digest | Pull failure, unfinished rollout, overwritten tag |
| Config drift | Image matches yet config checksum differs | ConfigMap/Secret out of sync, stale config cache |
| Workload drift | Replicas or Pod templates do not match | Autoscaling, quotas, node capacity, or manual edits |
| Traffic drift | Routes still send requests to old region/version | Slow gateway propagation, un-updated target groups |
| Data/schema drift | Region uses different schema or migration | Out-of-order migrations, replication lag |
| Policy drift | Region not following approved wave/target | Stale exceptions, un-updated policy revision |
| Health drift | Version matches yet Pods or dependencies are unhealthy | App bugs, resource exhaustion, or dependency outage |
| Telemetry drift | Not receiving fresh status from a region | Disconnected agent, scrape failure, or unreachable cluster |

A region with the right image yet wrong config has still not converged. Similarly, Ready Pods do not prove traffic routes accurately or data is synchronized enough to fail over.

When investigating, classify drift before fixing. Do not automatically force every region to the same version if that divergence is currently permitted by policy or needed for rollback.

## 5. Multi-Region Rollout State Model

A release manager can use the following states:

| State | Meaning | Action |
|---|---|---|
| Planned | Release and waves approved | Check artifacts, policy, and compatibility |
| Preparing | Syncing configs, secrets, and prerequisites | Verify dependencies and capacity |
| Deploying | Deploying to one or more regions | Monitor workloads and rollout status |
| Verifying | New workloads up, verifying traffic/health/data | Run smoke tests and check metrics |
| Converged | All required regions meet targets and gates | Close release or transition to post-check |
| Degraded | A region is unhealthy or breaches thresholds | Halt next wave, investigate |
| Blocked | Missing prerequisites or awaiting approval | Hold state, do not expand |
| Unknown | Insufficient fresh data to confirm | Restore telemetry or query directly |
| RollingBack | Reverting region(s) to stable release | Verify each region |
| RolledBack | Stable target restored per policy | Record results and close release |

General flow diagram:

~~~mermaid
stateDiagram-v2
    [*] --> Planned
    Planned --> Preparing
    Preparing --> Deploying
    Deploying --> Verifying
    Verifying --> Deploying: Remaining regions/waves
    Verifying --> Converged: All regions pass
    Preparing --> Blocked: Missing prerequisites
    Deploying --> Degraded: Rollout/health error
    Verifying --> Degraded: Traffic/data gate failure
    Degraded --> Deploying: Fixed and resumed
    Degraded --> RollingBack: Rollback decided
    Deploying --> Unknown: Lost telemetry or cluster
    Verifying --> Unknown: Cannot verify status
    Unknown --> Verifying: Observability restored
    RollingBack --> RolledBack: Stable verified
    Converged --> [*]
    RolledBack --> [*]
~~~

Global state should be aggregated from each region's state. A region in the `Unknown` state cannot be counted as `Converged` merely because its last reported status happened to be Healthy.

## 6. Defining Convergence Criteria

Before rollout, define what conditions must pass for a region to be considered converged. A standard criteria set includes:

1. **Artifact:** all serving replicas run the exact image digest or policy-allowed target release.
2. **Workload:** updated/ready/available replica counts meet targets; no old Pods remain beyond the allowed drain window.
3. **Configuration:** config revisions, secret references, and runtime settings match policy.
4. **Health:** readiness, startup, liveness, and smoke tests pass.
5. **Traffic:** gateways/load balancers route to the right backends; error rates and latency within thresholds.
6. **Data:** schemas compatible, replication lag below thresholds, and migrations in a safe state.
7. **Security:** artifacts verified, policies and secrets/certificates valid.
8. **Freshness:** observation data is recent enough to prove current state.

A region is marked `Converged` only when all mandatory gates pass. If workloads run the right version yet the metrics provider is disconnected, the status should be `Unknown` or `Verifying` rather than `Converged`.

Example gate table:

| Gate | Illustrative condition | Evidence |
|---|---|---|
| Artifact | Image digest equals target digest | Pod spec and runtime imageID |
| Workload | Updated replicas = desired replicas; available replicas meet target | Deployment/ReplicaSet status |
| Health | No prolonged readiness failures; smoke tests pass | Probes, events, and synthetic checks |
| Traffic | Routes to target; no old backends outside drain window | Gateway config and access metrics |
| Data | Replication lag below threshold; schema within compatibility range | DB/replication telemetry |
| Config | Exact config revision | Config checksum or application-reported revision |
| Telemetry | Observations newer than freshness threshold | Metric/heartbeat timestamps |

Specific thresholds must be grounded in SLOs and application traits. Do not reuse one fixed threshold set across every region.

## 7. Tracking Wave-Based Rollouts

Wave rollouts control blast radius and surface problems before they spread.

Example:

| Wave | Region | Ratio/scope | Condition to open next wave |
|---|---|---|---|
| 0 | ap-southeast-1 | Internal or small traffic | Health, smoke tests, data, and metrics pass |
| 1 | ap-northeast-1 | Another representative region | Wave 0 stable over observation window |
| 2 | eu-west-1 | Expand remaining region | Wave 1 passes and system-wide capacity suffices |
| Final | All required regions | Complete target | All regions converged or valid exceptions |

Wave order should reflect:

- Regions with varying traffic and risk levels.
- Data residency and data placement.
- Recovery options if the first region fails.
- Differences in dependencies, capacity, or networking.
- Which regions can fail over to one another.

You do not always have to deploy the lowest-traffic region first. A region representative of complex architecture or dependencies may be a better Wave 0 if its blast radius is controlled.

Between waves, leave a long enough observation window to catch slow-burn bugs such as memory leaks, queue lag, cache warm-up, or replication delays. Do not open the next wave merely because the deploy command in the prior wave returned success.

## 8. Measuring Version Drift and Drift Duration

To measure drift, you need a comparable release order. Use pipeline-issued release sequences or ordered release metadata rather than comparing arbitrary version strings.

Key indicators:

**Per-region version drift ratio**

~~~text
Drift ratio =
Ready replicas NOT running target release
------------------------------------------- × 100%
Total Ready replicas of workload
~~~

During intentional rollout windows, drift ratio can be nonzero. Treat it as an error only when it violates wave limits or exceeds deadlines.

**Region version skew**

~~~text
Version skew =
Highest running release sequence
- Lowest running release sequence
~~~

This metric is useful when regions share one release line with clear sequence numbers. Do not use it as a substitute for compatibility checks.

**Drift age**

~~~text
Drift age = Current time - Drift start time
~~~

Drift age helps catch forgotten regions even when the drift ratio is small.

**Convergence coverage**

~~~text
Convergence coverage =
Number of required regions Converged
------------------------------------ × 100%
Total number of required regions
~~~

Regions with valid exceptions must still be tracked explicitly. Do not silently shrink the denominator to make coverage appear 100%.

Example:

| Region | Target sequence | Observed sequence | Drift age | Result |
|---|---:|---:|---:|---|
| ap-southeast-1 | 42 | 42 | 0 min | Converged |
| ap-northeast-1 | 42 | 41 | 18 min | In progress |
| eu-west-1 | 42 | 39 | 95 min | Past deadline |
| us-east-1 | 42 | Unknown | 12 min since last heartbeat | Unknown |

In this example, the system cannot be declared converged. `eu-west-1` needs investigation; `us-east-1` requires telemetry restoration or direct status querying.

## 9. Collecting Telemetry by Region and Release

Every metric, log, or trace used for verification should carry controlled identifiers:

- `region` and `cluster`.
- `service_name` and `namespace`.
- `release_id`, `release_sequence`, and `service_version`.
- `image_digest` or artifact identity.
- `config_revision`.
- `wave` and `rollout_phase`.
- `traffic_type` if distinguishing user, synthetic, or shadow traffic.

Do not place high-cardinality fields like Pod UID, request ID, user ID, or trace ID in metric labels. Those belong in logs/traces.

Illustrative metrics examples:

| Metric | Labels | Meaning |
|---|---|---|
| `service_release_info` | region, cluster, release_id, image_digest | Version reported by workload |
| `service_desired_replicas` | region, service | Target replica count |
| `service_ready_replicas` | region, service, release_id | Ready replicas per release |
| `service_available_replicas` | region, service, release_id | Available replicas per release |
| `service_release_observed_timestamp_seconds` | region, service | Timestamp of latest telemetry |
| `service_config_revision_info` | region, service, config_revision | Loaded config revision |
| `service_replication_lag_seconds` | region, datastore | Data replication delay |
| `service_region_route_requests_total` | region, release_id, route | Requests served per release |

These metric names are illustrative. Standardize instrumentation and verify metric emitters before building dashboards.

### 9.1. Illustrative PromQL

Ready replicas by region and release:

~~~promql
sum by (region, release_id) (
  service_ready_replicas{service="catalog-api"}
)
~~~

Available replicas vs. desired:

~~~promql
sum by (region) (
  service_available_replicas{service="catalog-api"}
)
/
sum by (region) (
  service_desired_replicas{service="catalog-api"}
)
~~~

Age of latest telemetry per region:

~~~promql
time() -
max by (region) (
  service_release_observed_timestamp_seconds{
    service="catalog-api"
  }
)
~~~

Request rate by region and release:

~~~promql
sum by (region, release_id) (
  rate(service_region_route_requests_total{
    service="catalog-api",
    traffic_type="user"
  }[5m])
)
~~~

Replication lag per region:

~~~promql
max by (region) (
  service_replication_lag_seconds{
    datastore="catalog-db"
  }
)
~~~

These queries are examples using custom metrics; substitute names and labels matching your actual system. If metrics have no fresh samples, Prometheus may return stale data or absent series; dashboards must clearly show `Unknown` rather than treating missing values as 0.

### 9.2. Logs and Traces

Access logs and traces should record release ID, region, cluster, image version, and config revision. When investigating a single-region error:

1. Locate the failing request by trace ID.
2. Identify the selected region and gateway.
3. Inspect the backend's version and config revision.
4. Cross-check against the release manifest and wave.
5. Inspect dependencies, database replicas, and caches in that region.
6. Compare against a healthy region to find differences.

Do not rely on Pod names to identify releases long term because Pods get replaced. Use release metadata and image digests.

## 10. Verifying Kubernetes Status Across Multiple Clusters

Each Kubernetes cluster must be queried via its corresponding context. Example commands:

~~~bash
kubectl --context=prod-ap-southeast-1   rollout status deployment/catalog-api -n production --timeout=10m

kubectl --context=prod-ap-southeast-1   get deployment catalog-api -n production -o wide

kubectl --context=prod-ap-southeast-1   get pods -n production -l app=catalog-api   -L version,release-id

kubectl --context=prod-ap-southeast-1   get events -n production --sort-by=.lastTimestamp
~~~

Repeat for each region context. Scripts or release orchestrators can aggregate outputs, provided every line clearly records its context/cluster.

Verify:

- Deployment generation and `observedGeneration`.
- Desired, updated, ready, and available replicas.
- Image spec and runtime `imageID`.
- Pod conditions, restart counts, and events.
- ConfigMap/Secret revisions or checksums reported by the application.
- Service selectors, EndpointSlices, and target health.
- Rollout status and completion timestamp.

The Kubernetes API in each cluster only reports that cluster's state. Aggregating across regions and confirming convergence is the responsibility of the higher-level orchestration layer.

## 11. Data Compatibility and Replication Lag Across Regions

A system can run the exact same image in every region yet still be unsafe if schemas or data are incompatible.

Distinguish:

- **Schema version:** migrated data structure.
- **Replication state:** how far data has replicated to other regions.
- **Application compatibility:** which code versions can read/write which schemas and record formats.
- **Event compatibility:** whether producers/consumers across regions understand each other's message formats.

With active-active databases, schema changes must stay compatible with writers active across regions. If one region already writes a new field or format that an old region does not understand, failover can break requests or prevent data processing.

A safe workflow typically uses Expand–Migrate–Contract:

1. Expand schemas in a way compatible with old versions.
2. Verify migrations and replication across regions.
3. Deploy the new application in waves.
4. Monitor read/write and event compatibility.
5. Shift all workloads onto the new code.
6. Contract schemas only when no old region or consumer still depends on them.

Do not treat 0 replication lag as the sole condition. Some systems use asynchronous replication and tolerate bounded lag. Set thresholds according to RPO/RTO, data type, and business requirements.

## 12. Failover While Regions Have Version Skew

Failover mid-rollout is a scenario that must be rehearsed. A backup region may be on an older version per wave policy, yet still must be compatible enough to receive traffic.

Before shifting traffic to another region, verify:

- Target region has enough capacity to absorb extra load.
- Version and config are compatible with current requests/clients.
- Schemas and message formats readable by the target region are compatible with already-written data.
- Replication lag meets RPO.
- Secrets, certificates, DNS, network policies, and dependencies are ready.
- Health checks and synthetic transactions pass.
- Routing and failback policies are clear.

If the target region runs an older version, inspect the compatibility matrix. Never fail over solely because an endpoint is alive.

| Source region | Target region | Pre-failover checks |
|---|---|---|
| 4.8.2 | 4.8.2 | Config, data lag, capacity, and routing |
| 4.8.2 | 4.8.1 | Backward compatibility with new data and API contracts |
| 4.8.2 | 4.7.9 | Acceptable only if support policy and schema compatibility allow |
| Unknown | 4.8.2 | Verify data freshness, replication, and source state before deciding |

A release may require upgrading backup regions before expanding primary-region traffic. This lowers the risk of failing over to an incompatible version.

## 13. Multi-Region Rollback

Rollback is not necessarily a global command. You may need to roll back one region, one wave, or the entire release depending on error scope.

A workflow:

1. Halt expansion to the next wave.
2. Identify the failing region and affected traffic scope.
3. Confirm the stable release, image digest, and config revision remain available.
4. Verify the stable version can read current data/schemas.
5. Shift traffic or roll back workloads in the affected region.
6. Verify health, routing, metrics, and replication.
7. Decide whether to keep healthy regions on the new version or roll back uniformly per policy.
8. Update desired state and checkpoints so controllers do not redeploy the broken version automatically.
9. Confirm all regions return to valid policy states.

If rolling back only one region, check that the remaining version skew fits inside the compatibility window. If data has already been written in an incompatible new format, rolling back code may be unsafe; forward-fix or a dedicated recovery migration may be required.

Do not delete old images, manifests, or release metadata before the rollback window and artifact retention expire.

## 14. Post-Deployment Convergence Verification Runbook

**Step 1 – Lock target release**

- Record release ID, sequence, image digest, config revision, and schema compatibility.
- List required regions and waves.
- Document exceptions or regions permitted to defer.
- Define convergence gates and freshness thresholds.

**Step 2 – Collect per-region state**

- Read workload status and runtime image digest.
- Read config revision.
- Read routing, target health, and request share.
- Read schema version and replication lag.
- Record timestamps of each telemetry source.

**Step 3 – Classify drift**

- Expected drift within the current wave.
- Unexpected drift from failed rollouts or config skew.
- Data/config/traffic drift.
- Unknown due to stale telemetry or unreachable region.

**Step 4 – Evaluate gates**

- Artifact matches.
- Workloads Ready/Available.
- Smoke tests and SLOs pass.
- Traffic routes accurately.
- Data/schema compatibility passes.
- Telemetry is fresh enough.
- Exceptions remain valid and properly scoped.

**Step 5 – Open next wave or handle faults**

- Open the next wave only when the previous wave meets criteria.
- Hold rollout if unexplained drift remains.
- Stop or roll back when guardrails fail.
- Never mark Converged when a required region is Unknown.

**Step 6 – Close release**

- Confirm required region coverage.
- Save final state snapshot by release ID.
- Record active exceptions and expirations.
- Retain artifacts and stable revisions through the rollback window.
- Publish results report and approved remaining drift.

## 15. Practice: Tracking Three Regions and Verifying Convergence

Execute in a lab or staging environment with three simulated clusters/regions, one service, and one release ID.

**Step 1 – Prepare baseline**

- Record version, image digest, config revision, and replica count per region.
- Define release sequence and waves.
- Build a dashboard by region, version, and release ID.
- Set freshness and replication lag thresholds.

**Step 2 – Deploy by wave**

- Deploy the first region.
- Wait for workloads, health, and smoke tests to pass.
- Proceed to the second and third regions per policy.
- Record start/end timestamps for each wave.

**Step 3 – Introduce controlled drift**

- Keep one Pod on an old image in the lab or delay one region's rollout.
- Introduce a skewed config revision in one region.
- Make one region's telemetry stale during the test window.
- Observe the system classifying Expected, Unexpected, and Unknown.

**Step 4 – Verify convergence gates**

- Compare image digests and config revisions.
- Inspect updated/ready/available replicas.
- Inspect routing and actual traffic.
- Inspect schema compatibility and replication lag.
- Confirm stale regions are not marked Converged.

**Step 5 – Test failover and rollback**

- Simulate the primary region losing serving capability.
- Check compatibility of a target region running a different version.
- Shift traffic in the lab.
- Roll back one region or one wave.
- Confirm the release controller does not automatically reapply the rolled-back version.

**Step 6 – Wrap up**

- Bring regions to target or approved exception states.
- Verify convergence coverage.
- Archive report and evidence by release ID.

### Record Form

| Item | Result to record |
|---|---|
| Release | Release ID, sequence, image digest, and config revision |
| Region / wave | Region, cluster, wave, and target |
| Observed version | Version, digest, and replicas per version |
| Drift | Type, ratio, duration, and cause |
| Freshness | Last telemetry timestamp per region |
| Workload | Desired, updated, ready, and available replicas |
| Traffic | Routes, target health, and observed request share |
| Data | Schema version, replication lag, and compatibility |
| Failover | Source/target regions, versions, and outcome |
| Rollback | Scope, stable target, timing, and verification |
| Convergence | Regions passing / total required regions |
| Conclusion | Converged / Degraded / Blocked / Unknown and rationale |

## 16. Completion Criteria

A multi-region deployment is verified as converged when the operations team demonstrates:

- Release ID, release sequence, image digest, and config revision are clearly identified.
- Each region has its own desired state and observed state.
- Expected drift is distinguished from unexpected drift and Unknown.
- Wave rollouts advance only when prior regions pass defined gates.
- Workloads, artifacts, configs, and traffic in each region match policy.
- Health checks, smoke tests, and SLOs meet requirements.
- Schemas, events, and data remain compatible while multiple versions coexist.
- Replication lag and failover readiness stay within thresholds.
- Telemetry is fresh enough; regions without observability are not marked Converged.
- Rollback can be executed per region/wave without being overwritten by controllers.
- Final report includes convergence coverage, drift age, exceptions, and evidence per release ID.

Multi-region deployment does not require every region to switch versions at the exact same instant. It requires every divergence to have a clear reason, deadline, and compatibility boundary. When desired state, observed state, and telemetry are tracked per region, operations teams can distinguish normal progress from abnormal drift, verify convergence with evidence, and handle failover or rollback safely.
