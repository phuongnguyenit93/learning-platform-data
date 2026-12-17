# Gathering Evidence at Appropriate Cost Under System Overload

In the **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation and reclamation lifecycles; configure timeouts and load limits; monitor JVM/container metrics; and handle bottlenecks or leaks. When a service is overloaded, investigation itself also consumes CPU, memory, disk, I/O, and thread time needed to serve requests. A heavy diagnostic command can pause the JVM, increase disk pressure, trigger additional allocations, or render an already struggling process unresponsive.

Therefore, evidence collection needs a **cost budget**. Start with existing telemetry and lightweight snapshots; escalate diagnostics only when a specific question remains unanswered. Every collection must have a scope, duration, output cap, owner, and stop condition. The goal is to identify which resource is exhausted, which workload is driving pressure, and which action can restore capacity without worsening the incident.

## 1. Investigating Overload Differs from Investigating a Healthy System

On a healthy system, you can run a profiler or capture a heap dump for deep analysis. When the system is overloaded, those operations compete for CPU, memory, disk, and safepoints with production workloads. Prioritize evidence sufficient to make immediate operational decisions, and collect deeper diagnostics only if headroom remains.

Examples:

- Container CPU throttling: you need quota, throttled time, runnable threads, and latency before running a full-time profiler.
- Heap near max: do not immediately generate a large heap dump if container memory/disk has no remaining headroom.
- FD exhaustion: count descriptors and group sockets first; running `lsof` across the entire process can produce huge output.
- Thread pool congestion: take a few spaced thread dumps to distinguish progressing threads from stuck threads.
- High connection pool pending: inspect pool metrics and downstream latency before turning on debug logging for every request.

## 2. Principles of Evidence Collection

1. **Use existing data first:** existing metrics, logs, traces, GC logs, running JFR recordings, and deployment events.
2. **Ask a specific question:** for instance, is the heap live set growing or is it only allocation churn; is CPU throttled or are threads waiting on I/O?
3. **Choose the cheapest measurement that can distinguish hypotheses:** do not take a heap dump if RSS/cgroup evidence already points to a sidecar or file cache.
4. **Bound time and size:** duration, file size, line count, process count, and sampling rate.
5. **Take comparable samples:** record timestamp, PID/container, JDK, workload, and duration.
6. **Avoid unintended system changes:** avoid restarts, forced GC, globally raising log levels, or changing limits before the cause is clear.
7. **Keep sensitive data secure:** thread dumps, heap dumps, system properties, and packet captures may contain tokens, queries, URLs, or user data.
8. **Stop once you have enough evidence to decide:** additional diagnostics do not always reduce risk.

## 3. Building a Cost Budget for Diagnostics

Every action should be evaluated across multiple dimensions:

| Cost | Questions to Answer | Impact Examples |
|---|---|---|
| CPU | Does it add sampling, parsing, or stack walking? | Profiler, heap histogram, `strace` |
| Safepoint/pause | Can the JVM pause or synchronize threads? | Some heap/class diagnostics, thread dumps |
| Memory | Does it allocate buffers, objects, or data copies? | Heap dump generation, exporter backlog |
| Disk/I/O | How large is the output, and how much disk remains? | Heap dump, JFR file, verbose logs |
| Network | Does it ship heavy telemetry or capture packets? | Trace export, packet capture |
| Cardinality | Does it create excessive time series or log events? | Per-request labels, debug logging |
| Security | Can the artifact contain sensitive data? | Heap dump, thread dump, system properties |

Set a concrete budget before running: maximum duration, maximum output in MiB, target filesystem, who has access, and when to delete. If you cannot answer these questions, do not run heavy diagnostics yet.

## 4. Tiers of Evidence Collection

| Tier | Source | Relative Cost | Purpose |
|---|---|---|---|
| 0 – Existing telemetry | Existing dashboards, counters, traces, logs | Very low | Identify timing, scope, and suspected resource |
| 1 – Lightweight snapshots | `/proc`, cgroup counters, pool metrics, `ss -s`, JVM gauges | Low | Check saturation and headroom |
| 2 – Selective snapshots | 2–3 thread dumps, `jcmd` summary, short JFR, filtered `lsof` | Medium | Distinguish specific hypotheses |
| 3 – Heavy diagnostics | Heap dump, full histogram, long profiler, `strace`, packet capture | High/not fully predictable | Deep investigation with clear justification and sufficient headroom |

Tiers are not an absolute scale. Impact depends on JDK, collector, thread count, heap size, kernel, container quota, and process state. Check runtime/version documentation and test on staging beforehand.

## 5. Start with the Incident Timeline

Before running commands, record:

- Symptom start time and first alert time.
- Service, replica, pod/container, host, and current PID.
- Active JDK version, GC, heap flags, and resource limits.
- Most recent deployment/config change.
- Request rate, workload mix, tenant/route class, and downstream status.
- SLO/latency/error rate before, during, and after the incident.
- Mitigation actions already taken and their timestamps.

Distinguish wall-clock timestamps used to correlate logs across systems from monotonic elapsed time used inside one process. Record timezones explicitly, preferring UTC in operational artifacts. PIDs can change after restarts; tie artifacts to container/pod identity and process start time.

## 6. Tier 0: Use Existing Telemetry

This is usually the lowest-cost step because data was already collected before the incident:

- Process/container CPU, CPU throttling, and runnable threads.
- Heap used/committed/max, post-GC occupancy, GC pauses, and allocation rate.
- RSS, cgroup memory usage/events, direct buffers, and NMT if already enabled.
- Queue depth/bytes/oldest age, executor active/queued/rejected.
- Connection pool active/idle/pending/acquire wait.
- FD count, socket state, thread count, and disk headroom.
- Request rate, throughput, p95/p99, timeouts, retries, and rejections.
- Trace spans by downstream and deploy/config events.

Do not turn on every metric at once just because a dashboard lacks one line. First identify which metric can answer the hypothesis and is available from the current exporter.

## 7. Comparing Baseline, Incident, and Recovery

A current snapshot is hard to interpret without a baseline under the same workload. Compare at least three phases:

| Phase | Question |
|---|---|
| Healthy baseline | What is normal utilization for similar traffic and workload? |
| Incident | Which resource changed first and at what rate? |
| Recovery | After mitigation, which metrics dropped and which remain retained? |

For example, rising heap used during an incident while post-GC occupancy stays at baseline may be allocation churn. Rising RSS while heap is stable may indicate direct/native memory, thread stacks, or file-backed pages. Connection pool pending rising before timeouts may indicate downstream saturation.

## 8. Tier 1: Process and Container Snapshots on Linux

Collect a small set of information, avoiding repeatedly reading all of `/proc` or `smaps`:

```bash
PID=<java-pid>

date -u
cat /proc/$PID/status
cat /proc/$PID/limits
cat /proc/$PID/io
cat /proc/$PID/cgroup
```

`/proc/<pid>/status` shows an RSS snapshot, thread count, and several memory fields; `limits` shows soft/hard limits; `io` contains I/O counters; `cgroup` points to the hierarchy/path the process belongs to. Reading these files is generally lighter than a heap dump or full process scan.

Do not assume the shell's `/sys/fs/cgroup/` root is the process's cgroup if you are on the host, in nested containers, or in another namespace. Use `/proc/<pid>/cgroup` to find the exact cgroup path in an accessible mount namespace.

## 9. Cgroup CPU and Memory Snapshots

With cgroup v2, commonly useful files include:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
```

Counters such as `usage_usec`, `nr_throttled`, `throttled_usec`, and event counts must be sampled at least twice to compute deltas. A single snapshot does not show the rate of growth.

In nested cgroups, ancestors can also enforce CPU/memory limits. If the leaf cgroup has no explicit quota but the process is still throttled, check parent cgroups and node-level pressure. Do not draw conclusions from a single file path.

## 10. Tier 1: CPU and Scheduler Evidence

Short commands can help distinguish CPU-bound work from resource waits:

```bash
vmstat 1 5
pidstat -p <pid> 1 5
ps -o pid,pcpu,pmem,nlwp,stat,etime,cmd -p <pid>
top -H -b -n 1 -p <pid>
```

`pidstat`/`vmstat`/`top` availability depends on sysstat/procps packages and node permissions. Capture a short window; do not run dozens of monitoring processes simultaneously.

Interpret together:

- Process CPU cores and cgroup CPU quota/throttling.
- Runnable threads and load average.
- Thread state and per-thread CPU time if available.
- Request throughput, service time, and queue age.

High CPU alongside runnable threads and throttling suggests CPU saturation. Low CPU alongside high latency typically calls for checking I/O wait, pool pending, lock contention, or downstream services.

## 11. Tier 1: Heap and GC Summary

Prefer existing exporter/JMX metrics. If a JVM snapshot is needed, use a summary command suitable for the JDK:

```bash
jcmd <pid> GC.heap_info
```

This command reports heap info per collector/runtime; detail level and impact depend on the JDK. Do not run it repeatedly in a tight loop. Pair it with existing GC logs and post-GC occupancy.

Do not request a full GC just to inspect heap used. A full GC can cause a major pause, alter system state, and destroy evidence of natural allocation/retention.

## 12. Tier 1: Queues, Pools, and Application Counters

Before taking a thread dump, check low-cost metrics:

- Executor pool size, active count, queue size/capacity, and rejection count.
- Queue bytes, oldest task age, enqueue/dequeue rate.
- JDBC/HTTP pool active, idle, pending, and acquisition timeouts.
- Semaphore permits, in-flight operations, and per-destination concurrency.
- Request deadline remaining, retry count, and cancellation completion.

This is often the fastest way to tell whether workers are held by a downstream service or the queue simply experienced a brief burst. Do not export raw request IDs or tenant IDs as metric labels for investigation; use workload classes or tenant tiers with bounded cardinality.

## 13. Tier 1: FD and Socket Summary

Count FDs before running tools that list every open file:

```bash
find /proc/<pid>/fd -maxdepth 1 -type l | wc -l
ss -s
```

`ss -s` gives a system-wide socket summary. If you suspect a socket leak or connection churn, follow up with queries filtered by port/state/process where permissions allow. Avoid dumping the entire socket table on a node with hundreds of thousands of connections unless necessary.

A high FD count alone does not prove a leak. Compare against baseline, connection pool max, inbound keep-alive, and trends over time. An FD count that keeps climbing after traffic drops warrants investigation.

## 14. Tier 1: Disk and Filesystem Headroom

Diagnostics can generate large files, so check first:

```bash
df -h <diagnostic-filesystem>
df -i <diagnostic-filesystem>
du -sh <diagnostic-directory>
```

`df -h` shows capacity, `df -i` shows inodes. `du` can scan many files in large directories; run it only on known directories and limit scope. Check pod/container ephemeral storage quotas if applicable.

Do not write heap dumps or JFR files to a nearly full filesystem, a shared volume used by critical workloads, or a log directory with automatic deletion retention.

## 15. Tier 2: Bounded Thread Dumps

Thread dumps are useful when suspecting:

- Worker pool starvation or blocked threads.
- Deadlocks/lock contention.
- Many threads waiting on the same connection pool/semaphore.
- Thread leaks or unbounded executors.
- Hot CPU on specific threads.

On HotSpot:

```bash
jcmd <pid> Thread.print -l
```

Take 2–3 dumps spaced roughly 5–10 seconds apart if you need to see whether threads are making progress. The same stack repeating across multiple dumps is stronger evidence than a single snapshot; however, normally idle waiting threads can also repeat stacks. Correlate thread states, lock owners, CPU time, and pool metrics.

Thread dumps can grow large with thread count and may incur safepoint/coordination costs. Do not collect them continuously every second on a JVM with tens of thousands of threads. Before saving, define the output path, size limit, and access permissions.

### A Thread Dump Is Not a CPU Profile

A thread dump shows stacks/states at a point in time. It does not accurately measure CPU time consumed. For CPU hotspots, use thread CPU time or JFR/a CPU profiler with a bounded sampling rate.

## 16. Tier 2: Short JFR Recording

Java Flight Recorder can collect CPU samples, allocation samples, GC, lock contention, thread scheduling, and I/O events. If no recording is already running, you can start a short recording as supported by the JDK/runtime:

```bash
jcmd <pid> JFR.start name=incident settings=default duration=90s filename=/secure-diagnostics/incident.jfr
```

`default` generally targets lower overhead than `profile`; event selection depends on the JDK and recording configuration. If the question requires deeper allocation/CPU detail, consider `profile` settings for a short window after evaluating headroom. Do not enable a long `profile` recording by default while CPU is already saturated.

Check recordings:

```bash
jcmd <pid> JFR.check
```

Bound duration, file size/retention, concurrent recording count, and storage location. JFR files can contain class names, stack traces, URLs, or custom event fields; protect the artifact as sensitive operational data.

## 17. Tier 2: NMT When Enabled at JVM Startup

Native Memory Tracking helps inspect part of the native memory managed by HotSpot. It must be enabled when the JVM starts; it cannot be fully enabled retroactively during an incident:

```bash
jcmd <pid> VM.native_memory summary
# Take a baseline at the start of the observation window:
jcmd <pid> VM.native_memory baseline
# Wait for the workload to run over the chosen interval, then take the delta:
jcmd <pid> VM.native_memory summary.diff
```

`summary.diff` is only meaningful against a previously set baseline; do not run all three commands back-to-back and treat them as a growth measurement. Baseline/diff is useful for seeing which memory categories grew over a period. NMT incurs overhead and does not cover all allocations from third-party native libraries or the kernel. If NMT is not enabled, do not restart production solely to enable it during an active incident; plan a controlled rollout when appropriate.

## 18. Tier 2: Selective FD/Socket Detail

Only list descriptors when FD counts indicate a problem:

```bash
ls -l /proc/<pid>/fd
lsof -nP -p <pid>
ss -tanp
```

These three commands can produce large output or take significant time when a process holds many descriptors/sockets. Prefer filtering by type, port, state, or resource group; capture once with a timestamp and stop once the growing FD group is identified.

`lsof` may not be installed or may lack permissions; `/proc/<pid>/fd` is the direct Linux source, though symlinks can change while being read. Do not treat this snapshot as an atomic transaction.

## 19. Tier 3: Heap Dump – Only for a Specific Question

A heap dump is useful when you need to identify the object graph retaining heap, dominators, and GC roots. However, it is a high-cost operation:

- Can cause significant pauses or latency spikes.
- Can require disk space close to the heap dump size, sometimes larger depending on format/compression.
- Can create an I/O burst and fill up the filesystem.
- Artifact contains sensitive data in the object graph.
- Analyzing the heap dump also consumes memory/CPU on the analysis machine.

Only capture when:

1. Existing evidence shows heap retention/live set is growing and a heap dump can answer which owner retains the objects.
2. The container/process has sufficient memory/disk headroom or a safe capture procedure exists.
3. Appropriate approval/incident owner sign-off is obtained per the organization's runbook.
4. Output path, quota, retention, encryption/access control, and cleanup plan are in place.
5. Impact on SLO and restart/failover capability has been weighed.

On HotSpot, `jcmd <pid> GC.heap_dump <file>` can generate a heap dump; command impact can be high and GC behavior depends on options/JDK. Read `jcmd <pid> help GC.heap_dump` on the exact target runtime before using it. Do not run repeatedly or generate multiple dumps in quick succession.

## 20. Tier 3: Class Histogram and Heap Inspection

`jcmd <pid> GC.class_histogram` can show which classes account for the most instances/bytes. However, a class histogram on a large heap can consume CPU and cause pauses; some modes/options may trigger a GC. Check command help for the exact JDK and choose the lowest-impact mode.

Do not run histograms continuously to watch object growth. If comparison is needed, take at most a predetermined number of snapshots and only when the process has headroom. A histogram does not fully show which objects hold references to which; heap dump/dominator analysis is required to answer deeper retention relationships.

## 21. Tier 3: Profilers, strace, and Packet Capture

These tools can answer specialized questions but must be used cautiously:

| Tool | Question | Risks/Limits |
|---|---|---|
| CPU profiler | Which methods/stacks consume CPU? | Sampling overhead, attach/agent impact |
| Allocation profiler | Which classes/stacks allocate many objects? | Event volume and memory overhead |
| `strace` | Which syscalls are blocking/failing? | `ptrace` overhead, altered syscall timing, large output |
| `tcpdump` | Are there retransmit/reset/handshake issues? | Packet volume, disk, privacy, and capture overhead |
| `perf` | OS-level CPU/kernel scheduling/hotspots? | Kernel permissions, sampling overhead, symbol availability |

Do not attach multiple profilers/tracers simultaneously. Pick one hypothesis, one tool, one process, a short window, and an output cap. Stop immediately if latency/error rate or resource headroom degrades.

## 22. Logs: Increasing Visibility Without Creating a Log Storm

Under overload, full-request debug logging can spike CPU and disk, cause logger lock contention, and drive up latency. Prefer:

- Using existing logs with timestamps, severity, component, and correlation IDs.
- Enabling log levels for a specific package/component, for a short duration with auto-revert.
- Rate-limiting or sampling repetitive errors.
- Logging periodic summaries instead of per-request entries.
- Never logging bodies, authorization headers, cookies, tokens, or raw secrets.
- Limiting stack trace repetition when the same error repeats thousands of times.

Do not disable all error logs to reduce load; keep counters/summaries for critical failures. If the downstream log pipeline is congested, use a pre-designed local bounded buffer or fallback rather than switching to unbounded files.

## 23. Traces: Sample by Question

Traces help reveal whether time is spent in queues, pool acquisition, or downstream calls. Under overload:

- Prefer tail-based sampling for slow/error traces if the collector has capacity.
- Bound trace size, span count, and attribute count.
- Sample by route/workload class or error class with controlled cardinality.
- Avoid creating spans for every internal loop/chunk unless needed.
- Monitor collector/export queues so telemetry does not cause additional backlog.
- Keep trace IDs for a few representative requests to correlate logs/metrics.

Tail sampling must buffer traces before deciding; the collector itself can overload. If the collector saturates, reduce sampling/attribute volume and rely on local metrics/error summaries.

## 24. Sampling Intervals and Snapshot Counts

Choose intervals based on how fast symptoms change:

- Lightweight counters/gauges: scrape at the configured metrics interval, e.g., 10–30 seconds depending on the service.
- Thread dumps: a few snapshots spaced seconds apart when distinguishing progress vs. blocking.
- JFR: one short recording with a clear start/end.
- Heap dump: at most one deliberate capture, never polling.
- `smaps`, `lsof`, socket details: only when lightweight snapshots indicate deeper analysis is needed.

There is no single right interval for every service. What matters is avoiding rapid polling loops, avoiding multiple collectors reading the same process simultaneously, and not keeping artifacts indefinitely.

## 25. Output Caps and Artifact Storage Locations

Before collecting, specify:

- A dedicated directory with restricted access permissions.
- Minimum free space and filesystem quota.
- Max file size, max count, and retention TTL.
- Compression if appropriate and if it will not cause a CPU spike.
- Artifact filenames containing service, instance, timestamp, and evidence type; never user data.
- Checksums/metadata if artifacts move across systems.

Do not write heap dumps to `/tmp` by default if it is a tmpfs that directly consumes container memory. Do not write to volumes shared with critical data when disk headroom is low.

## 26. Avoiding Diagnostic Amplification

Diagnostic amplification occurs when investigation actions increase the exact type of load causing the incident:

- Saturated CPU + heavy profiler/event logging → CPU becomes even scarcer.
- Heap near max + debug object capture/heap dump → memory pressure increases.
- Full disk + verbose logs/heap dump → filesystem runs out faster.
- Thread pool exhausted + diagnostic endpoint running on the same pool → diagnostic endpoint also stops responding.
- Network saturated + trace export/packet capture → adds traffic.
- FD exhausted + opening extra output files/sockets → makes opening required resources harder.

Solutions:

1. Use a control path or diagnostics channel with its own resource cap.
2. Run one measurement at a time.
3. Bound duration, frequency, and output.
4. Pause or reduce non-essential background diagnostics.
5. Check metrics after each capture; stop if symptoms worsen.
6. Use another node/replica or offline artifact analysis when appropriate.

## 27. Collect on One Replica or Fleet-Wide?

You do not always need to dump every replica:

- Start with fleet-level metrics to see whether one replica or the entire service is affected.
- Pick a representative instance with clear symptoms that still has headroom.
- If only one replica is anomalous, compare config, traffic affinity, host/node, and age.
- If all replicas are affected, prioritize common dependencies, deployments, or traffic shifts.
- Expand captures only when meaningful differences exist across instances.

Simultaneous heap/thread dumps across the whole fleet can cause CPU/disk spikes and take down multiple replicas at once. Avoid unbounded diagnostic fan-out.

## 28. Protecting the Control Plane and Diagnostics Path

Health/readiness checks, metrics scraping, cancellation, and shutdown need enough capacity to operate during data-plane overload. If diagnostic endpoints share an executor with request traffic, they can suffer queue starvation.

Safe design:

- Reserve a small, bounded pool for control-plane/management traffic.
- Do not allow a diagnostic endpoint to trigger arbitrary heap dumps from any HTTP request.
- Require authentication/authorization and auditing for heavy captures.
- Rate-limit diagnostic actions and permit only allowlisted operations.
- Apply timeouts and response size limits.
- If the control-plane pool is also saturated, use out-of-process/container runtime/host diagnostics.

## 29. Symptom-Based Decision Tree

| Symptom | First Cheap Evidence | Next Step if Unclear |
|---|---|---|
| High CPU/throttling | Process CPU, `cpu.stat`, runnable threads, latency | Thread CPU/short JFR, capped CPU profile |
| Heap near max | Heap pools, GC logs, post-GC occupancy, allocation rate | JFR allocation; heap dump if retention needs proof |
| Rising RSS/cgroup memory | RSS, `memory.current`, `memory.stat`, direct buffers, thread count | NMT diff, `smaps_rollup`, allocator metrics |
| `EMFILE`/rising FDs | `/proc/<pid>/limits`, FD count, pool metrics, `ss -s` | Filtered `/proc/<pid>/fd`, bounded `lsof` |
| Cannot create threads | `/proc/<pid>/status`, pids cgroup, `TasksMax`, thread count | 2–3 thread dumps, NMT/thread stack analysis |
| Request timeouts with low CPU | Queue/pool wait, downstream traces, thread states | Thread dumps, socket states, or bounded syscall trace |
| Connection pool pending | Pool metrics, acquire latency, downstream health | Destination-specific traces, limited socket inspection |
| Disk pressure | `df -h`, `df -i`, temp/log sizes | Identify file owner and retention before deleting |

## 30. Step-by-Step Investigation Workflow

1. Confirm incident scope, owner, timeline, and affected SLOs.
2. Review existing dashboards/alerts; identify the first resource dimension that changed.
3. Compare baseline with incident and recovery.
4. Take lightweight process/cgroup snapshots and record timestamps.
5. Define a specific hypothesis: CPU, heap, native memory, FD, threads, pool, disk, or downstream.
6. Choose the shortest Tier 2 capture that can answer the hypothesis.
7. Re-evaluate latency, error rate, headroom, and output size after the capture.
8. Escalate to Tier 3 only if prior evidence is insufficient and headroom/approval exist.
9. Mitigate by reducing admission/concurrency, shedding best-effort traffic, safely adding valid headroom, or failing over per the runbook.
10. Verify resource usage and SLO recovery; record which action changed the metrics.
11. Secure, transfer, and delete artifacts according to the retention policy.
12. Post-incident, add telemetry/automation to reduce reliance on heavy diagnostics next time.

Do not delay mitigation just to finish collecting a complete set of evidence. When a hard limit is about to be hit or critical requests can no longer be served, prioritize protecting the service according to the runbook.

## 31. Example: Heap Pressure and Allocation Spike

A JVM shows rapidly rising heap used, degraded p99 latency, and high GC frequency. A sound workflow:

1. Inspect existing heap used/committed/max, post-GC occupancy, and GC pauses.
2. Check allocation rate and request rate by workload class.
3. If post-GC occupancy is stable while allocation rate rises, suspect allocation churn; use a short JFR to locate allocation stacks.
4. If post-GC live set grows across multiple cycles under the same workload, check a heap histogram or consider a heap dump if disk/memory headroom suffices.
5. Correlate with deployments/cache growth/retention and request payloads.
6. Reduce concurrency/payloads or shed bulk traffic to lower allocation rate while investigating.

Do not trigger a full GC just to make the heap graph look cleaner; that alters the state you need to observe and can cause a pause.

## 32. Example: Native Memory or Cgroup Pressure

Heap used is stable, but container memory.current is close to memory.max:

1. Read process RSS and cgroup `memory.stat`/`memory.events`.
2. Check direct buffer metrics, thread count, and NMT if enabled.
3. If anonymous memory is rising, investigate direct/native allocations and thread stacks.
4. If file cache or a sidecar is rising, identify the owning process/volume.
5. Use `smaps_rollup` once if needed to distinguish anonymous vs. file-backed RSS.
6. Reduce streaming concurrency or buffer sizes if direct memory is growing.

A heap dump is usually not the first useful evidence for native/cgroup memory pressure.

## 33. Example: Thread Pool and Connection Pool Starvation

Request latency rises, CPU is low, executor active count hits max, and JDBC pending increases:

1. Check executor queue depth/age, active workers, and rejections.
2. Check JDBC active/idle/pending, acquire wait, and query duration.
3. Check downstream DB latency/errors and connection caps.
4. Take 2–3 thread dumps spaced a few seconds apart to see whether workers are in JDBC calls, locks, or other code.
5. Do not increase the thread pool before checking DB capacity; more workers can worsen DB overload.
6. Reduce admission/concurrency, enforce query/connection timeouts, and cancel stale work.

Thread dumps on every replica are unnecessary if metrics already isolate an affected group of instances.

## 34. Evidence Manifest and Chain of Custody

Each artifact should include minimal metadata:

| Field | Example |
|---|---|
| Incident ID | `INC-2026-042` |
| Service/instance | Service name, pod UID, container ID |
| Process | PID, process start time, JDK version |
| Capture time | UTC timestamp and duration |
| Tool/config | `jcmd Thread.print -l`, JFR settings, sampling interval |
| Scope | Single PID, single container, single cgroup, or single destination |
| Output size | Bytes/MiB and file count |
| Operator/owner | Responsible person or automation |
| Reason | Hypothesis/question the artifact answers |
| Retention | TTL, access group, and cleanup date |

Do not include credentials, tokens, or payloads in filenames/metadata. For artifacts that must be transferred to another team, keep checksums and log who accesses/transfers the artifact per security policy.

## 35. What Not to Do During Overload

- Do not run heap dumps or class histograms simultaneously across all replicas.
- Do not enable DEBUG/TRACE across the entire service indefinitely.
- Do not run `lsof`, `ss -tanp`, `smaps`, or `strace` repeatedly with unbounded output.
- Do not attach multiple profilers/tracers simultaneously.
- Do not force a Full GC just to inspect heap usage.
- Do not restart processes before gathering needed evidence, unless the runbook prioritizes immediate recovery.
- Do not increase `-Xmx`, thread pools, or connection pools without checking container/dependency headroom.
- Do not delete log/temp files via broad patterns without verifying owner and retention.
- Do not send heap/thread dumps to public or unprotected storage.
- Do not continue capturing if latency, error rate, disk, or memory worsens.

## 36. Testing Diagnostic Runbooks

Before using them in a real incident, rehearse on staging/canary:

1. Measure baseline overhead of metrics, thread dumps, and default/profile JFR.
2. Determine runtime duration and output size under realistic heap/thread counts.
3. Test under low CPU quota, heap pressure, and limited disk headroom.
4. Verify diagnostic commands work inside container/PID namespaces.
5. Verify user permissions for running `jcmd`/`jstack` and attach policies.
6. Test log/JFR/heap artifact rotation, encryption, access, and deletion.
7. Measure the impact of `lsof`, `smaps_rollup`, `strace`, and packet capture before adding them to the runbook.
8. Define stop conditions and fallbacks if a capture does not complete.
9. Rehearse escalation approval for Tier 3.
10. After testing, verify diagnostics leave no lingering recordings, temp files, or agents.

A good runbook specifies cost and stop conditions, not just a list of commands.

## 37. Pre-Capture Checklist

1. What specific question needs to be answered?
2. Is existing telemetry already sufficient?
3. Is this Tier 0, 1, 2, or 3?
4. Which resource will bear the cost: CPU, pauses, memory, disk, I/O, or network?
5. Does the process/container still have headroom?
6. What are the capture scope, duration, sampling rate, and output cap?
7. Does the filesystem have enough space/inodes and avoid risky tmpfs?
8. Who owns the capture and who will stop it if impact increases?
9. Could the artifact contain sensitive data; is storage secured?
10. Should mitigation occur before or in parallel with capture?
11. When is the capture considered sufficient and stopped?
12. What is the retention/cleanup plan?

## 38. Key Takeaways

- Diagnostics also consume CPU, memory, disk, I/O, network, and time of an overloaded process.
- Start from existing telemetry, then collect lightweight process/cgroup snapshots.
- Use tiered collection: metrics/proc first, short thread dumps/JFR next, heap dumps/profilers/strace/packet captures last.
- Every capture needs a specific question, scope, duration, output cap, owner, and stop condition.
- Compare baseline, incident, and recovery; a single snapshot is usually insufficient to prove a leak or saturation.
- Do not add heap, non-heap, direct buffers, RSS, and cgroup memory as independent quantities.
- A thread dump is a stack/state snapshot, not a CPU profile; take multiple spaced samples to observe progress.
- JFR can be useful with short recordings; profile settings usually cost more than default and require headroom evaluation.
- Heap dumps/class histograms can cause pauses, I/O, and disk pressure; run only with a clear hypothesis and artifact plan.
- NMT is only useful if enabled at JVM startup and does not cover all native allocations.
- Avoid diagnostic amplification: one tool, one process, short window, bounded output.
- Do not delay mitigation to collect every artifact; restore the service per the runbook when hard limits are near.
- Protect thread/heap/JFR artifacts because they may contain sensitive data.

Gathering evidence at an appropriate cost helps operations teams understand which resource is exhausting without turning investigation into a new source of overload. By starting from telemetry, escalating diagnostics by hypothesis, bounding captures, and stopping on time, the service retains enough headroom to keep serving while the incident is isolated and resolved.
