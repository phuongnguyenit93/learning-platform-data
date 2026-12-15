# Configuring GC and Observing Based on Measured Workloads

You should not select a Garbage Collector (GC) based solely on generic advice like "prioritize latency" or "bigger heap is always better." Use load-test measurements to define the service's objectives, then choose a collector and heap configuration suited to the workload, the deployment environment's CPU/memory limits, and the actual SLA.

In Java 21, G1 is the default collector for typical server-class configurations. Parallel GC fits workloads prioritizing throughput that can tolerate longer pauses; ZGC targets low latency with more concurrent work. Generational ZGC is available in Java 21, but must be enabled explicitly with `-XX:+UseZGC -XX:+ZGenerational`. After choosing, observe GC logs, JFR, heap, CPU, and application latency over the same time window.

## 1. Starting from Measured Workloads and Objectives

Before changing the GC, identify what the service needs to improve:

| Objective / workload | Collector to evaluate | Rationale and what to assess |
| --- | --- | --- |
| General-purpose server application, balancing throughput and pauses | G1 | Common default choice; adjusts collection regions to target pause goals. |
| High throughput, batch or background processing, longer pauses acceptable | Parallel GC | Uses multiple threads for collection work; measure total CPU and application stop times. |
| Tight latency SLA, large heap, or high concurrency | ZGC | Performs most collection work concurrently, targeting very short pauses; assess CPU and memory headroom. |
| Small application, few threads, small heap, or simple environment | Serial GC | Simple structure, low overhead in certain small workloads; unsuitable as a default for multi-CPU servers. |

This is a list of candidates to benchmark, not a claim that any collector is universally superior. The same collector can behave differently depending on allocation rate, live set size, proportion of long-lived objects, heap size, CPU quota, NUMA, downstream latency, and how the service allocates objects.

Without evidence that GC is hurting an SLA or resource budget, start with the collector chosen automatically by JVM ergonomics. Only override the collector when a baseline and controlled experiments show another choice improves a specific metric.

Use load-test data to answer:

- Do p95/p99 spikes coincide with GC pause timestamps?
- Does throughput drop during GC cycles or when GC consumes high CPU?
- Does post-GC heap trend upward over time, or oscillate around a steady level?
- Does the allocation rate exceed the collector's reclamation capacity?
- Does the service have sufficient CPU headroom for the collector's concurrent work?
- Does the container have enough memory outside the Java heap for thread stacks, direct buffers, metaspace, and native allocations?

If p99 increases due to an exhausted database pool or slow downstream service, switching GCs will not solve the problem. Always correlate GC telemetry with request latency, queue waits, CPU, and pool metrics.

## 2. Current Collectors to Know in Java 21

### G1 GC

G1 divides the heap into regions and collects those estimated to yield the best return within a target pause budget. G1 balances throughput and pauses, making it suitable for many general-purpose server applications; it is the default on server-class configurations in Java 21.

It can be enabled explicitly:

```shell
-XX:+UseG1GC
```

G1 supports `-XX:MaxGCPauseMillis` as a soft goal for the JVM to tune collection behavior. It is not a guarantee that every pause stays below the configured value. If the workload allocates too rapidly, has a large live set, lacks CPU, or lacks heap headroom, G1 can still exceed the target.

```shell
-XX:+UseG1GC -XX:MaxGCPauseMillis=200
```

Only experiment with the pause target after establishing a baseline. A lower pause target can make the collector run more frequently and reduce throughput; a higher target can improve throughput at the expense of longer pauses. Evaluate via latency percentiles and CPU rather than flag values alone.

### Parallel GC

Parallel GC uses multiple worker threads to collect the heap in stop-the-world phases, prioritizing throughput. It can fit batch jobs, background processing, or services without strict pause requirements.

```shell
-XX:+UseParallelGC
```

With Parallel GC, observe pause durations, total GC time, GC CPU, and throughput. If the application is sensitive to tail latency, long pauses can degrade p99 even when overall throughput is high.

### ZGC and Generational ZGC

ZGC targets short pauses by performing most collection work concurrently with the application. In exchange, the collector requires CPU for concurrent work and may need extra memory headroom. Consequently, ZGC does not automatically make an application faster; it fits when pauses are a substantial part of the SLA and the CPU/memory budget allows it.

In Java 21, Generational ZGC is the mode to evaluate for new deployments when the workload requires low latency. Enable it explicitly:

```shell
-XX:+UseZGC -XX:+ZGenerational
```

Generational ZGC separates young and old generations to optimize for the common pattern where most objects are short-lived. When evaluating it, examine allocation rates, young/old collections, promotions, heap headroom, and CPU. Do not infer the mode solely from the startup banner `Using The Z Garbage Collector`, as that banner does not distinguish generational mode. If diagnosing an older Java 21 process configured only with `-XX:+UseZGC`, note that it is running non-generational mode; this is compatibility context for reading existing configs, not a recommendation for new deployments.

ZGC is designed to be self-tuning; across many workloads, `-Xmx` is the most important tuning knob. The heap must have enough space for the live set plus allocations occurring while the collector works concurrently. If the heap is too close to the live set, the application can hit allocation stalls even though pauses remain short. Setting `-Xms` equal to `-Xmx` or adjusting uncommit policies can help latency-sensitive workloads, though it causes the JVM to hold onto more memory; only consider this after measuring commit/uncommit costs and memory headroom.

JDK releases after Java 21 changed the defaults and flag lifecycle for Generational ZGC. When deploying on Java 21, rely on the documentation for the exact JDK 21 update running and verify the active flags; do not copy flags from newer JDKs without checking compatibility.

### Serial GC

Serial GC performs collection work on a single thread. It can make sense for small applications or low-CPU environments, yet is rarely appropriate for high-concurrency services needing high throughput.

```shell
-XX:+UseSerialGC
```

Choose Serial only when benchmarks demonstrate its low footprint/overhead helps and pauses meet requirements. Do not pick it simply because an application runs inside a small container without measuring.

## 3. Sizing Heap Based on Live Set and Container Limits

`-Xms` sets initial heap size and `-Xmx` sets maximum heap size. Determine both from the post-GC live set, allocation rate, concurrency level, and memory remaining for native memory.

```shell
-Xms2g -Xmx2g
```

The example above merely illustrates pinning initial/maximum heap at 2 GiB; it is not a recommendation for every service. Setting `Xms` equal to `Xmx` can stabilize the heap in some environments, but also makes the JVM reserve a large heap upfront. Verify container memory limits and actual consumption.

Do not set `-Xmx` equal to the container's entire memory limit. Total process memory also includes:

- Java heap: objects, arrays, and application data structures.
- Metaspace and class metadata.
- Thread stacks of platform threads and native threads.
- Direct buffers, TLS/network buffers, and library native allocations.
- JIT code cache, GC metadata, JVM internal structures, and native libraries.
- Auxiliary memory for agents, profilers, or instrumentation.

If the heap consumes nearly the entire container limit, the kernel/container runtime may kill the process before the JVM can throw `OutOfMemoryError`. Leave headroom based on peak RSS/container memory observed in load tests, not solely on `Runtime.maxMemory()`.

### Using RAM percentage in environments with dynamic memory limits

Modern JVMs detect container limits on supported platforms. You can use `-XX:MaxRAMPercentage` to set the maximum heap as a percentage of the RAM detected by the JVM:

```shell
-XX:MaxRAMPercentage=60
```

Here, `60` is only an example. There is no universal ratio for all containers; you must account for native memory, thread stacks, direct buffers, and agents. Inspect `VM.flags -all`, `VM.info`, and container metrics to confirm which RAM limit the JVM sees. If the deployment platform changes memory limits, re-measure heap ergonomics rather than assuming the old percentage still fits.

## 4. Do Not Tune Multiple GC Flags at Once

A repeatable tuning workflow:

1. Record a baseline with the current collector and heap.
2. Identify symptoms using latency, throughput, GC logs, CPU, and heap metrics.
3. Change only one targeted configuration group—for example, collector or max heap.
4. Run the identical workload, duration, environment, and load model.
5. Compare p95/p99, throughput, error rate, GC pauses, GC CPU, and peak memory.
6. Keep the change only if it improves the target metric without violating other constraints.

With G1, avoid forcing young generation size with flags like `-Xmn` without concrete evidence; doing so can hinder G1's self-tuning. Do not tweak `ParallelGCThreads`, `ConcGCThreads`, region size, or internal flags on gut feeling. The JVM already applies ergonomics based on CPU, heap, and workload; override defaults only when data proves they are unsuitable.

## 5. Enabling Unified GC Logging in Production

Java 21 uses Unified JVM Logging. Basic configuration:

```shell
-Xlog:gc*:file=/var/log/my-service/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
```

This writes GC events to a file with timestamps, uptime, level, and tags, rotating up to five files with a 20 MB target size each. The directory must exist and the process must have write permissions. In containers, consider logging to stdout/stderr for centralized log collection, or mounting a volume with explicit quotas and rotation.

If safepoints need to be observed alongside GC:

```shell
-Xlog:gc*,safepoint:file=/var/log/my-service/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
```

Raise the log level only when deep diagnosis is needed:

```shell
-Xlog:gc*=debug:file=/var/log/my-service/gc-debug.log:time,uptime,level,tags:filecount=3,filesize=30M
```

Do not leave debug/trace logging enabled indefinitely without evaluating disk usage and overhead. For new Java 21 configurations, use Unified Logging for a consistent mechanism across GC and safepoint events.

## 6. Reading GC Logs Around Specific Questions

Do not merely count GC log lines. Align events with load-test intervals and check:

| Metric / event | Questions to answer |
| --- | --- |
| GC pause duration | How long does each pause stop the application? Do p95/p99 pauses correlate with request tail latency? |
| Collection frequency | Does GC run more frequently as concurrency or allocation increases? |
| Heap before/after collection | After collection, does heap drop back to a steady level or does the live set keep climbing? |
| Allocation rate | Does object creation outpace reclamation under current conditions? |
| Promotion / old generation | Are long-lived objects growing rapidly and filling the old generation? |
| Concurrent cycle / GC CPU | Is the collector consuming too much CPU and competing with application threads? |
| Full GC / allocation stall | Are there severe memory-pressure events or threads waiting on GC? |
| Safepoints | Are pauses from non-GC JVM operations adding to latency? |

With G1, also watch humongous allocations, mixed collections, evacuation failures, and old-generation occupancy. With Generational ZGC, distinguish minor and major collections, and inspect allocation stalls and concurrent work duration. Exact event names and detail levels depend on the collector and JDK update; do not build parsers tied rigidly to a single log string.

A short GC event alone does not prove GC is the bottleneck. Correlate timestamps with request latency and CPU. If p99 rises without matching pauses, the cause may lie in queues, lock contention, downstream services, CPU throttling, or scheduling.

## 7. Observing JFR and Diagnostic Commands

Java Flight Recorder (JFR) captures GC, allocation, CPU, lock, I/O, and runtime events. Start a short recording on a running process:

```shell
jcmd <pid> JFR.start name=production-observation settings=profile duration=5m filename=production-observation.jfr
```

Once the recording completes:

```shell
jfr summary production-observation.jfr
jfr print --events jdk.GarbageCollection production-observation.jfr
```

JFR `profile` suits a targeted observation window, though it still carries overhead and may capture sensitive stack, class, or workload data. Protect recording files as production artifacts; restrict access and retention. When comparing two collectors, use identical recording settings or include runs without recording to gauge overhead.

Useful `jcmd` commands for inspecting a process:

```shell
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
jcmd <pid> GC.heap_info
```

- `VM.version`: confirms the actual running runtime.
- `VM.command_line`: inspects JVM arguments passed at startup.
- `VM.flags -all`: verifies final flag values, including collector and heap settings.
- `GC.heap_info`: views heap information per collector/runtime.

Run `jcmd` with appropriate permissions and process namespace, especially inside containers. Never use `System.gc()` or diagnostic commands that trigger full collections as a routine GC measurement technique; forced collections distort workload results.

## 8. Distinguishing Heap from Native Memory

Stable heap usage does not mean stable process memory. If RSS/container memory climbs without a corresponding rise in heap, inspect native memory, direct buffers, thread stacks, metaspace, code cache, and native libraries.

Native Memory Tracking (NMT) can be enabled at startup:

```shell
-XX:NativeMemoryTracking=summary
```

Then take a baseline and inspect diffs:

```shell
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory summary.diff
```

NMT introduces overhead and must be enabled when the JVM starts. It categorizes JVM-managed native memory regions, but does not measure every native allocation across all third-party libraries. Cross-check container RSS, direct buffer metrics, and OS tools.

## 9. Protecting Heap Dumps and Handling OOM

In production, the JVM can be configured to write a heap dump on `OutOfMemoryError`:

```shell
-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=/var/lib/my-service/heapdumps
```

The directory must exist, be writable, and have sufficient disk space. Heap dumps can contain tokens, personal data, request payloads, or credentials residing in the heap. Restrict access, encrypt storage if necessary, set retention limits, and delete per security policy.

Distinguish Java heap OOM from container OOM kill. If the kernel/container runtime kills the process for exceeding its memory limit, the JVM may never get a chance to write a heap dump or log entry. Monitor both heap metrics and container memory usage.

## 10. Example Startup Configurations for Two Objectives

### General-purpose service using G1

```shell
java \
  -Xms2g -Xmx2g \
  -XX:+UseG1GC \
  -XX:MaxGCPauseMillis=200 \
  -Xlog:gc*,safepoint:file=/var/log/my-service/gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar my-service.jar
```

This is an illustrative configuration for a measured service with a 2 GiB heap and a 200 ms soft pause goal. Replace heap size and pause target with numbers measured for your application. Do not treat 200 ms as a guaranteed SLA.

### Latency-sensitive service evaluating Generational ZGC on Java 21

```shell
java \
  -Xms4g -Xmx4g \
  -XX:+UseZGC -XX:+ZGenerational \
  -Xlog:gc*,safepoint:file=/var/log/my-service/gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar my-service.jar
```

Use this configuration only after load tests show pauses represent a significant share of tail latency and the container still has enough CPU and memory headroom. Generational ZGC in Java 21 must be enabled explicitly. Check startup logs and `jcmd <pid> VM.flags -all` to confirm the active collector and mode.

Do not combine both examples in the same JVM. Choose one collector per benchmark run and keep the rest of the workload and configuration consistent.

## 11. Rolling Out GC Changes Safely to Production

Changing GC or heap size can alter CPU usage, memory footprint, startup behavior, and tail latency. Apply changes incrementally:

1. Save the current baseline: JDK build, flags, heap, container limits, GC logs, JFR, p95/p99, and throughput.
2. Run benchmarks/load tests in a production-like environment with a representative workload.
3. Select one candidate collector/configuration and change only the necessary flags.
4. Deploy a canary on a small traffic slice or isolated instance.
5. Monitor error rates, latency percentiles, CPU, RSS, heap, GC pauses, allocations, and downstream pools.
6. Expand rollout if metrics meet goals without hitting resource limits.
7. Roll back flags/version if p99, OOMs, CPU, or error rates breach predefined thresholds.

Keep GC logs timestamped and tagged with the instance/deployment version for before/after comparisons. When running multiple replicas, never merge logs into a single file without instance identifiers; that destroys the ability to correlate events with specific processes.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Choosing a GC from another workload's benchmark | Results do not reflect the service's allocation/live set profile | Measure the actual workload and compare in the same environment |
| Looking only at average pause | Misses tail latency spikes | Monitor p95/p99 request latency and pause distributions |
| Setting `-Xmx` equal to the full memory limit | Container risks OOM kill from native memory and thread stacks | Leave headroom and measure peak RSS/container memory |
| Treating G1's pause target as a hard guarantee | JVM cannot guarantee every pause stays under the threshold | Treat it as a soft target and measure empirically |
| Enabling ZGC without `ZGenerational` on Java 21 | JVM runs non-generational ZGC | Enable `-XX:+UseZGC -XX:+ZGenerational` and verify flags |
| Assuming the ZGC startup banner proves generational mode | The banner does not distinguish modes on Java 21 | Check `ZGenerational` and GC events |
| Tweaking multiple flags simultaneously | Impossible to tell which change produced the outcome | Change one coherent group per hypothesis and re-measure |
| Using legacy GC log flags in new configs | Inconsistent with Java 21 Unified Logging | Use `-Xlog:gc*` |
| Monitoring only heap | Misses native memory growth or container OOM kills | Track RSS, NMT, direct buffers, and container metrics |
| Forcing `System.gc()` in benchmarks | Distorts workload and pause profiles | Let the collector run naturally under load |
| Storing JFR/heap dumps publicly | Risks exposing sensitive data | Restrict permissions, retention, and storage locations |

## 13. Pre-Release Checklist for GC Configuration

1. Document the exact JDK vendor, version, and update running in production.
2. Maintain a workload baseline covering offered rate, throughput, p95/p99, errors, and CPU.
3. Know the post-GC live set, allocation rate, and heap headroom at peak load.
4. Choose the collector according to SLAs, not an isolated benchmark number.
5. Size `Xms`/`Xmx` or RAM percentage to leave native/container headroom.
6. Enable Unified GC Logging with timestamps and log rotation.
7. Use JFR/`jcmd` when deep analysis is required; protect recordings and heap dumps.
8. For Generational ZGC on Java 21, enable and verify both `UseZGC` and `ZGenerational`.
9. Roll out changes incrementally with canarying and predefined rollback thresholds.
10. Re-verify whenever workload, CPU/memory limits, or JDK updates change.

## 14. Official References

- [Java SE 21 — Available Collectors](https://docs.oracle.com/en/java/javase/21/gctuning/available-collectors.html): collectors and selection by workload.
- [Java SE 21 — G1 Garbage Collector](https://docs.oracle.com/en/java/javase/21/gctuning/garbage-first-garbage-collector.html): G1 operation and tuning.
- [Java SE 21 — Parallel Collector](https://docs.oracle.com/en/java/javase/21/gctuning/parallel-collector1.html): throughput-oriented collector.
- [Java SE 21 — Z Garbage Collector](https://docs.oracle.com/en/java/javase/21/gctuning/z-garbage-collector2.html): ZGC and Generational ZGC on Java 21.
- [JEP 439 — Generational ZGC](https://openjdk.org/jeps/439): design of Generational ZGC in JDK 21.
- [Java SE 21 — `java` command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): heap, GC, and Unified Logging options.
- [Java SE 21 — `jcmd` command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): diagnostic commands for a running JVM.
- [Java SE 21 — `jfr` command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jfr.html): analyzing Flight Recordings.
- [Java SE 21 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html): tracking JVM native memory regions.
