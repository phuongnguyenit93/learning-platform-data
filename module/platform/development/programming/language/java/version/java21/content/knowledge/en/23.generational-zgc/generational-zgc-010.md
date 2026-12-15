# Measure Before Tuning GC Threads or Advanced Parameters

Generational ZGC is designed to self-tune to the load, so most applications do not need manual GC thread counts or a barrage of JVM flags. Before tuning, measure application response time, allocation rate, heap headroom, young/old cycle activity, allocation stalls, and GC CPU consumption. Only change a parameter when metrics reveal a specific problem that parameter can address.

Within the scope of `JAVA_VERSION_JAVA21` (Java 21), Generational ZGC was introduced via JEP 439. On JDK 21, this mode must be enabled with `-XX:+UseZGC -XX:+ZGenerational`; `-XX:+UseZGC` alone still selects non-generational ZGC. This is a version-specific difference: from JDK 23 onward, generational mode became the default; from JDK 24 onward, non-generational mode and the `ZGenerational` option were removed. When operating on newer JDKs, do not copy JDK 21 transition flags into new configurations.

## Why Should You Avoid Tuning GC Threads Right Away?

ZGC performs most collection work concurrently with the application. GC workers need CPU to mark, relocate, and reclaim memory while application threads keep allocating. HotSpot automatically chooses GC worker thread counts based on CPU capacity and runtime characteristics.

Changing the GC thread count involves a clear trade-off:

- Increasing concurrent threads can help GC finish faster and keep pace with allocation rate, yet also takes more CPU away from the application.
- Decreasing threads can leave more CPU for the application while GC runs, yet GC may not reclaim memory fast enough; when the heap lacks headroom, the application can hit allocation stalls.
- On containers with CPU limits, configuring threads based on host core counts instead of the quota actually granted to the container can increase CPU contention.

Therefore, you cannot conclude "more GC threads is always better." Determine whether the bottleneck is GC lacking CPU, the application saturating CPU, insufficient heap headroom, or a sudden jump in allocation rate.

## How Should Generational ZGC Be Observed?

Generational ZGC splits the heap into two generations:

- **Young generation:** where new objects are allocated; collected frequently because most objects die early.
- **Old generation:** where long-lived objects are retained; collection cycles run less frequently.

In logs and metrics, separate young from old activity. An application may have many minor/young cycles and very few major/old cycles; that is not automatically abnormal. Examine cycle durations, reclaimed memory volume, allocation rate, and request latency impact together.

In particular, do not look solely at stop-the-world pauses. ZGC has concurrent work phases; when GC falls behind allocation, application threads may have to wait for memory to be reclaimed. Allocation stalls can drive up latency even while GC pause charts look very low.

## Collecting a Baseline Before Changing Configuration

A useful baseline should be collected under representative load and comparable conditions. Record at least the following metric groups:

| Metric group | What to observe | Question to answer |
| --- | --- | --- |
| Application latency | p50, p95, p99, p99.9; timeouts and error rate | Are users actually experiencing latency spikes? |
| Throughput | Requests/transactions per second; completed tasks | Is GC reducing overall processing capacity? |
| Allocation | Allocation rate, objects created over time, bursts | Is the application allocating faster than GC can keep up? |
| Heap | Heap used, live set, committed memory, headroom to `-Xmx` | Is there enough space for allocations while GC runs? |
| Generational cycles | Count and duration of young/old cycles, corresponding pauses | Which generation is driving significant cost? |
| Allocation stalls | Count, total duration, and length of stalls | Are application threads waiting for GC to free memory? |
| CPU | Process/container CPU, CPU throttling, GC and application time | Is GC starved of CPU or competing with the application for CPU? |
| Off-heap memory | RSS/container memory, native memory, metaspace, direct buffers | Is memory pressure coming from outside the Java heap? |

Do not rely solely on GC count or total pause time for evaluation. For instance, more young cycles can be a normal response to a high allocation rate; what matters is whether those cycles reclaim enough memory and keep latency within SLOs.

## Enabling GC Logs and Java Flight Recorder

Unified logging is the direct way to view GC cycles, pauses, allocation stalls, and related details. On JDK 21, detailed GC logging can be enabled with:

```bash
java \
  -XX:+UseZGC -XX:+ZGenerational \
  -Xlog:gc*:file=gc.log:time,uptime,level,tags \
  -jar application.jar
```

Log paths should be configured with sizing and rotation policies suited to the deployment environment. When less detail is needed, start with `-Xlog:gc:file=gc.log` and increase verbosity during investigation. Do not leave broad logging enabled long-term without controlling file size and I/O cost.

Java Flight Recorder (JFR) complements this with views of GC, allocations, CPU, and JVM activity. You can capture a profile while running the application:

```bash
java \
  -XX:+UseZGC -XX:+ZGenerational \
  -XX:StartFlightRecording=filename=gc-profile.jfr,settings=profile,dumponexit=true \
  -jar application.jar
```

Analyze the JFR file with Java Mission Control or a compatible tool. JFR helps correlate GC timing with allocations and application activity; GC logs provide a detailed chronological sequence of events. Both data sources complement each other.

When you need to confirm which flags the JVM is actually running with, use `jcmd`:

```bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
```

Replace `<pid>` with the JVM's process ID. Inspect both the command line, flags accepted by the JVM, and the actual runtime configuration; manifest files or startup scripts may differ from the running process.

## Reading Allocation Stalls Instead of Looking Only at Pauses

An allocation stall happens when an application thread needs to allocate yet GC has not created sufficient usable memory regions in time. This is a signal to investigate allocation rate, heap headroom, and collection speed.

When stalls appear, check in order:

1. Is the heap approaching `-Xmx`?
2. Is the live set growing abnormally or is there a memory leak?
3. Did the allocation rate spike sharply compared to baseline?
4. Are GC cycles stretching out due to lack of CPU or changed workload?
5. Is the container experiencing CPU throttling or CPU contention with other workloads?
6. Is the application retaining too many objects, buffers, or caches so the live set cannot shrink?

If the live set already fills most of the heap, adding GC threads cannot reclaim reachable objects. If the container lacks CPU, adding GC threads can worsen throttling. If allocation bursts are the cause, review the workload, batching, object churn, and heap headroom instead of merely altering worker counts.

## Evaluating `-XX:ConcGCThreads`

`-XX:ConcGCThreads` controls the number of threads used for concurrent GC work. When unset, HotSpot selects a value automatically based on available CPUs and collector policy. This heuristic is usually an appropriate starting point.

Only test setting this flag when data indicates GC lacks processing capacity or is consuming too much CPU relative to application goals. Syntax example:

```bash
java -XX:+UseZGC -XX:+ZGenerational -XX:ConcGCThreads=4 -jar application.jar
```

The value `4` is only a syntax illustration, not a default recommendation. The right value depends on CPU quota, concurrent requests, allocation rate, live set, and other workloads on the same host.

When benchmarking, compare at least the default configuration against a few reasoned values. Keep workload, heap, CPU limits, and input data unchanged; change one variable at a time. Evaluate simultaneously:

- Do GC cycles become shorter or do allocation stalls decrease?
- Do application p99/p99.9 latency and throughput improve?
- Does application CPU drop because GC takes extra time?
- Does the container exhibit increased throttling, context switching, or queueing?

If GC cycles run faster yet p99 latency or throughput degrades, that change fails operational goals. Reverting to the automatic value is the right choice if there is no overall improvement.

## Checking Heap Headroom Before Tuning Other Parameters

With a concurrent collector like ZGC, the heap needs enough room to hold the live set and allocations occurring while GC works. `-Xmx` is the maximum heap limit and is usually the most important parameter to evaluate.

For example, `-XX:SoftMaxHeapSize` sets a soft limit ZGC tries to maintain. This is not a hard limit; ZGC can still exceed the soft limit, up to `-Xmx`, if needed to avoid stalling the application due to memory shortage.

```bash
java \
  -XX:+UseZGC -XX:+ZGenerational \
  -Xms2g -Xmx8g -XX:SoftMaxHeapSize=6g \
  -jar application.jar
```

The numbers only illustrate combining hard and soft heap limits. Choose them based on live set, allocation bursts, container memory limits, and memory reserved for native memory; do not set `-Xmx` to all container RAM if the JVM still needs off-heap memory.

If heap headroom is lacking, first determine whether `-Xmx` can be raised within resource limits or whether allocations/live set can be reduced. Increasing `ConcGCThreads` cannot substitute for providing enough memory for the workload.

## Advanced Parameters and Trade-Offs

Only consider the flags below when metrics pinpoint the corresponding issue:

| Parameter | Primary effect | When to consider trying |
| --- | --- | --- |
| `-XX:SoftMaxHeapSize` | Sets a soft target for heap size; ZGC can still exceed it to avoid allocation problems | Need to balance footprint and headroom |
| `-XX:-ZUncommit` | Disables returning unused heap pages to the operating system | Measured commit/uncommit causing latency and RAM budget is sufficient |
| `-XX:ZUncommitDelay` | Adjusts how long memory must stay unused before becoming eligible for uncommit | Want to balance footprint against re-commit cost |
| `-XX:+AlwaysPreTouch` | Touches heap pages before the application receives them; increases startup time | Want to shift page-fault/memory-prep cost to startup and measured a latency benefit |
| `-XX:ZAllocationSpikeTolerance` | Sets a factor for how large an allocation spike ZGC anticipates | Measured recurring allocation bursts and understand heap impact |
| `-XX:ZCollectionInterval` | Sets the maximum interval between GC cycles | Only for documented specialized requirements; do not use as a cure for allocation stalls |

These parameters can affect memory, CPU, startup, or GC frequency. Do not toggle several at once in a single deployment because it becomes impossible to tell which change produced the outcome.

In particular, do not copy generational settings from G1 or Parallel GC—such as `-Xmn`, `-XX:NewSize`, `-XX:MaxNewSize`, or `-XX:NewRatio`—to control Generational ZGC's young/old generations. ZGC manages generation sizes itself; use APIs and flags documented for the exact collector and JDK in use.

## Distinguishing Configuration by JDK Version

Generational ZGC underwent a major change across JDK releases. The table below helps avoid keeping transition flags after upgrading:

| Version | How to enable / default mode |
| --- | --- |
| JDK 21–22 | `-XX:+UseZGC -XX:+ZGenerational` to enable Generational ZGC; `-XX:+UseZGC` alone still selects non-generational mode |
| JDK 23 | Generational ZGC becomes default when using `-XX:+UseZGC`; non-generational mode is deprecated |
| JDK 24 and later | Only Generational ZGC remains; the `ZGenerational` option has been removed |

Thus, in Java 21 documentation, `-XX:+ZGenerational` is required to describe how to run properly on JDK 21. When deploying on newer JDKs, check documentation for that version and remove flags that were dropped. Do not add `-XX:+UnlockExperimentalVMOptions` from very old ZGC guides dating back to when ZGC was experimental in early JDKs; ZGC became a production feature in JDK 15.

## Comparable Benchmarking Workflow

1. **Verify collector and version.** Record JDK vendor/build, confirm Generational ZGC is running, and save all JVM flags.
2. **Establish a baseline.** Use the same data, concurrency, duration, warm-up, and CPU/RAM limits as the target environment.
3. **Collect GC logs and JFR.** Save allocation rate, young/old cycles, pauses, allocation stalls, CPU, and heap headroom.
4. **Compare against SLOs.** Identify which latency percentile, throughput, or footprint misses targets.
5. **Find root causes.** Distinguish heap shortage, allocation bursts, GC lacking CPU, CPU throttling, large live set, and memory leaks.
6. **Form a hypothesis.** Example: slightly increasing `ConcGCThreads` may help GC keep pace with allocations while spare CPU exists.
7. **Change one parameter.** Hold other conditions constant and re-run multiple times to reduce noise.
8. **Compare full results.** Inspect p99/p99.9 latency, throughput, allocation stalls, GC CPU, heap, and container memory; do not compare pauses alone.
9. **Keep or revert.** Only keep a change when it improves the target without significant regressions in other metrics.
10. **Save the verified configuration.** Record JDK build, flags, workload, and metrics so future upgrades can re-compare.

## When Should You Stop Tuning?

If latency and throughput already meet SLOs, there are no significant allocation stalls, the heap has reasonable headroom, and footprint is within limits, continuing to tweak GC threads or advanced flags can just make the system harder to operate. The goal is meeting application requirements with an understandable, stable configuration—not optimizing individual GC metrics in isolation.

Generational ZGC self-tunes GC thread counts and generation sizes. Start with a simple configuration, measure with GC logs/JFR under realistic load, check heap headroom and allocation stalls, and only then test `ConcGCThreads` or advanced parameters. On Java 21, remember to enable generational mode explicitly; when upgrading to JDK 23/24 or later, update flags per default changes and remove dropped options.

## References

- [Oracle: The Z Garbage Collector — JDK 21](https://docs.oracle.com/en/java/javase/21/gctuning/z-garbage-collector2.html)
- [Inside Java: Introducing Generational ZGC](https://inside.java/2023/11/28/gen-zgc-explainer/)
- [Oracle: The java Command — JDK 21](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html)
- [Oracle: JDK 23 Release Notes — Generational ZGC by Default](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html)
- [Oracle: Significant Changes in JDK 24 — Remove Non-Generational ZGC](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html)
