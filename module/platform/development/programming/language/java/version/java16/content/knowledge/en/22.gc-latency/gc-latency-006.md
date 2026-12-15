# Enabling ZGC with -XX:+UseZGC on Supported JDK and Platform Combinations

> **Chapter:** GC and Latency  
> **Scope:** Enabling the Z Garbage Collector (ZGC) on HotSpot, verifying JDK/OS architecture combinations, configuring the heap, and checking latency after startup. This lesson distinguishes ZGC in Java 16 from Generational ZGC on modern JDKs; do not use legacy experimental options on official production runtimes.

## Learning Objectives

After this lesson, you will be able to:

1. Explain when ZGC is appropriate and the trade-offs involving CPU, throughput, and memory.
2. Check the JDK, JVM vendor, operating system, and architecture before enabling ZGC.
3. Identify upstream platforms supporting ZGC starting in JDK 16 and platforms added later.
4. Enable ZGC with `-XX:+UseZGC` without adding experimental flags that are no longer needed.
5. Distinguish non-generational ZGC in JDK 16, Generational ZGC on JDK 21–22, and the default starting in JDK 23.
6. Choose `-Xms`, `-Xmx`, and related options based on workload.
7. Verify the active collector and read GC logs, heap metrics, and application latency.
8. Build a testing workflow before rolling ZGC out to production.

## 1. What Problem Does ZGC Solve?

ZGC is a HotSpot garbage collector designed for applications requiring low latency. Most of the collector's time-consuming work is performed concurrently with application threads, thereby reducing the time the application must pause waiting for GC.

ZGC is often worth evaluating when:

- The application has strict p99 or p999 latency requirements.
- The heap is large and GC pauses from the current collector affect response times.
- Interactive services need to keep response times steady during garbage collection.
- The workload has sufficient CPU and memory headroom for concurrent GC work.

ZGC is not the best default choice for every application. Concurrent work uses CPU while the application is running, so throughput may be lower or require additional resources compared to a throughput-oriented collector. ZGC also needs enough heap capacity for the application to keep allocating while GC processes memory.

Oracle describes ZGC as a collector with maximum pause times under one millisecond in modern JDK documentation. This is a design goal of the collector, not an SLA guarantee for every workload, hardware setup, or application component. Overall latency is still affected by lock contention, I/O, scheduling, other safepoints, and operating system activity.

## 2. ZGC Is a HotSpot Collector

`-XX:+UseZGC` is a HotSpot VM option. Do not infer that every JVM implementation or Java distribution provides ZGC simply because they share the same Java version number.

Before configuring, identify:

- Whether the actual JVM is HotSpot or another implementation.
- The vendor and build running.
- The JDK version and update.
- The operating system and CPU architecture.
- Whether the JDK distribution builds ZGC for that combination.

ZGC became a production-ready feature in JDK 15 under JEP 377. Therefore, on JDK 16 and later on supported HotSpot builds, enable ZGC with `-XX:+UseZGC`; there is no need to add `-XX:+UnlockExperimentalVMOptions` just to enable ZGC.

## 3. Checking JDK and Platform Combinations

ZGC is supported by operating system and architecture combination, not by operating system name alone. The table below shows upstream OpenJDK HotSpot support milestones:

| Operating System | Architecture | Production Support Started | Present in JDK 16? |
| --- | --- | --- | --- |
| Linux | x64 | JDK 15 | Yes |
| Linux | AArch64 | JDK 15 | Yes |
| Linux | PowerPC | JDK 18 | No |
| macOS | x64 | JDK 15 | Yes |
| macOS | AArch64 (Apple Silicon) | JDK 17 | No |
| Windows | x64 | JDK 15 | Yes |
| Windows | AArch64 | JDK 16 | Yes |

Notes when using the table:

- These are upstream ZGC support milestones; vendors may ship JDK builds with their own platform sets and support policies.
- A combination existing in upstream source does not guarantee every vendor releases binaries for that combination.
- On Windows x64, OpenJDK documentation states Windows 10 version 1803 or Windows Server 2019 or later is required.
- For macOS AArch64, support began in JDK 17; do not assume JDK 16 already supported Apple Silicon.
- Linux PowerPC was added in JDK 18 and was not in JDK 16.

If deploying JDK 25 or a newer JDK release, still check your vendor's support matrix and specific binary. Do not treat historical support milestones as proof that any arbitrary Linux distribution, kernel, or CPU is certified by a vendor.

### Checking the Environment Before Enabling

Run using the exact executable the service will use:

```bash
java -version
java -XshowSettings:properties -version
```

Record at least:

- `java.vendor`
- `java.vm.name`
- `java.vm.version`
- `os.name`
- `os.arch`
- JDK feature version and update/build
- Actual path to the service's binary

You can print basic info from an application:

```java
public final class RuntimeInfo {
    public static void main(String[] args) {
        System.out.println("Java version: " + Runtime.version());
        System.out.println("Vendor: " + System.getProperty("java.vendor"));
        System.out.println("VM: " + System.getProperty("java.vm.name"));
        System.out.println("VM version: " + System.getProperty("java.vm.version"));
        System.out.println("OS: " + System.getProperty("os.name"));
        System.out.println("Architecture: " + System.getProperty("os.arch"));
    }
}
```

Results from a build machine do not replace checking the production runtime. Containers, service managers, or startup scripts may invoke a different Java binary than the one first on `PATH`.

## 4. Enabling ZGC with -XX:+UseZGC

Basic syntax:

```bash
java -XX:+UseZGC -jar application.jar
```

To set heap limits and enable GC logging:

```bash
java -XX:+UseZGC -Xms2g -Xmx8g -Xlog:gc* -jar application.jar
```

The values `2g` and `8g` are illustrative examples only. Size the heap based on live set, allocation rate, container limits, and machine memory budget.

### Enabling ZGC in a Service Script

Linux script example:

```bash
#!/usr/bin/env bash
exec /opt/jdk/bin/java \
  -XX:+UseZGC \
  -Xms2g \
  -Xmx8g \
  -Xlog:gc*:file=/var/log/myapp/gc.log:time,uptime,level,tags \
  -jar /opt/myapp/application.jar
```

Ensure the log directory exists and the service user has write permissions. If the application runs in a container, set heap appropriately for the container memory limit; do not set `-Xmx` equal to the entire memory limit because the JVM also needs native memory, thread stacks, metaspace, code cache, and other components.

### Enabling ZGC in PowerShell

```powershell
& "$env:JAVA_HOME\bin\java.exe" -XX:+UseZGC -Xms2g -Xmx8g -Xlog:gc* -jar .\application.jar
```

Use the exact JDK verified to support ZGC on Windows and the target CPU architecture.

## 5. Differences Between Java 16 ZGC and Modern Generational ZGC

The collector option name remains `-XX:+UseZGC`, but ZGC modes have evolved across releases:

| JDK Version | ZGC Mode |
| --- | --- |
| JDK 16–20 | Non-generational ZGC |
| JDK 21–22 | Both non-generational ZGC and Generational ZGC; enable Generational ZGC with `-XX:+ZGenerational` |
| JDK 23 | Generational ZGC becomes default; non-generational mode is deprecated |
| JDK 24 and later | Generational ZGC only; non-generational mode removed |

### JDK 16

In JDK 16, enable ZGC with:

```bash
java -XX:+UseZGC -Xmx8g -Xlog:gc* -jar application.jar
```

This is non-generational ZGC. Do not add `-XX:+ZGenerational`; that option did not exist in JDK 16.

### JDK 21–22

Generational ZGC was introduced in JDK 21. If you want to enable the new mode on JDK 21–22 releases, use:

```bash
java -XX:+UseZGC -XX:+ZGenerational -Xmx8g -Xlog:gc* -jar application.jar
```

This is a version difference to keep in mind when reading older configurations. Do not copy this option to JDK 24 or later.

### JDK 23 and Later

Starting in JDK 23, Generational ZGC is the default when ZGC is selected. Starting in JDK 24, non-generational mode was removed under JEP 490. Thus, on modern JDKs, the command usually only needs:

```bash
java -XX:+UseZGC -Xmx8g -Xlog:gc* -jar application.jar
```

Do not pass `-XX:+ZGenerational` on JDK 24 or later; that option was removed along with the legacy mode. Also do not use experimental options or unlock flags from when ZGC was experimental in JDK 11–14.

## 6. Verifying the JVM Has Enabled ZGC

A launch command succeeding without errors is not enough to confirm the application is running with the intended collector. Check both the flags and logs of the actual process.

### Checking JVM Options

You can run a short-lived process:

```bash
java -XX:+UseZGC -version
```

This command verifies that the runtime accepts the option and can start. It does not test application load, classpath, native libraries, or long-term operation.

### Checking Process Flags

Find the application's PID and view flags:

```bash
jcmd <pid> VM.flags -all
```

Check the `UseZGC` value in the list. Run `jcmd` with the appropriate user or process permissions per OS policy.

### Checking GC Logs

Launch with:

```bash
-Xlog:gc*
```

In the logs, confirm the collector is ZGC and observe GC cycles. Logs also help spot collector initialization errors or heap-related warnings.

Do not rely only on the first log line. Observe while the application executes a representative workload.

## 7. Choosing an Appropriate Heap Size

For ZGC, `-Xmx` is one of the most important parameters. Because most GC work runs concurrently, the heap must hold the live set and provide enough headroom for allocations while GC is processing.

Consider:

- Live set after the application has warmed up.
- Allocation rate at normal and peak load.
- Sudden allocation bursts.
- Time needed for ZGC to complete a cycle.
- CPU available for the application and GC.
- Memory limit of the host or container.
- Native memory outside the Java heap.

If the heap is too small, the application may have to wait for GC to reclaim memory or suffer allocation stalls. If the heap is too large, the process may consume more RAM than necessary and reduce deployment density.

### Heap Configuration Example

```bash
java -XX:+UseZGC -Xms2g -Xmx8g -jar application.jar
```

- `-Xms2g`: initial heap size.
- `-Xmx8g`: maximum heap limit.

These are neither defaults nor universal recommendations. Measure live set and allocation rate before choosing parameters.

### SoftMaxHeapSize

ZGC supports the soft limit `-XX:SoftMaxHeapSize`. The JVM tries to keep the heap below this level while still allowing growth up to `-Xmx` if needed to avoid stalling the application due to lack of allocation space.

Example:

```bash
java -XX:+UseZGC \
  -Xmx8g \
  -XX:SoftMaxHeapSize=6g \
  -jar application.jar
```

Here, 6 GB is the soft target and 8 GB is the hard limit. Do not set a soft limit lower than the actual live set and expect ZGC to maintain it without impacting performance.

## 8. Balancing Latency with Returning Memory to the OS

ZGC can uncommit unused heap memory and return it to the operating system. This mechanism helps reduce footprint when the application is idle or memory demand drops.

Related options include:

| Option | Meaning |
| --- | --- |
| `-XX:+ZUncommit` | Enables uncommitting unused heap regions; enabled by default |
| `-XX:ZUncommitDelay` | Time a memory region must remain unused before becoming eligible to uncommit; default is typically 300 seconds |
| `-Xms` | Minimum/initial heap level |
| `-Xmx` | Maximum heap level |

Committing/uncommitting while the application runs can affect latency due to memory management operations and page faults. For extremely latency-sensitive workloads, you can try fixing heap size with `-Xms` equal to `-Xmx` and pre-touching memory at startup:

```bash
java -XX:+UseZGC \
  -Xms8g \
  -Xmx8g \
  -XX:+AlwaysPreTouch \
  -Xlog:gc* \
  -jar application.jar
```

This configuration requires full RAM upfront at startup and increases startup time. When `-Xms` equals `-Xmx`, the heap cannot shrink below the minimum, limiting the ability to return heap memory to the OS. Choose this only after measuring on a machine with a suitable memory budget.

## 9. Enabling Logging and Monitoring Latency

Unified logging is the current way to observe GC on modern JDKs.

### Basic GC Log

```bash
java -XX:+UseZGC -Xlog:gc -jar application.jar
```

### More Detailed GC Log

```bash
java -XX:+UseZGC -Xlog:gc* -jar application.jar
```

You can log to a file with timestamps:

```bash
java -XX:+UseZGC \
  -Xlog:gc*:file=gc.log:time,uptime,level,tags \
  -jar application.jar
```

Do not enable overly verbose logging in production without checking log volume, I/O cost, and retention policies.

### Metrics to Observe

| Metric | Why Monitor |
| --- | --- |
| GC pause duration | Confirms how long GC phases pause the application |
| GC cycle duration | Shows how long a collection cycle takes to complete |
| Allocation rate | Evaluates how fast the application creates objects |
| Live set | Volume of live objects remaining after GC |
| Heap used/committed | Distinguishes memory in use vs. memory committed |
| CPU utilization | Determines whether concurrent GC CPU cost competes for CPU |
| Allocation stalls | Detects when the application must wait for GC to allocate/reclaim |
| p50, p95, p99, p999 latency | Measures GC impact on actual experience |
| Throughput | Ensures reducing pauses does not lose too much processing capacity |

ZGC can reduce pauses, but it does not automatically fix excessive allocation rates, object retention, lock contention, or slow I/O. Read GC logs together with application metrics to find root causes.

## 10. Evaluating ZGC vs. Other Collectors

| Criterion | ZGC | G1 | Parallel GC |
| --- | --- | --- | --- |
| Primary goal | Very low latency | Balance throughput and pause goals | High throughput |
| GC work | Mostly concurrent | Mostly concurrent, with pause phases | Parallel collection with pauses |
| CPU overhead | Can be higher due to concurrent work | Workload-dependent | Concentrated during GC time |
| Best suited for | p99/p999-sensitive services, large heaps | General applications needing balance | Batch or throughput-first workloads |
| Trade-offs | Needs CPU and heap headroom | Pauses can be longer than ZGC | Pauses can be longer, but good throughput |

Do not switch to ZGC just because the heap is large or because the collector description mentions low latency. Compare using real workloads and identical resource limits.

## 11. Situations Where ZGC May Not Be Suitable

- Applications with small heaps and no strict pause requirements.
- CPU-constrained machines where concurrent GC competes with application threads.
- Containers with low memory limits lacking enough heap headroom and native memory.
- Batch workloads prioritizing throughput over latency.
- Runtime/vendor builds that do not support the OS/CPU combination.
- Applications whose allocation rate exceeds GC's processing capacity.
- Latency coming primarily from databases, networks, locks, or thread scheduling rather than GC.

In those cases, keep the current collector as a baseline, measure metrics, and then test ZGC in a repeatable environment.

## 12. Common Errors When Enabling ZGC

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Unrecognized VM option `UseZGC` | JVM or build lacks ZGC | Verify HotSpot, vendor, version, and OS/CPU |
| ZGC fails to initialize on macOS ARM with JDK 16 | ZGC on macOS AArch64 started in JDK 17 | Use a supported JDK/vendor build |
| ZGC unavailable on Linux PowerPC in JDK 16 | Upstream added this platform in JDK 18 | Upgrade JDK or choose a supported platform |
| Windows ARM64 lacks ZGC in JDKs older than 16 | Upstream support began in JDK 16 | Check specific build and vendor |
| `-XX:+ZGenerational` reported unrecognized on JDK 24+ | Option was removed along with non-generational mode | Use `-XX:+UseZGC` only |
| App runs but latency does not improve | GC is not the main cause or CPU/heap headroom is insufficient | Compare GC logs, allocation rate, and application metrics |
| CPU increases after enabling ZGC | Concurrent GC uses CPU while the app runs | Evaluate CPU capacity and workload; compare other collectors |
| Allocation stalls or OOM | Heap lacks headroom, large live set, or rapid allocation | Measure live set, increase heap appropriately, or fix allocation/retention |
| Container gets OOMKilled | `-Xmx` plus native memory exceeds memory limit | Reserve headroom for native memory and measure actual memory usage |
| Heap does not return memory as expected | `-Xms`, `ZUncommit`, or delay affects uncommitting | Check min/max heap and committed memory metrics |

## 13. ZGC Rollout Process

1. **Define latency targets:** record current p95/p99/p999 and service requirements.
2. **Verify runtime:** vendor, HotSpot build, JDK version, OS, and CPU architecture.
3. **Check platform support:** verify against upstream support tables and vendor certification matrices.
4. **Establish baseline:** run the current collector with identical data, load, and CPU/RAM limits.
5. **Enable ZGC in staging:** use `-XX:+UseZGC`, set initial heap with headroom, and enable `-Xlog:gc*`.
6. **Verify collector:** check startup logs and `jcmd <pid> VM.flags -all`.
7. **Run representative workload:** warm-up, normal load, peak load, and allocation spikes.
8. **Measure both latency and throughput:** compare GC pauses, CPU, heap, allocation stalls, and application latency.
9. **Adjust heap:** test `-Xmx`, `-Xms`, and soft limits when metrics indicate a need.
10. **Production canary:** roll out a portion of traffic, define rollback thresholds, and monitor.
11. **Scale out or roll back:** increase traffic share only when both latency and throughput targets are met.

### Decision Flowchart

```mermaid
flowchart TD
    A["Measure current latency and GC"] --> B{"Very low pause requirement?"}
    B -->|No| C["Keep current collector as baseline"]
    B -->|Yes| D["Check HotSpot, JDK, OS, and architecture"]
    D --> E{"Combination supports ZGC?"}
    E -->|No| F["Choose supported JDK/vendor/platform"]
    E -->|Yes| G["Launch with -XX:+UseZGC"]
    G --> H["Verify GC logs and VM flags"]
    H --> I["Run representative workload"]
    I --> J{"Latency met and throughput acceptable?"}
    J -->|Yes| K["Canary then expand"]
    J -->|No| L["Analyze heap, CPU, allocation, and GC"]
    L --> M["Tune or compare another collector"]
    M --> I
```

## 14. Pre-Release Checklist

| Item | Verification Question |
| --- | --- |
| JVM | Confirmed the runtime is HotSpot and the right vendor/build? |
| JDK | Does the version support the needed ZGC mode? |
| OS/CPU | Is the OS and architecture combination in the support matrix? |
| Windows | If using Windows x64, does the OS meet version requirements? |
| macOS | If using Apple Silicon, is the JDK from a version supporting AArch64? |
| Linux PowerPC | If this platform is needed, is the JDK from an appropriately supported version? |
| JVM flags | Using `-XX:+UseZGC` and removed legacy generational flags no longer needed? |
| Heap | Does `-Xmx` suffice for live set plus allocation headroom? |
| Container | Does heap sizing leave RAM for native memory and off-heap usage? |
| Logging | Are GC logs configured with timestamps and an appropriate retention policy? |
| Metrics | Tracking GC pauses, allocation rate, heap, CPU, and p99/p999? |
| Workload | Tested warm-up, peak load, and allocation spikes? |
| Canary | Are rollback thresholds defined if latency, throughput, or memory degrades? |

## 15. Practice Exercises

### Exercise 1 — Identify the Platform

Use `java -version` and `-XshowSettings:properties` to record vendor, VM name, OS, and architecture. Cross-check against the ZGC support table. Explain why JDK 16 does not support macOS AArch64 while JDK 17 does.

### Exercise 2 — Enable ZGC

Run a test application with `-XX:+UseZGC -Xmx2g -Xlog:gc*`. Confirm the collector appears in logs and the application executes its main functional flows.

### Exercise 3 — Compare Modes by JDK

Compare JDK 16, JDK 21, JDK 23, and JDK 24+: record the ZGC mode, the role of `-XX:+ZGenerational`, and why this flag is not used on JDK 24+.

### Exercise 4 — Check Heap Headroom

Measure live set and allocation rate in a test workload. Try two different `-Xmx` levels and observe allocation stalls, GC cycles, and p99 latency.

### Exercise 5 — Observe Uncommit

Run a workload that ramps load up and then down. Monitor committed heap and inspect the impact of `-XX:+ZUncommit` and `-XX:ZUncommitDelay` in a test environment. Do not change production parameters before measuring.

### Exercise 6 — Compare ZGC and G1

Run the same workload, data, and CPU/RAM limits with ZGC and G1. Compare p99/p999, throughput, CPU, heap, and GC time. Write conclusions based on service goals.

### Exercise 7 — Deployment Testing

Deploy ZGC to staging, enable GC logging, verify runtime flags, and run a canary. Write rollback criteria if latency, throughput, or memory usage misses thresholds.

## Official References

- [JEP 377 — ZGC: Production Ready](https://openjdk.org/jeps/377) — ZGC became a production-ready feature in JDK 15.
- [OpenJDK ZGC Project — Supported Platforms](https://wiki.openjdk.org/display/zgc) — upstream ZGC platforms and support milestones.
- [JEP 439 — Generational ZGC](https://openjdk.org/jeps/439) — Generational ZGC introduced in JDK 21.
- [JEP 474 — ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) — Generational ZGC became default in JDK 23.
- [JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — removed non-generational mode in JDK 24.
- [Java SE 25 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/25/gctuning/z-garbage-collector.html) — guide to heap sizing, uncommit, large pages, and logging.
- [Java SE 25 — Available Collectors](https://docs.oracle.com/en/java/javase/25/gctuning/available-collectors.html) — choosing a collector by performance goals.
- [Java SE 25 — java launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) — `-XX:+UseZGC` option and JVM parameters.

**Guiding Principle:** Enable `-XX:+UseZGC` only after verifying the HotSpot build and JDK/OS/CPU combination. On JDK 16, ZGC is non-generational; from JDK 23 Generational ZGC is default and from JDK 24 it is the only mode. Evaluate with real workloads, sufficient heap headroom, and latency/throughput measurements before deploying to production.
