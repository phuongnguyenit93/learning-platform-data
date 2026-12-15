# Separating Improvements from Java 16 from Modern JDK ZGC Generations

Java 16 improved the Z Garbage Collector (ZGC) by moving thread-stack processing to concurrent phases, under JEP 376. This change reduced the work that must be performed during safepoints, which is especially useful for applications with many threads or large stacks. It was an improvement to how ZGC processes root references; it was not yet Generational ZGC.

Generational ZGC appeared later in JDK 21 under JEP 439. Starting in JDK 23, generational mode became the default for ZGC; JDK 24 removed the non-generational mode. Therefore, when using ZGC on modern JDKs, understand the Java 16 improvement accurately in its historical context while configuring and operating ZGC under the current generational model.

## 1. What Does ZGC Aim For?

ZGC is a HotSpot garbage collector designed for applications requiring low latency, even with large heaps. ZGC performs most memory marking and reclamation work concurrently with application threads. The goal is to keep application pauses short and largely independent of heap size.

Three concepts should be distinguished:

- **GC pause:** the duration application threads are paused so the JVM can perform work requiring a safepoint.
- **GC cycle:** the entire collection cycle, including both concurrent phases and phases requiring short pauses.
- **Application latency:** the time a user or system must wait for an operation to complete.

Short GC pauses can help reduce tail latency, but they do not guarantee every request is fast. Requests can still be slow due to CPU contention, locks, I/O, scheduling, allocation stalls, networking, or application code.

ZGC aims to reduce the impact of garbage collection on latency. It does not turn an application into a system with zero pauses or unlimited memory.

## 2. Java 16 Improvement: Concurrent Thread-Stack Processing

Under JEP 376, Java 16 moved ZGC's thread-stack processing from safepoints to concurrent phases.

Before this change, processing thread stacks was part of the work required when the JVM brought the application to a safepoint. Processing time could depend on thread count and the amount of data to scan on stacks. For applications with many threads, this work could contribute significantly to pauses.

Java 16 allows ZGC to process thread stacks concurrently with the application. As a result, stack scanning no longer has to be completed entirely inside a single safepoint as before. This change helps reduce pause times and makes pauses less dependent on thread count.

Practical significance:

- Applications with many threads can reduce the pause portion related to stack processing.
- Large thread stacks no longer force all stack-scanning work into the same pause window as before.
- ZGC can continue processing stacks during concurrent phases while application threads remain active.
- This is an internal HotSpot improvement; applications do not need to call new APIs or change how Java code is written.

JEP 376 focuses on thread-stack processing. It should not be interpreted as meaning all GC activities run concurrently or that ZGC no longer needs safepoints. Some work still requires short synchronization points, and the JVM can still pause application threads for other activities.

## 3. Why Does Thread-Stack Processing Affect Latency?

Thread stacks contain references to objects the thread is using. When GC marks live objects, the JVM must identify root references so it does not mistakenly reclaim objects that are still reachable.

Sources of root references include:

- References in stack frames of running threads.
- References in registers managed by the JVM at appropriate points.
- Static fields and related runtime structures.
- Other roots managed by the JVM.

If stack processing must occur during a safepoint, pauses can grow as thread count or stack volume increases. Moving this work to concurrent phases reduces the amount of work that must finish during a pause.

You can visualize the difference:

```text
Before the improvement:
Application runs ---------[ Safepoint: process thread stacks ]---------> resumes
                            <------ pause ------>

From Java 16 with ZGC:
Application runs --[ short safepoint ]-- runs while GC processes stacks concurrently
                                         [ concurrent work ]
```

The diagram only illustrates moving thread-stack processing out of safepoints. It does not fully describe every phase of the ZGC cycle.

## 4. The Java 16 Improvement Is Not Generational ZGC

This is an important distinction when reading ZGC documentation across versions.

Java 16 improved **how ZGC processes thread stacks**. Generational ZGC changed **how the heap is organized and collected by object age**. The two improvements solve two different problems:

| Aspect | Java 16 Improvement | Generational ZGC |
|---|---|---|
| Main change | Concurrent thread-stack processing | Splits heap into young generation and old generation |
| Goal | Reduce work during safepoints | Collect short-lived objects more efficiently |
| JEP | JEP 376 | JEP 439 |
| First release | Java 16 | JDK 21 |
| Scope | Thread-stack processing in ZGC | Strategy for managing and collecting objects by age |

A modern JVM can use the thread-stack processing improvements introduced in Java 16 together with the Generational ZGC model added later. Do not refer to concurrent thread-stack processing as Generational ZGC.

## 5. Generational ZGC Appeared in JDK 21

JEP 439 introduced Generational ZGC in JDK 21. The core idea is based on common object characteristics in applications:

- Many objects live only for a short time.
- A small fraction of objects live longer and survive across many GC cycles.
- Collecting young objects frequently can be more efficient than processing the entire heap the same way.

Generational ZGC divides the heap into two generations:

- **Young generation:** holds newly created and younger objects. This generation is collected more frequently.
- **Old generation:** holds longer-lived objects that survive across young generation collections.

Separating generations lets GC focus work on young objects, which typically have a high reclamation rate. Long-lived objects are processed on a schedule suited to the old generation.

Per JEP 439's goals, Generational ZGC aims to reduce allocation stalls, heap memory overhead, and GC CPU overhead while maintaining ZGC's very low pause targets.

## 6. Key Milestones to Remember

| JDK Version | ZGC-Related Change | Current Significance |
|---|---|---|
| Java 16 | JEP 376: concurrent thread-stack processing | Foundational improvement reducing the pause portion caused by stack processing |
| JDK 21 | JEP 439: Generational ZGC introduced | Beginning of the young/old generation model |
| JDK 23 | JEP 474: Generational ZGC becomes default mode | Default behavior switches to generational |
| JDK 24 | JEP 490: non-generational mode removed | ZGC continues on the generational model |

The Java 16 milestone explains why ZGC pauses improved. For new deployments, use a supported JDK and follow that version's documentation. On JDK 24 and later, there is no longer an option to revert to non-generational ZGC.

## 7. Configuring ZGC on Modern JDKs

On modern JDKs with Generational ZGC, select the collector with the option:

```bash
java -XX:+UseZGC -jar application.jar
```

Starting in JDK 24, ZGC has only generational mode. Therefore, there is no need to add a flag to switch to generational mode when running on those JDKs.

If you need to set heap limits, use standard heap options suited to the workload and container/host limits, for example:

```bash
java -XX:+UseZGC -Xms2g -Xmx8g -jar application.jar
```

The numbers above are only illustrative. Do not copy heap sizes into production without measuring actual needs. `-Xms` and `-Xmx` must fit within total memory limits alongside native memory, thread stacks, direct buffers, and other process components.

Do not rely on transitional flags used to opt into Generational ZGC in early JDKs. Verify the runtime version and option documentation for the exact JDK being deployed before placing JVM flags into production configurations.

## 8. Observing GC Pauses and Safepoints

Unified Logging is the current way to collect GC and safepoint logs. Example:

```bash
java -XX:+UseZGC -Xlog:gc*,safepoint -jar application.jar
```

Logs help analyze:

- Start and end times of GC cycles.
- GC phases and their durations.
- Safepoint durations.
- Heap occupancy before and after collection phases.
- Allocation rate and signs that GC is not keeping up with allocation speed.

Do not look only at GC summary lines. Compare pauses and safepoints with application latency over the same time window. If requests are slow while GC pauses are short, the cause may lie in CPU, locks, I/O, networking, or allocation stalls.

Detailed log formats can change between JDK versions. When writing automated log parsers, identify the runtime version and avoid depending on a single fixed log string.

## 9. Using jcmd and JFR for Investigation

`jcmd` is a tool for sending diagnostic commands to a running JVM. You can list the commands supported by the JVM:

```bash
jcmd <pid> help
```

Some useful commands depending on JDK version:

```bash
jcmd <pid> GC.heap_info
```

```bash
jcmd <pid> VM.flags
```

`GC.heap_info` provides heap information published by the JVM; `VM.flags` confirms which options are currently in effect. Not every collector or every JDK build reports the exact same set of metrics.

Java Flight Recorder (JFR) helps capture runtime events to correlate GC with application activity. You can start a recording using a built-in profile configuration:

```bash
jcmd <pid> JFR.start name=latency settings=profile duration=5m filename=latency.jfr
```

The sample command creates a five-minute recording; verify exact syntax and options using `JFR.start` help on the actual JDK. When analyzing, inspect GC, safepoint, thread scheduling, allocation, and CPU events to find correlations with latency.

You can check the exact syntax of this command on the running process with:

~~~bash
jcmd <pid> help JFR.start
~~~

## 10. When Should You Consider ZGC?

ZGC is well suited to evaluate when an application has tight latency requirements, a large heap, or GC pause times make up a significant portion of tail latency.

Cases worth testing:

- Request-handling services needing stable p99/p99.9.
- Applications holding large heaps that cannot tolerate long pauses.
- Systems with high allocation rates.
- Applications with many short-lived objects that can benefit from Generational ZGC.
- Workloads with strong fluctuations where GC pauses need to be observed under realistic conditions.

However, choosing ZGC does not automatically make an application faster. ZGC uses CPU for concurrent work. If CPU is already saturated, concurrent GC can compete for resources with application threads. Another collector may better fit a specific workload, throughput target, or resource limit.

Benchmark using the same data, same load, same heap budget, and same machine/container conditions. Compare throughput, p50/p95/p99/p99.9 latency, GC pauses, CPU utilization, allocation stalls, and memory footprint.

## 11. Evaluating the Java 16 Improvement in Modern Systems

To determine whether thread-stack processing improvements matter for an application, look for evidence rather than just the JDK version.

A measurement procedure:

1. Record thread counts and stack sizes in a representative workload.
2. Collect GC logs and safepoint logs.
3. Measure request p95/p99/p99.9 latency over the same period.
4. Inspect safepoint times and ZGC phases.
5. Compare results across supported JDKs while keeping workload and appropriate configuration constant.
6. Check CPU overhead and throughput to avoid optimizing pauses at the expense of overall processing capacity.

JEP 376 solves one component of pauses. If remaining pauses are already very short while requests remain slow, continue investigating other latency sources rather than expecting GC to fix every issue.

## 12. Common Misconceptions

**Thinking Java 16 introduced Generational ZGC.** Java 16 brought concurrent thread-stack processing into ZGC. Generational ZGC was introduced in JDK 21.

**Thinking concurrent thread-stack processing removes all safepoints.** The change moves stack processing to concurrent phases; ZGC still has short synchronization points.

**Equating GC pauses with request latency.** Short pauses do not rule out allocation stalls, CPU contention, locks, or slow I/O.

**Thinking ZGC is always faster than other collectors.** ZGC optimizes for low latency targets; throughput and CPU cost must be measured by workload.

**Using transitional configurations from JDK 21/22 on modern JDKs.** Early experimental or mode-switching options are no longer necessary configuration. On JDK 24 and later, ZGC has only generational mode.

**Looking only at heap occupancy.** Monitor GC cycles, safepoints, CPU, allocation rate, and application latency.

**Increasing heap size to solve every GC problem.** A larger heap may change GC frequency, but it does not fix CPU saturation, allocation pressure, or classloader/resource leaks.

**Concluding success from a single benchmark run.** Multiple stable runs, representative load, and identical comparison conditions are needed.

## 13. Summary

- Java 16 improved ZGC with concurrent thread-stack processing under JEP 376.
- This change moves thread-stack processing out of safepoints, reducing the pause portion related to stacks.
- JEP 376 is not Generational ZGC and does not eliminate all safepoints.
- Generational ZGC was introduced in JDK 21 under JEP 439.
- Generational mode became the default in JDK 23 under JEP 474.
- JDK 24 removed non-generational mode under JEP 490.
- On modern JDKs, use `-XX:+UseZGC` to select ZGC; no transitional flag is needed to enable generational mode.
- Use Unified Logging, `jcmd`, and JFR to observe GC, safepoints, and application impact.
- Measure pauses, tail latency, throughput, CPU, and allocation stalls together.
- Choose a collector based on workload and operational goals, not merely on name or JDK version.

The Java 16 improvement was an important step helping ZGC reduce the work required when the application pauses at safepoints. Generational ZGC later added an age-based collection strategy. When operating on modern JDKs, understand these two layers of improvement separately, use current configurations, and measure impact on real workloads.

## References

- [JEP 376 – ZGC: Concurrent Thread-Stack Processing](https://openjdk.org/jeps/376) — thread-stack processing improvement in Java 16.
- [JEP 439 – Generational ZGC](https://openjdk.org/jeps/439) — introduced young and old generations in JDK 21.
- [JEP 474 – ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) — made generational mode default in JDK 23.
- [JEP 490 – ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — removed non-generational mode in JDK 24.
- [Z Garbage Collector – Java Virtual Machine Guide](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html) — guide to using and observing ZGC on modern JDKs.
