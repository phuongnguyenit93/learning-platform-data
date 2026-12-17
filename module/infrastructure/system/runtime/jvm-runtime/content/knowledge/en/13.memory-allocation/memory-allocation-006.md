# Short-Lived Objects, Long-Lived Objects, and GC Pressure

In a Java application, objects are created continuously: requests create DTOs, parsers create tokens, loops create iterators, serializers create buffers, and frameworks create wrappers. Most temporary objects become unreachable very quickly. Other objects are held in caches, sessions, queues, or registries and survive across multiple garbage collection (GC) cycles.

GC is designed to handle these lifetime patterns, especially through the generational hypothesis: many objects die young, while a small fraction live long. However, **short-lived objects do not mean zero cost**, and **long-lived objects are not automatically a memory leak**. To understand GC pressure, distinguish allocation rate, live set, retained heap, promotion rate, and object scanning/relocation overhead.

## 1. Object Lifecycles and Two Lifetime Groups

### 1.1 Short-Lived Objects

Short-lived objects typically serve only a single operation or a small stage within a request:

- Temporary DTOs used to pass data across layers.
- Intermediate Strings, builders, tokens, and buffers during parsing or serialization.
- Iterators, lambda captures, wrappers, and temporary collections.
- Computation results used only inside one method.
- Request-scoped objects whose references are released once the request completes.

Example:

```java
Response handle(Request request) {
    ParsedInput parsed = parser.parse(request.body());
    ValidationResult validation = validator.validate(parsed);
    return renderer.render(validation);
}
```

`ParsedInput` and `ValidationResult` may only be needed while processing the request. Once frames exit and no references hold them, they become candidates for GC reclamation. Actual collection timing is decided by the collector; the JVM does not necessarily reclaim them immediately when the method returns.

### 1.2 Long-Lived Objects

Long-lived objects are typically retained by components whose lifecycle outlives individual requests or tasks:

- Singletons, application contexts, or service registries.
- Caches, session stores, and configuration data.
- Connection pools, thread pools, and queues.
- Metadata, schemas, templates, or reused structures.
- Listeners, callbacks, scheduled tasks, and `ThreadLocal`s.

Long-lived objects can be completely legitimate when their count and size are controlled. For example, a capacity-bounded cache with an eviction policy is an intentional way to retain objects long-term. Problems arise when objects are retained unexpectedly, grow without bound, or keep an entire large object graph alive.

### 1.3 Lifetime Is Not a Fixed Property of a Class

A class does not itself decide whether its instances are short-lived or long-lived. Of the same `User` type, one instance may exist only for a single request, while another is kept in a session for hours. Lifetime depends on reachability paths from GC roots, not merely the class name or the `new` call site.

```mermaid
flowchart TD
    A[Object is allocated] --> B{Still reachable?}
    B -- No --> C[Eligible for collection]
    C --> D[GC reclaims in an appropriate cycle]
    B -- Yes --> E[Remains alive]
    E --> F{References released?}
    F -- Yes --> C
    F -- No --> E
```

Unreachable objects can be collected, but GC makes no promise on the exact moment. As long as an object remains reachable from a stack, static field, JNI handle, or another GC root, GC must keep it alive.

## 2. Metrics to Distinguish When Discussing GC Pressure

### 2.1 Allocation Rate

**Allocation rate** is the volume of object memory allocated per unit of time, typically expressed in MB/s or GB/s. It is the total rate of allocation, not the heap currently in use at one point in time.

For instance, one service may allocate 500 MB of objects in a minute while most objects die within milliseconds; post-young-GC heap can stay small. Conversely, another service may allocate only 30 MB in a minute yet gradually retain all objects in a static cache, causing the live set to climb steadily.

A high allocation rate can cause:

- Frequent TLAB refills and increased allocation work.
- More frequent young GCs.
- Higher CPU spent on GC and higher cost of copying/scanning live objects.
- Greater latency variance when allocation bursts trigger collections.
- Increased promotion pressure if objects survive multiple young collections.

A high allocation rate does not automatically prove a memory leak. Check whether objects die quickly or are retained.

### 2.2 Live Set and Retained Heap

**Live set** is the set of objects still reachable at a point in time from GC's perspective. **Retained heap** of an object or dominator is the memory that could be freed if that object and objects reachable only through it became unreachable.

These two concepts answer different questions:

- Live set: after GC runs, how much data still needs to be kept?
- Retained heap: which object or reference branch is holding how much memory?

A small object can have a huge retained heap. For example, an entry in a static map takes only tens of bytes yet references a session holding thousands of objects.

### 2.3 Used, Committed, and Maximum Heap

These three figures should also not be confused:

| Metric | Meaning |
|---|---|
| Used heap | Amount of heap currently in use at measurement time. |
| Committed heap | Amount of heap the JVM has committed and can use without requesting more from the OS. |
| Maximum heap | Maximum heap limit configured or reported by the runtime. |

After GC, used heap may drop sharply while committed heap remains high to serve future allocations. That is not automatically a leak. Examine used heap trends after comparable collections, live set, and retained objects rather than relying on a single snapshot.

### 2.4 Promotion Rate and Object Age

In generational collectors, objects surviving young collection cycles can be moved to the old generation. **Promotion rate** is the rate at which data is promoted, typically in bytes/s or MB/s. A high promotion rate can make the old generation grow rapidly and put pressure on mixed/old collections.

Object age in GC is not necessarily wall-clock time in seconds. In many generational collectors, age is counted by the number of young collections an object survives. An object living only 100 ms across frequent GC cycles can gain age faster than an object living several minutes in a workload with rare GCs.

## 3. The Generational Hypothesis and How GC Exploits Object Lifetimes

### 3.1 Generational Hypothesis

The generational hypothesis observes that in many workloads, most newly created objects soon stop being used; only a small fraction live long. Generational collectors exploit this by collecting regions holding young objects more frequently, while collecting older-object regions on separate schedules and conditions.

In a common organization:

- **Young generation** holds newly created or young objects.
- **Eden** is where most new objects are allocated.
- **Survivor spaces** hold objects surviving one or more young collections.
- **Old generation** holds objects that have lived long enough or were allocated directly per collector policy.

Not every collector or JVM version has the exact same physical layout. G1 organizes the heap into regions yet still assigns regions Eden, Survivor, and Old roles. Generational ZGC adds generational separation in modern JDKs. Some modes/collectors use different models; read the documentation for your exact JDK and active collector.

### 3.2 Common Path of a Young Object

```mermaid
flowchart TD
    A[Allocation] --> B[Eden]
    B --> C{Still reachable at young GC?}
    C -- No --> D[Reclaim memory]
    C -- Yes --> E[Survivor / increment age]
    E --> F{Eligible for promotion?}
    F -- Not yet --> C
    F -- Yes --> G[Old generation]
    G --> H[Retained until no longer reachable]
    H --> I[Old / mixed / concurrent collection per collector]
```

This diagram shows a conceptual path, not a mandatory schedule for every object. Collectors may adjust promotion age, use adaptive age thresholds, or allocate certain objects directly into other areas.

### 3.3 Young Collection

Young collections focus on areas holding young objects. The collector identifies reachable objects, preserves live ones, and reclaims unreachable space. In copying/evacuating collectors like G1, live objects can be relocated to Survivor or Old regions; references are updated per collector mechanism.

If most objects in Eden die rapidly, little data survives young GC and collections can be efficient. If many objects survive across cycles, the collector must scan and copy more data, Survivor may experience pressure, and promotions rise.

### 3.4 Promotion and Old Generation Pressure

Objects can be promoted when age reaches a threshold, when Survivor runs out of space, or under collector-specific policies. When the old generation accumulates too many live objects, GC has to do more work to determine reachability and reclaim space. With G1, mixed collections can reclaim some old regions alongside young regions; concurrent marking cycles identify reclaimable old regions.

Unusually high promotion rates can stem from:

- Long-running requests/tasks causing temporary objects to survive multiple young GCs.
- Queues backing up and holding unprocessed tasks and payloads.
- Unboundedly growing caches or sessions.
- Large buffers held across multiple stages.
- Higher survival rates from workload shifts or overly frequent GCs relative to object lifetimes.

## 4. Object Allocation: TLAB and the Fast Path

### 4.1 Thread-Local Allocation Buffer

HotSpot typically uses a **Thread-Local Allocation Buffer (TLAB)** to reduce contention when multiple threads allocate concurrently. Each platform thread can be assigned a small slice in Eden. When allocating an object that fits in the TLAB, the thread usually only needs to check the boundary and advance an allocation pointer (bump pointer), without locking a shared heap structure per object.

```mermaid
flowchart LR
    T[Thread allocates object] --> Q{Space left in TLAB?}
    Q -- Yes --> F[Bump pointer in TLAB]
    Q -- No --> R[Refill TLAB or slow path]
    R --> E[Acquire new region from Eden]
    E --> F
    F --> O[Object initialized]
```

TLAB is a HotSpot implementation detail, not a requirement mandated by the Java specification. Not every allocation goes through a TLAB: objects too large for the remaining buffer, unsuitable TLAB states, or special allocation paths can take the slow path.

### 4.2 Why Is Allocation Usually Cheap Yet Not Free?

The fast allocation path is typically very short, yet still has costs:

- Initializing object headers and default fields.
- Updating the allocation pointer.
- Refilling TLABs or synchronizing on the slow path.
- Putting pressure on the young generation and triggering GC.
- Scanning/copying live objects during collections.
- Increasing write-barrier/card-marking work when writing references per collector requirements.

An application creating many small objects can achieve high throughput if they die young. Still, when the allocation rate is very high, GC must run frequently and consume substantial CPU.

### 4.3 Large Objects and Humongous Allocation

Some collectors handle large objects on a separate path. For example, in G1, objects sized at roughly half a region or larger are treated as humongous objects and allocated across one or more contiguous humongous regions. These objects can increase fragmentation or make finding large enough contiguous regions difficult.

Thresholds and handling depend on the collector. Do not apply G1's humongous concept to every JVM. When logs show `Humongous regions`, inspect large array/buffer sizes, allocation counts, and reference retention times.

## 5. Object Churn: High Allocation, Rapid Death

### 5.1 What Is Churn?

Object churn is when an application creates and discards many objects in a short time. For example, an endpoint builds hundreds of DTOs, Strings, maps, and intermediate buffers per request. Under high request rates, total allocation rate can be huge even with a stable live set.

```java
Response handle(List<Row> rows) {
    List<String> formatted = new ArrayList<>();
    for (Row row : rows) {
        formatted.add(row.id() + ":" + row.value());
    }
    return new Response(String.join(",", formatted));
}
```

Intermediate Strings and collections may be short-lived, yet if each request processes many rows under high concurrency, total allocation remains substantial.

### 5.2 Signs of Allocation Churn

- High allocation rate while post-GC heap typically returns to a relatively stable baseline.
- Frequent young GCs while old generation/live set does not rise continuously.
- JFR showing repeated allocation sites on hot processing paths.
- CPU profiles showing notable cost in formatting, copying, boxing, serialization, or collection creation.
- GC CPU scaling with request rate without a corresponding rise in retained heap.

Churn is primarily a throughput/CPU and collection-latency issue, not necessarily a leak. The right optimization is usually eliminating unnecessary allocations, cutting copies, and avoiding intermediate objects on hot paths after measuring.

### 5.3 Selectively Reducing Churn

- Use streaming APIs instead of reading whole payloads and creating multiple copies.
- Choose appropriate data structures and avoid unnecessary boxing in hot loops.
- Avoid repeatedly serializing/deserializing identical data when a valid representation can be reused.
- Reduce intermediate String creation on hot paths; use appropriate builder APIs when measurements show a benefit.
- Batch small operations to reduce repeated wrappers, tasks, and buffers.
- Let the JIT perform escape analysis and scalar replacement; avoid adding object pools without evidence.

Do not optimize every tiny allocation. Object allocation is generally well optimized by the JVM; replacing simple code with shared mutable state or complex pools can introduce contention, concurrency bugs, and longer object lifetimes.

## 6. Long-Lived Objects: Promotion, Retained Heap, and Leaks

### 6.1 Long-Lived Objects Are Normal When Intentional

Objects such as configurations, singleton services, connection pools, or caches can live for the entire application lifetime. They are not leaks if their size and lifecycle are controlled. Evaluate the live set against business requirements rather than trying to force every object to die young.

### 6.2 Memory Leaks in Java Are Unintended Reference Retention

Because Java has GC, leaks rarely come from forgetting `free()`; instead, objects remain reachable from a GC root even when the application no longer needs them. Example:

```java
final class SessionRegistry {
    private static final Map<String, Session> SESSIONS = new HashMap<>();

    static void add(Session session) {
        SESSIONS.put(session.id(), session);
    }

    // No removal/expiration when the session ends.
}
```

The static map retains `Session`; each session can hold user profiles, request history, and buffers. If entries are never removed, retained heap grows with the total number of sessions ever created.

### 6.3 Structures That Frequently Extend Lifetimes Accidentally

| Retention source | Risk | Management measure |
|---|---|---|
| Static map/cache | Unbounded data growth. | Cap size/weight, TTL, eviction, and hit/miss/size metrics. |
| Unbounded queue | Pending payloads and tasks keep objects alive. | Bounded queues, backpressure, timeouts, and concurrency limits. |
| Listener/callback registry | Stopped components remain retained. | Unregister when lifecycle ends. |
| `ThreadLocal` | Long-lived thread pools retain old request values. | Call `remove()` in `finally` when using `ThreadLocal` per request. |
| Scheduled task/future | Closures capture contexts and object graphs. | Cancel tasks and remove from schedulers/registries when no longer needed. |
| Cache holding `byte[]`/buffers | Small entry counts retain huge payloads. | Track retained weight rather than just entry counts. |
| Class loader/plugin registry | Old classes, instances, or threads retain old loaders. | Stop plugins, clear references, restore TCCL, and close loaders. |

### 6.4 `ThreadLocal` in Thread Pools

`ThreadLocal` can be useful for keeping per-thread context, but thread pools reuse workers across many requests. If values are not cleared, objects can survive until the thread terminates or keys/values are handled by internal mechanics:

```java
private static final ThreadLocal<RequestContext> CONTEXT = new ThreadLocal<>();

void handle(Request request) {
    try {
        CONTEXT.set(new RequestContext(request));
        process(request);
    } finally {
        CONTEXT.remove();
    }
}
```

Calling `remove()` at task boundaries prevents retaining stale request contexts across requests. Do not rely on weak `ThreadLocal` keys freeing values on time; values can continue to be held in the thread map until entries are expunged.

## 7. Reference Types and Object Lifecycles

Java provides different reference types to express strength of retention:

| Reference type | General behavior | Use case |
|---|---|---|
| Strong reference | Keeps the object normally reachable. | Normal variables, fields, collections, and caches. |
| Soft reference | GC may clear when memory is needed per collector policy. | Some recomputable caches; unsuitable as a precisely bounded cache mechanism. |
| Weak reference | Does not keep the object alive when only weakly reachable; processed during GC. | Metadata attached to objects, canonicalization, and specialized registries. |
| Phantom reference | Signals that an object has become phantom-reachable to coordinate post-reachability cleanup. | Tracking cleanup and `Cleaner`/`ReferenceQueue`. |

Soft/weak/phantom references have their own rules and do not replace explicit lifecycle management. If you need a cache, usually use one with explicit capacity bounds and eviction. If you need to close files/sockets/native resources, close them explicitly with `try-with-resources` or lifecycle APIs; do not wait for GC to decide cleanup timing.

## 8. Escape Analysis and Impact on Allocation

### 8.1 Objects Not Escaping Method Scope

The JIT can analyze whether an object reference escapes a method or thread. If the object does not escape and optimization conditions hold, the compiler can eliminate the allocation or replace the object with scalar values (scalar replacement).

```java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

int distanceSquared(int x, int y) {
    Point point = new Point(x, y);
    return point.x * point.x + point.y * point.y;
}
```

If the JIT proves `Point` does not escape and fields can be replaced by scalars, the physical object may not need to be allocated as written in source code. Specific optimizations depend on compiler, profile, and JVM version.

### 8.2 Does Not Mean All Local Objects Live on the Stack

Escape analysis is not a promise that non-escaping objects are "moved onto the stack." The JVM can eliminate the allocation or scalar-replace the object. When an object cannot be optimized, it continues to be managed via normal heap mechanisms.

### 8.3 Reusing Objects Can Lengthen Lifetimes

Object pools can cut allocations in special cases, yet they also keep objects alive longer, raise live set, and may require synchronization. An unbounded pool can even turn objects that would have died young into long-lived objects. Pool only when initialization/resource cost is genuinely high, benchmarks prove a benefit, and lifecycle bounds are clear.

## 9. GC Pressure Depends on More Than Allocated Bytes

GC pressure is shaped by multiple factors:

1. **Allocation rate:** how fast new objects are created.
2. **Live set:** how many objects remain reachable after collection.
3. **Object graph:** number of objects and references to scan, not just total bytes.
4. **Survivor/promotion:** how many objects survive young collections and move to old.
5. **Object size distribution:** small objects, large arrays, and humongous allocations behave differently.
6. **Reference processing:** weak/soft/phantom references, legacy finalization, and related structures can add work.
7. **Collector and heap layout:** G1, Parallel, Serial, ZGC, and Shenandoah have different strategies and costs.
8. **Latency target:** the collector must balance throughput, pause time, and CPU overhead per application goals.

A workload creating many small objects that die immediately can trigger frequent young GCs while keeping a stable live set. A workload creating fewer objects that hold a large, complex graph can incur heavy scanning costs, raise old occupancy, and lengthen collection times. Looking only at allocated bytes or only at heap used is therefore insufficient.

## 10. Collectors and Handling Short-Lived vs. Long-Lived Objects

### 10.1 Generational Collectors

Serial GC, Parallel GC, and G1 in generational configurations distinguish young and old objects to optimize under the generational hypothesis. G1 uses regions instead of a fixed contiguous Eden, yet still assigns regions Eden, Survivor, and Old roles.

With G1, young evacuation copies live objects into other regions. Mixed collections can reclaim young regions and a subset of old regions after concurrent marking. Large objects can become humongous and follow a separate path.

### 10.2 Concurrent/Low-Pause Collectors

ZGC and Shenandoah focus on reducing pauses by performing much of their work concurrently with the application. Modern JDK versions may offer generational modes for some collectors, though support details and defaults depend on the JDK. Concurrent collectors still must handle allocation rate, live set, and object graphs; low pause targets do not make allocations free or prevent memory pressure.

### 10.3 Do Not Pick a Collector Solely Based on Object Lifetime

Choosing a collector should be based on:

- Target throughput and tail latency.
- Heap size and live set.
- Allocation rate and promotion rate.
- Core count/CPU quota and container limits.
- Observed pause times and GC CPU utilization.
- JDK version, available collectors, and workload characteristics.

Before switching collectors, determine whether pressure comes from churn, retained heap, promotion, humongous allocations, or native memory. Changing collectors does not fix unbounded caches or objects retained by listeners.

## 11. Reading GC Logs to Spot Churn vs. Long-Lived Objects

### 11.1 Enabling Unified Logging on Modern JDKs

On JDK 9 and later, GC logging can be enabled with:

```bash
java \
  -Xlog:gc*,gc+age=trace:file=gc.log:time,uptime,level,tags \
  -jar app.jar
```

On Windows PowerShell/CMD, put the command on a single line or use shell-appropriate line continuation. Check supported tags with `java -Xlog:help` on the exact runtime.

### 11.2 Signals to Watch

| Log information | Question to answer |
|---|---|
| Young GC frequency and duration | Is the allocation rate too high or bursty? |
| Heap used before/after collection | Are many objects dying young, or is the live set large? |
| Eden/Survivor regions | Are surviving objects putting pressure on Survivor? |
| Age table / tenuring threshold | How many young collections do objects survive before promotion? |
| Old regions/old occupancy | Is the old generation climbing steadily after collections? |
| Humongous regions (G1) | Are many large arrays/buffers allocated or retained long-term? |
| Mixed/Full GC | What pressure is the collector under, and is old data being reclaimed? |
| GC CPU and pause distribution | How does collection cost impact throughput/latency? |

### 11.3 Reading Trends

- If allocation rate is high and young GCs are frequent yet post-GC heap stays stable, it may be allocation churn.
- If old occupancy climbs steadily after comparable collections, investigate promotion or retained objects.
- If Survivor fills up and promotion rate rises, inspect which objects survive across requests/tasks or sit in queues/caches.
- If humongous regions grow, inspect sizes and lifecycles of `byte[]`, `char[]`, or large buffers.
- If repeated Full GCs leave the live set high, check heap dumps and GC roots to see what is genuinely still reachable.

Do not conclude a leak from a single GC or a single heap-used data point. Compare multiple cycles under equivalent workloads, uptime, and configuration.

## 12. Using JFR to Locate Allocation Hot Spots

### 12.1 Capturing a Profile

Java Flight Recorder (JFR) can record allocation events, CPU samples, GC events, thread parks, and monitor contention. Example of starting a short recording on a running JVM:

```bash
jcmd <pid> JFR.start name=allocation settings=profile duration=60s filename=allocation.jfr
```

Event names and sampling behavior depend on the JDK/settings. Allocation profiling may sample rather than record every allocation; use results to spot hot spots and confirm with benchmarks or appropriate instrumentation.

### 12.2 Questions JFR Can Help Answer

- Which methods allocate the most objects in a real workload?
- Which object types are allocated frequently?
- Are allocations concentrated in request paths, serializers, parsers, or frameworks?
- Do GC events and allocation bursts coincide with latency spikes?
- Which threads allocate heavily or experience contention during processing?

JFR shows where allocations arise and related events over time. It does not by itself prove objects are leaked; to find retained objects, inspect heap dumps and reference chains.

## 13. Using Histograms and Heap Dumps to Find Long-Lived Objects

### 13.1 Class Histogram

A histogram can be captured on HotSpot:

```bash
jcmd <pid> GC.class_histogram
```

A histogram reports instance counts and total bytes per class. It is useful for spotting object types taking up memory, though it does not fully show which objects keep them alive. Depending on command and options, the operation can impact the application; consult JDK documentation before running in production.

### 13.2 Heap Dump

```bash
jcmd <pid> GC.heap_dump /path/to/heap.hprof
```

Heap dumps can be analyzed with Eclipse MAT or equivalent tools. Useful views:

- Dominator tree: which objects/branches hold high retained heap.
- Paths to GC roots: why objects remain reachable.
- Histogram: which classes have many instances or large total shallow heap.
- Leak suspects: object groups growing abnormally or held by collections/static fields.

### 13.3 Shallow Heap and Retained Heap

Shallow heap is the size of an object itself; retained heap is the memory that could be freed if that object became unreachable and objects kept alive only by it also had no other reachability paths. A small `HashMap` can have a huge retained heap if it dominates millions of entries.

When investigating, do not sort only by shallow heap. Look at dominators, GC root paths, and check whether those references are still required by the business lifecycle.

## 14. Workflow for Analyzing GC Pressure

1. Record symptoms: long pauses, high GC CPU, throughput drop, growing heap, or repeated Full GCs.
2. Collect GC logs over a representative workload window.
3. Estimate allocation rate, young GC frequency, promotion rate, and post-GC live set.
4. If churn dominates, use JFR to locate allocation hot spots and eliminate unnecessary objects/copies.
5. If live set/old occupancy climbs, capture histograms and heap dumps to find dominators and paths to GC roots.
6. Check caches, queues, sessions, `ThreadLocal`, listeners, static registries, and large buffers.
7. Verify changes under the same workload: allocation rate, retained heap, promotion, GC CPU, pauses, and tail latency.
8. Only after understanding the root cause should you consider adjusting heap size, collector, or GC tuning flags.

## 15. Common Scenarios

| Symptom | Possible cause | Evidence to look for |
|---|---|---|
| Young GCs happen continuously, post-GC heap stays stable | High allocation churn. | JFR allocation profile, allocation rate, CPU profile. |
| Old generation grows every cycle | Long-lived objects, high promotion, or growing retention. | GC age/promotion logs, heap dump, dominator tree. |
| Heap remains nearly full after Full GC | Large live set or objects kept reachable. | Heap dump and paths to GC roots. |
| Heap grows with processed request count | Cache/session/registry lacking eviction or cleanup. | Histograms over time, retained heap, static roots. |
| Metaspace grows after each plugin reload | Old class loaders remain reachable. | Class unload logs, loader stats, threads/TCCL, and heap dump. |
| Pauses rise when processing large files | Large arrays/buffers, humongous allocations, or large live objects. | GC logs, humongous regions, JFR allocation sizes. |
| Object pool degrades throughput | Lock contention, reset cost, or objects held too long. | JFR contention, allocation profile, retained heap, and benchmarks. |

## 16. Design Practices to Reduce GC Pressure

### 16.1 Controlling Long-Lived Data

- Set size or weight limits on caches; define TTL and eviction policies.
- Use bounded queues to create backpressure instead of accumulating tasks/payloads indefinitely.
- Remove session, listener, and registry entries when lifecycles end.
- Clean up `ThreadLocal` at task boundaries when threads are reused.
- Do not retain requests/responses or large buffers inside logs, callbacks, and async closures longer than needed.

### 16.2 Reducing Unnecessary Allocations

- Avoid making multiple payload copies; use streaming or safe slices/views where appropriate.
- Choose types that avoid unnecessary boxing on hot paths.
- Batch small work items when it cuts wrappers/tasks/buffers without hurting latency.
- Optimize formatters/parsers/serializers based on allocation profiles.
- Let the JIT optimize non-escaping objects; do not rewrite code merely to "put objects on the stack."

### 16.3 Bounded Reuse

Reusing buffers or objects can pay off when allocation/initialization cost is high and sizes are controllable. However:

- Cap pool counts and total capacity.
- Fully reset state before reuse.
- Avoid sharing mutable objects across threads without a safe protocol.
- Do not hold onto giant buffers just because one rare request needed them.
- Benchmark against standard allocation before deploying.

## 17. Key Takeaways

- Short-lived objects typically die in the young generation; long-lived objects may be promoted, while actual reclamation timing is decided by the collector.
- Allocation rate is the rate of creating objects; live set is data remaining reachable; retained heap shows how much memory an object/branch holds.
- Used, committed, and maximum heap are different figures. Used dropping after GC does not mean committed must immediately drop.
- The generational hypothesis rests on the observation that many objects die young; Eden, Survivor, and Old form a common model, though specifics depend on collector/JDK.
- TLABs speed up per-thread allocation in HotSpot; high allocation rates can still drive up young GCs and GC CPU.
- High promotion rates can stem from queues, caches, long-running tasks, or objects surviving multiple young collections.
- Object churn can stress CPU/GC even with a stable live set; memory leaks are usually objects remaining reachable unintentionally.
- Static maps, caches, queues, `ThreadLocal`, listeners, and callbacks are common retention sources.
- Object pools are not automatically beneficial: they can increase live set, contention, and object lifetimes.
- Escape analysis can eliminate allocations or scalar-replace objects; do not interpret it as allocating all local objects on the stack.
- Use GC logs and JFR to understand allocation/collection; use histograms, heap dumps, dominator trees, and GC root paths to find long-lived objects.
- Tune heap/collectors only after understanding allocation rate, live set, promotion, and retention causes.

When seeing GC pressure, separate two questions: **how fast is the application creating objects?** and **once no longer needed, which objects are still being retained?** The first leads to allocation profiles and object churn; the second leads to live set, retained heap, and GC roots. Separating the two enables choosing the right fix: cutting allocations on hot paths or fixing reference lifecycles holding objects unintentionally.
