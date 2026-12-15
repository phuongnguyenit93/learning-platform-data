# Analyzing Promotion, Object Lifetime, and Allocation Load

Generational ZGC divides the heap into two generations: Young Generation and Old Generation. This design leverages a common characteristic of Java applications: many objects exist only briefly, while a small fraction lives long and stays referenced. Collecting the Young Generation frequently handles most dead objects without scanning the entire long-lived dataset on every cycle.

To analyze performance, you need to examine allocation rate, the survival ratio across young collections, the amount of data retained in the old generation, and the heap space the collector needs to work concurrently. Seeing low pause times alone is not enough to conclude GC is performing well: the application can still suffer allocation pressure, spend significant CPU on GC, or hit allocation stalls.

## Learning Objectives

After this lesson, you will be able to:

- Explain object lifetime, the weak generational hypothesis, and the meaning of promotion.
- Distinguish allocation rate, survival rate, promotion pressure, and live set.
- Describe the roles of Young Generation, Old Generation, and remembered sets in Generational ZGC.
- Recognize workloads that allocate many short-lived, medium-lived, and long-lived objects.
- Analyze signs of allocation pressure, old-generation growth, and allocation stalls.
- Collect GC logs, JFR, and heap evidence to locate allocation sources or retained objects.
- Choose ways to adjust heap and workload without misapplying parameters from other collectors.

## 1. Generational ZGC Status by JDK Version

Generational ZGC was introduced in Java 21 per JEP 439. On Java 21, generational mode must be explicitly enabled:

```bash
java -XX:+UseZGC -XX:+ZGenerational -jar application.jar
```

Default history changed in later JDKs, so use the right flags for the deployed runtime:

| JDK version | ZGC behavior |
|---|---|
| JDK 21 and 22 | Has both the older non-generational mode and Generational ZGC; to use Generational ZGC you must add `-XX:+ZGenerational` |
| JDK 23 | Generational ZGC becomes the default mode; non-generational mode is deprecated |
| JDK 24 and later | Only Generational ZGC remains; non-generational mode and the `ZGenerational` option have been removed |

Therefore, command examples in this lesson are for Java 21. When running on JDK 24 or later, use `-XX:+UseZGC`; do not copy `-XX:+ZGenerational` into new runtime configurations.

## 2. Object Lifetime and the Weak Generational Hypothesis

An object can only be reclaimed when it is no longer reachable from any GC root or live object. GC is not based on a variable leaving a statement scope or a request finishing; what matters is whether any reference path to the object remains.

The weak generational hypothesis observes that most objects in many applications have short lifetimes: they are created to perform an operation and quickly cease to be used. Examples:

- Iterators, stream pipeline objects, or intermediate objects inside a loop.
- Temporary DTOs, buffers, and strings when parsing requests.
- Query result objects used solely to build a response.
- Wrappers, lambdas, or temporary collections in a data transformation.

Some objects live longer:

- Caches, application configuration, and metadata.
- Sessions or state of active users.
- Connection pools, clients, and singleton services.
- Data held in queues, listener registries, or shared maps.

Lifetime distribution can be pictured as three groups:

```mermaid
flowchart LR
    A[Newly allocated object] --> B{Still reachable after young GC?}
    B -- No --> C[Reclaimed in Young Generation]
    B -- Yes --> D[Continues surviving and aging]
    D --> E{Retained long enough?}
    E -- Not yet --> D
    E -- Yes --> F[Promoted to Old Generation]
    F --> G[Collected in an appropriate Old cycle]
```

The diagram illustrates the concept of generational collection. Actual promotion is decided by collector heuristics; do not assume every object must live a fixed number of seconds or survive a fixed number of GC cycles defined by the application.

## 3. Young Generation, Old Generation, and Promotion

### 3.1. Young Generation

New objects are typically allocated into the Young Generation. Generational ZGC focuses on collecting this generation frequently because it has a high proportion of dead objects. If most objects disappear before or during young collections, the collector can reclaim substantial memory with a relatively small amount of live data to process.

Young collection does not mean the entire application is paused to scan the heap. ZGC performs most GC work concurrently with application threads; brief pauses still exist for steps requiring coordination with mutators.

### 3.2. Surviving objects and promotion

If an object remains reachable across multiple young collections, it can be retained and eventually promoted to the Old Generation. Promotion is normal: configuration objects, cache entries, or active sessions have valid reasons to live long.

What to monitor is the trend of retained object volume:

- Promotion rising during traffic increases while the old live set stabilizes after old collection cycles can be normal behavior.
- Old live set creeping up over many cycles without returning to a stable baseline may indicate the application is retaining extra data, an unbounded cache, or a memory leak.
- High promotion combined with high allocation rate places heavier pressure on the old generation and can increase GC work.

Generational ZGC automatically tunes generation sizes and aging/tenuring thresholds based on workload. Do not mechanically apply G1 or Parallel GC object-age settings to ZGC.

### 3.3. Old Generation

The Old Generation holds objects that have lived long enough for the collector to treat them as longer-term data. Old collections run according to ZGC heuristics and are typically less frequent than young collections. Because objects here tend to be long-lived, collecting it requires processing a larger long-term reference set.

The Old Generation is not a place holding only immutable objects. A cache or registry in the old generation can still point to young objects created later. This is why Generational ZGC needs to track references pointing from old to young.

## 4. Remembered Sets and Old-to-Young References

Suppose a long-lived cache already resides in the Old Generation, and the application later inserts a new payload into the cache:

```java
final class ResponseCache {
    private final Map<String, Payload> entries = new HashMap<>();

    void put(String key, Payload payload) {
        entries.put(key, payload);
    }
}
```

`ResponseCache` and its map may already belong to the Old Generation, while the new `payload` is allocated in the Young Generation. If a young collection only examined young objects and ignored references from the old cache, it could mistakenly conclude `payload` is no longer used.

Generational ZGC uses store barriers and remembered sets to record locations of references from old objects to young objects. When collecting the Young Generation, the collector can treat these references as additional starting points to find live young objects, rather than scanning the entire Old Generation every time.

Store barriers are a runtime cost needed to maintain cross-generation information. They are managed by the JVM/JIT; applications do not write barriers themselves. However, workloads with heavy reference writes may exhibit different throughput characteristics than workloads mainly reading or writing primitives. Measure on the real application before concluding barrier cost is significant.

## 5. Metrics to Distinguish

When analyzing Generational ZGC, do not lump every memory symptom into a single concept of "heap growing." Distinguish:

| Metric | Meaning | Diagnostic question |
|---|---|---|
| Allocation rate | Bytes/objects allocated per unit of time | How fast is the application creating objects? |
| Object lifetime | Duration or number of cycles an object stays reachable | Do objects disappear quickly or live long? |
| Young survival | Portion of objects/bytes remaining alive after young collection | How much temporary data is actually retained? |
| Promotion pressure | Rate at which surviving objects move to the Old Generation | How fast is the Old Generation receiving additional data? |
| Old live set | Amount of old data still reachable after collector processing | How much long-term data is the application retaining? |
| Heap headroom | Remaining heap space to allocate while GC runs | Does GC have enough time and space to keep up? |
| GC CPU | CPU spent on collection work and barriers | Is GC consuming excessive processing capacity? |
| Allocation stalls | Application threads waiting because GC has not reclaimed/prepared enough memory for allocation | Does allocation load exceed capacity to replenish memory? |

Allocation rate and promotion rate are not the same quantity. An application can allocate gigabytes per minute while most objects die immediately, keeping promotion low. Conversely, a workload with moderate allocation that retains almost every object can cause the old live set to grow rapidly.

Not every build exports a single promotion rate metric under the same name or format. You may need to combine GC logs, JFR, heap summaries, and load data to infer survival/promotion trends.

## 6. Allocation Pressure and Allocation Stalls

ZGC performs most work concurrently with application threads. To do so, the collector needs enough heap space for the application to keep allocating while marking and relocation are underway.

Allocation pressure increases when:

- Allocation rate spikes suddenly or stays high.
- Many surviving objects keep reclaimed memory per cycle low.
- The old live set is large and continues growing.
- Heap headroom is insufficient to absorb allocations during the time GC needs to finish its work.
- CPU is contended, leaving GC without enough resources to keep pace with the workload.

An allocation stall occurs when the application needs to allocate yet ZGC cannot supply suitable memory regions in time. This is a different issue from pause time: GC can maintain very short pauses while the application still waits to allocate under memory pressure.

Generational ZGC lowers this risk by collecting young objects more frequently and efficiently, thereby reducing work spent scanning long-lived objects in each cycle. However, it cannot reclaim reachable objects and cannot compensate for a heap that is too small relative to the application's live set and allocation rate.

## 7. Recognizing Workload Patterns

### 7.1. High allocation rate, low young survival

Example: an API creates many objects to parse requests, validate data, serialize responses, and drops references upon returning results.

Common symptoms:

- High allocation rate.
- Young collections occur frequently.
- Low portion of data surviving young collection.
- Relatively stable old live set.
- CPU spent on allocation/GC may rise, without necessarily having a memory leak.

Action plan:

- Measure allocations by class and call stack to find top allocation sites.
- Check whether redundant intermediate objects can be avoided, optimizing only if profiling proves it a bottleneck.
- Review request sizes, batching, and burst traffic.
- Do not cut allocations by reusing global mutable objects if doing so introduces concurrency bugs or retains data longer.

### 7.2. Moderate allocation rate, high promotion pressure

Example: an application creates cache entries, sessions, subscriptions, or state objects and holds them longer than expected.

Symptoms:

- Objects survive across multiple young collections.
- Old live set grows with request count or user count.
- Heap after old collection cycles does not return to a steady level.
- A few classes dominate heap dumps.

Action plan:

- Check whether caches have size bounds, TTLs, or eviction policies.
- Check whether listeners, callbacks, queues, and static maps hold unintended references.
- Check whether `ThreadLocal`s, sessions, and request contexts are cleared upon completion.
- Use heap dumps and dominator trees to trace reference paths retaining objects.
- Separate business data that genuinely must be kept from objects retained by lifecycle bugs.

High promotion does not automatically prove a memory leak. A cache growing with load can be expected behavior; compare against business bounds and post-load steady levels.

### 7.3. High allocation rate and old live set keeps growing

This scenario requires thorough investigation because the collector must both serve heavy new allocations and process an ever-larger long-term dataset.

Check:

- Whether load actually increased; compare per request/transaction instead of only total bytes/second.
- Object survival ratio and which classes are retained.
- Whether caches or queues grow without bounds.
- Whether backlogs cause tasks and payloads to be retained longer.
- Whether the heap has enough headroom for live set and allocations while GC runs.
- Whether GC CPU is throttled by the container or competing with application threads.

If the old live set is genuinely needed, raising `-Xmx` can provide additional headroom. If data grows due to unintended retention, increasing the heap only delays hitting the problem.

### 7.4. Old objects frequently referencing new objects

Example: an old cache or registry continuously receives new payloads. Old-to-young references must be recorded so young collections process them accurately.

Check whether the workload is:

- Updating long-lived data structures at very high frequency.
- Keeping temporary payloads in caches after requests finish.
- Creating excessive small objects and attaching them to long-lived objects.
- Able to use batching or data structures with clearer lifecycles.

Do not try to evade store barriers through convoluted data designs or unsafe mutable object reuse. Barriers are part of the collector's correctness mechanism; optimizations must be grounded in profiling and program correctness.

## 8. Collecting GC Logs on Java 21

Unified Logging is the current way to record GC logs. With Java 21 and Generational ZGC, you can launch the application with:

```bash
java \
  -XX:+UseZGC \
  -XX:+ZGenerational \
  -Xmx8g \
  -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar application.jar
```

In the example, `-Xmx8g` is only an illustrative value; choose it based on live set, allocation rate, host/container memory limits, and operational requirements. `gc*` captures GC information across multiple tags; `safepoint` helps correlate application stop points. File rotation prevents unbounded log growth.

When reading logs, focus on trends over time:

- Frequency and duration of young/old collections.
- Heap occupancy before and after GC cycles.
- Durations of concurrent phases and pauses.
- Changes in the old generation across cycles.
- Signs of allocation stalls or GC having to work continuously.
- Whether GC log timing coincides with latency spikes or throughput drops.

Detailed log formatting can change between JDK releases and vendors. Run `java -Xlog:help` on the exact runtime to see available tags and log levels. Avoid relying on a single log line; examine event sequences alongside application load.

## 9. Using JFR to Analyze Allocations and GC

Java Flight Recorder (JFR) collects runtime data with overhead designed for profiling and controlled production observability. You can enable recording at startup:

```bash
java \
  -XX:+UseZGC \
  -XX:+ZGenerational \
  -XX:StartFlightRecording=filename=generational-zgc.jfr,settings=profile,dumponexit=true \
  -jar application.jar
```

Open the recording in Java Mission Control (JMC) to analyze:

- Allocation samples by class and stack trace.
- GC events and phase durations.
- CPU load and thread activity.
- Periods where allocations spike sharply.
- Relationships between GC, CPU, and workload latency.

Allocation sampling is weighted sampled data, not a complete list of every created object. Use it to identify noteworthy call paths, then verify with benchmarks or additional measurements.

If you need to find long-lived objects and the reference paths retaining them, use appropriate JFR events when configured or take a heap dump in a controlled environment. Analyze the dominator tree and paths to GC roots to see which objects retain most of the heap. Heap dumps can consume significant time, I/O, and memory; weigh the impact before taking one in production.

## 10. Promotion and Lifetime Analysis Workflow

A practical workflow can proceed as follows:

1. **Establish a baseline:** record JDK/vendor, collector, `-Xms`, `-Xmx`, container limits, application version, and workload settings.
2. **Measure load:** collect request rate, throughput, payload size, concurrency, and p50/p95/p99 latency.
3. **Enable GC logs:** use unified logging to view young/old collection frequency, heap occupancy, and GC durations.
4. **Record JFR:** identify classes and call paths creating many objects while observing GC phases and CPU.
5. **Group lifetimes:** distinguish fast-dying objects, objects surviving multiple young collections, and long-term retained objects.
6. **Check old live set:** examine data remaining reachable after old collection cycles; separate legitimate caches from unintended retention.
7. **Trace retention paths:** use heap dumps/JMC to inspect dominators and GC roots when the old live set grows abnormally.
8. **Change one factor at a time:** adjust cache policy, batching, payload lifetime, heap headroom, or concurrency; do not change multiple variables together.
9. **Re-run the same workload:** compare allocation rate, old live set, GC CPU, allocation stalls, and tail latency.

For meaningful comparisons, keep workload, warm-up duration, input data, and environment as identical as possible. Record both throughput and latency; a change that lowers pauses yet raises GC CPU substantially may still miss application goals.

## 11. Heap Sizing and ZGC-Appropriate Tuning Knobs

Oracle describes ZGC as an adaptive collector that self-tunes generation sizes, GC thread counts, and tenuring thresholds. The most important tuning knob is usually maximum heap size (`-Xmx`). The heap must contain the live set and leave enough headroom to serve allocations while GC runs.

Example:

```bash
java \
  -XX:+UseZGC \
  -XX:+ZGenerational \
  -Xmx8g \
  -XX:SoftMaxHeapSize=6g \
  -jar application.jar
```

`SoftMaxHeapSize` is a soft limit ZGC tries to maintain. The collector can still exceed the soft limit, up to `-Xmx`, if needed to prevent the application from stalling due to lack of allocation space. The 6 GB and 8 GB values here only illustrate usage, not a universal recommendation.

Do not take G1 or Parallel GC sizing parameters like `-Xmn`, `-XX:NewSize`, `-XX:MaxNewSize`, `-XX:NewRatio`, or `-XX:MaxTenuringThreshold` as default tuning guidance for Generational ZGC. ZGC tunes generations itself; first measure allocation rate, live set, and heap headroom before altering documented ZGC settings.

## 12. When Should Allocation Code Be Optimized?

Not every allocation is a problem. Allocating short-lived objects is idiomatic Java, and Generational ZGC is designed to handle this workload efficiently.

Consider optimizing only when measurements show allocations incur significant cost, such as:

- A parser creating many avoidable intermediate objects without hurting code maintainability.
- A loop allocating new collections where an appropriate local structure could be used.
- Serialization creating unnecessary buffer copies.
- Caches holding objects too long when data could expire sooner.
- Queues holding large backlogs, keeping payloads alive long after creation.

Do not reuse global mutable objects just to cut allocations if that increases contention, requires complex synchronization, or leaks state across requests. Sometimes a new short-lived object is cheaper than a long-lived, hard-to-manage object pool.

## 13. Diagnostic Matrix

| Observation | Possibility to check | Next step |
|---|---|---|
| High allocation rate, stable old live set | Many short-lived objects | JFR allocation samples; inspect CPU/GC overhead |
| Young survival rises with load | Many objects live across requests or batches | Check which objects remain referenced and why |
| Old live set grows across old collections | Growing caches/queues/sessions or memory leak | Heap dump, dominator tree, GC roots |
| Heap near `-Xmx`, high allocation rate | Insufficient heap headroom or GC falling behind | Check GC CPU, live set, allocation bursts, and container limits |
| Low pauses yet rising tail latency | Allocation stalls, CPU contention, I/O, or locks | Correlate JFR, GC logs, request traces, and CPU |
| High GC CPU despite modest live set | Allocation churn, barrier workload, or resource configuration | Profile allocation call paths and hot reference writes |
| Old generation grows then shrinks after old collection | Temporary data living longer than expected or incomplete GC cycle | Monitor multiple cycles and correlate with load timing |

Do not conclude a memory leak from high heap occupancy at a single point in time. Observe post-collection values over time, and verify whether the retained data is still required by business logic.

## 14. Operational Checklist

- Confirm the runtime actually uses Generational ZGC; Java 21 requires `-XX:+UseZGC -XX:+ZGenerational`.
- Do not carry `-XX:+ZGenerational` to JDK 24 or later, where this option was removed.
- Measure allocation rate over time and per request/transaction.
- Distinguish early-dying objects from surviving and promoted objects.
- Track the old live set across multiple old collection cycles.
- Check whether caches, queues, listeners, sessions, and `ThreadLocal`s retain objects unexpectedly.
- Read GC logs and JFR together with throughput, CPU, and tail latency.
- Ensure `-Xmx` covers live set plus allocation headroom.
- Do not tune generations with G1/Parallel parameters lacking ZGC documentation support.
- Re-test on the exact JDK, vendor, container, and production workload.

## 15. Design Principles

- Treat promotion as a normal consequence of objects remaining reachable, not inherently an error.
- Distinguish allocation rate from promotion pressure and old live set.
- Leverage the Young Generation for short-lived objects; investigate long-lived objects along actual reference paths.
- Monitor old-to-young references in long-lived, frequently updated data structures.
- Remember that Generational ZGC lowers allocation stall risk without removing heap and live set limits.
- Use GC logs and JFR to identify trends, then use heap evidence to verify retention.
- Prioritize tuning data lifecycles and heap headroom based on metrics; do not apply flag tuning out of habit from other collectors.
- Measure throughput, CPU, allocation stalls, and tail latency rather than looking only at pause time.

Generational ZGC shines when most objects die young and the long-lived dataset can be managed stably. Proper analysis of promotion, lifetime, and allocation pressure pinpoints whether the issue is churn, retention, heap headroom, or GC capacity. From there, optimization can rely on evidence rather than guessing heap increases or parameter tweaks.

## References

- [JEP 439 — Generational ZGC](https://openjdk.org/jeps/439): design goals of Generational ZGC introduced in JDK 21.
- [Oracle — Java SE 21 HotSpot VM Garbage Collection Tuning Guide, Generational GC](https://docs.oracle.com/en/java/javase/21/gctuning/hotspot-virtual-machine-garbage-collection-tuning-guide.pdf): weak generational hypothesis, lifetime, generations, and performance metrics.
- [Oracle — Java SE 21 HotSpot VM Garbage Collection Tuning Guide, ZGC](https://docs.oracle.com/en/java/javase/21/gctuning/hotspot-virtual-machine-garbage-collection-tuning-guide.pdf): heap sizing, live set, allocation rate, headroom, and `SoftMaxHeapSize`.
- [Oracle — Java 21 Release Notes, Generational ZGC](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html): how to enable Generational ZGC in Java 21.
- [JEP 474 — ZGC: Generational Mode by Default](https://openjdk.org/jeps/474): generational mode becomes default starting in JDK 23.
- [JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490): removal of non-generational mode starting in JDK 24.
- [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): confirmation that ZGC only has generational mode in JDK 24.
- [Inside.java — Introducing Generational ZGC](https://inside.java/2023/11/28/gen-zgc-explainer/): explanation of the weak generational hypothesis, allocation stalls, and version-by-version mode transitions.
