# Identifying Noise Signals from Autoscaling, Load Shifts, or External Dependencies

**Chapter: Observability and Analysis**

This lesson belongs to `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, focusing on safe deployment and release evaluation on Kubernetes or cloud. After a release, dashboards may show rising latency, shifting error rates, high CPU, or growing queue lag. Those signals alone do not prove the new version caused an outage. At the exact same time, the system might scale out, encounter a traffic spike, shift request mix, run on cold caches, or hit an external dependency issue.

The objective of this lesson is to separate **release impact** from **confounding factors**. Doing so requires comparing groups under equivalent conditions, normalizing metrics by traffic volume and type, correlating autoscaling events, tracing dependencies hop by hop, and recording confidence levels before continuing, pausing, or rolling back.

## 1. Observed Signals Do Not Equal Root Causes

Observability provides evidence of system state via metrics, logs, and traces. A metric shift can break down into:

- **Symptom:** p95 latency rises post-deploy.
- **Possible causes:** slower new code, CPU throttling, cold caches, different traffic mix, slow database, or unstable network.
- **Confounders:** autoscaler adds Pods simultaneously, a campaign sends heavier requests, or traffic fails over across regions.
- **Distinguishing evidence:** latency by release and route, scale event timestamps, CPU/request, trace waterfalls, dependency latency, and traffic share.

Never infer causation solely from two events happening close together. If p95 rises right at deploy time, that is temporal correlation; inspect concurrent changes and compare proper control groups.

A structured analysis sequence:

~~~mermaid
flowchart TD
    A["Detect metric shift"] --> B["Identify timeframe and scope"]
    B --> C["Correlate release and traffic"]
    C --> D["Check autoscaling / capacity"]
    D --> E["Check dependencies and network"]
    E --> F["Stratify by route, region, cohort"]
    F --> G["Compare Control and Candidate"]
    G --> H{"Evidence sufficient for attribution?"}
    H -->|Yes| I["Evaluate release impact"]
    H -->|Not yet| J["Keep Inconclusive state, gather more data"]
    I --> K["Continue / halt / rollback per guardrails"]
~~~

## 2. Classifying Common Sources of Noise

| Noise source | Visible signal | Why it misleads |
|---|---|---|
| Autoscaling | Pod count, CPU, memory, and latency change together | New Pods need warm-up; capacity and traffic distribution shift |
| Traffic volume | RPS, concurrency, queue depth rise | Higher load raises latency even with unchanged code |
| Traffic mix | Route, payload, tenant, or region shifts | Heavier requests lift p95 even if individual request types did not slow |
| External dependency | DB/API/provider latency or errors rise | Apps wait on dependencies, raising latency across all versions |
| Cache behavior | Hit ratio drops, misses rise | Cold caches after rollout or scale-out increase backend reads |
| Infrastructure | Node pressure, CPU throttling, disk/network saturation | Infra faults can coincide with release timing |
| Data pipeline | Delayed metrics, missing samples, or label changes | Dashboards can show false spikes or missing series |
| Regional routing | Traffic shifts across regions | Network distance, capacity, and data locality differ |
| Background jobs | Queue lag, retries, and worker counts rise | Job backlogs compete with APIs for CPU/DB |
| Scheduled activity | Cron, batch, backups, or campaigns | Periodic load unrelated to new code |

A single signal can reflect multiple noise sources simultaneously. For instance, scale-out adds new Pods, new Pods start with cold caches, cache misses increase database load, and database latency slows requests. Analyze the entire chain rather than reacting solely to the final metric.

## 3. Establishing a Pre-Rollout Baseline

A baseline is reference data capturing system behavior prior to changes. Good baselines reflect conditions the release will actually face.

Collect at minimum:

- Request rate, concurrency, and request size.
- p50, p95, p99 latency by route and traffic class.
- Error rate by status/error category.
- CPU, memory, throttling, network, and connection pools.
- Replica counts, desired/ready/available replicas, and autoscaler decisions.
- Cache hit ratio, cache warm-up, and evictions.
- Database query latency, connection count, lock waits, and replication lag.
- External dependency latency, errors, timeouts, and rate limits.
- Queue depth, oldest message age, consumer lag, and retries.
- Region, zone, node pool, client platform, and tenant cohort.

Baselines must span meaningful load cycles such as peak hours, weekends, batch windows, or campaign schedules. Never compare a peak-hour release against an off-peak baseline.

Record release ID, image digest, config revision, feature flag variants, and autoscaler settings to reproduce comparison conditions.

## 4. Comparing Concurrently Across Matching Traffic Groups

An effective way to cut noise is running Control and Candidate concurrently over the same observation window, region, and traffic class where architecture permits.

Example:

| Group | Release | Region | Route | Traffic share |
|---|---|---|---|---:|
| Control | 4.8.1 | ap-southeast-1 | /checkout | 90% |
| Candidate | 4.8.2 | ap-southeast-1 | /checkout | 10% |

If both groups suffer a payment provider outage, latency rises on both. If Candidate degrades more than Control within the same window and traffic class, that gives much stronger evidence of release-related impact.

Avoid comparing two separate time intervals whenever possible. If before/after comparison is unavoidable, document every factor that shifted between intervals and interpret cautiously.

### 4.1. Keeping Comparison Conditions Equivalent

Balance or stratify by:

- Region and availability zone.
- Route/endpoint and business operation type.
- Payload size or request complexity.
- Client platform and API version.
- Tenant tier or cohort.
- Cache state when observable.
- Traffic class: user, synthetic, batch, or internal.
- Read/write ratio and query type.

Avoid generating every sparse combination; focus on dimensions that strongly affect latency or error rates.

### 4.2. Avoiding Simpson's Paradox

An aggregate metric can improve even as every subgroup worsens—or worsen even as every subgroup improves—when subgroup traffic proportions shift.

For example, Candidate receives lighter requests so overall latency looks lower, even though Candidate is actually slower per request type. Whenever traffic mix shifts, inspect metrics by route/complexity before concluding.

Reports should include:

- Aggregate metric.
- Metrics by key traffic segments.
- Traffic share per segment.
- Aggregation method and weighting used.

## 5. Normalizing Metrics by Load and Capacity

Absolute metrics are hard to compare when request counts or replica counts change. Inspect metrics normalized per request, per replica, or per unit of work.

Examples:

~~~text
Error rate = Failed requests / Total requests

CPU per request =
Total CPU time consumed / Completed requests

Throughput per ready replica =
Completed requests per second / Ready replicas

Queue processing rate =
Messages successfully processed / Time window

Retry ratio =
Retried messages / Total delivered messages
~~~

These ratios still require workload context. CPU/request can rise if Candidate serves more complex requests; throughput/replica can drop due to partition skew or slow dependencies.

Never mechanically divide metrics by replica count when some replicas are not Ready or not receiving traffic. Use the count of replicas actually serving traffic in that window, and show both available capacity and demand.

## 6. What Signals Does Autoscaling Create?

Autoscalers adjust replica or instance counts to match demand. In Kubernetes, Horizontal Pod Autoscaler (HPA) typically scales replicas based on CPU, memory, or custom/external metrics. Cluster Autoscaler or node autoscalers add nodes when cluster capacity runs out.

Observability effects of autoscaling events:

- Scale-out increases Pod count, yet new Pods may not take traffic immediately.
- New Pods may load configs, open connection pools, warm caches, or JIT-compile code.
- While the scheduler finds nodes, Pending Pods create a gap between desired and available replicas.
- HPA reacts after load rises, creating scale lag.
- Scale-in can drain Pods holding active connections or warm caches.
- Average CPU metrics may drop as replicas join while latency remains high due to dependencies.
- Changing Pod counts shifts connection counts against databases or external providers.

Therefore, emit annotations/events or telemetry linking autoscaler decisions, Pod creation, Pod Ready, and traffic admission timestamps.

### 6.1. Reading HPA Alongside Workload Metrics

Inspection commands:

~~~bash
kubectl get hpa -n production
kubectl describe hpa catalog-api -n production
kubectl get deployment catalog-api -n production
kubectl get pods -n production -l app=catalog-api -o wide
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Cross-check:

- Desired vs. current replicas.
- Ready/available replicas.
- Current vs. target metrics.
- HPA scale timestamps.
- Pod Pending states, startup duration, and restarts.
- Node CPU/memory pressure.
- CPU throttling and requests/limits configuration.

Never use current replica count alone to explain latency. You need to know how many replicas are actually Ready and receiving traffic.

### 6.2. Scale Lag and Warm-Up

Traffic can jump from 100 to 300 RPS in seconds, while autoscalers need time to scrape metrics, decide, schedule Pods, pull images, boot, and update endpoints.

During that interval:

- Existing Pods absorb higher load.
- Queues or connection pools may saturate.
- p95/p99 spikes temporarily.
- New Pods may receive traffic with cold caches if readiness checks skip warm-up.
- Once scale-out completes, latency subsides.

This is a capacity-response effect, not necessarily a release regression. However, if Candidate increases CPU/request or startup duration, the release may degrade autoscaling efficiency. Measure both scale duration and efficiency per unit of load.

## 7. Load Shifts and Traffic Mix

RPS alone does not describe workload cost. The same 1,000 requests/second can cost vastly different amounts if:

- Read/write endpoint ratios shift.
- Payloads grow larger.
- Specific tenants execute heavy queries.
- Cache hit ratios fall.
- Requests fan out to more dependencies.
- Batch or export jobs run concurrently.
- Retries amplify actual processing above ingress request counts.

Monitor:

| Load dimension | Suggested metrics |
|---|---|
| Volume | RPS, messages/s, bytes/s |
| Concurrency | In-flight requests, active workers |
| Complexity | Route, payload size bucket, query class |
| Mix | Read/write ratio, event type, status code |
| Retries | Attempts/request, retry ratio |
| Queue | Depth, oldest age, consumer lag |
| Distribution | Region, zone, tenant cohort, client platform |

Never attach raw user IDs or high-cardinality tenant IDs as metric labels. Use cohorts/tiers or bounded dimensions; keep granular tracing in access-controlled logs/traces.

## 8. Cache Warm-Up and Scale-Out Effects

Cache hit ratios can drop after deployment because:

- New Pods start with empty local caches.
- Rolling Updates gradually replace warm Pods with fresh Pods.
- Scale-out spins up empty cache instances.
- Cache keys or serialization formats changed.
- TTLs expire simultaneously.
- Evictions climb due to larger working sets.
- Traffic shifts to a region without a warm cache.

Cache misses increase hits to databases or downstream services. Candidate latency can rise not from slow handlers, but from cold caches.

Distinguish:

- Cache hit ratio by release/Pod.
- Overall cache hit ratio.
- Miss rate by key family or route.
- Database QPS and query latency.
- Cache warm-up duration.
- Eviction rate and memory pressure.

If warm-up creates heavy load, prewarm by cohort or ramp traffic gradually. Never prewarm all caches at once if it triggers a thundering herd on the database.

## 9. External Dependencies Confounding Release Analysis

Applications rely on databases, payment providers, identity services, DNS, object storage, message brokers, and partner APIs.

When a dependency slows down:

- Application request duration climbs.
- Threads/connections stay held longer.
- Timeouts and retries increase.
- Queue lag grows as workers slow down.
- CPU may stay low despite high latency because requests wait on I/O.
- Multiple versions suffer together when sharing the dependency.

To isolate the source, track each dependency by:

- Connect latency and connection errors.
- DNS lookup and TLS handshake.
- Request/response latency.
- Error codes, timeouts, and rate limits.
- Retry counts and circuit breaker states.
- Connection pool utilization.
- Region/endpoint/provider.
- Dependency version or config revision if available.

If Control and Candidate see latency climb on the exact same dependency simultaneously, a shared factor is likely. If only Candidate adds an extra hop or retries more aggressively, the release likely altered how the dependency is called.

## 10. Using Traces to Isolate Per-Hop Duration

Distributed tracing breaks down request latency:

~~~text
Request total: 1,800 ms
  API gateway:       40 ms
  Application:      260 ms
    Cache lookup:    20 ms
    Database:       140 ms
    Payment API:  1,300 ms
    Serialization:   30 ms
~~~

In this trace, the payment API dominates duration. If Control and Candidate traces show the identical pattern, check the provider before blaming new code.

Compare traces by:

- Release ID and version.
- Route and operation.
- Dependency span duration.
- Retry/attempt count.
- Error status.
- Region and network path.
- Cache hit/miss.
- Payload/response size bucket.

Do not inspect only the single slowest trace; check span duration distributions and the share of requests hitting slow dependencies. Sampling can miss rare or failing requests; tune tail-based or error sampling if needed while watching cost and privacy.

## 11. Distinguishing Common-Mode Failures from Release-Specific Regressions

**Common-mode signals** affect multiple versions or services sharing a dependency or infrastructure layer simultaneously.

**Release-specific signals** cluster on Candidate, a new route, or a specific code branch.

| Observation | Possibilities to check |
|---|---|
| Both Control and Candidate latency rise | Shared traffic, dependency, region, or infrastructure |
| Only Candidate CPU/request rises | New code path, serialization, algorithm, or retries |
| All versions in one region fail | Network, node pool, DNS, or regional dependency |
| Only a new route fails on Candidate | New route logic or dependency |
| Latency rises during Pod count growth then falls | Warm-up/scale lag or cold caches |
| CPU drops while latency rises | Dependency waits, locks, queueing, or non-CPU saturation |
| Queue lag rises across all consumers | Producer burst, broker, or shared downstream |
| Only one partition lags | Hot partition, key skew, or consumer assignment |
| Errors rise alongside provider 429s | Dependency rate limiting |
| Errors rise across all versions after config change | Shared config/policy change |

These are diagnostic leads, not automatic conclusions. Confirm with traces, event timelines, and control comparisons.

## 12. Separating Autoscaling Impact from Release Impact

A useful workflow:

1. Record when Candidate starts receiving traffic.
2. Record when HPA/cluster autoscaler adjusts desired capacity.
3. Record Pod start, Ready, Available, and first-request timestamps.
4. Compare latency by release and Pod age.
5. Compare CPU/request, memory/request, and downstream calls/request.
6. Separate warm-up windows from steady-state windows.
7. Check traffic share and load per ready replica.
8. Check for concurrent scale-in/draining in the window.

Example:

| Time | Release | Ready replicas | RPS | p95 |
|---|---|---:|---:|---:|
| 10:00 | Stable | 4 | 400 | 180 ms |
| 10:05 | Stable + Candidate | 4 | 600 | 260 ms |
| 10:07 | Stable + Candidate | 8 | 600 | 340 ms |
| 10:10 | Stable + Candidate | 8 | 600 | 210 ms |

p95 spikes right during scale-out and then drops. Check cache warm-up, Pod age, request distribution, and dependency load before declaring Candidate slow. If Candidate retains higher p95 than Stable under steady state and matched workload, investigate further.

## 13. Normalizing Comparisons by Cohort and Steady State

Break observation into phases:

- **Pre-rollout baseline:** before Candidate receives traffic.
- **Admission:** Candidate newly enters rotation.
- **Warm-up:** caches/connection pools/runtimes stabilizing.
- **Steady state:** capacity and traffic mix have stabilized.
- **Scale event:** replica/node counts change during the window.
- **Dependency incident:** dependencies show anomalies.
- **Post-rollout:** rollout completed and traffic converged.

Never average these distinct phases into one number when evaluating Candidate regressions.

Example cohort breakdown:

| Cohort | Stable p95 | Candidate p95 | Difference | Notes |
|---|---:|---:|---:|---|
| Region A, read route, steady | 120 ms | 124 ms | +3.3% | Roughly equivalent |
| Region A, write route, steady | 210 ms | 285 ms | +35.7% | Needs investigation |
| Region B, all routes, scale-out | 300 ms | 315 ms | +5.0% | Same warm-up window |
| Region A, slow payment dependency | 900 ms | 920 ms | +2.2% | Common-mode dependency latency |

This table is illustrative. Check sample size, variance, confidence intervals, and business impact before deciding.

## 14. Statistical Analysis and Confidence Levels

Observed metrics always carry natural variance. Before calling a change a regression, inspect:

- Sample size and independent request count.
- Full latency distribution, not mean alone.
- Confidence intervals or uncertainty bounds.
- Seasonality and traffic mix.
- Number of metrics/subgroups inspected.
- Stabilization time after scale events.
- MDE or practically meaningful effect size.
- Missing/stale telemetry rates.

Never make release decisions on a single p-value. Repeated peeking and halting on random fluctuations inflates false alarms. Lock guardrails and evaluation windows upfront.

For p95/p99, ensure adequate samples and proper estimators. A handful of slow requests cannot prove sustained p99 degradation. Conversely, severe failures, data loss, or security breaches require action without waiting for statistical thresholds.

## 15. Designing Guardrails for Continue or Rollback Decisions

Separate guardrails into:

**Release-specific guardrails**

- Candidate error rate.
- Candidate latency vs. Control in the same cohort.
- CPU time/request or downstream calls/request.
- Per-release business invariants.
- Crashes/restarts and readiness failures by version.

**System-wide guardrails**

- SLO error budget burn.
- Database saturation and connection pools.
- External provider errors/latency.
- Queue oldest age and consumer lag.
- Node pressure, throttling, and capacity headroom.
- Regional availability and failover readiness.

When system-wide guardrails trip due to dependencies or traffic spikes, you may need to pause rollout even before proving Candidate caused the issue. The goal is to avoid compounding risk during instability, then isolate the root cause separately.

Decision rules:

| Scenario | Appropriate action |
|---|---|
| Candidate clearly degraded, Control stable, equivalent conditions | Stop rollout and rollback Candidate per policy |
| Both groups degrade from a shared dependency | Pause rollout, mitigate dependency, and re-evaluate |
| Brief warm-up spike only, steady state healthy | Proceed cautiously if guardrails permit |
| Skewed traffic mix or stale telemetry | Do not conclude; restore data/comparison validity |
| Severe errors or broken business invariants | Stop/rollback immediately per incident policy |
| Metrics improve yet sample is tiny | Hold cohort, continue gathering per plan |

## 16. Observability for Autoscaling and Release Correlation

Attach release metadata to logs/traces and bounded-cardinality metric labels:

- service, environment, region, and cluster.
- release ID or version.
- rollout wave/phase.
- traffic class and route template.
- autoscaler event or scale phase.
- Pod age buckets rather than every Pod UID as a label.
- dependency name and operation.

Key metrics:

| Metric | Purpose |
|---|---|
| Desired/ready/available replicas | Compare requested vs. active capacity |
| HPA current/target metrics | Understand scaling triggers |
| Pod startup duration | Measure capacity spin-up speed |
| Time to first request | Measure admission after Ready |
| CPU throttling / CPU per request | Catch CPU limits or expensive code paths |
| Memory working set / OOM | Catch memory pressure |
| Requests per ready replica | Normalize load against active capacity |
| Cache hit/miss by release | Detect cold caches |
| Dependency span duration | Isolate external wait times |
| Errors/retries by release | Separate Candidate faults from common-mode faults |
| Queue lag by consumer/partition | Spot backlogs and hot partitions |

Avoid putting raw request IDs, user IDs, full dynamic URLs, or every Pod UID into metric labels. Those explode cardinality. Use route templates, bounded cohorts, and logs/traces for deep inspection.

## 17. Runbook for Filtering Noise During Rollouts

**Step 1 — Capture Pre-Rollout State**

- Record active release, config, and feature flags.
- Save baselines by route, region, and traffic class.
- Record replica counts, autoscaler targets, and capacity headroom.
- Record dependency latency/errors and queue lag.

**Step 2 — Mark Events**

- Log when Candidate starts receiving traffic.
- Log scale-out/scale-in and Pod Ready timestamps.
- Log campaigns, batches, scheduled jobs, and routing changes.
- Log active incidents or provider notices.

**Step 3 — Stratify Metrics**

- Compare Control/Candidate on matching routes, regions, and cohorts.
- Check traffic mix, payloads, and concurrency.
- Separate warm-up from steady state.
- Normalize per request and per ready replica.
- Never pool groups with starkly different workloads.

**Step 4 — Trace Dependencies**

- Compare trace waterfalls.
- Check connect/read latency, timeouts, retries, and rate limits.
- Compare dependency spans between Stable and Candidate.
- Determine common-mode vs. release-specific behavior.

**Step 5 — Assess Data Quality**

- Check missing/stale samples.
- Check label/schema changes.
- Verify timestamps and clock alignment.
- Quantify sample sizes and uncertainty.

**Step 6 — Decide**

- Continue if Candidate passes guardrails under comparable conditions.
- Pause if system-wide stability is compromised.
- Rollback on confirmed regressions or critical guardrail breaches.
- Mark Inconclusive if confounders remain unseparated.

**Step 7 — Archive Conclusions**

- Record hypothesis, data, time window, and cohorts.
- List confounders ruled out and still open.
- Record decision maker and release ID.
- Save dashboard/trace queries for auditability.

## 18. Lab: Distinguishing Regressions from Scale Events and Dependency Slowdowns

Run in lab or staging with Stable and Candidate, synthetic traffic, and a mock dependency. Never overload production or shared dependencies.

**Step 1 — Build Baseline**

- Run Stable at low and high load.
- Collect p50/p95/p99, error rate, CPU/request, cache hit ratio.
- Record desired/ready replicas and dependency latency.
- Break down metrics by route and region.

**Step 2 — Deploy Candidate**

- Route a small cohort to Candidate.
- Record release ID, traffic share, and admission timestamp.
- Monitor Pod age, startup duration, and first request.

**Step 3 — Simulate Autoscaling**

- Ramp traffic using a controlled profile.
- Watch HPA scale-out and Pod startup.
- Record latency across warm-up and steady state.
- Compare requests/ready replica and CPU/request.

**Step 4 — Simulate Traffic Mix Shift**

- Increase share of write requests or large payloads.
- Compare aggregate metrics against per-route metrics.
- Verify whether the mix shift explains the spike.

**Step 5 — Simulate External Dependency Slowdown**

- Inject controlled latency or errors into the mock dependency.
- Compare Stable and Candidate traces.
- Inspect timeouts/retries and connection pools.
- Determine whether it is a common-mode signal or Candidate calling differently.

**Step 6 — Decide**

- Declare a release regression only under equivalent comparison conditions.
- Pause if dependency/system-wide guardrails trip.
- Rollback Candidate on proven regressions.
- Document Inconclusive cases when data is insufficient.

### Record Sheet

| Item | Output to record |
|---|---|
| Release | Stable/Candidate, release ID, and traffic share |
| Baseline | Time window, route, region, and cohort |
| Load | RPS, concurrency, payload mix, and queue rate |
| Autoscaling | Desired/ready replicas, scale events, Pod age |
| Warm-up | Startup, first request, cache hit ratio |
| Dependencies | Latency, errors, timeouts, retries, and trace spans |
| Normalization | Per request, per ready replica, and traffic strata |
| Data quality | Sample size, missing/stale data, and timestamps |
| Guardrails | Release-specific and system-wide |
| Conclusion | Release regression / common-mode / load-related / inconclusive |

## 19. Completion Criteria

Operations teams demonstrate noise-filtering competence when they show:

- Baselines span meaningful load cycles and traffic classes.
- Release IDs, config revisions, and traffic admission timestamps are recorded.
- Autoscaling events, Pod startup, Ready, and traffic admission are aligned on timelines.
- Metrics are stratified by route, region, cohort, and workload complexity.
- Load is normalized per request, concurrency, or ready capacity where appropriate.
- Cache warm-up, scale lag, scale-in, and queue backlogs are verified.
- Dependency latency, errors, timeouts, retries, and trace spans are analyzed separately.
- Common-mode signals are distinguished from Candidate-specific regressions.
- Sample size, uncertainty, missing telemetry, and traffic mix are accounted for.
- Guardrails and stop/rollback conditions are pre-defined.
- Conclusions cite evidence and list uneliminated factors.

A metric worsening after deployment is a clue to investigate, not automatic proof of a faulty release. Autoscaling changes capacity, traffic mix alters request difficulty, and external dependencies can slow every version. Only by aligning these factors on a shared timeline and comparing equivalent cohorts can teams separate true regressions from normal variance and make sound rollout decisions.
