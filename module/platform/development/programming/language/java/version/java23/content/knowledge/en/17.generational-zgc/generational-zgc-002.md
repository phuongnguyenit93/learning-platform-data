# Do Not Confuse Generational ZGC as Default Mode with the JVM's Default GC

> Updated November 29, 2026, based on Oracle JDK 27 documentation. In HotSpot JDK 27, if no garbage collector is specified, the JVM selects G1. When an application explicitly selects ZGC with `-XX:+UseZGC`, ZGC runs in generational mode; since JDK 24, non-generational mode has been removed. The two concepts "default mode of ZGC" and "default GC of the JVM" describe two different decisions.

The name *Generational ZGC* can easily cause the misconception that starting in Java 23, the JVM automatically switched to ZGC as the default garbage collector. In reality, the change in Java 23 only refers to the default operating mode **when ZGC has already been selected**. The default GC of HotSpot JDK 27 remains G1.

To select ZGC, the application must specify `-XX:+UseZGC`. On JDK 24 and later, there is no need to add `-XX:+ZGenerational`: ZGC only has generational mode, and the option controlling this mode has been removed.

## 1. Two Different Questions About "Default"

When reading GC documentation, keep two questions separate:

1. **Which GC does the JVM select if the application passes no option?** This is the JVM's default collector choice. For HotSpot JDK 27, the answer is G1.
2. **If the application has selected ZGC, which algorithm does ZGC use?** For JDK 24 and later, ZGC is always generational ZGC.

| HotSpot JDK 27 Startup Configuration | Selected GC | Generational Mode |
| --- | --- | --- |
| No GC selection option passed | G1 | G1 also manages the heap using young/old generations |
| `-XX:+UseG1GC` | G1 | G1 |
| `-XX:+UseZGC` | ZGC | Generational ZGC |

G1 is inherently a generational collector. Therefore, the word "generational" is not synonymous with "ZGC", and Generational ZGC becoming ZGC's default mode does not change the JVM's default choice of G1.

## 2. What Is Generational ZGC?

Generational ZGC divides the heap into two generations: the **young generation** and the **old generation**. This organization leverages a common observation in applications: many objects live for only a short time, while a smaller portion persists longer.

- **Young generation** holds newly allocated objects. Most short-lived objects can be reclaimed here without scanning the entire heap.
- **Old generation** holds objects that live long enough and are retained after young generation collections. They are typically collected less frequently.

ZGC performs most of its heavy work concurrently with application threads. Generations allow the collector to focus work on the group of objects with a high probability of dying, reducing the amount of data processed in certain cycles and helping ZGC adapt to the application's allocation rate.

The JDK automatically tunes generation sizes, the number of GC threads, and promotion thresholds based on the workload. Generational ZGC does not require developers to divide the heap into two regions or manage object lifetimes manually.

## 3. History of Changes and Removed Options

| JDK | JEP | Change |
| --- | --- | --- |
| 21 | [JEP 439](https://openjdk.org/jeps/439) | Introduced Generational ZGC as an option; had to be enabled with `-XX:+UseZGC -XX:+ZGenerational` |
| 23 | [JEP 474](https://openjdk.org/jeps/474) | Made Generational ZGC the default mode of ZGC; non-generational mode was deprecated |
| 24 | [JEP 490](https://openjdk.org/jeps/490) | Removed non-generational ZGC mode and the `ZGenerational` option |
| 25–27 | — | ZGC continues to have only generational mode; G1 remains HotSpot's default GC |

Older examples commonly used:

```bash
# Syntax from JDK 21 to JDK 22 to enable Generational ZGC
java -XX:+UseZGC -XX:+ZGenerational -jar app.jar
```

This is historical syntax and should not be used for JDK 24 and later. Starting in JDK 24, the `ZGenerational` option was removed along with non-generational ZGC mode. Current configurations only need:

```bash
java -XX:+UseZGC -jar app.jar
```

Do not add `-XX:-ZGenerational` to disable generations; the old mode no longer exists in current JDKs.

## 4. G1 Remains the Default GC of HotSpot JDK 27

The Oracle JDK 27 GC Tuning Guide confirms that when no collector is specified on the command line, the JVM selects G1, regardless of the number of processors and available physical memory. G1 can be selected explicitly with `-XX:+UseG1GC`, though passing this option is normally unnecessary.

G1 aims for a balance between throughput and pause times. It collects the heap by region, processing the young generation frequently and reclaiming the old generation incrementally. G1 is also a generational collector, but its region management mechanism and operational goals differ from ZGC.

Therefore, the following statements must be understood accurately:

- "G1 is the default GC" means HotSpot selects G1 when the application does not specify a collector.
- "Generational ZGC is the default ZGC mode" means when the application selects ZGC, the collector uses the young/old generations model.
- "ZGC has been generational since JDK 24" does not mean the JVM automatically switches from G1 to ZGC.

## 5. Selecting ZGC Explicitly

If an application has strict latency requirements, you can test ZGC by selecting it explicitly in the startup command:

```bash
java -XX:+UseZGC -Xms4g -Xmx4g -Xlog:gc -jar app.jar
```

Where:

- `-XX:+UseZGC` selects ZGC instead of the default collector.
- `-Xms4g` sets the initial/minimum heap to 4 GB.
- `-Xmx4g` sets the maximum heap to 4 GB.
- `-Xlog:gc` logs GC events to observe the collector and collection cycles.

The 4 GB size is only an illustrative value. Choose heap sizes based on the live set, allocation rate, container or host memory limits, and the headroom GC needs while processing concurrently.

If you do not want to lock the heap to a fixed size, you can set only the maximum limit:

```bash
java -XX:+UseZGC -Xmx8g -Xlog:gc -jar app.jar
```

The JVM still adjusts heap usage automatically within the configured limit. Do not add `-XX:+ZGenerational` to configurations for JDK 24 and later.

## 6. Verifying the Collector Actually Running

Do not infer the collector solely from the Java version or from the presence of a flag in a config file. Check the startup log of the actual application process:

```bash
# No GC specified: HotSpot JDK 27 selects G1
java -Xlog:gc -jar app.jar

# Select ZGC explicitly
java -XX:+UseZGC -Xlog:gc -jar app.jar
```

At the beginning of the log, the JVM records the name of the initialized collector, for example `Using G1` or `Using The Z Garbage Collector`. This log line confirms the collector of the actual running process.

For a running application, `jcmd` can be used to inspect VM flags and runtime configuration:

```bash
jcmd <pid> VM.flags -all
jcmd <pid> GC.heap_info
```

Replace `<pid>` with the process ID of the JVM to inspect. When running in a container or via a service wrapper, check the exact JVM PID as well as options passed via startup scripts or environment variables such as `JDK_JAVA_OPTIONS`.

## 7. Practical Differences Between G1 and ZGC

G1 and ZGC are both generational collectors in modern JDKs, but they serve different operational priorities:

| Criterion | G1 | Generational ZGC |
| --- | --- | --- |
| Default status | Default GC of HotSpot JDK 27 | Used only when ZGC is selected with `-XX:+UseZGC` |
| Primary goal | Balance throughput, footprint, and pause times | Very low latency, heavy GC phases run concurrently |
| Heap management | Divides heap into regions; reclaims old generation incrementally | Young and old generations are adaptively tuned |
| CPU resources | Has concurrent GC overhead and pauses | Needs CPU to run concurrent GC work; can impact throughput |
| When to test | General-purpose applications without special latency requirements | Services with sensitive tail latency, large heaps, or noticeable GC pause impact |

Oracle describes ZGC as a low-latency collector, with very short application pause phases and most heavy work running concurrently. However, advertised pause levels should not be treated as real-time guarantees for every workload. CPU, allocation rate, live set, operating system, memory configuration, and other JVM pauses still affect observed latency.

ZGC can also consume additional CPU to sustain concurrent work. If an application prioritizes maximum throughput and G1 pauses already meet the SLO, switching to ZGC may offer no benefit.

## 8. Parameters to Understand When Operating ZGC

ZGC is designed to be self-adaptive and usually does not require tuning many internal parameters. Start by measuring the workload and tuning heap sizing first.

### Heap Size

`-Xmx` is the most important parameter. The heap must be large enough to hold the live set and have headroom for the application to continue allocating while ZGC collects concurrently. If the heap is too small relative to the live set and allocation rate, the application may stall waiting for GC or face memory pressure.

`-XX:SoftMaxHeapSize` sets a soft limit for the heap-sizing heuristic. ZGC tries not to exceed this limit, though it can still grow the heap past the soft limit up to `-Xmx` if needed to avoid stalling the application while waiting for collection.

```bash
java -XX:+UseZGC -Xmx8g -XX:SoftMaxHeapSize=6g -jar app.jar
```

In this example, ZGC tries to keep the heap around 6 GB but can still use up to 8 GB when necessary.

### Returning Unused Memory to the Operating System

By default, ZGC can uncommit unused heap regions to return memory to the operating system. `-XX:+ZUncommit` enables this mechanism; it is enabled by default. `-XX:ZUncommitDelay` specifies how long a heap region must remain unused before becoming eligible for uncommitting; the default is 300 seconds.

Committing and uncommitting memory while the application is running can affect latency. If very consistent low pauses and latency are the priority, you can fix `-Xms` equal to `-Xmx` and consider `-XX:+AlwaysPreTouch` to fault in heap pages before the application starts:

```bash
java -XX:+UseZGC -Xms8g -Xmx8g -XX:+AlwaysPreTouch -jar app.jar
```

In return, the process must pre-commit a larger amount of memory right at startup. Use this configuration only when host/container RAM limits allow and benchmarks confirm a benefit.

## 9. Evaluating Before Switching from G1 to ZGC

Collector selection should be based on production-like metrics, not merely on the "low latency" label. An evaluation process can include:

1. Record a baseline with G1: throughput, p50/p95/p99 latency, CPU, heap occupancy, allocation rate, and GC pause duration and frequency.
2. Run the same workload and resource limits with `-XX:+UseZGC`.
3. Compare tail latency, throughput, CPU, and memory footprint, not just GC pause times.
4. Inspect GC logs for allocation stalls, frequent GC cycles, insufficient heap headroom, or commit/uncommit overhead.
5. Repeat testing at peak load, low load, and allocation spike scenarios; verify SLOs before rollout.

If ZGC reduces pauses but increases CPU or lowers throughput beyond budget, reconsider the configuration or keep using G1. If G1 already meets requirements, there is no need to change collectors just because ZGC has shorter pauses.

## 10. Misconceptions to Avoid

- **"Generational ZGC is the default GC from Java 23 onward."** False. G1 remains HotSpot JDK 27's default collector; Generational ZGC is only the default mode within ZGC.
- **"You must enable `-XX:+ZGenerational` to use ZGC today."** False. This option was removed in JDK 24; `-XX:+UseZGC` is sufficient.
- **"You can revert to non-generational ZGC with `-XX:-ZGenerational`."** That is an old pre-JDK 24 configuration. Non-generational ZGC has been removed.
- **"G1 is a non-generational collector."** False. G1 also divides the heap into young and old generations.
- **"ZGC has low pauses, so the application is definitely faster."** False. ZGC optimizes for latency but has CPU overhead and can affect throughput; benchmark on your actual workload.
- **"Java SE requires every JVM to use G1 by default."** Inaccurate. The choice of G1 noted here is the default for HotSpot/Oracle JDK 27; other JVM implementations may make their own choices.

## References

- [JEP 439 — Generational ZGC (JDK 21)](https://openjdk.org/jeps/439)
- [JEP 474 — ZGC: Generational Mode (JDK 23)](https://openjdk.org/jeps/474)
- [JEP 490 — ZGC: Remove the Non-Generational Mode (JDK 24)](https://openjdk.org/jeps/490)
- [Oracle JDK 27 — Available Garbage Collectors](https://docs.oracle.com/en/java/javase/27/gctuning/available-collectors.html)
- [Oracle JDK 27 — Ergonomics and default collector selection](https://docs.oracle.com/en/java/javase/27/gctuning/ergonomics.html)
- [Oracle JDK 27 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html)
- [Oracle JDK 27 — G1 Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html)
- [Oracle JDK 27 — `java` command and ZGC options](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)