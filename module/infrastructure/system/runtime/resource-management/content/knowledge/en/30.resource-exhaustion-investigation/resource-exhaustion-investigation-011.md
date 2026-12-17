# Proving Root Cause and Writing an Incident Runbook

A resource exhaustion investigation ends only when operations can explain why a limit was hit, which component generated that pressure, how the load path turned pressure into user-facing errors, and what evidence demonstrates that the mitigation eliminated the incident mechanism. A graph showing rising CPU, a full heap, or an exhausted connection pool only describes symptoms. A good runbook turns investigation into repeatable steps with clear stop criteria and verifiable evidence for others.

This lesson applies to CPU, heap, native/off-heap memory, threads, file descriptors, sockets, connection pools, queues, and buffers in JVM applications running on servers or containers. The goal is causal reasoning from empirical data, selecting safe verification checks, recovering the service under control, and preserving records adequate for future incidents.

## 1. Distinguishing Symptom, Mechanism, and Root Cause

During an incident, the following terms are often conflated:

| Concept | Question to Answer | Example |
|---|---|---|
| Symptom | What are users or the system observing? | Rising request timeouts, high p99 latency |
| Exhausted resource | Which limit was reached? | 80/80 connections borrowed, wait queue rising |
| Direct mechanism | Why did hitting that limit cause failures? | New requests could not acquire a connection within timeout |
| Root cause | What actionable condition produced the direct mechanism? | Queries blocked on long locks, raising hold time past pool capacity |
| Contributing factor | What worsened or prolonged the incident? | Synchronous retries multiplied concurrent connection contention |
| Detection gap | Why didn't alerts or procedures catch it earlier? | Alerts tracked active connections only, not borrow wait time |

A root cause must describe a concrete condition the team can eliminate, control, or detect early. Saying "the system lacked resources" merely restates the symptom. Saying "the pool ran out of connections" describes the immediate bottleneck. Saying "connection hold time climbed due to lock-waiting queries while retries amplified concurrency" explains the mechanism and points to verifiable actions.

There does not have to be a single defect. An incident can result from multiple combined conditions: pool capacity smaller than actual demand, slow downstream dependencies, unbounded retries, and misaligned timeouts across layers. Separate primary causes from contributing factors so an entire incident is not blamed on a single configuration knob.

## 2. Evidentiary Standards for Conclusions

A credible conclusion generally connects five links:

1. **Impact defined:** errors, latency, or throughput degradation occurred over a specific window and scope.
2. **Resource boundary identified:** which resource hit its limit, and whether that limit sits in the JVM, process, container, node, or external service.
3. **Pressure source identified:** data ties the resource to the relevant process, pool, executor, endpoint, task class, or call path.
4. **Mechanism explained:** inbound load, resource hold times, queues, and outbound failures link into a chronologically sound chain.
5. **Hypothesis verified:** a controlled change, reproduction, or independent cross-check produces the outcome predicted by the hypothesis; key competing hypotheses have been examined.

Not every incident permits full reproduction in production. When direct causal testing cannot be run, state confidence levels, data limitations, and missing evidence clearly. Never turn correlation into certainty.

### 2.1. Combining Multiple Data Sources

Prefer combining at least two or three independent forms of evidence:

- **Metrics:** trends, utilization, limits, growth rates, and saturation timing.
- **Logs:** specific errors, timeouts, task rejections, retries, config changes, or runtime messages.
- **Traces:** connecting requests with downstream spans, pool wait times, queries, and retries.
- **Runtime/OS snapshots:** thread dumps, heap summaries, native memory summaries, FD counts, sockets, cgroup counters.
- **Change history:** releases, configs, feature flags, traffic shifts, database maintenance, autoscaling, or quota updates.

A single data source can mislead. For instance, rising RSS does not by itself prove a heap leak; rising thread count does not prove a thread leak; high CPU does not prove an infinite application loop. Look for independent sources to verify the mechanism.

### 2.2. Checking Evidence Integrity

Before comparing data, verify:

- Metric, log, trace, and collector clocks share a timezone or can be normalized.
- Timestamps mark when events occurred vs. when data was written/ingested.
- Metric labels retain the same semantics across exporter versions and replicas.
- Units are not mixed: bytes vs. MiB, seconds vs. milliseconds, absolute counts vs. rates.
- Whether data has gaps, sampling, counter resets, or cardinality shifts.
- Snapshots came from the exact failing PID, container, pod, and namespace.

Monotonically increasing counters typically require computing rates via time deltas. Gauges such as thread count or active connections must be read at corresponding timestamps. When a process restarts, counters can reset; never join two counter segments across a restart as one continuous series.

## 3. Defining Scope and Building a Timeline

Before picking tools, bound the incident:

- Affected services, versions, clusters, regions, nodes, pods/containers, and PIDs.
- Failing endpoints or task classes; error rates and latencies per group.
- Blast radius across replicas: one instance, one node, one zone, or fleet-wide.
- Start time, peak time, recovery start time, and stabilization time.
- Nearby changes: releases, configs, traffic spikes, slow downstreams, quota shifts, or operational actions.

Build one unified timeline using UTC or explicit timezones. Each event should note its source and timestamp precision.

| Timestamp | Event | Evidence | Initial Interpretation |
|---|---|---|---|
| T0 | p99 latency starts rising | SLO dashboard | Impact begins |
| T1 | Resource approaches limit | Pool/cgroup/JVM metrics | Bottleneck may be forming |
| T2 | Timeouts or rejections rise | Logs and traces | Mechanism begins failing requests |
| T3 | Load shedding applied | Change log | Intervention point |
| T4 | Queues and errors drop | Post-intervention metrics | Check effectiveness |

Do not just write "incident started at 10:00". Record what started then, which source proves it, and whether it preceded or followed resource saturation. Chronological ordering eliminates impossible hypotheses.

Compare affected replicas with healthy replicas during the same period. If only one pod struggles, inspect its node, cgroup, config, or skewed traffic distribution. If all pods struggle together, inspect shared load, downstreams, or shared-layer limits. This comparison does not prove cause alone, but narrows the search space.

## 4. Identifying Exact Resource Boundaries

A JVM application operates under overlapping limits. Always verify actual limits before concluding.

| Resource | Boundaries to Inspect | Valuable Signals |
|---|---|---|
| CPU | Host CPU, container quota/cpuset, allocated cores | CPU usage, throttling, run queue, processing time |
| Heap | Xmx, actual heap regions, container limits | Used/committed/max, GC, allocation rate, post-GC live set |
| Native/off-heap | Direct buffers, metaspace, code cache, JNI, native allocators, memory limit | RSS, NMT if enabled, direct buffers, memory.current, OOM events |
| Threads | Container PID/thread limits and JVM thread creation capability | Thread count, thread states, pids.current, thread creation errors |
| File descriptors | Process RLIMIT_NOFILE and system-wide limits | Open FDs, FD limit, EMFILE/ENFILE |
| Sockets | Socket tables, ephemeral ports, conntrack, and kernel limits | Sockets by state, bind/connect errors, port exhaustion |
| Connection pool | Pool max, active/idle connections, borrow duration, and wait queue | Active hits max, rising pending/borrow wait/timeouts |
| Queues/buffers | Capacity, enqueue/dequeue rates, overflow policies | Queue depth, element age, rejected tasks, buffer occupancy |

### 4.1. Separating JVM Limits from Container Limits

Free space in the heap does not mean the container has free memory. The JVM also uses metaspace, code cache, thread stacks, direct buffers, native libraries, and other regions. Free container memory does not mean the heap has room if Xmx is exhausted. Cross-check at least:

- Heap used, committed, and max; trends across GC cycles.
- Process RSS and total cgroup memory.
- Container memory limit, memory events, and OOM status.
- Native memory via NMT if the JVM was launched with Native Memory Tracking.

On cgroup v2, common files include `memory.current`, `memory.max`, `memory.events`, `memory.stat`, `cpu.stat`, `pids.current`, and `pids.max`. Actual paths depend on mounts and cgroup namespaces. Do not assume every container mounts cgroups at the same path.

### 4.2. Reading Utilization Alongside Rate and Time

A gauge at 95% does not explain risk by itself. You need to know:

- Is it climbing fast or holding steady at a high level?
- How much time remains before hitting the limit at the current rate?
- Did load increase, or did resource hold time increase?
- Does resource usage scale with requests, users, or replicas?
- Are queues growing continuously or fluctuating briefly?

For example, threads climbing from 100 to 500 in minutes means something different from 500 threads stable over hours. Heap reaching 90% right before a major GC means something different from post-GC live set steadily climbing over many cycles.

## 5. Formulating and Testing Hypotheses

Write hypotheses as falsifiable statements. A strong hypothesis specifies condition, mechanism, and predicted outcome.

Example:

> Database queries are holding connections longer than normal. At current traffic, required concurrent connections exceed pool size; requests wait for connections and exceed borrow timeouts. If connection hold time or concurrent load is reduced, pending counts and timeouts will drop before the pool needs resizing.

For each hypothesis, record three elements:

| Component | Content |
|---|---|
| Supporting evidence | Observed data matching predictions |
| Refuting evidence | Data that, if observed, would weaken the hypothesis |
| Verification check | Small observation or controlled change that separates this hypothesis from others |

Example heap leak hypothesis:

- Supporting: post-GC live set grows across multiple cycles at similar load; histograms show one object group growing; a heap dump shows reference paths keeping objects alive.
- Refuting: post-GC live set stays flat while allocation rate is high and GC reclaims most objects; this fits allocation pressure better than a leak.
- Verification: compare histograms at two equivalent points, inspect dominators/retained size, and locate collections or caches holding references. Capture a heap dump only after assessing pause cost, disk space, and sensitive data.

Never adopt a hypothesis merely because it feels familiar. Record at least one serious competing hypothesis. For example, for high CPU, compare genuinely busy CPU vs. CPU throttling; for high RSS, compare heap retention vs. native allocations or page cache; for rising threads, compare thread leaks vs. valid growth in concurrent load.

## 6. Quantifying the Exhaustion Mechanism

Quantitative checks test whether a hypothesis can account for the observed severity.

### 6.1. Concurrent Load and Resource Hold Time

For a steady workflow, Little's Law states:

$$
L = \lambda \times W
$$

Where:

- $L$: average number of work items in the system or holding the resource.
- $\lambda$: average completion/arrival rate, in items per second.
- $W$: average time work stays in the system or holds the resource, in seconds.

Use the formula only when quantities share the same scope and units. For connection pools, W must be actual connection hold time, not full request time if requests only use connections for part of their execution. Use averages for capacity math; use p95/p99 and distributions to assess tail experience.

### 6.2. Capacity and Headroom

Given a boundary of capacity C and estimated concurrent demand L:

$$
\text{Headroom} = C - L
$$

$$
\text{Utilization} = \frac{L}{C}
$$

Negative headroom means demand exceeds capacity under the given assumptions. Small positive headroom can still fail under bursts, skewed traffic, long-tailed hold times, or capacity consumed by background tasks.

Never raise limits based solely on one utilization ratio. Check downstream resources. Adding connections can push the database to its limit; adding threads increases stack memory and context switching; enlarging queue capacity can convert fast rejections into very long latency.

### 6.3. Growth Rate and Time to Limit

When a resource grows roughly linearly over a short interval, estimate:

$$
\text{Time to limit} \approx
\frac{\text{Limit} - \text{Current}}{\text{Growth rate}}
$$

This is an operational estimate, not a guaranteed forecast. Do not use it when growth fluctuates sharply or during GC cycles, autoscaling, or load shifts. Record measurement window and assumptions.

## 7. Signals and Verification Checks by Resource Type

Use this section to pick targeted evidence once the boundary is identified. You do not need every snapshot type for every incident.

### 7.1. CPU

High CPU usage can stem from traffic growth, CPU-heavy algorithms, loops, lock contention, GC, serialization, logging, or background jobs. Low CPU usage with slow requests can stem from I/O waits, locks, or pools.

To prove cause:

- Compare process/container CPU against node CPU and allocated quota.
- Inspect cgroup throttling; throttled CPU can increase latency even when the host has plenty of idle CPU.
- Correlate per-thread CPU time with thread dumps or profiles to find consuming thread groups.
- Compare request rate, CPU per request, and endpoint breakdown.
- Inspect GC CPU, lock contention, and background jobs in the same time window.

If high CPU occurs on only one replica, check request distribution, hot keys, configs, and that replica's node. If high CPU occurs across all replicas, inspect load shifts or shared logic. Concluding "high CPU from load increase" must specify where load increased and why processing capacity fell short.

### 7.2. Heap and GC Pressure

A full heap can reflect a leak, a legitimately large live set, allocation bursts, unbounded caches, or an undersized heap. Leak evidence is stronger when post-GC live set rises over time under comparable load and reference paths retain objects.

To distinguish:

- High allocation rate with stable post-GC live set suggests allocation pressure.
- Steadily rising post-GC live set and growing retained objects suggest a leak or uncontrolled cache growth.
- Frequent Full GCs, lengthening pauses, and low reclamation indicate GC struggles to free space; determine why objects stay live.
- A single high pre-GC heap reading does not prove a leak.

Histograms show counts and total bytes per class; heap dumps and dominator trees find reference paths. Heap dumps can cause pauses, require large disk space, and contain sensitive data. Collect only with a plan, bounded impact, and strict access controls.

### 7.3. Native Memory and Off-Heap

Rising RSS or cgroup memory with stable heap signals the need to check native/off-heap memory. Sources include direct buffers, thread stacks, metaspace, code cache, JNI, native libraries, allocator fragmentation, or page cache.

If NMT was enabled at startup, `summary` and `diff` snapshots over time can show growing JVM native categories. NMT does not cover all third-party native library allocations and does not replace OS measurements. Record whether NMT was enabled; never assume it can be enabled retroactively to recover history.

Cross-check:

- Heap used/committed/max and post-GC live set.
- RSS, cgroup `memory.current`, and `memory.events`.
- Thread count and stack size.
- Direct buffer pools and native library metrics if available.
- NMT baseline/diff if configured.

Do not declare a "native leak" merely from `RSS - heap`. The gap can include multiple regions, allocator-retained freed pages, or page cache.

### 7.4. Threads and Executors

Thread growth can come from thread-per-request, unbounded executors, tasks waiting on downstreams, deadlocks, thread leaks, or legitimate concurrency growth.

Check total threads, thread states, repeated stack traces, executor active/queued/rejected counts, and container PID limits. Thread dumps should be timestamped and bounded; closely spaced dumps help separate normal waiting threads from stuck threads. `WAITING` threads are not inherently errors.

To prove a thread leak, show that threads are created without terminating per expected lifecycle, counts climb over time under comparable load, and stack traces/creation sites identify the retaining component. For executors, cross-check worker count, queue depth, task duration, and rejections.

### 7.5. File Descriptors and Sockets

FD exhaustion can stem from unclosed files, unclosed sockets, log rotation, watchers, or connection pools. Many sockets in `TIME_WAIT` do not mean the process still holds all those descriptors; inspect sockets tied to the PID and actual limits.

Compare process FD count against `RLIMIT_NOFILE` in `/proc/PID/limits`. Inspect sockets by state, `EMFILE`/`ENFILE` errors, bind/connect errors, and connections per peer. Separate process limits from kernel/node limits.

To prove a leak, identify the growing descriptor type, its owning component or code path, and show descriptors are not freed after operations complete. A single snapshot shows only an instantaneous count.

### 7.6. Connection Pools

A pool saturates when active connections hit max and requests must wait to borrow connections. Observe active, idle, pending, borrow time, timeouts, connection hold time, and database/downstream errors.

Active hitting max does not by itself prove the pool is too small. If connections are held long due to slow queries, locks, or long transactions, enlarging the pool can overload the downstream further. Measure connection hold time and inspect traces to see whether time is spent in acquire, queries, locks, or application logic.

### 7.7. Queues and Buffers

Queues grow when enqueue rate exceeds dequeue rate. Unbounded queues can consume heap and raise latency without immediate errors. Buffers can be retained by slow consumers, broken backpressure, or producers ignoring limits.

Measure depth, capacity, item age, enqueue/dequeue rates, drops/rejections, and item size. Low queue depth does not guarantee health: a few huge tasks can consume substantial memory despite small item counts. Monitor both bytes and counts where supported.

## 8. Example: Proving Pool Exhaustion from Rising Connection Hold Time

Suppose a service has a pool with a maximum of 80 connections. Before the incident, database-bound traffic stays steady around 40 requests/second with average connection hold time around 0.25 seconds. Estimated concurrent connections:

$$
L = 40 \times 0.25 = 10
$$

During the incident, traces and metrics show traffic rises to 60 requests/second while average connection hold time climbs to 2 seconds due to queries waiting on locks:

$$
L = 60 \times 2 = 120
$$

Estimated demand of 120 connections exceeds the 80-connection pool. The system cannot grant connections to new requests; pending climbs, borrow time exceeds timeout, and requests fail. Caller retries add further contention, prolonging the incident.

### 8.1. Required Evidence

| Observation | Hypothesized Outcome | What It Proves |
|---|---|---|
| Pool active/max | 80/80 during errors | Pool reached its limit |
| Pool pending and borrow wait | Climb alongside timeouts | Requests actually queued on the pool |
| Connection hold time | Average climbs from 0.25 s to 2 s | Service capacity per connection dropped |
| Trace/query | Query spans show prolonged lock wait | Mechanism keeping connections held |
| Retries | Call rate climbs after timeouts begin | Load amplification factor |
| After resolving locks/queries | Hold time drops, pending drains, timeouts fall | Outcome matches hypothesis predictions |

### 8.2. Verification Checks and Remediation Decisions

1. Align the timing of lock-waiting queries with connection hold time, pool pending, and timeouts. Series must share the same window and exact database/replica.
2. Check competing hypotheses: pool leaks, unclosed transactions, abnormal traffic surge, or one replica taking most of the load.
3. Curb retries or cap caller concurrency to stop amplification. Monitor actual request rate and side effects on other endpoints.
4. Address the confirmed database cause, such as prolonged locks or abnormal query plans, per database team procedures.
5. Monitor hold time, active, pending, borrow wait, query latency, and SLOs. As hold time drops, pending must drain and timeouts must decline as predicted.

Expanding the pool from 80 to 120 may be used conditionally if the database has headroom and tests prove it safe. However, doing so does not prove the root cause of long connection holds was removed. If the database is congested, enlarging the pool can increase concurrent queries and worsen the outage.

Sample conclusion statement:

> Root cause was query X holding connections long due to waiting on lock Y. At roughly 60 requests/second and 2-second average connection hold time, estimated concurrent demand reached ~120, exceeding the 80-connection pool maximum. Pool active hit max while pending and borrow timeouts climbed; traces confirmed lock wait time occurred inside connection hold windows. After resolving the lock and capping retries, hold time dropped, pending drained, and timeouts returned to baseline. Retries acted as an amplification factor; missing alerts on borrow wait time were a detection gap.

## 9. Controlled Snapshot Collection

A snapshot is useful only when you know where, when, and by what command it was taken. Before running commands, verify permissions, PID, namespace, disk space, and expected impact. Use existing tools first; escalate diagnostics only when lightweight data cannot distinguish hypotheses.

The Linux/cgroup v2 example commands below are illustrative templates. Adjust paths, permissions, and filenames for your environment, and execute in the namespace matching the target process.

~~~bash
# Timestamp and environment identity
date -Is
hostname
cat /proc/1/cgroup

# cgroup v2 limits and usage (if mounted here)
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max

# JVM process details
PID=12345
cat /proc/$PID/limits
ls /proc/$PID/fd | wc -l
ps -o pid,ppid,nlwp,etime,%cpu,%mem,rss,vsz,cmd -p "$PID"
ss -s

# JVM snapshots with lower cost than a heap dump
jcmd "$PID" GC.heap_info
jcmd "$PID" Thread.print -l

# Only when NMT was enabled at JVM startup
jcmd "$PID" VM.native_memory summary
~~~

Notes:

- Container PIDs can differ from host PIDs. Verify PID and namespace before running `jcmd`.
- `jcmd` commands can still incur load or pauses; assess against runtime/version and current state.
- Thread dumps contain internal class names, SQL, or sensitive stack data. Store them with restricted access permissions.
- NMT summary is useful only when NMT was enabled at startup. Do not treat a command error as proof that native memory is not growing.
- Heap dumps, heavy class histograms, profilers, `strace`, or packet captures can create load, pauses, or large data. Use only when needed with a responsible owner monitoring impact.
- Do not collect in unbounded loops. Set repetition counts, intervals, max sizes, and stop criteria.

### 9.1. Naming and Storing Artifacts

Give each artifact a consistent name, for example:

~~~text
<incident-id>_<service>_<pod>_<utc-timestamp>_<artifact-type>.<ext>
INC-2026-0412_api-01_pod-a_2026-12-05T031500Z_thread-dump.txt
~~~

Record metadata alongside artifacts:

- Incident ID, service, version, pod/node, PID, and container ID if applicable.
- Timestamp and timezone; tool, version, and exact command executed.
- Collector identity, collection reason, and observed impact.
- File size, checksum if required by procedure, and storage location.
- Data sensitivity classification, retention period, and authorized access list.

Never attach heap dumps, thread dumps, or raw logs to public tickets. Artifacts can contain tokens, internal addresses, queries, user data, or request contents. Share controlled links and include only necessary excerpts in reports.

## 10. Resource Exhaustion Incident Runbook

The runbook below is an operational template. Fill in alert thresholds, dashboard names, commands, and on-call contacts per service before putting it into service.

### Step 0 — Activation and Role Assignment

Activate on SLO/error budget burn, rising timeouts or rejections, breached resource limits, repeated OOM/restarts, or confirmed internal alerts.

Assign:

- **Incident commander:** coordinates, sets priorities, and approves risky changes.
- **Service owner:** understands request flows, configurations, and application behavior.
- **Runtime/Platform operator:** inspects JVM, container, node, and OS limits.
- **Scribe:** maintains the timeline and logs commands, changes, outcomes, and decisions.

If users are impacted, prioritize protecting SLOs and halting blast radius. Never delay necessary mitigation solely to capture a perfect dataset.

### Step 1 — Assess Impact and Scope

1. Record start time, service, version, region, endpoints, and affected user groups.
2. Identify affected pods/nodes/PIDs; compare healthy and failing replicas.
3. Record error rate, p50/p95/p99, throughput, and queue depth.
4. Check recent releases, configs, quotas, feature flags, traffic, and downstream changes near the start time.
5. Assign one person to maintain the timeline so everyone shares the same reference clock.

**Output:** initial incident scope and timeline.

### Step 2 — Identify the Resource Hitting Its Limit

1. Determine resource type from metrics and error messages: CPU, heap, native memory, threads/PIDs, FDs, sockets, pools, or queues.
2. Record current value, limit, rate of change, and estimated time to limit if calculable.
3. Confirm the boundary: JVM, process, container/cgroup, node, or external service.
4. Check for counter resets, missing data, sampling artifacts, and unit mismatches.
5. Avoid running heavy snapshots when the system is on the brink of OOM or total unresponsiveness.

**Output:** confirmed resource, limit, and affected boundary.

### Step 3 — Preserve Minimal Evidence

1. Save dashboards/metrics covering pre-, during-, and post-incident windows.
2. Save timestamped error logs and representative traces for both succeeding and failing requests.
3. Take lightweight, bounded snapshots: cgroup counters, process limits, FD counts, pool/executor metrics, heap summaries, or thread dumps when needed.
4. Log exact commands, PIDs, pods, timestamps, and operators.
5. If immediate restart or scale-down is mandatory, capture volatile data first only if doing so does not delay safe recovery.

**Output:** traceable initial evidence package for cross-checking.

### Step 4 — Formulate Hypotheses and Discriminating Checks

1. Write hypotheses in `condition → mechanism → impact` form.
2. List at least one competing hypothesis.
3. List supporting evidence, refuting evidence, and missing data.
4. Pick the lowest-cost verification check that separates the hypotheses.
5. Define owner, deadline, success criteria, and stop conditions.

**Output:** testable hypotheses and a targeted collection plan.

### Step 5 — Controlled Mitigation

Choose actions matching the evidenced mechanism. Examples:

| Mechanism | Candidate Mitigations | Risks to Monitor |
|---|---|---|
| Inbound load exceeds capacity | Rate limits, load shedding, lower concurrency, disable non-essential tasks | Intentional rejections, cross-tenant fairness |
| Slow downstream holds resources | Reduce retries, cap in-flight calls, align timeouts/deadlines, fix downstream | Load shifting to another layer, dropped requests |
| Unbounded queue growth | Cap queues, apply backpressure, controlled rejections | Lost tasks, producer retry storms |
| Unexpected cache/buffer growth | Cap sizes, TTLs, eviction, or pause producers | Cache misses, load spikes on data sources |
| Confirmed leak | Disable leaking path or limit scope; planned restart if needed | Lost evidence, recurrence after restart |
| CPU throttling | Adjust quotas or redistribute load after confirming node/quota capacity | Impact on neighboring workloads and cost |

For each change, record before/after config, timestamp, scope, approver per operational process, and rollback plan. Change one primary variable per test when conditions allow. If multiple changes are needed immediately to protect the service, mark which ones are mitigations and which ones are verification checks.

Do not raise all limits at once. Every limit increase must be checked against downstream capacity and container/node budgets. Never perform mass restarts without understanding reconnect capacity, warm-up, and load shifting onto remaining replicas.

**Output:** reduced pressure on the service with monitored risk.

### Step 6 — Confirm Recovery

Do not declare recovery just because one metric dropped. Verify all of:

- SLOs: error rate, latency, and throughput returned to acceptable ranges.
- Resources: usage retains headroom; stops climbing; hits no new limits.
- Queues/pools: pending, borrow wait, queue age, and rejections drained to baseline.
- Downstreams: databases, caches, brokers, or dependent APIs were not pushed into new bottlenecks.
- Replicas: healthy instance count, load balance, and resilience to losing one replica.
- Recurrence: monitor long enough to cover relevant load cycles or scheduled background jobs.

Compare post-intervention metrics against hypothesis predictions. If errors drop while mechanism indicators persist, only symptoms may have been masked. If an action has the predicted effect yet fails to restore health, update the hypothesis and keep investigating.

**Output:** multi-signal verified recovery state.

### Step 7 — Close Incident and Transition to Permanent Fixes

1. Record stabilization time and post-recovery observation duration.
2. Finalize root cause, contributing factors, and refuted hypotheses.
3. Link relevant artifacts, dashboards, traces, and change records.
4. Create remediation items with owners, due dates, and acceptance criteria.
5. Update alerts, dashboards, capacity plans, timeout/retry budgets, limits, and on-call guides as needed.
6. Rehearse the updated runbook in staging or a game day to verify executability.

**Output:** incident record and assigned preventive action items.

## 11. Root Cause Write-Up Template

Complete this template at the end of the investigation. If an item is unknown, mark "undetermined" and specify what data is needed.

~~~text
INCIDENT ID:
Service / version:
Start - end time (UTC):
Impact scope:
User / SLO impact:

Symptoms:
Exhausted resource and boundary:
Actual limit:
Value / rate / measurement window:

Root cause:
Direct mechanism:
Contributing factors:
Detection gaps:

Supporting evidence:
Refuting evidence checked:
Competing hypotheses:
Verification check:
Before / after intervention results:
Confidence level and data limitations:

Mitigation actions:
Risks and rollback:
Recovery verification criteria:
Post-recovery monitoring duration:

Artifacts / dashboards / traces:
Config or release changes:
Remediation actions:
Owner / due date / acceptance criteria:
Runbook review date:
Author:
~~~

### 11.1. Writing the Conclusion Statement

A verifiable conclusion statement typically follows this structure:

> Under [load/configuration conditions], [component] triggered [mechanism], driving [resource] to [limit], resulting in [impact]. Evidence from [sources and timestamps] confirms this chain; following [intervention], [predicted metrics] shifted toward [outcome]. [Contributing factors] worsened the incident. Confidence is [level], with data limitations [description].

Avoid writing "caused by overload", "out of RAM", or "slow database" without metrics, components, mechanisms, and scope. Avoid blaming individuals; focus on technical conditions, design choices, detection signals, and processes.

## 12. Mistakes That Undermine Conclusion Reliability

| Mistake | Why It Misleads | Fix |
|---|---|---|
| Concluding from one chart | Fails to connect resource to component and impact | Combine metrics, logs, traces, and snapshots |
| Looking only at averages | Hides tail latency, bursts, and skewed replicas | Inspect p95/p99, histograms, and per-replica views |
| Confusing host with container | Host has free capacity while cgroup is capped | Read quotas, memory limits, and counters in the right namespace |
| Treating high heap usage as a leak | May be allocation pressure or a valid live set | Compare post-GC levels and retained objects |
| Treating WAITING threads as broken | Waiting is normal in many executors/pools | Inspect stacks, duration, creation source, and progress |
| Enlarging pools/queues to clear errors | Can shift bottleneck downstream and raise latency | Measure resource hold time and downstream capacity |
| Restarting before saving evidence | Loses snapshots and alters state | Capture lightweight data first if recovery is not delayed |
| Changing multiple knobs at once | Unclear which change produced the effect | Keep a change log and isolate variables when feasible |
| Reconstructing backward post-incident | Counters reset, data sampled away, state changed | Save time series and artifacts during the incident |
| Concluding from one lucky outcome | May be coincidence or dropped traffic | Monitor long enough and retest under comparable load |

## 13. Validating Runbooks Before On-Call Use

A runbook is useful only when responders can execute it in real environments. Before publishing:

- Dashboard names, alerts, services, namespaces, and commands are verified.
- Owners and escalation channels exist for every dependency layer.
- Commands specify impact caps, timeouts, repetition counts, and output paths.
- Tested under responder permissions, not only administrator privileges.
- Includes instructions for verifying PID/container and separating host from namespace.
- Specifies sensitive artifact handling, retention, and access controls.
- Defines criteria to halt diagnostics if load or latency worsens.
- Defines explicit rollback triggers and recovery conditions.
- Rehearsed in at least one resource-saturation scenario in staging or a game day.
- Assigns an owner and review date after major runtime, framework, quota, or architecture changes.

A rehearsal should also test missing-data scenarios: dashboards missing metrics, `jcmd` unable to attach, containers restarting before snapshots are captured, or downstreams lacking traces. Responders must know how to document evidence gaps and proceed safely with recovery.

## 14. Quick Checklist at Investigation Close

- [ ] Impact and scope described chronologically.
- [ ] Actual resource boundary and limits identified.
- [ ] At least two independent sources of evidence correlated.
- [ ] Load, resource hold time, queues, and errors linked into a sound mechanism.
- [ ] Competing hypotheses examined and refuting evidence recorded.
- [ ] Root cause distinguished from contributing factors.
- [ ] Mitigation changes, risks, and before/after outcomes logged.
- [ ] Recovery verified across SLOs, resources, and downstreams.
- [ ] Artifacts stored with timestamps, sources, access controls, and retention.
- [ ] Remediation actions created with owners, deadlines, and acceptance criteria.
- [ ] Runbook updated and validated with a rehearsal.

A root cause is proven when evidence accounts for both resource exhaustion and service impact, and verification results match predictions. A runbook is complete when another responder can use it to rebuild the timeline, pick the right checks, mitigate under control, and document outcomes without relying on the memory of whoever handled the incident.
