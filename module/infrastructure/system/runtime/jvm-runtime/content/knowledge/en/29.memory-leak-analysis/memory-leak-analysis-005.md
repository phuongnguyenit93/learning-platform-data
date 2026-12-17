# Retained Size and Identifying the Component Retaining the Object Graph

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish shallow size, retained size, retained set, and total heap in use.
- Model the object graph as nodes and reference edges starting from GC roots.
- Explain the dominator relationship, immediate dominators, and how the dominator tree represents control over object reclamation.
- Use retained size to find the object or application component holding the majority of the Java heap.
- Trace reference paths from suspicious objects back to GC roots and identify the actual owner.
- Distinguish objects generating high allocations from objects being kept alive.
- Analyze heap dumps using Eclipse Memory Analyzer (MAT).
- Recognize common retention patterns such as static caches, `ThreadLocal`, listeners, queues, sessions, and class loaders.
- Verify a leak hypothesis using multiple heap dumps, GC/JFR metrics, and steady workloads.
- Avoid false conclusions caused by shared references, weak references, large object graphs, or off-heap native memory.

## 1. Why Is Retained Size Needed?

When a Java application uses an increasingly large heap, the critical question is not just which object is large on its own. We need to know which object or component is keeping other objects alive, preventing the garbage collector from reclaiming them.

For example, a cache object has a shallow size of only a few dozen bytes, yet it holds a large map containing hundreds of thousands of entries. The cache's shallow size is tiny, whereas its retained size can reach hundreds of MiB. If you sort only by shallow size, the component holding most of the heap can be missed.

Retained size shifts the question from finding the largest object by itself to finding the object or component dominating a large region of the object graph. We want to know which portion of the heap could become reclaimable if that object became unreachable, which reference path connects that object region to a GC root, and which component needs a lifecycle fix.

Retained size is an object-retention analysis tool. A single snapshot with a large retained size is not enough to prove a memory leak; that data may be a valid cache or an active workload. You must look at trends over time and the component's lifecycle policy.

## 2. Object Graphs and GC Roots

### 2.1. What Is an Object Graph?

The heap can be modeled as a directed graph:

- **Node:** an object or array on the heap.
- **Edge:** a reference from a field, array element, or runtime structure pointing to another object.
- **Root:** a starting point the garbage collector examines to determine whether objects remain reachable.

Example:

```text
GC Root
  |
  v
ApplicationContext
  |
  v
UserCache
  |
  v
Map
  |
  +----> User A
  +----> User B
  +----> User C
```

If a path from a GC root to an object still exists via strong references, that object remains reachable and GC cannot reclaim it.

An object can have multiple incoming references. It can also participate in a reference cycle. A cycle by itself does not keep objects alive forever: if there is no path from any GC root to the cycle, the entire cycle can still be reclaimed.

### 2.2. Common GC Roots

Common GC root categories in a heap dump include:

- References from local variables or operand stacks of active threads.
- Static fields of classes held by live class loaders.
- JNI global references and certain native handles.
- Active thread objects and thread-related structures.
- Certain internal VM roots, class metadata roots, or system class roots.
- Special references managed by the runtime.

Root category names and display formats can vary across JDKs, heap dump formats, and analysis tools.

A GC root is not necessarily the component causing the leak. A root is merely the starting point of a reachability path. The application component retaining objects usually lies at intermediate nodes along the path from root to object.

### 2.3. Reachability and Garbage Collection

GC determines whether an object is alive based on reachability and reference-type semantics. Objects no longer reachable under collector rules can be reclaimed.

Distinguish:

- Strong references generally keep objects reachable.
- Soft references have their own semantics and may be processed based on memory pressure.
- Weak references do not keep referents alive in the way strong references do.
- Phantom references support post-unreachable cleanup under corresponding conditions.

When reading a heap dump, check edge types and weak/soft reference analysis options. A path displayed in the graph does not always carry the same meaning as a chain of strong references.

## 3. Shallow Size, Retained Size, and Retained Set

### 3.1. Shallow Size

Shallow size is the direct size of an object, consisting of its header, primitive fields, and the reference field slots stored inside the object. It does not add the sizes of objects pointed to by those fields.

Example:

```java
final class Cache {
    Map<String, User> users;
}
```

The shallow size of a `Cache` instance includes only the `Cache` object itself. It does not include the `HashMap`, table array, `String` keys, `User` objects, or anything they reference further.

Shallow size depends on JVM architecture, object alignment, compressed references, field types, and array lengths. Hence, the same class can have different shallow sizes across different runtimes.

### 3.2. Retained Set

The retained set of an object `A` is the set of objects that `A` dominates in the object graph. Practically speaking, it consists of `A` plus all objects that are only reachable through `A` in the graph being analyzed.

If `A` becomes unreachable, objects in `A`'s retained set will also lose reachability from GC roots, unless the graph changes or an external reference is created.

### 3.3. Retained Size

The retained size of `A` is the sum of shallow sizes of the objects in `A`'s retained set. Therefore, retained size includes the shallow size of `A` itself plus the objects `A` dominates.

Conceptual formula:

\[
\text{RetainedSize}(A)
=
\sum_{x \in \text{RetainedSet}(A)}
\text{ShallowSize}(x)
\]

This is a calculation on the heap dump's object graph. It is not a measurement of total process memory and does not include native memory such as off-heap direct buffers, thread stacks, JNI allocations, or code cache.

### 3.4. Comparison Example

Suppose a heap dump contains:

| Object | Shallow size | Retained size |
|---|---:|---:|
| CacheManager | 48 B | 180 MiB |
| HashMap | 48 B | 180 MiB |
| Entry array | 8 MiB | 160 MiB |
| User object | 96 B | 256 B |
| Large byte array | 32 MiB | 32 MiB |

`CacheManager` has a tiny shallow size yet a huge retained size because it dominates a large region of the object graph. The byte array has shallow size and retained size roughly equal if it holds no other objects.

A parent's retained set includes the retained sets of its child dominators, so retained sizes at parent and child levels overlap. Never sum the retained sizes of nodes in a dominator tree to infer total heap; an object is counted in its own retained set and in the retained sets of all its dominator ancestors.

### 3.5. When Retained Size Is Close to Shallow Size

Retained size is usually close to shallow size when an object does not dominate many other objects. For instance, a `String` object may not hold a large object graph, or a byte array has no outgoing references.

This does not mean such objects are harmless. Many millions of small objects can consume substantial heap even though each object's retained size is low. In that case, inspect the histogram, instance counts, and aggregate shallow size.

## 4. Dominators: Who Controls Reclamation?

### 4.1. Definition of Dominator

In an object graph starting from GC roots, object `A` dominates object `B` if every path from GC roots to `B` must pass through `A`.

In other words, if `A` is removed from the graph and no other reference path from roots to `B` remains, `B` loses reachability through that graph. `A` is a dominator of `B`.

Dominance is a property across the whole graph. Looking at a single direct field reference alone is not enough to conclude that the source object dominates the target object.

### 4.2. Immediate Dominator

The immediate dominator (`idom`) of `B` is the dominator closest to `B` in the dominator tree. Every non-root node has a single immediate dominator in the tree.

Example:

```text
Synthetic GC Root
       |
       v
 ApplicationContext
       |
       v
   CacheManager
       |
       v
     HashMap
       |
       +------> Entry[]
       |          |
       |          +----> User objects
       |
       +------> Cache statistics
```

In this simple example, `CacheManager` dominates the objects below it if all root paths to them pass through `CacheManager`.

A dominator tree represents dominance relationships, not a class ownership diagram or raw field structure. A node in the dominator tree can dominate many objects that are not its direct descendants in the original object graph.

### 4.3. Shared References Alter Retained Size

Suppose `CacheManager` and another component both reference a `User` object:

```text
GC Root
  |
  +----> CacheManager ----+
  |                      |
  |                      v
  |                    User A
  |
  +----> SessionRegistry -+
```

If there are two independent paths from GC roots to `User A`, `CacheManager` does not dominate `User A`. When `CacheManager` is removed, `SessionRegistry` still keeps `User A` reachable.

This is why retained size does not simply equal the sum of sizes of every object reachable from a field. Shared objects may not belong to any single owner's retained set.

### 4.4. Retained Size Is Not "All Child Objects"

An object can reference another object without dominating it because an alternative path exists. Conversely, a retained set can include objects many levels deep, not just objects directly pointed to by fields.

Therefore:

- Shallow size describes an individual object.
- Outgoing references describe direct edges.
- Reachability describes whether a path exists from roots to an object.
- Dominator describes dominance across all root paths.
- Retained size sums shallow sizes of the retained set.

## 5. How to Find the Component Retaining Heap

An object with a large retained size may only be an intermediate structure. To identify the component that needs fixing, trace the dominator tree and reference paths back to a GC root.

### 5.1. Starting from the Dominator Tree

In Eclipse MAT:

1. Open the HPROF heap dump.
2. Wait for MAT to parse indexes and finish loading the snapshot.
3. Open **Dominator Tree**.
4. Sort by Retained Heap descending.
5. Inspect top-level dominators with large retained heap.
6. Expand nodes to walk down into child dominators.
7. Examine class names, object counts, shallow heap, and retained heap.
8. Identify which nodes belong to application packages/components.

The dominator tree quickly reveals large regions held by caches, collections, threads, or class loaders.

### 5.2. Tracing Up from Large Objects to the Owner

If a suspicious class or object is already known:

1. Use the Histogram or search by class.
2. Select a specific instance.
3. View incoming references to see which objects point to it.
4. Use **Path to GC Roots** or **Merge Shortest Paths to GC Roots**.
5. Read the path from the object back to the root.
6. Identify the field, collection, static owner, thread, or registry holding the reference.
7. Verify whether that edge is a strong reference or a special reference.

When multiple paths exist, inspect all meaningful paths. A single shortest path is not necessarily the only path or the sole business owner.

### 5.3. Tracing Down from Roots to Components

You can start from roots or high-level dominators:

- Static field -> singleton -> cache -> collection.
- Thread root -> `Thread` -> `ThreadLocalMap` -> value.
- `ClassLoader` root -> class metadata/static field -> registry.
- Executor/thread pool -> work queue -> task -> request context.
- Listener registry -> listener -> captured object graph.

Walking down from roots helps identify the component owning the lifecycle. Walking up from suspicious objects to roots helps explain why the object cannot be collected. Both directions should be combined.

### 5.4. Reading Field Names Along the Path

A path might look like:

```text
GC Root
  -> ApplicationContext
  -> UserService.cache
  -> ConcurrentHashMap.table
  -> Node.value
  -> UserSession.profile
  -> byte[]
```

Here, the field `UserService.cache` is the clue to the business owner. `ConcurrentHashMap.table` and `Node.value` are merely intermediate collection structures. Find where the cache inserts entries, its eviction policy, and removal conditions.

Do not stop at the collection name. Identify the component owning the collection and the entry lifecycle.

## 6. Workflow with Eclipse Memory Analyzer (MAT)

### 6.1. Creating a Heap Dump

With HotSpot, you can use:

```bash
jcmd <pid> GC.heap_dump /secure-dumps/application.hprof
```

Check syntax with:

```bash
jcmd <pid> help GC.heap_dump
```

Heap dumps can cause pauses, trigger GC depending on options/JDK, and produce large files. Sufficient disk space, proper permissions, and an appropriate timing window are required. Avoid dumping repeatedly in production without evaluating impact.

Some options may alter whether unreachable objects are included or whether the file is compressed. Read the `help` output of the running JDK before using them.

### 6.2. Opening a Heap Dump

In MAT:

1. Select File -> Open Heap Dump.
2. Open the `.hprof` file.
3. Wait for MAT to read the dump and build indexes.
4. Review Overview and summary details.
5. Run the Leak Suspects Report if helpful.
6. Open Histogram and Dominator Tree to verify the evidence yourself.

MAT may require a heap larger than the dump to analyze it. If MAT reports out-of-memory errors, adjust the MAT process's own heap or use a machine with sufficient RAM. Do not confuse MAT's heap with the analyzed application's heap.

### 6.3. Histogram

The Histogram groups instances by class. Typical columns include:

- Class name.
- Objects count.
- Shallow heap.
- Retained heap (if calculated/displayed).

The Histogram answers which classes have many instances or large total shallow size. It does not yet show which component holds those instances.

Example:

| Class | Instance count | Aggregate shallow heap |
|---|---:|---:|
| `byte[]` | 850,000 | 420 MiB |
| `String` | 700,000 | 52 MiB |
| `CacheEntry` | 500,000 | 44 MiB |
| `UserSession` | 40,000 | 18 MiB |

If `byte[]` occupies substantial heap, find out who holds them. Use the dominator tree or pick representative instances and trace paths to roots.

### 6.4. Dominator Tree

The Dominator Tree displays objects/classes/groups by dominator relationship and retained heap. When analyzing:

- Sort by retained heap descending.
- Expand large nodes.
- Inspect retained heap of each branch.
- Group by package/class loader if needed.
- Select specific instances to view references.
- Inspect incoming references and paths to GC roots.

A collection with large retained heap may be the direct owner or merely a container of data. Trace further to the business component.

### 6.5. Leak Suspects Report

The Leak Suspects Report automatically looks for suspicious patterns such as large dominators, classes with high instance counts, or concentrated heap regions. It is an orientation tool, not a conclusion.

Open each suspect and verify:

- Actual retained heap.
- Dominator chain.
- Reference path to GC root.
- Object count and trend across multiple dumps.
- Lifecycle and business bounds.
- Whether there is another legitimate owner or shared reference.

A large cache with an active maximum size and working eviction can be a valid design.

### 6.6. Paths to GC Roots

When selecting an object, MAT can display paths back to GC roots. Use the option to exclude weak/soft references when the question is strong retention, while understanding exactly which edges the filter removes.

A path is valuable once you identify:

- Which root type anchors the chain.
- Which field or collection connects to the object.
- Which class/component owns the field.
- Which thread or class loader retains the owner.
- Under what lifecycle the reference can be cleared.

If multiple paths exist, do not stop at the first path. An object can remain reachable through multiple owners.

## 7. Common Retention Patterns

### 7.1. Static Collections or Singleton Caches

Example:

```java
public final class GlobalCache {
    private static final Map<String, byte[]> CACHE = new ConcurrentHashMap<>();

    public static void put(String key, byte[] value) {
        CACHE.put(key, value);
    }
}
```

The static field keeps the collection alive alongside the class/class loader. If new keys are continuously added without eviction or bounds, the cache's retained heap grows over time.

Check:

- Does the cache have a maximum size?
- Is there a TTL or eviction?
- Are entries removed when expired?
- Are there keys that are never reused?
- Do multiple tenants/users generate unbounded keys?
- Does the cache store large payloads?

### 7.2. ThreadLocal

`ThreadLocalMap` belongs to the thread. Values can persist long-term if threads are long-lived and the lifecycle fails to call `remove()` on time.

A dangerous pattern is a pooled request worker thread; the request finishes, yet a `ThreadLocal` value holding a request context or large buffer remains retained.

Inspect the path:

```text
Thread Root
  -> Thread
  -> threadLocals
  -> ThreadLocalMap
  -> Entry
  -> value
```

Locate pooled worker threads retaining values and verify every code path cleans up. In `finally`, calling `ThreadLocal.remove()` is typically required if the value is scoped to a single request/task.

### 7.3. Listener and Callback Registries

A registry retains listeners via strong references. If listeners for a closed component are not unregistered, the listener can keep the entire component, view model, session, or a large object graph alive.

Check:

- Are listeners registered on start and unregistered on stop?
- Is lifecycle dispose/close actually invoked?
- Does a global registry hold the listener?
- Does the callback capture an outer instance or request context?

### 7.4. Executor Queues and Incomplete Tasks

An executor queue can retain tasks, lambdas, or `Runnable` instances. Tasks can capture requests, payloads, sessions, and many other objects.

Check:

- Is the queue unbounded?
- Are tasks stalled due to slow downstream dependencies?
- Are timeouts/cancellations configured?
- Are tasks retried indefinitely?
- Do completed tasks remain in a queue/registry?
- Is thread pool starvation preventing the queue from draining?

Large retained size in a queue may reflect a throughput backlog rather than a traditional object leak. Still, an unbounded backlog can cause OOM.

### 7.5. Session and Request Registries

Session registries, WebSocket connection maps, or request tracking tables can hold large amounts of data if expiration/close paths fail to run.

Check:

- Are expired sessions removed?
- Does disconnect clean up the connection?
- Does request completion remove the correlation entry?
- Do retry/timeout paths bypass cleanup?
- Does the registry's key cardinality grow over time?

### 7.6. ClassLoader Retention

A class loader can retain class metadata, static fields, and object graphs of an application/module. In redeploy/plugin/hot-reload environments, old class loaders must become unreachable so metadata and class instances can be reclaimed.

Common causes:

- Long-lived threads whose context class loader points to the old class loader.
- External static registries holding classes or instances from the old loader.
- Unregistered JDBC drivers, logging handlers, shutdown hooks, or listeners.
- `ThreadLocal` values holding classes from an old deployment.
- Caches or reflection metadata storing the old class loader.

Find the path from GC roots to the class loader and identify the owner outside the deployment lifecycle.

### 7.7. Inner Classes and Lambda Captures

Non-static inner classes can hold references to the enclosing instance. Lambdas can capture variables or objects from the enclosing scope.

A small callback can inadvertently retain a large controller/service/request graph. Inspect synthetic fields, captured arguments, and the callback's lifecycle.

### 7.8. Buffer Pools and Native Memory

A direct `ByteBuffer` has a wrapper object on the Java heap, while the data buffer itself may reside off-heap. Retained size in a heap dump only describes the on-heap object graph and cannot sum all allocated native bytes.

If RSS grows while retained heap does not grow correspondingly, check:

- `BufferPoolMXBean`.
- Direct buffer count/capacity/memory used.
- Cleaner/reference lifecycle.
- JNI/native allocations.
- NMT and OS/container metrics.

Do not use retained size to explain all process memory.

## 8. Distinguishing Allocation Hot Paths from Retention Owners

JFR allocation sampling answers where objects are created. Heap dumps and dominator trees answer who is still holding them.

Example:

- JFR shows a parser allocating many byte arrays.
- The heap dump shows most byte arrays sit under `UploadSessionRegistry`.
- Path to GC Roots shows the static registry holding unexpired sessions.
- The owning component is the session registry; the allocation call path is only where the buffers were created.

If you only optimize the parser, the allocation rate may drop, but sessions will still stay alive. If you only delete registry entries, the allocation hot path may still produce heavy churn. The two pieces of evidence answer two different questions.

| Question | Appropriate Tool/Evidence |
|---|---|
| Where are objects created? | JFR allocation samples, profiler |
| Which class has many instances? | Heap histogram |
| Which object dominates a large heap region? | Dominator tree, retained heap |
| Which reference keeps the object alive? | Paths to GC Roots, incoming references |
| Why does heap grow over time? | Multiple heap dumps, post-collection GC trend |
| Where is off-heap process memory growing? | NMT, `BufferPoolMXBean`, OS/container metrics |

## 9. Analyzing Retained Size Systematically

### 9.1. Do Not Just Pick the Object with the Largest Retained Size

The single largest object may be a root-level application context, class loader, or valid central collection. Drill down to find branches belonging to business components and objects that should be freed by their lifecycle.

Useful metrics:

- Retained heap by dominator.
- Shallow heap by class.
- Instance count.
- Percentage of retained heap over total heap.
- Object counts by package/class loader.
- Changes in these metrics across multiple snapshots.

### 9.2. Finding the Dominator Chain

A chain might look like:

```text
GC Root
  -> Application singleton
    -> CacheService
      -> ConcurrentHashMap
        -> CacheEntry
          -> Payload
            -> byte[]
```

Identify which node is the owning component, which node is merely a collection implementation, and which node is the payload. The owning component usually has a modifiable lifecycle or policy; the collection implementation is just the storage structure.

### 9.3. Inspecting Incoming References

For a suspicious object:

1. Inspect all incoming references.
2. Classify strong/weak/soft/phantom per edge semantics.
3. Find the direct owner.
4. Check whether the owner has multiple distinct reference paths.
5. Check whether the field can be nulled/removed/cleared.
6. Check whether the object is shared with another legitimate component.

If an object has multiple independent owners, clearing one reference may not free it. Find all retaining paths.

### 9.4. Identifying the Component, Not Just the Class

Class names might just be `HashMap`, `Object[]`, `byte[]`, or `ConcurrentHashMap$Node`. These are rarely the component that needs fixing.

Trace paths back to application fields:

- `OrderService.pendingOrders`
- `TenantRegistry.sessions`
- `EventBus.listeners`
- `WorkerContext.requestState`
- `PluginManager.classLoaders`

Field names, packages, thread names, and class loaders can be combined to identify the owner. If the object graph is obscured by frameworks, use source code and runtime metrics to confirm.

## 10. Verifying a Leak with Multiple Heap Dumps

### 10.1. One Snapshot Is Not Enough

A heap dump is a snapshot at one point in time. A large retained size may be valid data during peak hours. To identify a leak, observe the same application across multiple timestamps and comparable workloads.

A workflow:

1. Capture a baseline heap dump after warm-up.
2. Run a representative workload with recorded concurrency/request rate.
3. Wait for requests/tasks to complete and GC to process garbage.
4. Capture the next snapshot under equivalent conditions.
5. Compare instance counts, retained heap, and dominator chains.
6. Repeat to confirm a continuously rising trend.
7. Check whether the component has bounds/eviction/cleanup per design.

Do not arbitrarily force `System.gc()` in production to get a "clean" snapshot. Full GC can cause pauses and change behavior; if post-collection comparison is needed, use a test environment or an impact-assessed capture procedure.

### 10.2. MAT Compare Basket and Snapshot Comparison

Depending on the version, MAT provides features to compare snapshots or add objects/classes to a Compare Basket. You can compare:

- Class instance counts.
- Aggregate shallow heap.
- Retained heap of object/dominator groups.
- New or growing objects over time.
- Class loaders or threads holding new graphs.

Ensure dumps share the same application version, JDK, workload, and relative timing. Otherwise, differences may come from input data or warm-up.

### 10.3. Leak Trends vs. Legitimate Growth

Notable signs of a leak:

- After similar workload cycles, post-GC heap rises steadily.
- Instance counts of a group of objects grow without dropping after lifecycle completion.
- Retained heap of an owner grows continuously.
- Reference paths repeatedly lead to the same registry/cache/thread.
- Entry counts exceed business limits or have no eviction.
- Objects belonging to finished sessions/requests/deployments remain reachable.

Signs of legitimate growth:

- Caches grow up to capacity and then stabilize.
- Session counts rise with active users and fall after expiration.
- Queues grow under load spikes and drain once downstream recovers.
- Warm-up creates objects/cached metadata and then plateaus.
- Heap grows with an input dataset designed to stay in memory.

Understand the expected lifetime before labeling an object a leak.

### 10.4. Comparing by Retained Owner

When a class histogram shows byte arrays growing, compare dominator trees to see which branch the byte arrays are moving into. If arrays grow under a specific cache owner, investigate the cache policy. If they are distributed across many active requests, it may be concurrency or a backlog.

Track both counts and retained bytes. One million small objects and a few large arrays manifest differently.

## 11. Limitations and Pitfalls When Reading Retained Size

### 11.1. Retained Size Is Calculated on a Snapshot

Results depend on the object graph at dump time and how the tool handles reference types. Once the application keeps running, references may be added/removed and retained size changes.

### 11.2. Excludes Native Memory

Heap dumps do not capture full direct buffer payloads, JNI allocations, thread stacks, code cache, or native library allocations. Minimal growth in retained heap paired with sharp RSS growth can be an off-heap issue.

### 11.3. Shared Objects Do Not Belong to Every Owner's Retained Set

If multiple root paths retain an object, a single owner may not dominate it. Do not sum the sizes of objects reachable from an owner to estimate retained size.

### 11.4. A Large Root Is Not Necessarily the Cause

A root such as the system class loader or a thread root may be a valid starting point. Find the component along the path and the broken lifecycle rather than blaming the root.

### 11.5. Large Retained Size Is Not Automatically a Leak

A large bounded cache or a dataset intentionally held in memory can have a large retained size without being a leak. Check business capacity, TTL, eviction, close/remove, and trends.

### 11.6. Leak Suspects Is Only a Heuristic

MAT may flag a suspicious object graph, but automated reports do not understand full business semantics. Verify using paths, source code, metrics, and snapshot comparisons.

### 11.7. A Displayed Path Is Not Always Strong Retention

Weak/soft/phantom references have different semantics from strong references. Choose the right filter and check edge types before concluding an object is kept alive.

## 12. Complete Investigation Workflow

1. **Confirm symptom:** rising heap after GC, OOM, rising RSS, or GC pressure?
2. **Collect baseline:** JDK, collector, JVM flags, container limits, workload, heap metrics, and RSS.
3. **Create heap dump:** use the exact PID, protected path, and sufficient disk space.
4. **Open in MAT:** check overview, histogram, and dominator tree.
5. **Find top retained dominators:** sort by retained heap and expand branches.
6. **Identify owner:** trace to the application field/package/component.
7. **Find paths to GC roots:** determine root, retaining field, and reference type.
8. **Inspect lifecycle:** close, remove, clear, unregister, eviction, timeout, and thread cleanup.
9. **Cross-reference JFR:** locate allocation hot paths, threads/locks/queues, and timing of growth.
10. **Cross-reference metrics:** heap after GC, GC logs, MXBeans, NMT, buffer pools, and cgroup memory.
11. **Repeat snapshots:** compare under equivalent workloads to prove the trend.
12. **Fix owner/lifecycle:** add bounds, eviction, cleanup, or drop references on time.
13. **Verify after fix:** rerun the workload, comparing retained heap and latency/GC.
14. **Document conclusion:** state the object owner, reference path, evidence, impact, and limitations.

## 13. Investigation Example: Cache Retaining Byte Arrays

An upload service runs for several hours; heap after GC grows from 700 MiB to 1.8 GiB. GC pauses increase and eventually a Java heap OOM occurs.

### Step 1: Histogram

The histogram shows byte arrays and `UploadRecord` rising sharply.

This shows which classes occupy heap, but does not identify the owner.

### Step 2: Dominator Tree

The dominator tree shows an `UploadSessionRegistry` with a retained heap of 1.1 GiB. Most of the registry's retained set contains map entries, `UploadRecord`, and byte arrays.

### Step 3: Path to GC Roots

The path shows:

```text
GC Root
  -> ApplicationContext
  -> UploadSessionRegistry.activeSessions
  -> ConcurrentHashMap
  -> UploadRecord.payload
  -> byte[]
```

This is evidence that the registry retains payloads. Next, determine why sessions stay in `activeSessions`.

### Step 4: Inspecting Lifecycle

Source review and metrics show sessions are only removed when the client sends a completion callback. Some clients disconnect before the callback; timeout cleanup does not run on the disconnect branch.

### Step 5: Verification

Create a workload that uploads and then disconnects before completion. After fixing cleanup, the next heap dump shows active session counts dropping, the registry's retained heap stabilizing, and heap after GC no longer growing over time.

Takeaway: byte arrays were the objects occupying many bytes, but the owner needing a fix was the session registry and lifecycle cleanup. Optimizing how byte arrays were allocated would not solve the registry retaining sessions too long.

## 14. Checklist for Reading a Dominator Tree

- [ ] Heap dump belongs to the exact process, build, and incident time.
- [ ] MAT parsed completely and reported no index errors.
- [ ] Reviewed total heap and histogram.
- [ ] Sorted dominators by retained heap.
- [ ] Expanded large nodes to locate the business component.
- [ ] Distinguished shallow heap from retained heap.
- [ ] Checked shared references and multiple retaining paths.
- [ ] Inspected paths to GC roots and reference types.
- [ ] Identified the owning field/component rather than stopping at `HashMap` or `byte[]`.
- [ ] Checked lifecycle, eviction, cleanup, and queue bounds.
- [ ] Compared multiple snapshots if concluding a leak trend.
- [ ] Checked native memory if RSS does not match heap.
- [ ] Verified after the change using an equivalent workload.

## 15. Post-Lesson Self-Check

1. How does shallow size differ from retained size?
2. Which objects are included in object `A`'s retained set?
3. Define a dominator in an object graph starting from GC roots.
4. How is an immediate dominator represented in a dominator tree?
5. Why can object `A` reference object `B` without necessarily dominating `B`?
6. How does a shared reference from two GC roots affect retained size?
7. Why does a large retained size not automatically prove a memory leak?
8. In what order should you use Histogram and Dominator Tree in MAT?
9. How does Path to GC Roots help find the owning component?
10. Why check all retaining paths instead of just one shortest path?
11. How can `ThreadLocal`, listener registries, and executor queues retain object graphs?
12. Which lifecycle is a `ClassLoader` leak typically tied to?
13. How does JFR allocation sampling differ from heap dump retention analysis?
14. Why does retained size not fully explain RSS?
15. What should be compared across multiple heap dumps to prove a leak?
16. How do you verify whether a large cache is legitimate growth or unbounded retention?

## References

- [Eclipse Memory Analyzer (MAT)](https://eclipse.dev/mat/)
- [MAT Documentation](https://help.eclipse.org/latest/topic/org.eclipse.mat.ui.help/welcome.html)
- [Java jcmd tool documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
- [Java Flight Recorder documentation](https://docs.oracle.com/en/java/javase/25/jfapi/flight-recorder-configurations.html)

## Key Takeaways

Shallow size is the direct size of an object; retained size is the total shallow size of the retained set dominated by that object. `A` dominates `B` when every path from GC roots to `B` goes through `A`. The dominator tree helps locate the owner holding a large heap region, while Paths to GC Roots traces backward from an object to the field, collection, thread, static registry, or class loader holding it. Shared references can keep an object out of any single owner's retained set. In MAT, combine Histogram, Dominator Tree, incoming references, and paths to GC roots; do not stop at `HashMap`, `byte[]`, or a generic root. JFR pinpoints allocation hot paths, whereas heap dumps reveal retention owners. Verify leaks with multiple snapshots under equivalent workloads, audit lifecycles, and compare heap after GC. Retained size describes only the Java heap snapshot and excludes total native memory or RSS.
