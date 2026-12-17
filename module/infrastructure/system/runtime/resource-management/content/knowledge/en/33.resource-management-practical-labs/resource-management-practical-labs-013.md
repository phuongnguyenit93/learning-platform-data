# Building Dashboards and Runbooks for CPU, Memory, Threads, Files, and Pools

## 1. Operational Objectives

A good resource dashboard must quickly answer three questions: where is the service being impacted, which resource is approaching its limit, and what should the on-call engineer do next. A runbook turns those signals into an ordered investigation procedure with stop conditions and a way to verify recovery.

In the RUNTIME_RESOURCE_MANAGEMENT module, monitoring covers CPU, heap and off-heap memory, threads, file descriptors, sockets, connection pools, executor queues, and buffers. These resources are interconnected: threads can wait on connections; connections hold sockets; queued tasks retain heap objects; GC increases CPU usage and lengthens resource hold times.

A dashboard is not merely a collection of charts. Every panel needs units, meaning, limits, appropriate breakdowns, and a path to action. A runbook is not merely a list of commands; it must guide impact assessment, evidence preservation, safe load shedding, and verifying the system has returned to a stable state.

## 2. Observability Model from Request to Resources

A request typically crosses multiple boundaries:

    Client
      |
      v
    Server admission / request threads
      |
      v
    Executor queue -> worker threads
      |
      +---- CPU computation
      |
      +---- JDBC / HTTP pool -> socket -> downstream
      |
      +---- heap / direct buffer / file I/O
      |
      v
    Response

Each boundary has its own capacity and wait time. For instance, an executor queue can fill because workers are waiting on JDBC connections; the JDBC pool can fill because transactions hold connections too long; the database may still show low CPU because borrowers are waiting on locks or remote calls inside transactions.

The dashboard must let you view request latency, CPU, memory, threads, queues, file descriptors, and pools over the same time range. When one signal shifts, the on-call engineer must be able to drill down into related resources.

## 3. Dashboard Design Principles

An operational dashboard should:
- Put user impact and SLOs front and center.
- Show current values alongside trends and thresholds.
- Use explicit units: cores, bytes, threads, descriptors, connections, seconds.
- Distinguish process, container, replica, and fleet scopes.
- Display limits/capacities alongside usage.
- Include p50/p95/p99 for latencies and wait times.
- Annotate deploys, restarts, autoscaling, and incident events.
- Link to relevant traces, logs, thread dumps, or runbooks.
- Share the same time range when comparing panels.
- Use only bounded-cardinality labels.

Do not stack dozens of equally prominent panels. On-call responders need to see impact, at-risk resources, and drill-down direction within the first few seconds.

## 4. Distinguishing Process, Container, Replica, and Fleet

Four scopes are frequently confused:

- **Process/JVM:** metrics for a single JVM such as heap, GC, threads, and process RSS.
- **Container/cgroup:** CPU/memory/PIDs accounted per container or cgroup.
- **Replica/pod:** one service instance along with sidecars or associated containers.
- **Fleet/service:** aggregate or distribution across all serving replicas.

A single pod may use few connections while the fleet still exceeds the database budget because replica count grew. A JVM may have stable heap while pod cgroup memory climbs due to a sidecar or file cache. Always include scope in panel and metric names.

## 5. Golden Signals and Resource Signals

Place these signals side by side:

| Group | Metrics | Meaning |
|---|---|---|
| Traffic | Request rate, task arrival rate | Incoming work volume |
| Errors | HTTP 5xx, timeouts, rejections | Failed or rejected work |
| Latency | p50/p95/p99 | Caller experience |
| Saturation | CPU, memory, thread, FD, pool utilization | Proximity to resource limits |
| Queueing | Queue depth, oldest age, pending acquires | Work waiting |
| Progress | Completed throughput, recovery time | Whether the system continues making progress |

Resource saturation is not necessarily an incident if SLOs hold and headroom remains. Conversely, a small queue whose oldest age exceeds the deadline may already be causing severe impact.

## 6. CPU Dashboard

CPU panels should include:
- Container CPU usage in cores.
- CPU quota/limit and CPU request if applicable.
- CPU throttled periods/time.
- Process CPU user/system.
- CPU usage per replica and fleet.
- Runnable thread count or run queue if available.
- CPU profile/JFR link for investigations.
- Request latency and throughput on the same time axis.

Read CPU usage relative to container quota, not directly against total host CPUs. A container with a 1-CPU quota can show 100% when using one core even if the host has many idle cores.

### 6.1. CPU Throttling

High CPU usage combined with rising throttling and degrading latency indicates the container is hitting its quota. If CPU usage is high without throttling and SLOs still hold, the service may simply be using capacity efficiently.

Cgroup v1 and v2 metrics have different names. For example, cgroup v2 exposes `cpu.max` and `cpu.stat`; exporters may convert them into separate metrics. Dashboards must document sources and semantics clearly.

### 6.2. CPU Profiles and Hot Paths

Dashboards do not replace profilers. When CPU saturation persists:
1. Select a representative replica and a steady-state window.
2. Record JFR or a CPU profile for a short duration.
3. Inspect self CPU, call trees, and CPU-consuming threads.
4. Separate computation from GC/JIT, lock contention, and busy loops.
5. Tag profiles with build/version and timestamp.

Do not automatically enable heavy profilers across every replica during an incident. Evaluate overhead and storage before collecting.

## 7. Memory Dashboard: Heap and GC

Monitor:
- Heap used, committed, and max.
- Post-GC old generation occupancy.
- Allocation rate.
- GC count and pause duration p95/p99.
- Concurrent GC cycle duration if supported by the collector.
- Metaspace used/committed.
- Class count or classloader statistics when needed.
- OOM events and restart counts.

Heap usage rising during warm-up or cache warming is insufficient to conclude a leak. Look at post-GC trends under consistent workloads. If the post-GC baseline climbs steadily across multiple cycles, investigate retention, caches, queues, and object ownership.

### 7.1. Off-Heap Memory

Heap does not represent the entire process/container. Include:
- Direct buffer used/capacity.
- Native Memory Tracking categories if enabled.
- Process RSS/PSS.
- Container/cgroup memory current/max.
- Memory events/OOM kills.
- Thread stack and native library headroom.
- Mapped files and file cache when relevant.

RSS and cgroup memory do not necessarily equal heap used plus NMT committed. Dashboards should display separate sources and avoid summing metrics that may overlap.

### 7.2. Memory Pressure and OOM

Alerts should combine usage level, growth rate, and headroom to the hard limit. For example, stable 85% usage may be less urgent than 75% usage climbing rapidly alongside OOM events.

When container memory approaches its hard limit, inspect heap, direct memory, threads, mmap, native libraries, and file cache. Do not raise `-Xmx` by default; doing so can shrink native headroom.

## 8. Thread and Executor Dashboard

Monitor:
- JVM platform thread count.
- Virtual thread count if used by the application.
- OS thread/PID cgroup current and max.
- Thread creation/failure rates.
- Thread states: `RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING`.
- Executor active/max workers.
- Queue depth/capacity/utilization.
- Oldest task age and queue wait p95/p99.
- Completed, failed, cancelled, and rejected task rates.
- Long-running task durations.

Do not treat every `WAITING` thread as an error; idle pool workers normally wait. Investigate when thread counts grow uncontrollably, many threads block on the same resource, active workers hit max, or queue age exceeds deadlines.

### 8.1. Thread Dump Drill-Down

During thread saturation:
- Capture 2–3 thread dumps a few seconds apart.
- Compare stacks to tell whether threads are making progress or stuck.
- Group by thread name and stack signature.
- Look for lock owners, `Future.get`/join, connection acquisition, and socket reads.
- Cross-reference with executor, trace, and pool metrics.

Thread dumps are point-in-time evidence. Do not look only at state; tie stacks to task/resource owners to find root causes.

## 9. File Descriptor Dashboard

On Unix-like OSes, file descriptors (FDs) represent files, sockets, pipes, event descriptors, and certain other handles. Monitor:
- Process open FD count.
- Process FD limit (`RLIMIT_NOFILE`).
- Relevant container/host limits.
- FD utilization = open FDs / configured limit.
- FD growth rate.
- File and socket breakdown when tools support it.
- `Too many open files` errors.

Common metrics are `process_open_fds` and `process_max_fds`; exact names depend on the exporter. If the limit is not exported, add the configured limit from runtime/OS and label its source clearly.

### 9.1. Reading FD Trends

FDs rising with request rate and falling as traffic drops can be normal load. FDs climbing in steps after each deploy or failing to fall after load subsides suggest leaks or incomplete cleanup.

Distinguish file FDs from socket FDs. A process can exhaust FDs via log/temp files, watchers, pipes, or sockets; looking only at total count does not reveal the resource category.

## 10. Socket and Network Dashboard

Monitor:
- Established socket count.
- `CLOSE_WAIT`, `TIME_WAIT`, and `SYN` states if exposed by the OS.
- Connection open/close rates.
- Connection resets/refused/timeouts.
- Accept backlog and listen queues.
- Network bytes/packets, retransmissions, and errors.
- DNS/TLS/connect latencies.
- Inbound/outbound connection counts by dependency.

Persistent `CLOSE_WAIT` typically warrants checking for application code failing to close sockets after peers close. High `TIME_WAIT` may reflect connection churn; do not automatically conclude a leak. Rising `SYN` backlogs or connection setup latency may relate to bursts, networking, or downstream accept capacity.

Do not alert solely on absolute socket numbers. Compare against baselines, limits, connection rates, and service SLOs.

## 11. Pool Dashboard: JDBC, HTTP, and Executor

Each pool should have its own panel:
- Active/in-use.
- Idle/available.
- Pending/waiting borrowers.
- Maximum size and remaining capacity.
- Acquire wait p50/p95/p99.
- Connection/task hold duration.
- Create/validate/evict/close rates.
- Timeout and rejection counts.
- Leak detection events if supported by the pool.

For executors, substitute active/max workers, queue depth/capacity, oldest task age, and rejections for active/idle connections. Do not merge all pools into one shared metric because database and HTTP pools have different capacities, semantics, and owners.

### 11.1. Pool Utilization Must Accompany Wait Metrics

Active/max above 90% can be an early warning, while pending borrowers and acquisition waits show whether callers are actually waiting. A pool briefly at 100% active with zero pending/wait may have no user impact.

High connection hold time alongside low query duration suggests the application holds connections outside database execution. Do not enlarge pool size before inspecting hold times and downstream capacity.

## 12. Metric Types and Semantics

| Type | Use For | Examples |
|---|---|---|
| Gauge | Current values that can go up or down | Heap used, active connections, queue depth |
| Counter | Cumulative totals, monotonic within a process lifetime | OOM events, rejected tasks, connection timeouts |
| Histogram | Distributions of durations/sizes | Request latency, acquire wait, task duration |
| Info/config gauge | Configurations or limits | Pool max, FD limit, CPU quota |

Counters reset on process restarts. Use rate/increase functions appropriate to your metrics system; never take the difference of two snapshots while ignoring resets. Histograms need buckets aligned with SLOs and cardinality limits.

Each metric must define:
- Unit.
- Scope.
- Aggregation.
- Reset behavior.
- Data source.
- Sampling/scrape interval.
- Bounds and behavior when metrics are unavailable.

## 13. Label Cardinality and Data Quality

Labels should be bounded and stable:
- service, environment, region.
- executor name or pool name.
- dependency class.
- result/rejection reason.
- platform-managed instance/pod.

Avoid request ID, task ID, user ID, email, raw URL, SQL text, and exception messages as metric labels. Use sampled traces/logs for per-operation details.

Do not create dynamic pool or executor names per tenant if tenant count is large. If per-tenant analysis is needed, use tiers/groups or bounded top-N rather than creating unbounded time series.

## 14. Overview Dashboard Layout

An overview dashboard can be organized into five rows:

**Row 1 — Impact**
- Request rate, completed throughput.
- p95/p99 latency.
- Error/timeout/rejection rates.
- SLO burn or availability.

**Row 2 — Saturation**
- CPU usage/quota/throttling.
- Container memory current/limit.
- Post-GC heap and GC pauses.
- Thread/PID utilization.

**Row 3 — Queues and Pools**
- Executor queue depth/oldest age.
- JDBC/HTTP active/max/pending.
- Acquire waits and timeouts.
- Socket/FD utilization.

**Row 4 — Trends**
- RSS/direct memory.
- FD/socket growth.
- Thread count.
- Pool hold duration.
- Queue backlog and recovery.

**Row 5 — Context**
- Deploy/restart/autoscaling annotations.
- Version/config.
- Links to traces, logs, profiles, and runbooks.

From the overview, you must be able to drill down by replica, executor, pool, and dependency.

## 15. Per-Replica and Fleet Dashboards

Per-replica dashboards spot outliers: one pod with abnormally climbing FDs or threads while others remain healthy. Fleet dashboards spot aggregate limits: max connections per replica times replica count, or total CPU/memory requests/limits.

During autoscaling or rolling deployments, temporary replica counts can exceed steady state. Account for surge/unavailable policies so aggregate JDBC pools never exceed database connection budgets.

Do not rely solely on fleet averages. Per-replica p95/max or top-N outliers often reveal a single leaking instance or noisy neighbor.

## 16. Designing Alerts: Symptom First, Cause Second

Alerts should prioritize impact:
1. User-facing SLOs or rising errors/timeouts.
2. Resource saturation correlated with impact.
3. Resource trends approaching hard limits.
4. Diagnostic signals helping responders isolate scope.

A good alert includes:
- Condition and threshold.
- Duration/window.
- Minimum traffic or sample count.
- Severity.
- Scope/labels.
- Dashboard link.
- Runbook link.
- First safe action.
- Resolution criteria.

Do not page on every momentary threshold crossing. Use warnings for early investigation and critical alerts when user impact or imminent resource exhaustion exists.

## 17. Example Initial Alert Thresholds

The following thresholds are only starting points; calibrate against SLOs, workloads, limits, and baselines:

| Alert | Example Condition | Suggested Severity |
|---|---|---|
| CPU throttling | Throttled periods rise significantly for 5–10m and p95 degrades | Warning/Critical by impact |
| Memory pressure | Cgroup memory >85% of limit or climbing fast; critical near hard limit/OOM events | Warning/Critical |
| Heap retention | Post-GC heap baseline climbs across multiple cycles with low free headroom | Warning |
| Thread/PID pressure | Thread/PID usage >80% of limit or native-thread creation failures | Warning/Critical |
| FD pressure | Open FDs >80% of limit or rising continuously, with open/accept errors | Warning/Critical |
| Socket leak | Persistent `CLOSE_WAIT` growth or socket count fails to drop after traffic | Warning |
| Pool saturation | Active/max >90% alongside rising pending/acquire wait for 5m | Warning/Critical |
| Executor backlog | High queue utilization and oldest age exceeding deadline | Warning/Critical |
| OOM/restart | `OOMKilled` or new OOM event | Critical |
| Connection timeout | Timeout rate exceeds SLO with rising pending borrowers | Critical |

An 80% threshold is not a universal standard. For bursty workloads, alert based on time-to-exhaustion and growth rate. If a service has tight headroom, thresholds may need to be lower.

## 18. Alert Expressions and Anti-Noise

Illustrative PromQL examples; exact metric names vary by exporter:

    process_open_fds / process_max_fds > 0.8

    rate(executor_rejected_total[5m]) > 0

    histogram_quantile(
      0.95,
      sum by (le, pool) (
        rate(pool_acquire_wait_seconds_bucket[5m])
      )
    ) > 0.5

Production expressions should combine duration, minimum traffic, and symptoms. For example, rejections may reflect intentional admission control; fire critical pages only when required tasks are affected or SLOs fail.

Use `for`/pending durations to avoid flapping alerts. Group alerts sensibly by service/pool/replica so one incident does not generate hundreds of identical pages. Ensure absent metrics are distinguished from zero values.

## 19. Runbook: Minimum Structure

Every runbook should contain:
- Alert name and trigger condition.
- Typical user impact.
- Scope to inspect.
- Related dashboards/panels.
- Commands or tools to gather evidence.
- How to distinguish closely related causes.
- Safe mitigations and conditions for applying them.
- Actions forbidden prior to verification.
- Recovery criteria.
- Evidence to preserve for post-incident review.
- Organizational owner/escalation path.

Runbooks must reference real metric names, services, and commands in your environment. The examples below are templates to be replaced with actual dashboard/alert names before production use.

## 20. General Runbook for Resource Alerts

1. Confirm the alert is firing and check when it began.
2. Check request rate, p95/p99, errors, and timeouts to assess impact.
3. Determine scope: single replica, node, dependency, or entire fleet.
4. Correlate with deploys, config changes, autoscaling, and traffic spikes.
5. Capture dashboards/metrics and collect relevant traces/logs before restarting.
6. Find the first saturated resource on the critical path.
7. Inspect dependent resources: CPU, memory, threads, FDs, sockets, queues, and pools.
8. Pick the mitigation with the smallest blast radius.
9. Monitor throughput, latency, and resource trends after mitigation.
10. Resolve only once SLOs and resource metrics stabilize over a verification window.

If the incident causes major impact, trigger incident response and escalation per organizational policy. Technical runbooks do not replace incident coordination decisions.

## 21. CPU Saturation Runbook

**Symptoms**
- CPU usage near quota for a sustained period.
- Increasing throttling.
- Increasing p95/p99 latency or queue wait.
- Completed throughput fails to scale with offered load.

**Investigation**
1. Compare CPU usage against quota/cpuset, not host totals.
2. Compare throttling against latency and throughput.
3. Inspect runnable threads, executor active workers, and queue age.
4. Check GC/JIT CPU and context switches.
5. Capture JFR/CPU profiles on a representative replica.
6. Identify hot methods, busy loops, lock contention, or oversubscription.

**Mitigation**
- Shed/defer best-effort work.
- Bound CPU-bound concurrency and queues.
- Reduce batch/compute intensity or toggle off rollbackable features.
- Scale out only if nodes and downstreams have headroom.
- Increase CPU quota only with approved capacity and budget.

**Verification**
- Throttling and runnable backlogs drop.
- p95/p99 returns within SLO.
- Completed throughput stabilizes.
- Bottleneck has not shifted to DB pools or memory.

## 22. Memory Pressure Runbook

**Symptoms**
- Cgroup memory approaching limit.
- OOM events/`OOMKilled`.
- Post-GC heap rising, or RSS climbing while heap stays flat.
- Direct buffers, metaspace, threads, or file caches growing.

**Investigation**
1. Compare `memory.current` to `memory.max` and inspect `memory.events`.
2. Check heap used/committed/max and GC trends.
3. Cross-check RSS/PSS, direct buffers, NMT, and thread counts.
4. Inspect queue retained bytes, cache sizes, and payloads.
5. Determine whether growth tracks traffic, elapsed time, or a deploy.
6. Capture heap dumps/NMT details only within disk, time, and overhead budgets.

**Mitigation**
- Reduce admission/queues and payload sizes.
- Disable or cap controllable caches/buffers.
- Reduce concurrency if each task holds large objects/buffers.
- Roll back changes introducing retention if supported by evidence.
- Perform a controlled single-replica restart only when needed to recover and after capturing evidence.

**Verification**
- Memory trend stops climbing and retains headroom.
- No new OOM events occur.
- Queues/caches/pools do not re-accumulate.
- New and old replicas show similar profiles under identical load.

## 23. Thread and Executor Exhaustion Runbook

**Symptoms**
- Thread counts or cgroup PID usage near limits.
- `unable to create native thread`.
- Active workers at max; queue depth/oldest age rising.
- Many threads `BLOCKED`/`WAITING` on the same dependency.

**Investigation**
1. Compare JVM thread count against `pids.current`/`pids.max`.
2. Inspect executor pool size, active workers, queue, and rejections.
3. Capture multiple thread dumps a few seconds apart.
4. Group stacks by connection acquisition, socket reads, locks, `Future` waits, and CPU loops.
5. Check for thread leaks, executor lifecycles, and `-Xss`.
6. Check whether workers are held waiting on DB/HTTP pools.

**Mitigation**
- Pause non-essential producers/background jobs.
- Bound admission and queues.
- Reduce concurrency toward saturated dependencies.
- Cancel expired tasks per cancellation contracts.
- Never increase thread counts when workers are waiting on the same full pool.

**Verification**
- Thread/PID usage retains headroom.
- Queue age and rejections return to acceptable levels.
- Worker progress/completion rate rises.
- Continuous upward thread-count trend stops.

## 24. File Descriptor and Socket Exhaustion Runbook

**Symptoms**
- `Too many open files`.
- Open FDs approaching limit.
- `CLOSE_WAIT` sockets or connection churn rising.
- Accept/connect/read/write errors.

**Investigation**
1. Compare open FDs against `RLIMIT_NOFILE` and runtime limits.
2. Classify FDs into files, sockets, pipes, and other types.
3. Inspect socket states and connection open/close rates.
4. Check whether FDs grow on one replica or fleet-wide.
5. Correlate with deploys, traffic, client retries, and downstream resets.
6. Audit close paths for streams, response bodies, channels, watchers, and temp files.

**Mitigation**
- Reduce connection churn and retry storms.
- Throttle new requests/sockets at the admission boundary.
- Close leaked resources through their proper owner if safely identifiable.
- Raise FD limits only if kernel/container budgets and memory suffice.
- Never arbitrarily delete files or kill sockets without knowing their owners.

**Verification**
- FD counts drop or plateau below thresholds.
- `CLOSE_WAIT` stops rising.
- Connect/accept errors return to baseline.
- File/socket lifecycles verified via tests or metrics.

## 25. Pool Saturation Runbook

**Symptoms**
- JDBC/HTTP pool active near max.
- Pending borrowers or acquisition waits rising.
- Connection timeouts and executor queues rising.
- Abnormal downstream latency or hold durations.

**Investigation**
1. Identify the specific pool/dependency.
2. Compare active, idle, pending, max, and acquire wait.
3. Compare connection hold duration against query/request duration.
4. Inspect borrower thread dumps.
5. Check downstream CPU, locks, query latency, and `max_connections`.
6. Compute aggregate pool max across all replicas plus rolling-deployment surge.
7. Identify leaks, overly broad transactions, retry storms, or capacity mismatches.

**Mitigation**
- Lower concurrency and admission at the producer.
- Pause deferrable batch/background jobs.
- Reduce retries; enforce backoff/jitter and deadlines.
- Raise pool size only if the downstream has capacity and fleet budgets allow.
- Never close a shared pool while borrowers still use connections.

**Verification**
- Pending/acquire waits drop.
- Hold durations and downstream latencies stabilize.
- Connections are returned and reused.
- Fleet total connections remain within budget.

## 26. Cascading Failures and Bottleneck Ordering

An incident often cascades across multiple resources:
1. Slow DB lengthens connection hold durations.
2. JDBC pool exhausts slots; pending borrowers climb.
3. Executor workers stay occupied waiting on connections.
4. Executor queues grow; request latency and timeouts rise.
5. Caller retries add further offered load.
6. Request contexts/queues retain heap; GC CPU climbs.
7. Thread and memory pressure further degrade the service.

Find the first boundary to slow down on the critical path rather than treating the last metric to move. If pool pending is the first symptom, adding executor workers only stalls more workers. If CPU throttling is the initial cause, enlarging the connection pool will not help.

## 27. Verifying Recovery and Closing Incidents

After mitigation:
- Compare SLOs before/during/after the incident.
- Confirm queue depth and oldest age drain.
- Confirm pool active/pending and hold times return to baseline.
- Confirm CPU throttling, GC pauses, and memory trends stabilize.
- Confirm threads, FDs, and sockets stop growing.
- Check whether retry backlogs or scheduled jobs trigger a secondary burst.
- Monitor across at least one representative traffic window.
- Record mitigations, trade-offs, and remaining resources short on headroom.

Do not resolve solely because an alert turned green on one scrape. Confirm metrics stabilize and request SLOs recover.

## 28. Testing Dashboards and Runbooks

Before production use, test:
- Generate controlled CPU load and verify CPU/throttling alerts.
- Generate heap/allocation pressure in a test environment and verify memory panels.
- Hold threads/workers to verify thread/queue metrics.
- Open/close files/sockets in bursts and verify FD/socket trends.
- Fill pools in a controlled manner to verify pending/acquire-wait alerts.
- Restart a replica to check counter resets and missing metrics.
- Simulate exporter/scrape failures to distinguish zero values from absent metrics.
- Trigger test alerts and verify dashboard/runbook links work.
- Conduct runbook triage drills with on-call engineers who did not build them.
- Verify actions do not create a larger blast radius than the incident.

Use a test environment or bounded fault injection. Never induce exhaustion in production solely to test alerts without authorization, scheduling, and abort procedures.

## 29. Common Mistakes

1. Dashboarding only CPU and heap while omitting native memory.
2. Displaying usage without limits/capacities.
3. Mixing process RSS with cgroup memory.
4. Using averages instead of p95/p99.
5. Alerting on high CPU without checking throttling or SLOs.
6. Alerting on high pool active without inspecting pending/acquire waits.
7. Treating `WAITING` threads as always faulty.
8. Counting total FDs without distinguishing sockets/files.
9. Failing to distinguish `TIME_WAIT` from `CLOSE_WAIT`.
10. Using task/request IDs as metric labels.
11. Merging all executors or pools into a single time series.
12. Omitting deploy/restart/autoscaling annotations.
13. Alerting on a single sample without duration/minimum volume.
14. Failing to distinguish zero metrics from scrape failures.
15. Raising thread/pool sizes without checking downstream budgets.
16. Restarting before capturing thread dumps/traces/metrics.
17. Resolving alerts on the very first normal sample.
18. Runbooks listing commands without recovery criteria.

## 30. Pre-Publication Checklist for Dashboards and Runbooks

- Dashboards show request rate, errors, p95/p99, and SLO impact.
- CPU usage is compared against quotas and throttling.
- Heap, GC, direct/native memory, RSS, and cgroup usage are separated.
- Thread counts are compared against PID limits and executor capacities.
- Queue depth, oldest age, active workers, and rejections are present.
- FD counts show limits and growth trends.
- Socket states, connect/close rates, and network errors are present.
- JDBC/HTTP pools show active, idle, pending, max, and acquire wait.
- Every panel states units, scope, and metric semantics.
- Per-replica and fleet views exist.
- Label cardinality is controlled.
- Alerts combine symptoms, duration, impact, and headroom.
- Every critical alert links to a runbook.
- Runbooks include investigation, mitigation, escalation, and recovery criteria.
- Tested alerts, dashboard links, exporter failures, and counter resets.
- An owner is assigned to update dashboards/runbooks after service changes.

## 31. Quick Diagnostic Commands

The commands below are examples for Linux and HotSpot; cgroup paths, attach permissions, and command names may differ by runtime/JDK. Run inside the right container/namespace and record timestamps, replicas, and PIDs:

    jcmd <pid> Thread.print
    jcmd <pid> VM.native_memory summary scale=MB
    jcmd <pid> GC.heap_info
    jcmd <pid> Compiler.codecache
    cat /proc/<pid>/limits
    ls -l /proc/<pid>/fd
    ss -tanp
    lsof -p <pid>
    cat /sys/fs/cgroup/cpu.max
    cat /sys/fs/cgroup/cpu.stat
    cat /sys/fs/cgroup/memory.current
    cat /sys/fs/cgroup/memory.max
    cat /sys/fs/cgroup/memory.events
    cat /sys/fs/cgroup/pids.current
    cat /sys/fs/cgroup/pids.max

Not every container mounts cgroup v2 at those exact paths. Verify mounts and cgroup versions before running; never treat missing files as zero metrics. Some commands like thread dumps, heap info, or NMT incur overhead and require attach permissions; collect only what is needed to answer investigation questions.

## 32. Stop Conditions and Rollback

Runbooks must specify when to halt an action:
- Stop fault injection/load generation if error rate, latency, memory, FDs, or downstream impact hit agreed abort thresholds.
- Stop capturing heap dumps or profiles if disk, memory, CPU overhead, or response times exceed budgets.
- Do not scale out if downstream dependencies are already at connection/CPU capacity.
- Do not raise max heap when cgroup memory lacks native headroom.
- Do not increase threads or pool sizes when workers/connections wait on the same saturated resource.
- Do not restart all replicas simultaneously; roll one at a time per recovery policy.
- Roll back mitigations if SLOs, rejections, queue age, or resource pressure worsen after a change.
- If a resource owner cannot be identified, stop close/kill actions that could impact shared resources and escalate.

After every mitigation, record before/after values, application time, affected replicas, and rollback reasons if any. The goal is recovering the service without creating another failure domain.

Good dashboards reveal which resources are saturating and how requests are impacted. Good runbooks help responders trace the first bottlenecked boundary, gather evidence, and apply bounded mitigations. Monitor CPU, heap/native memory, threads, FDs/sockets, and pools alongside queues/latency; plot usage beside limits; distinguish process, container, and fleet; and finally verify recovery through SLOs and resource trends rather than simply waiting for alerts to clear.
