# Unintended Memory Retention and Reference Lifecycles

In **DATA_ORIENTED_PROGRAMMING**, clear data representation is not enough: you must know **who holds references to data, since when, until when, and why**. A Java program with a garbage collector (GC) can still consume ever-increasing memory if caches, listeners, queues, or long-lived objects continue pointing to data whose business value has expired. Those objects are **not yet garbage from the GC's perspective**: they remain reachable from roots the JVM considers live.

**Unintended memory retention** can occur even when every line of code is well-typed and nothing forgets to call `new`. What matters is the **lifecycle of references**, not merely the lexical scope of declared variables. This lesson belongs to the **Memory Management** chapter; we use Java 17 to illustrate concepts while connecting them to batch pipelines, immutable structures, ECS, primitive arrays, locality, and performance measurement.

## 1. Learning Objectives

After this lesson, you can:

- Explain the differences among **reachable objects**, **unreachable objects**, **managed-runtime memory leaks**, and **unreduced heap/RSS levels**.
- Trace a reference path from a **GC root** to a large buffer and pinpoint which link extends its lifetime unintentionally.
- Analyze common retention sources: unbounded caches, static collections, closures/lambdas, event listeners, `ThreadLocal`, queues, tasks/futures, and shared-memory views.
- Distinguish **closing I/O resources** from **releasing references to heap objects**; understand direct buffers, memory mappings, and native resources.
- Design a Java 17 example that accidentally retains full batches alongside a version retaining only **bounded summaries**.
- Define contracts for **ownership, snapshots, refresh rules, and release timing** for data flowing across multiple processing phases.
- Design lifecycle tests and diagnostic workflows using heap histograms, heap dumps, allocation/JFR profiling, and retained-reference graphs.
- Avoid fake fixes such as repeatedly calling `System.gc()`, wrapping everything in `WeakReference`, or raising heap limits without finding the retention root.

## 2. GC Reclaims Based on Reachability

In standard Java memory management, the GC determines which objects can still be accessed via the **reference graph**. An object is **reachable** if a valid reference path exists to it from any **GC root**. The GC does not know what "business expiration" means; the program itself must drop unnecessary reference paths.

Common root categories (details depend on JVM, GC phase, and program state):

| Root group | Conceptual examples | How can it retain data? |
| --- | --- | --- |
| References on active thread stacks | Local variables, parameters, values JVM needs for execution | Keeps objects alive until the execution path no longer needs the reference |
| Static fields and objects tied to live classes | Registries, singletons, static caches | Can keep entire object trees alive for the application lifetime |
| Threads and thread-bound state | `ThreadLocalMap`, running tasks | Long-lived thread pools retain state across many requests |
| Native/JNI or runtime references | Native handles, callbacks, special metadata | Can extend lifetime across bridge boundaries |
| Internal JVM roots | Objects/metadata needed by the JVM | Depends on the garbage collector and runtime mechanisms |

A retention diagram:

```mermaid
flowchart LR
    A["GC root: static Registry"] --> B["Map batchId → Batch"]
    B --> C["Already-processed Batch"]
    C --> D["List<Event>"]
    D --> E["Event"]
    E --> F["large byte[] payload"]
    G["Handler local variable<br/>out of scope"] -. "does not determine<br/>final lifetime" .-> C
```

When the handler function finishes, its **local variable** may no longer be needed. Yet if a long-lived `Map` still holds `Batch`, the nested data remains reachable. Even after the program persists a summary to the database, the GC cannot guess that the original payload can be discarded.

**Key point:** an object does not necessarily stay alive until the closing brace of a variable's lexical scope; JIT/GC can analyze when a reference is last genuinely needed. Conversely, setting `local = null` solves nothing if another path from a root still reaches the same object.

## 3. Three Easily Confused States

| Phenomenon | What is happening | Is it a leak? |
| --- | --- | --- |
| **Data genuinely in use** | A useful cache holds results needed by future requests | Not automatically a leak; needs a budget and eviction policy |
| **Unintended retention** | Data finished its job yet listeners/caches/queues still hold references | Effectively a business leak even though GC works properly |
| **Unreachable objects** | No strong reference paths remain from GC roots | Eligible for GC reclamation per policy, **with no fixed deadline** |
| **Committed heap/RSS not dropping** | JVM keeps heap memory acquired from OS for future allocations | Not sufficient proof of a leak |
| **Rising native/off-heap memory** | Direct buffers, thread stacks, or native allocations growing | Not necessarily visible in Java heap charts |

In an automatically memory-managed language, a "memory leak" usually means **the program keeps objects reachable that are no longer needed by business logic**, or fails to release native resources per contract. It differs from "losing a pointer to manually allocated memory" in non-GC languages, yet the outcome can look identical: memory climbs until the system experiences pressure or crashes.

### Symptom Check Example

An application processes 10,000 batches, each containing roughly 256 KiB of payload:

```text
10,000 × 256 KiB = 2,560,000 KiB ≈ 2.44 GiB
```

This is **assumed payload only**, excluding objects, reference arrays, metadata, caches, and GC overhead. If a list stores every batch for "debugging," memory can grow roughly with the **number of processed batches**, even though computation on each batch finished. Retaining only a 64-byte summary per batch shrinks the growth dramatically; retaining **a bounded number of summaries** caps growth to the configured budget.

However, application memory can also rise temporarily due to higher real load, warm-up, useful caches, or uncollected GC cycles. **Never declare a leak from a single upward-sloping heap chart over one minute.**

## 4. Reference Lifecycle: Creation, Use, Publication, Release

Data typically passes through phases:

```text
read/decode → validate → process → build result → publish → end batch
                 |            |
            source data   intermediate snapshot/buffer
```

A solid design specifies for **every large data region**:

1. **Who creates it?** Parser, repository, scheduler, an ECS system, or API caller?
2. **Who owns write rights?** One worker, one phase, or synchronized workers?
3. **Who may keep a reference?** Can it go into a cache, listener, future, or closure?
4. **When does the data expire?** After a request, batch commit, simulation frame, TTL, or entity destruction?
5. **Who performs the release?** `close()`, `remove()`, cache eviction, unsubscribe, consumer completion, or ownership transfer?
6. **What proves it?** Metrics on retained batches, listener counts, record age, or version snapshots.

"Releasing" in Java usually means **dropping unnecessary strong references** and closing closeable resources—not manually freeing individual heap objects. Once a batch ends, any place holding a reference must have a valid reason to outlive the batch.

## 5. Classic Example: A Cache Retaining Full Payloads When Only Totals Are Needed

Suppose a system receives batches of events, each containing `score` and a raw `byte[]` payload. After summing, the API only needs:

```text
BatchSummary:
  batchId
  eventCount
  scoreSum
  payloadBytes
```

An error-prone design:

```java
final class BadProcessor {
    // Saves every batch after processing, with no eviction condition.
    private final java.util.List<java.util.List<Event>> history =
        new java.util.ArrayList<>();

    Summary process(String batchId, java.util.List<Event> batch) {
        history.add(batch); // Retains both Event and raw byte[].
        return summarize(batchId, batch);
    }
}
```

After `process` returns, the caller may drop its reference to `batch`, yet `history` still points to it. If `BadProcessor` is a singleton, the long-lived service keeps the entire batch history alive. GC cannot reclaim those reachable `Event`s/buffers.

A leaner goal:

- **Read** each batch; compute a `Summary` containing only what must stay.
- If caching is needed, cache the **summary** with size or lifetime bounds.
- Never let the cache hold back-references to `Event`, `Batch`, `Request`, or shared views into source buffers.
- After emitting the summary, never insert the input batch into a long-lived registry.

## 6. Java 17: Program Demonstrating Retention and a Fix

Put the entire code into `RetentionDemo.java` and run on **JDK 17 or newer**. Both processors compute the same result:

- `RetainingProcessor` intentionally retains every full batch to illustrate the reference path causing memory growth.
- `BoundedProcessor` keeps at most the **3 most recent summaries** by batch key without saving source payloads.

The program runs a few small batches to check logic; it is **not a benchmark or an `OutOfMemoryError` reproducer**.

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class RetentionDemo {
    record Event(String eventId, int score, byte[] payload) {
        Event {
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(payload, "payload");
            payload = payload.clone(); // Copy-in: do not retain caller's buffer.
        }

        @Override
        public byte[] payload() {
            return payload.clone(); // Copy-out: do not expose internal buffer.
        }

        int payloadSize() {
            return payload.length; // Avoid copying just to count bytes.
        }
    }

    record Summary(
        String batchId,
        int eventCount,
        long scoreSum,
        long payloadBytes
    ) {}

    static Summary summarize(String batchId, List<Event> events) {
        Objects.requireNonNull(batchId, "batchId");
        Objects.requireNonNull(events, "events");
        long sum = 0L;
        long bytes = 0L;
        for (Event event : events) {
            Objects.requireNonNull(event, "event");
            sum = Math.addExact(sum, event.score());
            bytes = Math.addExact(bytes, event.payloadSize());
        }
        return new Summary(batchId, events.size(), sum, bytes);
    }

    static final class RetainingProcessor {
        private final List<List<Event>> history = new ArrayList<>();

        Summary process(String id, List<Event> batch) {
            history.add(batch); // No limit or release.
            return summarize(id, batch);
        }

        int retainedBatches() {
            return history.size();
        }
    }

    static final class BoundedProcessor {
        private final int maxSummaries;
        private final LinkedHashMap<String, Summary> recent;

        BoundedProcessor(int maxSummaries) {
            if (maxSummaries <= 0) {
                throw new IllegalArgumentException("maxSummaries");
            }
            this.maxSummaries = maxSummaries;
            this.recent = new LinkedHashMap<>(16, 0.75f, true) {
                @Override
                protected boolean removeEldestEntry(
                    Map.Entry<String, Summary> eldest
                ) {
                    return size() > BoundedProcessor.this.maxSummaries;
                }
            };
        }

        // Synchronize access-order LinkedHashMap if shared by callers.
        synchronized Summary process(String id, List<Event> batch) {
            Summary result = summarize(id, batch);
            recent.put(id, result); // Retain only summary, not batch.
            return result;
        }

        synchronized int retainedSummaries() {
            return recent.size();
        }
    }

    public static void main(String[] args) {
        RetainingProcessor bad = new RetainingProcessor();
        BoundedProcessor good = new BoundedProcessor(3);

        for (int i = 0; i < 6; i++) {
            byte[] raw = new byte[32 * 1024];
            raw[0] = (byte) i;
            Event event = new Event("E-" + i, i + 1, raw);
            List<Event> batch = List.of(event);

            bad.process("B-" + i, batch);
            good.process("B-" + i, batch);
        }

        System.out.println(bad.retainedBatches());   // 6
        System.out.println(good.retainedSummaries()); // 3
        if (bad.retainedBatches() != 6 ||
            good.retainedSummaries() != 3) {
            throw new AssertionError("Retention contract violated");
        }
    }
}
```

### Reading the Example Properly

1. `Event` copies `payload` on input and output: callers cannot mutate data inside `Event` by modifying the source array. `record` itself **does not provide deep immutability** for arrays; the copy-in/copy-out rules here protect the data.
2. `RetainingProcessor.history` holds references to six `List<Event>` instances, which in turn hold six `Event`s and their `byte[]` arrays. As long as the processor remains reachable, those buffers stay reachable too.
3. `BoundedProcessor.recent` holds only `Summary` records, never `Event` or `byte[]`. Entries are evicted via LRU once the cache exceeds its entry cap. `LinkedHashMap` uses **access order**, making it suitable for this example cache, though not a full production cache.
4. `synchronized` protects the `LinkedHashMap` structure across concurrent callers; other cache implementations require matching concurrency contracts. Bounding entry count alone **does not** guarantee bounded total bytes if keys/values can be arbitrarily large; here summaries contain only an ID string and three numbers.
5. In `main`, both processors stay alive, so **the demo does not prove GC actually collected the buffers**: `bad` still retains them. The example proves **differences in reference graphs and retained entry counts**, rather than using RSS as proof.
6. If only summaries are needed and no history is required, an even leaner version simply **returns `Summary` and caches nothing**. Never add a cache just because you can.

## 7. Metrics That Help Spot Unintended Retention

To diagnose an issue in a real environment, do not look at a single snapshot. Measure across multiple load cycles:

| Metric | Question to answer | Limitations |
| --- | --- | --- |
| **Live heap after GC** | Does the long-lived object set grow with completed jobs? | Not every GC collects all generations/immediately; compare equal conditions |
| **Heap used vs. committed** | Is the JVM actually holding more objects or just retaining allocated heap? | Committed heap does not equal live object volume |
| **Allocation rate** | Are many intermediate objects created per second? | High allocation can be normal if objects die young |
| **Retained size/dominator tree** | Which objects indirectly keep large portions of the data graph alive? | Depends on heap snapshot and reachability paths at sample time |
| **Cache entries/pending batches** | Do counts grow with requests even after requests finish? | Must define legitimate business entry counts |
| **Age of entries/callbacks/tasks** | Do objects outlive TTLs, deadlines, or subscription lifecycles? | Timestamps are app logic, not automatic release permission |
| **RSS/native/direct memory** | Are resources outside the Java heap growing? | RSS includes many sources; do not blame direct buffers blindly |

A practical technique is comparing **after identical load patterns**, giving the system a chance to GC naturally, and inspecting **which objects remain reachable and their reference paths**. If `Batch` stays alive because a static map holds it, raising `-Xmx` delays the crash without fixing the design.

**Not every memory increase is a leak:** caches warm up toward target size; heaps expand and get reused; processing large batches raises the live set temporarily. Concluding a leak requires combining **time-series metrics** with **reference-path evidence**.

## 8. Unbounded Caches, Registries, and Derived Data

A cache has a purpose: avoiding expensive recomputation. Yet without an eviction policy:

```java
static final Map<String, Object> CACHE = new java.util.HashMap<>();

static void remember(String requestId, Object value) {
    CACHE.put(requestId, value);
}
```

the entry count can grow with every request. Even after keys lose business relevance, `CACHE` retains **strong references to values** until `remove`, `clear`, or the map itself becomes unreachable.

Decisions to put in the contract:

- **What is cached?** Compact projections or entire requests/responses/object graphs?
- **What is the key?** Stable ID, data version, checksum, or an object accidentally dragging in huge data?
- **What is the budget?** Entry limit, estimated byte limit, TTL, or a combination. Few entries do not guarantee small footprint.
- **When is it invalidated?** Version changes, cancellations, expiration, access-control changes.
- **Who writes?** Concurrency policy to avoid duplicate entries or load races.
- **Does it keep unnecessary references?** Do values contain closures or back-pointers to the entire source?

If a cache stores `TaskResult` and `TaskResult` keeps `SourceSnapshot` solely for debugging, the entire snapshot can stay retained. The data-oriented design stores **only fields needed for intended queries**, tagged with revision and quotas; debugging logs/snapshots belong in storage with a separate lifecycle.

## 9. Views and Slices: Fewer Copies, Risk of Retaining Large Regions

Caches are not the only source of retention. A **view** referencing another data structure can keep **the entire backing region** alive longer than intended.

### 9.1. `List.subList` in Java

```java
List<byte[]> original = new ArrayList<>();
// Suppose original holds many allocated byte arrays.
List<byte[]> smallView = original.subList(0, 1);

// original going out of scope does not mean the backing list is reclaimed.
// smallView remains a view tied to the original list.
```

`ArrayList.subList` stays linked to the original list and its backing storage. Holding a small view long-term **can retain the entire original list's backing array**. One option when a separate snapshot is genuinely needed:

```java
List<byte[]> independent = new ArrayList<>(smallView);
```

Even this is only a **shallow copy of references**. The selected `byte[]` arrays themselves remain shared. To sever aliases to mutable payloads as well, copy the `byte[]` elements you need to retain (and accept the cost).

### 9.2. `ByteBuffer.slice()` and Shared Memory Regions

```java
java.nio.ByteBuffer large =
    java.nio.ByteBuffer.allocateDirect(8 * 1024 * 1024);

large.position(0);
large.limit(256);
java.nio.ByteBuffer view = large.slice();
// view sees only 256 bytes yet shares backing memory with large.
```

`slice()` creates a view with independent position/limit that **shares content** with the source buffer. If the view lives long-term, it can maintain references preventing the large native backing region from being released under the runtime's lifecycle rules. To retain 256 bytes independently, allocate a smaller buffer, copy the needed bytes, and manage close/release according to the API in use.

**Trade-off:** views avoid copying, helping throughput and batching; copying severs retention links at the cost of allocation and memory bandwidth. Choose based on **view vs. backing lifetimes**, not a slogan like "avoid copies at all costs."

## 10. Listeners, Callbacks, and What Closures Capture

A long-lived event bus or registry typically holds a list of callbacks. A callback can be a lambda **capturing** variables from its creation scope:

```text
GC root → EventBus
          → listeners[]
          → lambda callback
          → captured snapshot / service / request context
          → huge data
```

For instance, a request registers a callback and forgets to unsubscribe:

```java
// Conceptual illustration; not a complete API.
bus.subscribe(event -> useSnapshot(snapshot, event));
// If the subscription lives forever, snapshot may live forever too.
```

The callback does not even need to be invoked again to retain references: **its mere presence in the listener list is enough**. Conversely, a lambda captures only what it needs per execution behavior; do not assume every local variable in scope is inevitably retained.

### Closeable Subscription Contract

```java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.function.Consumer;

final class EventBus<E> {
    private final List<Consumer<E>> listeners =
        new CopyOnWriteArrayList<>();

    AutoCloseable subscribe(Consumer<E> listener) {
        listeners.add(listener);
        return () -> listeners.remove(listener);
    }

    void publish(E event) {
        for (Consumer<E> listener : listeners) {
            listener.accept(event);
        }
    }
}
```

API users must **retain the handle** and call `close()` when the subscription scope ends, e.g., via `try-with-resources` or a screen/service lifecycle hook. After removal from the list, a callback might still be executing or referenced elsewhere; calling `close` does not mean all memory is reclaimed immediately.

`CopyOnWriteArrayList` fits when **reads/publishes are frequent and listener changes are rare**. It copies on subscribe/unsubscribe, making it poor by default for an event bus seeing tens of thousands of subscription changes per second. The design must still handle concurrent publish/unsubscribe, callback exceptions, and when a subscription counts as fully cancelled.

## 11. `ThreadLocal`: Thread-Scoped, Not Request-Scoped

`ThreadLocal<T>` gives each thread its own value. Yet in servers using **thread pools**, one thread can outlive thousands of requests; values attached to that thread can also survive long after the request ends.

```java
private static final ThreadLocal<byte[]> SCRATCH = new ThreadLocal<>();

static void handleRequest() {
    try {
        SCRATCH.set(new byte[1024 * 1024]);
        // Handle request with thread-private scratch space.
    } finally {
        SCRATCH.remove(); // End request's data retention.
    }
}
```

This snippet represents a method inside a class with the matching static field. `remove()` belongs in `finally` so it runs even when processing throws. To avoid allocating scratch per request, you can intentionally **reuse per-thread buffers** with an explicit budget; that is a cache design, no longer memory "automatically freed at end of request."

In some `ThreadLocalMap` implementations, entry keys use weak references, yet **values can remain retained** for some time even after keys are no longer held as expected. Never rely on GC of `ThreadLocal` keys in place of `remove()`. Be especially careful with `ThreadLocal` holding user context, credentials, or large payloads when threads are reused.

With **virtual threads** or async models, data scopes and context propagation differ; never assume "one thread per request" holds across all servers. Contracts must still specify when values are attached, propagated, and released.

## 12. Queues, Futures, and Pending Tasks

An `ExecutorService` or async system can hold tasks in a queue. Tasks in turn retain captured references:

```text
Thread pool → queue → Runnable/Callable
                      → InputBatch / Request / byte[] payload
```

If producers enqueue tasks faster than consumers process them, pending task counts climb over time. Memory grows **not because GC fails to collect**, but because tasks remain scheduled and their data must stay alive until execution or cancellation.

Measures to consider:

1. **Bounded queue:** cap pending tasks/batches with blocking, rejection, or producer throttling when full.
2. **Backpressure:** wait for consumers to accept or commit before reading faster than processing capacity.
3. **Minimal capture:** tasks hold only IDs and needed fields, never accidentally capturing full requests or huge snapshots.
4. **Cancellation/deadlines:** define when cancelled tasks are removed from queues, clean up resources, and drop references.
5. **Shutdown:** shut down pools with service lifecycles and handle unexecuted tasks instead of leaving queues alive indefinitely.
6. **Record size limits:** `10` pending tasks can still consume massive RAM if each holds a 1 GiB payload.

`CompletableFuture` can also retain results, exceptions, stages/callbacks, or upstream sources until dependencies complete. A completed future does not inherently retain all inputs forever, yet **keeping a collection of millions of futures** or callbacks capturing large data remains an obvious hazard. Do not merely check "did the task finish"—check which **registries/lists** still hold task handles.

## 13. Weak, Soft, and Phantom References: Tools With Limits

Java provides reference types beyond strong references:

| Type | General behavior | When to consider |
| --- | --- | --- |
| **Strong** | Keeps object reachable via normal reference paths | Data is still owned and needed |
| **`WeakReference<T>`** | Does not prevent GC once only suitable weak reachability remains | Non-owning metadata mappings, reference-observing tools |
| **`SoftReference<T>`** | Reclamation policy depends on memory pressure/runtime | Should not replace explicit cache budgets |
| **`PhantomReference<T>`** | Often paired with `ReferenceQueue` to track post-reachability phase; `get()` never returns the referent | Advanced cleanup hooks, not normal object access |

**Weak references are not a cure-all for leaks:**

- If any **strong reference** exists elsewhere, an object does not vanish merely because a `WeakReference` also points to it.
- If you hold only a weak reference to algorithmically required data, GC can collect it at unpredictable times; code must handle `get() == null`.
- `WeakHashMap` has weak keys, yet values remain strong; if a **value points back to its key**, a strong path keeps the key alive, defeating weak-key eviction.
- Do not rely on `SoftReference` to auto-size caches against RAM instead of explicit `maxEntries/maxBytes/TTL` policies and real measurements.
- Finalization-based cleanup is a dangerous strategy; **never rely on `finalize()`** to guarantee resource release or completion timing. For closeable resources, use deterministic, testable closing APIs.

The GC decides when eligible objects are collected, and `weak.get() == null` is **not guaranteed** within a fixed wall-clock interval. Lifecycle tests should never call `System.gc()` and assert that weak references become null within X milliseconds.

## 14. Java Heap Differs From Native/Off-Heap and Closeable Resources

Not every byte in a Java application resides in the Java heap. Regions can include:

- **Heap:** objects, arrays, and collections managed by the JVM.
- **Direct byte buffers:** native backing storage for I/O or near-native operations.
- **Mapped files:** OS file-mapped memory regions, typically via `MappedByteBuffer` or related APIs.
- **Thread stacks and other JVM regions:** memory for threads, metadata, code cache, GC, and runtime.
- **Native libraries:** separate allocations not necessarily reflected in heap metrics.

For `FileInputStream`, `Files.lines`, JDBC connections, cursors, file channels, and similar resources, use **`try-with-resources`** when the API implements `AutoCloseable`:

```java
try (java.util.stream.Stream<String> lines =
         java.nio.file.Files.lines(
             java.nio.file.Path.of("events.ndjson")
         )) {
    long count = lines.filter(line -> !line.isBlank()).count();
    System.out.println(count);
}
```

A `Stream` from `Files.lines` must be closed to release underlying read resources, whereas a `Stream` over a `List` does not necessarily hold I/O handles. Closing resources **differs** from GC reclaiming heap objects, even though both belong to lifecycle management.

For `ByteBuffer.allocateDirect`, Java 17 provides no standard public `close()` directly on `ByteBuffer`; native backing reclamation follows its own runtime mechanism and should not be assumed to occur immediately when a local variable leaves scope. When tight deterministic control over native lifetimes is needed, pick an API/library with an explicit allocation and close contract suited to the target JDK version. Never propose invoking internal JVM APIs via reflection to force unmap/free as a portable solution.

**RSS rising while heap dumps stay flat** is a reason to investigate native allocations, thread stacks, direct buffers, or memory mappings—not proof that the heap GC is broken.

## 15. Snapshots, Immutability, and Retaining Shared Structures Too Long

An **immutable snapshot** lets multiple consumers read the same data without fear of silent mutation. Yet immutability does not make lifetime free: if a cache or job retains an old snapshot, **all data reachable from that snapshot** may stay alive with it.

For example, a `Float64Array`/Java `double[]` sensor set with 2 million values contains:

```text
2,000,000 × 8 bytes = 16,000,000 bytes (16 MB payload)
```

Keeping 100 independent copies takes roughly **1.6 GB** in payload alone before metadata. With **structural sharing**, multiple versions share unchanged regions, saving allocations; however, as long as even one old version stays referenced, the nodes/chunks it points to **cannot be discarded**, even after newer versions replace them.

Guidelines:

1. Define **how many versions to keep**, TTLs, byte budgets, and audit/undo needs explicitly.
2. If a consumer needs a 5-minute snapshot, do not retain it for 5 days via an unbounded callback or cache.
3. When sharing mutable data, define write rights; retaining a `subList` or view into a huge buffer causes both aliasing and prolonged retention.
4. When returning API results, pick **small records containing only required fields** instead of returning references to the entire source snapshot.
5. If consumers need to query historical data, consider **versioned durable storage** rather than keeping every snapshot in RAM.

Balance **copy cost** against **retention cost**. Avoiding copying a 1 GB buffer at every step does not mean retaining a 1 KB view into that buffer forever.

## 16. ECS and Entity, Component, and Chunk Lifecycles

In an **Entity Component System**, entities typically have IDs/handles, components hold data, and systems process component sets. An ECS implementation may use:

- **Sparse sets:** `sparse[entityIndex] → denseIndex`, paired with dense entity/component arrays.
- **Archetypes/chunks:** grouping entities sharing the same component signature, placing columns into batched regions.
- **Lookup tables:** mapping handles to `(archetype, chunk, row)`.

Distinguish two bug classes:

**Mis-mapping:** an entity is deleted/swap-removed yet a system keeps an old `denseIndex`; it may read or overwrite the wrong entity. This is a **correctness bug**, not merely retention.

**Unintended chunk retention:** a renderer, listener, command buffer, or historical snapshot retains references to old chunks, preventing GC from reclaiming data after rows/chunks are replaced. This is a **reference lifecycle bug**.

A safe ECS pipeline should state:

```text
Phase 1: select chunks and confirm read/write permissions
Phase 2: systems process owned regions
Phase 3: synchronize and apply structural changes
Phase 4: publish new snapshot or compact results
Phase 5: drop unused old handles/views/chunks
```

If multiple workers process chunks in parallel, each pending task may capture a chunk; cap pending tasks and provide cancellation when the world/frame changes versions. Never capture the **entire world snapshot** in every task if it needs only one component slice.

Using SoA can cut object overhead and improve locality; however, **a huge primitive array can still be retained intact** by a single view, closure, or cache. Fewer objects do not automatically eliminate memory leaks.

## 17. Batch Processing: A Bounded Memory Contract

For large datasets, batching gives each batch a manageable lifecycle:

```mermaid
flowchart TD
    A["Backpressured reader source"] --> B["Batch of at most B records"]
    B --> C["Validate and compute"]
    C --> D["Summary / compact result"]
    D --> E["Sink / commit"]
    E --> F["Release references to batch"]
    F --> A
```

For a pipeline to have **genuinely bounded memory**, bound:

| Component | Typical budget | If unbounded |
| --- | --- | --- |
| Read buffers and single record | `maxChunkBytes`, `maxRecordBytes` | One huge line/record can exhaust RAM |
| Decoded batch | `maxBatchRows` and per-record size | Excess objects and payloads retained |
| Concurrent in-flight batches | `maxInFlightBatches` | Producer enqueues tasks faster than consumer drains |
| Aggregation state | `maxKeys`, `maxBytes`, or external aggregation | Keyed grouping map grows without bound |
| Summary cache | `maxEntries`, TTL, or byte budget | Old results kept forever |
| Historical snapshots | Version count and retention duration | Every old version keeps chunks/nodes alive |

**Budget estimation formula** for application memory:

```text
memoryPeak ≈ readerBuffers + maxRecordBytes
           + maxInFlightBatches × batchMemory
           + aggregateState + cacheMemory + runtimeOverhead
```

This is a budgeting formula, not an exact RSS reading. Decoded object overhead can exceed on-disk JSON payload size. Aggregating by key over massive datasets may require partitioning/external sorting rather than holding every key in a `HashMap`.

**Backpressure** stops generating new batches while consumers are busy. Yet if completed consumers still retain references inside an unbounded `completedJobs` list, the pipeline still leaks even when **active** batch counts stay tiny. Monitor **active**, **queued**, and **completed-but-retained** together.

## 18. Diagnostic Workflow on Java/JVM

When a service exhibits rising heap usage or RSS across load cycles, investigate systematically:

1. **Describe reproduction conditions:** request/batch counts, data sizes, JDK version, heap limits, worker counts, read/write paths.
2. **Measure over time:** heap used/committed, RSS, allocation rate, GC pauses, queue sizes, caches, listeners, and completed job counts.
3. **Compare equivalent load phases:** check whether live object count grows with completed work or only with active concurrency.
4. **Capture heap histograms/dumps when appropriate:** identify which `byte[]`, `ArrayList`, `HashMap`, callbacks, or tasks dominate memory.
5. **Trace paths to GC roots:** an object with high retained size is usually held by an entry set, listener, static class, or thread context. Find the **dominator** or actual strong-reference path; do not blame the allocating class just because it appears big.
6. **Check heap and native separately:** if native/RSS climbs while heap stays flat, inspect direct buffers, thread stacks, mmap, and native libraries.
7. **Run a control experiment:** disable debug caches, close subscriptions, bound queues, or return summaries instead of batches; compare metrics on identical workloads.
8. **Write lifecycle contract tests** and re-measure; never treat raising `-Xmx` as a fix.

Common JVM diagnostic tools:

| Tool/metric source | Use | Caution |
| --- | --- | --- |
| **JFR (Java Flight Recorder)** | Track allocations, GC, threads, runtime events | Needs proper phase configuration; overhead depends on settings |
| **JDK Mission Control / heap analyzer** | Inspect JFR recordings, objects, or snapshots depending on tool | Not every event identifies the retaining root |
| **`jcmd`** and heap histogram | Identify retained object classes | Some operations can cause safepoints or affect latency |
| **Heap dump + dominator tree** | Trace reference paths and retained sizes | Files can be huge and contain sensitive data; enforce access controls |
| **Native Memory Tracking** if enabled/available | Estimate tracked JVM native allocation categories | Does not track all third-party native library allocations |
| **Application metrics** | Cache size, queue length, listener count, snapshot age | Emit useful counters, never log full payloads |

**Never enable heavy profilers unconditionally in production.** Heap dumps can pause the process or add heavy load, and may contain user tokens or business data. Follow approved operational procedures.

### Reading Retained-Size Reports

**Shallow size** approximates the size of the object itself; **retained size** is the memory reclaimable if that object and everything reachable solely through it are removed, within the analyzed graph. A `Map` has small shallow size yet massive retained size when it is the sole path keeping thousands of `byte[]` alive.

Do not assume an object "logically owns" its entire retained graph just because it is the technical dominator. Aim to pinpoint **where lifetimes are extended unnecessarily** and update the reference contract.

## 19. Lifecycle Testing Without Hoping GC Runs on Demand

Good tests verify **retention/release behavior per contract**, without trying to force GC timing predictions:

| Scenario | Expected condition |
| --- | --- |
| Processing 1,000 batches | Summary cache stays within `maxEntries`; no unbounded full-batch list |
| Error mid-batch | `finally` closes resources and drops references per defined lifecycle |
| Registering then closing a listener | Subscription count drops; callback receives no events after close per contract |
| Running many requests on a thread pool | `ThreadLocal` is `remove`d or reset per policy |
| Cancelling a queued task before execution | Task is removed from queue if API supports it and source data is not held by a registry |
| A 100-byte view over a 1 GiB buffer | Decide explicitly whether retaining the 1 GiB backing is allowed; copy when separating lifetimes |
| Caller mutates `byte[]` after creating `Event` | `Event` still retains old snapshot data if defensive copy is contracted |
| Version-cached results | Old versions are evicted per TTL/policy, never served in place of current data |
| Deleted ECS entity | Old handles never affect new entities; old chunks are not retained forever by cancelled jobs |
| Too many queued batches | Producer hits backpressure/rejection per designed limits |

Example behavioral test for Section 6:

```java
RetentionDemo.BoundedProcessor processor =
    new RetentionDemo.BoundedProcessor(2);

for (int i = 0; i < 100; i++) {
    RetentionDemo.Event event =
        new RetentionDemo.Event("E-" + i, i, new byte[1024]);
    processor.process("B-" + i, java.util.List.of(event));
    if (processor.retainedSummaries() > 2) {
        throw new AssertionError("Cache exceeded allowed entries");
    }
}
```

This test must be compiled alongside `RetentionDemo` in the same package (nested classes/methods in the example have package-private access). It verifies the **entry count bound**, not a specific drop in live bytes. A rigorous memory regression test can add heap histograms after a standardized workload, but should never assert "call `System.gc()` and within 100 ms every weak reference is null."

### Key Lesson About `System.gc()`

`System.gc()` is only a **hint** under JVM policy, not a promise that GC runs immediately or shrinks RSS. Calling it on every request to "cure a leak" adds pauses and CPU cost without eliminating any remaining strong references.

## 20. Common Mistakes

1. **Assuming GC prevents leaks:** objects reachable from roots are never treated as garbage simply because business logic finished with them.
2. **Assuming leaving lexical scope frees memory immediately:** data may still be retained by caches, callbacks, or tasks.
3. **Looking only at RSS to diagnose object leaks:** committed heap, native memory, and thread stacks have separate lifecycles.
4. **Retaining every input batch for debugging:** one small registry in code can indirectly pin gigabytes of payload.
5. **Caches without bounds/TTL/revision:** entry counts and data age grow unchecked.
6. **Assuming `WeakReference` fixes every retention bug:** other strong references still retain objects; weak objects may vanish unpredictably when needed.
7. **Holding tiny `subList`s of huge lists:** views can pin backing storage far longer than expected.
8. **Holding tiny `ByteBuffer.slice`s of huge direct buffers:** views can extend native backing lifetimes.
9. **Subscribing listeners without unsubscribing:** closures capture large snapshots/services and keep data alive as long as the event bus.
10. **Putting request context into `ThreadLocal` without `remove`:** thread pools preserve state across requests.
11. **Using unbounded queues "to never drop jobs":** faster producers grow queues and payloads forever.
12. **Calling `cancel` and assuming all references disappeared:** tasks may still be running or held by another registry/future.
13. **Equating closing a file with reclaiming all objects:** `close` releases API resources, while heap objects may stay reachable.
14. **Holding immutable snapshots forever:** immutability prevents unintended mutation, not unbounded lifetimes.
15. **Cutting object count via SoA while ignoring array lifecycles:** a view or callback can still pin huge primitive arrays.
16. **Calling `System.gc()` as a leak cure:** removes zero strong references and can worsen latency.
17. **Measuring only allocation rate:** objects born and killed rapidly may cause far less retention than a few giant immortal objects.
18. **Fixing OOMs by raising heap limits without finding GC-root paths:** only buys time before hitting the new ceiling.

## 21. Practice Exercises

An online learning analytics service processes **50,000 active batches per day**. Each batch averages 2,000 events. Events contain `studentId`, `courseId`, `durationMs`, and a `byte[] rawPayload` for debugging; average payload is **512 bytes/event**. The service sums study time per course and writes summaries to storage, yet heap occasionally climbs over several days.

Complete the following:

1. **Calculate size:** compute raw payload only for one batch and one day, assuming every event is exactly 512 bytes. Note explicitly that this is not the full heap footprint.
2. **Draw the retention graph:** a singleton `DebugHistory` holds `Map<batchId, List<Event>>`; a dashboard retains a callback capturing the latest batch; an executor queue holds 200 pending tasks. Identify GC roots and reference paths to `rawPayload`.
3. **Classify:** which items are intentional retained objects, which are unintended retention, and which are off-heap resources needing `close`? Do not treat every RSS rise as proof of a heap leak.
4. **Design a new flow:** `stream → parser → validate → batch → aggregate → sink`. Choose limits for records, batches, in-flight tasks, aggregate keys, and summary cache.
5. **Choose a snapshot contract:** how long should raw debug data stay alive? If keeping a small sample, which payload should be selected and copied so the large source buffer is not retained accidentally?
6. **Write a listener management API:** subscribe, return `AutoCloseable`, and close when the dashboard shuts down; verify the callback is no longer retained by the event bus.
7. **Design tests:** run many batches, checking `maxEntries`, queue size, subscriber count, error/timeout paths, and buffer ownership **without** asserting GC collection timing.
8. **Propose profiling:** heap/live set metrics, allocations, retained graphs, native memory, and behavior after disabling `DebugHistory`. List benchmark conditions that must match.
9. **Connect to ECS/SoA:** if learning data is stored in columns for SIMD/batching, which views and snapshot versions could pin entire old columns?

**Calculation check hint:** one batch has `2,000 × 512 = 1,024,000 bytes` of payload (roughly **1.024 decimal MB**). Over one day, `50,000 × 1,024,000 = 51,200,000,000 bytes`, or **51.2 decimal GB** of payload. This is the throughput flowing through the system, **not the RAM needed simultaneously** when batched and released properly. If `DebugHistory` retains every batch unboundedly, this volume can become live reachable data plus object/collection overhead.

**Key takeaway:** GC reclaims only objects that are no longer reachable under runtime rules; it **does not know** when data has lost its business value. Design reference lifecycles as part of the contract: who owns it, who may retain it, for how long, and when references must be dropped or resources closed. Bounded caches, closeable subscriptions, `ThreadLocal.remove()`, backpressured queues, and explicit batch releases usually solve the problem far better than inflating heap limits or calling GC manually. Even when organizing data for locality, ECS, or SIMD, keep controlling snapshots/views/chunks so speed optimizations never drag along unintended memory retention.
