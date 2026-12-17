# Reading Dominator Trees, GC Roots, and Reference Retention Chains

When a Java application's heap grows steadily, a heap dump helps answer a critical question: **which objects are retaining memory and why has GC not reclaimed them?** A histogram shows which classes have many instances or consume significant shallow size; a dominator tree reveals which objects retain a large subgraph; paths to GC roots explain the reference chains keeping those objects reachable.

These three perspectives complement one another. A class with many instances is not necessarily the root cause; an object with a tiny shallow size can retain hundreds of MiB of data; a path to a GC root shows an object is alive, yet does not by itself prove unintended retention. Combine dominators, retained size, root paths, business lifecycle, and heap dump comparisons over time to confirm a leak.

## 1. Starting from the Object Graph and GC Roots

GC does not understand which objects are "still needed" by business logic. It determines which objects remain reachable from starting points called *GC roots*. As long as a valid reference path exists from a GC root to an object, the collector must treat that object as alive under the applicable reachability rules.

Common GC root groups in a heap dump:

- **Java threads:** references from stack frames, local variables, or active thread state.
- **Static fields:** objects held by loaded classes and related static structures.
- **JNI global references:** strong references registered and retained by native code.
- **System/JVM roots:** objects held by the JVM or runtime for internal operation.
- **Threads and associated class loaders:** live threads, context class loaders, or class metadata that can extend object and class loader lifetimes.

Analysis tools may show additional root types or JVM-internal names. Read the specific root type rather than guessing solely from class names.

```mermaid
flowchart TD
    A[GC root: static field] --> B[CacheManager]
    B --> C[Map]
    C --> D[CacheEntry]
    D --> E[Payload byte array]
    F[GC root: worker thread] --> G[Runnable]
    G --> H[Batch]
    H --> I[List of records]
    I --> J[Record objects]
```

In the diagram, payloads and records remain reachable because a reference path exists from a root. If a cache entry has expired yet the map still holds it, GC cannot remove the entry on its own. If a worker has finished yet a queue or thread-local still retains the batch, the object graph can outlive its intended scope.

### 1.1. Reachable Does Not Mean Still Needed

Objects can remain reachable because:

- A cache lacks eviction or fails to remove expired entries.
- A queue retains pending tasks/messages too long.
- Listeners/callbacks were never unregistered.
- A ThreadLocal retains a value after the worker finishes handling a request.
- A static collection holds objects from completed requests.
- A JNI global reference or native callback retains a Java object.
- An old class loader is still referenced by threads or other objects.

GC is working properly if objects remain reachable. The fact that an object should have been freed is an ownership and lifecycle issue in the application.

## 2. Shallow Size and Retained Size

Two numbers frequently appear in heap analyzers: *shallow size* and *retained size*.

| Concept | Meaning | Used to Answer |
|---|---|---|
| Shallow size | Size of the object itself, excluding objects it references | How much heap does this object directly occupy? |
| Retained size | Total shallow size of the object plus objects reachable only through it under the dominator relation | If this object were removed from the graph, how much heap could be freed? |

For example, a `HashMap` may have a shallow size of just a few dozen bytes or a few KiB, while holding thousands of entries where each entry points to a DTO and a payload byte array. A small shallow size does not reflect how much heap the map keeps alive. Its retained size can be vastly larger.

Retained size is measured over the object graph in a heap dump. It does not represent total native memory, direct buffers, thread stacks, or process RSS. When investigating container memory, combine heap retained size with off-heap and RSS metrics.

### 2.1. Illustrative Example

Suppose a heap dump has the structure:

```text
CacheManager
  └── entries: HashMap
        ├── Entry A
        │     └── Report
        │           └── rows: Object[...]
        └── Entry B
              └── Report
                    └── content: byte[...]
```

`CacheManager` may have a small shallow size. Yet if it is the sole path retaining the map, entries, and payloads, its retained size can dominate the heap. Removing `CacheManager` from the graph would make every object it dominates unreachable, unless another path exists from a root.

### 2.2. Do Not Arbitrarily Sum Retained Sizes

A parent node's retained size already includes objects in its child nodes' retained sets. Therefore, do not add the retained sizes of `CacheManager`, `HashMap`, and `Report` as if they were three independent memory regions; adding them double-counts memory.

When ranking leak candidates, use each node's retained size to find large retention regions, then follow the dominator tree to the node with clear ownership. Avoid summing nested nodes.

## 3. Dominators and the Dominator Tree

### 3.1. When Does One Object Dominate Another?

In the reference graph starting from GC roots, object A *dominates* object B if every path from any GC root to B must pass through A.

In other words, removing A from the object graph leaves B with no path from any GC root to stay reachable. A may hold B directly or indirectly across multiple layers of collections/objects.

Example:

```mermaid
flowchart TD
    R[GC root] --> A[CacheManager]
    A --> B[Map]
    B --> C[Entry]
    C --> D[Payload]
    X[Other root] --> D
```

In this diagram, `CacheManager` does not dominate `Payload` because a path from `Other root` to `Payload` still exists. If the `Other root` path is removed, `CacheManager` dominates the nodes below it because every path from any root to them goes through it.

This explains why retained size is not simply the sum of objects a node directly references. All paths from roots must be considered.

### 3.2. Immediate Dominator

A node may be dominated by multiple ancestors. The *immediate dominator* (idom) is the closest dominator of that node on the path from the root. A dominator tree displays each object/node beneath its immediate dominator.

In a dominator tree:

- The root of the tree represents the GC roots or a synthetic super-root created by the tool.
- Every node (except the root) has one immediate dominator.
- Descendants in the tree are objects dominated by that node.
- A node's retained set is represented by the node itself together with its descendants in the dominator tree.

The dominator tree is not a literal copy of the object graph. An object graph can have multiple incoming references and multiple paths; the dominator tree reduces dominance relationships for retained-size analysis.

### 3.3. Reading a Node in the Dominator Tree

When opening the dominator tree in a tool like Eclipse Memory Analyzer (MAT), you can typically inspect:

- Class or object name.
- Shallow heap.
- Retained heap.
- Related object/instance count.
- Parent or immediate dominator.
- Children/descendants retained by the node.

Sort by retained heap descending to find nodes keeping large amounts of memory. Then expand nodes level by level to find objects with a clear business role: caches, maps, queues, session registries, listeners, thread-locals, or class loaders.

A node with large retained heap is not automatically a leak. It might be a cache designed to hold shared data. The question to answer is whether that capacity matches defined bounds and the business lifecycle.

## 4. Reading Paths to GC Roots

### 4.1. What Is Path to GC Roots?

When you select a suspect object and request *Path to GC Roots*, the heap analyzer walks backward along references from that object toward one or more roots. The path shows through which objects the target is being retained.

Example:

```text
GC Root: Java Local
  -> Thread "http-worker-7"
    -> ThreadLocalMap
      -> Entry.value
        -> RequestContext
          -> ParsedDocument
            -> byte[] content
```

This path suggests `byte[] content` remains alive because a `RequestContext` is held in a worker's `ThreadLocalMap`. If the request has completed and the thread pool reuses the worker, check whether the code calls `ThreadLocal.remove()` in `finally`.

### 4.2. An Object Can Have Multiple Paths to Roots

An object can be kept alive by multiple roots or branches. Inspecting only a single shortest path is not enough to conclude that clearing one field will free the object. If another path remains, the object stays reachable.

When the tool provides options, inspect multiple paths or use the dominator tree to locate the node controlling all reference paths. For leaks caused by a static cache, paths usually run through a static field; for worker-related leaks, paths often go through threads/queues/ThreadLocals.

### 4.3. Strong, Soft, and Weak References in Paths

Not all reference types retain objects the same way:

- Strong references keep objects normally reachable.
- Soft references can keep objects softly reachable until the JVM clears them according to memory policy.
- Weak references do not keep an object alive when no strong/soft path remains.
- Phantom references are used for post-finalization tracking after an object has passed earlier reachability states.

When investigating why objects live unexpectedly long, inspect strong paths first. If an object is only softly reachable, examine `SoftReference` cache usage and clearing behavior. For weak references, check whether reference objects/metadata remain in a collection, and do not confuse a live `Reference` wrapper object with a live referent.

Some tools offer an option to exclude weak/soft/phantom references when querying Path to GC Roots. Choose the option matching your investigative question and document it, since it changes which reference paths are displayed.

## 5. Analysis Workflow Using Eclipse MAT

Eclipse Memory Analyzer (MAT) is a common tool for inspecting HPROF heap dumps. Exact menu labels or presentation may vary by version, but the core workflow is as follows.

### Step 1: Open the Heap Dump and Review the Overview

The Overview gives dump size, object count, class count, and summary reports. Confirm the dump belongs to the intended process, timestamp, and workload under investigation.

### Step 2: Inspect the Histogram

The Histogram groups objects by class and displays instance counts and shallow heap. Use it to spot:

- Classes with abnormal instance counts.
- Arrays or collections occupying large shallow heap.
- New classes growing sharply after a deployment.
- Business classes whose instance count is disproportionate to active requests/sessions.

The Histogram is a starting point to pick classes/objects to examine next. It does not reveal who is retaining the objects.

### Step 3: Open the Dominator Tree

Sort by retained heap descending. Look for large nodes such as `HashMap`, `ConcurrentHashMap`, queues, cache managers, session registries, threads, or class loaders. Expand nodes to trace down to business-meaningful objects.

Do not focus solely on the single top node by retained heap. The JVM can hold large but valid runtime structures; check object names, owners, and expected lifetimes.

### Step 4: Select a Suspect Object and View Path to GC Roots

From a large node or abnormal instance, open paths to GC roots. Read from the selected object back toward the root to identify the retention chain. Inspect key fields and the reference type on each edge.

If multiple paths exist, examine all relevant paths or use the dominator tree to locate the controlling point. Choose the mode excluding weak/soft references when looking for strong retention paths; examine soft references separately if you suspect a cache holds objects under memory pressure.

### Step 5: Use Incoming/Outgoing References

- **Incoming references:** which objects point to the selected object?
- **Outgoing references:** which objects does the selected object point to?

Incoming references help trace back to the owner; outgoing references help understand the retained object graph and locate fields holding large payloads. Combine both directions rather than looking at only one branch.

### Step 6: Verify Against Code and Lifecycle

Once you find the path, return to source code to answer:

- What creates the object or registers the listener?
- What is responsible for removing the entry or unregistering?
- Which event ends the lifecycle?
- Does cleanup run on exceptions, timeouts, and cancellation?
- Is the object held by a thread pool, queue, or static field longer than intended?

A heap dump only shows state at one moment. Correlate it with code and runtime events to confirm the root cause.

## 6. Intentional Heap Dump Capture

On HotSpot, `jcmd` can create a heap dump:

```bash
jcmd <pid> GC.heap_dump /secure/path/application.hprof
```

Command names, options, and behavior can differ across JDKs/vendors. Run `jcmd <pid> help GC.heap_dump` against the live runtime before using it.

Capture precautions:

- Heap dumps can be huge; ensure adequate disk space and write time.
- Requesting a dump can trigger a safepoint, pause, or significant application impact; measure and choose an appropriate window.
- By default, some dump modes focus on live objects and may require a GC before writing; options to dump all objects change the result. Check your JVM version's behavior.
- Heap dumps can contain sensitive data such as tokens, personal info, request bodies, or credentials. Store and share them according to system data protection policies.
- Record the build, JDK, collector, heap size, timestamp, throughput, and load at dump time.

Do not take heap dumps repeatedly in production without assessing impact. Usually you capture one dump when symptoms appear and a second dump later under a comparable workload to compare trends.

## 7. Common Reference Chain Patterns

### 7.1. Static Map Holding No-Longer-Needed Objects

Code:

```java
final class ReportRegistry {
    private static final Map<String, Report> REPORTS = new HashMap<>();

    static void register(String id, Report report) {
        REPORTS.put(id, report);
    }
}
```

If reports are not removed upon expiration, the path may look like:

```text
GC Root: System Class
  -> ReportRegistry.REPORTS
    -> HashMap table
      -> HashMap.Node.value
        -> Report
          -> rows / payload
```

In the dominator tree, `REPORTS` or the map can have a large retained heap. The fix is to define the report lifecycle, remove entries upon completion, enforce maximum size/TTL, and configure appropriate eviction. Increasing heap alone merely delays memory exhaustion.

### 7.2. ThreadLocal Retaining a Request Context

Thread pools keep worker threads alive long-term. If a request context is placed into a `ThreadLocal` without being removed, the worker can retain the context after the request ends.

```java
private static final ThreadLocal<RequestContext> CURRENT = new ThreadLocal<>();

void handle(Request request) {
    CURRENT.set(buildContext(request));
    try {
        process(request);
    } finally {
        CURRENT.remove();
    }
}
```

The retention chain may look like:

```text
GC Root: Java Thread
  -> ThreadLocalMap
    -> Entry.value
      -> RequestContext
        -> Request / ParsedBody / byte[]
```

Entry keys in `ThreadLocalMap` are held via weak references, but values remain strong references. When a key is cleared, the value is not necessarily removed immediately; stale entry cleanup depends on subsequent `ThreadLocalMap` operations. Calling `remove()` in `finally` after processing is the explicit way to manage lifecycle.

### 7.3. Queues Retaining Tasks and Payloads

Queues hold tasks awaiting execution. A task can retain requests, batches, or large payloads:

```text
GC Root: Worker/Executor
  -> WorkQueue
    -> Runnable / FutureTask
      -> BatchJob
        -> List<Record>
          -> byte[] payload
```

If producers outpace consumers, queue depth grows and retained heap climbs. Bound the queue, apply backpressure, and enforce clear timeouts or rejection policies. For canceled tasks, remove them from the queue where supported by the API and release references to payloads.

### 7.4. Unregistered Listeners or Callbacks

A long-lived publisher retains a listener; the listener in turn retains a service or request context:

```text
GC Root: Application Singleton
  -> EventPublisher
    -> listeners
      -> Listener
        -> RequestContext / ServiceGraph
```

If the component has stopped yet the listener was not unregistered, the whole graph can stay alive. Use a closeable registration handle or unregister during lifecycle shutdown. Weak listeners only fit if having a listener vanish automatically is acceptable semantics; they do not replace explicit cleanup for mandatory listeners.

### 7.5. Unreleased ClassLoaders

In plugin architectures or web containers, an old class loader can stay alive after redeploy because a thread, static field, `ThreadLocal`, JNI global reference, or callback holds a reference. Classes and static data defined by that class loader can also continue occupying heap.

Paths commonly needing inspection:

- Thread context class loader.
- Thread pools not shut down when the application/plugin unloads.
- Static registries in shared libraries.
- `ThreadLocal`s on shared worker threads.
- Listeners/callbacks registered with long-lived singletons.
- Unreleased JNI global references.

In MAT, inspect the dominator tree by class loader and check paths to GC roots for old class loaders. Compare class loader counts across multiple redeploys to confirm whether they accumulate.

## 8. Comparing Multiple Heap Dumps to Confirm a Leak

A single heap dump shows state at one moment, which is not enough to prove objects are accumulating over time. Leaks are usually confirmed via trends under comparable workloads.

Comparison procedure:

1. Run a representative workload and record a baseline after warm-up.
2. Capture heap dump A alongside throughput, concurrency, and queue/cache metrics.
3. Continue running the same workload type for a sufficiently long period.
4. Capture heap dump B under nearly equivalent conditions.
5. Compare instance counts, shallow/retained heap by class, dominators, and root paths.
6. Check which objects grow with completed requests rather than active requests.

Example comparison table:

| Object Group | Dump A | Dump B | Interpretation to Check |
|---|---:|---:|---|
| Active request context | 120 | 130 | Likely matches current concurrency |
| Expired report | 2,000 | 18,000 | Possibly missing eviction/cleanup |
| Queue task | 500 | 8,000 | Possibly slow consumer or unbounded queue |
| Old class loader | 1 | 4 | Check redeploy and retaining threads/listeners |

The numbers above are illustrative only. Normalize by load and verify that entries are genuinely expired. If Dump B was captured at much higher throughput or concurrency, higher object counts may reflect valid load.

### 8.1. Does Growing Object Count Always Mean a Leak?

No. Growing object counts can result from:

- Increased throughput or concurrency.
- Caches warming up before reaching steady state.
- Valid growth in dataset size or tenant count.
- Queues absorbing a temporary backlog.
- Heap dumps taken at different phases of a GC cycle.

A leak is suspect when objects whose lifecycle has ended continue accumulating across cycles, retained heap rises continuously, and root paths trace back to an owner that fails to clean up data.

## 9. From Reference Chain to Root Cause

Once you locate the path retaining an object, move from heap observation to lifecycle analysis:

### Step 1: Identify Large or Abnormally Growing Objects

Use the Histogram to find unusual class counts/bytes and the Dominator Tree to find objects holding large retained heap. Record the class, instance, shallow size, retained size, and class loader.

### Step 2: Select a Representative Instance

Pick an object with large retained size or belonging to a strongly growing group. Avoid analyzing an unrepresentative outlier alone. Inspect outgoing references to understand the payload and incoming references to locate the owner.

### Step 3: Trace to GC Roots

Open one or more paths to GC roots. Identify the root type, intermediate collections/containers, and fields holding the object. Inspect weak/soft edges separately if relevant.

### Step 4: Locate the Owner in Source Code

Map the structure to the cache service; queues to producers/consumers; `ThreadLocal`s to workers/request filters; listeners to publishers/subscribers; and class loaders to plugin/deployment lifecycles. Identify where entries are registered and where they must be removed/unregistered/cleared.

### Step 5: Match Against Business Lifecycle

Ask when the object is supposed to end: when the request finishes, session expires, job completes, listener closes, plugin unloads, or batch finishes? Check whether cleanup code actually executes on every success, failure, and cancellation path.

### Step 6: Fix Ownership or Bounds

Add explicit cleanup, TTL/eviction, queue bounds, `ThreadLocal.remove()`, listener unregistration, or thread/executor shutdown. Avoid clearing references arbitrarily if objects are still needed by in-flight requests.

### Step 7: Verify After the Fix

Re-run an equivalent workload, take a new dump, and compare retained heap, object counts, root paths, GC frequency, RSS, and latency. A good outcome shows expired-lifecycle objects no longer accumulating and memory stabilizing at target load.

## 10. Pitfalls When Reading Dominators and Root Paths

- **Picking the object with the largest shallow size.** Small objects can dominate much larger graphs.
- **Treating retained size as the object's own memory.** Retained size includes objects in its retained set.
- **Summing retained sizes of ancestors and descendants.** This double-counts the same portion of the object graph.
- **Assuming every object with large retained heap is a leak.** Caches or datasets may be valid working sets.
- **Checking only a single path to GC roots.** An object can have multiple retention paths; removing one path may not free it.
- **Treating the root path as the root cause.** The path explains why the object is reachable; match against lifecycle to confirm improper retention.
- **Ignoring weak/soft references.** They have specific semantics and affect how caches or metadata are interpreted.
- **Confusing weak keys with weak values in WeakHashMap.** Keys are weak, yet values remain strong and can hold reverse references to keys.
- **Relying on a single heap dump.** Compare across multiple timestamps under equivalent workloads to establish a trend.
- **Looking only at heap and ignoring native memory.** A heap dump does not explain full RSS/off-heap usage.
- **Ignoring the cost and sensitivity of heap dumps.** Dumps can cause pauses and contain sensitive data.

## 11. Checklist for Reading Dominator Trees and GC Roots

- [ ] Heap dump belongs to the exact process, build, JDK, and timestamp under investigation.
- [ ] Recorded throughput, concurrency, queue/cache sizes, and load at dump time.
- [ ] Inspected the Histogram for abnormal classes/counts.
- [ ] Sorted the Dominator Tree by retained heap.
- [ ] Distinguished shallow size from retained size.
- [ ] Avoided summing retained sizes of parent and child nodes.
- [ ] Selected representative instances and inspected incoming/outgoing references.
- [ ] Traced one or more paths to GC roots and noted root types.
- [ ] Distinguished strong, soft, and weak reference edges.
- [ ] Identified the owner in code and the lifecycle-ending event.
- [ ] Checked caches, queues, ThreadLocals, listeners, static fields, and class loaders.
- [ ] Compared heap dumps over time under comparable workloads.
- [ ] Verified post-fix via retained heap, object counts, GC, RSS, and latency.

A dominator tree reveals which objects control large regions of the object graph; retained size estimates the heap tied to those regions. GC roots and paths to GC roots explain why objects remain reachable. Use the Histogram to orient yourself, the Dominator Tree to find major retention hubs, and trace reference chains back to owners to verify lifecycles in source code. Only conclude a leak when multi-dump trends under equivalent workloads show expired-lifecycle objects still retained; after fixing, confirm via heap, GC, RSS, and latency.
