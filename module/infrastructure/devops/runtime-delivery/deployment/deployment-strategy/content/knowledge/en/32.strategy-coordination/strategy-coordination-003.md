# Executing Canary Per Ring or Region in a Large Campaign

> **Chapter:** Strategy Coordination  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime requirements, resources, and risk levels; learners practice shifting traffic, checking health, observing releases, ensuring data compatibility, and rolling back on Kubernetes or cloud.

A large release campaign can span multiple regions, zones, Kubernetes clusters, VM groups, tenants, or service groups. If a new version is enabled across the entire scope simultaneously, a small bug can impact many customers and multiple failure domains. Canary reduces the blast radius by directing a small portion of traffic or a cohort to the new version, observing outcomes, and expanding step by step.

In large campaigns, Canary should be organized by **rings (waves)** and **regions (failure domains)**. Each region has different capacity, traffic, dependencies, latency, and peak schedules. A successful canary in the first region does not prove all remaining regions are safe. Therefore, separate promotion decisions are needed per ring/region alongside a campaign-wide set of criteria to ensure consistent progress and rollback capability.

After this lesson, learners can:

- Design a multi-ring and multi-region Canary campaign.
- Distinguish ring, wave, region, cohort, and traffic slice.
- Select a representative region/canary cohort with bounded blast radius.
- Allocate traffic by actual requests, tenant, zone, or user group.
- Calculate capacity when the candidate receives traffic and during failback.
- Build promotion gates based on SLOs, business metrics, sample size, and bake time.
- Observe metrics simultaneously by region, release, cohort, and dependency.
- Coordinate rollout with database/schema, message contracts, caches, and sessions.
- Handle localized single-region failures without automatically propagating them to other regions.
- Orchestrate pause, abort, rollback, and roll-forward in a multi-ring campaign.
- Record evidence, state, and decision authority for every release step.

## 1. Canary in a large campaign

Canary is a method of testing a new version on a subset of traffic or a small target group before expanding. The candidate (new version) runs alongside stable (current version). Traffic is routed in a controlled manner to the candidate, and the two groups are compared under the same workload type and time window.

In a large campaign, four dimensions must be distinguished:

| Dimension | Meaning | Example |
|---|---|---|
| Region | Geographically or control-plane independent deployment area | `ap-southeast-1`, `eu-west-1` |
| Ring/wave | Target group released sequentially | `internal`, `pilot`, `broad`, `fleet` |
| Cohort | Selected traffic or customer group | `employee`, `pilot tenant`, `1% requests` |
| Release stage | Traffic/capacity step for the candidate | `1%`, `5%`, `20%`, `50%`, `100%` |

A region can contain multiple rings; each ring can ramp traffic through multiple stages. A campaign can run canary in a pilot region first, then repeat a small canary in each subsequent region. This approach catches both artifact-wide defects and single-region issues.

### 1.1. A ring is not a traffic percentage

A ring defines **which targets are allowed to receive the release**. A traffic percentage defines **how many requests are sent to the candidate** within those targets.

For example, a pilot ring has 10% of the instances in a region. If the load balancer distributes requests by connection, that instance group may receive 10% of traffic or more/less depending on sessions, connection lifetime, and routing policy. Never infer traffic share solely from replica ratio.

Similarly, a 5% traffic canary does not mean the candidate only needs 5% capacity. If the request mix of that 5% is heavier than the rest or uses sticky sessions, load on the candidate can exceed projections.

### 1.2. Campaign, wave, and stage

- **Campaign:** the overall release effort with a single release ID, artifact/config revision, and objective.
- **Wave:** a group of regions or targets processed sequentially.
- **Ring:** a target cohort with similar trust levels or blast radius.
- **Stage:** an incremental traffic/capacity step inside a ring.
- **Bake window:** the duration a stage is held to gather sufficient data and observe delayed failures.
- **Promotion:** the decision allowing progression to the next stage/ring.

A campaign can be represented as a region × ring × stage matrix. Each cell has its own state: `pending`, `running`, `baking`, `promoted`, `paused`, `aborted`, or `rolled back`.

## 2. Choosing how to organize Canary across regions

There are three common patterns. Choose based on inter-region independence, routing mechanisms, and failover capability.

### 2.1. Pilot region first, then per-region canary

1. Choose a pilot region with representative traffic and a bounded blast radius.
2. Run a small canary inside the pilot region.
3. Expand the candidate in the pilot region across defined stages.
4. Once the pilot passes its gates, move to the next region.
5. In each new region, start again with a small cohort and its own bake window.
6. Expand fleet-wide only after required regions meet criteria.

The advantage is easy regional fault isolation and reduced likelihood of a global issue impacting everything at once. The drawback is a longer campaign and needing to keep old/new versions compatible for longer.

### 2.2. Simultaneous canary across multiple regions

You can start the candidate at a small percentage in multiple regions if:

- Artifacts and configs are identical.
- Each region has sufficient independent capacity.
- Telemetry separates by region and release.
- Routing can pause/roll back per region.
- Dependencies and the data plane do not create a global blast radius.

This pattern yields faster insight into geographic differences, but increases total blast radius. If a bug resides in the shared artifact, multiple regions are affected before enough data exists to decide.

### 2.3. Global ring-based canary

A ring can encompass similar cohorts across multiple regions, such as internal users or pilot tenants. The next ring expands to a broader set of customers or workloads.

This pattern is useful when cohorts are globally identified and traffic can be routed by identity. However, ensure cohorts do not cluster into one region or shard, and handle cases where users/sessions move across regions.

### 2.4. Comparing orchestration patterns

| Pattern | Blast radius | Learning speed | Complexity | Best suited when |
|---|---|---|---|---|
| Pilot region then sequential | Lower | Slower | Moderate | Regions have independent failure domains |
| Small simultaneous multi-region canary | Broader | Fast | High | Need early detection of geographic differences |
| Global cohort ring | By identity/cohort | Fast if traffic suffices | High | Global routing and stable cohorts exist |
| Single fleet-wide expansion | Very broad | No safe learning phase | Low orchestration, high risk | Not Canary; only when full blast radius is accepted |

No single pattern fits every campaign. You can combine sequential pilot regions with ring cohorts inside each region.

## 3. Selecting canary regions and cohorts

### 3.1. Criteria for selecting the first region

The pilot region should have:

- Sufficient traffic volume and a representative request mix for meaningful samples.
- Spare capacity for the candidate to receive traffic without overloading stable.
- Dependencies and topology similar to remaining regions.
- Full observability capable of separating candidate/stable.
- Independent routing and rollback controls.
- On-call coverage throughout the entire bake window.
- Acceptable blast radius if the candidate fails.

Do not default to picking the lowest-traffic region. Too small a region may not generate enough samples, while a region with atypical traffic may not represent the fleet. You can pick a lower-risk region, provided you verify it is sufficiently similar to later regions.

### 3.2. Region tiering

Before the campaign, group regions by characteristics:

| Group | Characteristics to consider | How to incorporate into campaign |
|---|---|---|
| Large traffic | High RPS, many tenants, large peaks | Suitable as pilot if headroom and controls are strong |
| Low traffic | Low sample rate, irregular bursts | Use longer canary durations |
| High latency | Network distance or distant dependencies | Set dedicated latency gates against regional baseline |
| Specialized dependency | Dedicated DB/cache/broker or quotas | Canary independently and verify corresponding dependencies |
| Regulatory/data boundary | Different data residency or policies | Treat as a separate wave, verify policies upfront |
| Limited capacity | Hard to scale or low quotas | Pre-scale, use smaller batches, and check failback |

### 3.3. Selecting cohorts

Canary cohorts can be based on:

- Random request percentage.
- Opt-in pilot tenants or accounts.
- Employee/internal users.
- Headers, cookies, or user ID hash.
- A group of instances/Pods/VMs.
- A specific zone or shard.
- A set of operations or API routes.

Cohorts should remain stable throughout the test. If the same user constantly flips between stable and candidate, sessions/caches/state can make results hard to interpret. With session affinity, verify both session lifetime and version-switching behavior.

### 3.4. Avoiding biased cohorts

An internal cohort often has a different request mix than real customers. A read-only traffic cohort does not prove write paths are safe. A cohort of only small tenants does not represent large-data tenants.

Ensure the candidate receives key request classes in sufficient proportions for evaluation:

- Reads/writes and complex queries.
- Small and large tenants.
- Synchronous requests and background jobs.
- Zone/availability paths.
- APIs with different dependencies.
- Business flows with side effects.

## 4. Routing traffic to the candidate

Canary can route by request, connection, session, user, tenant, or target. You must know the exact unit the router splits on.

### 4.1. Traffic weights

Example stages:

| Stage | Candidate traffic | Stable traffic | Objective |
|---|---:|---:|---|
| Smoke | 0.1% or test-only | Remainder | Verify routing and startup |
| Canary 1 | 1% | 99% | Early detection of severe errors |
| Canary 2 | 5% | 95% | Gather more samples and check dependencies |
| Canary 3 | 20% | 80% | Verify capacity and request mix |
| Canary 4 | 50% | 50% | Near-equal load comparison |
| Promote | 100% | 0% | Candidate becomes the new stable |

Percentages are illustrative. Appropriate shares depend on volume, risk tolerance, sample size, rollback capability, and capacity.

### 4.2. Request-based vs. connection-based routing

Request-based routing can split ratios closely to request counts. Connection-based routing splits by connection; with HTTP/2, gRPC, WebSocket, or keep-alive, a single connection can carry many requests. Thus, a 10% connection weight does not equal 10% of requests.

Check:

- Whether the router applies weights per request or per connection.
- Whether session affinity pins clients to stable.
- Whether DNS caching or client-side load balancing slows traffic shifts.
- Whether connection draining and long-lived connections delay candidate exposure growth.
- Whether internal routes bypass the gateway.

### 4.3. Tenant/user-based canary

Routing by tenant/user maintains a consistent experience, though it can create biased samples. Use deterministic hashing and explicit allow/deny lists. Ensure users do not inadvertently switch cohorts mid-workflow when session consistency is required.

### 4.4. Region-based canary

Regional routing can rely on DNS, global load balancers, anycast, service mesh, or gateways. With DNS, TTLs and resolver caches can prevent traffic from shifting immediately. With global load balancers, failover policies might automatically shift traffic away from a failing region to another region, skewing samples/capacity.

During canary, record the actual request share per region/candidate; do not record only the configured weight.

## 5. Capacity and failback per region

Each region needs enough capacity for both candidate and stable while running in parallel. Failback state must also be calculated, because when a candidate is rejected, all candidate traffic must return to stable.

### 5.1. Candidate capacity

Let:

- \(L_r\): total offered load of region \(r\).
- \(p\): actual traffic fraction routed to the candidate.
- \(C_{c,r}\): sustainable capacity of the candidate in the region.
- \(C_{s,r}\): sustainable capacity of stable in the region.

Expected load:

\[
L_{c,r}=pL_r
\]

\[
L_{s,r}=(1-p)L_r
\]

Basic condition:

\[
L_{c,r}\leq C_{c,r},\quad L_{s,r}\leq C_{s,r}
\]

Use sustainable capacity at SLO and add headroom for bursts/retries. Do not use peak benchmarks as \(C\).

### 5.2. Failback capacity

When the candidate is rejected, stable must re-absorb \(pL_r\). If stable is running near capacity, rolling back traffic can overload stable even though the candidate has been isolated.

Check:

- Does stable have enough capacity for 100% of regional load?
- Can the candidate be drained without causing a retry storm?
- Does stable need pre-scaling before increasing canary percentage?
- Do the HPA/Autoscaler have enough quota and time to scale out?
- Can databases/caches/brokers handle traffic returning to stable?

### 5.3. Regional capacity example

A region receives 10,000 req/s. Stable has a sustainable capacity of 12,000 req/s, and the candidate has a capacity of 2,000 req/s at SLO. At the 10% stage, the candidate receives 1,000 req/s and stable receives 9,000 req/s. Both have enough capacity by simple arithmetic.

If the candidate fails and all traffic returns to stable, stable receives 10,000 req/s—still under 12,000 req/s, leaving 2,000 req/s headroom. If retries jump by 15%, load could reach 11,500 req/s, still within the assumed capacity; however, actual resource/dependency limits and tail latency must be checked.

If stable only had a capacity of 9,500 req/s, a 10% canary could run, but a 100% failback would be unsafe. Before running canary, pre-scale stable or shed offered load/limit concurrency so rollback remains viable.

### 5.4. Global capacity does not replace regional capacity

Spare capacity in one region does not automatically help another region if routing, data locality, quotas, or dependencies prohibit it. Calculate per region first, then aggregate globally.

If cross-region failover is used, also account for:

- Cross-region bandwidth and latency.
- Database replication lag and write authority.
- Session/token affinity.
- Data residency and compliance.
- Quota and capacity of the failover target region.
- Retry/reconnect surges when clients switch endpoints.

## 6. Promotion gates per ring/region

Do not promote based solely on a global dashboard. A high-traffic region can mask failures in a smaller region; a fleet-wide average metric can look fine while one cohort is failing heavily.

### 6.1. Three gate layers

**Candidate gate:** is the candidate actually running the right release/config and receiving the intended traffic?

- Correct image/artifact digest.
- Correct config/secret revision.
- Verified runtime version.
- Candidate health/readiness passing.
- Actual request share matches configured weight.

**Regional gate:** does the current region meet SLOs and capacity?

- p95/p99 latency and error rate.
- Business success/transaction correctness.
- Candidate/stable comparison by request class.
- CPU/memory/network/disk and connection pools.
- Database/cache/broker/external dependencies.
- Queue age, retries, timeouts, and saturation.
- Sufficient failback capacity remaining.

**Campaign gate:** can the overall campaign advance to the next wave?

- Required regions have passed regional gates.
- No paused/unknown region is being skipped.
- Artifacts/configs match, or differences are explicitly declared.
- Dependencies and schemas remain compatible during mixed-version windows.
- Error budgets and change windows remain suitable.
- On-call/rollback coverage for the next wave is ready.

### 6.2. Sample thresholds

Thresholds must be derived from the service's SLO/baseline. Illustrative example:

| Metric | Sample promotion condition | Sample hold/abort condition |
|---|---|---|
| Error rate | No significant increase vs. stable and below SLO | Exceeds hard error threshold |
| p99 latency | Within SLO and no significant regression | Continuously exceeds SLO |
| Business success | No drop vs. control | Invariant or success rate violated |
| Capacity | Per-instance utilization below target | Saturation or insufficient failback headroom |
| Dependency | DB/cache/broker retain headroom | Pool/quota/lag exceeds hard limit |
| Queue | Age/lag stable | Backlog continuously growing |
| Health | Candidate Ready/Available | Candidate unhealthy or runtime mismatch |
| Telemetry | Sufficient samples and dimensions | Missing data or unclear cohort |

Do not apply one fixed CPU, latency, or error rate number across all regions. A region with higher baseline latency due to network distance needs its own regional SLO, while still detecting regressions against that baseline.

### 6.3. Sample size and error rate

A 1% canary in a low-traffic region may generate too few requests to catch rare errors. Seeing zero errors in 100 requests does not prove the error rate is zero.

In a simple model, if \(n\) independent requests are observed with zero errors, the "3/n" rule of thumb gives the 95% upper bound on the error rate. For example, zero errors in 3,000 requests gives an upper bound of roughly 0.1%. This is an approximation assuming independent requests and steady conditions; real traffic may be correlated by user, tenant, or time.

Therefore, gates should consider:

- Minimum request/transaction count.
- Minimum observation duration.
- Number of represented tenants/users/cohorts.
- Request mix and business outcomes.
- Rare error events or delayed side effects.

If samples are insufficient, extend the bake window or increase exposure under control. Never promote merely because time expired when data is insufficient.

### 6.4. Bake window

The bake window should cover relevant load patterns and delays:

- Warm-up/cache fill.
- A peak traffic cycle.
- Periodic background or batch jobs.
- Token/session expiry if the release touches auth/sessions.
- Queue processing and retry delays.
- Database replication/async processing.
- Billing/reporting or late-completing tasks.

Waiting a full day is not required for every service. Choose durations based on failure modes and business cycles.

## 7. Observability by region, ring, and release

### 7.1. Required dimensions

Every critical metric should be sliceable by:

- Campaign ID and release ID.
- Region, zone, and cluster.
- Ring, stage, and cohort.
- Stable/candidate and image digest.
- Service/endpoint/request class.
- Tenant or customer segment at controlled cardinality.

If candidate and stable cannot be separated, canary comparisons cannot be trusted.

### 7.2. Regional dashboard

Each region's dashboard should display:

1. Offered/achieved RPS and actual candidate traffic share.
2. p50/p95/p99 latency by stable/candidate.
3. Errors, timeouts, retries, and business success.
4. Ready/Available replicas and unhealthy targets.
5. CPU, memory, network, disk, thread/connection pools.
6. Database QPS/connections/locks/replication lag.
7. Cache hit/miss and broker lag/queue age.
8. Failback headroom and autoscaler status.
9. Release/config revision and stage elapsed time.

### 7.3. Global campaign dashboard

The campaign-wide dashboard should aggregate:

- Status per region × ring × stage.
- Count of promoted/paused/aborted/pending regions.
- Actual candidate exposure by real requests.
- Error budget consumption.
- Regions with active alerts or telemetry gaps.
- Release/config digest consistency.
- Wave progress and remaining bake time.
- Failback capacity in each region.

Global aggregation shows progress, but promotion decisions still require regional evidence.

### 7.4. Never let aggregates obscure failures

For example, region A has 90,000 requests/min and 0.1% errors; region B has 1,000 requests/min and 10% errors. The global error rate is around 0.21%, which might still sit under a global hard threshold of 0.5%, while region B is experiencing a severe incident.

Therefore, use both global gates and regional hard gates. A critical region must never be masked by another region's volume.

## 8. Coordinating data and dependencies in a multi-region campaign

Canary routinely runs multiple versions simultaneously. In multi-region campaigns, the mixed-version window can be longer because waves do not finish at the same time.

### 8.1. Database schema compatibility

Apply the expand-and-contract strategy:

1. Expand the schema so both old and new versions can read/write.
2. Deploy new code compatible with both old and new schemas.
3. Canary in the pilot region and observe read/write behavior.
4. Expand region by region as gates pass.
5. Wait until all old versions are removed and all regions have converged.
6. Contract the schema in a separate release after confirming no old consumers remain.

Do not run compatibility-breaking migrations before older regions are updated. Code rollback cannot restore deleted or irreversibly transformed data.

### 8.2. Replication lag and write authority

In multi-region deployments, verify:

- Which region is the writer for the data.
- Whether replication lag affects read-after-write.
- Whether candidate and stable share the same serialization/schema contract.
- Whether failover could switch the writer during canary.
- Whether rollback leaves the old version able to read records written by the new version.

Do not use canary traffic to test changing write authority without a consistency/fencing plan.

### 8.3. Message/event contracts

If the candidate emits or consumes messages:

- Old versions must be able to read new messages during the mixed-version window, or vice versa.
- Schema registry/contracts must support consumer compatibility.
- Queue retries and dead-letter behavior are monitored.
- Do not run two competing consumer groups over the same messages unless semantics allow it.
- Idempotency keys and side effects must remain consistent across rollbacks.

### 8.4. Cache and session

Changes to cache keys/serialization can cause candidate and stable to read different data. Session/token format changes can cause errors when users move across regions or versions. Use versioned keys, dual-read/dual-write, or compatible migrations when needed.

### 8.5. Dependency rollout

If candidate service A depends on candidate service B in another region, document the dependency matrix. Avoid letting service A's canary receive traffic before dependency contracts are ready. For multi-service releases, promotion gates may need to validate the entire dependency chain.

## 9. Orchestrating campaigns with a state machine

Multi-region campaigns should not rely on manual notes or someone remembering the order. Use a state machine with explicit states, controlled transitions, and audit logs.

### 9.1. Suggested states

| State | Meaning | Transition condition |
|---|---|---|
| `Planned` | Campaign defined | Artifacts/configs/targets pinned |
| `Preflight` | Checking capacity, compatibility, routing, telemetry | All preflight gates pass |
| `Canary` | Candidate receiving small traffic | Routing confirms actual exposure |
| `Baking` | Holding stage to collect data | Sufficient samples and time |
| `Promotable` | Regional/campaign gates pass | Release owner approves promotion |
| `Promoted` | Stage or region expanded | Release/traffic state recorded |
| `Paused` | Expansion paused | Reason, owner, and next review recorded |
| `Aborted` | Candidate stopped in campaign | Candidate rejected or campaign canceled |
| `RollingBack` | Returning traffic/targets to stable | Stable takes load and health passes |
| `RolledBack` | Candidate removed from traffic | Runtime/routing verified |
| `Completed` | Campaign finished | All required scopes pass and evidence saved |

### 9.2. Illustrative campaign manifest

~~~yaml
campaign:
  id: checkout-2026-11-wave-a
  release: checkout-v18
  artifact_digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
  config_revision: checkout-config-42
  strategy: regional-canary
  regions:
    - name: region-a
      order: 1
      required: true
      stages:
        - candidate_request_weight: 1
          min_requests: 3000
          min_bake_minutes: 15
        - candidate_request_weight: 5
          min_requests: 10000
          min_bake_minutes: 30
        - candidate_request_weight: 20
          min_requests: 30000
          min_bake_minutes: 30
    - name: region-b
      order: 2
      required: true
      stages:
        - candidate_request_weight: 1
          min_requests: 3000
          min_bake_minutes: 15
        - candidate_request_weight: 5
          min_requests: 10000
          min_bake_minutes: 30
  gates:
    regional_slo_required: true
    global_slo_required: true
    business_invariants_required: true
    failback_capacity_required: true
  failure_policy:
    pause_remaining_regions: true
    rollback_failed_region_first: true
    require_owner_for_resume: true
~~~

This is an illustrative structure, not a standard schema for any specific tool. Request counts, weights, and bake times must be calibrated to actual traffic. If region B fails a gate, the campaign must pause expanding subsequent regions per agreed policy.

### 9.3. Idempotency and concurrency control

The orchestrator needs:

- Unique campaign ID.
- Immutable release/artifact/config revisions.
- One owner/lock per region or scope.
- Idempotent actions so retries do not duplicate operations.
- Timeouts and deadlines per stage.
- Audit log for every transition.
- Fencing tokens or generations so stale workers cannot overwrite newer decisions.
- State reconciliation if the controller restarts.

Do not let two pipelines concurrently modify routing weights or scale the same region without coordination. If the control plane loses connectivity, hold a safe state and never auto-promote.

### 9.4. Pause the whole campaign or just one region?

Policies must be defined upfront:

- **Pause region:** evidence indicates a localized failure, other regions are independent, and campaign policy permits continuing.
- **Pause wave/global:** failure may involve the artifact, schema, shared dependency, or global control plane.
- **Abort campaign:** release has a common regression, data corruption, or severe business invariant violation.

When failure scope is not yet known, default to holding promotion in unstarted regions during triage. Do not expand the blast radius to collect more data when the bug may be artifact-wide.

## 10. Per-region pause, rollback, and failback

Campaign rollback may require rolling back regions in a specific order. First halt exposure growth, then return candidate traffic to stable and verify capacity/health.

### 10.1. Handling sequence

1. Freeze promotion and preserve release/config evidence.
2. Determine whether the failure is localized to one region or affects shared artifacts/dependencies.
3. Reduce candidate traffic to 0 in the failing region or route to stable.
4. Drain candidate connections/sessions per tested timeouts.
5. Monitor stable absorbing traffic and dependency load.
6. Verify errors, latency, business success, and queues return to baseline.
7. If the bug is potentially global, pause un-deployed or un-promoted regions.
8. Roll back code/config/data only when compatibility and recovery plans allow.
9. Record each region's state and next decision.

### 10.2. Traffic rollback vs. artifact rollback

Returning candidate traffic to stable does not require deleting or reverting the candidate artifact immediately. With Canary, you can keep the candidate unrouted for investigation. Deleting Pods/VMs can destroy logs, core dumps, or forensic evidence; preserve evidence before cleanup.

### 10.3. Regional rollback

If the failure occurs only in region B:

- Set region B's candidate weight to 0.
- Keep region A on stable/candidate per the campaign owner's decision.
- Do not automatically roll back globally if data/schema and dependencies are independent.
- Evaluate whether region B differs in config, quota, traffic mix, or data shape.
- Resume other regions only after ruling out a shared defect.

### 10.4. Global rollback

If the bug is in a shared artifact, protocol, schema, or shared dependency:

- Freeze all unstarted waves.
- Shift traffic in canarying regions back to stable if stable is compatible.
- Verify failback capacity per region.
- Synchronize versions/configs and verify business invariants.
- Check queues/async jobs produced while the candidate was running.

### 10.5. Unsafe rollback

If the candidate wrote incompatible data or ran a schema-breaking migration, rolling back the binary can make things worse. In that case:

- Keep traffic on the version capable of reading current data.
- Stop writes producing further bad data if business policy permits.
- Use a roll-forward or compatible repair/migration.
- Restore data from backup per verified procedures if needed.
- Never delete data or roll back schemas using ad hoc commands.

## 11. Multi-region-specific failure modes

### 11.1. Unrepresentative pilot region

The pilot has a simple request mix, few large tenants, or no peak traffic, so the candidate passes. Later regions have different data shapes or traffic patterns that trigger failures. Mitigate via region tiering and selecting cohorts representative of failure modes.

### 11.2. Global metrics hiding regional regressions

High volume from healthy regions makes the global average look good. Use regional hard gates, percentiles, and per-region business metrics.

### 11.3. Routing weight differing from actual traffic

DNS caching, sticky sessions, long-lived connections, or client-side routing cause the candidate to receive a different percentage than configured. Track actual request share and session cohorts.

### 11.4. Failback overloading stable

The candidate causes errors, but stable lacks capacity to absorb all traffic back. Calculate failback before starting canary; retain surge capacity or shed load during recovery.

### 11.5. Cross-region failover skewing samples

A global load balancer automatically diverts traffic away from a failing candidate region. That region's dashboard shows lower requests while another region sees a load spike. Track origin region, serving region, and routing decisions separately.

### 11.6. Out-of-sync dependency versions

A new service in region A calls an old dependency in region B. If contracts are incompatible, failures may appear only on cross-region paths. Canary must cover real dependency routes.

### 11.7. Data replication lag

A candidate reading from a lagging replica or writing across regions can produce consistency errors that surface only after a delay. Measure replication lag, read-after-write, and conflicts/retries.

### 11.8. Control plane or orchestrator disconnect

If the orchestrator stops receiving health reports, never treat that as a pass. Mark status `Unknown`/`Paused`, keep traffic weights safe, and require reconciliation from actual state.

### 11.9. Clock skew and telemetry delay

Metrics/logs/traces across regions may arrive late or have clock skew. Synchronize clocks, track event timestamps and ingestion timestamps, and never promote before data has fully arrived.

### 11.10. Differing quotas/capacities

A region may fail to scale due to quotas or instance-type capacity. Do not copy pilot batch sizes verbatim across all regions. Recalculate capacity, surge, and failback per region.

## 12. Runbook for orchestrating a large Canary campaign

### 12.1. Campaign-wide preflight

1. Pin release ID, artifact digest, config revision, and feature flag revision.
2. List regions, zones, clusters, rings, and target scopes.
3. Verify database/schema/message contract compatibility across the mixed-version window.
4. Check stable, candidate, and failback capacity per region.
5. Check quotas, autoscalers, subnets/IPs, storage, and dependencies.
6. Verify routing can be controlled per region/cohort.
7. Verify dashboards/alerts include region, release, and stable/candidate dimensions.
8. Set minimum samples, bake windows, and warning/pause/abort thresholds.
9. Identify campaign owner, regional owners, and rollback authority.
10. Check change windows, on-call coverage, and runbooks.

### 12.2. Per-region execution

1. Select the ring/targets for the current region.
2. Run smoke tests with test traffic or very small exposure.
3. Verify candidate runtime version and actual routing share.
4. Ramp traffic through defined stages.
5. Hold the bake window, collect enough samples, and compare candidate to stable.
6. Verify regional SLOs, business outcomes, capacity, and dependencies.
7. Record promote/hold/pause/abort decision with evidence.
8. If promoted, advance to the next stage or mark the region complete.
9. If failed, fail back the region and assess impact scope before continuing the campaign.

### 12.3. Campaign closure

1. Verify all required regions are complete.
2. Verify actual candidate exposure is 100% across target scopes.
3. Confirm no old targets are still receiving unintended traffic.
4. Maintain a post-promotion fleet-wide bake window.
5. Monitor business metrics, async queues, and replication.
6. Finalize version/config inventory per region.
7. Schedule schema contraction/cleanup only after no old consumers remain.
8. Archive report, timeline, decision log, and lessons learned.

### 12.4. Decision log template

| Timestamp | Campaign | Region | Ring/stage | Actual candidate share | SLO/sample | Decision | Owner/evidence |
|---|---|---|---|---:|---|---|---|
| … | … | … | … | … | … | PROMOTE/HOLD/PAUSE/ABORT | … |

Every decision must record the metric window, sample count, artifact/config revision, and rationale. Never simply write "green" or "pass".

## 13. Lab exercise: Canary across three regions and two rings

Perform in staging or a simulated environment. Never shift production traffic without campaign and runbook approval.

Assumptions:

- Three regions: A, B, C.
- Two rings: `pilot` and `broad`.
- Candidate is the same artifact digest.
- Region A has the highest traffic; B has higher baseline latency; C has limited capacity.
- Each region has separate stable and candidate pools.

### 13.1. Planning

1. Document sustainable capacity, offered load, SLOs, and failback headroom for A/B/C.
2. Select region A or a representative region with acceptable blast radius as pilot.
3. Choose a pilot cohort with sufficient request mix, not just internal read-only traffic.
4. Define stages 1%, 5%, 20%, 50%, 100% and region-specific sample/bake requirements.
5. Define global pause conditions for shared artifact bugs and regional pause conditions for localized bugs.
6. Pin release/config revisions and verify schema compatibility.

### 13.2. Running the pilot

1. Route 1% traffic in the pilot region to the candidate.
2. Verify actual request share and runtime digest.
3. Observe errors, p99, business success, capacity, and dependencies.
4. Once sample/bake and gates pass, promote to 5%.
5. Continue to 20% and 50% using the same gates.
6. If a metric exceeds threshold, pause the stage; if a hard gate is violated, return traffic to stable.

### 13.3. Expanding regions

1. After the pilot passes, start a 1% canary in region B.
2. Use region B's own baseline latency and check cross-region dependencies.
3. Promote B only when regional gates pass.
4. Start region C with batch/weights scaled to its lower capacity.
5. Never copy weights or batch sizes from A to C if capacities differ.
6. Once all three regions complete the `pilot` ring, start the `broad` ring per campaign policy.

### 13.4. Failure simulation

Choose one scenario in the lab:

- Candidate fails only in region B.
- Global error rate is low, but region B's error rate breaches a hard gate.
- Candidate is configured for 5% weight, but gets 18% actual requests due to connection skew.
- Candidate fails and stable lacks failback headroom.
- Region C fails to scale due to quota.
- Region A telemetry is delayed, leaving samples insufficient.

For each scenario:

1. Classify the failure as local, shared artifact, or shared dependency.
2. Decide whether to pause region, pause wave, or abort campaign.
3. Execute routing action and verify actual traffic.
4. Check stable capacity/failback and business outcomes.
5. Record the decision log and resume criteria.

### 13.5. Result table

| Region | Ring | Stage | Configured weight | Actual share | Requests | p99 | Error/business | Capacity failback | Decision |
|---|---|---|---:|---:|---:|---:|---|---|---|
| A | Pilot | 1% | … | … | … | … | … | … | … |
| A | Pilot | 5% | … | … | … | … | … | … | … |
| B | Pilot | 1% | … | … | … | … | … | … | … |
| C | Pilot | 1% | … | … | … | … | … | … | … |
| A/B/C | Broad | … | … | … | … | … | … | … | … |

### 13.6. Completion criteria

- Learner models the campaign by `region × ring × stage`.
- Justifies cohort/region selection and explains representativeness limits.
- Calculates candidate/stable load and failback capacity per region.
- Distinguishes configured traffic weight from actual request share.
- Builds regional and global gates with minimum samples and bake windows.
- Identifies cases where global aggregates mask localized failures.
- Handles at least one regional rollback and one campaign-wide pause.
- Proves schema/message/config compatibility across the mixed-version window.
- Records a decision log containing release ID, region, stage, metrics, and owner.

## 14. Checklist before promoting the next wave

- [ ] Campaign ID, release ID, artifact digest, and config revision are pinned.
- [ ] Region/ring/cohort and wave order are defined.
- [ ] Pilot region is representative and blast radius is bounded.
- [ ] Actual request share is measured, not inferred from replica count.
- [ ] Candidate and stable have sufficient capacity in each region.
- [ ] Stable has enough capacity to take 100% traffic on failback.
- [ ] Cross-region failover and quotas have been accounted for.
- [ ] Database/schema/message/cache/session compatibility is verified.
- [ ] Regional SLOs and business invariants pass.
- [ ] Global gates pass without masking regional regressions.
- [ ] Sample count and bake window are sufficient for failure modes.
- [ ] Dependencies, queues, replication lag, and retries are stable.
- [ ] Telemetry separates region, ring, release, and candidate/stable.
- [ ] Routing/rollback has been tested and actual state verified.
- [ ] Campaign state machine, locks, and owners have no conflicts.
- [ ] Regional/global pause and abort policies are agreed upon.
- [ ] Decision log and evidence are saved prior to promotion.
- [ ] On-call coverage is present for the next wave.

**Operational principle:** Canary in a large campaign is a chain of small, evidence-based decisions in each region and ring. Expand only when the candidate has sufficient samples, meets SLOs, retains failback capacity, and stays compatible with running versions. One green region does not automatically promote other regions; every region must prove its own safety, while campaign gates ensure no shared failure goes unnoticed.
