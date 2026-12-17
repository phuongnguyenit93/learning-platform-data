# Verifying Fixes with Soak Testing and Post-GC Trends

## Why One Successful Run Does Not Prove a Memory Leak Is Fixed

A fix may lower heap immediately after a restart while still retaining objects over time. A leak may surface only after many requests, repeated session creations/destructions, redeploys, reconnects, or when an error branch executes. Conversely, heap climbing during warm-up or as caches fill is not necessarily a leak. A single before-and-after snapshot is insufficient to distinguish these cases.

To verify a fix, run a sustained workload under repeatable conditions, observe memory after comparable GC cycles, track object and resource counts over time, and compare against a baseline or unfixed version. What matters is the trend of the **post-GC live set** and the ability to return to a steady plateau after load drops—not merely looking at peak heap while requests are in flight.

In runtime management, a leak fix is only trustworthy when the system handles a representative workload for long enough, queues and pools return to normal, post-GC memory stops climbing beyond valid bounded growth, and latency/GC/native/container metrics stay within operational thresholds.

## 1. Distinguishing Leaks from Valid Memory Growth Forms

### 1.1. What Is a Memory Leak in a Java Application?

In Java, GC reclaims objects no longer reachable from GC roots. A memory leak typically happens when the application holds references to objects longer than business requirements dictate, keeping them reachable despite no longer being useful.

For example, requests complete yet objects remain held by:

- A `static Map` or cache lacking bounds/eviction.
- Unregistered listeners, callbacks, or subscriptions.
- A `ThreadLocal` on a long-lived worker thread retaining request context.
- A queue holding expired tasks or payloads.
- Sessions, connection registries, or per-user maps failing to delete entries.
- Old classloaders retained by threads, static references, or libraries.
- Incomplete futures/callbacks still retaining object graphs.

### 1.2. Not Every Upward Trend Is a Leak

| Phenomenon | Common Signs | How to Distinguish |
|---|---|---|
| Warm-up | Heap/class/code cache rises then slows down | Monitor after JIT, class loading, and pool initialization stabilize |
| Cache filling | Cache entries/size climbs then hits limit | Confirm max size, TTL/eviction, and stable entry count |
| Allocation churn | High allocation rate, frequent GC, yet post-GC heap stays relatively flat | JFR allocation profiles and GC logs |
| Backlog | Heap climbs alongside queue depth and item age | Watch queue draining after load drops |
| Valid working set growth | Grows with active sessions/users/data | Measure by load and business scale; audit retention policy |
| Memory leak | Live set or retained resources grow across comparable cycles without valid bounds | Compare post-GC heap, object counts, dominators/reference chains, and workload cycles |
| Native allocator holding arenas | RSS does not drop right after tasks end | Correlate NMT, native allocator metrics, pool active/idle, and cgroups |

### 1.3. Leaks Usually Show as a Trend, Not a Single Value

A heap snapshot at 600 MiB does not indicate whether a leak exists. If post-GC heap holds steady around 600 MiB after warm-up, that may be a valid live set. If post-GC heap climbs 600 → 650 → 700 → 750 MiB across cycles with identical request counts and active users, investigate object retention.

Examine simultaneously:

- Heap used before and after GC.
- Old-generation occupancy or a collector-appropriate live-set indicator.
- Allocation rate and GC frequency/pauses.
- Object/entry counts by class or subsystem.
- Queue depth, session count, cache size, listener count, and active/idle pools.
- RSS/cgroup memory if a native/off-heap leak is suspected.

## 2. Designing a Repeatable Soak Test

A soak test is an extended load test to observe behavior over prolonged execution. A useful soak test controls workload, data, duration, concurrency, and system state.

### 2.1. Define a Hypothesis Before Running

Write a testable hypothesis, for example:

> After fixing listener retention, registered listener counts after each subscription create/destroy cycle will return to baseline; post-GC heap and listener object counts will no longer grow with cycle count.

Or:

> After fixing `ThreadLocal` cleanup, completed requests no longer retain request contexts on worker threads; post-GC live set stabilizes under steady load.

The hypothesis should specify:

- The subsystem or object/resource type suspected of leaking.
- The repeated action that triggers the leak.
- Metrics confirming the leak before the fix.
- Expected metrics after the fix.
- Required load conditions and test duration.

### 2.2. Use a Representative Workload and Fixed Data

Pick a production-like request mix, including success, error, timeout, cancel, reconnect, login/logout, or resource create/destroy paths if those paths relate to the leak. Hold steady:

- JDK version, GC, JVM flags, and container limits.
- Application and library versions.
- User/session counts, request rate, concurrency, and payload sizes.
- Input data or seeds so runs remain comparable.
- Cache, pool, queue, timeout, and retry settings.

Do not run one test with small payloads and compare it against another with large payloads. If multiple sizes must be tested, separate them into distinct documented profiles.

### 2.3. Phases of a Soak Test

```mermaid
flowchart TD
    A[Prepare environment and data] --> B[Start application]
    B --> C[Warm up JIT, class loading, pools, caches]
    C --> D[Capture post-warm-up baseline]
    D --> E[Run repeated workload at fixed load]
    E --> F[Drain queues and finish sessions/tasks]
    F --> G[Wait for comparable GC/reclamation cycle]
    G --> H[Measure post-GC heap, object counts, and resource counts]
    H --> I{Enough cycles/duration?}
    I -->|No| E
    I -->|Yes| J[Compare trends, baseline, and thresholds]
    J --> K[Pass / investigate / rollback]
```

One cycle might be: create sessions → process a set of requests → close sessions → drain tasks → confirm listeners/connections/queues have closed → measure post-GC state. For applications lacking clear cycle boundaries, split runtime into windows of comparable load and state.

### 2.4. Warm Up Before Taking the Baseline

Warm-up should be long enough for:

- JIT compilation of hot methods.
- Main class loading and proxy generation to stabilize.
- Connection pools, HTTP clients, buffer pools, and worker pools to reach target states.
- Business caches to reach representative baseline fill levels.
- Background threads and schedulers to be initialized.

Do not take a snapshot right after process startup as your primary baseline. If the application has caches that intentionally scale with tenant or user counts, warm up at representative scale and document that cache level.

## 3. Measuring Post-GC Memory Trends

### 3.1. Why Look After GC?

Pre-GC heap used includes newly allocated temporary objects not yet collected. A burst of requests can create many objects that GC reclaims once requests finish. Looking only at peak heap risks mistaking allocation bursts for leaks.

Post-GC heap is closer to live objects at measurement time. Under comparable workloads and application state, a continuously rising post-GC heap trend warrants investigation.

However, "after GC" is not a uniform instant across all collectors. G1 has young collections, concurrent marking, and mixed collections; ZGC/Shenandoah use concurrent reclamation; different collectors and JDK versions report occupancy differently. Keep the collector/configuration identical across comparison runs and pick an equivalent measurement milestone, such as after an old-generation reclamation cycle completes or after a defined settling period.

Do not call `System.gc()` after every cycle in production to force clean-looking numbers. Explicit GC may be disabled, handled differently by collectors, and alters the behavior being measured. In isolated test environments, diagnostic GC can be used if impact is understood and conditions are documented; final conclusions still must be verified under production-like settings.

### 3.2. Post-GC Heap and Live Set

Track heap used after comparable GC milestones. Example:

| Cycle | Peak Heap | Post-GC Heap | Active Sessions | Cache Entries | Registered Listeners |
|---:|---:|---:|---:|---:|---:|
| Baseline | 780 MiB | 420 MiB | 500 | 20,000 | 500 |
| 1 | 860 MiB | 425 MiB | 500 | 20,000 | 500 |
| 2 | 910 MiB | 427 MiB | 500 | 20,000 | 500 |
| 3 | 890 MiB | 426 MiB | 500 | 20,000 | 500 |
| 4 | 920 MiB | 428 MiB | 500 | 20,000 | 500 |

In this illustrative example, peak heap fluctuates with allocations while post-GC heap stabilizes around 425–428 MiB. Since listener counts also stay aligned with active sessions, neither metric shows leak signs.

If post-GC heap climbed 420, 455, 490, 525 MiB while sessions, caches, and workload stayed unchanged, that upward trend warrants investigation. Determine which classes grow and which reference chains hold the objects before concluding.

### 3.3. Growth Rate and Growth per Cycle

You can compute live-set delta between two cycles:

\[
\Delta H_k=H_{afterGC,k}-H_{afterGC,k-1}
\]

And estimate slope over time:

\[
s_H=\frac{H_{afterGC,last}-H_{afterGC,first}}{t_{last}-t_{first}}
\]

If the workload is measured in cycles or requests, compute retained bytes per cycle/request:

\[
r=\frac{H_{afterGC,last}-H_{afterGC,first}}{completedOperations}
\]

This is a screening indicator, not standalone proof of a leak. Account for GC variance, cache warm-up, active session counts, legitimately retained business data, and measurement noise. Use multiple data points, trend lines, and sufficiently long windows rather than comparing just two snapshots.

### 3.4. Comparing Equivalent Business States

Post-GC heap can legitimately grow if active users, cache entries, or stored data increase. For accurate comparisons, normalize by business state:

- Same active session/user count.
- Same cache entry count or working set.
- Same running task count and drained queues.
- Same expected subscription/listener count.
- Same borrowed connection leases.

If exact state parity is impossible, record those variables and account for corresponding growth. Do not call a larger live set a leak solely because it exceeds baseline when the system legitimately holds more data.

## 4. Before/After Fix Testing

### 4.1. Using a Control Baseline

When possible, run two builds:

- **Control**: the pre-fix build or a build reproducing the leak.
- **Candidate**: the build with the fix applied.

Run identical JDK, JVM flags, container limits, data, request mix, concurrency, and duration. If control climbs while candidate stabilizes under identical conditions, the evidence is far stronger than observing candidate once alone.

If running the old version is unsafe, use a leak-reproducing workload in an isolated environment or build a test harness focused on the fixed lifecycle. Document limitations when a direct control is unavailable.

### 4.2. Repeating Many Lifecycle Cycles

Leaks often tie to a create/destroy action. Repeat that action many times:

- Create and close requests/sessions.
- Register then unregister listeners.
- Create then cancel/complete futures.
- Open then close files/sockets/connections.
- Create then shut down executors or schedulers.
- Load then unload plugins/classloaders.
- Create then dispose subscriptions/streams.

After each cycle, confirm live resource counts match expected levels. For instance, if each cycle creates 100 subscriptions and closes them all, listener count must return to baseline after callback completion and cleanup finish.

### 4.3. Testing Error Paths

Do not run only happy paths. Cleanup fixes must be tested against:

- Mid-processing exceptions.
- Timeouts waiting on dependencies.
- Cancellation before task start and during task execution.
- Executor rejections when queues are full.
- Connection resets or truncated response body reads.
- Retries and shutdown while requests are in flight.
- Partial initialization where early resources succeed and later steps fail.

Many leaks occur solely on error paths because cleanup sits after code that can throw. Soak tests should include controlled fault injection if those errors occur in production workloads.

## 5. Using Heap Dumps to Verify Object Retention

### 5.1. When Is a Heap Dump Needed?

If post-GC heap climbs across cycles, capture heap dumps at comparable milestones, such as post-warm-up and once the upward trend is clear. A heap dump answers:

- Which classes consume the most shallow/retained heap?
- Which classes grow in instance count across snapshots?
- Which objects retain entire large object graphs?
- Which reference chains link suspect objects to GC roots?
- Which collections, static fields, thread locals, listener registries, or queues hold the objects?

Heap dumps can be very large, generate heavy I/O, and consume disk space; capturing a dump can impact latency or pause the application depending on the JVM/tool. Capture only in evaluated environments and windows, ensuring adequate storage and access controls for dump files.

### 5.2. Class Histograms

`jcmd` can capture class histograms showing instance counts and total shallow bytes by class:

```bash
jcmd <pid> GC.class_histogram
```

Histograms help screen abnormally growing classes, though they do not show full retained sizes or reference chains. A class with many instances is not necessarily a leak if the count matches load or valid caches.

`GC.class_histogram` is high-impact and may require a full GC depending on options/JDK. Check `jcmd <pid> help GC.class_histogram` on the exact JDK, avoid running it continuously in production, and record that the command can alter the heap state being measured.

### 5.3. Heap Dumps and Dominator Trees

Heap dumps can be captured in a controlled environment:

```bash
jcmd <pid> GC.heap_dump /path/to/heap-after-cycle.hprof
```

Open the file in Eclipse Memory Analyzer (MAT), VisualVM, or an equivalent tool. Inspect:

- **Dominator tree**: which objects dominate and retain large amounts of heap.
- **Retained size**: how much heap could be freed if that object were no longer retained.
- **Path to GC roots**: reference chains keeping objects reachable.
- **Histogram**: instance counts and shallow size by class.
- **Leak suspects**: object groups showing abnormal retention signs for further investigation.

Shallow size is the size of the object itself; retained size includes objects held exclusively through it in the reference graph as analyzed by the tool. When hunting leaks, retained size and paths to GC roots are usually more valuable than looking solely at the largest individual object.

`GC.heap_dump` is high-impact and may require a full GC by default before dumping; the `-all` option changes the scope of recorded objects. Check `jcmd <pid> help GC.heap_dump` on the exact JDK, account for pauses and file size, and document options used so snapshots stay comparable.

### 5.4. Comparing Two Heap Dumps

When comparing before- and after-fix snapshots:

1. Take a snapshot after warm-up in the same business state.
2. Run the same number of lifecycle cycles or amount of work.
3. Drain queues and wait for an equivalent GC/reclamation milestone.
4. Take the second snapshot.
5. Compare instance counts, retained sizes, and reference chains of suspect classes.
6. Confirm old objects disappeared or counts returned to valid levels.

If class counts drop while retained size still climbs, remaining instances may hold larger graphs. If instance counts rise while each instance is small and tracks active users/sessions, evaluate against business scale.

## 6. Using JFR and GC Logs in Soak Tests

### 6.1. JFR Allocations and Old Object Samples

Java Flight Recorder can capture allocations, GC, threads, class loading, and long-lived object events depending on JDK/settings. JFR helps determine:

- Which methods create many objects.
- How allocation rates change over time.
- Which classes are allocated frequently.
- Which threads stay active or blocked.
- Which sampled objects live long and may warrant reference-path inspection.

Old Object Sample can help spot long-lived objects, though it is sampled data and depends on settings/JDK. Do not treat a single sample as complete proof; combine with heap dumps to confirm dominators and GC roots.

Example starting a timed JFR recording:

```bash
jcmd <pid> JFR.start name=memory-soak settings=profile duration=30m filename=/path/to/memory-soak.jfr
```

Exact syntax and options depend on the JDK. Profile settings add overhead; for long soak tests, select recording duration, events, and sampling carefully so the tool does not materially alter the workload.

### 6.2. GC Logs

On modern JDKs, enable unified logging:

```bash
-Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags
```

Monitor:

- GC frequency and pause durations.
- Heap occupancy after reclamation cycles.
- Old-generation occupancy or concurrent cycle milestones per collector.
- Promotion and allocation pressure.
- Humongous allocations or evacuation failures for collectors with those concepts.
- Full GCs and their trigger causes if any occur.

Do not compare raw "after GC" numbers across different collectors without understanding metric semantics. Within a single verification run, keep JDK/GC/flags constant so reclamation behavior changes do not confound conclusions.

## 7. Verifying Off-Heap Leaks

A fix can resolve a heap leak while leaving native or OS resource leaks intact. Soak tests should include metrics for runtime module resources.

| Resource | Metrics to Track | Signs Requiring Investigation |
|---|---|---|
| Direct buffers | `BufferPool` count/capacity/used | Capacity or buffer count grows across cycles despite returned leases |
| Native allocations | NMT summary/diff, allocator metrics, RSS | Native committed/RSS climbs without explanation from workload or pools |
| Threads | JVM live/peak threads, process thread count | Thread count climbs after each service/task create/destroy cycle |
| File descriptors | `/proc/<pid>/fd` count, open/close metrics | FD count grows continuously or fails to drop after requests |
| Sockets | Socket count/state, connection metrics | Abnormal growth in `TIME_WAIT`/`ESTABLISHED` or unclosed connections |
| Connection pools | Active/idle/pending, acquisition timeouts | Active leases fail to return to baseline after requests end |
| Queues | Depth, oldest age, queued payload bytes | Queues fail to drain after load subsides |
| Caches | Entry count, estimated size, eviction | Caches exceed limits or lack eviction |
| Classloaders | Loaded/unloaded classes, metaspace, classloader count if available | Repeated redeploys leave old classloaders reachable |

### 7.1. NMT and RSS

If post-GC heap is steady while RSS/cgroup grows, enable Native Memory Tracking at JVM startup and compare baseline/diff. NMT tracks several HotSpot-managed native groups but does not cover every third-party native library allocation.

Also cross-check `BufferPoolMXBean`, thread count, `/proc/<pid>/smaps_rollup`, and cgroup `memory.current`/`memory.stat`. Do not use `RSS - heap used` as exact native memory.

### 7.2. File Descriptors and Sockets

On Linux, you can count open descriptors:

```bash
ls /proc/<pid>/fd | wc -l
```

Sample across multiple cycles. If FDs climb with completed requests, check streams, sockets, file channels, and error paths. For sockets, combine `ss -tanp` or network metrics to check states and owning processes; do not conclude a leak from socket counts at one point in time since connection pools/keep-alive legitimately retain sockets.

## 8. Defining Fix Acceptance Criteria

Do not set arbitrary criteria like "heap must drop by 30%" without basis. Criteria must tie directly to the fixed leak behavior and service SLOs.

### 8.1. Post-GC Trend Criteria

Reference criteria:

- After warm-up, post-GC heap fluctuates around a plateau when load and business state remain steady.
- Live-set slope across comparable cycles stays within the noise band established by baseline/control.
- Suspect class instance counts do not climb with completed cycle counts.
- Retained size and reference chains of suspect objects no longer exhibit unintended retention paths.
- Cache/session/listener/queue counts return to expected levels after cleanup.

Do not require heap to return to the exact same byte after every cycle. GC, allocators, and caches introduce variance; establish acceptable bands from multi-run data.

### 8.2. Operational Criteria

Beyond memory, verify:

- Throughput does not degrade noticeably at equivalent load.
- p95/p99 latency and error rates meet targets.
- GC pauses/frequency remain within acceptable limits.
- CPU usage and throttling stay stable.
- Direct memory/RSS/cgroup retain appropriate headroom.
- Connection pools, file descriptors, and thread counts do not grow unboundedly.
- Queues drain after bursts and after stopping producers.
- No tasks, callbacks, or resource leases hang after shutdown.

### 8.3. Choosing Test Duration

Duration must match expected leak rate. If a leak adds 1 KiB per request, run enough requests to exceed measurement noise. If a leak only happens on redeploy, repeat multiple redeploy rounds. If a leak surfaces after a day, a 30-minute test is insufficient.

A test should cover:

- Warm-up.
- Multiple workload/lifecycle cycles.
- Steady-state duration.
- At least one ramp-down/drain phase.
- Post-load cleanup/reclamation observation time.

## 9. Example: Verifying a Listener Leak Fix

Suppose a service registered a listener per subscription and previously forgot to unregister when subscriptions ended. Post-GC heap grew with total subscriptions created even though active subscriptions stayed constant.

### 9.1. Hypothesis and Metrics

- Before fix: registered listener count climbed with total subscriptions created.
- After fix: listener count returns to active subscription count after each cycle.
- Post-GC heap and listener/subscription retained size do not scale linearly with cycle count.
- No reference paths remain from registries or static collections to closed subscriptions.

### 9.2. Workload

1. Warm up the service with 500 active subscriptions.
2. Repeat 100 cycles; each cycle creates 100 extra subscriptions, emits events, then closes all newly created subscriptions.
3. Keep baseline active subscriptions at 500.
4. Drain event queues and wait for callbacks to finish.
5. Collect listener counts, post-GC heap, class histograms, and queue/cache metrics.
6. Run the exact same workload on control and candidate if possible.

### 9.3. Illustrative Results

| Milestone | Total Created Subscriptions | Active Subscriptions | Registered Listeners | Post-GC Heap |
|---|---:|---:|---:|---:|
| Baseline | 500 | 500 | 500 | 420 MiB |
| 20 cycles | 2,500 | 500 | 500 | 424 MiB |
| 40 cycles | 4,500 | 500 | 500 | 423 MiB |
| 60 cycles | 6,500 | 500 | 500 | 426 MiB |
| 80 cycles | 8,500 | 500 | 500 | 425 MiB |
| 100 cycles | 10,500 | 500 | 500 | 424 MiB |

These figures merely illustrate how to read results. Listener count tracks active subscriptions, while post-GC heap fluctuates within a narrow band instead of climbing with total created subscriptions. To confirm fully, still inspect heap dumps/reference chains and run long enough under production-like workloads.

## 10. Sources of Soak Test Bias

| Bias | Consequence | Control Measure |
|---|---|---|
| Capturing baseline before warm-up | Mistakes JIT/class loading/pool growth for leaks | Warm up before measuring baseline |
| Looking only at peak heap | Mistakes allocation bursts for retained objects | Track post-GC heap and live-set trends |
| Calling `System.gc()` repeatedly | Alters GC behavior and latency | Use natural/equivalent GC milestones; document diagnostic GC if used |
| Differing before/after workloads | Results incomparable | Fix request mix, payloads, and concurrency |
| Differing session/cache counts | Valid live-set growth mistaken for leaks | Normalize business state |
| Test too short | Misses slow leaks | Size duration to leak trigger/cycle |
| Testing happy path only | Misses leaks on exception/cancel/reject | Add controlled fault injection |
| Measuring heap only | Misses direct/native/FD/socket/thread leaks | Measure across multiple resource layers |
| RSS not dropping immediately | Mistakes allocator/pool retention for leaks | Distinguish active, idle, reusable, and retained |
| Taking only two snapshots | Misses fluctuations and slope | Collect time series across multiple cycles |
| Heap dumps in mismatched states | Dominators/retained size hard to compare | Capture at identical workload and GC phases |
| Ignoring profiler overhead | Results skewed by tooling | Document settings and compare runs with/without profiling |

## 11. End-to-End Fix Verification Workflow

1. **Describe the leak**: identify the object/resource, expected owner, and lifecycle path causing retention.
2. **Build reproduction**: write a repeatable create/destroy workload runnable at steady load.
3. **Record control**: if safe, run the unfixed build to confirm upward trends or growing resource counts.
4. **Warm up candidate**: let JIT, class loading, pools, and caches stabilize.
5. **Capture baseline**: post-GC heap, class histogram, JFR, NMT/JMX, resource counts, and cgroup/process metrics.
6. **Run soak test**: repeat many cycles at fixed concurrency/request mix; include relevant error paths.
7. **Drain and measure post-GC**: finish sessions/tasks, drain queues, wait for an equivalent reclamation milestone, and take multiple snapshots.
8. **Compare trends**: check live-set slope, instance counts, retained size, resource counts, and operational metrics.
9. **Analyze heap dumps/JFR**: confirm objects are no longer held by unintended reference chains.
10. **Check native/resource leaks**: direct buffers, NMT, RSS/PSS, cgroups, FDs, sockets, threads, and pools.
11. **Run mixed/burst load**: check p99, GC, queue draining, and post-burst recovery.
12. **Accept or roll back**: accept only when trends stay within bounds, resources clean up, and SLOs do not regress.

## 12. Checklist to Conclude a Fix Is Effective

- [ ] Clearly identified the object/resource type and leaking lifecycle.
- [ ] Test workload reproduces pre-fix behavior or provides a reliable reproduction.
- [ ] Control/candidate conditions match on JDK, GC, flags, load, and data.
- [ ] Warmed up before capturing baseline.
- [ ] Ran enough cycles and duration for the expected leak rate.
- [ ] Post-GC heap/live-set trend no longer climbs outside the defined noise band.
- [ ] Class histograms and retained size of suspect objects do not climb across cycles.
- [ ] Reference chains to GC roots no longer hold expired-lifecycle objects.
- [ ] Cache, listener, session, queue, pool, and resource counts return to expected levels.
- [ ] Tested exception, timeout, cancellation, rejection, and shutdown paths.
- [ ] Native/RSS/cgroup/FD/socket/thread metrics show no abnormal upward trends.
- [ ] Throughput, p95/p99, GC pauses, CPU, and error rates still meet targets.
- [ ] Verified post-load drain/reclamation and prepared a rollback plan if trends return.

## Conclusion

Verifying a memory leak fix requires sustained testing and trend comparisons across comparable states. Warm up before capturing a baseline; run repeatable workloads covering both success and failure paths; drain queues/sessions/tasks; then monitor heap across comparable GC cycles, instance counts, retained size, and reference chains. A stable post-warm-up live set is far more trustworthy than lower peak heap in a single run.

Do not watch heap alone. Monitor direct buffers, native memory, threads, file descriptors, sockets, connection pools, and cgroups to catch off-heap leaks. Accept a fix only when memory trends stay within defined bounds, resources return to expected levels, the system recovers after bursts, and latency/throughput/GC meet targets. Soak testing, heap dumps/JFR, and lifecycle metrics must reinforce one another for an evidence-based conclusion.
