# Heap Snapshots, Retaining References, and Memory Growth Investigation

A process can increase its memory usage even when its request rate stays constant. The application might allocate too many temporary objects, a cache might hold data longer than expected, listeners or timers might not be unsubscribed, or a data structure might remain referenced from a long-lived location. Looking only at total memory usage rarely tells which objects exist and why they have not been reclaimed. **Heap snapshots** reveal objects in the heap and reference edges between them; **retaining paths** show the reference chains keeping an object alive; **dominator trees** locate objects controlling large regions of other objects.

This lesson belongs to the **Debugging** chapter of **RUNTIME_FUNDAMENTALS — Understanding language-agnostic runtime**. In this module, runtime refers to the runtime of programs and software in general, not tied to a single programming language. This lesson explains how to read a heap snapshot as an object graph, distinguish shallow size from retained size, identify GC roots and retaining paths, use dominator trees, and compare multiple snapshots to investigate memory growth. It also contrasts heap memory with native/off-heap memory, allocation churn with long-lived retention, and outlines risks when capturing or sharing diagnostic dumps.

After this lesson, you will be able to:

- Explain what a heap snapshot captures and what it omits.
- Read object graphs, reference edges, and GC roots.
- Distinguish shallow size, retained size, and attributed totals.
- Use retaining paths to discover why objects cannot yet be reclaimed.
- Understand dominator trees and limitations of retained-size estimates.
- Separate high object allocation rates from prolonged object retention.
- Compare snapshots across identical workloads to spot abnormally growing object groups.
- Combine heap snapshots with allocation profiles, GC metrics, and process memory metrics.
- Distinguish heap growth from RSS, native memory, direct buffers, `mmap`, and memory fragmentation.
- Investigate caches, listeners, callbacks, queues, thread-locals, and reference-holding structures.
- Collect dumps safely under control and protect sensitive data inside snapshots.

## 1. Heap and Objects in a Runtime

The **heap** is a memory region used by a runtime or program to manage objects/data whose lifetimes do not simply tie to a single function call. Specific layouts depend on the runtime and allocator; not every program shares the same heap model or garbage collector.

In runtimes with garbage collection (GC), the heap typically holds objects tracked by the runtime to determine which ones remain reachable from designated starting points known as roots. Unreachable objects become candidates for reclamation under GC policies.

In runtimes without GC, heap snapshots or equivalent tools may report allocations, blocks, ownership, or references depending on the system. Terms like GC root, retained size, and dominator tree apply directly only when the tool models an object graph and reachability.

### 1.1. Objects and References

An object may contain:

- Primitive or scalar values.
- References to other objects.
- Arrays or collections containing multiple references.
- Runtime-managed metadata.
- Internal attributes like type/class, size, or allocation site if captured by the tool.

A reference is a directed edge in the object graph. One object can be referenced by many other objects. Therefore, clearing one reference does not necessarily make the object unreachable if another path from a root still exists.

### 1.2. Reachability

An object is considered reachable if at least one valid reference path exists from a root regarded as alive by the runtime/tool. If no such path exists, the object can be reclaimed during an appropriate GC cycle.

Reachable does not mean the object is still useful to business logic. An object can remain reachable due to a reference-retention bug long after its request finished. This is a common source of memory leaks in managed programs.

## 2. What Is a Heap Snapshot?

A **heap snapshot** is a point-in-time capture of objects managed by the heap/runtime, typically including types, sizes, references, and metadata. Depending on the tool, a snapshot can represent:

- A list of objects or allocation blocks.
- Object types/classes.
- Shallow size or direct object size.
- Reference edges to other objects.
- Roots or root groups.
- Allocation sites/stack traces if enabled.
- GC states or metadata provided by the runtime.

Heap snapshots help answer: which objects occupy the heap, which ones grow in count, which objects retain large subgraphs, and which reference paths keep them alive.

### 2.1. A Snapshot Is Not All Process Memory

Heap snapshots typically exclude or omit full detail on:

- Native allocations outside the managed heap.
- Thread stack memory at the same granularity.
- Memory-mapped files or shared memory.
- Direct/off-heap buffers if managed separately by the runtime.
- Code cache/JIT memory.
- Kernel memory, page caches, or memory of other processes.
- Fragmentation and allocator metadata in directly derivable ways.

Consequently, a heap snapshot alone cannot explain every rise in RSS or working set.

### 2.2. A Snapshot Is a Point in Time, Not History

A snapshot reflects state at capture time. By itself, it does not show:

- When an object was created.
- How long the object has existed.
- Allocation rate.
- Whether the object is accessed frequently.
- Whether the object will survive the next GC.

To observe trends, you need multiple snapshots under comparable conditions plus complementary tools like allocation profiling, GC metrics, or event tracing.

### 2.3. Capture Semantics Depend on the Tool

Some tools require or trigger GC before capturing; others capture the current state immediately. Some pause the process or runtime during capture; others capture with lower pause times at the risk of slight snapshot inconsistency.

Always verify whether a snapshot was taken:

- Before or after a GC cycle.
- With a forced full/major GC or not.
- While pausing all threads or not.
- With certain regions/objects filtered out or not.
- With allocation stack traces included or not.

Do not compare two snapshots captured under different capture semantics without accounting for those differences.

## 3. Object Graphs and GC Roots

A heap snapshot can be viewed as a directed graph:

- **Node:** an object or data region represented by the tool.
- **Edge:** a reference or retaining relationship.
- **Root:** a starting point from which the runtime evaluates reachability.

~~~mermaid
flowchart TD
    R["GC roots"] --> G["Global registry"]
    R --> S["Thread stack / runtime handle"]
    G --> A["Application manager"]
    A --> C["Cache"]
    C --> X["Cached entry"]
    X --> D["Large payload"]
    S --> Q["Pending task"]
    Q --> X
~~~

This diagram shows an object can be kept alive through multiple distinct paths. Even if one path is removed, the object stays reachable while another path from a root remains.

### 3.1. Common Roots

Depending on the runtime, roots can include:

- Global/static variables or process-lifetime registries.
- Active thread stack frames and local references.
- Runtime handles or persistent handles.
- Thread-local storage.
- Callback/event registries.
- Internal runtime structures.
- Native handles recognized by the runtime.
- References held by debuggers, profilers, or embedding hosts.

Specific lists depend on the runtime and tool. Do not assume all tools name or categorize roots identically.

### 3.2. A Root Is Not Necessarily the Bug's Location

Roots are merely starting points for reachability traversal. A valid root like a global registry may retain objects because a child structure forgot to remove entries. The true defect usually lies in intermediate reference paths or lifecycle management logic, not the root itself.

### 3.3. One Object Can Have Multiple Retaining Paths

If an object is referenced by both a cache and a pending task, removing it from the cache is not enough. You must inspect other significant retaining paths. Some tools display one representative or shortest retaining path; that does not prove only one path exists.

## 4. Shallow Size and Retained Size

Two size metrics are commonly used when reading heap snapshots:

- **Shallow size:** memory attributed directly to the object itself, excluding other objects it references.
- **Retained size:** memory that would become unreachable if that object were removed from the graph under the snapshot's dominator model.

### 4.1. Example

Suppose:

- A cache object has a shallow size of 64 bytes.
- The cache holds a map with a shallow size of 2 KB.
- The map holds 10,000 entries.
- Each entry holds an average 4 KB payload.

The cache object has a small shallow size, yet its retained size is huge because it dominates a large subgraph.

### 4.2. Shallow Size Does Not Show Global Impact

A tiny object can be the anchor keeping thousands of other objects alive. Conversely, a large array has a large shallow size, yet its retained size may not be much larger if its elements are also referenced from other roots.

### 4.3. Retained Size Is Not Bytes Guaranteed Returned to the OS

Retained size is an attribution metric in the object graph. If an object becomes unreachable:

- GC may not run immediately.
- Finalizers or cleanup semantics may delay reclamation.
- The allocator may keep the memory region for reuse instead of returning it to the OS right away.
- Native resources may require separate release mechanisms.
- Snapshot tools may compute retained size using tool-specific conventions.

Thus, retained size helps pinpoint objects with high impact on reachability, not predict exact immediate RSS drops after a fix.

## 5. Retaining Paths

A **retaining path** is the reference chain from a root down to the kept-alive object. It is one of the most important tools for moving from "which objects exist?" to "why does this object still exist?"

Example:

~~~text
GC Root
  -> Global service registry
    -> Event dispatcher
      -> Listener list
        -> Request handler
          -> Request context
            -> Large response payload
~~~

If the request has finished yet the listener remains in the dispatcher, the request handler retains both the request context and payload. Investigate why the listener was never unregistered or why the dispatcher retains handlers past the request's lifecycle.

### 5.1. How to Read a Retaining Path

Read from the root down to the object under investigation:

1. What kind of root is it and why does it exist?
2. Which parent object holds the reference to the child?
3. Which collection/field stores that reference?
4. Does this retention match the intended business lifecycle?
5. Where should the reference have been cleared or the subscription ended?

Field names and edge labels can indicate field references, array elements, closure captures, static fields, or runtime handles.

### 5.2. Valid Reference Paths Can Still Cause Leaks

A memory leak in a managed runtime is rarely a lost pointer in the native sense. The object remains reachable even though it is no longer needed—for example, an unbounded cache, a registry that never deletes entries, or a listener keeping a finished context.

### 5.3. Retaining Paths Do Not Explain Intent

A snapshot records reference relationships at capture time; it does not know whether business logic still needs the object. Cross-check code paths, lifecycles, and product requirements before declaring a reference a bug.

## 6. Dominator Trees

An object **A dominates B** if every path from any root to B must pass through A. A dominator tree organizes these relationships into a tree to pinpoint which objects keep large portions of the heap alive.

If a dominator is removed and no alternative paths retain its children, many child objects become unreachable simultaneously.

### 6.1. Why Dominators Are Useful

- Find objects with large retained sizes.
- Identify collections or managers retaining large amounts of data.
- Spot a single root path holding an entire group of objects.
- Prioritize investigation targets that can free substantial memory.

### 6.2. The Dominator Is Not Always the Largest Object

A tiny manager object can dominate a massive object tree. Sorting only by largest shallow size sometimes finds only leaf payloads rather than the structure retaining them.

### 6.3. Shared References Alter Retained Size

If object X and object Y both reference object Z, removing X will not make Z unreachable. Hence, X's retained size does not naively sum everything reachable from X; tools must account for alternative paths and dominator relations.

### 6.4. Be Careful with Tool Retained-Size Calculations

Tools can differ in:

- Root sets used.
- Which edges count as strong/retaining.
- How weak/soft references are treated.
- Whether native/runtime internal nodes are included.
- How objects are grouped and sizes attributed.

Read the tool's definitions when comparing across tools or snapshots from different runtimes.

## 7. Strong, Weak, and Special Reference Types

Not all references keep objects alive equally.

- **Strong reference:** normally keeps an object reachable whenever a strong-reference path exists from a root.
- **Weak reference:** normally does not prevent reclamation once no strong references remain.
- **Soft reference:** in some runtimes, may be retained until memory pressure occurs; exact semantics depend on the runtime.
- **Phantom/finalization-related reference:** supports lifecycle tracking or post-unreachability notifications under runtime rules; should not replace explicit resource management.

### 7.1. Weak References Do Not Solve Every Cache Leak

A cache using weak keys where values hold strong references back to keys can form reference cycles that defeat reclamation depending on structure and runtime semantics. Some runtimes provide ephemeron semantics to handle key/value pairs properly.

### 7.2. Reference Queues and Cleanup

Some APIs notify when weak references are processed. Avoid turning cleanup queues into object retainers or unbounded backlogs.

### 7.3. Do Not Infer Behavior Just from Reference Names

Weak/soft/phantom names and reclamation timing vary across runtimes. Consult the specific runtime's documentation when designing caches, listeners, or lifecycles.

## 8. Signs of Memory Growth vs. Memory Leaks

**Memory growth** simply means memory consumption rises. A **memory leak** occurs when memory is no longer needed for work yet fails to be freed or reused properly.

A system can legitimately increase memory usage because:

- A cache is warming up.
- Active connections or workers increase.
- Batches are larger.
- The runtime expands the heap to absorb peaks.
- Buffer pools retain memory for reuse.
- Workloads shifted to larger payload types.

### 8.1. Suspicious Signs

- Post-GC heap grows steadily across multiple cycles.
- Under identical workloads, surviving object counts rise over time.
- One object type grows continuously even after requests finish.
- Retaining paths trace back to unbounded global registries, caches, or queues.
- Listener/subscription counts climb without matching unsubscriptions.
- Queue backlogs fail to drain after traffic normalizes.

### 8.2. Growth Does Not Automatically Mean Leak

A bounded cache can grow to capacity and plateau. The heap may keep a high-water mark after a peak even after objects are reclaimed. Inspect post-GC live sets, allocation rates, capacities, and long-term trends.

### 8.3. Leaks Can Happen Outside the Managed Heap

File descriptors, sockets, native allocations, GPU resources, direct buffers, or OS handles can leak without showing directly in heap snapshots. If heap stays flat while process memory or resource counts climb, expand the investigation off-heap.

## 9. Allocation Rate vs. Retained Objects

Separate two questions:

- **Allocation:** how fast are objects created and where?
- **Retention:** which objects stay alive and why?

Allocation profilers answer the first; heap snapshots and retaining paths answer the second.

### 9.1. Allocation Churn

A program can allocate vast numbers of short-lived objects:

- Temporary strings or buffers.
- Wrapper objects inside loops.
- Intermediate collections.
- Request/response models.
- Parsing/serialization objects.

If these objects are reclaimed frequently, post-GC heap remains flat, yet GC overhead and CPU remain high. This is allocation churn, not necessarily a leak.

### 9.2. Retained Growth

If objects are created and held long-term:

- Post-GC live set grows.
- Snapshot diffs show rising counts of the same object types.
- Retaining paths lead to long-lived structures.
- GC cannot reclaim them because they remain reachable.

### 9.3. Both Allocation Profiles and Heap Snapshots Are Needed

For example, a snapshot reveals many surviving `RequestContext` instances. An allocation profile pinpoints the handler creating them. Retaining paths reveal event listeners keeping them alive. Combining both uncovers both creation and forgotten release.

## 10. Comparing Multiple Heap Snapshots

A single snapshot rarely proves a leak. Snapshot diffs show how object counts and sizes change over time.

### 10.1. Basic Comparison Workflow

1. Launch the same program version and configuration.
2. Run a controlled warm-up workload.
3. Capture a baseline snapshot.
4. Execute a defined amount of work.
5. Wait for operations to finish and the system to settle.
6. If appropriate, wait for or trigger GC per measurement protocol.
7. Capture the next snapshot.
8. Compare counts, shallow sizes, retained sizes, and retaining paths.

### 10.2. Compare Under Matching Conditions

For meaningful results, keep constant or record:

- Binary and runtime versions.
- Configs and feature flags.
- Workload, input sizes, and request mix.
- Concurrency and worker count.
- Cache state and warm-up.
- Elapsed runtime.
- GC/capture semantics.
- Node/container resource limits.

### 10.3. Reading Diffs

Focus on:

- Object types with the largest count increase.
- Object types with the largest retained size increase.
- Collections growing steadily in size.
- Objects surviving across multiple snapshots.
- Newly appearing or rapidly growing retaining paths.
- Allocation sites linked to growing object groups.

Rising object counts with tiny retained sizes may matter less than fewer objects retaining huge payloads.

### 10.4. Multiple Snapshots Beat a Single Pair for Periodic Workloads

A single pair might catch a cache warming up or an unfinished batch. Capturing multiple periodic snapshots distinguishes:

- Continuous growth.
- Warm-up followed by plateau.
- Batch-driven peaks.
- Traffic-correlated rise that drops when idle.
- Time-dependent growth independent of load.

## 11. GC and Snapshot Capture Timing

In GC-managed runtimes, capture timing strongly affects interpretation.

### 11.1. Pre-GC Snapshots

A pre-GC snapshot may include:

- Still-reachable objects.
- Unreachable objects awaiting collection.
- Temporary objects awaiting finalization or cleanup.
- Fresh allocations from recent work.

It reflects the heap at that instant, though it can inflate live-set estimates if the goal is inspecting post-GC survivors.

### 11.2. Post-GC Snapshots

A post-GC snapshot focuses on objects still reachable under that GC cycle's semantics. However, forcing a full GC:

- Can trigger a long pause.
- Alters application timing and behavior.
- May invoke finalizers/cleanup or alter runtime state.
- Does not guarantee freeing unhandled native resources.
- May be unfeasible or forbidden in production.

Trigger GC prior to capture only when you understand its impact and measurement goals.

### 11.3. Live Set

Live set typically refers to the memory/objects remaining alive after an appropriate collection phase. It is a useful metric for observing heap baselines, though exact definitions depend on the runtime and measurement tool.

### 11.4. GC Metrics Complement Snapshots

Track:

- GC counts by generation/heap region if applicable.
- Pause durations.
- Allocation rates.
- Promotion or survivor behavior.
- Heap used/committed.
- Object finalization/cleanup backlogs if exposed by the runtime.

Snapshots explain object structure; GC metrics explain collection cadence and cost.

## 12. Common Structures That Unintentionally Retain Objects

Several patterns frequently appear in retaining paths.

### 12.1. Global Registries and Singletons

Process-lifetime registries can retain request or session objects if entries are never removed. Singletons can also hold unbounded caches or collections.

### 12.2. Unbounded Caches

Caches can grow by key count or payload volume. Enforce:

- Maximum entry count or byte budget.
- TTL/expiration policies.
- Eviction policies.
- Limits per tenant or data class.
- Hit/miss/eviction and size metrics.

TTL alone is insufficient if expiration triggers only on key access; stale entries linger in memory without active cleanup.

### 12.3. Event Listeners and Callbacks

Long-lived publishers retain listeners; listeners capture closures/contexts; contexts retain request payloads or large object graphs. Always unsubscribe when a component's lifecycle ends.

### 12.4. Timers, Schedulers, and Callback Queues

Repeating timers or delayed tasks retain closures and captured objects. Until canceled, captured objects stay reachable until the timer fires or is unregistered.

### 12.5. Queues and Backlogs

Queues hold items until consumers process them. If producers outpace consumers or consumers stall, queues retain large payload volumes. Use bounded queues, backpressure, and monitor queue age.

### 12.6. Thread-Locals and Context Propagation

Thread pools reuse threads. Uncleared thread-local values or execution contexts can persist across requests and retain objects from prior requests.

### 12.7. Closures and Captured Contexts

Callbacks/closures can capture an entire context object even when needing only one small field. Shrink captures by extracting only minimal fields and ending subscriptions promptly.

### 12.8. Class/Type Metadata and Dynamic Loading

Some runtimes retain type/class metadata while loaders, modules, or plugins stay reachable. If each reload spawns a new loader while a registry, thread, or callback retains the old loader, metadata and associated objects cannot be reclaimed.

## 13. Distinguishing Heap Growth from Process Memory Growth

Process memory is commonly reported via RSS, working set, private bytes, committed memory, or other metrics. These metrics are not identical to heap used.

| Metric | General Meaning |
|---|---|
| Heap used | Heap portion actively used according to runtime metrics |
| Heap committed | Heap region committed/obtained from the system per runtime semantics |
| Heap reserved | Address range or capacity reserved in advance by the runtime |
| RSS | Process memory pages resident in physical RAM per OS |
| Working set | Resident memory concept depending on platform/tool |
| Private bytes/committed | Committed or private memory as defined by the OS |
| Native/off-heap usage | Memory allocated outside the managed heap |

### 13.1. Both Heap and RSS Grow

If post-GC heap used grows alongside RSS, object retention is a strong hypothesis. Snapshot diffs and retaining paths can isolate the object groups involved.

### 13.2. Heap Is Stable While RSS Grows

Investigate:

- Native allocations from libraries.
- Direct buffers/off-heap caches.
- Memory-mapped regions.
- Thread stacks growing with thread count.
- Code cache/JIT memory.
- Allocator fragmentation or retained arenas kept for reuse.
- New shared libraries or memory mappings.

Heap snapshots may not see these regions.

### 13.3. High Committed Heap Is Not Necessarily a Leak

A runtime may retain committed heap to serve future allocations even when heap used drops after GC. Do not treat the OS not immediately reclaiming pages as proof that objects remain reachable.

### 13.4. Native Memory Can Indirectly Link to the Object Graph

A managed object may wrap a native handle or direct buffer. Snapshots show the wrapper object reachable, yet the native allocation size may be omitted from retained size. Pair with native memory profilers or resource counters.

## 14. Snapshots and Allocation Stack Traces

Some profilers record where objects were created, typically as call stacks or allocation sites.

### 14.1. What Question Does an Allocation Site Answer?

It identifies the code path that created the object. By itself, it does not reveal:

- Why the object is still alive.
- Whether the object is needed.
- Which object holds the reference.
- How much memory changing that code would free.

Retaining paths answer retention; allocation stack traces answer creation. Both are needed when investigating leaks.

### 14.2. Allocation Sampling

Profilers may sample allocations instead of recording every object to reduce overhead. Numbers are then estimates based on sampling policy. Know the sample rate and how the tool extrapolates.

### 14.3. Allocation Stack Traces Have Overhead

Recording stacks for every allocation increases CPU, memory, and profile size. Choose appropriate duration, sampling rate, and workload.

## 15. Steps to Investigate Memory Growth

A workflow applicable across many runtimes:

1. **Identify the growing metric:** heap used, live set, RSS, committed memory, or native usage.
2. **Choose scope:** process, container, instance, thread, or service.
3. **Record baseline:** version, config, workload, concurrency, and timestamp.
4. **Check trend:** continuous growth, rise-then-plateau, or batch-linked spikes.
5. **Collect allocation profile:** find where many objects or buffers are created.
6. **Collect heap snapshots:** use consistent capture semantics and note GC status.
7. **Compare snapshots:** identify growing object types and retained sizes.
8. **Inspect retaining paths/dominator trees:** find roots and retaining structures.
9. **Verify lifecycle:** are objects still needed after requests/tasks finish?
10. **Formulate hypotheses:** cache, listener, timer, queue, thread-local, or registry.
11. **Apply controlled fix:** bound, clean up, unsubscribe, or reduce copying.
12. **Re-measure:** same workload; compare live set, allocation, GC, RSS, and latency.
13. **Check for regressions:** behavior, throughput, cache hit rate, and error rate.

~~~mermaid
flowchart TD
    A["Memory metric grows"] --> B{"Heap or off-heap?"}
    B -- "Heap" --> C["Allocation profile + heap snapshot"]
    C --> D["Snapshot diff"]
    D --> E["Retaining path / dominator"]
    E --> F["Identify retaining structure"]
    B -- "Off-heap or unclear" --> G["Native/off-heap/resource profiling"]
    F --> H["Hypothesize and apply controlled fix"]
    G --> H
    H --> I["Re-run same workload"]
    I --> J["Compare live set, RSS, GC, and latency"]
~~~

## 16. How to Read Snapshot Results in Order

When opening a large snapshot, avoid browsing random objects. Follow an order:

### 16.1. Review Summary

- Total object count.
- Total shallow size and retained size as reported by the tool.
- Heap regions/generations if present.
- Top memory-consuming types.
- Differences compared to the prior snapshot.

### 16.2. Rank by Retained Size

Find objects or object groups with high retained sizes. A manager, collection, or registry may retain a massive portion of the object graph.

### 16.3. Rank by Object Count

High counts of a type can point to:

- Tiny wrapper objects created millions of times.
- Bloating caches/collections.
- Objects created per request and never freed.
- Fragmentation from many small objects or high churn.

### 16.4. Inspect Retaining Paths

For a suspect object:

- Identify the root.
- Trace fields/collections holding the object.
- Pinpoint where the lifecycle should have ended.
- Check if other retaining paths exist.

### 16.5. Cross-Check Source Code and Runtime Behavior

Snapshots are state evidence. Use source code, traces, and runtime metrics to confirm why references exist and where to fix them.

## 17. Example: Listener Retaining Request Context

A service registers callbacks to receive events from a process-lifetime dispatcher. Each callback captures a request context.

~~~text
Global dispatcher
  -> listener collection
    -> callback
      -> captured request context
        -> response object
          -> large byte buffer
~~~

### 17.1. Symptoms

- After every request, heap live set rises.
- Snapshot diffs show `RequestContext` and byte buffer counts scaling with request count.
- Dominator tree shows the dispatcher or listener collection has large retained size.
- Retaining path runs from the global dispatcher to the callback and request context.

### 17.2. Possible Cause

The request handler registers a listener on start but fails to unsubscribe on completion. The callback captures the context, keeping all associated payloads reachable.

### 17.3. Remediation Direction

- Tie subscriptions to the request lifecycle.
- Unregister listeners on completion or cancellation.
- Capture only required IDs/fields rather than the entire context.
- Ensure cleanup runs on success, error, and cancellation paths.
- Add metrics for active listener/subscription counts.

### 17.4. Verification

Run the same workload before and after the fix. Surviving listeners and `RequestContext` counts post-GC should stabilize with actual concurrency; payload retained size must stop climbing with total processed requests.

## 18. Example: Legitimate Cache Growth vs. Leak?

A service uses a cache storing responses by key.

### 18.1. Initial Snapshot

The first snapshot shows the cache growing from 100 MB to 500 MB after warm-up. This alone does not prove a leak; the cache may simply be populating hot entries.

### 18.2. Further Observations

- Does the cache have a maximum byte budget?
- Do entries have TTL and eviction?
- Does key count keep rising when the workload repeats?
- Do snapshots across multiple cycles of the same workload show retained size climbing endlessly?
- Does the cache retain unnecessary tenant/request objects?

### 18.3. Distinguishing the Two Scenarios

| Scenario | Signs |
|---|---|
| Valid cache warm-up | Grows initially then plateaus at capacity; eviction works |
| Cache leak/unbounded growth | Entries or retained size climb continuously; no effective bound/eviction |

A cache may grow with legitimate keys yet still needs a budget to prevent unusual workloads from exhausting memory.

## 19. Snapshot Capture, Overhead, and Safety

Heap snapshots can be heavy operations. They can:

- Pause or slow down the process.
- Create memory pressure while serializing the snapshot.
- Produce very large files.
- Spike I/O and CPU.
- Alter concurrency or GC timing.
- Expose object payloads, tokens, personal data, or business data.

### 19.1. Choosing Capture Timing

Production captures must consider current load, free disk space, latency impact, and large file creation. Reproduce in staging with equivalent workloads first whenever possible.

### 19.2. Protect Snapshots as Sensitive Data

- Write to storage with restricted permissions.
- Never place files in public directories or broadly shared artifacts.
- Encrypt in transit and at rest per policy.
- Restrict who can download and analyze them.
- Set short retention and purge copies/backups per procedure.
- Audit who creates, downloads, and shares snapshots.

### 19.3. Do Not Share Snapshots Casually

Before sending to vendors or support, verify whether snapshots contain secrets, personal data, or customer payloads. If tools support filtering objects/fields, verify the output; filtering can strip diagnostic evidence or miss duplicate copies.

### 19.4. Dumps and Snapshots May Differ in Format

Names like heap dump, heap snapshot, process dump, and core dump vary across tools. Understand the exact artifact produced and what data lies inside.

## 20. Analysis Limitations and Biases

### 20.1. Snapshots Cannot Prove an Object Is a Leak

A reachable object might still be needed. Only comparing lifecycle expectations and multi-snapshot trends confirms unintended retention.

### 20.2. One Retaining Path Is Not Necessarily the Whole Story

Tools may show one representative path. An object may have several retaining paths. Before removing a reference, check all meaningful retaining paths.

### 20.3. Snapshot Diffs Can Be Noisy

Object addresses/identities can change after GC or across runs. Some tools match objects by type, allocation site, or heuristics. Diffs do not always track the exact same object instances.

### 20.4. Runtimes Can Alter Layouts

Inlining, object layout, compressed references, alignment, pointer size, and metadata vary across builds/runtimes. Do not compare byte sizes across different environments without understanding how they are calculated.

### 20.5. Retained Size Can Be Misinterpreted

Retained size is a graph-semantics number, not necessarily actual freed memory or immediate RSS drop. Native memory may be excluded from the calculation.

### 20.6. Full GC Can Alter System Behavior

Forcing GC for cleaner snapshots introduces pauses and alters timing. In workloads with finalizers, weak references, or cache policies, post-GC state may differ from normal operating state.

## 21. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "A heap snapshot is all process memory." | It typically describes the heap/object graph; native, stack, `mmap`, and off-heap memory may be excluded. |
| "Objects in a snapshot are definitely leaks." | Objects may still be needed; inspect lifecycle and trends. |
| "Largest shallow size is the root cause." | A small object can dominate a vast subgraph. |
| "Retained size is bytes the OS reclaims immediately." | It is an object-graph attribution; GC and the allocator control actual reclamation. |
| "Removing one reference frees the object." | Other retaining paths from roots may still exist. |
| "One retaining path is the only path." | Tools may display only one representative path. |
| "Weak references always solve cache leaks." | Key/value structures and runtime semantics can still retain objects unexpectedly. |
| "Growing heap means excessive allocation." | It could be allocation churn, retention, cache growth, or runtime capacity retention. |
| "An allocation profile is enough to find leaks." | It locates where objects are created; retaining paths locate what keeps them alive. |
| "Stable heap means stable process memory." | Native/off-heap memory, `mmap`, thread stacks, and allocators can keep growing. |
| "Forcing full GC always gives cleaner results." | It causes pauses and alters state, so it is not always appropriate. |
| "Snapshots can be shared like regular logs." | Snapshots can contain payloads, credentials, and personal data. |
| "Cache growth is a memory leak." | Caches can warm up legitimately if bounded with clear capacity and eviction. |
| "An object's retained size equals the sum of everything it references." | Shared references and dominator relations make the calculation more nuanced. |

## 22. Takeaways and Application

When investigating heap growth or suspected memory leaks, ask:

1. **Which metric is growing?** Heap used, live set, committed memory, RSS, or native/off-heap?
2. **How was the snapshot captured?** Pre/post-GC, stop-the-world, sampled, or filtered?
3. **Which objects grew?** How did types, counts, shallow size, and retained size change?
4. **Which root retains them?** Global, thread stack, runtime handle, registry, or thread-local?
5. **What is the retaining path?** Which collection/field/callback holds the reference?
6. **Which dominator matters?** Which object controls a large graph region?
7. **Where is the allocation site?** Which code path created the objects?
8. **Is the lifecycle valid?** Did requests/tasks finish while listeners, timers, queues, or caches still hold objects?
9. **Does growth stabilize?** Warm-up then plateau, load-correlated, or endless multi-cycle growth?
10. **Is it outside the heap?** Direct buffers, native allocations, `mmap`, thread stacks, or allocator fragmentation?
11. **Is the snapshot sensitive?** Are permissions, encryption, retention, and sharing controlled?
12. **Did you re-measure after fixing?** Same workload, same capture semantics, and checked latency/GC/RSS?

**Heap snapshots** show objects and references at a point in time. **Retaining paths** explain what keeps objects reachable. **Dominator trees** pinpoint structures controlling large regions of the object graph. Comparing multiple snapshots alongside allocation profiles and GC metrics distinguishes allocation churn, legitimate cache growth, and unintended object retention. If the heap is stable yet process memory keeps climbing, investigate native/off-heap and OS-managed regions.

In **RUNTIME_FUNDAMENTALS**, memory debugging is about understanding data lifecycles within a runtime and resource-retention relationships among running components. Using snapshots properly, reading graph semantics accurately, and safely controlling diagnostic artifacts help uncover causes of memory growth without mistaking valid state for a memory leak—independent of programming language.
