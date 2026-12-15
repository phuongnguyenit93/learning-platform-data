# Collectors and JVM Options by Deployment Environment

This lesson guides selecting a **garbage collector (GC)** and configuring the **HotSpot JVM** for development, testing, containers, online services, and batch processing. The goal is a measurable, repeatable, and safely operated configuration; there is no single set of JVM flags optimal for every application.

> **Version scope:** Java 15 is the milestone of this learning module, yet modern deployments should use a vendor-supported JDK (preferring LTS branches per organizational policy) and verify flags on the exact distribution. The examples use options still valid in modern HotSpot. Some defaults, algorithms, and options change across versions: for instance, from JDK 27, G1 is the default in all environments; from JDK 24, ZGC operates in generational mode without a separate switch to enable it.

## 1. Understand what to optimize before choosing a collector

GC automatically locates and reclaims objects no longer reachable by the program. Four dimensions must be evaluated together:

- **Throughput:** work completed per second/minute; for batch jobs, records processed per hour.
- **Latency:** response time, especially p95/p99/p99.9; *stop-the-world* (STW) phases can inflate tail latency.
- **Footprint:** heap, native memory, process RSS, and container RAM limits.
- **CPU and scalability:** GC running in parallel or concurrently with the application also consumes CPU; low CPU limits can cause resource contention.

Basic terms:

- **Heap** holds most Java objects; `-Xmx` caps the maximum heap, **not** total process RAM.
- **Live set** is the data remaining referenced after GC. The heap must accommodate the live set, allocation spikes, and headroom for the collector to operate.
- **Allocation rate** is how quickly objects are created; higher allocation rates usually trigger more frequent GC.
- **Pause time** is how long the application is paused by a GC phase; **GC time** also includes work the collector performs concurrently with the application.
- **RSS** is the physical memory pages held by the process. RSS also includes metaspace, code cache, thread stacks, direct buffers, native libraries, and JVM structures.

Never evaluate a collector solely by "GC count" or free heap size. An application with short pauses but starved of CPU, or low CPU yet high p99, can still fail deployment requirements.

## 2. Collectors suitable for modern HotSpot

| Collector | Strengths | Trade-offs | When to try |
| --- | --- | --- | --- |
| **G1 (`-XX:+UseG1GC`)** | Balances throughput and pauses; self-tunes many parameters; sensible default for most services | Still has STW pauses; pause target is not a hard guarantee | APIs, web services, general-purpose workloads; first baseline to measure |
| **Parallel GC (`-XX:+UseParallelGC`)** | Maximizes overall throughput, utilizes multiple CPUs | STW pauses can be longer; unfavorable for strict p99 | Batch/ETL, offline processing where pauses are acceptable |
| **ZGC (`-XX:+UseZGC`)** | Concurrent GC with very short pauses, suited for low-latency requirements | Needs sufficient CPU and heap headroom; throughput/footprint may trail G1 or Parallel depending on load | p99/p99.9-sensitive services or large heaps, after benchmarking |
| **Serial GC (`-XX:+UseSerialGC`)** | Simple implementation, few GC threads | Single-threaded STW collection; scales poorly on large heaps/loads | Small programs, tightly constrained environments, when measurements prove a benefit |
| **Shenandoah (`-XX:+UseShenandoahGC`)** | Performs most collection work concurrently, targeting short pauses | Availability and variants depend on JDK/build; cost must be measured in practice | Separate evaluation option if the running JDK supports it |

**Selection principle:** start with G1 and a reasonable heap; switch collectors only when driven by measurable requirements (throughput, p99, RAM, or CPU). A collector cannot fix retained references causing an ever-growing live set. Nor does G1 guarantee every pause stays below `MaxGCPauseMillis`.

**Important updates:** in JDK 27, G1 is the default even on small-resource configurations; therefore do not infer the collector from CPU/RAM counts. With ZGC on JDK 24+, use only `-XX:+UseZGC`, without copying older guides' flags to turn on generational mode. Shenandoah must be confirmed on the exact JVM distribution; seeing a collector name in documentation does not prove the current image includes it.

## 3. Process for choosing a collector by environment

| Environment | Priorities and constraints | Reasonable starting point |
| --- | --- | --- |
| Developer workstation / unit tests | Easy debugging, concise logs, avoid consuming all host RAM | Default G1; cap `-Xmx` for the machine; enable GC logs when analyzing |
| CI/CD or integration tests | Stability, avoid OOMs and flakiness from resource starvation | Use the same major JDK and collector as production for performance tests; set explicit heap limits |
| Microservice in Docker/Kubernetes | Cgroup RAM/CPU limits; leave headroom for off-heap memory | Start with G1; `-Xmx` **or** `-XX:MaxRAMPercentage`; default container awareness enabled |
| General API/web service | Solid throughput, steady p95/p99 | G1, measure latency and pauses; tune pause target only with evidence |
| Batch, ETL, background processing | Maximize records/sec; per-request latency matters less | Compare G1 vs. Parallel on identical data, CPU, and heap |
| Latency-sensitive API / large heap | Low p99/p99.9, avoid long pauses | Compare G1 vs. ZGC; allocate enough CPU/heap and measure throughput impact |
| Tiny process, 1 vCPU or very low RAM | Footprint matters more than multi-threaded performance | Keep G1 as baseline; try Serial if benchmarks show an advantage |

Never choose solely by labels like "microservice," "cloud," or "production." Two services each given 1 GiB RAM can differ drastically in thread count, direct memory, allocation rate, and live set.

### Practical decision sequence

1. Define **SLOs**: requests/sec, max p95/p99, batch window, CPU/RAM limits, and acceptable startup time.
2. Run the app with the **real JDK and deployment image**, starting with G1 and a sensible heap setting.
3. Collect metrics under representative load: CPU, RSS/working set, post-GC heap, GC counts/pauses, throughput, p95/p99, and container restarts/`OOMKilled` events.
4. If targets are missed, check heap shortage, allocation rate, leaks, CPU/I/O bottlenecks, or CPU throttling before changing GC algorithms.
5. Change **only one parameter group at a time** (heap, collector, pause goal), rerun the identical workload, and compare.
6. Test cold start, steady state, peak load, ramp-up, and shutdown. Roll out gradually with a rollback path to the prior configuration.

## 4. JVM option groups to understand

### 4.1. Heap: absolute limits or percentage of available RAM

| Option | Meaning | Notes |
| --- | --- | --- |
| `-Xmx2g` | Max heap roughly 2 GiB | Total RSS can still exceed 2 GiB |
| `-Xms512m` | Initial heap | Setting too high can increase resource usage and startup time |
| `-XX:MaxRAMPercentage=60.0` | Sets max heap as a percentage of RAM visible to the JVM | Useful in containers; if `-Xmx` is also set, the fixed heap limit takes precedence |
| `-XX:InitialRAMPercentage=10.0` | Sets initial heap as a percentage of available RAM when `-Xms` is unset | Does not force immediate commitment of 10% physical RAM |
| `-XX:MaxDirectMemorySize=...` | Caps part of off-heap direct buffer memory | Set intentionally when apps/libraries need direct buffer bounds |

In containers, reserve memory outside the heap. Budget model:

`RAM limit > peak Java heap + metaspace + code cache + direct/native buffers + thread stacks + GC/JVM structures + OS headroom`

For example, in a **1 GiB** container, trying `-XX:MaxRAMPercentage=60.0` yields a nominal max heap around **614 MiB**; the remainder covers native memory, thread stacks, libraries, page cache, and spikes. **60% is only an initial assumption**: services with many threads or heavy direct-buffer processing may need a smaller heap. Do not treat 60% as a universal rule.

Setting `-Xms` equal to `-Xmx` sometimes stabilizes latency by reducing heap resizing, at the cost of earlier memory commitment that may not fit dense containers. Measure both startup and RSS before adopting it.

### 4.2. Selecting GC and tuning pause goals

```bash
# Explicitly use G1; in JDK 27 this is also the default.
java -XX:+UseG1GC -Xmx1g -jar app.jar

# Batch prioritizing throughput, if long pauses are acceptable.
java -XX:+UseParallelGC -Xmx2g -jar batch.jar

# Service with very low latency requirements; needs benchmarking and enough headroom.
java -XX:+UseZGC -Xmx4g -jar api.jar
```

These three commands are **three separate configurations**; never enable multiple collectors at once. Replace `app.jar`, `batch.jar`, `api.jar` with real artifacts. The `-Xmx` values illustrate heap bounds, **not** recommended sizes for every workload.

For G1 specifically, you can tune the pause target with `-XX:MaxGCPauseMillis=200`. This is an **adaptive tuning goal**, not a hard deadline and does not guarantee every GC stays under 200 ms. Setting too low a target can increase CPU/overhead and reduce throughput. Generally let G1 size the young generation automatically; do not pin `-Xmn` or young/old ratios from generic rules of thumb.

### 4.3. CPU and container resources

Modern HotSpot on Linux automatically detects container resource limits by default via `UseContainerSupport`. Verify with:

```bash
java -Xlog:os+container=info -version
```

`-XX:ActiveProcessorCount=2` overrides the CPU count the JVM sees when sizing GC pools/threads. Use it when JVM-detected CPUs do not reflect your deployment policy; **it does not create CPU quotas or enforce OS CPU limits**. Avoid manually tuning `ParallelGCThreads`/`ConcGCThreads` without data.

In Kubernetes, `requests` affect scheduling and `limits` can cause CPU throttling or OOM kills. Never misread a p99 spike as a GC bug when the container is actually throttled. Monitor both JVM metrics **and** cgroup/cluster metrics.

### 4.4. Logging, diagnostics, and out-of-memory behavior

```bash
# Print GC and safepoint logs to stdout (suitable for container log collectors).
java -Xlog:gc*,safepoint:stdout:time,uptime,level,tags -Xmx1g -jar app.jar

# Write rotating log files in the current directory.
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M -Xmx1g -jar app.jar
```

- `-Xlog:gc*` shows collector activity, heap before/after GC, and pauses; `safepoint` helps distinguish non-GC JVM pauses from GC work.
- `-XX:+HeapDumpOnOutOfMemoryError` and `-XX:HeapDumpPath=/writable/path` help investigate heap OOMs, though heap dumps can be huge and contain sensitive data; control disk space, permissions, and retention.
- `-XX:NativeMemoryTracking=summary` supports reconciling native memory via `jcmd`, at some overhead; enable when diagnosing.
- For apps using networking, off-heap memory, or native libraries, measure their memory usage; raising `-Xmx` can actually make the container OOM earlier.

**Option placement:** pass JVM flags **before** `-jar`. Anything placed after the JAR name goes to `main(String[] args)`, not the JVM.

## 5. Reference deployment configurations

### 5.1. Local/CI: clear limits and easy diagnostics

```bash
java -XX:+UseG1GC -Xmx512m \
  -Xlog:gc*:stdout:uptime,level,tags \
  -jar app.jar
```

The command uses POSIX shell line continuation; in PowerShell, place it on one line. Run the same JDK major version and collector planned for production when testing performance/GC behavior. Logic unit tests do not necessarily need continuous GC logging.

### 5.2. 1 GiB container: avoid exceeding the memory limit

```bash
java -XX:+UseG1GC \
  -XX:MaxRAMPercentage=60.0 \
  -Xlog:gc*,safepoint:stdout:time,uptime,level,tags \
  -jar app.jar
```

Set the container memory limit via the orchestrator (e.g., Kubernetes) and verify what the JVM actually detects. In this setup `-Xmx` is omitted so `MaxRAMPercentage` derives the heap cap from available RAM. If there are many threads, off-heap caches, or native allocations, lower the heap percentage or raise the memory limit based on measurements.

With Docker/Kubernetes, flags can be passed via an environment variable **scoped to the application container**:

```yaml
env:
  - name: JAVA_TOOL_OPTIONS
    value: "-XX:+UseG1GC -XX:MaxRAMPercentage=60.0 -Xlog:gc*:stdout:uptime,level,tags"
resources:
  requests:
    cpu: "500m"
    memory: "768Mi"
  limits:
    cpu: "2"
    memory: "1Gi"
```

This is a **snippet inside a container spec**, not a standalone Kubernetes manifest. `JAVA_TOOL_OPTIONS` is read by the JVM at startup; verify startup logs to confirm flags took effect and avoid applying this variable globally to unrelated build tools. CPU/memory values here are illustrative placeholders to replace with measured application needs.

### 5.3. Batch/ETL: throughput first, pauses second

```bash
java -XX:+UseParallelGC -Xms2g -Xmx2g \
  -Xlog:gc*:file=gc.log:time,uptime,level,tags \
  -jar batch.jar
```

Suitable to **benchmark** on hosts with ample CPU/RAM where temporary pauses do not breach business deadlines. Compare against G1 by **total batch completion time, total CPU, peak RSS, and processed data size**; never assume Parallel is always faster.

### 5.4. p99-sensitive API: evaluating ZGC

```bash
java -XX:+UseZGC -Xmx4g \
  -Xlog:gc*,safepoint:stdout:uptime,level,tags \
  -jar api.jar
```

ZGC aims for ultra-short pauses by performing most work concurrently. Leave heap headroom so the application can keep allocating while GC runs; insufficient headroom or CPU hurts SLO compliance. Evaluate p99, throughput, CPU, peak RSS, request timeouts, and resource cost together. On modern JDKs, do not add legacy flags for switching ZGC to generational mode.

### 5.5. Very small tasks

```bash
java -XX:+UseSerialGC -Xmx256m -jar tool.jar
```

This is an option **to benchmark** for small processes or minimal CPU environments. Do not apply it to high-load web services merely because they run in small containers: Serial STW pauses can wreck p99.

## 6. Verifying the actual running JVM configuration

Flags written in a Dockerfile, Helm values, or scripts **do not prove** which collector is running. Verify at runtime.

```bash
# Check version, vendor, and VM settings.
java -version
java -XshowSettings:vm -version

# Observe collector selection log at process startup.
java -Xlog:gc=info -Xmx256m -version

# When the JDK includes jcmd, inspect a running process.
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info

# Meaningful only if Native Memory Tracking was enabled at startup.
jcmd <PID> VM.native_memory summary
```

`<PID>` in the `jcmd` commands is an **actual process ID**. GC names, heap capacities, log formatting, and collector bean counts vary by JDK/flags, so do not assume identical fixed stdout across machines. `jcmd` may require full JDK tools, matching user permissions, and attach capability inside the image/container.

You can record JFR when investigating CPU or latency spikes:

```bash
jcmd <PID> JFR.start name=gc-check settings=profile duration=2m filename=gc-check.jfr
```

JFR and GC logs help separate GC pauses from application stalls caused by locks, I/O, networking, or CPU throttling. `profile` can collect more data/overhead than `default`, so enable it deliberately and safeguard the recorded files.

### Java 17+ example to inspect active GC

Save as `GcInspector.java`:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

public class GcInspector {
    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();

        System.out.println("Java feature: " + Runtime.version().feature());
        System.out.println("Available processors: " + runtime.availableProcessors());
        System.out.println("Max heap MiB: " + runtime.maxMemory() / (1024 * 1024));

        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.println("GC bean: " + gc.getName());
        }
    }
}
```

Compile/run:

```bash
javac GcInspector.java
java -XX:+UseG1GC -Xmx256m GcInspector
java -XX:+UseParallelGC -Xmx256m GcInspector
```

The program prints the Java feature version, processors seen by the JVM, max heap, and **GC MXBeans**. Exact output depends on JDK, platform, and flags; bean names do not necessarily match marketing collector names in docs, and multiple beans (e.g., young/old) may appear. The example uses only standard Java APIs and requires no external libraries. To inspect exact accepted JVM flags, cross-check `jcmd ... VM.flags` or GC startup logs.

## 7. Reading symptoms instead of hastily switching collectors

| Symptom | Check first | Evidence-based remediation |
| --- | --- | --- |
| GC runs constantly, throughput drops | Allocation rate, post-GC heap, live object count, CPU, and live set | Reduce allocations/long-lived retention; consider raising heap within RAM budget |
| G1 has long pauses or Full GC | GC logs, traffic spikes, large objects, old-gen growth rate, heap headroom | Determine why GC falls behind; adjust heap/load and only then tune G1 |
| High p99 despite tiny GC pauses | CPU throttling, safepoints, lock contention, I/O, network, thread pools | Fix the real bottleneck; switching GC may not help at all |
| `OutOfMemoryError: Java heap space` | Heap dump, post-Full-GC live set, retention/leak, `-Xmx` cap | Fix leaks/retention or size heap appropriately |
| Container `OOMKilled` / exit 137 | RSS, cgroup limit, direct/native memory, thread stacks, page cache; verify actual orchestrator signal | Leave off-heap headroom, lower peak RSS, or raise limit |
| `unable to create native thread` | Thread/process limits, native memory, too many worker threads | Tune thread pools and OS limits; do not immediately blame GC heap |
| JVM reports "Unrecognized VM option" | `java -version`, vendor, syntax, and flags for that exact JDK | Use options supported by that build; never copy flags blindly across JDK generations |

Common mistakes:

1. **Setting `-Xmx` to 100% of container RAM:** ignores metaspace, native/off-heap memory, and thread stacks.
2. **Switching straight to ZGC just for "speed":** ZGC prioritizes latency and does not guarantee best throughput or resource cost.
3. **Forcing an ultra-low G1 pause goal:** can raise CPU/GC overhead and worsen SLO compliance.
4. **Using local config in production:** CPU quotas, memory limits, request rates, and allocation rates differ.
5. **Not knowing which collector is actually active:** `JAVA_TOOL_OPTIONS`, entrypoints, or deployment specs may apply unexpected flags.
6. **Monitoring only heap usage while ignoring RSS:** native allocations can kill the container even with ample free heap.
7. **Copying flags valid on an older Java version:** re-check on the current JDK, especially experimental, renamed, or removed flags.

## 8. Pre-production checklist

- [ ] Lock down supported JDK vendor/major version and test on the real container image.
- [ ] Document SLOs (throughput, p95/p99), CPU requests/limits, and memory requests/limits.
- [ ] Establish a baseline with G1, a heap budget, and a representative workload.
- [ ] Verify active collector, actual heap, and CPU count seen by the JVM via startup logs or `jcmd`.
- [ ] Reserve sufficient RAM for **off-heap** memory; monitor RSS and `OOMKilled`.
- [ ] Collect GC/safepoint logs, application metrics, and container metrics simultaneously.
- [ ] Benchmark alternative configs under identical load; record before/after results.
- [ ] Set alerts for p99, CPU throttling, post-GC heap, Full GC, RSS, and restarts.
- [ ] Roll out via canary, keep a rollback config ready, and re-review on every JDK change.

## 9. Official documentation to cross-check against your running version

- [JDK 27 — Available Collectors and selection criteria](https://docs.oracle.com/en/java/javase/27/gctuning/available-collectors.html)
- [JDK 27 — G1 Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html)
- [JDK 27 — JVM command options, heap, CPU/container, and diagnostics](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [JDK 25 — ZGC and headroom requirements](https://docs.oracle.com/en/java/javase/25/gctuning/z-garbage-collector.html)
- [JDK 27 — Default GC changes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)

**Key takeaway:** start from deployment requirements, memory budgets, and real measurements. G1 is usually the starting baseline; Parallel is worth testing for throughput-first batch jobs; ZGC is worth evaluating for strict latency; Serial helps only in certain small setups; Shenandoah depends on the JDK distribution. A good configuration meets SLOs within CPU/RAM limits as proven by data.
