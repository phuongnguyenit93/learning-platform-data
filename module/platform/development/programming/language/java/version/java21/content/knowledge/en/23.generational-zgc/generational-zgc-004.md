# Configuring Generational ZGC Specifically on JDK 21

Java 21 introduces **Generational ZGC**: a version of the Z Garbage Collector that divides the heap into a young generation and an old generation to collect new objects more frequently while handling long-lived objects on an appropriate cadence. Specifically on JDK 21, both `-XX:+UseZGC` and `-XX:+ZGenerational` must be enabled to select this mode.

A version-specific configuration detail to note: JDK 21 and 22 require enabling `ZGenerational` explicitly; starting in JDK 23, Generational ZGC becomes the default and non-generational mode is deprecated; starting in JDK 24, the `ZGenerational` option is removed because ZGC only has generational mode. Therefore, do not copy an exact line of JVM arguments across JDK versions without checking the runtime version.

## 1. What Problem Does Generational ZGC Solve?

ZGC is a garbage collector aimed at low latency, performing most collection work concurrently with the application. Generational ZGC adds age-based object division:

- **Young generation:** holds most newly allocated objects. Many objects in this group become unused after a short time, so they can be collected more frequently.
- **Old generation:** holds longer-lived objects retained across multiple young collection cycles. This group does not need to be collected as frequently as the young generation.

This design leverages the *weak generational hypothesis*: most created objects are short-lived, while a small portion lives long. Instead of frequently having to process the entire live object set, GC can focus more heavily on regions likely to contain high garbage.

Generational ZGC aims to:

- Reduce the risk of allocation stalls when the application allocates rapidly.
- Reduce the amount of heap headroom required in certain workloads.
- Reduce CPU overhead spent on garbage collection in suitable workloads.
- Maintain ZGC's low pause time goals.

These are design goals, not a guarantee that every application will be faster. Results depend on allocation rate, live set, long-lived object ratio, CPU, heap, and the actual workload.

## 2. Two Mandatory Options on JDK 21

To enable Generational ZGC in JDK 21, use:

```shell
java -XX:+UseZGC -XX:+ZGenerational -version
```

Meaning:

| Option | Role |
|---|---|
| `-XX:+UseZGC` | Selects the Z Garbage Collector |
| `-XX:+ZGenerational` | Enables ZGC's generational mode on JDK 21 |

Using only `-XX:+UseZGC` on JDK 21 will not select generational mode. This is the easiest configuration mistake to make when adapting instructions from newer JDKs to JDK 21.

Generational ZGC is an official feature in JDK 21. Neither `--enable-preview` nor `-XX:+UnlockExperimentalVMOptions` is needed to enable the two options above.

## 3. Minimal Configuration When Launching an Application

Example running a JAR application with JDK 21:

```shell
java -XX:+UseZGC -XX:+ZGenerational -jar app.jar
```

If heap needs to be specified, `-Xms` and `-Xmx` can be added:

```shell
java -XX:+UseZGC -XX:+ZGenerational -Xms2g -Xmx4g -jar app.jar
```

In the example:

- `-Xms2g` sets the initial/minimum heap size to 2 GB.
- `-Xmx4g` sets the maximum Java heap limit to 4 GB.
- The two ZGC options select JDK 21's Generational ZGC.

The 2 GB and 4 GB values only illustrate syntax, not a universal recommended configuration. Determine the heap based on live set, allocation speed, headroom for concurrent GC, and deployment environment memory limits.

## 4. Setting Heap Size and SoftMaxHeapSize

With ZGC, `-Xmx` is one of the most important parameters. Because GC works concurrently with the application, the heap needs enough room for:

- Live objects (live set).
- New objects continuing to be allocated while GC runs.
- Allocation rate fluctuations and sudden load spikes.

If the heap is too close to the live set, the application can run out of space to continue allocating while GC is processing. That increases the risk of allocation stalls or waiting on GC.

`-XX:SoftMaxHeapSize` sets a soft target lower than or equal to `-Xmx`. ZGC tries to keep the heap within the soft limit, yet can still use additional memory up to `-Xmx` if needed to avoid stalling the application.

```shell
java -XX:+UseZGC -XX:+ZGenerational -Xms2g -Xmx4g -XX:SoftMaxHeapSize=3g -jar app.jar
```

In this example, ZGC tries to operate around a 3 GB soft limit while still being allowed to grow up to 4 GB. `SoftMaxHeapSize` is not a hard cap and does not replace `-Xmx`.

When running in containers, do not set `-Xmx` to the container's entire memory limit. The JVM also needs memory outside the Java heap such as metaspace, code cache, thread stacks, direct buffers, native libraries, and internal GC structures. Leave headroom for these components and verify via RSS/container memory metrics.

## 5. Choosing Memory Commit and Uncommit Policies

ZGC can return heap regions that are no longer needed back to the operating system. On JDK 21, related options include:

| Option | Effect |
|---|---|
| `-XX:+ZUncommit` | Enables uncommitting unused heap regions; this is the default behavior |
| `-XX:-ZUncommit` | Disables uncommitting unused heap regions |
| `-XX:ZUncommitDelay=<seconds>` | Sets how long a heap region must remain unused before becoming eligible for uncommit; default is 300 seconds |

Uncommit can reduce memory footprint when the application is under low load or idle. However, re-committing memory when load rises can affect latency.

Example keeping the heap committed without returning unused heap regions to the OS:

```shell
java -XX:+UseZGC -XX:+ZGenerational -Xms4g -Xmx4g -XX:+AlwaysPreTouch -jar app.jar
```

When `-Xms` equals `-Xmx`, ZGC cannot uncommit the heap below this minimum, so uncommit is effectively disabled as a consequence of the configuration. `-XX:+AlwaysPreTouch` tells the JVM to touch heap pages before handing memory to the application; this can reduce some runtime latency from page faults, at the cost of increased startup time and initial memory commitment.

Only use a fixed heap and `AlwaysPreTouch` when latency targets and memory budgets allow. For environments needing elastic footprint, keep the default uncommit policy and measure its impact.

## 6. Do Not Manually Size Young/Old Generations Like Other Collectors

Generational ZGC automatically tunes generation sizes, GC thread counts, and related thresholds based on workload. An appropriate way to start is:

1. Enable Generational ZGC with the exact two JDK 21 flags.
2. Choose `-Xmx` large enough for live set and allocation headroom.
3. Collect GC logs and application metrics under representative load.
4. Only adjust heap or ZGC options further when metrics point to a specific issue.

Do not carry over G1 generation tuning parameters such as `G1NewSizePercent`, `G1MaxNewSizePercent`, or young/old settings from other collectors into ZGC. Generational ZGC has its own generation management mechanism and is designed to self-adapt.

## 7. Enabling GC Logging to Verify and Monitor

Java 21 uses Unified Logging. To record basic GC logs:

```shell
java -XX:+UseZGC -XX:+ZGenerational -Xlog:gc -jar app.jar
```

To collect more detailed logs to a file:

```shell
java -XX:+UseZGC -XX:+ZGenerational -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar app.jar
```

Log rotation can be added to avoid unbounded file growth:

```shell
java -XX:+UseZGC -XX:+ZGenerational -Xlog:gc*:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M -jar app.jar
```

When reading logs, observe:

- Collection cycle types, including young and major cycles.
- Durations of pause phases and concurrent GC cycle times.
- Heap occupancy before/after collection.
- Collection frequency and signs of allocation stalls.
- Timing of increased GC activity relative to application latency spikes.

GC logs are one investigative data source and do not reveal the entire cause of slowness on their own. Cross-reference with allocation rate, CPU, request latency, throughput, and actual process memory.

## 8. Verifying the Runtime Actually Uses JDK 21 and Generational ZGC

Before checking GC flags, verify the exact runtime the service uses:

```shell
java -version
```

In environments with multiple JDKs, the `java` command in a terminal may differ from the JDK configured in a service, container, IDE, or launch script. Check the actual command line of the production process.

You can instruct the JVM to print final flags:

```shell
java -XX:+UseZGC -XX:+ZGenerational -XX:+PrintFlagsFinal -version
```

In the output, verify both `UseZGC` and `ZGenerational` values are `true`. This confirms the flags were accepted and shows their final values. Combine with runtime GC logs of the application to confirm the chosen collector and observe actual behavior.

If the JVM reports `Unrecognized VM option 'ZGenerational'`, usually the runtime is not a JDK 21/22 build supporting this flag, or a distribution/runtime without the corresponding option is being used. Check `java -version` of that exact process and vendor JDK documentation.

## 9. Configuration Differences Between JDK 21 and Newer JDKs

How Generational ZGC is enabled has changed across releases:

| JDK | How to select Generational ZGC | Notes |
|---|---|---|
| JDK 21 and JDK 22 | `-XX:+UseZGC -XX:+ZGenerational` | Must enable generational mode explicitly |
| JDK 23 | `-XX:+UseZGC` | Generational mode becomes default; non-generational mode is deprecated |
| JDK 24 and later | `-XX:+UseZGC` | ZGC only has generational mode; `ZGenerational` option has been removed |

Therefore:

- If the application actually runs on JDK 21, keep both `-XX:+UseZGC` and `-XX:+ZGenerational`.
- If upgrading the runtime to JDK 23 or newer, update JVM arguments for the new version; do not keep adding deprecated or removed flags.
- Do not specify conflicting GC flags together like `-XX:+UseG1GC` and `-XX:+UseZGC`; pick only one collector per process.

This is a version difference to preserve in operational documentation. The JDK 21 configuration remains accurate for JDK 21; newer JDKs changing defaults does not make the `ZGenerational` flag usable indefinitely.

## 10. When Should Generational ZGC Be Chosen?

Generational ZGC is worth testing when an application has low latency requirements, a large heap, or a high allocation rate and can benefit from collecting short-lived objects more frequently.

Before choosing, consider:

- **Latency objective:** whether p95/p99 or SLAs are sensitive to GC pauses.
- **Heap and live set:** whether the heap has enough room for live set and headroom.
- **Allocation profile:** whether the application creates many short-lived objects or retains many long-lived objects.
- **CPU budget:** concurrent GC consumes CPU while the application is running.
- **Throughput:** reducing pauses can come with different CPU or throughput costs than other collectors.
- **Memory limit:** whether heap and native memory fit within host/container limits.

Not every application needs ZGC. If G1 meets latency and throughput targets at lower cost, switching collectors yields no practical benefit. Benchmark on a representative workload rather than choosing based solely on collector name.

## 11. Measuring Performance Before and After Enabling

To evaluate the configuration, compare the same application and workload with the current collector and Generational ZGC:

1. Use the same JDK 21 update release, hardware, container limits, and application configuration.
2. Warm up the application before taking measurements.
3. Use the same data and load levels, including steady load and bursts if production sees bursts.
4. Measure throughput, p50/p95/p99 latency, error rate, and timeouts.
5. Collect GC logs, CPU utilization, heap occupancy, allocation rate, RSS, and GC durations.
6. Repeat multiple times and compare under equivalent conditions.

Do not look solely at pause time. A configuration with short pauses that uses excessive CPU or pushes RSS past container limits can still be an unsuitable choice.

## 12. Common Configuration Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Running JDK 21 without generational mode | Only passed `-XX:+UseZGC` | Add `-XX:+ZGenerational` |
| JVM reports unrecognized `ZGenerational` | Runtime is not JDK 21/22 or newer version removed the flag | Check actual runtime and use version-appropriate configuration |
| JVM reports unrecognized `UseZGC` | Runtime or distribution does not support ZGC on that platform | Check JDK vendor, version, and platform support |
| Application still hits allocation stalls | Heap lacks headroom, allocation rate rose, or GC cannot keep up | Check `-Xmx`, live set, allocation rate, and GC logs |
| Container OOM even though Java heap has not reached `-Xmx` | Native memory, direct buffers, metaspace, or thread stacks push total RSS over limit | Reduce heap reasonably and monitor native/container memory |
| Latency increases at low load | Commit/uncommit or background activity may affect it | Check GC logs; evaluate `-Xms`, `-Xmx`, `ZUncommit`, and `AlwaysPreTouch` against metrics |
| CPU increases after switching to ZGC | Concurrent GC and workload compete for CPU | Measure allocation profile, headroom, and CPU; benchmark against other collectors |
| Logs grow too large | Enabled `-Xlog:gc*` without configuring rotation | Set appropriate `filecount` and `filesize` |

Do not automatically raise the heap or disable uncommit upon seeing high latency. First determine whether latency stems from GC pauses, concurrent GC CPU, allocation stalls, I/O, or application processing.

## 13. Deployment Checklist on JDK 21

- Confirm the service is running on JDK 21.
- Enable the exact two flags `-XX:+UseZGC -XX:+ZGenerational`.
- Do not add `--enable-preview` or `-XX:+UnlockExperimentalVMOptions` for this feature.
- Choose `-Xmx` based on live set, allocation rate, and headroom.
- Only set `SoftMaxHeapSize` when there is a clear soft-limit goal.
- Decide whether fixed heap, uncommit, or `AlwaysPreTouch` is needed based on latency and memory budgets.
- Enable `-Xlog:gc` or `-Xlog:gc*` during observation; configure rotation when logging to files.
- Verify flags using `-XX:+PrintFlagsFinal` and inspect GC logs of the actual process.
- Monitor throughput, p95/p99 latency, CPU, heap, RSS, allocation rate, and GC activity.
- Benchmark with a production-like workload before broad rollout.
- When upgrading to JDK 23+, remove the `ZGenerational` flag per version changes.

Generational ZGC on Java 21 is enabled via `-XX:+UseZGC -XX:+ZGenerational`. After selecting the right collector, the most important steps are providing enough heap headroom, observing GC logs, and measuring performance under realistic load. When operating on newer JDKs, update JVM arguments according to changes in defaults and the lifecycle of the `ZGenerational` option.

## References

- [Oracle JDK 21 Release Notes — Generational ZGC](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html)
- [Oracle Java 21 — Z Garbage Collector Tuning Guide](https://docs.oracle.com/en/java/javase/21/gctuning/z-garbage-collector2.html)
- [JEP 439 — Generational ZGC](https://openjdk.org/jeps/439)
- [JEP 474 — ZGC: Generational Mode by Default](https://openjdk.org/jeps/474)
- [JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490)
