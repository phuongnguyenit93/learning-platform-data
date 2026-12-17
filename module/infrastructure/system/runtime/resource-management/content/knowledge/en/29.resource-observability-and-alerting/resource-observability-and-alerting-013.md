# Alerting on Resource Exhaustion Trends and Service Impact

## Why Alert on Trends?

Resources rarely run out instantaneously. CPU can climb gradually, post-GC heap can drift away from baseline after each load cycle, file descriptors can be held progressively longer, connection pools can accumulate waiting borrowers, or temporary disk space can shrink steadily. Alerting only when hitting a hard limit means operations teams find out after requests are already timing out, failing, or processes are killed.

The goal of resource alerting is detecting an approach toward limits early, estimating time remaining before exhaustion, and linking resource usage to service impact. A good alert must answer:

- Which resource is at risk of exhaustion, and on which instance/workload?
- Is usage rising, flat, or falling?
- At the current growth rate, when could exhaustion occur?
- Have request latency, error rate, throughput, or SLOs already been impacted?
- Which dashboard, log, trace, or runbook should the on-call engineer inspect?

Never page merely because a single gauge spiked on one scrape. Evaluate capacity, trend, sustained duration, measurement reliability, and service-impact signals. High resource utilization with steady throughput and latency may be healthy operation; conversely, a small queue with rapidly climbing wait duration can warn of an early outage.

## 1. Foundational Concepts

### 1.1. Capacity, Usage, Utilization, and Saturation

| Concept | Meaning | Example |
|---|---|---|
| Capacity | Useful serving limit or ceiling | 100 connections, 4 GiB memory limit |
| Usage | Resource currently consumed | 72 active connections |
| Utilization | Ratio of usage to measurable capacity | 72% connection capacity |
| Saturation | Demand exceeding serving capacity, typically shown as queues/waits/rejections | 40 borrowers waiting for connections |
| Headroom | Remaining capacity | 28 connections left |
| Exhaustion | Zero useful capacity left or hard limit hit | Out of file descriptors, OOM, queue rejections |

High utilization does not automatically mean saturation. CPU can run at 85% while still meeting latency targets; a connection pool can sit at 100% active with short transactions and zero pending borrowers. Conversely, a pool at only 60% active can already breach SLOs if requests pile up waiting on one specific lock.

### 1.2. Leading Indicators vs. Lagging Indicators

- Leading indicators warn of impending risk: heap growth rate, queue wait, pending connections, file descriptor growth, GC pause trends, or disk free-space slope.
- Lagging indicators show damage already occurring: request timeouts, 5xx responses, OOMs, rejected tasks, connection acquisition failures, or SLO burn.

Use both. Leading indicators buy response time; lagging indicators confirm impact and set urgency.

### 1.3. Alerts, Warnings, and Dashboards

- Dashboards help operators explore state and trends.
- Warnings create investigative work without necessarily waking on-call engineers.
- Page/critical alerts demand immediate action because the service is degraded or at imminent risk of failing.

Do not turn every metric into an alert. An alert should exist only when there is a clear action, a clear owner, and a useful runbook.

## 2. Choosing Data Sources and Measurement Scopes

### 2.1. Identifying Resource Owners

Before writing rules, document who owns each resource and where capacity is measured:

| Resource | Usage/Capacity Source | Saturation Signal |
|---|---|---|
| CPU | Process/JVM, host, or container quota | CPU throttling, run queue, request latency |
| Heap | JVM memory pools and GC | Old-gen occupancy, allocation pressure, GC pauses |
| Off-heap/native | `BufferPoolMXBean`, NMT, RSS/cgroup | Direct buffer usage, native growth, memory pressure |
| Threads | `ThreadMXBean`, executors, OS/cgroup PIDs | Active workers, queue wait, PID headroom |
| File descriptors | OS process metrics | Open FD ratio, `EMFILE`, FD growth |
| Sockets | OS/network metrics, client/server pools | Connection counts, pending connects, `TIME_WAIT` |
| Connection pools | Pool MBeans/metrics | Active=max, pending borrowers, acquire latency |
| Queues/buffers | Application/queue metrics | Queue depth, age, wait time, dropped messages |
| Disk/temp files | Filesystem/container metrics | Free bytes/inodes, growth rate, write latency |

Clarify whether metrics are process-level, container-level, host-level, or dependency-level. Never compare usage from one scope against capacity from another—such as process RSS against host memory limit.

### 2.2. Standardizing Identities and Dimensions

Every time series needs stable dimensions such as `service`, `environment`, `region`, `cluster`, `instance`, `resource type`, `pool`, or `dependency`. Use well-scoped instance identities to locate specific processes; use service-level aggregations to gauge overall blast radius.

Avoid labels for request IDs, user IDs, raw URLs, SQL, exception messages, or thread IDs. High cardinality inflates metrics backend RAM/CPU and turns telemetry itself into an exhaustion risk.

### 2.3. Collecting at Appropriate Frequencies

Scrape intervals must be significantly shorter than the time it takes a resource to exhaust, without oversampling unnecessarily. A disk with 10 GiB free growing at 1 MiB/minute does not need 1-second scrapes; a queue that can fill in seconds needs faster sampling.

Choose intervals based on response time, expected time-to-exhaustion, and telemetry cost. Keep high-resolution recent data for short incidents and long-term rollups for capacity trends.

## 3. Establishing Baselines and Alert Thresholds

### 3.1. Do Not Use One Universal Threshold for Every Service

Thresholds depend on resource limits, traffic patterns, workload mix, replica counts, SLOs, and time needed to scale or mitigate. 80% CPU can be normal for batch jobs yet dangerous for interactive services with climbing queue waits. 75% heap right after a peak load can be healthy if GC reclaims it; post-GC old-gen occupancy climbing across cycles is what warrants concern.

Base thresholds on:

- Effective capacity and mandatory headroom.
- Hourly/daily baselines and batch schedules.
- Rate of change and time-to-exhaustion.
- Queue/wait/rejections and latency/error rates.
- Time operators need to react.

### 3.2. Static Thresholds

Static thresholds are straightforward and suit known hard limits or capacities. Examples:

- Alert when file descriptor usage exceeds 80% of the soft limit.
- Alert when cgroup PID usage exceeds 85% of `pids.max`.
- Alert when free disk drops below the minimum reserved for cleanup/rotation.
- Alert when connection pool pending borrowers stay above zero persistently.

Percentages are starting points only. Measure under production-like load and include headroom for deployments, bursts, rolling restarts, and remediation time.

### 3.3. Time-Based Baselines

Services exhibit different patterns during peak hours versus overnight. Baselines can use rolling medians, percentiles, or seasonal windows matching the same time of day/week. Medians resist outliers better than means; percentiles expose tails.

Do not blindly learn baselines from all historical data. A prolonged incident can get absorbed as the new "normal." Exclude incident windows, maintenance, deployments, and capacity changes from baselines, or label them explicitly.

### 3.4. Dynamic Thresholds and Anomaly Detection

Dynamic thresholds help when workloads are seasonal and static thresholds fire false positives. However, anomaly scores do not replace hard-limit guardrails. Combine:

- Anomaly relative to baseline.
- Absolute threshold near capacity.
- Growth rate or time-to-exhaustion.
- Service symptoms like latency, errors, or rejections.

An anomalous metric with plenty of headroom and zero service impact warrants a warning. A metric that does not look anomalous relative to baseline yet approaches a hard limit demands higher urgency.

### 3.5. Hysteresis and Hold Durations

To prevent alerts from flapping around a threshold, separate open and close thresholds. For example, fire when usage stays above 85% for 5 minutes and resolve only when usage stays below 75% for 10 minutes.

Hysteresis suppresses flapping. Pending hold durations must be shorter than time remaining before exhaustion; never wait 15 minutes to confirm if a resource can exhaust in 3 minutes.

### 3.6. Handling Missing Data and Scrape Failures

Missing metric data does not mean a resource sits at zero. Distinguish:

- Down targets or failing exporters.
- Renamed metrics after deployments.
- Legitimately scaled-down instances.
- Queries returning empty due to bad labels/filters.

Create dedicated alerts for unavailable telemetry targets or scrape failures. Avoid rules that turn missing series into zero and prematurely resolve active resource alerts.

## 4. Using Trends and Time-to-Exhaustion

### 4.1. Calculating Growth Rate

For a resource with finite capacity whose usage grows roughly linearly over a window:

    growthRate = (usageNow - usageBefore) / elapsedTime
    headroom = capacity - usageNow
    timeToExhaustion = headroom / growthRate

Use `timeToExhaustion` only when `growthRate` is positive and meaningful. If `growthRate` is zero or negative, there is no linear exhaustion forecast.

For example, a filesystem with 12 GiB free growing at 1.5 GiB per hour:

    timeToExhaustion = 12 / 1.5 = 8 hours

If operations needs 2 hours to investigate and clean up, alert before `timeToExhaustion` drops below response time plus a safety margin.

### 4.2. Estimating Slope Instead of Two Points

Two isolated points are vulnerable to scrape jitter, GC, cleanup, or bursts. Use regression/slopes over sufficiently long windows, or monitoring-backend rate/derivative functions. Also check:

- Short-window slope to catch sudden surges.
- Long-window slope to reveal underlying trends.
- Percentiles or robust regression when bursts/outliers occur.
- Confidence and sample counts so sparse data never triggers alerts.

### 4.3. Choosing Windows per Resource

| Resource | Short Window | Long Window |
|---|---|---|
| CPU | 1–5 minutes | 30–60 minutes |
| Heap/old gen | Several GC cycles or 5–15 minutes | 1–6 hours |
| File descriptors | 5–15 minutes | 1–24 hours |
| Disk/temp files | 15–60 minutes | 6–24 hours |
| Connection pool pending | 1–5 minutes | 15–60 minutes |
| Thread count | 5–15 minutes | 1–6 hours |

These are starting examples. Tune windows to resource volatility and real response capabilities.

### 4.4. Forecasts Must Include Operational Headroom

Never treat the full hard limit as usable capacity. Reserve headroom for:

- Traffic bursts and request fan-outs.
- Rolling deployments or autoscaling overlaps.
- GC/native memory fluctuations.
- File rotation, temp-file cleanup, and log spikes.
- Management/diagnostic operations during incidents.
- On-call response time and scaling latency.

Set safe capacity below the hard limit. Alert at safe capacity or when `timeToExhaustion` falls below response time, whichever occurs first.

## 5. Linking Resource Alerts to SLOs and Service Impact

### 5.1. Resource Usage Is Not User Impact

Resource metrics explain potential causes; service metrics show actual user impact. Service signals typically include:

- Request latency p50/p95/p99.
- Error rates by status or error class.
- Throughput and rejected request ratios.
- Queue age and end-to-end processing delays.
- Availability, success ratios, and SLO error budgets.

Page-worthy alerts usually require service symptoms or exhaustion imminent enough that response time is tight. Standalone resource trends generally fit warnings or capacity tickets.

### 5.2. Combining Leading and Lagging Signals

| Resource Signal | Service Symptom | Interpretation |
|---|---|---|
| Rising CPU throttling | Rising p99 latency and timeouts | CPU quota is impacting requests |
| Rising post-GC old-gen occupancy | Rising latency/GC pauses or OOM risk | Retained heap may be accumulating |
| Threads/workers near max | Rising queue wait and request timeouts | Thread capacity is saturated |
| Pool active=max, pending rising | Rising DB request latency | Pool or database is bottlenecked |
| File descriptors near limit | Socket/file open failures | Process about to run out of handles |
| Free disk dropping fast | Write failures or queue backlogs | Temp/log/storage at risk of filling |
| Rising native RSS/direct memory | Container memory pressure or `OOMKilled` | Off-heap is eating headroom |
| Rising message queue age | Consumer lag and processing SLO misses | Consumer capacity lags arrival rate |

### 5.3. When to Use AND vs. OR?

- Use `AND` when high resource utilization can be benign and only merits paging alongside service symptoms—for instance, high CPU usage `AND` p99 latency breaching SLO in the same window.
- Use `OR` when a condition is an emergency on its own—for instance, a confirmed deadlock, file descriptor exhaustion, or `timeToExhaustion` shorter than response time.
- Use standalone warnings for leading indicators prior to user impact—for instance, positive heap slope across GC cycles while error rate remains normal.

Do not force every resource alert to wait for user impact. If a process can OOM in 2 minutes, waiting for error rates to climb is too late.

### 5.4. Error Budgets and Burn Rates

For request-based SLOs, define bad events consistently—for example, failed requests or requests breaching latency objectives. Burn rate is error budget consumption relative to the allowed rate:

    burnRate = observedBadEventRatio / allowedBadEventRatio

For example, a 99.9% availability SLO allows a 0.1% bad-event ratio. Observing 1% failed requests in a window equals a 10x burn rate.

Burn rates separate brief blips from sustained outages rapidly draining budget. Resource alerts can be paired with burn-rate alerts to pinpoint causes, though utilization thresholds should never replace SLO alerts.

### 5.5. Multi-Window, Multi-Burn-Rate

Combine short and long windows to catch both sharp spikes and slow burns. For example:

- 5-minute short window to detect recent impact.
- 1-hour long window to confirm persistence.
- Page only when burn rate exceeds thresholds across both windows per policy.

Derive burn-rate thresholds from the SLO period, acceptable budget consumption per alert, and response time. Do not copy fixed constants blindly across different SLOs.

### 5.6. Attaching Resource Context to SLO Alerts

When an SLO alert fires, dashboards should display contemporaneous resource metrics: CPU/throttling, heap/GC, threads/queues, connection pools, FDs/sockets, disk, and downstream latencies. Correlate by service, instance, dependency, and time range; avoid joining on request IDs that explode cardinality.

## 6. Alerting by Resource Group

### 6.1. CPU and CPU Quota

CPU alerts must separate process CPU, host CPU, and container CPU quota. Containers can suffer throttling even with ample free host CPU when container quota runs out within a period.

Track:

- Process CPU utilization and CPU time.
- Container CPU usage versus quota/limit.
- CPU throttled periods and throttled time.
- Run queues or runnable thread counts.
- Request latency, throughput, and timeouts.

A practical rule alerts when CPU throttling ratio stays high `AND` p95/p99 latency exceeds SLO. High CPU without throttling, queuing, or latency impact usually needs only a dashboard indicator or capacity warning.

### 6.2. Heap and Garbage Collection

Instantaneous heap usage swings with allocations and GC. Do not page simply because heap used crosses a percentage on one scrape. Observe:

- Old-gen occupancy after major/mixed GCs or comparable collection cycles.
- Allocation rate and promotion rate.
- GC pause p95/p99, frequency, and concurrent GC duration.
- Time spent in GC or GC overhead.
- Heap headroom relative to `Xmx` and container memory budget.
- OOM events and allocation failures.

A concerning signal is post-GC old-gen baseline rising across multiple cycles without drops in allocation/retained objects, or rising GC pauses paired with falling throughput. Use heap dumps/JFR when investigating; alerts should only trigger diagnostic captures under bounded policies.

### 6.3. Container Memory and Native/Off-Heap

Heap is not all process memory. Containers also consume metaspace, code cache, thread stacks, direct buffers, native libraries, mmaps, and allocator arenas. Track:

- Process RSS and container/cgroup memory usage.
- Cgroup `memory.current`, `memory.high`, `memory.max`, and `memory.events` where available.
- Direct buffer pool usage and counts.
- Native Memory Tracking summary/diff if enabled.
- Heap committed/used/max and non-heap pools.

Alert early when cgroup memory nears `memory.high`/`max` or RSS climbs rapidly even with stable heap. Never wait for `OOMKilled` to page. Keep headroom for native allocations and rolling deployments.

### 6.4. Combining Heap and Container Memory

| Heap | RSS/Cgroup | Interpretation |
|---|---|---|
| Rising | Rising | Heap retention/allocation is likely the primary driver |
| Stable | Rising | Check direct/native memory, thread stacks, mmaps, or allocators |
| Rising | Stable | Likely still inside committed/reserved headroom; watch cgroup margin |
| Drops after GC | Does not drop | Native memory, page cache, or cgroup accounting may still retain it |

Never add heap used to RSS because RSS already includes resident heap pages; they are two views of memory. Use per-region memory budgets to prevent double-counting.

### 6.5. Threads and PID Budgets

Track live/peak/total-started platform threads, thread states, executor active/max, queue depth, rejections, and OS/cgroup PID usage. Alert when live count rises without returning to baseline, total-started rate spikes abnormally, or PID headroom shrinks fast.

Do not page on `WAITING` counts alone, as idle workers normally stay `WAITING`/`PARKED`. Pair states with queue wait, completed task rates, request latency, and resource ownership. For virtual threads, use JDK-appropriate tooling/JFR; `ThreadMXBean` counts do not represent total virtual threads.

### 6.6. File Descriptors and Sockets

Monitor open FDs against process soft/hard limits, FD growth rate, socket states, connect failures, and `EMFILE`/`ENFILE` errors. Alert early on sustained FD growth or when headroom drops below burst/diagnostic needs.

Separate FD leaks from connection churn. Rising `TIME_WAIT` can reflect churn or connection-closing patterns rather than an FD leak. Combine FD counts, socket states, connection pools, accept backlogs, and network errors.

### 6.7. Connection Pools and Queues

Monitor active/idle/max connections, pending borrowers, acquire latency p95/p99, timeout counts, and connection usage duration. `Active=max` is a strong saturation signal only when paired with pending/waits or rising acquire latency.

For queues, measure depth, capacity, oldest-message age, enqueue/dequeue rates, consumer lag, and rejections/drops. Steady high queue depth may be safe if age stays low and throughput balances; steadily rising queue age signals consumers lagging arrival rates.

### 6.8. Disk, Temp Files, and Inodes

Monitor free bytes, free inodes, write latency, I/O wait, log/temp-file growth rates, and estimated time to disk full. Filesystems can exhaust inodes before bytes, so track both capacities.

Alert per mount/path and actual container volume holding data. Do not collapse all filesystems into one host-wide gauge when workloads rely on separate volumes.

## 7. Designing Severity, Routing, and Deduplication

### 7.1. Severity Tiers by Time and Impact

| Severity | Typical Condition | Expected Response |
|---|---|---|
| Info | Baseline shifts or capacity events needing no immediate action | Record on dashboards/events, do not page |
| Warning | Sustained degrading leading indicator with ample headroom left | Investigate during business hours or on shift |
| Critical/Page | SLO currently breached or exhaustion likely before manual intervention | Immediate on-call response |
| Ticket/Capacity | Long-term upward trend needing scaling, optimization, or capacity purchase | Schedule with owner and due date |

Define severities through organizational policy. Even warnings need owners and due dates; unowned warnings decay into alert noise.

### 7.2. Routing by Owner and Blast Radius

Route alerts to the team owning the service or resource. A shared database outage can affect many services; root-cause alerts go to the database/platform owner, while per-service symptoms are grouped or linked to reveal blast radius.

Include `service`, `environment`, `region`, `cluster`, `instance`, `resource`/`pool`, `severity`, and runbook URL in labels/annotations. Never dump all alerts into one shared channel lacking clear ownership.

### 7.3. Grouping and Deduplication

When 40 replicas in a cluster cross a CPU threshold together, do not fire 40 separate pages if cause and remediation are identical. Group by service, environment, region, resource type, or dependency while listing affected instances in alert details.

Use stable fingerprints and deduplication windows. Do not group so broadly that unrelated issues merge into one alert, nor so narrowly that one incident spawns hundreds of pages.

### 7.4. Inhibition and Dependency-Aware Alerts

When a root-cause alert fires, inhibit directly dependent symptom alerts to cut noise while keeping metrics and links accessible. For example, a database-down alert can inhibit a flood of pool acquire timeout alerts; avoid inhibiting high-priority user-impact SLO pages when they convey critical status.

### 7.5. Annotations Must Point to Action

An alert should include:

- Concise summary describing resource and state.
- Description containing usage, capacity, threshold, slope/time-to-exhaustion, and service symptoms.
- Affected instance/pool/dependency and dashboard link.
- Runbook with verification steps and safe mitigations.
- Owner/team, severity, start time, and relevant deployment/version if available.

Never write just "CPU high" or "memory high." State specifics: "CPU throttling at 35% for 10m, p99 latency 2.4s vs. 800ms SLO," or "File descriptors at 8% headroom with slope projecting 20m to limit."

### 7.6. Silences and Maintenance Windows

Silences temporarily mute notifications during planned maintenance without deleting metrics or alert history. Scope them tightly by service/instance/resource with automatic expiration. After maintenance, confirm alerts unmute cleanly and data is still evaluated.

Never use long-term silences to mask unowned alerts or bad thresholds. Fix the rule or convert it into an assigned ticket.

### 7.7. Monitoring Alert Fatigue

Track page counts, warnings, duplicate notifications, false positives, acknowledgment times, and unactionable alert ratios. Periodically audit noisy rules, merge duplicates, and recalibrate thresholds using production data. Sudden alert surges can also indicate telemetry or cardinality problems.

## 8. Sample Alert Rules

The expressions below are backend-agnostic pseudocode. Substitute real metric names, aggregations, and durations for your exporter.

### 8.1. CPU Throttling with Latency

    WARN when cpu_throttled_ratio(service) > baseline_threshold for 5 minutes

    PAGE when cpu_throttled_ratio(service) > critical_threshold
         AND request_p99(service) > latency_slo for 5 minutes

If a container has no CPU quota, throttled ratios may be meaningless. Fall back to process CPU, runnable queues, host contention, and service latency.

### 8.2. Heap Retention and Container Memory

    WARN when post_gc_old_gen_slope > allowed_growth_rate
         AND condition holds across several GC cycles

    PAGE when cgroup_memory_headroom < required_response_headroom
         OR OOM / allocation_failure event occurs

Never page on raw heap used alone. Use post-GC trends and cgroup memory to separate heap retention from native memory pressure.

### 8.3. File Descriptor and Disk Exhaustion

    WARN when fd_usage_ratio > 0.80 for 10 minutes

    PAGE when fd_headroom < burst_and_diagnostic_reserve
         OR disk_time_to_full < response_time + safety_margin

Monitor both free bytes and free inodes. Use process FD limits and the exact filesystem mount as capacity denominators.

### 8.4. Connection Pool and Queue Saturation

    WARN when pool_pending_borrowers > 0 for 2 minutes

    PAGE when pool_acquire_timeout_rate > error_budget_threshold
         OR queue_oldest_age > processing_slo

Active connections equal to max without pending waits is not necessarily an incident. Always correlate acquire latency, hold duration, query latency, and service symptoms.

### 8.5. Thread/PID Pressure

    WARN when thread_growth_rate > baseline AND live_threads rising for 15 minutes

    PAGE when pid_headroom < native_thread_reserve
         OR native_thread_creation_failure occurs

Do not page on thread growth during planned startup windows if scaling matches design and PID headroom remains adequate.

## 9. Resource Exhaustion Alert Runbook

When receiving a warning or page, follow this sequence:

1. Identify service, environment, region, instance, resource, and start time.
2. Inspect current metric, baseline, slope, headroom, and time-to-exhaustion; verify capacity denominator matches scope.
3. Check service impact: p95/p99 latency, error rate, throughput, rejected requests, queue age, and SLO burn rate.
4. Compare instances/replicas to separate a single bad instance from service-wide or shared-dependency issues.
5. Check recent deployments, autoscaling, traffic bursts, batch jobs, maintenance, and limit changes around alert onset.
6. Open the resource-specific runbook: CPU profile/throttling, GC/heap, thread dumps, FD/sockets, pool pending, or disk/inodes.
7. Apply bounded mitigations: reduce admission, pause batch jobs, scale safely, run safe cleanups, or shift traffic.
8. Monitor resource and service symptoms post-mitigation; confirm headroom grows and SLO recovers.
9. Document root cause, actions, duration, capacity impact, and follow-up owners.

### 9.1. When Trends Predict Exhaustion Without Symptoms Yet

Confirm the slope has enough samples and is not skewed by a transient burst, GC, or cleanup. Compare required response time against `timeToExhaustion`. If ample headroom remains, file a capacity ticket or warning with owner and due date; if exhaustion could arrive before response time, escalate severity and mitigate immediately.

### 9.2. When Resources Have Headroom Yet Service Is Impacted

Prioritize user impact. Look for saturation signals hidden by aggregate utilization: one hot shard/pool, lock contention, queue age, downstream latency, or CPU throttling. Never downgrade severity just because overall usage sits below threshold.

### 9.3. Post-Incident Verification

Ensure alerts resolve cleanly per recovery thresholds and hysteresis, not on a single dipped sample. Confirm queues/pending drain, threads/connections/FDs return, memory trends stabilize, and SLO burn stops. Record time-to-action and time-to-recovery to refine future thresholds.

## 10. Testing and Rolling Out Alerts

### 10.1. Testing Data and Rules

Before enabling notifications, confirm metrics exist, units match, labels match, and capacity denominators share the right scope.

Next checks:

1. Test rules under low usage, near threshold, above threshold, and missing metrics.
2. Use replayed data or test fixtures to verify opening/closing across windows and hysteresis.
3. Verify scale-ups/downs, rolling deploys, and instance replacements do not trigger false alerts.
4. Verify aggregation when multiple replicas fire simultaneously and deduplication across repeated incidents.
5. Verify maintenance windows and silence expirations.
6. Verify annotations include owner, dashboard, threshold value, current value, and runbook.

### 10.2. Phased Rollout

1. Run rules in query/shadow mode to observe firing history without paging.
2. Enable warnings or tickets first and track false positives and alert volume.
3. Run game days with on-call engineers: verify alerts are actionable and runbooks contain needed details.
4. Enable paging only after validating severity, routing, deduplication, and response paths.
5. Roll out by service/region/canary before broad adoption.
6. Review after incidents and after any capacity, autoscaling, or runtime version change.

## 11. Common Alert Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Alerting only at hard limits | Zero reaction time left | Use safe capacity, slopes, and time-to-exhaustion |
| Paging solely on high utilization | False positives on normal workloads | Pair saturation and service symptoms |
| Relying solely on service error rates | Late detection when resources near exhaustion | Add leading resource indicators |
| Applying one threshold to every service | Mismatches workloads and SLOs | Establish per-service baselines and capacities |
| Omitting hysteresis | Alert flapping | Separate open/close thresholds and pending windows |
| Treating missing metrics as zero | Alerts auto-resolve when exporters fail | Alert on unavailable telemetry separately |
| Using host capacity for container usage | Wrong utilization ratios | Match process/container/host scopes |
| Averaging all instances together | Hides one exhausting replica | Track max/percentiles and instance details |
| Ignoring rolling deployments | Unexpected connection/thread spikes | Account for replica overlap and surge capacity |
| Paging on every alert | Alert fatigue | Enforce clear severity, routing, and owners |
| Omitting deduplication | One incident triggers floods of notifications | Group by root cause and blast radius |
| Alerts without runbooks/owners | No clear remediation | Annotate with owner, dashboard, and steps |
| Letting baselines learn incident data | Outages become the new normal | Exclude incidents/maintenance from baselines |
| Oversampling or high cardinality | Monitoring causes resource load | Choose bounded intervals and dimensions |

## 12. Production Review Checklist

Before promoting resource alerts to production, verify:

1. Does every metric have clear units, owner, scope, and capacity denominator?
2. Are both leading indicators and service-impact indicators present?
3. Do baselines account for seasonality, deployments, and maintenance?
4. Do static hard-limit guardrails sit alongside dynamic thresholds?
5. Are slopes/time-to-exhaustion and response headroom configured?
6. Are hysteresis, pending durations, and recovery criteria configured?
7. Do missing data/scrape failures have separate alerts?
8. Are process, container, host, and dependency metrics clearly separated?
9. Do SLO/error-budget burn-rate alerts cover user impact?
10. Do alerts define severity, owner, routing, grouping, and deduplication?
11. Do annotations show current values, thresholds, dashboards, and runbooks?
12. Have rules been tested against missing data, scaling events, and alert storms?
13. Was a shadow/warning rollout completed before enabling paging?
14. Are alert fatigue and false-positive rates reviewed periodically?

## Conclusion

Resource alerting must detect exhaustion trends before hitting hard limits and tie those risks to service impact. Separate capacity, usage, utilization, and saturation; combine baselines, static guardrails, slopes, and time-to-exhaustion with hysteresis and missing-data handling. Preserve headroom for bursts, deployments, and response times.

Design per-resource alerts while evaluating them in SLO context: CPU quota/throttling, post-GC heap, container/native memory, threads/PIDs, FDs/sockets, connection pools, queues, disk, and inodes. Use leading indicators for early warnings, lagging indicators and burn rates to confirm user impact. Urgent alerts can still trigger on imminent exhaustion risk even before latency or error rates climb.

Severity, routing, grouping, deduplication, inhibition, and annotations determine whether an alert is actionable. Every alert needs an owner, dashboard, and runbook. Test against missing data, scaling, bursts, and alert storms; graduate from shadow/warning to paging only after validation. Continuously monitor false positives and alert fatigue so your alerting system stays trustworthy.
