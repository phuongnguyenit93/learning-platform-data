# Building a Timeline and Identifying the First Saturated Resource

## 1. Objective of Building a Timeline

When a service becomes slow, times out, or stops accepting new work, multiple metrics often degrade at the same time. CPU may rise, queues grow longer, connection pools fill up, GC runs frequently, and clients retry. Looking only at a dashboard at the peak of an incident makes it very easy to mistakenly conclude that the highest metric is the initial cause.

Resource exhaustion investigation needs to answer three questions in order:

1. **What changed before the incident started?** For example, traffic increased, a downstream service slowed down, a deployment occurred, pool configuration changed, or a background job started.
2. **Which resource or capacity budget saturated first?** For example, CPU quota, worker slots, heap/native memory, file descriptors, sockets, database connections, or queue capacity.
3. **Through which components did subsequent symptoms propagate?** For example, pool waiters increased, request latency rose, timeouts appeared, retries generated extra load, and containers hit OOM.

A timeline places events onto a single time axis to distinguish the trigger, the first saturation point, and cascading consequences. This is an evidence-based investigation approach rather than picking a prominent metric and guessing.

## 2. Distinguishing Trigger, Bottleneck, and Symptom

These three concepts are related but not identical.

| Concept | Meaning | Example |
|---|---|---|
| Trigger | The event that causes the system to begin deviating from normal state | Database latency increases after a query plan change |
| First saturated resource | The first capacity budget that hits its limit or starts building a noticeable queue | Connection pool reaches maximum and pending acquisitions increase |
| Symptom | Observable manifestations at other layers | API p99 increases, timeouts, retries, CPU rises |

A slow database can be the trigger. The application's connection pool can be the first resource to saturate. Request timeouts and queue growth can be symptoms that appear afterward.

There are also cases where the trigger and saturation point lie within the same component. For example, a traffic surge pushes CPU quota to its limit; throttling appears before request latency increases.

Do not assume that the metric with the highest percentage value is the first bottleneck. 95% CPU may be a consequence of a retry storm; a full queue may be caused by a downstream service that slowed down earlier. You must establish chronological order and causal mechanisms.

## 3. Building a Reliable Timeline

### 3.1. Standardizing Timestamps

Create a shared timeline in UTC or one unified timezone. Each entry should record:

- Event timestamp.
- Data source.
- Relevant instance, pod, container, or process.
- Metric/event and value.
- Timestamp precision.
- Notes on clock skew or collection delay.

Logs from multiple machines can have clock drift. Check NTP/chrony or node clock synchronization. If clocks are off by 2 seconds, comparing a 100 ms pause against a request timeout can reverse their order.

Inside a process, a monotonic clock such as System.nanoTime() is suitable for measuring elapsed duration. It is not a wall-clock timestamp and cannot be compared directly with log timestamps. When correlation is needed, record both wall-clock time and duration/monotonic measurements.

### 3.2. Distinguishing Event Time and Observation Time

Event time is when the event occurs in the application or kernel. Observation time is when the metrics/log pipeline receives and displays the data.

Metrics scraped every 15 seconds may only show that CPU rose during an interval, without pinpointing the exact first second. Log events have more precise timestamps but may be buffered or shipped with delay. Alert firing time usually arrives after the condition has persisted long enough.

Explicitly record the source of each marker. Do not treat the time an alert is sent to chat/on-call as the start time of the incident.

### 3.3. Choosing Window Resolution

Use a window suited to the speed of the incident:

- 1–5 seconds for short spikes if the system has sufficiently dense sampling.
- 10–30 seconds to observe changes in request rate, pool waiters, and queues.
- 1–5 minutes to evaluate trends in CPU, allocation, GC, and backlog.
- 15–60 minutes to compare baselines, batch schedules, and configuration changes.

A long scrape interval can miss bursts lasting a few seconds. Conversely, overly dense sampling increases metrics cost and adds noise. Keep raw events/logs for detailed investigation when needed.

### 3.4. Marking System Changes

Include the following events in the timeline even when you do not yet know whether they are related:

- Deployments, rollbacks, restarts, or JVM restarts.
- Replica changes, autoscaling, or node replacements.
- Changes to CPU/memory limits, JVM flags, or pool sizes.
- Feature flag changes, traffic routing changes, or rate limits.
- Batch, cron, backup, compaction, or migration start/end times.
- Downstream incidents, network changes, or database failovers.
- Changes to retry, timeout, or circuit breaker configurations.

A change near the incident start time is a clue, not proof of root cause.

## 4. Collecting a Baseline Before Investigating the Incident

You need to know the normal state to recognize anomalies. For the same workload type, store baselines for:

- Request rate, concurrency, p50/p95/p99 latency, and error rate.
- CPU usage, CPU quota, throttling, and run queue.
- Heap used, after-GC occupancy, allocation rate, and GC pauses.
- RSS, cgroup memory, direct memory, and native memory if available.
- Platform thread count, virtual thread count if the application uses them, and pids usage.
- File descriptor count and process open-file limit.
- Socket count, connection states, and listen backlog.
- Active/idle/pending database or HTTP connections.
- Executor active workers, queue depth, queue age, and rejections.
- Disk throughput/latency, I/O pressure, and network throughput/retransmits.

Baselines should be grouped by hour, day, request type, and corresponding load. A batch job running at midnight can produce a completely different GC/IO pattern than interactive daytime traffic.

Do not use a single average value as the baseline for all instances. Pods with skewed traffic, different cache states, or different underlying nodes can have different utilization levels.

## 5. Reading Metric Types Correctly and Computing Deltas

### 5.1. Gauge, Counter, and Histogram

| Type | Example | How to Read |
|---|---|---|
| Gauge | Heap used, active connections, queue depth | Value at scrape time |
| Counter | CPU seconds, GC count, bytes read, timeout total | Compute delta/rate between samples |
| Histogram | Request latency, GC pause duration | Read distribution and quantiles over a window |
| State/event | OOMKilled, restart, circuit open | Correlate timestamps and lifecycle |

Do not compute rate directly on a gauge. Do not use cumulative counter values as instantaneous speed.

For a counter, take two samples C1 and C2 over interval Δt:

\[
rate = \frac{C_2 - C_1}{\Delta t}
\]

If a counter resets due to a process restart, do not treat a negative delta as a negative rate. Start a new baseline and use process/container identity to distinguish incarnations.

### 5.2. Using Percentiles Instead of Averages Alone

Averages can hide a few very slow instances or requests. Read p95/p99 latency, max pause, and oldest queue age alongside the average.

When aggregating histograms across multiple instances, sum bucket/count/sum properly before computing quantiles. Do not average individual p99 values to produce a system-wide p99.

### 5.3. Do Not Aggregate Away Differences Between Instances

One pod may be saturated while other pods remain idle. Aggregated dashboards can make average utilization look normal.

Always support drill-down by:

- Pod/container/process.
- Node/availability zone.
- Endpoint or operation class.
- Tenant/workload class.
- Dependency or pool name.

Keep metric labels bounded in cardinality. Request IDs and job IDs belong in logs/traces, not as metric labels.

### 5.4. PromQL Examples

Metric names depend on the exporter and version. The following expressions illustrate analysis patterns and must be replaced with your system's actual metrics.

    rate(process_cpu_seconds_total[5m])

    rate(container_cpu_usage_seconds_total[5m])

    increase(container_cpu_cfs_throttled_periods_total[5m])
      /
    clamp_min(increase(container_cpu_cfs_periods_total[5m]), 1)

    histogram_quantile(
      0.99,
      sum by (le, service) (
        rate(http_server_request_duration_seconds_bucket[5m])
      )
    )

    max by (pod) (jvm_threads_live_threads)

Read expressions together with their labels and scope. Some runtimes use cgroup v2 metric names or different exporters; if a metric does not exist, check the pipeline before concluding the value is zero.

## 6. Building a Timeline from Start to End of the Incident

### 6.1. Choosing Start and End Markers

Start markers can include:

- First deviation: the first metric to deviate from baseline.
- First user impact: the first request violating SLO or error rate rising.
- First saturation: the first resource budget reaching its limit or creating waiters/backlog.

Record all three markers separately. They often do not coincide.

The end marker is not necessarily when the alert resolves. Record when resource usage returns to baseline, queues drain completely, error rate stabilizes, and retries/backlogs stop growing.

### 6.2. Timeline Table

Each timeline row should be concise and backed by evidence:

| UTC Time | Component | Observation | Tentative Interpretation |
|---|---|---|---|
| 10:02:00 | Ingress | Request rate increases 40% | Inbound load increased |
| 10:02:15 | Database | Query p99 increases | Dependency begins slowing down |
| 10:02:25 | DB pool | Active reaches max, pending increases | Pool begins saturating |
| 10:02:40 | API | Request p99 increases | Callers must wait for connections |
| 10:03:05 | API | Timeouts increase | Deadlines are consumed while waiting |
| 10:03:20 | Client | Retries increase | Risk of load amplification |
| 10:04:00 | CPU | CPU increases | Possibly a consequence of retries/serialization |
| 10:07:00 | Mitigation | Background concurrency reduced | Dependency load drops |
| 10:10:00 | DB pool | Pending returns to 0 | Pool recovers |
| 10:12:00 | API | p99 returns to baseline | User impact ends |

This is an illustrative example. A real timeline must use the timestamps and data of the incident under investigation. Do not fill in entries without evidence.

### 6.3. Marking Confidence Levels

You can label each row with its certainty:

- **Observed**: directly seen in metrics, logs, or events.
- **Correlated**: changed at the same time, but causal relationship is not yet proven.
- **Inferred**: deduced based on mechanism and chronological order.
- **Confirmed**: verified by experiment, trace, or controlled change.

Do not promote a hypothesis to confirmed simply because it sounds plausible.

## 7. Identifying the First Saturated Resource

A resource is generally considered saturated when both a limit/capacity and signs of demand exceeding service capacity are present. For example, pool active reaching max alongside increasing pending waiters is more meaningful than merely seeing high active connections.

| Resource | Signs of Saturation | Data to Cross-Check |
|---|---|---|
| CPU | Usage hits quota, throttling rises, runnable work waits | cpu.stat, cpu.max, cpuset, run queue |
| Heap/GC | High/rising after-GC live set, rising pauses or allocation stalls | GC logs/JFR, heap pools, allocation |
| Native/container memory | memory.current near limit, pressure or OOM events | cgroup memory, RSS, direct/native memory |
| Threads/PIDs | Thread count near limit, thread creation failures | JVM thread metrics, pids.current/max, RLIMIT |
| File descriptors | FD count near soft/hard limit, open/socket errors | /proc/PID/fd, /proc/PID/limits |
| Sockets/network | Rising sockets/backlog/ephemeral ports or retransmits | ss, TCP metrics, conntrack, and network stats |
| Connection pool | Active = max, pending/wait time increases | Pool metrics, acquisition latency, DB latency |
| Executor/queue | Active workers hit cap, queue age/depth/rejections rise | Executor metrics, task duration, queue bytes |
| Disk/I/O | Rising I/O latency/pressure, long device queue | io.stat, PSI, device metrics |
| Downstream capacity | Dependency latency/errors rise before caller wait | Traces, dependency metrics, connection lifecycle |

### 7.1. Rules for Determining the First Saturation Marker

For each resource budget, look for three types of evidence in the same time window:

1. **Capacity**: configured limit or effective maximum, such as CPU quota, memory.max, pids.max, pool maximum, or queue capacity.
2. **Demand**: usage approaching or hitting the limit, such as active connections equaling maximum or CPU usage plateauing at quota.
3. **Pressure**: unserved immediate demand, shown by waiters, queue age, throttling, rejections, allocation stalls, OOM events, or resource creation errors.

A reliable saturation marker is the first interval where capacity and demand meet alongside rising pressure. If utilization is simply high without waiters, throttling, backlog, or rising latency, record it as near-saturation rather than claiming full saturation.

Do not use a single percentage threshold across all resources. For pools, active = max and pending > 0 is direct evidence. For CPU quota, usage plateauing along with rising throttled time is strong evidence. For memory, current near the hard limit accompanied by pressure/OOM events is more reliable than a high heap gauge alone. If scrape intervals are long, record the marker as a range (for example, 10:02:15–10:02:30) rather than asserting an exact second.

A resource can be a logical budget inside the application, not just machine CPU/RAM. Worker slots, queue capacity, semaphore permits, and connection pools are all resource budgets that can saturate.

## 8. Investigating CPU Saturation

### 8.1. CPU Usage and CPU Throttling

High CPU usage does not automatically prove CPU is the bottleneck. Compare actual CPU time against quota/cpuset, throttling, runnable threads, and latency.

In a container with a CPU quota, usage may plateau near the allocated core count. Rising CPU throttling shows the cgroup is being limited on CPU time within periods. Inspect both leaf and ancestor cgroups.

### 8.2. Run Queue and Thread States

If many threads are runnable but not getting scheduled, CPU contention can make requests wait. Thread dumps help distinguish RUNNABLE CPU work from BLOCKED/WAITING on locks or I/O.

A thread in the RUNNABLE state does not mean it is continuously using CPU; cross-check with a CPU profile/JFR or sampling profiler.

### 8.3. Is CPU Caused by the Application or by Retries/GC?

Compare CPU profiles by stack and timestamp:

- Business computation or serialization.
- GC workers/concurrent GC.
- Retry loops or logging.
- Compression/encryption.
- Lock contention increasing spinning.
- Sidecars/other processes in the same cgroup.

If CPU rises after timeouts/retries increase, CPU may be a load-amplification consequence. Look for the first change in the timeline.

## 9. Investigating Heap, Native Memory, and Container Memory

### 9.1. Heap Pressure

Track heap used before/after GC, old-generation occupancy, allocation rate, pauses, and full collections. High heap used before GC that drops back to baseline after GC may be normal allocation churn.

Rising after-GC occupancy across multiple cycles under the same workload requires investigating retained references, caches, queues, and task lifetimes. Heap dumps or JFR can help find dominators/paths to GC roots.

### 9.2. Native and Off-Heap Pressure

Stable heap with rising RSS or cgroup memory can come from direct buffers, JNI/native libraries, thread stacks, mapped files, or page cache.

Cross-check BufferPoolMXBean, Native Memory Tracking if enabled, process RSS, cgroup memory.current, and memory.stat. Do not attribute all memory growth to the Java heap.

### 9.3. Container Limits and OOM

If memory.current approaches memory.max, headroom drops rapidly, or memory.events OOM counters rise, the container is at risk of kernel OOM kill. Identify the exact cgroup scope: container or pod; inspect ancestors and sidecars.

Exit code 137 only suggests SIGKILL and does not by itself prove a cgroup OOM. Verify container state, pod events, kernel/runtime evidence, and memory counters.

## 10. Investigating Threads, File Descriptors, and Sockets

### 10.1. Thread/PID Exhaustion

Compare JVM live thread count against pids.current/max and process limits. If thread count climbs steadily, check unbounded thread pools, blocked tasks, thread-per-request patterns, or thread leaks.

An unable to create native thread error can also stem from insufficient native memory for stacks or other OS limits. Do not draw conclusions from a single exception alone.

### 10.2. File Descriptor Exhaustion

Count process FDs and compare against soft/hard limits. Check which FD types are growing: sockets, files, pipes, eventfd, or logs. An FD leak typically shows counts rising over time and not dropping after workload subsides.

Linux command examples to capture a snapshot:

    cat /proc/<pid>/limits
    ls /proc/<pid>/fd | wc -l
    ls -l /proc/<pid>/fd

Do not repeatedly run commands that list every FD at high frequency on very large processes unless necessary; they can add overhead and produce huge output.

### 10.3. Socket Exhaustion

Inspect socket counts by state, connections per peer, listen backlog, ephemeral port usage, retransmits, and connection churn. High TIME_WAIT does not equate to a socket leak; examine connection lifecycle, port range, and connect/close patterns.

Run ss or the corresponding OS tool inside the right network namespace. Host-level socket counts can differ from the container scope.

## 11. Investigating Pool, Executor, and Queue Saturation

### 11.1. Connection Pools

Key signals:

- Active connections hitting maximum.
- Pending borrowers/waiters increasing.
- Acquisition latency increasing.
- Long connection hold times.
- Idle connections low or zero.
- Timeouts when acquiring a connection.

A full pool can result from slow queries, long transactions, connection leaks, or increased concurrency. Cross-check traces to see whether hold time is spent in queries, locks, remote calls, or application code.

### 11.2. Executors and Queues

If active workers reach maximum and queue depth/age grow, the executor has run out of immediate capacity to accept more work. Increasing rejected tasks signals that admission control is triggering.

Low queue depth does not prove the system is healthy if the queue is bounded very small and rejections are high. Monitor accepted/rejected counts, oldest task age, task duration, and in-flight count together.

### 11.3. Queue Age Is Often More Useful Than Depth Alone

A queue of 100 tasks can be normal if it drains in 20 ms; a queue of 10 tasks can cause timeouts if each task waits 5 seconds. Cross-check age, remaining deadlines, and consumer speed.

If producer rate exceeds consumer throughput for an extended period, backlog will grow. If the queue is unbounded, backlog can turn into heap exhaustion.

## 12. Distinguishing Application Bottlenecks from Downstream Bottlenecks

A slow request can be waiting across multiple layers:

- Executor queue before execution begins.
- Semaphore or rate limiter.
- Connection pool acquisition.
- DNS/connect/TLS.
- Database lock or query.
- Remote API.
- Disk/network I/O.
- GC pause or scheduler delay.

Use distributed traces to break down latency by span. Compare server-side duration with client-side duration; if the client span is long while the server span is short, the issue may lie in the network, pool acquisition, or caller.

For dependencies, measure latency, error rate, concurrency, queues/waiters, and quotas. A downstream service with low CPU but a saturated lock or connection pool can still be slow.

## 13. Example: Slow Database Saturates Pool and Causes API Timeouts

A service has a database pool with a maximum of 40 connections. Before the incident, active connections are normally 15–22, pending borrowers are near 0, and query p99 is stable.

Illustrative timeline:

| Marker | Observed Event | Meaning |
|---|---|---|
| 09:30:00 | Database query p99 increases from 40 ms to 300 ms | Trigger in dependency |
| 09:30:12 | Connection hold time increases | Each connection is held longer |
| 09:30:25 | Active pool reaches 40/40 | Pool hits capacity |
| 09:30:30 | Pending borrowers increase | Connection acquisition begins queuing |
| 09:30:45 | API p99 increases | Pool wait time enters request latency |
| 09:31:10 | API timeouts increase | Deadlines are consumed |
| 09:31:25 | Client retries increase | Load on service/database keeps rising |

In this case, the trigger is increased database latency; the first saturated application resource is the connection pool; timeouts and retries are consequences. Looking only at CPU at 09:31 might mistakenly blame CPU because retries and logging drove CPU up afterward.

Appropriate mitigation may include reducing background query concurrency, stopping unnecessary retries, applying circuit breakers, or reverting the query plan. Increasing pool maximum without checking database capacity can shift the incident from the pool onto the database.

## 14. Example: CPU Quota as the First Limit

A service runs in a container with a quota of 1.5 CPUs. When a batch job starts, CPU usage quickly plateaus near the quota, throttled periods increase, runnable thread count rises, and request p99 begins degrading. Heap after-GC, DB pool waiters, and downstream latency remain stable in the initial phase.

The timeline shows CPU quota/throttling appearing before pool waits and timeouts. When background CPU concurrency is reduced, throttling drops and API latency recovers.

The first saturated resource is CPU quota. The trigger is the CPU-bound batch job starting during high-traffic hours. Queuing/rejections may appear afterward when workers cannot keep up.

## 15. Practical Investigation Workflow

1. **Determine impact scope**: service, endpoint, tenant, pod, node, region, and start time.
2. **Select a baseline**: compare against the same hour/day and equivalent traffic level.
3. **Gather events**: deployments, scaling, configs, batches, downstream incidents, restarts, and alerts.
4. **Normalize timestamps**: UTC, clock skew, scrape intervals, and event delays.
5. **Build the timeline**: first deviation, first saturation, first user impact, mitigation, and recovery.
6. **Inventory resource budgets**: CPU, memory, threads/PIDs, FDs/sockets, pools, executors/queues, disk/network, and downstreams.
7. **Find capacity evidence**: limit/maximum, usage, waiters/backlog, rejections, throttling, or OOM events.
8. **Cross-check traces/logs**: see where requests waited and which dependency slowed first.
9. **Formulate competing hypotheses**: consider at least one plausible alternative cause.
10. **Verify safely**: change one controlled variable or run fault/load tests in an appropriate environment.
11. **Document conclusion**: trigger, first saturated resource, symptom chain, confidence, and missing evidence.
12. **Confirm recovery**: resource usage, queue age, latency, errors, and retries return to baseline.

## 16. Capturing Snapshots During an Active Incident

A useful snapshot should include timestamp, process identity, and a consistent sampling window. For example, on Linux, after identifying the PID and the right container namespace:

    date -u
    cat /proc/<pid>/limits
    cat /proc/<pid>/status
    ls /proc/<pid>/fd | wc -l
    cat /proc/self/cgroup

For the JVM, if JDK tools are available and attach is permitted:

    jcmd <pid> VM.version
    jcmd <pid> GC.heap_info
    jcmd <pid> Thread.print
    jcmd <pid> VM.native_memory summary

VM.native_memory summary is only useful if Native Memory Tracking was enabled when the JVM started. Thread dumps and jcmd can add overhead; take only the necessary snapshots, save timestamps, and avoid frequent polling. Do not run a heavy heap dump or class histogram as a first step without considering disk, pauses, and memory headroom.

Read cgroup CPU/memory/pids files matching v1/v2 and inspect ancestors. Capture pool/executor metrics at the same time so they can be correlated with the process snapshot.

## 17. Mistakes When Building a Timeline

| Mistake | Consequence | How to Handle |
|---|---|---|
| Using alert firing time as start time | Misses first deviation | Look back at metrics/events before the alert |
| Using unsynchronized machine timestamps | Incorrect event ordering | Standardize to UTC and check clock skew |
| Looking only at fleet-wide averages | Hides a single saturated pod | Drill down by instance/pod |
| Treating metric scrape time as event time | Resolution is misunderstood | Record observation interval and event time |
| Treating a cumulative counter as a rate | Misreads rate of increase | Compute delta/rate and handle resets |
| Checking only CPU/heap | Misses pool, FD, queue, or PID limits | Use a complete resource inventory |
| Treating high usage as saturation | Headroom may remain with no waiters | Look for capacity, queue/wait, and latency |
| Treating the last symptom as root cause | Confuses consequence with trigger | Find the first signal and propagation mechanism |
| Treating correlation as causation | Chooses wrong mitigation | Verify via traces/tests/controlled changes |
| Saving only dashboard screenshots | Loses raw values and labels | Export data, queries, and timestamps |
| Ignoring restarts/counter resets | Creates negative rates or broken timelines | Tag process/container incarnations |
| Not recording mitigation timestamps | Unclear what recovered the system | Mark every change and application time |

## 18. Incident Conclusion Checklist

- [ ] First deviation, first saturation, and first user impact identified separately.
- [ ] Timeline has UTC timestamps, sources, and specific instances/pods.
- [ ] Clock skew and sampling delays documented.
- [ ] Baseline established for equivalent load.
- [ ] Counters converted to deltas with resets handled.
- [ ] Percentiles/histograms read properly.
- [ ] Individual instances inspected, not only fleet-wide metrics.
- [ ] CPU quota/throttling and run queue checked.
- [ ] Heap, GC, native memory, and cgroup limits checked.
- [ ] Threads/PIDs, FDs, sockets, and network checked.
- [ ] Connection pools, executors, queues, and waiter age checked.
- [ ] Downstream latency and traces checked.
- [ ] Trigger distinguished from the first saturated resource.
- [ ] Symptom chain supported by timestamps/traces/metrics.
- [ ] Alternative hypothesis recorded with confirming or refuting evidence.
- [ ] Mitigation and recovery marked on the timeline.
- [ ] After recovery, queues/backlogs and retries returned to baseline.

## 19. Conclusion

Building a timeline is the central step in investigating resource exhaustion incidents. It separates the trigger, the first saturated resource budget, and symptoms propagating through the system. A solid conclusion relies on trustworthy timestamps, an appropriate baseline, proper metric types, and evidence across the application, JVM, OS/container, and dependencies.

When investigating:

1. Standardize time and mark system changes.
2. Record first deviation, first saturation, and first user impact separately.
3. Pair limits with waiters/backlogs/rejections/throttling to prove saturation.
4. Cross-check individual instances and dependencies using traces, logs, and metrics.
5. Distinguish the trigger from the first resource to exhaust capacity.
6. Verify hypotheses through controlled changes or safe testing.
7. Record mitigation and recovery to confirm the incident mechanism.

The ultimate goal is to pinpoint which resource saturated first, what evidence confirms it, and what chain of events turned it into user impact. Once the timeline is clear, the team can apply load shedding or increase capacity at the right point instead of merely chasing the highest metric.
