# Short-Lived Objects, Long-Lived Objects, and the Benefits of Generations

## Objectives

After this lesson, you will be able to:

- Explain why most objects in many Java applications exist only for a short time.
- Distinguish short-lived objects, long-lived objects, and medium-lived objects based on reachability.
- Describe how the young generation and old generation help the collector focus work on areas with more garbage.
- Explain the benefits Generational ZGC aims for: reducing allocation stalls, reducing required heap headroom, and reducing CPU spent on GC.
- Distinguish ZGC's generational mechanism from the organization of other collectors.
- Configure, observe, and evaluate Generational ZGC using tools applicable on current JDKs.

## Status of Generational ZGC in Modern Java

ZGC is HotSpot's low-latency garbage collector. Most of ZGC's expensive work runs concurrently with the application, keeping GC-induced pauses very short and largely independent of heap size. ZGC is suitable for applications sensitive to response time, though concurrent activity still consumes CPU and requires enough reserve memory to serve allocations while GC is running.

Generational ZGC maintains two logical generations: the **young generation** for new objects and the **old generation** for objects that have persisted longer. This design is based on the observation that most allocated objects become garbage after a short time, while a smaller portion continues to be used by the application long term.

The feature history should be clearly distinguished:

| Version | Change | Current Implication |
|---|---|---|
| JDK 21 | JEP 439 introduced Generational ZGC. | This marks the introduction of the generational design. |
| JDK 23 | JEP 474 switched ZGC to generational mode by default and marked non-generational mode as deprecated for removal. | When ZGC is selected, the JVM uses generational mode by default. |
| JDK 24 and later | JEP 490 removed non-generational mode and the `ZGenerational` option. | ZGC only has generational mode. |
| JDK 27 | Generational ZGC remains the current ZGC mode. | Use `-XX:+UseZGC`; no generational flag is needed. |

On current JDKs, do not add `-XX:+ZGenerational` or `-XX:-ZGenerational` to launch commands. Those flags belonged to the transition period, and the `ZGenerational` option was removed in JDK 24. Current ZGC configuration is covered later in this lesson.

## Object Lifetimes in a Java Application

An object created with `new` does not automatically become garbage when a method ends. The JVM can reclaim memory when the object is no longer reachable from live references, such as active local variables, fields of live objects, static variables, or other GC roots.

Common lifetimes can be grouped into three categories:

- **Short-lived objects:** created to serve a small operation and then no longer referenced. Examples: iterators used in a loop, temporary objects for normalizing data, intermediate buffers, DTOs used only in a single processing step, or request objects after a request completes.
- **Medium-lived objects:** exist throughout a longer task or processing session. Examples: result structures of a report, data held while running a batch, or objects serving a transaction.
- **Long-lived objects:** retained across many collections because the application still needs them. Examples: caches, loaded configurations, lookup tables, shared data, or connection management components.

This classification is based on actual lifetime, not on class names or how developers create objects. A `String` might live a few microseconds if used temporarily, yet could live for the entire lifetime of the process if held in a cache. Likewise, a large object is not necessarily long-lived; size and lifetime are distinct properties.

### Example of Objects That Die Young

```java
void handleRequest(Request request) {
    String normalizedPath = normalize(request.path());
    List<String> pathParts = splitPath(normalizedPath);
    Iterator<String> iterator = pathParts.iterator();

    while (iterator.hasNext()) {
        validateSegment(iterator.next());
    }

    responseWriter.write(buildResponse(request));
}
```

`normalizedPath`, `pathParts`, `iterator`, and intermediate objects can become garbage once the request is processed, provided no other references retain them. Many repeated requests can generate a large volume of such temporary objects.

### Example of Long-Lived Objects

```java
final class ApplicationServices {
    private final Map<String, Product> productCache;
    private final AppConfig config;

    ApplicationServices(Map<String, Product> productCache, AppConfig config) {
        this.productCache = productCache;
        this.config = config;
    }
}
```

If `ApplicationServices` remains referenced by the application, `productCache` and `config` can survive across very many requests. These objects are genuinely live data, and GC must preserve them during collection.

## Weak Generational Hypothesis

Generational GC is based on the *weak generational hypothesis*: **most objects live for only a short time**. This observation is not universally true for every application, but it appears in many real-world workloads.

A typical lifetime distribution has a large peak for objects that were recently allocated and quickly become garbage. Behind that peak is a smaller number of objects that survive across many processing stages, such as long-lived caches or configurations.

```mermaid
flowchart LR
    A[Newly allocated object] --> B[Young generation]
    B --> C{Still referenced at collection?}
    C -->|No| D[Reclaim memory]
    C -->|Yes| E[Retain and track age]
    E --> F[Eligible for promotion]
    F --> G[Old generation]
    G --> H[Collect old generation when needed]
```

The JVM does not ask developers which objects are short-lived or long-lived. It observes survival across collection cycles and automatically manages retention and promotion. An object that is still referenced is kept; an unreachable object can be reclaimed.

This hypothesis may not fit some workloads. If most objects survive across many cycles, the young generation may contain a high proportion of live data, reducing the benefit of collecting it frequently. Therefore, measure on your actual workload rather than assuming every application shares the same lifetime distribution.

## How Young Generation and Old Generation Work

### Young Generation

This is where new objects are managed. In many applications, this area holds many temporary objects, so the garbage ratio can be high. When the young generation is collected, GC can reclaim unreferenced objects without having to process the entire set of long-lived objects in the heap every time.

Objects surviving one or more young collections can continue to be kept. When they reach an age threshold managed by the JVM, they are promoted to the old generation. The promotion threshold is not a fixed number that the application should set manually; JDK 27 documents that ZGC automatically tunes tenuring thresholds according to the workload.

### Old Generation

The old generation holds objects that have existed long enough and remain referenced by the application. These objects typically change less in membership than new objects, though they can still become garbage when the application drops references to them.

ZGC does not need to collect the old generation at the same frequency as the young generation. It can schedule old collection work for appropriate times, while the young generation is processed more frequently to reclaim objects that die young.

### Do Not Confuse ZGC's Model with Other Collectors

The young/old concept is a general foundation of generational GC, but memory layout and collection cycle execution depend on the collector. You should not copy Eden/Survivor diagrams or stop-the-world minor/major collection procedures from another collector verbatim to describe Generational ZGC's internals.

For ZGC, the key point is that the two generations are managed adaptively and most heavy work runs concurrently. JDK 27 specifies that ZGC automatically tunes generation sizes, the number of GC threads, and promotion thresholds. Applications do not manually move objects between the two generations and do not need to decide when to collect the old generation.

## Why Do Generations Reduce GC Costs?

### 1. Collecting Focused on Areas with More Garbage

If most new objects die early, collecting the young generation frequently can free significant memory with a relatively small amount of live objects to process. GC does not have to process the entire set of long-lived objects on every young object collection.

The old generation still needs to be collected because long-lived objects can eventually become garbage too. However, separating generations allows GC to schedule that work on demand and at a more appropriate frequency.

### 2. Reducing the Risk of Allocation Stalls

Applications can allocate new objects very rapidly. If GC cannot keep pace with the allocation rate, memory can run out before GC reclaims enough space, forcing application threads to wait for allocation. This is an allocation stall.

Generational ZGC aims to reduce this risk by collecting short-lived objects more frequently. When the young generation contains many unreferenced objects, GC can reclaim that memory faster than if it had to process the entire set of long-lived objects in every cycle.

### 3. Reducing Required Heap Headroom

ZGC runs concurrently with the application, so the heap must have room for new objects while GC is working. If the allocation rate is high, this reserve space may need to be large to prevent the application from waiting on GC.

Reclaiming young objects more efficiently can help reduce the heap headroom required to absorb the allocation rate. This is a design goal of Generational ZGC, not a guarantee that every application can reduce `-Xmx` by the same percentage.

### 4. Reducing CPU Dedicated to Collection

If GC frequently has to process many live objects, it must perform more marking work and reference maintenance. Generations allow prioritizing the area with many objects that die young and reducing how often the old live set is processed.

JEP 439 aims to reduce CPU overhead spent on GC. Actual results depend on object survival rates, allocation rate, live set, and the application's CPU resources.

### 5. Preserving ZGC's Low-Latency Goal

ZGC is designed to keep pauses short and perform most heavy work concurrently. Generations add a way to focus work on young objects, improving collection efficiency while preserving the low-latency objective. Even so, concurrent GC still consumes CPU and still has coordination points that pause the application; it should not be understood as having zero pauses at all.

## Example Workloads and Expected Benefits

| Workload Type | Typical Lifetime Distribution | Potential Impact from Generations |
|---|---|---|
| API server handling many short requests | Many DTOs, strings, iterators, and intermediate objects die after each request; some caches live long. | Young collections can reclaim many temporary objects, reducing GC work on the live cache set. |
| Batch data processing pipeline | Creates many intermediate objects during a batch; results or configs may live longer. | Can reclaim temporary objects after each processing stage more efficiently. |
| Service holding a large cache | A set of objects remains referenced for a long time. | Young objects are still handled separately, but an old generation with a large live set still needs CPU and memory to collect. |
| Application allocating objects mainly to keep long term | Many objects survive across multiple cycles. | Benefits may be lower than workloads with many short-lived objects; benchmarking is needed. |

Generations do not automatically turn long-lived objects into garbage. If a cache retains references to millions of objects, they remain part of the live set and require memory. Unnecessary reference retention must be addressed at the application level if the live set grows unexpectedly.

## Configuring Generational ZGC on Current JDKs

On JDK 27, enable ZGC with `-XX:+UseZGC`. Generational mode has been the sole mode of ZGC since JDK 24, so no `ZGenerational` flag is needed.

```bash
java -XX:+UseZGC -Xms2g -Xmx6g -Xlog:gc -jar application.jar
```

Meaning:

- `-XX:+UseZGC`: selects ZGC.
- `-Xms2g`: sets the initial heap to 2 GB.
- `-Xmx6g`: sets the maximum heap limit to 6 GB.
- `-Xlog:gc`: enables basic GC logging to observe collection activity.

Heap values are only examples. Choose `-Xmx` large enough for the live set and enough headroom for the application to continue allocating while ZGC runs. If the maximum heap is set too low, the application may stall waiting for GC to reclaim memory; if too much is allocated, the process may occupy unnecessary memory.

A soft limit can also be set with `-XX:SoftMaxHeapSize`, though this is a soft target for ZGC's heuristics. The JVM is still permitted to exceed the soft limit up to `-Xmx` if necessary to avoid stalling the application due to memory shortage. Only add this option after measuring the workload and understanding deployment memory limits.

Do not copy old flags to separately enable or disable generational mode. Do not use `-XX:-ZGenerational` on current JDKs because that option has been removed. Also do not apply G1 young-generation tuning options to ZGC if the ZGC documentation for that exact version does not support them.

## Observing and Evaluating Benefits

You cannot conclude that Generational ZGC is better merely because young collections happen frequently or pauses are short. Observe both memory behavior and application performance.

### Enabling GC Logs

```bash
java -XX:+UseZGC -Xmx6g -Xlog:gc* -jar application.jar
```

`-Xlog:gc*` provides more detailed information than `-Xlog:gc`, which is useful when investigating collection cycles, heap usage, and GC phases. Detailed logs can produce large volumes of data; in production, configure appropriate log rotation and storage capacity.

### Metrics to Monitor

- **Allocation rate:** amount of memory allocated by the application over time. High rates usually cause GC to run more frequently.
- **Live set:** amount of objects still referenced after GC processing. A large live set creates a higher baseline heap demand.
- **Young/old collection activity:** frequency and duration of collection activities for each generation.
- **Allocation stalls:** signs that application threads must wait for GC to reclaim memory to continue allocating.
- **GC CPU:** CPU dedicated to GC and remaining CPU for the application.
- **Latency:** response time, especially p95 and p99 percentiles.
- **Throughput:** number of requests or tasks completed per unit of time.
- **Heap committed and footprint:** heap memory committed by the JVM and total memory used by the process.

### Benchmarking Process

1. Choose a workload representative of normal and peak load; keep input data identical across runs.
2. Record allocation rate, live set, CPU, throughput, and p95/p99 latency of the current configuration.
3. Run the same workload with `-XX:+UseZGC`, allocate sufficient heap, and enable GC logging.
4. Run long enough to pass warm-up and capture many steady-state GC cycles.
5. Compare latency, throughput, CPU, and memory together; do not look only at pause time.
6. Repeat when changing the JDK, CPU limits, memory limits, or load characteristics.

If the goal is to reduce latency, check p95/p99 and spikes. If the goal is to reduce infrastructure cost, inspect CPU, committed heap, and footprint. A configuration with short pauses that consumes excessive CPU or memory may not be the right choice.

## When Can Generational Benefits Be Low?

Generational ZGC does not guarantee equal improvement for every workload. Benefits may be lower when:

- Most objects survive across multiple cycles because the application holds references for a long time.
- The live set occupies most of the heap and the old generation requires significant work to process.
- The application is CPU-constrained to the point where concurrent GC competes heavily with business threads.
- The heap is too small relative to the live set and allocation rate, leaving GC with insufficient headroom.
- The performance bottleneck lies in I/O, lock contention, algorithms, or database access rather than GC.

In these cases, review data structures, cache lifetimes, allocation rate, heap, and CPU resources. Changing collectors cannot replace fixing an unnecessarily large live set or an algorithm that allocates too many objects.

## Common Mistakes

- **Thinking all objects have the same lifetime:** lifetime depends on reachability, not class name or object size.
- **Assuming developers must assign objects to young/old:** the JVM tracks age and manages promotion automatically.
- **Confusing Generational ZGC with G1:** both have generations, but their algorithms, memory layouts, and pause behaviors differ.
- **Using Eden/Survivor or minor/major terminology as if they were ZGC internals:** use young/old collection concepts when discussing Generational ZGC and check documentation for the exact collector.
- **Thinking long-lived objects are never collected:** once unreachable, objects in the old generation can still become garbage.
- **Thinking ZGC has no pauses or uses no CPU:** most work runs concurrently, but coordination points and CPU costs still exist.
- **Using the `ZGenerational` flag on new JDKs:** the option was removed in JDK 24; only `-XX:+UseZGC` is needed.
- **Shrinking the heap simply because young collection is efficient:** you still must provide enough memory for the live set and headroom while GC runs.
- **Evaluating solely by pause time:** you must also measure throughput, CPU, allocation rate, live set, and footprint.

## Conclusion

Generations leverage the fact that many objects in an application live for only a short time, while a smaller set persists longer. Generational ZGC collects the young generation more frequently and schedules old generation collection on demand, aiming to reduce allocation stalls, required heap headroom, and GC CPU overhead. ZGC automatically tunes generation sizes, GC thread counts, and promotion thresholds; applications mainly need to provide sufficient heap and measure actual workloads. On JDK 27, Generational ZGC is the current ZGC mode; since JDK 24, non-generational mode and the `ZGenerational` flag have been removed.

## References

- [JEP 439: Generational ZGC](https://openjdk.org/jeps/439) — introduces young/old generations and goals to reduce allocation stalls, heap overhead, and CPU overhead.
- [JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) — switches ZGC's default mode to generational in JDK 23.
- [JEP 490: ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — removes non-generational mode in JDK 24.
- [Oracle Java SE 27 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html) — current ZGC behavior, automatic tuning, heap sizing, and related options.
- [Oracle Java SE 27 — Garbage Collector Implementation](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-collector-implementation.html) — weak generational hypothesis, object lifetime distribution, and generation concepts.
- [Oracle JDK 23 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-23.html) — notes that Generational ZGC became the default mode in JDK 23.
- [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — notes that non-generational ZGC mode was removed.