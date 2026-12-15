# Java 23 Switches ZGC's Default Mode to Generational

## Objectives

After this lesson, you will be able to:

- Explain the meaning of ZGC switching to generational mode by default in JDK 23.
- Describe the roles of the young generation and old generation during garbage collection.
- Distinguish the change in JDK 23 from the current state starting in JDK 24 and later.
- Enable ZGC, read basic logs, and evaluate whether this collector is suitable for an application.

## ZGC and the Significance of the Change in Java 23

ZGC (Z Garbage Collector) is a HotSpot garbage collector designed for applications that require low latency. Most of ZGC's expensive work is performed concurrently with application threads. As a result, application pause times caused by GC can be kept very short and much less dependent on heap size compared to collectors that must stop the application for long periods.

JEP 474, introduced in JDK 23, changes the **default mode inside ZGC** to generational ZGC. When an application selects ZGC using `-XX:+UseZGC`, the JVM uses generational mode without needing an additional option to enable it. JDK 23 also marked the non-generational mode as deprecated, with plans to remove it in a later release.

An important distinction: JEP 474 does not mean that all Java applications automatically use ZGC. The `-XX:+UseZGC` option remains the way to instruct the JVM to use ZGC. The JDK 23 change only determines which generational model ZGC uses when ZGC is selected.

### Status by JDK Version

| Version | Change | Configuration Implication |
|---|---|---|
| JDK 21 | Generational ZGC was introduced via JEP 439. | This marks the introduction of the generational design. |
| JDK 23 | JEP 474 switched ZGC's default to generational mode and deprecated non-generational mode. | When `-XX:+UseZGC` is enabled, generational mode is used by default. |
| JDK 24 and later | JEP 490 removed non-generational mode and the `ZGenerational` option. | ZGC only has generational mode; use `-XX:+UseZGC` to select ZGC. |

Therefore, when reading older documentation or configurations, pay attention to the JDK version that the documentation refers to. Examples requiring enabling or disabling `ZGenerational` belong to the transition period and are no longer appropriate for current JDKs. Starting in JDK 24, this option was removed; do not add `-XX:+ZGenerational` or `-XX:-ZGenerational` to new runtime configurations.

## Why Does ZGC Use Generations?

The generational design is based on the *weak generational hypothesis*: in many applications, most objects exist only for a short time. For example, an HTTP request may create request objects, DTOs, iterators, temporary strings, and intermediate collections. Once request processing finishes, many of those objects are no longer referenced and can be reclaimed.

Other objects live longer, such as caches, loaded configurations, sessions, or shared data. If a collector had to process the entire set of objects in the heap on every cycle, it would waste effort on older objects that are still alive. Generations allow the JVM to prioritize the part of the heap that contains many new objects that quickly become garbage.

Generational ZGC divides the heap into two logical generations:

- **Young generation:** contains newly allocated objects. This is typically where the object mortality rate is high, so ZGC can collect this generation more frequently.
- **Old generation:** contains objects that have survived long enough or through enough collection cycles to be promoted to the old generation. ZGC collects this generation on demand, rather than processing it in every young object collection cycle.

Objects still referenced after a young generation collection cycle can continue to be retained; when they reach an age threshold tuned by the JVM, the objects are promoted to the old generation. Whether an object is long-lived is determined by the JVM based on the actual state of the application, not by developers manually assigning a generation to each object.

```mermaid
flowchart TD
    A[Application allocates object] --> B[Young generation]
    B --> C{Object still alive after GC?}
    C -->|No| D[Reclaim object memory]
    C -->|Yes| E[Retain and track age]
    E --> F[Reach promotion threshold]
    F --> G[Old generation]
    G --> H[Collect old generation when needed]
```

The diagram illustrates the conceptual flow. The JVM automatically manages resizing the generations, the number of GC threads, and the promotion thresholds; the application does not need to move objects manually or decide when to collect.

## Benefits and Limitations to Understand Properly

Generational ZGC takes advantage of the fact that many objects die young to reduce the amount of work required per collection. The design goals of JEP 439 compared to non-generational ZGC include:

- Reducing the risk of the application having to wait for GC to free memory when the allocation rate spikes (*allocation stalls*).
- Reducing the amount of reserve heap memory headroom needed for GC to keep up with the allocation rate.
- Reducing the CPU consumed by garbage collection activities.

This design retains ZGC's low-latency goal. However, these benefits are design goals and performance trends, not a guarantee that every application will become faster by the same proportion. Results depend on object lifetime distribution, allocation rate, live data volume, heap capacity, and CPU resources allocated to the process.

ZGC also does not completely eliminate application pauses. Some steps still require coordination with application threads; the goal is to keep those pauses very short. In addition, concurrent GC still consumes CPU. If an application is too tightly CPU-constrained, GC may lack the resources to collect as fast as the allocation rate.

Therefore, you should not choose ZGC solely because of a large heap or because you want to reduce every kind of latency. ZGC is suitable when response latency is a high priority, but you must measure throughput, CPU, and memory to confirm the choice.

## Enabling ZGC on Current JDKs

In JDK 23, generational ZGC is the default mode when ZGC is enabled. From JDK 24 onward, it is the only mode of ZGC. Basic configuration:

```bash
java -XX:+UseZGC -Xmx6g -Xlog:gc -jar app.jar
```

In this example:

- `-XX:+UseZGC` instructs the JVM to use ZGC.
- `-Xmx6g` sets the maximum heap limit to 6 GB. This is only an illustrative value; choose it based on live data volume, allocation rate, and the memory limits of the deployment environment.
- `-Xlog:gc` enables basic GC logging to observe collection cycles.

When more detailed diagnostic information is needed, `-Xlog:gc*` can be used. Detailed logs can generate a large amount of data, so you should limit the duration or configure appropriate output settings in production environments.

No extra generational flag is needed on current JDKs. In particular, do not keep `-XX:+ZGenerational` or `-XX:-ZGenerational` flags in JDK 24+ configurations because the `ZGenerational` option has been removed.

## Tuning and Monitoring Performance

ZGC is designed to be self-adaptive. While the application runs, the JVM tunes the size of generations, the number of GC threads, and object age thresholds. Therefore, the most useful starting point is usually providing enough maximum heap and measuring real load, rather than manually fixing all internal collector parameters.

### Providing Sufficient Heap Headroom

Because ZGC performs much of its work concurrently, the application continues allocating while GC is running. The heap needs enough room for:

1. The live set of objects that the application must keep.
2. The volume of new objects allocated while GC completes its work.
3. Fluctuations in the allocation rate during sudden traffic spikes.

If `-Xmx` is too low relative to the live set and allocation rate, GC may not reclaim memory fast enough; the application risks waiting on allocations. Increasing the heap can help, but an overly large heap also increases memory usage and can affect deployment density. A balance must be found using the application's metrics.

When running in a container, do not set `-Xmx` equal to the entire container memory limit. The JVM also needs native memory, metadata, thread stacks, code cache, and other areas outside the Java heap. Leave appropriate headroom for the process and the actual limits of the platform.

### Reading GC Logs

Start with `-Xlog:gc` to observe the frequency and duration of GC events. When investigating root causes, enable `-Xlog:gc*` in a controlled run to inspect more information about phases and the heap.

When reading logs, examine together:

- The frequency and duration of young and old collections.
- Heap usage before and after GC, as well as any upward trend in live data volume.
- Signs of the application experiencing allocation stalls or GC running continuously.
- CPU dedicated to GC and remaining CPU for application threads.
- Application response latency, especially the p95 and p99 percentiles.

Do not conclude that ZGC is better based solely on pause times. A configuration with short pauses that consumes excessive CPU or reduces throughput may still not meet service requirements.

### Practical Evaluation Process

1. Choose a workload representative of normal traffic and peak hours; keep data and run conditions identical across test runs.
2. Run the application with ZGC and collect GC logs, CPU, memory, throughput, and p95/p99 latency.
3. Run long enough to pass the warm-up phase and obtain steady-state data.
4. Compare against the current collector using product metrics, not just GC count or pause duration.
5. Re-test whenever changing the JDK, CPU limits, memory limits, or load characteristics, as those changes can alter results.

## When Should You Consider ZGC?

ZGC is worth testing when an application has one or more of the following characteristics:

- Requires low response times and is sensitive to GC-induced pauses.
- Has a large heap or a large live set, making long pauses a risk.
- Has a high allocation rate and many short-lived objects.
- Has sufficient CPU and memory for GC to run concurrently with the application.

If the primary goal is maximum throughput, the application is relatively insensitive to pauses, or the environment has a very tight CPU budget, measure and compare ZGC with other collectors on the exact workload. There is no single optimal collector for every kind of application.

Switching to ZGC usually does not require modifying Java application code. However, when upgrading the JDK, you need to review JVM arguments, GC logs, dashboards, and alert thresholds. The exact same `-XX:+UseZGC` configuration can lead to different collection behavior across JDK generations because JDK 23 changed the default mode.

## Notes When Upgrading JDK

- **From JDK 21/22 to JDK 23:** generational mode becomes the default when ZGC is selected. Re-evaluate performance and how GC logs are interpreted after upgrading.
- **From JDK 23 to JDK 24 and later:** non-generational mode is removed; the `ZGenerational` option is also removed. Remove flags related to this option from startup scripts and deployment configurations.
- **For new deployments:** use a vendor-supported JDK release and check the documentation of the exact JDK distribution being run. This article describes the milestone change in JDK 23 and the generational-only state of current JDKs.

## Conclusion

JDK 23 made generational ZGC the default mode when an application selects ZGC, based on the observation that most objects typically have short lifetimes. Separating the young generation and old generation helps GC focus on reclaiming young objects more frequently, aiming to reduce CPU cost, reserve heap requirements, and the risk of allocation stalls. JDK 24 completed the transition by removing non-generational mode. Therefore, on current JDKs, the configuration to remember is `-XX:+UseZGC`; measure your real workload to verify that latency, throughput, CPU, and memory usage meet requirements.

## References

- [JEP 439: Generational ZGC](https://openjdk.org/jeps/439) — introduces the generational ZGC design and performance goals.
- [JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) — changes ZGC's default mode in JDK 23.
- [JEP 490: ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — removes the non-generational mode in JDK 24.
- [Oracle Java 25: The Z Garbage Collector](https://docs.oracle.com/en/java/javase/25/gctuning/z-garbage-collector1.html) — current guide on enabling, characteristics, and tuning ZGC.
- [Oracle JDK 24: Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — records the removal of the non-generational mode in JDK 24.