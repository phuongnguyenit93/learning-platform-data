# Soak Testing to Detect Leaks and Cumulative Degradation

A service can pass a 30-minute load test yet start slowing down after a few hours, grow memory day by day, or exhaust connections after multiple processing cycles. These problems rarely appear right when the system starts up. They accumulate over time because resources are not released, queues grow gradually, caches are unbounded, logs and temporary files swell, connection pools drain, or a scheduled job degrades system state after each execution.

Soak testing (or endurance testing) runs the system for a sufficiently long duration under realistic load and operational cycles to observe cumulative behavior. The objective is to detect resource leaks, performance degradation trends, and defects that surface only after many hours or processing cycles.

In the `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS` module, soak testing provides evidence of a service's ability to sustain stability under expected operating conditions. Results help teams evaluate capacity, headroom, SLIs/SLOs, alerts, and runbooks before promoting a service to production or after a major change.

## 1. What Questions Does Soak Testing Answer?

Conventional load tests typically focus on how many requests a system handles at a point in time or at peak load. Soak testing adds another question: **does the system maintain acceptable behavior when load continues over an extended period?**

A short test run can miss:

- Memory creeping upward after every request or processing cycle without hitting limits during the short run.
- Unclosed file descriptors, sockets, threads, goroutines, or connections.
- Queues receiving work faster than processing speed, slowly building backlog over hours.
- Caches, maps, or in-memory structures growing with key count without an effective eviction policy.
- Logs, temp files, traces, or spooled data accumulating until disk fills up.
- Connection pools leaking or holding connections long enough to steadily shrink available connections.
- Garbage collection running ever more frequently, pause durations rising, or post-GC memory failing to return to baseline.
- Periodic tasks, rotation, backups, compaction, or cleanup colliding with user traffic.
- p95/p99 latency and error rates worsening even though initial throughput passed.
- Autoscaling, retries, or circuit breakers oscillating persistently without stabilizing.

Soak testing is not merely hunting for a "memory leak." It observes the entire system and its dependencies for trends that degrade the service over time.

### Distinguishing from Other Performance Test Types

| Test Type | Primary Question | Load Profile |
|---|---|---|
| Load test | How does the system handle expected load? | Load representing expected normal or peak usage |
| Stress test | How does the system fail or degrade beyond capacity? | Ramps load past design limits to find boundaries and failure modes |
| Spike test | How does the system react to sudden load changes? | Rapidly increases or drops load over short intervals |
| Soak/endurance test | Does the system maintain quality under sustained load? | Steady or cyclically varying load over an extended duration |
| Scalability test | How does capacity change when adding resources? | Tests multiple resource tiers and compares throughput, latency, and cost |

Test types can be combined. A soak test may include normal load phases, peak hours, idle periods, and periodic jobs. Keep the primary objective clear so one test does not turn into multiple confounded experiments that are hard to interpret.

## 2. Defining Hypotheses and Scope Before Running

A soak test is valuable when the team knows what signals to watch and what decisions the results will inform. Start with testable hypotheses, for example:

- Heap or RSS increases continuously even though load and dataset size are stable.
- Open connection count grows after every cycle and fails to return to baseline.
- Queue age creeps upward because processing rate trails arrival rate.
- p99 latency increases over time at a constant request rate.
- Disk usage grows from logs or temp files that cleanup fails to reclaim.
- GC time or CPU spent on GC steadily increases after several hours.
- After each batch run, thread or handle counts rise without being released.

Each hypothesis should specify the metric, measurement source, observation window, and threshold or trend considered abnormal. Avoid vague hypotheses like "check if the system is stable" without defining what stability means.

### Defining System Scope

List all components included in the test:

- Application, version, configuration, and feature flags.
- Runtime, containers, VMs, node pools, and CPU/memory limits.
- Databases, caches, message brokers, object storage, and dependent services.
- Load balancers, API gateways, service meshes, and networking.
- Telemetry pipeline, log collectors, metrics backends, and load generators.
- Periodic jobs such as batches, backups, compaction, rotation, and cleanup.

Measuring only the application while ignoring databases or queues can miss where accumulation actually happens. If a test shares a load generator with another system, the generator itself can become a bottleneck or leak source.

### Defining Representativeness

The test environment must match production closely enough on factors that affect results:

- Software versions, runtimes, libraries, and configuration.
- Instance counts, machine types, container limits, pools, and quotas.
- Data volume, distribution, and cardinality.
- Topology, regions, network latency, and dependencies.
- Autoscaling, health checks, retries, timeouts, and circuit breakers.
- Logging, metrics, tracing, and retention settings.

Full production replication is not always mandatory. If the test environment is smaller, record the scale factor and inference limits. For example, a database holding 5% of production data may fail to expose index, cache, or vacuum issues that occur at full scale.

## 3. Designing Long-Running Load Close to Real Operations

Load must be representative enough to exercise critical paths and produce observable accumulation. Repeating a single request can miss distinct business flows, cache key cardinality, data types, and background jobs.

### 3.1. Building a Workload Profile

A workload profile should specify:

- Request shares by endpoint or business flow.
- Read/write ratios, simple/complex query mix, and payload sizes.
- Request rate or concurrent users.
- Distribution of tenants, users, cache keys, and data types.
- Error, retry, timeout, and request cancellation rates under test conditions.
- Frequency of batches, scheduled jobs, cleanup, and maintenance tasks.
- Cycles of peak load, low load, and idle windows.

For example, in a checkout service, the workload might combine viewing carts, calculating fees, checking inventory, creating orders, calling payment providers, and polling status. Repeating only a health check endpoint misses realistic connection counts, cache keys, and write paths.

### 3.2. Using Steady and Cyclic Load

Depending on objectives, design:

- **Steady load:** hold request rate or concurrency near a defined level to observe resource trends.
- **Cyclic load:** repeat normal, peak, off-peak, and idle phases mirroring operational rhythms.
- **Load with batches:** combine user traffic with scheduled background jobs.
- **Gradually rising load:** simulate growth or check whether degradation depends on cumulative load.

Do not ramp load continuously without distinguishing soak from stress testing. If the goal is leak detection at expected load, keep load within that envelope and mark any excursions. A controlled peak phase can be included to test behavior after resources have been running for hours.

### 3.3. Choosing an Appropriate Duration

No fixed duration suits every system. The test must run long enough to cover:

- Multiple cycles of garbage collection, cache eviction, and connection reuse.
- Periodic tasks such as backups, log rotation, compaction, or cleanup.
- Relevant batch schedules and business cycles.
- Enough time to separate a slow upward trend from normal variance.
- A post-steady-load cooldown period to see whether resources return to baseline.

A stateless application may reveal leaks within hours; a system with daily batches or weekly backups may need longer runs or dedicated tests simulating those cycles. Choose duration based on operational cycles, expected accumulation rates, and service criticality—not an arbitrary universal number.

### 3.4. Warm-Up and Measurement Phases

System startup can elevate memory and CPU due to JIT compilation, pool initialization, cache population, schema loading, or thread creation. Including this phase in steady-state trend analysis can falsely suggest a leak.

Divide the test into phases:

1. **Initialization:** deploy the target version, verify health, and configure telemetry.
2. **Warm-up:** apply load so runtimes, caches, and pools reach normal operating state.
3. **Steady measurement:** maintain the workload profile and collect metrics at defined intervals.
4. **Special cycles:** run batches, backups, rotation, or peak phases if in scope.
5. **Ramp-down/idle:** observe whether resources are freed or return to baseline.
6. **Teardown:** stop generators cleanly, archive data, and verify cleanup.

Record measurement start timestamps and reasons for excluding warm-up. Never drop a time window simply because metrics looked bad; every excluded interval must have a documented reason and remain preserved for investigation.

## 4. Monitoring Resource Leak Signals

Leaks are not limited to memory. Any resource allocated without being released can exhaust finite limits or drive runaway costs.

### 4.1. Heap Memory, RSS, and Garbage Collection

Signals to observe:

- Heap used before and after GC, heap committed, and heap maximum.
- Process/container RSS or working set.
- Allocation rate and object counts where supported by the runtime.
- GC frequency, pause duration, concurrent GC time, and CPU spent on GC.
- OOM events, container restarts, and memory throttling.

A notable warning sign is post-GC heap rising across windows of equivalent load. However, not all growth is a leak. Caches may still be warming or filling up to their bound; runtimes may retain allocated arenas for reuse; RSS may not drop immediately after objects are freed.

Compare metrics suited to the runtime and inspect trends over multiple cycles. On the JVM, inspect post-GC heap, old generation, allocation rate, and GC pauses. In containers, inspect working set and cgroup limits. On other runtimes, use equivalent metrics and profilers.

### 4.2. File Descriptors, Sockets, and Connections

Monitor:

- Open file descriptors or handles.
- Sockets by state, especially long-lived connections or abnormal `TIME_WAIT` counts.
- Connection pool active, idle, pending, and timeout counts.
- Database connection counts, open transactions, and connection hold times.
- Unclosed HTTP client connections, streams, and sessions.

If connection counts grow with requests or batches without returning to a stable band, suspect a connection leak or mismanaged pool. Also check for connections held legitimately by keep-alives, caches, or long transactions; verify against config and expected lifetimes.

### 4.3. Threads, Goroutines, Tasks, and Queues

Steadily rising thread or goroutine counts can result from stuck tasks, worker-spawning loops, incomplete callbacks, or uncancelled timers. Track counts, states, stack samples, and lifetimes.

For queues, watch simultaneously:

- Queue depth or backlog.
- Oldest message age.
- Enqueue and dequeue/ack rates.
- Active consumer counts, retries, and dead-letter counts.
- Processing time per message and failure rate.

Queue depth rising slightly and stabilizing can be normal. Queue depth and message age rising together across windows signals that processing capacity cannot keep up with intake or consumers are degrading.

### 4.4. Disk, Logs, Caches, and Data Structures

Track disk usage, inodes, temp files, log spools, trace buffers, snapshots, and local data. A process might leak zero memory yet fill disk via debug logs, temp files, or uncleaned retry payloads.

For caches or in-memory structures, observe:

- Entry counts and key cardinality.
- Hit ratio, eviction rate, and value sizes.
- Effective TTL and expired entries not yet evicted.
- Metric label or time series counts.
- Subscriptions, listeners, callbacks, or retained object references.

Growing cardinality can rapidly inflate memory and telemetry costs. Labeling a metric with user ID or request ID can create near-unbounded time series. Audit label policies and aggregation throughout the test.

### 4.5. External Resources

Leaks can live outside the process:

- Database sessions, prepared statements, cursors, or transactions.
- Cloud resources created and not deleted after runs.
- Temporary objects, multipart uploads, or snapshots.
- Leases, locks, subscriptions, or consumer groups.
- Vendor API quotas or metered billable resources.

Place dependency metrics on the same timeline as the application to see where resources grow and after which events. If external metrics are missing, clearly document observational blind spots in readiness conclusions.

## 5. Detecting Cumulative Performance Degradation

Leaks usually cause resource counts to climb; cumulative degradation can occur even without an obvious leak—for instance, cache misses rising with cardinality, database index fragmentation, lengthening queue age, GC consuming more CPU, or retries amplifying dependency load.

### 5.1. Performance Metrics to Track

| Group | Suggested Metrics | Signals to Investigate |
|---|---|---|
| Experience | p50/p95/p99 latency, timeouts, error rate | Tail latency creeping up, timeouts rising at constant request rate |
| Throughput | Requests/second, transactions/second, completed jobs | Throughput dropping while input load stays flat |
| Saturation | CPU, memory, disk I/O, network, connection pools | Utilization climbing over time or headroom shrinking |
| Runtime | GC pauses, allocation rate, thread count, restarts | Rising runtime overhead, long pauses, or repeated restarts |
| Queues | Backlog, oldest age, enqueue/dequeue rates | Backlog growing and completion times stretching |
| Database | Query latency, lock wait, active sessions, replication lag | Queries slowing down, locks or sessions accumulating |
| Dependencies | Error rate, timeouts, quotas, circuit breaker state | A dependency degrades and triggers retries or fallbacks |
| Operational data | Disk growth, log volume, cache cardinality | Storage growing unbounded or ineffective cleanup |

Do not rely on low CPU as sole proof of headroom. A system can be bottlenecked by connection pools, locks, quotas, or a single thread despite low overall CPU.

### 5.2. Comparing Equivalent Time Windows

Divide the test into windows of appropriate length—for example, 15 minutes or one hour depending on metric cadence and workload rhythm. Compare windows with equivalent load; never compare a peak hour to an idle hour and call it a trend.

For each window, compute or record:

- Median and tail latency percentiles.
- Error and timeout rates.
- Actual throughput and input load.
- Average, peak, and post-cleanup/post-GC resource levels.
- Resource handle, connection, thread counts, and queue age.
- Remaining headroom relative to limits.

Evaluate slow upward trends alongside variance. If a resource count oscillates cyclically and returns to the same floor, that may be valid behavior. If the floor of each cycle climbs steadily, investigate accumulation.

### 5.3. Estimating Growth Rate and Time to Limit

When a resource shows a roughly linear upward trend during the observation window, estimate its growth slope from the time series. If the current level is (R), the operational limit is (L), and the estimated growth rate is (s) units per hour, approximate time to limit can be expressed as:

\[
T_{limit} \approx \frac{L-R}{s}, \quad s>0
\]

This is an early warning indicator, not a guaranteed forecast. Growth rates can shift when caches hit caps, autoscaling triggers, or workloads change. Do not extrapolate far beyond the observed window. When growth is unstable, apply more suitable models or analysis and note uncertainty.

### 5.4. Correlating Symptoms and Causes

A rising metric does not prove its own cause. For example, rising RSS might stem from a cache, or from the workload generator, a sidecar, or an agent. Correlate timelines of:

- Deployments, config changes, autoscaling, and restarts.
- Batches, backups, rotation, compaction, and scheduled jobs.
- Traffic mix, request rate, payload size, and tenant distribution.
- GC, connection pools, queue backlogs, and database latency.
- Dependency, quota, or network changes.
- Error logs, slow traces, and alert events.

When needed, capture heap dumps, allocation profiles, thread dumps, connection diagnostics, or trace samples in a safe environment. These artifacts can contain sensitive data and must follow access, storage, and retention policies.

## 6. Telemetry and Instrumentation for Soak Tests

Telemetry must be detailed enough to expose trends without adding significant overhead or altering system behavior. Excessive tracing, high-cardinality labels, or continuous debug logging can turn monitoring itself into a major resource consumer.

### 6.1. Core Metric Set

A soak testing dashboard typically needs:

- Request rate, throughput, error rate, timeouts, and latency percentiles.
- CPU, memory, disk, network, and restarts per instance/container.
- Heap/GC or equivalent runtime metrics.
- File descriptors, sockets, connection pools, and threads/goroutines.
- Queue depth, oldest message age, consumer rate, and dead-letter count.
- Database connections, query latency, lock waits, and replication lag.
- Cache size, hits/misses, evictions, and cardinality.
- Log volume, disk growth, telemetry ingestion, and dropped samples.
- Load generator CPU, memory, network, queues, and generator error rates.

Metrics need just enough labels to distinguish instance, version, zone, and workload class. Avoid unbounded-cardinality labels like user ID, session ID, or request ID on time-series metrics.

### 6.2. Keeping Timestamps and Correlation Consistent

Sources must be time-synchronized so deployments, batches, alerts, and resource trends sit on one timeline. Normalize stored timestamps to UTC, specify timezones in reports, and ensure clocks on generators, applications, and dependencies do not drift enough to skew analysis.

Tag measurement data with run ID, test phase, build version, and workload profile. This lets teams isolate a test run from background traffic and compare multiple runs.

### 6.3. Verifying Telemetry Quality

Monitor pipeline latency, dropped samples, scrape failures, collector restarts, and backend storage capacity. If telemetry drops out for a period, you cannot conclude the system was stable during that gap. Flag missing intervals and investigate why.

Ensure logs or profiles do not capture secrets, tokens, or unnecessary personal data. Heap dumps and core dumps can hold in-memory data; restrict access, encrypt storage, and set deletion expirations.

## 7. Executing a Soak Test

A workflow can follow these steps:

### Step 1: Lock Objectives and Acceptance Criteria

Select hypotheses, components, workload, duration, metrics, and stop thresholds. Clarify whether the goal is leak detection, post-batch stability, or verifying SLO sustainability at expected load.

### Step 2: Prepare Environment and Data

Deploy the intended artifacts, configuration, and topology. Prepare data with representative distribution and cardinality; use proper test datasets and avoid placing sensitive production data in test environments without controls. Verify quotas, backups, permissions, and post-test cleanup.

### Step 3: Validate Load Generators and Telemetry

Run a brief check to confirm generators reach target request rates without CPU/network bottlenecks and metrics collect cleanly. Check clock sync, dashboards, alert routing, and run ID tagging.

### Step 4: Record Baseline and Warm-Up

Capture initial resource state, start the workload, and wait for the system to reach normal operating state. Retain warm-up data for explanation, separating it from the steady-state evaluation window if specified by the plan.

### Step 5: Sustain Load and Observe

Hold the workload profile for the planned duration. Watch dashboards and alerts periodically; log batches, deployments, restarts, autoscaling, or unexpected events. Do not tweak configuration mid-test when evaluating a fixed config, unless stopping to protect the environment.

### Step 6: Controlled Ramp-Down and Recovery Observation

Reduce load and let in-flight requests and jobs finish as planned. Observe whether resources release, queues drain completely, and disk/cache return to expected states. Do not wipe data or restart immediately before collecting needed evidence.

### Step 7: Analyze Trends and Repeat as Needed

Compare equivalent load windows, identify trends, and correlate with events. If results look abnormal, reproduce with an isolated change or narrower profile to pinpoint root causes. Never "pretty up" a failed run by discarding data; document conditions and re-run after fixing.

### Step 8: Archive Results and Actions

Document conclusions, test limitations, artifacts, dashboards, metrics, defects, confirmed or refuted hypotheses, owners, and next steps. If a leak is found, file a remediation issue and run a verification test after fixing.

```mermaid
flowchart TD
    A[Select hypotheses and criteria] --> B[Prepare environment, data, and workload]
    B --> C[Verify generators and telemetry]
    C --> D[Record baseline and warm up]
    D --> E[Run sustained load]
    E --> F[Monitor resource trends and SLIs/SLOs]
    F --> G{Stop threshold or severe anomaly?}
    G -->|Yes| H[Abort safely, preserve evidence]
    G -->|No| I[Complete duration and ramp down]
    I --> J[Observe cleanup and recovery]
    H --> K[Analyze root cause and actions]
    J --> K
    K --> L{Criteria met?}
    L -->|Not yet| M[Fix, tune, or narrow hypothesis]
    M --> B
    L -->|Yes| N[Archive evidence and update readiness]
```

## 8. Acceptance Criteria and Stop Thresholds

Criteria must be agreed upon before running. Deciding after seeing results tempts teams to move goalposts to legitimize a failing test.

### 8.1. Reference Acceptance Criteria

A soak test can be considered passing when:

- Critical SLIs/SLOs stay within targets or approved test bounds.
- p95/p99 latency, error rate, and throughput show no degrading trend past thresholds.
- Post-GC/post-cleanup memory stabilizes within an explainable band without unbounded growth.
- File descriptors, connections, threads, goroutines, and handles do not grow unboundedly.
- Queue backlog and oldest age stay stable or drain to target levels.
- Disk, log, cache, and telemetry growth remain within retention/capacity limits.
- No unexplained restarts, OOMs, deadlocks, pool exhaustion, or critical errors occur.
- Sufficient headroom remains for load variance and periodic jobs.
- Both the system and generators operate properly; telemetry has no gaps invalidating conclusions.
- Alerts and runbooks are verified within test scope.

Not every metric must be flat. Cache warm-up, autoscaling, and batches create legitimate fluctuations. Define expected stable bands and behaviors per metric rather than demanding horizontal flatlines.

### 8.2. Safe Stop Thresholds

Examples of abort conditions:

- Error rate or latency breaches user-impacting thresholds for a defined duration.
- Memory, disk, connections, or file descriptors approach hard safety limits.
- Queue age climbs rapidly with no sign of recovery.
- Databases or dependencies saturate, impacting shared environments.
- Generators fail to maintain the profile or telemetry drops out for an extended period.
- Risk of data loss, out-of-scope system impact, or runaway costs arises.

Designate who holds abort authority, how to stop generators, how to shed load, and how to preserve logs/profiles. When running in shared environments, notify operations and relevant owners beforehand.

### 8.3. Interpreting Failing Results

A failing result does not automatically block production entirely. Classify findings into:

- Identifiable defect fixable prior to release.
- Unclear trend needing additional data or isolated testing.
- Test environment limitation making results unrepresentative.
- Missing telemetry leaving insufficient evidence to conclude.
- Known risk requiring mitigation, rollout restriction, or authorized risk acceptance.

Never treat "no leak detected" as absolute proof that no leak exists. Conclusions must state tested duration, workload, dataset, and scope.

## 9. Analyzing Results and Finding Root Causes

When a trend emerges, trace from symptom to source instead of immediately raising resource limits.

### 9.1. Example: Post-GC Heap Steadily Rising

If post-GC heap used rises across equivalent load windows:

1. Confirm workload and instance counts did not rise unexpectedly.
2. Inspect cache size, key cardinality, and object retention.
3. Compare allocation rate, old generation, and GC behavior.
4. Capture heap dumps or profiles at controlled timestamps.
5. Compare object types and reference paths to find structures retaining references.
6. Fix the root cause, re-run the exact workload, and verify the trend line flattens.

Raising heap limits can delay an OOM without proving a leak is resolved. Only raise limits with clear capacity justification, and continue checking long-term trends.

### 9.2. Example: Queue Backlog Slowly Growing

If enqueue rate exceeds dequeue rate across multiple windows:

- Inspect message processing time and retry rate.
- Check consumer count, concurrency, partitions, and key distribution.
- Check whether databases or API dependencies show rising latency.
- Verify dead-letter handling and poison messages are not tying up workers.
- Check whether autoscaling reacts fast enough and quotas allow scaling.

Increasing consumer counts helps only if downstream dependencies still have capacity. If the database is already saturated, adding consumers can accelerate queue growth via retries and contention.

### 9.3. Example: File Descriptors Steadily Rising

If file descriptors grow with requests or batches:

- Categorize descriptors by socket, file, pipe, or handle type.
- Identify which process creates and holds the descriptors.
- Check error or timeout paths for skipped `close`/`finally`/`defer` blocks.
- Inspect connection pools, client lifecycles, and shutdown cleanup.
- After fixing, re-run with the same request volume and verify descriptors return to baseline.

### 9.4. Distinguishing Leaks from Legitimate Growth

Some systems retain resources for performance. Caches can grow to max size and plateau; connection pools can expand to configured limits; runtimes can retain allocated memory arenas. To tell them apart:

- Compare against configured caps and eviction policies.
- Watch troughs after cleanup/GC rather than peak values alone.
- Check whether resource counts plateau or keep climbing.
- Vary data cardinality under control to observe how resource levels respond.
- Run an idle or ramp-down phase to verify resources release as designed.
- Compare multiple independent runs and multiple instances.

If resources grow unboundedly with users or data, it may not be a technical code leak yet still poses a capacity risk requiring mitigation.

## 10. Example Soak Test Plan for Checkout

Suppose a checkout service processes transactions, calls Order Service and Payment Provider, writes to a database, and publishes messages to a queue. The team wants to verify sustained performance across a simulated operating day and background tasks.

**Scope:** intended production application version and config; production-like topology; test database and queue with representative data; isolated test secrets and credentials; no real transactions sent to the payment provider.

**Workload:** mix of cart views, order creation, status checks, and mocked payment transactions. Read/write ratios and payload distributions come from the approved usage model. Load includes normal periods, short peak phases, and ramp-down windows. One reconciliation batch and one cleanup cycle run during the test.

**Hypotheses:** post-GC heap, connections, queue age, and disk usage remain within defined bands after warm-up. p95/p99 latency and error rate do not degrade over time at equivalent load. Cache size plateaus according to max size and eviction policy.

**Observations:** dashboards display request rate, transaction SLIs, latency, GC, RSS, connection pools, database sessions, queue backlog, oldest age, cache entries, disk, and log volume. Every metric carries run ID, version, and instance tags.

**Stop thresholds:** abort if error rate/latency breaches thresholds, database connections near limits, disk nears capacity, queue age exceeds bounds, or telemetry becomes unreliable. Incident/change contacts and generator operators are designated beforehand.

**Hypothetical outcomes:** after several hours, post-GC heap rises slightly then stabilizes; connection counts rise during peaks then return to baseline; queue backlog builds during peaks then drains; log disk usage grows steadily within retention/capacity limits. If oldest message age keeps climbing post-peak, the team investigates consumer throughput before declaring a pass.

**Evidence:** archive workload profile, version, config, duration, dashboards, logs, alert events, reconciliation outputs, batch events, trend analysis, and action items. Any discovered issues get tickets, owners, and post-fix verification runs.

The sample plan configuration below illustrates how to describe a test; actual load values and thresholds must be tailored to the real service:

```yaml
test:
  name: checkout-endurance
  service: checkout
  environment: performance
  build: "checkout-2026.12.1"
  duration: "24h"
  warmup: "60m"
  workload_profile: "checkout-mixed-v3"
  phases:
    - name: steady
      duration: "6h"
      target_rps: 180
    - name: peak_cycles
      duration: "12h"
      pattern: "normal-and-peak"
    - name: background_jobs
      duration: "4h"
      jobs: ["reconciliation", "cleanup"]
    - name: cool_down
      duration: "2h"
      target_rps: 0
  observations:
    - heap_after_gc
    - process_rss
    - open_file_descriptors
    - active_database_connections
    - queue_oldest_message_age
    - p95_latency
    - p99_latency
    - error_rate
    - disk_usage
  stop_conditions:
    - "Service SLO threshold exceeded"
    - "Database connection headroom below approved minimum"
    - "Disk capacity safety threshold reached"
    - "Telemetry data unavailable beyond allowed interval"
  owners:
    test: performance-engineering
    service: checkout-service-owner
    operations: production-operations
```

The 24-hour duration here is illustrative. If the system runs weekly batches or month-end reconciliation, simulate or run dedicated tests covering those cycles.

## 11. Archiving Evidence for the Operational Readiness Review

ORR evaluates long-term service sustainability, not just a single snapshot at high load. A soak test evidence package can include:

| Evidence | Content to Verify | Typical Owner |
|---|---|---|
| Test plan | Hypotheses, scope, workload, duration, warm-up, and stop thresholds | Performance Engineer / Service Owner |
| Environment & version | Build, config, topology, quotas, dataset, and dependencies | Development / Platform |
| Workload generator | Profile, run ID, request rate, stability, and generator metrics | Performance Engineer |
| Telemetry | Dashboards, metrics, logs, traces, completeness, and timestamps | Observability / Operations |
| Resource trends | Memory, GC, FDs, connections, threads, queues, disk, and cache | Development / Platform |
| SLIs/SLOs | Latency, error rate, throughput, and business quality over time | Service Owner / Operations |
| Alerts & runbooks | Alert events, recipients, actions, and drill outcomes | Operations |
| Anomaly analysis | Timeline, hypotheses, profiles/diagnostics, and root cause | Relevant Component Owner |
| Conclusions & actions | Pass/fail criteria, test limits, owners, and remediation deadlines | Service Owner |

### Post-Soak-Test Readiness Checklist

- [ ] Workload profile represents critical flows and operational cycles.
- [ ] Environment, versions, configurations, and test data are recorded.
- [ ] Duration covers relevant runtime cycles and periodic tasks.
- [ ] Load generators are not bottlenecks and are monitored separately.
- [ ] Telemetry is complete, time-synchronized, and linked to run IDs.
- [ ] Memory, file descriptors, sockets, threads, connections, and handles show no uncontrolled upward trend.
- [ ] Queue backlog, oldest age, disk, logs, cache, and cardinality stay within limits.
- [ ] Latency, error rate, throughput, and SLIs/SLOs do not degrade beyond criteria.
- [ ] Sufficient headroom remains at test end and after peak/batch cycles.
- [ ] Alerts fire and route to the right recipients within test scope.
- [ ] Anomalies have analysis, owners, actions, and re-test results.
- [ ] Test limits and unsimulated cycles are explicitly documented.

If data is missing or tests omit critical cycles, mark the status as insufficient evidence rather than passing by default. Authorized decision-makers must review residual risks and decide whether extra testing, rollout constraints, or heightened monitoring are needed.

## 12. Common Mistakes

- **Running tests that are too short:** misses cleanup cycles, batches, or slow leaks. Choose duration based on operational rhythm and observable accumulation rates.
- **Using unrepresentative workloads:** repeating a single simple endpoint skips critical paths and dependencies. Simulate realistic business ratios and datasets.
- **Not monitoring the load generator:** a bottlenecked generator lowers actual load below plan and yields falsely clean results.
- **Skipping warm-up or arbitrarily dropping data:** JIT and cache warm-up can skew trends; separate phases per plan and retain raw data.
- **Watching only memory:** leaks also hit sockets, file descriptors, threads, queues, disk, database sessions, or cloud resources.
- **Watching only averages:** p95/p99 and oldest queue age can deteriorate while averages look flat.
- **Failing to compare equivalent load windows:** workload shifts can be mistaken for cumulative degradation.
- **Raising limits to mask leaks:** increasing heap or connection caps delays failure without fixing the root cause.
- **Not observing after ramp-down:** idle/cleanup phases distinguish legitimately retained resources from leaked ones.
- **Ignoring periodic tasks:** backups, compaction, rotation, and batches can trigger cyclic issues.
- **Not documenting test limits:** clean runs in smaller environments or missing dependencies do not prove production equivalence.
- **Not re-running after fixes:** a code or config patch does not prove a leak is gone until re-verified.

Soak testing provides a time-based view of service health and capacity. With representative workloads, reliable telemetry, pre-agreed criteria, and multi-cycle trend analysis, teams can catch leaks and cumulative degradation early. Those findings help Service Owners, Development, Platform, and Operations decide whether the service has enough headroom, alerting, and support procedures for production or needs further remediation.
