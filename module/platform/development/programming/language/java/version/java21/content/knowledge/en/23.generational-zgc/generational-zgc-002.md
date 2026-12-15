# Allocation Rate, Live Set, and the Rationale for Generations

Generational ZGC divides the heap into a Young Generation and an Old Generation to focus frequent collections on newly allocated objects, because most objects in many applications become unreachable fairly early. To understand why this organization is useful, two workload characteristics must be distinguished: **allocation rate** indicates how fast the application creates objects, while **live set** indicates the volume of objects that remain reachable and must continue to be retained.

These two metrics answer two different questions. Allocation rate affects how quickly the heap is consumed and how much reserve memory is needed while GC works. Live set determines the baseline memory that the collector cannot reclaim. Generational separation additionally leverages object lifetime information to reduce repeated collection work on objects that have already existed for a long time.

## 1. What is Allocation Rate?

Allocation rate is the amount of heap memory an application allocates per unit of time, typically expressed in MB/s or GB/s. It can be estimated by:

\[
\text{Allocation rate} \approx
\frac{\text{Total bytes allocated in the measurement interval}}
{\text{Measurement duration}}
\]

For example, if a service allocates about 600 MB in 2 seconds, the average allocation rate over that interval is roughly 300 MB/s.

High allocation rates commonly appear in workloads that create many temporary objects:

- Handling HTTP requests, creating request/response objects and buffers.
- Parsing JSON, XML, or protocol data.
- Building strings, intermediate collections, and query results.
- Processing short-lived messages, events, or batches.

Allocation rate does not indicate how many objects remain alive after GC. An application can allocate gigabytes per second while most objects become unreachable right after handling a request. Conversely, an application that allocates slowly can still retain a large volume of long-lived objects in caches or business data structures.

## 2. What is Live Set?

Live set is the amount of memory occupied by reachable objects that therefore cannot be reclaimed at the time of inspection. Objects still referenced directly or indirectly from GC roots—such as static fields, active thread stacks, or other reachable objects—belong to the live set.

Live set is not synonymous with total heap used before a GC cycle:

- Heap used may include objects that are already unreachable but not yet collected.
- Live set consists of objects that remain reachable and must be kept.
- After GC reclaims garbage, heap usage typically drops close to the live set level, plus allocations and churn occurring while GC runs.

For example, a service has a cache holding a steady 5 GB of objects and creates an additional 200 MB of temporary objects per second. The cache makes up most of the live set; temporary objects increase the allocation rate, but most can be reclaimed after processing completes.

A high live set typically comes from:

- Caches or maps retaining many long-lived entries.
- Object graphs of active sessions, users, or domain models.
- Buffer pools, queues, or backlogs holding unprocessed data.
- Data held by static fields, listeners, callbacks, or unintended references.

If the live set grows continuously over time, investigate potential excessive object retention or a memory leak. Increasing the heap can delay memory pressure, but it does not fix the root cause of holding unnecessary references.

## 3. Why Do Garbage Collectors Use Generations?

Generational GC is based on the weak generational hypothesis: in many workloads, most objects become unreachable shortly after creation, whereas only a small fraction survives long-term.

Therefore, the heap is divided into two generations:

- **Young Generation:** where new objects are allocated. The collector collects this region more frequently because it has a high probability of containing many dead objects.
- **Old Generation:** contains objects that have survived enough cycles and are considered longer-lived. The collector collects this region less frequently.

~~~text
Newly allocated objects
          |
          v
     Young Generation
          |
          +---- Unreachable objects
          |             |
          |             v
          |       Reclaim memory
          |
          +---- Objects still reachable across cycles
                        |
                        v
                  Old Generation
                        |
                        v
           Collected on an appropriate cadence
~~~

The primary benefit is avoiding processing all long-lived objects every time a large volume of temporary objects needs to be collected. The Young Generation is collected frequently; the Old Generation is still tracked and collected when needed, but does not bear the same frequency as the region holding new objects.

Generational separation does not mean objects in the Old Generation will never be collected. If an old object becomes unreachable, it can still be reclaimed during an Old Generation collection cycle.

## 4. How Does Generational ZGC Apply This Idea?

ZGC was originally designed for low latency and performs most GC work concurrently with the application. Generational ZGC adds generational object classification to focus frequent work on new objects, which have a higher probability of dying young.

Conceptually:

1. New objects are allocated into the Young Generation.
2. Frequent young collection cycles identify which objects are no longer reachable to reclaim them.
3. Objects surviving enough time/cycles are moved to the Old Generation.
4. The Old Generation is collected at a lower frequency, suited to the characteristics of long-lived objects.

Generational ZGC is still ZGC: it uses ZGC's heap management mechanisms and performs most work concurrently, aiming for short pause times. Generational separation adds object age information so GC avoids repeatedly processing long-lived objects when the primary goal is reclaiming newly created garbage.

Do not picture ZGC's Young/Old as a verbatim copy of the Eden, Survivor, and Tenured layout in some other collectors. ZGC manages the heap by pages and adapts generations automatically to the workload; applications do not manually manage Eden or Survivor regions.

## 5. Allocation Rate and Live Set Interact Together

To choose an appropriate heap size, you cannot look at only one of the two metrics:

| Allocation rate | Live set | Workload characteristics | What to watch for |
|---|---|---|---|
| High | Low | Creates many temporary objects, most die young | Young collection needs to keep up with allocation speed; generational collection can reclaim efficiently |
| Low | High | Retains caches or long-lived business data | Heap needs enough room for live set even though allocation is low |
| High | High | Both creates many new objects and retains lots of long-lived data | Needs larger heap, sufficient CPU for GC, and tracking of object promotion rate |
| Low | Low | Little data and few allocations | GC pressure is usually low; measure before choosing a collector solely for pause time |

Two applications with the same heap occupancy can still exhibit different GC behavior. An application with high heap used due to lots of garbage awaiting collection can free substantial memory. Another application with similar heap used consisting mostly of live set gives GC much less memory to reclaim.

### Example: high allocation rate with low live set

An API processes 20,000 requests per second. Each request creates about 12 KB of temporary objects, corresponding to an allocation rate of roughly 234 MB/s. Most objects only exist during request processing; after returning the response, they are no longer reachable.

This is a workload with heavy short-lived garbage. Generational ZGC can focus young collection cycles on this group of objects instead of repeatedly doing the same amount of work across all long-lived objects.

### Example: low allocation rate with high live set

A service initializes a 10 GB cache and only updates a small number of entries per second. The allocation rate may be low, yet the live set remains large because the cache must stay in memory.

Generational collection cannot reclaim the cache while entries remain reachable. The heap must have enough capacity for the live set and necessary headroom; if the live set is too large, review cache policies, data limits, or memory configuration.

## 6. Why Does ZGC Need Headroom When Running Concurrently?

ZGC performs most collection work while the application keeps running and allocating objects. Therefore, the heap must have enough capacity to:

1. Hold the live set the application needs to keep.
2. Serve new allocations during an ongoing GC cycle.
3. Absorb allocation spikes and fluctuations during collection.

A rough way to estimate the headroom needed for the time GC takes to make memory reusable again:

\[
\text{Reference headroom} \approx
\text{Allocation rate} \times
\text{Time needed to reclaim memory}
\]

For example, if the allocation rate is around 250 MB/s and it takes roughly 1.5 seconds before reusable memory is reclaimed, the application may allocate an additional ~375 MB in that window. This is only an estimation exercise to understand memory pressure, not a formula for setting `Xmx`: actual reclamation timing, allocation bursts, live set, fragmentation, and concurrent GC activity all affect headroom requirements.

If the allocation rate stays higher than GC's reclamation capacity over time, heap occupancy tends to rise. When there is not enough space left to satisfy allocations, the application may encounter an allocation stall—meaning threads must wait for GC to make memory usable again. Generational collection helps distribute work more efficiently, but it cannot make memory or CPU infinite.

## 7. When Objects Live Longer Than Expected

Generational GC benefits most when most objects die in the Young Generation. If a high proportion of objects survive multiple cycles, many objects will be promoted to the Old Generation.

Signs that warrant investigation:

- Live set grows over time without a corresponding rise in request traffic.
- Temporary objects are retained by caches, queues, or unbounded collections.
- Many objects are promoted because their actual lifetime is longer than expected.
- Old Generation grows rapidly and requires more frequent collection.
- GC consumes high CPU while reclaiming little memory.

In such cases, inspect which objects are being retained and why. Increasing the heap can buy more runtime, but if the application retains unnecessary data, the live set will continue to grow.

## 8. Measuring Allocation Rate, Live Set, and GC Pressure

Do not pick a configuration from a single heap snapshot or a single heap-used number. Observe the workload across normal operation, peak load, and post-peak cooldown.

Data to collect:

| Data | What to understand | Observation source |
|---|---|---|
| Average and peak allocation rate | How many bytes per second the application allocates and whether bursts occur | Java Flight Recorder, allocation profiling |
| Post-GC live set | How much memory remains held by reachable objects | GC logs and appropriate heap/JFR analysis |
| Heap occupancy and headroom | How much capacity remains to serve allocations while GC runs | GC logs, JVM metrics |
| Young/Old generation behavior | Collection frequency and object survival/promotion trends | ZGC GC logs and JFR |
| Allocation stalls | Whether the application must wait for GC to allocate | GC logs, JFR, and latency metrics |
| GC CPU | How much CPU resource concurrent GC work consumes | JFR, process/container metrics |

You can enable GC logging to collect data:

~~~shell
java -XX:+UseZGC -Xmx8g -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

`Xmx8g` in the example is only an illustrative value and should be replaced with a limit suited to the workload and runtime memory limits. GC logs help observe cycles, heap usage, allocation stalls, and ZGC statistics; JFR adds visibility into application-level allocations and GC activity.

When reading the data:

- Compare average and peak allocation rates; short bursts can cause pressure even when the average is low.
- Observe the live set after collection cycles; do not use pre-GC heap used as a proxy for live set.
- Track Old Generation trends and the rate of objects surviving across multiple cycles.
- Correlate GC metrics with request rate, latency, CPU, and container memory limits.
- Run a representative workload long enough to observe cache warm-up, peak load, and load reduction phases.

## 9. Tuning Heap According to Live Set and Allocation Rate

With ZGC, the most important option to start tuning is the maximum heap limit `Xmx`. Oracle recommends choosing a heap large enough to contain the live set plus headroom for allocations while GC runs. ZGC self-adapts by changing generation sizes, GC thread counts, and tenuring thresholds based on workload.

You can set a soft limit using `XX:SoftMaxHeapSize`:

~~~shell
java -XX:+UseZGC -Xmx8g -XX:SoftMaxHeapSize=7g -jar app.jar
~~~

The soft max is a target ZGC tries not to exceed. When needed to avoid stalling the application due to lack of memory space, ZGC can still use heap beyond the soft max up to `Xmx`. Therefore, `SoftMaxHeapSize` is not a hard limit.

Do not set Young Generation or Old Generation sizes to fixed ratios by default. Generational ZGC is designed to tune generations automatically; start with an appropriate `Xmx`, observe allocation rate, live set, and GC behavior, and only then consider further configuration.

## 10. Distinguishing Java 21 Configuration from Current JDKs

Generational ZGC was introduced in Java 21 via JEP 439. How this mode is enabled changed across JDK releases:

| JDK version | Generational ZGC status | Usage |
|---|---|---|
| Java 21 | Generational mode can be selected; not yet the default | Use `-XX:+UseZGC -XX:+ZGenerational` |
| JDK 23 | Generational mode becomes the default; non-generational mode is deprecated | Use `-XX:+UseZGC`; no need to enable the generational flag |
| JDK 24 and later | Only generational mode remains; non-generational mode has been removed | Use `-XX:+UseZGC`; do not pass `-XX:+ZGenerational` |

The Java 21 example in the table follows that exact version's instructions. For current JDKs from 24 onward, only ZGC needs to be selected; the `ZGenerational` option has been removed, so do not include it in new configurations.

## 11. When Does the Rationale for Generations Make the Biggest Difference?

Generational ZGC has a clear advantage when an application has a significant allocation rate and most new objects are short-lived. The collector can frequently focus on the Young Generation to reclaim large volumes of temporary objects, while long-lived objects are tracked in the Old Generation at a more suitable frequency.

The benefit may be less pronounced when:

- The workload allocates very few objects.
- Most objects are long-lived and quickly become part of the live set.
- The application is bottlenecked by CPU or I/O rather than GC.
- The live set occupies nearly the entire heap, leaving insufficient headroom for concurrent collection.

Generational separation is an optimization based on object lifetime characteristics, not a guarantee that every workload will be faster. Evaluate with the same workload, same CPU/memory limits, and before/after metrics for latency, throughput, allocation stalls, and GC CPU.

## 12. Workload Evaluation Checklist

- [ ] Measure average, peak, and burst allocation rates.
- [ ] Determine post-GC live set and its growth trend over time.
- [ ] Distinguish temporary objects from objects retained by caches, queues, or sessions.
- [ ] Track the proportion of objects surviving multiple cycles and promotion trends to the Old Generation.
- [ ] Ensure the heap has headroom to serve allocations while GC runs.
- [ ] Observe allocation stalls, GC CPU, request latency, and throughput together.
- [ ] Use `Xmx` as the primary heap limit; consider `SoftMaxHeapSize` as a soft limit.
- [ ] Let ZGC self-tune generation sizes before attempting deep tuning.
- [ ] Use the right flags per JDK: Java 21 requires `-XX:+ZGenerational`; JDK 24+ only needs `-XX:+UseZGC`.
- [ ] Evaluate with representative load and check both peak and load-reduction phases.

Allocation rate shows how fast an application consumes the heap; live set shows how much memory cannot be reclaimed because objects remain reachable. Generational ZGC exploits the difference in object lifetimes to collect the Young Generation frequently and the Old Generation less frequently. Understanding both quantities correctly explains why workloads need headroom, why a large live set increases heap requirements, and why generational separation is especially useful for applications creating many short-lived objects.

## References

- [Oracle Java 21 — Significant Changes in JDK 21: Generational ZGC](https://docs.oracle.com/en/java/javase/21/migrate/significant-changes-jdk-release.html)
- [Oracle Java SE 21 — Z Garbage Collector](https://docs.oracle.com/en/java/javase/21/gctuning/z-garbage-collector2.html)
- [JEP 439 — Generational ZGC](https://openjdk.org/jeps/439)
- [JEP 474 — ZGC: Generational Mode by Default](https://openjdk.org/jeps/474)
- [JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490)
- [Oracle Java 24 — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html)
