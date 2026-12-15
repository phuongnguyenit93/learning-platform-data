# Sizing the Heap with Enough Headroom for Concurrent Collection

Generational ZGC performs most garbage collection work concurrently with the application. While GC is marking and reclaiming objects, the application continues allocating new objects. Therefore, the heap must have enough room for the **live set** and the allocations generated during the time it takes GC to finish a required cycle. That remaining capacity is called **headroom**.

If the heap is sized just equal to the volume of live objects, the application may allocate faster than GC reclaims and run into allocation stalls or out-of-memory conditions. Heap configuration must therefore be based on live set, allocation rate, GC cycle duration, load spikes, and container or host memory budgets.

## 1. Why Does Generational ZGC Need Headroom?

ZGC is a concurrent garbage collector: the application continues running while GC performs time-consuming tasks. Generational ZGC separates objects by generation to prioritize collecting young objects that typically die early, reducing GC work and cost in many workloads.

ZGC automatically tunes generation sizes, GC thread counts, and tenuring thresholds based on the workload. Therefore, the first heap tuning step is usually providing `-Xmx` with sufficient headroom and measuring results; do not manually fix young/old generation sizes to a static ratio without data proving it necessary.

However, concurrent GC cannot immediately reclaim every object that becomes unreferenced. While a GC cycle runs:

- The application keeps creating new objects.
- Some older objects remain referenced and belong to the live set.
- Long-lived objects may be retained or promoted to the old generation.
- GC requires time and CPU resources to complete collection work.

The heap must be large enough so allocations continue to be satisfied while GC works. Generational ZGC reduces memory pressure compared to non-generational ZGC in many cases, yet it does not eliminate the headroom requirement.

## 2. Distinguishing Live Set, Heap Occupancy, and Headroom

These three concepts are not synonymous:

| Concept | Meaning |
|---|---|
| **Live set** | Volume of objects still referenced by the application that must be retained |
| **Heap occupancy** | Heap capacity currently in use at a given moment, including objects awaiting reclamation |
| **Headroom** | Remaining available heap capacity to satisfy allocations before GC reclaims sufficient memory |

For example, a heap has an 8 GB limit, a steady live set of ~4 GB, and 2 GB of objects waiting to be reclaimed. If that remaining 2 GB has not yet been reclaimed by GC, heap occupancy may be near 6 GB. You cannot conclude the live set is 6 GB from a single observation of used heap.

When sizing, observe the amount of live data after appropriate collection cycles rather than taking one high-load heap-used number as the live set. With Generational ZGC, read logs and metrics by generation to understand pressure in the young generation and old generation.

## 3. Estimating Headroom from Allocation Rate and GC Duration

A useful initial estimate is:

**Target heap ≈ Live set + Headroom + Reserve margin**

Where:

**Estimated headroom ≈ Allocation rate × Time GC needs to reclaim memory**

Illustrative example:

- Live set at high load: ~4.5 GB.
- Observed allocation rate: 0.8 GB/second.
- Relevant GC cycle duration: 1.5 seconds.
- Margin for allocation bursts and workload variance: 0.8 GB.

The estimated baseline headroom is 0.8 × 1.5 = 1.2 GB. Total initial capacity to account for is 4.5 + 1.2 + 0.8 = 6.5 GB. You can start testing with **-Xmx8g**, then measure again under the actual workload.

This is an estimation model for choosing a test configuration, not an exact guarantee formula. Allocation rate, GC duration, object survival rate, and bursts can vary with load. Use measurements from representative worst-case periods, then verify with load testing.

Do not use average allocation rate alone. A short burst can create far more objects than average during the window GC is collecting. Observe both peak allocation rate and the distribution of GC cycle durations.

## 4. Setting the Heap Limit with -Xmx

**-Xmx** is the maximum Java heap limit and the most important configuration knob when tuning ZGC. Maximum heap must accommodate the live set plus headroom needed for allocations while GC runs.

Java 21 configuration example:

~~~bash
java \
  -XX:+UseZGC \
  -XX:+ZGenerational \
  -Xms4g \
  -Xmx8g \
  -jar application.jar
~~~

In the example:

- **-XX:+UseZGC** selects ZGC.
- **-XX:+ZGenerational** enables Generational ZGC on JDK 21.
- **-Xms4g** sets the initial minimum heap size to 4 GB.
- **-Xmx8g** caps maximum heap at 8 GB.

If `-Xmx` is too close to the live set, the application easily runs out of room for allocations before GC finishes reclaiming. If `-Xmx` is too large relative to demand and memory budget, the process may occupy unnecessary resources or put pressure on other workloads.

Do not set `-Xmx` equal to total host or container RAM. The JVM also needs off-heap memory.

## 5. Using SoftMaxHeapSize as a Soft Limit

**-XX:SoftMaxHeapSize** sets a soft target for heap size. ZGC attempts to keep the heap within this limit, yet is still allowed to grow past `SoftMaxHeapSize` up to the hard limit `-Xmx` if necessary to avoid stalling the application while waiting for GC to reclaim memory.

~~~bash
java \
  -XX:+UseZGC \
  -XX:+ZGenerational \
  -Xms4g \
  -Xmx8g \
  -XX:SoftMaxHeapSize=7g \
  -jar application.jar
~~~

With the configuration above, 7 GB is the soft target for ZGC's heuristics; 8 GB remains the hard maximum. `SoftMaxHeapSize` is not a hard limit and does not replace `-Xmx`.

Only set `SoftMaxHeapSize` after measuring live set and headroom. If set too low, ZGC may frequently need to use space above the soft limit. If exceeding the soft limit is needed over long periods, re-evaluate the soft limit or reduce live set/allocation rate instead of treating it as a second maximum heap.

## 6. Separating Heap Budget from Process Memory

**-Xmx** only limits the Java heap. Total process memory also includes:

- Metaspace and class metadata.
- JIT code cache.
- Platform thread stacks.
- Direct buffers and native memory areas.
- Native libraries, internal JVM structures, and data used by GC.
- Other memory allocated off-heap by the application or libraries.

In containers, total RSS or memory usage can be substantially higher than heap occupancy. If `-Xmx` is set right up against the container memory limit, the OS may terminate the process for exceeding its memory limit even before the Java heap reaches `-Xmx`.

Illustrative example with a 10 GiB container limit:

| Component | Example budget |
|---|---:|
| Maximum Java heap | 7 GiB |
| Metaspace, code cache, stacks, and native memory | 2 GiB |
| Margin for variance and OS memory | 1 GiB |
| Total | 10 GiB |

The numbers above only illustrate how to partition a budget. Measure native memory usage and RSS of the real application; do not assume every application needs exactly 2 GiB off-heap.

## 7. Choosing Xms, Uncommit, and AlwaysPreTouch by Operational Goal

ZGC can return unneeded heap regions back to the operating system via **uncommit**. This lowers memory footprint when load drops, though committing/uncommitting while the application runs can affect latency.

Options to know:

| Option | Meaning |
|---|---|
| **-Xms** | Minimum heap size |
| **-Xmx** | Maximum heap size |
| **-XX:-ZUncommit** | Disables ZGC returning unused heap memory to the operating system |
| **-XX:ZUncommitDelay** | Sets the idle wait time before uncommit in seconds; default is 300 seconds |
| **-XX:+AlwaysPreTouch** | Touches heap pages before the application starts running to reduce later page-in work |

If very low latency is the priority and the host/container has sufficient budget, you can set **-Xms equal to -Xmx** to keep the heap at a fixed size. When `Xms` equals `Xmx`, ZGC does not uncommit heap below that level; this can be combined with `AlwaysPreTouch` to page in memory before handling requests.

~~~bash
java \
  -XX:+UseZGC \
  -XX:+ZGenerational \
  -Xms8g \
  -Xmx8g \
  -XX:+AlwaysPreTouch \
  -jar application.jar
~~~

A fixed-heap configuration increases retained memory throughout the process lifecycle and can lengthen startup. If reducing memory footprint in a shared environment is the priority, keeping `Xms` lower than `Xmx` and letting ZGC uncommit unused memory may be more suitable. Do not disable uncommit or enable pre-touch simply because another workload used that configuration.

## 8. Measuring Live Set and Allocation Rate Before Increasing Heap

Before changing `-Xmx`, collect data representative of production:

1. Run a workload with request ratios, payloads, caches, and object lifetimes close to reality.
2. Warm up the application and JVM before taking a baseline.
3. Observe the heap after appropriate GC cycles to estimate live set.
4. Measure allocation rate under both normal load and bursts.
5. Record GC cycle durations and remaining free heap while GC runs.
6. Track p95/p99 latency, throughput, and allocation stalls alongside GC.

You can use unified logging to gather GC information:

~~~bash
java \
  -XX:+UseZGC \
  -XX:+ZGenerational \
  -Xmx8g \
  -Xlog:gc*:file=gc.log:time,uptime,level,tags \
  -jar application.jar
~~~

At runtime, **jcmd** can report heap details and active flags:

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> VM.flags
~~~

Java Flight Recorder can add data on allocations, GC, and application activity. Use logs/JFR to correlate spikes in allocation with GC cycles rather than taking only a single heap snapshot.

## 9. Signs of Insufficient Heap Headroom

Several signals indicate heap configuration may be too tight for demand:

| Symptom | What to inspect |
|---|---|
| Allocation stalls or application waiting for GC to reclaim memory | Remaining headroom, allocation rate, and GC duration |
| Heap frequently approaching `-Xmx` | Live set, allocation bursts, `SoftMaxHeapSize`, and `Xmx` |
| GC runs continuously yet post-collection heap remains high | Growing live set, cache retaining objects, or memory leak |
| p99 rises alongside rising GC CPU | GC needs more CPU or is competing with the application for CPU |
| Container OOMKilled before heap hits `-Xmx` | Native memory, direct buffers, stacks, metaspace, and memory limit |
| Heap shrinks after load ends but latency spikes when load returns | Uncommit/commit and `Xms`, `ZUncommitDelay` policy |

Not every latency spike is caused by insufficient headroom. CPU throttling, lock contention, I/O, network, and dependent services can also cause slowdowns. Always correlate GC logs with application and container metrics.

## 10. Adjusting Headroom to the Workload

When measurements show insufficient headroom, apply changes step by step:

- Increase `-Xmx` if the container or host still has enough off-heap budget.
- Lower allocation rate by avoiding unnecessary object creation, reusing data appropriately, or reducing payload copying.
- Reduce live set by bounding caches, shortening reference retention, and removing unneeded data.
- Check whether CPU is sufficient for GC to finish concurrent work on time.
- Adjust `SoftMaxHeapSize` if the soft limit is set too low for actual demand.
- Inspect workload bursts and cap concurrency to avoid generating allocation volume beyond system capacity.

Do not increase `-Xmx` if the container is already close to its memory limit. In that situation, consider reducing live set, allocation rate, or concurrency; if more headroom is still needed, increase the deployment environment's memory budget.

## 11. Distinguishing Generational ZGC Configuration by JDK Version

Generational ZGC was introduced in Java 21. The option to enable generational mode changes across versions:

| Runtime | Usage |
|---|---|
| **JDK 21** | Enable with **-XX:+UseZGC -XX:+ZGenerational** |
| **JDK 23** | Generational mode becomes ZGC's default; non-generational mode is deprecated |
| **JDK 24 and later** | ZGC is always generational; the **ZGenerational** option has been removed |

Command examples in this article containing **-XX:+ZGenerational** apply to JDK 21. When running on JDK 24 or newer, omit that option and use **-XX:+UseZGC**. Do not include removed flags in new runtime configurations.

The core principle of heap sizing remains unchanged across versions: the heap must hold the live set and provide enough headroom for allocations while GC runs. Changes to mode names or defaults do not remove this requirement.

## 12. Workflow for Sizing a Heap with Headroom

1. Confirm the actual JDK/runtime and that Generational ZGC mode is running.
2. Measure live set in a representative workload, including peak hours.
3. Measure allocation rate and relevant GC cycle durations.
4. Estimate headroom from allocations during GC time, plus a margin for bursts.
5. Choose `-Xmx` based on live set + headroom + reserve margin.
6. Subtract separate budgets for metaspace, code cache, stacks, direct buffers, and native memory from the container memory limit.
7. Choose `-Xms`, `SoftMaxHeapSize`, and uncommit settings based on latency vs. memory footprint goals.
8. Load test at normal, peak, and burst load; inspect p95/p99, GC logs, allocation stalls, and container RSS.
9. Adjust one variable at a time and retain configurations whose measurements meet SLOs.

## 13. Generational ZGC Configuration Checklist

- [ ] Use Generational ZGC on the target runtime; on JDK 21 explicitly enable **-XX:+UseZGC -XX:+ZGenerational**.
- [ ] Measure live set instead of sizing from heap occupancy at an arbitrary moment.
- [ ] Measure allocation rate and GC duration to estimate headroom.
- [ ] Leave margin for allocation bursts and workload variability.
- [ ] Set `-Xmx` large enough for live set plus headroom.
- [ ] Reserve budget for native memory and off-heap usage in containers.
- [ ] Use `SoftMaxHeapSize` as a soft limit, without confusing it with `-Xmx`.
- [ ] Choose `Xms`/uncommit/`AlwaysPreTouch` based on latency and memory footprint requirements.
- [ ] Monitor GC logs, JFR, heap info, allocation stalls, and container RSS.
- [ ] Do not use the `ZGenerational` flag on JDK 24 and later.

## References

- [Java SE 21: The Z Garbage Collector](https://docs.oracle.com/en/java/javase/21/gctuning/z-garbage-collector2.html)
- [Java SE 21: Available Garbage Collectors](https://docs.oracle.com/en/java/javase/21/gctuning/available-collectors.html)
- [JEP 439: Generational ZGC](https://openjdk.org/jeps/439)
- [JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474)
- [Oracle: Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html)
