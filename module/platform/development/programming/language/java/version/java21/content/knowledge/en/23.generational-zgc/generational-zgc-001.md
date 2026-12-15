# Latency Reduction Goals and the Young/Old Generation Model

## 1. What is Generational ZGC?

Generational ZGC is the generational garbage collection mode of the Z Garbage Collector (ZGC), introduced in Java 21. ZGC is aimed at applications requiring low latency, even with large heaps and high concurrency. The generational mode adds age-based object classification to reduce the work required in each collection.

The core idea is based on a common characteristic of Java applications: **most allocated objects become unused after a short period**, while a small portion survives longer. Therefore, the collector can collect the region containing new objects more frequently and handle long-lived objects on a separate cadence.

Generational ZGC divides the heap into two logical generations:

- **Young generation**: holds newly allocated objects and objects that survive a number of young collections.
- **Old generation**: holds longer-lived objects that have been retained long enough to be moved to the old generation.

These two generations have different roles and collection cycles. The young generation is collected frequently because many objects die early. The old generation is collected less frequently, matching objects with longer lifecycles.

## 2. Goal: Reducing Latency and Collection Overhead

An application can create millions of objects in a short time: request objects, DTOs, temporary strings, intermediate collections, buffers, and business-processing objects. If the collector had to inspect the entire heap on every collection, the required work could be much larger than the number of objects that are actually alive.

Generational ZGC leverages object lifetimes to focus work on the young generation:

1. New objects are typically allocated into the young generation.
2. Many objects become unreachable before the next young collection and can be reclaimed.
3. Objects still referenced after young collections can be retained or moved to the old generation according to the collector's age policy.
4. The old generation is collected on its own cycle, rather than forcing every young collection to process all long-lived objects.

As a result, the collector can reduce repeated work on long-lived objects during frequent young collections. The goal is to lower GC CPU overhead and improve application responsiveness while preserving ZGC's low pause time characteristics.

This goal should not be interpreted as meaning every GC has zero pauses or every application is faster in every scenario. Actual pause times and throughput still depend on allocation rate, object survival rate, heap size, CPU speed, I/O load, and application configuration.

## 3. Why Split Objects into Young and Old?

Consider a request-handling service. Each request creates many temporary objects to parse JSON, validate data, build responses, and write logs. Most of these objects only need to exist during request processing. After the response is sent, they are no longer referenced and can be collected.

Meanwhile, some objects such as caches, configurations, metadata, connection pools, or shared data may persist for most of the application's lifecycle. These objects do not need to be re-examined at the same frequency as temporary request objects.

| Characteristic | Young generation | Old generation |
|---|---|---|
| Typical object types | New objects, temporary request objects | Long-lived objects, caches, and shared state |
| Dead object ratio | Typically high | Typically lower |
| Collection cadence | More frequent | Less frequent |
| Goal | Quickly reclaim short-lived objects | Reclaim long-lived objects when no longer reachable |
| Impact if many objects survive | Increases retention/relocation work and promotion | Increases data to track in old cycles |

This is a conceptual model. Applications do not declare which objects belong to young or old. The JVM automatically manages allocation, age tracking, and moving objects between generations.

Do not infer from this model an exact Eden and two Survivor spaces layout like some other collectors. Generational ZGC manages generations using ZGC's internal page mechanisms and policies; applications do not configure or directly manipulate those regions.

## 4. Object Lifecycle Across Two Generations

A simplified model of an object can be described as follows:

```mermaid
flowchart TD
    A[Object is allocated] --> B[Young generation]
    B --> C{Still referenced during young GC?}
    C -->|No| D[Reclaim object]
    C -->|Yes| E[Retain in young or increment age]
    E --> F{Eligible for promotion?}
    F -->|Not yet| B
    F -->|Yes| G[Old generation]
    G --> H{Still reachable during old GC?}
    H -->|Yes| I[Retain]
    H -->|No| J[Reclaim object]
```

Explanation:

- When the program creates an object, the JVM allocates it in the young generation.
- During a young collection, objects that are no longer reachable are reclaimed.
- Objects that remain reachable can stay in the young generation to be evaluated in subsequent cycles.
- Objects that survive long enough can be promoted to the old generation.
- When an object in the old generation becomes unreachable, an old collection can reclaim it.

The diagram only illustrates the generational principle. Promotion criteria, collection timing, and page layout are JVM implementation details; application logic should not depend on a fixed number of GC cycles or a specific object age.

## 5. Young Collection and Old Collection

Generational ZGC has separate collection activities for the young and old generations. They coordinate to maintain reference graph correctness while avoiding scanning the entire heap on every young collection.

### 5.1. Young collection

Young collection focuses on objects belonging to the young generation. Because many new objects die early, the collector can often reclaim most of this region without processing all long-lived objects in the old generation.

During collection, the collector must identify which young objects remain reachable, retain those objects, and reclaim the rest. Surviving objects can be retained or promoted when appropriate.

### 5.2. Old collection

Old collection processes objects belonging to the old generation. Because objects here tend to live longer, collection can happen less frequently than young collection. The old generation still needs to be collected: once long-lived objects can also become unreachable when caches are cleared, sessions expire, or data structures are replaced.

### 5.3. Concurrent activities

ZGC is designed to perform most collection work concurrently with application threads. This helps limit the time the application must stop waiting for GC. However, "concurrent" does not mean there are never stop-the-world pauses. Certain brief phases may still require synchronizing with application threads.

Generational ZGC must also perform tasks such as marking live objects, processing references, relocating objects when needed, and maintaining reference consistency. The design goal is to perform most of that work concurrently, not to eliminate GC overhead completely.

ZGC automatically tunes generation sizes, GC thread counts, and tenuring thresholds based on the workload. Therefore, the first tuning step is usually measuring allocation rate, live set, heap headroom, and GC CPU rather than fixing young/old sizes to an arbitrary ratio.

## 6. References from Old Generation to Young Generation

A challenge for generational collectors is that old objects can hold references to new objects. If a young collection only inspects objects in the young generation and ignores references from the old generation, it could mistakenly reclaim objects that are still in use.

Example:

```java
final class SessionRegistry {
    // The registry can be long-lived and promoted to the old generation.
    private final Map<String, Session> activeSessions = new HashMap<>();

    void register(String id, Session session) {
        activeSessions.put(id, session);
    }
}

final class Session {
    private final byte[] temporaryState = new byte[1024];
}
```

`SessionRegistry` may live long in the old generation, while a newly created `Session` resides in the young generation. The reference from the registry to the session keeps the session reachable.

To handle this case without scanning the entire old generation on every young collection, generational collectors maintain information about cross-generation references, commonly called a **remembered set**. Barriers during execution help record or maintain the required information when references are created or modified.

When collecting the young generation, the collector can use the remembered set to find references from the old generation into the young generation. Thus, it knows which young objects are still kept alive by old objects.

Remembered sets and barriers are internal JVM details. Applications do not need to manually record cross-generation references or change how Java object graphs are written to support the collector.

## 7. Role of Barriers and Object Relocation Mechanisms

ZGC uses colored pointers and load barriers to support managing object state, processing references, and relocating objects concurrently. In generational mode, the collector needs additional information and work to track relationships between the two generations, including old-to-young references.

Conceptually:

- **Load barriers** allow the JVM to inspect and handle references when the application reads an object reference, including cases where the object has been relocated.
- **Store barriers** support tracking reference mutations needed for generational operation, such as maintaining remembered sets.
- **Colored pointers** carry metadata that ZGC uses to manage reference state and support concurrent GC phases.

These mechanisms allow the collector to coordinate with the running application to maintain reference correctness. They are ZGC implementation details, not APIs that application programs call directly.

Do not try to optimize code by relying on colored pointer bit layouts, object addresses, or relocation timing. Those details can change across JDK releases and are not part of the Java language contract.

## 8. Enabling Generational ZGC in Java 21

In Java 21, generational ZGC can be enabled using the following JVM options:

```bash
java -XX:+UseZGC -XX:+ZGenerational -Xms4g -Xmx4g -Xlog:gc -jar application.jar
```

Meaning:

- `-XX:+UseZGC`: selects the Z Garbage Collector.
- `-XX:+ZGenerational`: enables ZGC's generational mode in Java 21.
- `-Xms4g`: sets the initial heap size to 4 GB.
- `-Xmx4g`: sets the maximum heap limit to 4 GB.
- `-Xlog:gc`: logs GC events to observe behavior.

The `-Xms` and `-Xmx` options in the example are only illustrative values, not a recommended configuration for every application. Choose the heap based on footprint, allocation rate, live object volume, and deployment environment memory limits.

Because ZGC performs most of its work concurrently with the application, the heap needs enough room for the live set and for new allocations that continue to occur while GC is running. If the maximum heap is too close to the live object volume or the allocation rate is high, the application may have to wait for GC to reclaim enough space. This is why headroom must be evaluated rather than looking only at pause time.

In Java 21, `-XX:+ZGenerational` must be specified to enable this mode. When deploying on a different JDK version, check the documentation for that exact version because default states and GC options can change across releases. Do not copy Java 21 flags to newer JDKs without verification.

## 9. Observing Generational ZGC Behavior

After enabling GC logging, you can observe the frequency and duration of collections:

```bash
java -XX:+UseZGC -XX:+ZGenerational -Xlog:gc* -jar application.jar
```

When analyzing logs, pay attention to:

- Frequency and duration of young collections.
- Frequency and duration of old collections.
- Young/old capacity before and after collection cycles.
- Number of surviving objects and promotion trends.
- Heap occupancy and heap growth rate between cycles.
- Pause duration and CPU time used by GC.
- Signs of allocation stalls or memory pressure under high allocation rates.

Do not look solely at pause time. A collector with low pauses that consumes excessive CPU or lets the heap grow to its limit can still impact service throughput and stability.

You can combine Java Flight Recorder (JFR), GC logs, application metrics, and load tests to compare under the same workload. When benchmarking, keep input data, concurrency, heap limits, CPU quotas, and warm-up time stable; changing multiple factors simultaneously makes it hard to identify what caused an improvement or regression.

## 10. Which Workloads Can Benefit?

Generational ZGC is generally worth evaluating for applications with these characteristics:

- High allocation rate: creating many objects during request or message processing.
- High proportion of short-lived objects: many objects become unreachable quickly.
- A relatively stable set of long-lived objects such as caches, metadata, or configurations.
- Need for low pause times and consistent latency, especially at high percentiles like p99.
- Heap large enough that the cost of frequently scanning long-lived objects becomes significant.

Examples can include API servers, event processing systems, data services, and applications with high request concurrency. However, application category names alone are not enough to conclude which collector is better; measurement on the actual workload is required.

### 10.1. Cases requiring careful benchmarking

If most of the heap consists of long-lived objects, the young generation survival rate is high, or the application frequently mutates references between old and young objects, the benefit of collecting the young generation separately may diminish. Remembered sets and barriers also have CPU and memory costs.

If the application is bottlenecked by CPU, I/O, locks, or external services, switching collectors may not improve the primary bottleneck. GC tuning does not replace query optimization, reducing unnecessary allocations, bounding concurrency, or handling backpressure.

## 11. Generational ZGC Does Not Replace Application Memory Management

Generational ZGC automatically reclaims unreachable objects, but it cannot reclaim objects still held by application references. An unbounded cache, an unregistered listener, a collection retaining infinite history, or a static map accumulating data can still cause the heap to grow continuously.

When suspecting a memory leak:

1. Track heap occupancy after comparable GC cycles.
2. Inspect which objects are long-lived and hold reference chains to GC roots.
3. Check caches, static fields, listeners, `ThreadLocal`s, and unbounded collections.
4. Use a heap dump or suitable profiler to find dominators and retained sizes.
5. Fix reference lifecycles in the application; do not just increase the heap or switch collectors.

The collector can reclaim dead objects faster, but it does not change object reachability. Distinguishing high allocation from a memory leak is an important step when evaluating generational GC effectiveness.

## 12. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Young generation only holds newly created objects for a fixed time interval | Surviving objects can remain in young across multiple cycles before promotion |
| All long-lived objects are kept forever in the old generation | Old objects are still collected when no longer reachable |
| Generational ZGC has no stop-the-world pauses | ZGC performs most work concurrently but can still have short pauses |
| Using ZGC means heap size does not matter | Heap still has limits; allocation rate and live object volume still matter |
| Applications must classify objects into young/old themselves | The JVM automatically manages generations and promotion |
| Remembered set is an application-managed collection | It is an internal data structure of the collector |
| Generational ZGC is always faster than every other collector | Effectiveness depends on workload, heap, CPU, and latency/throughput requirements |
| Low pause time means allocation stalls cannot happen | Allocation pressure and lack of headroom can still force the application to wait |

## 13. Generational ZGC Evaluation Checklist

Before enabling in production, check:

1. Is the application running on a supported JDK 21 update and is the `-XX:+ZGenerational` flag recognized?
2. Is the heap limit appropriate for the container or host, with enough headroom for native memory and off-heap components?
3. Does the workload create many short-lived objects or mostly retain long-lived objects?
4. Are allocation rate, promotion, and old-generation occupancy being observed?
5. Are GC logs/JFR enabled in a representative benchmark environment?
6. Have p95/p99 latency, throughput, GC CPU, and heap occupancy been compared under the same load?
7. Are there memory leaks or unbounded caches that need fixing in the application?
8. Is there a rollback and post-deployment monitoring plan?

## 14. Official References

- [JEP 439 — Generational ZGC](https://openjdk.org/jeps/439): goals, generational model, and technical design introduced in JDK 21.
- [Java 21 — Z Garbage Collector](https://docs.oracle.com/en/java/javase/21/gctuning/z-garbage-collector.html): how to use and configure ZGC in Java 21.
- [Java 21 — Garbage Collection Tuning](https://docs.oracle.com/en/java/javase/21/gctuning/): guide to observing and tuning GC behavior.
- [Java 21 — Unified Logging](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): `-Xlog` syntax for recording runtime events.

Generational ZGC reduces repeated collection work on long-lived objects by processing young and old generations on separate cadences. Young collection focuses on new objects and typically reclaims many short-lived objects; old collection handles objects that survive longer. This mechanism aims to reduce GC overhead and maintain low latency, though effectiveness should be verified via GC logs, JFR, and benchmarks on actual workloads. In Java 21, enable this mode with `-XX:+UseZGC -XX:+ZGenerational`.
