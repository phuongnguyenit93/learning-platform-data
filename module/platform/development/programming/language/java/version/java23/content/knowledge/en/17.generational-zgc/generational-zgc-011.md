# Peak Load Testing and Post-Upgrade Verification

> Updated November 29, 2026 based on Oracle JDK 27 documentation. HotSpot JDK 27 still selects G1 as the default collector. To test Generational ZGC, explicitly select `-XX:+UseZGC`. Starting in JDK 24, ZGC only has generational mode; do not use the legacy `-XX:+ZGenerational` flag.

A JDK upgrade or collector switch is considered successful only when the application meets business requirements under real load, retains sufficient resource headroom, and recovers safely after traffic spikes. A successful run at average load does not prove the system can withstand peak hours, traffic spikes, or a burst of large object allocations.

With Generational ZGC, you must evaluate pause times, application latency, throughput, CPU, allocation rate, and heap headroom simultaneously. ZGC performs most collection work concurrently, yet it still consumes CPU and needs enough heap headroom for the application to continue allocating while GC runs. Low pauses do not automatically imply high throughput or good p99 latency.

## 1. Define Goals and Pre-Upgrade Baseline

Before running stress tests, clearly document SLOs and current operating conditions. Minimum required numbers include:

- Target throughput: requests/second, messages/second, or completed transactions per second.
- Target latency: p50, p95, p99, and maximum limits for critical paths.
- Error rates: HTTP 5xx, timeouts, retries, failed messages, and business errors.
- CPU budget: average and peak CPU, container CPU limits, and acceptable throttling levels.
- Memory budget: `-Xmx`, RAM/container limits, maximum RSS, and memory reserved for native memory, thread stacks, metaspace, and other JVM components.
- GC goals: pause times, total application stop time, and signs of insufficient headroom or allocation stalls.

Do not apply one threshold across every system. For example, a 100 ms p99 might be acceptable for a batch job yet unacceptable for an interactive API. Use the service's SLO as the primary criterion and document rollback thresholds before testing.

### Separating JDK Impact from Collector Impact

If you both upgrade the JDK and switch from G1 to ZGC, a single before/after comparison cannot tell you which change caused a difference. Split testing into three configurations:

| Run | JDK | Collector | Purpose |
| --- | --- | --- | --- |
| A — Baseline | Production JDK | Current collector | Record pre-upgrade behavior and SLOs |
| B — Upgrade | JDK 27 | G1 | Measure impact of upgrading the JDK while keeping a familiar collector |
| C — ZGC candidate | JDK 27 | Generational ZGC (`-XX:+UseZGC`) | Measure incremental impact of switching collectors |

Keep application version, test data, workload config, CPU/memory limits, and relevant JVM arguments constant. If heap size must change, record it as a separate test variable; do not simultaneously alter heap, collector, CPU limit, and application config and then infer causality from combined results.

## 2. Prepare a Production-Like Workload

A meaningful test must generate work types and allocation patterns close to production. Simply increasing request counts may fail to replicate heap pressure if production features large payloads, hot caches, complex object graphs, or many background tasks.

Prepare:

- **Request mix:** read/write ratios, large/small queries, frequent APIs, and heavy endpoints.
- **Representative data:** payload sizes, cardinality, cache hit/miss ratios, record counts, and ratio of long-lived objects.
- **Concurrency:** client, worker, thread, and connection counts close to production limits.
- **Background jobs:** batch jobs, schedulers, message consumers, cache refreshes, or periodic tasks.
- **Allocation patterns:** short-lived objects, large buffers, strings, collections, and data retained in caches.
- **External dependencies:** databases, brokers, filesystems, and network services with latencies matching real environments.

If a database or dependent service becomes the bottleneck before the JVM comes under load, results will not reflect the collector's true capability. Monitor dependencies as well and use an environment capable of genuinely stressing the Java application.

## 3. Peak Load and Stress Test Scenarios

Do not jump straight from low load to maximum load. Increase load in stages to pinpoint where latency, throughput, CPU, or heap starts degrading.

| Stage | Execution | Purpose |
| --- | --- | --- |
| Startup and warm-up | Low load for roughly 10–15 minutes or until JIT, caches, and connections stabilize | Avoid comparing an un-warmed JVM with a stabilized one |
| Ramp-up | Step up load incrementally, e.g., 25%, 50%, 75%, 100% of expected peak load | Identify resource trends and degradation onset |
| Peak steady-state | Hold expected peak load for 30–60 minutes or longer depending on GC cycles | Verify ability to sustain SLOs, heap headroom, and throughput |
| Stress | Step above expected peak in controlled increments, e.g., 120–150% | Find safe limits and observe how the system degrades |
| Spike | Surge rapidly to a defined spike level for several minutes, then drop load | Test allocation spikes, CPU bursts, and recovery |
| Soak | Hold representative load for several hours, e.g., 2–8 hours | Detect upward heap trends, cache bloat, leaks, or degradation over time |
| Recovery | Return to normal load and continue observing | Confirm queues, latency, heap, and CPU return to steady state |

These load levels and durations are planning templates, not JDK requirements. Adjust them to workload lifetimes, batch schedules, GC cycle durations, and service characteristics. For systems with multi-hour batches or long cache warmups, soak tests must run longer to cover those cycles.

In stress testing, the goal is finding limits and overload behavior, not forcing the JVM to run until the host exhausts RAM. Use load caps, stop thresholds, and external monitoring to avoid disrupting other services in the test environment.

## 4. Measuring Pause Times and Impact on Latency

ZGC targets very short pauses; JDK 27 documentation describes ZGC's application pause phases as sub-millisecond. This is a design characteristic, not a guarantee that every pause or every request has sub-millisecond latency.

When analyzing pauses, monitor:

- Pause time distribution: p50, p95, p99, and maximum pause duration.
- Pause count and total application stop time in the measurement window.
- Abnormally long GC phases and collection cycles.
- Timestamps where pauses coincide with p99 latency, timeouts, or throughput drops.
- Non-GC safepoints and other JVM pauses.

Do not look solely at averages. A handful of long pauses can hurt p99 even when most pauses are very short. Conversely, low GC pauses alongside high request p99 can stem from CPU throttling, lock contention, network, database, or OS scheduling.

### Enabling Unified GC Logging

JDK 27 uses unified logging. A test configuration can write GC and safepoint logs to rotating files:

```bash
java -XX:+UseZGC \
     -Xms4g -Xmx8g \
     -Xlog:gc*,safepoint:file=logs/gc-zgc.log:time,uptime,level,tags:filecount=5,filesize=20M \
     -jar app.jar
```

This example only illustrates enabling the collector and logging; adjust heap sizes to match live set, allocation rate, and environment RAM limits. `gc*` captures GC tags at default levels, while `safepoint` helps cross-reference JVM stoppages. Rotation prevents log files from growing unbounded.

Do not use legacy GC logging flags such as `-XX:+PrintGCDetails`, `-XX:+PrintGCDateStamps`, or `-Xloggc:` in new configurations. Use `-Xlog` with JDK 27 unified logging syntax.

## 5. Measuring Throughput, CPU, and Resource Contention

A concurrent collector needs CPU to execute GC work while the application keeps running. Therefore, inspect throughput alongside CPU rather than evaluating by pause time alone.

Monitor at least:

| Metric | What to Observe | Signs Requiring Investigation |
| --- | --- | --- |
| Application throughput | Requests/messages/transactions completed per second | Throughput drops despite low pauses |
| Process CPU | Average, p95, and peak JVM CPU | CPU increases sharply over baseline |
| Host/container CPU | Total host CPU, quotas, and throttling | Container is throttled, slowing requests even when JVM is not overly busy with GC |
| Latency | p50/p95/p99 and timeouts | Tail latency rises at peak or during spikes |
| Error rate | Errors, retries, timeouts, and rejected requests | Load exceeds capacity or dependencies are overloaded |
| GC activity | GC cycle duration and frequency, pauses | GC must run continuously to keep up with allocations |

ZGC may trade some throughput to maintain low pauses. If CPU nears its limit while allocations increase, the collector may lack enough CPU time to collect at the pace of allocation. Check container CPU throttling and available host CPU before concluding that GC thread counts need to be raised.

Do not manually tune GC thread counts on your initial run. ZGC adjusts GC thread counts automatically according to the workload. Consider tuning only when data shows GC work is CPU-starved or taking excessive CPU from the application; re-measure every change under the same scenario.

## 6. Measuring Allocation Rate and Allocation Spikes

Allocation rate is the amount of heap memory the application allocates per unit of time, typically in MB/s. This is a critical metric because ZGC needs sufficient time and headroom to collect while the application continues allocating.

Observe:

- Average allocation rate in steady state.
- p95/p99 allocation rate or short burst intervals.
- Timing of allocation spikes relative to GC cycles and heap occupancy.
- Classes or call paths creating many objects.
- Ratio of short-lived objects to long-lived retained data.
- Large buffers or objects allocated concurrently.

JFR can help identify call paths and object types generating high allocations. Sampled allocation events are not always exact byte-by-byte counts of every allocation; understand event configuration and sampling before treating them as absolute totals. Combine JFR with application telemetry, test-environment profiling, and heap/GC metrics.

JDK 27 provides two common JFR templates:

- `default.jfc`: collects useful data with low overhead, suitable for continuous recording; the default template does not include heap statistics or allocation profiling.
- `profile.jfc`: collects more detail, including data for allocation analysis; may incur higher overhead and should be used for short intervals or a dedicated diagnostic pass.

A timed profile recording can be started via `jcmd`:

```bash
jcmd <pid> JFR.start name=PeakLoad settings=profile duration=30m filename=peak-load.jfr
```

Replace `<pid>` with the PID of the test JVM. Because profile recording can affect performance, use identical recording settings when comparing two candidates or separate profiling passes from primary benchmark runs.

## 7. Measuring Heap Occupancy and Headroom

ZGC is a concurrent collector. The heap needs enough space for the live set and allocations occurring while GC collects. If the heap stays too close to the maximum limit, the application may have to wait for GC to reclaim memory; at that point, low pause times are no longer enough to conclude the system is healthy.

Monitor these quantities:

- `-Xmx`: maximum JVM heap limit.
- Heap used/committed over time, especially at peak and after each GC cycle.
- Estimated live set after GC has had an opportunity to collect.
- Remaining heap headroom when allocation rate is high.
- RSS and total container/process memory, not just Java heap.
- Native memory, direct buffers, thread stacks, and metaspace if total RAM approaches the container limit.

### Headroom Is Not an Instantaneous Free-Heap Snapshot

`Xmx - live set` can serve as an initial estimate of usable space, yet it is not a safety guarantee formula. While GC runs, the application keeps allocating new objects. Headroom must absorb allocations during the time GC needs to reclaim memory, plus a margin for bursts and live set variance.

To form an initial sizing hypothesis, you can estimate headroom for ongoing allocations as `peak allocation rate × time needed for GC to reclaim`, then add a safety margin for spikes and measurement error. This is only an estimation model: allocation rate varies over time, objects can be reclaimed at different points, and GC runs concurrently; do not treat this multiplication as a guaranteed formula for `-Xmx`.

Consequently, do not conclude headroom is sufficient merely because one snapshot shows free heap. Inspect time series of heap occupancy, allocation rate, and GC cycle duration over the same measurement window. Check worst-case behavior in spike tests and soak tests, not just averages.

`-XX:SoftMaxHeapSize` is a soft limit for the heap-sizing heuristic. ZGC tries not to exceed this level, yet can grow the heap past the soft limit up to `-Xmx` if needed to keep the application from stalling on GC. Therefore, `SoftMaxHeapSize` is not a hard cap and does not replace providing sufficient `-Xmx`.

Example:

```bash
java -XX:+UseZGC -Xmx8g -XX:SoftMaxHeapSize=6g -jar app.jar
```

The JVM attempts to keep the heap around the 6 GB heuristic mark while still being able to use up to 8 GB. Pick these two levels only after measuring live set, burst allocations, and environment RAM limits.

### Inspecting Heap and Runtime Flags

`jcmd` can capture diagnostic snapshots:

```bash
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
```

`VM.flags` confirms the collector and effective flags received by the JVM; `GC.heap_info` reports heap details at invocation time. These are snapshots and do not replace GC logs or continuous metric time series. Do not invoke expensive diagnostic commands repeatedly at high frequency during benchmarks.

## 8. Monitoring Process and Container Memory

`-Xmx` limits only the Java heap. Total process memory also includes metaspace, code cache, thread stacks, direct buffers, native allocations, GC metadata, and native libraries. A container can be OOM-killed even when the heap has not reached `-Xmx`.

During testing, monitor:

- Java process RSS and container memory usage.
- Memory/cgroup limits and OOM kill events.
- Native memory if Native Memory Tracking is enabled in test configurations.
- Thread count and stack utilization.
- Direct/off-heap memory managed by the application or frameworks.
- ZGC commit/uncommit behavior if footprint fluctuates substantially.

By default, ZGC can uncommit unused heap to return memory to the OS. JDK 27 documentation notes that committing/uncommitting while the application runs can affect latency. For latency-sensitive applications, you can try fixing `-Xms` equal to `-Xmx` and using `-XX:+AlwaysPreTouch`, though this requires memory to be committed before the application starts. Check impact on RSS and container limits before choosing this.

## 9. Post-Upgrade Verification Matrix

Record results for each configuration in a single table. Do not record merely "pass" or "fail"; preserve measurements so owners or operations teams can verify them later.

| Category | Baseline | JDK 27 + G1 | JDK 27 + ZGC | Pass Criterion |
| --- | --- | --- | --- | --- |
| Throughput | Measure | Measure | Measure | Meets target load without exceeding allowed drop |
| Latency p95/p99 | Measure | Measure | Measure | Within SLO at peak and after spikes |
| Errors/timeouts | Measure | Measure | Measure | Within error budget |
| GC pauses | Measure | Measure | Measure | Within pause budget; no abnormal pauses |
| CPU | Measure | Measure | Measure | Headroom remains; no sustained throttling |
| Allocation rate | Measure | Measure | Measure | Does not produce bursts exceeding heap reclaim capacity |
| Heap/live set | Measure | Measure | Measure | Stable heap with headroom remaining at peak load |
| Process/container memory | Measure | Measure | Measure | Does not approach limit risking OOM |
| Recovery | Measure | Measure | Measure | Queues, latency, CPU, and heap return to steady range |

After every run, retain:

- JDK vendor, version/build, OS, CPU, container limit, and JVM flags.
- Application commit, dataset, workload profile, and data seed.
- Start/end timestamps of each test phase.
- GC logs, JFR recordings, metric dashboards, and application errors.
- Configuration changes between runs and rationale for changes.

Repeat critical test runs. If results fluctuate widely across runs, investigate causes such as unstable workloads, cache warm-up, noisy neighbors, CPU throttling, or an overloaded benchmark generator before concluding one collector is better.

## 10. Stop Criteria and Rollback Plan

Rollback criteria must be agreed upon before promoting a candidate to canary or production. Exact thresholds depend on service SLOs and limits; the table below provides examples to adapt into system policy:

| Signal | Illustrative Stop/Rollback Condition |
| --- | --- |
| Latency | p99 breaches SLO continuously over a predefined evaluation window or rises sharply over baseline |
| Throughput | Fails to sustain required peak load even after scaling resources within allowed budget |
| Error rate | Timeouts, 5xx, or business errors exceed error budget |
| CPU | JVM/host CPU or cgroup throttling stays at a level leaving the application without headroom |
| Heap | Occupancy nears `-Xmx`, headroom shrinks steadily, or allocation stalls appear |
| Memory | RSS nears container limit, OOM kill occurs, or native memory climbs abnormally |
| GC | Continuous tight GC cycles failing to keep up with allocations or signs of application waiting on reclaim |
| Correctness | Data corruption, lost messages, duplicate transactions, or altered business behavior |
| Stability | JVM crash, restart loops, deadlocks, or dependency incompatibility with the new JDK |

For example, operations might specify a rollback if p99 exceeds the SLO by more than 20% for 5 consecutive minutes, error rate exceeds budget for 2 consecutive windows, or container memory exceeds 90% of its limit for an extended period. These are illustrative thresholds only; replace them with numbers suited to your SLOs, autoscaling policies, and traffic patterns.

### Rollback Plan

1. Deploy the candidate to a canary or limited group of instances first.
2. Keep the JDK image, application artifact, and JVM configuration of the stable running release ready.
3. Document how to revert to the previous collector. With HotSpot JDK 27, G1 is default; to be explicit, you can specify `-XX:+UseG1GC` and remove `-XX:+UseZGC` from the launch command.
4. Shift traffic away from the canary, restart instances with the old image/config, and verify health checks, throughput, and error rate.
5. Monitor backlogs, retries, and in-flight data during rollback to ensure no transactions are lost or duplicated.
6. Preserve logs, JFR files, and metrics from the candidate for root-cause analysis before trying again.

Do not assume a running collector can be swapped by altering JVM flags dynamically. Choosing G1/ZGC is a startup configuration; rolling back a collector normally requires restarting the JVM or replacing instances.

## 11. Limitations When Interpreting Results

Even a well-designed test has limitations that should be stated explicitly:

- **GC pauses are not application latency:** requests are also affected by schedulers, locks, networks, databases, thread pools, and other safepoints.
- **One run does not represent every workload:** allocation patterns, live set, cache states, and request mixes may differ from production.
- **JFR carries overhead:** the profile template gathers more data yet can alter benchmark results. Compare candidates using identical instrumentation levels.
- **Allocation sampling is not an absolute count:** sampled events help locate allocation hot spots; understand sampling and combine with other metrics when computing MB/s.
- **Heap used does not equal live set:** uncollected objects or pending reference processing can make snapshots misleading. Inspect time-series data across many GC cycles.
- **Low CPU is not always good:** the workload generator, dependencies, or thread limits may have prevented the application from generating full load.
- **High CPU is not always GC:** check application threads, JIT, kernel, throttling, and other host processes.
- **A clean test environment does not fully simulate production:** canary rollouts, live monitoring, and rollback plans are still needed after load testing passes.
- **Benchmark results are not future guarantees:** new JDK builds, CPUs, kernels, container runtimes, and workloads can change behavior.

Do not claim ZGC is "faster" merely because its pauses are shorter. Conclusions must depend on whether the candidate simultaneously meets latency SLOs, throughput, error rate, CPU, and memory budgets across peak, stress, spike, soak, and recovery phases.

## 12. Current Status and Configuration of ZGC

ZGC was introduced as an option in earlier JDKs and became generational along the following timeline:

| JDK | JEP | Status |
| --- | --- | --- |
| 21 | [JEP 439](https://openjdk.org/jeps/439) | Generational ZGC introduced as an option |
| 23 | [JEP 474](https://openjdk.org/jeps/474) | Generational became ZGC's default mode; non-generational was deprecated |
| 24 | [JEP 490](https://openjdk.org/jeps/490) | Removed non-generational mode and the `ZGenerational` flag |
| 25–27 | — | ZGC continues with generational mode only; must be selected with `-XX:+UseZGC` |

With HotSpot JDK 27:

- No collector specified: G1 is chosen by default.
- Select ZGC: use `-XX:+UseZGC`.
- Do not add `-XX:+ZGenerational` or `-XX:-ZGenerational`; this option was removed in JDK 24.
- `-Xmx` must cover the live set and headroom matching the allocation rate.
- `-XX:SoftMaxHeapSize` is a soft limit; `-Xmx` remains the maximum limit.

Verify the actual collector and flags via startup logs or `jcmd <pid> VM.flags`; never infer solely from config files or JDK version.

## References

- [Oracle JDK 27 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html)
- [Oracle JDK 27 — Available Garbage Collectors](https://docs.oracle.com/en/java/javase/27/gctuning/available-collectors.html)
- [Oracle JDK 27 — The `java` Command: ZGC and Unified Logging Options](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Oracle JDK 27 — Diagnostic Tools, JFR and `jcmd`](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html)
- [JEP 439 — Generational ZGC (JDK 21)](https://openjdk.org/jeps/439)
- [JEP 474 — ZGC: Generational Mode by Default (JDK 23)](https://openjdk.org/jeps/474)
- [JEP 490 — ZGC: Remove the Non-Generational Mode (JDK 24)](https://openjdk.org/jeps/490)