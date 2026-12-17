# Trade-Offs When Switching Collectors and Re-Measuring on Representative Load

Switching Garbage Collectors (GCs) can alter how the JVM uses CPU, heap, native memory, and application pause time. One collector may shorten pauses while spending more CPU on concurrent work; another may reach higher throughput while producing longer stop-the-world pauses. Consequently, there is no single best collector for every workload.

Any decision to switch collectors must begin from a clear problem to solve and end with measurements under representative load. If the goal is cutting p99 latency, measure latency and pause distributions. If the goal is speeding up a batch job, measure throughput and completion time. If the goal is shrinking footprint, measure heap, native memory, and RSS. Looking at one figure such as total GC time or GC count is insufficient.

This lesson belongs to the Garbage Collectors section of the `RUNTIME_JVM_RUNTIME` module. It focuses on trade-offs when changing collectors, designing fair experiments, reading metrics, and rolling out changes in a controlled manner.

## Objectives

After this lesson, you will be able to:

- Explain why switching collectors alters pauses, throughput, CPU, and footprint.
- Compare the design orientations of Serial, Parallel, G1, ZGC, and Shenandoah.
- Identify the actual problem before changing collectors.
- Design test loads representative of production traffic, data, and allocation behavior.
- Stabilize test conditions so comparisons are meaningful.
- Collect GC logs, JFR, heap, CPU, latency, and error metrics.
- Analyze results against SLAs and operational goals.
- Run canary rollouts, monitor, and roll back when changes miss requirements.

## 1. Why Is Switching Collectors a Decision with Trade-Offs?

A collector determines how the JVM locates live objects, reclaims memory, moves objects, coordinates with application threads, and consumes CPU. Switching collectors can change:

- Frequency and duration of stop-the-world pauses.
- Share of GC work running concurrently with the application.
- GC worker count and CPU contention.
- Heap headroom needed for allocation or object relocation.
- Allocation behavior and cross-generation promotion, depending on collector.
- Overhead from reference processing, barriers, and pointer updates.
- Sizes and names of memory pools published by the JVM.
- Tuning flags, logs, JMX metrics, and dashboards requiring monitoring.

For example, switching from Parallel GC to a low-pause collector can shrink application pause times, yet the new collector may burn more CPU in concurrent phases. If the container is already CPU-constrained, that extra GC CPU competes directly with request processing.

Conversely, switching from G1 to Parallel GC can boost batch-job throughput, yet an old/full collection may produce a longer pause. If a batch job has no per-request latency SLA, that trade-off may be acceptable; for an interactive API, it may not.

### 1.1. No Single Metric Represents GC Performance

| Goal | Metrics to Observe |
|---|---|
| Serve requests quickly | p50, p95, p99, p99.9 latency and timeouts |
| Complete more work | Throughput, records/second, requests/second, job completion time |
| Reduce GC disruption | Pause distribution, longest pause, pause frequency |
| Reduce CPU | Process CPU, GC CPU, CPU throttling |
| Reduce memory | Heap committed/used, native memory, RSS, container memory |
| Long-term stability | Error rate, queue depth, allocation rate, live set, and GC trends |

A collector can excel on one goal while regressing on another. Identify which goals are hard SLA requirements and which are secondary constraints.

## 2. Collectors and Their Trade-Off Profiles

The descriptions below are general guidance. Actual behavior depends on JDK, vendor, collector version, architecture, heap size, workload, and configuration.

### 2.1. Serial GC

Serial GC uses one GC worker for main collection phases and typically relies on stop-the-world pauses. Its strengths are simplicity, low overhead, and suitability for small apps, small heaps, or low-CPU environments.

Trade-offs:

- Little CPU spent on GC coordination, keeping baseline overhead low.
- On multi-core machines, collections can drag because work is not split across workers.
- Pauses can lengthen as heap or live set grows.
- Unsuitable for workloads processing many objects in large heaps across many CPUs.

Serial GC remains a sensible choice for small tools, simple jobs, or resource-constrained environments. Do not dismiss it solely because of the name "Serial."

### 2.2. Parallel GC

Parallel GC uses multiple GC workers to execute stop-the-world collection phases. It generally targets throughput and fits batch jobs or workloads able to tolerate longer pauses.

Trade-offs:

- Uses multiple CPUs to finish total GC work faster.
- Can achieve strong throughput on matching workloads.
- STW pauses still block the application during collection phases.
- Multiple GC workers can contend for CPU with the application or hit CPU quota limits.

Parallel GC is worth testing when total completion time or operations per second outweighs very low tail latency.

### 2.3. G1 GC

G1 divides the heap into regions and collects selected collection sets. It mixes stop-the-world phases with concurrent phases and follows a pause-goal-oriented policy.

Trade-offs:

- Balances throughput and pauses across many general server workloads.
- Can choose regions rich in dead objects for efficient reclamation.
- Incurs concurrent work and overhead managing regions and remembered sets.
- Its pause goal is a policy target, not a hard real-time guarantee.
- Workloads with large live sets, unusual allocation patterns, or humongous objects may require dedicated analysis.

G1 is often a reasonable starting point for server workloads on many modern HotSpot builds, though checking defaults and measuring on the exact JDK remains necessary.

### 2.4. ZGC

ZGC is designed to keep pauses very short by doing most collection work concurrently. Depending on JDK version, ZGC has differing generational modes or traits.

Trade-offs:

- Can reduce GC pauses and GC-induced tail latency on suitable workloads.
- Requires CPU for concurrent phases while the application keeps running.
- May require heap headroom for the collector to relocate and manage objects.
- Effectiveness depends on JDK, architecture, allocation rate, and memory pressure.
- Does not eliminate latency caused by lock contention, I/O, scheduler delays, or downstream dependencies.

ZGC is worth evaluating when GC pauses are a clear bottleneck and sufficient CPU/memory headroom exists. Check support and flags on your exact JDK.

### 2.5. Shenandoah

Shenandoah also targets low pauses by executing substantial collection and object-relocation work concurrently.

Trade-offs:

- Can cut pauses for latency-sensitive workloads.
- Consumes CPU for concurrent work and barriers.
- Requires evaluating heap usage, CPU, and behavior under memory pressure.
- Support availability depends on vendor build, JDK, and platform.

Not every JDK build includes Shenandoah. Verify collector availability in the deployment runtime.

### 2.6. Directional Comparison Table

| Collector | Primary Goal | Key Trade-Offs | Workloads Worth Testing |
|---|---|---|---|
| Serial | Simplicity, low overhead | STW pauses can grow on large heaps | Small apps, low CPU |
| Parallel | Throughput | STW pauses and multi-worker CPU use | Batch, throughput-oriented |
| G1 | Pause/throughput balance | Region management and concurrent work | General server workloads |
| ZGC | Low pauses | Concurrent CPU, heap headroom, version constraints | Latency-sensitive services, large heaps |
| Shenandoah | Low pauses | Concurrent CPU, barriers, and build support | Latency-sensitive services when supported by runtime |

This table is not a ranking. A collector is better only when results on your actual workload satisfy system goals and constraints.

## 3. Identify the Problem Before Switching Collectors

Do not switch collectors simply because GC logs look busy or an article praised another collector. First characterize the symptom and verify it is GC-related.

### 3.1. Long Pauses

If latency spikes coincide with stop-the-world pauses, inspect:

- Collection type producing the pause.
- Pause duration and distribution.
- Heap occupancy before/after collection.
- Live object volume and relocated/copied volume.
- CPU quota and GC worker count.

If latency spikes do not coincide with pauses, the cause may lie in locks, I/O, thread scheduling, network, or downstream calls.

### 3.2. High GC CPU

If process CPU is high, determine whether CPU is burned by application code or GC. Concurrent collectors can reduce pauses yet consume more background CPU. Parallel collectors can use many workers during pauses.

Correlate process CPU, GC logs, JFR, and CPU throttling. Do not inspect machine-wide total CPU alone.

### 3.3. Low Throughput

Low throughput can result from:

- High GC time.
- Excessive allocation rate.
- Large live set with many objects to scan/copy.
- CPU throttling.
- Slow downstream services or exhausted connection pools.
- Lock contention or queueing.

Switch collectors only when evidence shows GC is a major factor limiting throughput.

### 3.4. High Memory Footprint

A collector can alter heap occupancy, committed heap, and headroom requirements. Yet high RSS does not automatically imply a heap leak. Separate:

- Used and committed heap.
- Metaspace.
- Code cache.
- Thread stacks.
- Direct buffers and native allocations.
- Native memory of the JVM and libraries.

If the goal is cutting memory footprint, measure both heap and native memory. A low-pause collector may require extra headroom or free space to operate efficiently.

## 4. What Is Representative Load?

A GC measurement is valid only if the test load captures key production behaviors. "Representative load" means more than sending the same requests per second.

Characteristics to reproduce:

- Request mix: proportions of endpoints or task types.
- Payloads and data sizes.
- Object lifetime distribution: very short-lived, medium-lived, and long-lived objects.
- Allocation rate and object size distribution.
- Cache hit/miss ratios and hot/cold data mixes.
- Concurrency, burstiness, and I/O wait times.
- Error, retry, timeout, and cancellation rates.
- Data growth and live-set evolution over time.
- Batch sizes, transaction sizes, and access patterns.

A benchmark looping over one tiny request can generate a completely different allocation pattern than production. That result is insufficient to pick a collector for a live service.

### 4.1. Reproduce Both Average and Peak Load

Testing only at average load can miss GC pressure triggered by traffic bursts. Testing only at peak load can overlook footprint and operational efficiency in steady state.

Include at least these scenarios:

1. Representative normal load.
2. High load within SLA limits.
3. Bursts or spikes if production experiences them.
4. Soak tests long enough to observe multiple GC cycles and live-set shifts.

If the service sees hourly load curves, simulate ramp-up and ramp-down cycles instead of a single flat load level.

### 4.2. Keep Data and Application State Consistent

Collectors can react differently when caches are cold versus warm. Warm-up must heat the application identically across trials. Datasets, dataset sizes, and cache states should be reset or normalized between runs.

If one run hits a warm database cache and another hits a cold cache, latency differences can easily be misattributed to GC.

## 5. Designing a Fair Comparison

To isolate whether the collector makes a difference, vary the collector as the primary experimental variable and hold everything else as constant as possible.

### 5.1. Stabilize the Environment

Factors to keep fixed:

- Same JDK vendor, version, and patch level.
- Same CPU architecture and machine class.
- Same container image or OS.
- Same CPU quota, memory limit, and cgroup configuration.
- Same `Xms`, `Xmx`, or equivalent heap policy.
- Same application build, libraries, and application configuration.
- Same dataset, request mix, concurrency, and test duration.
- Same logging/monitoring overhead.

If comparing two JDKs, treat that as a separate experiment variable. Never upgrade the JDK, change the collector, and resize the heap simultaneously and credit all changes to the collector.

### 5.2. Confirm the Collector Is Actually Active

Before each run:

1. Record the command line.
2. Check runtime flags.
3. Read the GC initialization log.
4. Cross-check `GarbageCollectorMXBean` if available.
5. Store JDK version and collector name alongside trial results.

A flag can be ignored, unsupported, or overridden elsewhere. Never confirm a collector solely from the intended config file.

### 5.3. Use a Fresh Process for Every Trial

A JVM accumulates JIT profiles, code cache, heap state, and application caches over its lifetime. Launch a fresh process for each benchmark run so later trials are not skewed by earlier JIT or heap state.

Alternate or repeat collector testing order to reduce bias from CPU thermals, host load, and environmental variance. A single run is never enough for conclusions.

### 5.4. Warm-Up and Measurement

Separate clearly:

- Startup: process launch and class loading time.
- Warm-up: phase where JIT and application caches reach a representative state.
- Measurement: phase where comparison metrics are collected.
- Soak: extended phase detecting retention trends, memory pressure, or rare pauses.

If startup latency matters to your goals, measure startup explicitly. Do not omit startup from reports and conclude a collector has no startup overhead.

## 6. Metrics to Collect

A sound collector comparison combines application, GC, and system metrics.

### 6.1. Application Metrics

- Throughput: requests/second, records/second, or job completion time.
- Latency p50, p95, p99, p99.9, and maximum.
- Error rate, timeouts, retries, and cancellations.
- Queue depth and queue wait time.
- In-flight requests and actual concurrency.

For interactive services, p99/p99.9 usually matter more than mean latency. A collector with a good mean yet poor tail latency can still break the SLA.

### 6.2. GC Metrics

- Counts of young, mixed, concurrent, and full collections depending on collector.
- Pause count and pause duration distribution.
- Total STW time.
- Total concurrent GC time.
- Heap occupancy before/after collection.
- Allocation rate.
- Promotion rate or generation metrics where provided by the collector.
- Live set across collection cycles.
- Reference processing and humongous allocations where relevant.

Do not compare event names across collectors directly if their semantics differ. For example, young collection count in one collector does not necessarily equate to the corresponding collection count in another.

### 6.3. System Metrics

- Process and container CPU utilization.
- GC CPU time where separable.
- CPU throttling and run queue depth.
- RSS and container memory usage.
- Committed/used/max heap.
- Native memory, direct buffers, and thread count.
- Disk/network I/O if the workload depends on downstream services.

A collector with low pauses that pushes CPU near saturation can slow down request processing even without long application stops.

## 7. Gathering Evidence from GC Logs and JFR

### 7.1. Enabling GC Logs on JDK 9+

On HotSpot JDK 9 and later:

~~~bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar application.jar
~~~

This log captures collection types, pauses, heap changes, and safepoints. Add tags/detail suited to your questions, while noting overly verbose logging adds overhead and disk footprint.

On HotSpot JDK 8, unified logging is unavailable. Use options such as:

~~~bash
java -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:gc.log -jar application.jar
~~~

JDK 8 log formats differ from JDK 9+, so parsers and dashboards must match.

### 7.2. Using JFR

JFR aligns GC with allocation, CPU, threads, locks, and application activity on a single timeline. On HotSpot with JFR:

~~~bash
jcmd <pid> JFR.start name=gc-comparison settings=profile duration=10m filename=gc-comparison.jfr
~~~

Open recordings in JDK Mission Control. Available events and detail depend on JDK and recording settings. Verify the recording actually captures the events needed for analysis.

### 7.3. Using `jcmd` and MXBeans

On HotSpot processes:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
~~~

Inside the application, `GarbageCollectorMXBean` provides collection count/time and memory pool names. Capture before/after snapshots to compute deltas rather than relying solely on cumulative totals since JVM launch.

## 8. Process for Testing Each Collector

~~~text
Define SLA and symptoms
          |
          v
Capture baseline on current collector
          |
          v
Standardize JDK, heap, CPU, memory, and workload
          |
          v
Pick one candidate collector
          |
          v
Launch fresh JVM + verify collector
          |
          v
Warm up under representative scenario
          |
          v
Measure normal / peak / burst / soak loads
          |
          v
Collect app + GC + system metrics
          |
          v
Repeat and compare against SLA
          |
          v
Controlled canary rollout
          |
          v
Keep configuration or roll back
~~~

### 8.1. Step 1: Record Baseline

The baseline reflects the current collector under representative conditions. Record:

- JDK, vendor, version, and command line.
- Active collector.
- Heap and CPU/memory limits.
- Throughput, latency percentiles, and error rate.
- GC pause distribution, GC time, and allocation rate.
- RSS, CPU, and queue depth.

Without a baseline, it is impossible to tell whether a new collector is better or merely reacting to different load or environment conditions.

### 8.2. Step 2: Pick a Candidate with a Clear Rationale

Examples:

- STW pauses push p99 over SLA: test a low-pause collector.
- Batch throughput is low and pauses are not an issue: test Parallel GC.
- Small heap and simple app: check Serial GC.
- G1 is stable: switch only if backed by concrete symptoms and a hypothesis.

Every candidate needs a measurable hypothesis, such as "p99 drops by at least 20% while throughput drops by no more than 5% and RSS stays within memory limits."

### 8.3. Step 3: Change Only the Collector First

In the initial comparison, hold JDK, heap, and workload constant and change only the collector flag. Only afterward test collector-specific tuning if results show opportunity for improvement.

Changing the collector alongside `Xmx`, GC worker count, heap region size, or pause goal hides which change caused the difference.

### 8.4. Step 4: Run Multiple Iterations

Run each collector multiple times in fresh JVMs. Record medians and distributions across trials. If results fluctuate widely, hunt down noise sources before drawing conclusions.

### 8.5. Step 5: Run Long Enough

A brief test may capture only a few young GCs and miss old/mixed/full collections or cumulative memory pressure. Run duration must allow:

- JIT to reach a representative state.
- Application caches to warm up.
- Multiple GC cycles to occur.
- Live set and promotion to stabilize or reveal trends.
- Bursts and peak loads to play out if present in production.

## 9. Interpreting Results and Decision Examples

### 9.1. Pauses Drop Yet Throughput Drops Too

Suppose a new collector cuts p99 latency by 25%, while throughput falls by 8% and CPU climbs noticeably. Check whether the SLA prioritizes p99 or throughput. If remaining throughput still meets capacity and CPU has headroom, the change may be acceptable. If the system already runs near CPU saturation, lower throughput can back up queues and worsen latency again.

### 9.2. Throughput Rises Yet p99 Worsens

The new collector may reduce total GC time while producing several long pauses. For a batch job, completion time may improve. For an API with a p99 SLA, this likely fails acceptance criteria.

### 9.3. Pauses Are Low Yet RSS Climbs

A low-pause collector may demand extra heap headroom or native structures. With tight container memory limits, higher RSS raises OOM risk. Evaluate committed heap, native memory, and memory limits together—not used heap alone.

### 9.4. GC Time Drops Yet Latency Stays Unchanged

GC may not be the main bottleneck. Request latency may be governed by network, database, locks, queues, or application CPU. Switching collectors again is unlikely to help.

### 9.5. Average Looks Good Yet Tail Latency Is Poor

Averages mask rare, long pauses. Inspect p99/p99.9, longest pause, timeouts, and correlation with GC events. For latency-sensitive systems, treat tail metrics as hard acceptance gates.

## 10. Do Not Confuse GC Pauses with Every Latency Spike

A slow request is not necessarily caused by GC. Other causes include:

- Threads `BLOCKED` on monitors or waiting for locks.
- Pinned virtual threads or carrier starvation.
- Exhausted thread pools causing request queueing.
- Slow database or HTTP downstreams.
- DNS, TLS handshakes, or network retransmissions.
- CPU throttling or noisy neighbors.
- JIT compilation, deoptimization, or class loading.
- I/O, page faults, or storage latency.

To test correlation, line up request latency timestamps with GC logs, safepoint logs, JFR, and system metrics. If spikes happen outside pauses, broaden investigation to threads, network, and downstreams.

## 11. Secondary Changes After Switching Collectors

### 11.1. JVM Flags

Some flags apply only to specific collectors. For example, G1 region or pause-goal flags do not apply to Serial GC. Older flags may be deprecated, ignored, or removed in newer JDKs.

Check:

- Whether flags are accepted by the runtime or trigger ignored warnings.
- Effective values after ergonomics.
- GC worker counts and heap sizing.
- Whether logging options remain valid for the JDK.

### 11.2. Dashboards and Alerts

`GarbageCollectorMXBean` and `MemoryPoolMXBean` names can change. Dashboards querying old collector pool names can go blank after switching.

Update:

- GC count/time metrics.
- Memory pool names.
- Pause event parsers.
- Alerts on pauses, heap occupancy, and full collections.
- Diagnostic runbooks.

Avoid hardcoding a single pool or GC bean name across all collectors if monitoring must support multiple configurations.

### 11.3. Heap Sizing and Containers

A new collector may require different heap headroom. If container memory limits remain unchanged, increasing `Xmx` can push RSS past the limit once native memory and thread stacks are included.

Review memory limits, CPU quotas, JVM container awareness, and OOM kill history after switching.

## 12. Canary Rollout and Rollback

After successful testing in a controlled environment, roll out in stages:

1. Deploy the new collector to a small group of instances.
2. Keep the same application build and equivalent traffic routing.
3. Watch latency, throughput, error rate, GC pauses, CPU, and memory.
4. Compare against baseline instances over the same time window.
5. Expand gradually if metrics satisfy predefined thresholds.
6. Roll back on SLA violations, OOMs, CPU saturation, or error spikes.

Define rollback criteria upfront, such as:

- p99 latency exceeds threshold across consecutive windows.
- Error/timeout rate rises above threshold.
- RSS approaches the memory limit.
- CPU throttling climbs sharply.
- Unexpected Full GCs or long pauses appear.

Rollback must restore both JVM flags and associated monitoring configs. Retain logs and recordings from the rollout for post-mortem analysis.

## 13. Example Comparison Plan: G1 vs. ZGC

Suppose an API service experiences high p99 latency with GC pauses near latency spikes. Operations wants to evaluate ZGC instead of G1.

A test plan could look like:

| Component | Baseline | Candidate |
|---|---|---|
| JDK | Same build | Same build |
| Application | Same binary | Same binary |
| CPU/memory limit | Unchanged | Unchanged |
| Heap | Same initial limits for collector comparison | Same initial limits |
| Workload | Production request mix, same dataset | Same request mix and dataset |
| Warm-up | Identical procedure | Identical procedure |
| Metrics | App + GC + system | App + GC + system |
| Repetitions | Multiple fresh processes | Multiple fresh processes |

After the first comparison, if ZGC improves p99 yet increases CPU or RSS, run a separate tuning round. Never change heap size during the first trial because doing so prevents isolating the collector's effect.

Acceptance thresholds depend on the service SLA. For example, if p99 drops substantially yet throughput falls past what the system can handle, the result fails. If p99 improves and CPU/RSS remain within budget, proceed to canary.

## 14. Pre-Switch Collector Checklist

- Confirmed symptoms correlate with GC using timestamps and metrics.
- Captured baseline on the current collector.
- Identified primary SLA priority: latency, throughput, footprint, or startup.
- Selected a workload with representative request mix, data, and allocation patterns.
- Standardized JDK, CPU, memory limit, and application build.
- Verified the active collector in every run.
- Separated warm-up from measurement and included a soak test.
- Collected app metrics, GC logs/JFR, and system metrics.
- Executed multiple runs on fresh JVMs.
- Compared p95/p99, throughput, pauses, CPU, and RSS.
- Audited JVM flags, JMX names, dashboards, and alerts after switching.
- Defined canary scope, rollback conditions, and owners.

## 15. Common Misconceptions

1. **"The collector with the lowest pauses is always best."** False. CPU, throughput, heap headroom, and operational cost also matter.
2. **"Low total GC time means requests are faster."** False. One long pause or non-GC causes can still ruin p99.
3. **"Benchmarking a single allocation loop is enough."** Insufficient. Workloads must reflect production request mix, object lifetimes, concurrency, and data.
4. **"You can change JDK, heap, and collector together and still compare."** Such tests fail to isolate the collector's impact.
5. **"A single run is enough to draw conclusions."** False. JIT, CPU, caches, and host noise cause run-to-run variance.
6. **"Concurrent collectors consume no CPU while the app runs."** False. Concurrent work competes with application threads for CPU.
7. **"Low pauses mean no more latency spikes."** False. Locks, I/O, queues, scheduling, and downstreams can still cause spikes.
8. **"Committed heap is the entire memory of a process."** False. RSS also includes native memory, stacks, code cache, and other regions.
9. **"GC bean and memory pool names stay the same when switching collectors."** False. Dashboards and parsers may need updates.
10. **"Tuning flags from the old collector still make sense on the new collector."** Not necessarily. Verify which flags are supported and effective.
11. **"If testing looks good, roll out to 100% immediately."** Unsafe. Canary rollouts catch gaps between test load and production.
12. **"`System.gc()` makes collector benchmarks fairer."** False. It alters heap state and fails to reflect natural GC scheduling.

## Conclusion

Switching collectors changes how the JVM allocates CPU, heap, and application execution time. Serial and Parallel fit small or throughput-oriented workloads; G1 balances many server workloads; ZGC and Shenandoah target low pauses yet demand careful evaluation of CPU, memory headroom, and JDK support. These traits are guidelines only, not substitutes for measurement.

Identify the problem, capture a baseline, pick a candidate with a clear hypothesis, and test under representative load. Hold JDK, heap, CPU, memory, data, and request mix steady; use fresh JVMs, consistent warm-up, multiple iterations, and sufficiently long runs. Weigh latency percentiles, throughput, pause distributions, allocation, live set, CPU, RSS, and error rates together. After test validation, roll out via canary with predefined rollback criteria. Only measurements on realistic workloads tell you which collector fits your application's requirements.
