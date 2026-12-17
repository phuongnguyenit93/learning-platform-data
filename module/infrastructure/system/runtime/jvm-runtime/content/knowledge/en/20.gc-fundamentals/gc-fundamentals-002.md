# Reference Graph, Unreachable Objects, and Reference Cycles

The Garbage Collector (GC) needs to determine which objects can still be used by the program and which are no longer needed. The JVM cannot simply count the number of variables pointing to an object: an object may be reached indirectly through many other objects, may belong to a reference cycle, or may still be held by a static field, thread, cache, or native code.

To understand memory reclamation decisions, view the heap as a **reference graph**. Each object is a node; each field or element holding an object reference is a directed edge. GC starts from a set of origin points called **GC roots**, follows references that keep objects alive, and then identifies objects that cannot be reached from those roots.

A reference cycle does not automatically keep objects alive forever. If there is no path from GC roots to the cycle, the objects in the cycle can still be reclaimed. Conversely, even a single remaining reference path from a root can keep an entire large group of objects alive even when the application no longer needs them for business logic.

This lesson belongs to the **GC Fundamentals** chapter of the **RUNTIME_JVM_RUNTIME** module. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to threading and resource management; it also provides hands-on practice reading GC logs, thread dumps, heap dumps, and Java Flight Recorder data to diagnose errors and tune runtime behavior.

After this lesson, you will be able to:

- Model objects and references as a directed graph.
- Explain GC roots and transitive reachability.
- Distinguish reachable objects from unreachable objects.
- Understand why reference cycles do not leak if there is no path to them from a root.
- Conceptually distinguish tracing GC from reference counting.
- Explain strong, soft, weak, and phantom references.
- Identify unintended object retention paths such as static caches, `ThreadLocal`, listeners, and executor queues.
- Distinguish shallow heap, retained heap, and paths to GC roots.
- Use class histograms, heap dumps, JFR, and heap analysis tools to investigate object retention.

## 1. The heap is an object graph

In Java, a reference-type variable does not contain the entire object. It holds a reference used to access the object. An object can hold many other references in fields, arrays, or collection structures.

Example:

~~~java
class Employee {
    String name;
    Department department;
}

class Department {
    Employee manager;
    List<Employee> members;
}
~~~

An `Employee` references a `String` and a `Department`. A `Department` may reference back to a manager `Employee` and hold a list of members. Together, these objects can form a graph with multiple branches and cycles.

### Nodes and edges

- **Node:** an object or a runtime structure that can hold references.
- **Edge:** a reference from one object to another.
- **Path:** a sequence of edges connecting one node to another.
- **GC root:** a starting point used by GC to determine which objects can still be used.

Example:

~~~text
GC Root
   |
   v
  App
   |
   v
 Employee
   |       \
   v        v
 String   Department
              |
              v
           Employee
~~~

Real-world graphs can be much more complex. An object can be referenced by thousands of other objects; a collection can retain an entire object tree; multiple distinct paths can lead to the same object.

### References are directed edges

If object A has a field pointing to B, we have edge A → B. This does not automatically create edge B → A.

~~~java
class Node {
    Node next;
}

Node first = new Node();
Node second = new Node();

first.next = second;
~~~

In this example, `first` points to the first object and the first object points to the second object. The second object does not automatically point back to the first object.

Distinguishing direction is crucial when tracing retention paths. To find out why B is still alive, trace a path from a GC root to B along the direction of references.

## 2. What are GC roots?

GC roots are the set of reference points that the collector treats as the origins of object reachability. The exact root set depends on the JVM, collector, and runtime state, but common categories include:

- Active references in thread stack frames.
- Objects or references held in registers or runtime frames at the time of GC.
- Static fields of live classes.
- JNI global references held by native code.
- Certain internal JVM structures such as active threads, monitors, or class loaders.
- Other implementation-specific roots managed by the runtime.

GC does not start from every variable in the source code. It starts from the runtime state that the JVM determines to be live at the collection point.

### Stack locals can retain objects

~~~java
void process() {
    byte[] buffer = new byte[10_000_000];
    doSomething(buffer);
}
~~~

While `buffer` is still needed for subsequent execution, the reference to the array can keep the array reachable. Once the value is no longer used, the JVM may consider that reference dead even before the method finishes. Variable scope in source code does not necessarily match the exact duration an object stays alive.

### Static fields can retain objects long-term

~~~java
class GlobalCache {
    static final Map<String, byte[]> CACHE = new HashMap<>();
}
~~~

The class remains alive and the static field holds the map. The map in turn holds keys and values. If the application does not remove entries, the entire object graph behind it can remain reachable for the lifetime of the class or class loader.

### Threads can retain objects via stacks and ThreadLocal

A running thread can retain objects via local variables, tasks, contexts, or `ThreadLocalMap`. If a thread pool reuses workers long-term, an unremoved `ThreadLocal` can retain data from previous requests.

### JNI references

Native code can retain Java objects via JNI global references. If native code forgets to delete a global reference, the object can remain reachable even when Java code no longer holds a direct reference.

This is one reason why investigating memory retention in applications using JNI requires examining both the Java side and the native side.

## 3. Reachability is the ability to be reached from GC roots

An object is considered reachable if there is a valid reference path from a GC root to that object, according to Java's reachability and reference processing rules.

Example:

~~~text
GC Root
   |
   v
 Cache
   |
   v
 Entry
   |
   v
 Payload
   |
   v
 byte[]
~~~

If the root is alive and all reference edges are ordinary strong references, the entire path keeps the downstream objects reachable.

### Reachability is transitive

If a root reaches A, A reaches B, and B reaches C, then C is also reachable through the root:

~~~text
Root → A → B → C
~~~

No local variable needs to point directly to C. An indirect reference path is sufficient.

### Multiple paths can jointly retain an object

~~~text
         Root A
           |
           v
          Cache
           |
           v
          Item
           ^
           |
         Root B
~~~

If any of the paths from a root still exists, `Item` remains reachable. Clearing one reference does not mean the object will be reclaimed if another path remains.

### Unreachable does not mean already reclaimed immediately

When an object is no longer reachable under GC rules, it becomes eligible for reclamation. That does not mean the memory is freed the exact instant the last reference disappears.

GC runs when the JVM decides it is necessary or beneficial to collect. An object may continue occupying space for some time before the collector processes it. Java does not provide exact reclamation timing for individual objects.

Do not use `System.gc()` to build lifecycle logic. `System.gc()` is only a hint to the JVM; the JVM may ignore it or handle it according to configuration.

## 4. Reachable and unreachable graphs

~~~text
             GC Roots
                 |
                 v
               App
                 |
                 v
              Cache
                 |
                 v
              Object A
                 |
                 v
              Object B


       Object X ───────> Object Y
           ^                 |
           |                 |
           └─────────────────┘

       Object P ───────> Object Q
~~~

- App, Cache, A, and B have paths from GC roots, so they are reachable.
- X and Y only reference each other, with no path from any root, so they are unreachable.
- P points to Q, but neither has a path from a root, so both are also unreachable.

GC can reclaim unreachable objects, even if they still hold references to one another.

### Why can clearing root references make an entire group unreachable?

~~~java
class Node {
    Node next;
}

Node a = new Node();
Node b = new Node();

a.next = b;
b.next = a;

a = null;
b = null;
~~~

After the two local references no longer point to the nodes, the cycle only has internal edges:

~~~text
Node A ─────> Node B
  ^              |
  |              |
  └──────────────┘

No path from GC roots
~~~

The two objects cannot be reached by the program through any root, so the cycle does not prevent tracing GC from reclaiming them.

In real code, you must ensure no other references to A or B remain, such as static fields, collections, thread stacks, or native references. Assigning `null` to two variables only illustrates removing two specific paths.

## 5. Reference cycles do not by themselves cause memory leaks

A cycle occurs when an object references directly or indirectly back to the starting object.

Example:

~~~java
class Person {
    Person friend;
}

Person alice = new Person();
Person bob = new Person();

alice.friend = bob;
bob.friend = alice;
~~~

Graph:

~~~text
Alice ─────> Bob
  ^           |
  |           |
  └───────────┘
~~~

If Alice and Bob are no longer reachable from GC roots, both can be reclaimed.

### Why does reference counting struggle with cycles?

A simple reference counting algorithm tracks the count of references pointing to each object. For Alice and Bob:

- Alice has one reference from Bob.
- Bob has one reference from Alice.

Even when there are no external references, their internal reference counts remain non-zero. A simple reference counter cannot conclude these two objects are reclaimable solely by counting references.

### Tracing GC solves this by starting from roots

A tracing collector marks reachable objects by starting from GC roots and traversing the graph. Objects left unmarked after traversal can be reclaimed.

~~~text
GC Roots
   |
   v
Mark reachable objects
   |
   v
Traverse their references
   |
   v
Finish marking
   |
   v
Unmarked objects are candidates for reclamation
~~~

Actual JVM algorithms may use various techniques such as generational collection, region-based collection, concurrent marking, evacuation, or compaction. However, the foundational principle remains determining liveness based on reachability, not on whether objects participate in cycles.

### Reachable cycles stay alive

If a root points to Alice, the Alice ↔ Bob cycle remains reachable:

~~~text
GC Root → Alice → Bob
              ^      |
              |______|
~~~

GC must retain both objects because the program can reach them from a root. The cycle is not what keeps the objects alive; the path from the root is the deciding factor.

## 6. Distinguishing unreachable objects from memory leaks

An unreachable object can be reclaimed. A memory leak in Java typically occurs when an object remains reachable even though it is no longer needed by business logic.

Example:

~~~java
class RequestRegistry {
    static final List<Object> HISTORY = new ArrayList<>();

    static void record(Object request) {
        HISTORY.add(request);
    }
}
~~~

If `HISTORY` keeps growing without a bounding or removal policy, every recorded request object remains reachable via the static field.

The application no longer needs the old requests, but GC cannot know that on its own. From a reachability standpoint, they are still being held by the program.

### Memory leaks are an ownership and lifecycle issue

Common sources of unintended object retention:

- Unbounded static maps or lists.
- Caches without an eviction policy.
- Registered listeners that are never unregistered.
- Callbacks capturing closures referencing large objects.
- `ThreadLocal` values not removed on reused worker threads.
- Executor queues holding unexecuted or stuck tasks.
- Old class loaders still referenced by threads or registries.
- Unreleased JNI global references.

GC can only reclaim objects when no valid retention path remains. Fixing a leak usually requires fixing reference ownership or component lifecycles.

### A small object can retain a large graph

~~~text
GC Root
   |
   v
Static Registry
   |
   v
Listener
   |
   v
Request Context
   |
   +------> Large DTO
   |
   +------> byte[] payload
   |
   +------> Parsed Document
~~~

The `Listener` may occupy only a few dozen bytes, yet it retains the entire request context and large payloads. When analyzing a heap, inspect retained heap and paths to GC roots rather than looking only at the shallow size of the first object.

## 7. Strong, soft, weak, and phantom references

Java provides different reference types to express reachability levels and support resource handling.

### Strong reference

Normal references in Java are strong references:

~~~java
Object value = new Object();
~~~

If an object is reachable through strong references from GC roots, it is considered strongly reachable. GC does not reclaim that object simply because the heap is under pressure.

Most fields, local variables, and regular collection elements are strong references.

### SoftReference

`SoftReference` allows an object to be held more softly than a strong reference. An object reachable only via soft references may be cleared by the collector when memory is needed.

~~~java
SoftReference<byte[]> cached =
        new SoftReference<>(new byte[1_000_000]);

byte[] value = cached.get();
~~~

If `get()` returns the object, the local variable `value` creates a strong reference while in use. If the collector has cleared the soft reference, `get()` returns `null`.

`SoftReference` does not guarantee that an object will survive until a specific point in time. The clearing decision depends on the collector and memory pressure; `SoftReference` should not be used as a cache requiring predictable eviction policies or hit ratios.

In modern applications, bounded caches with explicit sizing and eviction policies are usually much easier to control than relying on `SoftReference`.

### WeakReference

`WeakReference` does not keep its referent alive if it is only weakly reachable:

~~~java
Object referent = new Object();
WeakReference<Object> reference = new WeakReference<>(referent);

Object value = reference.get();
if (value != null) {
    System.out.println(value);
}
~~~

When an object has no strong or soft reachability and is only weakly referenced, GC can clear the weak reference during reference processing. After being cleared, `get()` returns `null`.

`WeakReference` is useful for certain registries, metadata, or non-owning caches that must not keep objects alive. However, it does not replace explicit lifecycles for listeners or resources.

### PhantomReference

`PhantomReference` helps track when an object has reached phantom reachability to coordinate cleanup outside regular finalization.

~~~java
ReferenceQueue<ResourceOwner> queue =
        new ReferenceQueue<>();

PhantomReference<ResourceOwner> phantom =
        new PhantomReference<>(owner, queue);
~~~

`PhantomReference.get()` always returns `null`; do not use it to retrieve the referent. When the reference is enqueued according to phantom reachability processing, the application can process the event from the `ReferenceQueue`.

Java's `Cleaner` uses a phantom-reachability-based mechanism to perform cleanup when an object is no longer in use, but `Cleaner` does not guarantee cleanup occurs immediately or before process termination. For resources that must be closed promptly, prefer try-with-resources or explicit `close()`.

### Comparison of reference types

| Type | Keeps object alive like a strong reference? | `get()` | Common purpose |
|---|---|---|---|
| Strong | Yes | Returns object | Ownership and normal usage |
| Soft | May retain until collector decides to clear | Object or `null` | Narrow caches sensitive to memory pressure |
| Weak | Does not prevent reclamation when only weakly reachable | Object or `null` | Non-owning registries or caches |
| Phantom | Does not allow retrieving the referent | Always `null` | Tracking phantom reachability and cleanup |

Reference processing has specific rules in Java. Soft, weak, and phantom should not be treated as arbitrary interchangeable priority levels.

## 8. ReferenceQueue and handling cleared references

`ReferenceQueue` lets an application receive notifications when a `Reference` object is enqueued by the collector after its referent reaches the corresponding reachability state.

Example with `WeakReference`:

~~~java
ReferenceQueue<Payload> queue = new ReferenceQueue<>();

Payload payload = new Payload();
WeakReference<Payload> weak =
        new WeakReference<>(payload, queue);

payload = null;

// After GC processes the weakly reachable referent,
// the weak reference may be enqueued.
Reference<? extends Payload> cleared = queue.poll();
~~~

This example illustrates the conceptual flow; do not run `queue.remove()` without a timeout in a test while assuming GC will run immediately. `poll()` returns `null` if no reference has been enqueued yet; `remove(timeout)` can also be used to avoid waiting indefinitely.

### Reference objects must be kept if you want to process the queue

If the application needs to know which reference was cleared, retain the `Reference` object itself in a tracking structure until it is retrieved from the queue.

For example, a registry can store `WeakReference` instances alongside metadata. When a reference is enqueued, a worker cleans up the corresponding entry from the registry.

### `get()` can return `null`

After the referent has been cleared, `get()` returns `null`. Code must handle this case:

~~~java
Object value = weak.get();

if (value != null) {
    System.out.println(value);
} else {
    removeStaleEntry();
}
~~~

If you need to use the object over a block of operations, store the referent once in a local strong reference and use that local variable. Do not call `get()` multiple times assuming every call will return non-null.

## 9. WeakHashMap and the back-reference trap

`WeakHashMap` holds keys using weak references while values are held strongly. This can be useful for metadata tied to a key's lifecycle.

~~~java
Map<Key, Metadata> metadata =
        new WeakHashMap<>();
~~~

When the key is no longer reachable from elsewhere, the entry can be removed during weak reference processing and map cleanup.

However, there is a trap: if the value holds a strong reference back to the key, the key remains reachable via map → value → key.

~~~text
GC Root
   |
   v
WeakHashMap
   |
   v
Entry
   | weak key
   v
  Key <──────────────┐
                     |
   | strong value    |
   v                 |
  Value ─────────────┘
~~~

In the diagram, the map strongly holds `Value` and `Value` strongly holds `Key`. Therefore `Key` is no longer only weakly held; it still has a strong reference path from a root.

Example:

~~~java
class Key {
}

class Metadata {
    final Key owner;

    Metadata(Key owner) {
        this.owner = owner;
    }
}

Map<Key, Metadata> map = new WeakHashMap<>();

Key key = new Key();
map.put(key, new Metadata(key));

key = null;
~~~

Even though the local `key` is set to `null`, the map holds `Metadata` strongly and `Metadata` holds `Key` strongly. The entry cannot disappear solely because of the weak key.

When using `WeakHashMap`, inspect the entire object graph of values and callbacks, not just the reference type of the key.

## 10. How static caches, listeners, and ThreadLocal retain objects

### Static cache

~~~java
class ImageCache {
    static final Map<String, byte[]> CACHE = new HashMap<>();
}
~~~

The static field holds the map, and the map holds the byte arrays. Without a limit on entry count or size, the cache can grow continuously.

How to handle it:

- Set a maximum size or weight.
- Configure an eviction policy.
- Define entry lifetimes.
- Remove entries when data is no longer needed.
- Measure retained heap after workloads complete.

### Unregistered listeners

~~~java
eventBus.register(listener);
~~~

If `eventBus` is long-lived and holds the listener strongly, the listener and its object graph stay reachable. When a component is destroyed, unregister it:

~~~java
eventBus.unregister(listener);
~~~

Registering a listener creates a new reference edge. Unregistering removes that edge if no other owner remains.

### ThreadLocal on thread pools

~~~java
private static final ThreadLocal<byte[]> CONTEXT =
        new ThreadLocal<>();

void handleRequest() {
    CONTEXT.set(loadRequestData());

    try {
        process();
    } finally {
        CONTEXT.remove();
    }
}
~~~

Thread pools keep worker threads alive for a long time. Each worker has a `ThreadLocalMap`, which holds the value. Without `remove()`, old request data can remain alive after the request completes.

### Executor queues retaining tasks

A task sitting in a queue can retain lambda captures or context objects:

~~~java
executor.submit(() -> process(largeRequestContext));
~~~

If the executor stalls and the queue grows, pending tasks retain all captured objects. Bounding the queue and managing cancellation help prevent uncontrolled retention.

## 11. Finalization, resurrection, and Cleaner

In older Java, objects could declare `finalize()` for the JVM to invoke prior to reclamation under certain conditions. Finalization has many issues:

- Non-deterministic invocation timing.
- Can slow down GC.
- Exceptions inside finalizers are difficult to handle.
- Finalizers can resurrect objects by storing `this` into a static field or another reachable location.
- Finalization order across objects is not guaranteed.
- Finalization carries security and reliability risks.

An object with a finalizer can be routed through finalization before being reclaimed. If the finalizer makes the object reachable again, the object is resurrected and survives longer, complicating lifecycle analysis.

Finalization has been deprecated for removal. Do not design new resource management around `finalize()`.

### Prefer `close()` and try-with-resources

~~~java
try (InputStream input = Files.newInputStream(path)) {
    process(input);
}
~~~

Try-with-resources closes resources deterministically along control flow when the block exits normally or via an exception.

### Cleaner as a fallback

`Cleaner` can perform cleanup when an object becomes phantom reachable, though timing remains non-deterministic. Use `Cleaner` as a safety net when callers forget to close, not as a replacement for explicit `close()` APIs.

## 12. Reachability levels in Java

Java defines reachability levels to describe how objects can be retained or processed through `Reference` types. This is a finer-grained model than simply saying "has a reference" or "has no reference."

### Strongly reachable

An object is strongly reachable if it can be reached from a live thread without traversing any `Reference` object. This is the standard case for objects held by ordinary variables, fields, or collections.

GC does not reclaim strongly reachable objects during normal reference processing.

### Softly reachable

An object is softly reachable if it is not strongly reachable, yet can still be reached through one or more `SoftReference` instances.

The collector may clear soft references according to its policy, typically under memory pressure. Java does not mandate a single heap threshold or point in time where every collector must clear soft references.

### Weakly reachable

An object is weakly reachable if it is neither strongly nor softly reachable, yet can be reached through a `WeakReference`.

Weak references are processed so that objects are not kept alive solely by weak references. Once cleared, `get()` returns `null`; the reference object can be enqueued if registered with a `ReferenceQueue`.

### Phantom reachable

An object is phantom reachable when it has no strong, soft, or weak reachability and has reached the phantom reachability stage under Java rules. `PhantomReference` allows monitoring this stage without allowing the referent to be retrieved.

In modern designs, `Cleaner` is usually easier to use than managing phantom references manually, though cleanup remains non-deterministic.

### Unreachable

An object is unreachable when no valid access path remains under reachability and reference-processing rules. The object becomes eligible for reclamation, though actual memory release timing is decided by GC.

### Summary table

| Level | Remaining reference paths | Meaning |
|---|---|---|
| Strongly reachable | Strong path from live thread/root | Kept alive |
| Softly reachable | Only path(s) via `SoftReference` | Collector may clear according to policy |
| Weakly reachable | Only path(s) via `WeakReference` after considering soft reachability | Weak references can be cleared |
| Phantom reachable | No strong/soft/weak reachability; reached phantom stage | Can be tracked with `PhantomReference` |
| Unreachable | No valid reachability path | Eligible for reclamation |

Do not treat these levels as simple reference counters or assume the collector must process every object on a fixed schedule. Use them to understand reference semantics, while keeping in mind that exact timing depends on the runtime.

## 13. Shallow heap, retained heap, and dominators

When analyzing a heap dump, an object may have a small shallow size yet retain a large object graph.

- **Shallow heap:** the memory size of the object itself, excluding objects it references.
- **Retained heap:** the memory size of the object plus the portion of the object graph that would become unreachable if that object were removed from the reachable graph, based on exclusive retention.
- **Dominator:** object A dominates object B if every path from GC roots to B passes through A.

Example:

~~~text
GC Root
   |
   v
 Registry
   |
   +------> Listener A -----> Payload A
   |
   +------> Listener B -----> Payload B
~~~

If `Registry` is the sole path keeping Listener A/B and their downstream payloads alive, `Registry` can have a large retained heap even though it is tiny itself.

### Why is retained heap useful?

Suppose a `Registry` object has a shallow size of only 64 bytes, but holds a million entries, each retaining a large payload. Looking only at shallow size might cause you to overlook `Registry`; retained heap and the dominator tree identify it as the point holding most of the memory.

### Path to GC roots

Heap analysis tools usually allow viewing paths from an object to GC roots. When an object that should have been freed remains alive, find this path and determine which edge needs to be removed.

Useful questions:

1. Which root is holding the object?
2. Which intermediate objects form the reference path?
3. Does that path belong to a valid owner?
4. When the component or request finishes, which edge should have been removed?
5. Was any listener, task, `ThreadLocal`, or static cache forgotten during cleanup?

## 14. Reading heap dumps to find object retention

You can obtain a class histogram from a HotSpot process:

~~~bash
jcmd <pid> GC.class_histogram
~~~

The histogram reports instance counts and shallow bytes by class. It helps identify classes occupying many objects or large memory, though it does not show the complete reference paths retaining individual instances.

Create a heap dump:

~~~bash
jcmd <pid> GC.heap_dump /tmp/application.hprof
~~~

Open the file in Eclipse Memory Analyzer (MAT) or a compatible tool.

### Analysis workflow

1. **Inspect the histogram:** find classes with high instance counts or large shallow heap.
2. **Inspect the dominator tree:** find objects holding large retained heap.
3. **Inspect paths to GC roots:** determine the reference paths retaining the objects.
4. **Identify the owner:** static field, cache, thread, `ThreadLocal`, listener, executor, or JNI.
5. **Compare over time:** take dumps at corresponding stages to identify growing object groups.
6. **Cross-reference code:** locate where references are created, registered, retained, and released.
7. **Fix lifecycle:** bound caches, unregister listeners, remove `ThreadLocal`, cancel tasks, or release native references.
8. **Re-measure:** confirm retained heap drops after the workload and cleanup complete.

Heap dumps can pause the process or create heavy I/O load, and they contain sensitive data. Collect and store them only according to environment-appropriate procedures.

### What additional information do JFR and GC logs provide?

JFR can show where objects are allocated, allocation pressure, GC events, and thread activity. It helps locate allocation sites, but does not replace a heap dump when you need to inspect the full object graph and paths to GC roots.

GC logs help understand collection timing and outcomes, heap occupancy, and pauses. They do not by themselves explain why a specific object remains reachable.

Use these tools together to complement one another:

| Tool | Primary Question |
|---|---|
| GC log | When did GC run, how much did it reclaim, and what were the pauses? |
| Class histogram | Which classes have many instances or large shallow bytes? |
| Heap dump + MAT | Which object retains which object, and what is the path to GC roots? |
| JFR | Where are allocations coming from, and how do GC/thread activities unfold? |
| Thread dump | Which threads hold stacks, locks, or states that might retain objects? |

## 15. Example: investigating an unbounded cache

A service exhibits steadily growing heap even though concurrent request count is flat. The class histogram shows a large number of `CacheEntry` and `byte[]` instances.

### Inspecting the graph

~~~text
GC Root
   |
   v
Static CacheManager
   |
   v
Map
   |
   +----> CacheEntry 1 ----> byte[] payload
   |
   +----> CacheEntry 2 ----> byte[] payload
   |
   +----> CacheEntry 3 ----> byte[] payload
   |
   +----> ...
~~~

Every entry remains reachable via the static cache. GC cannot automatically remove them simply because requests have finished.

### Investigation

- Check whether the map has an entry count limit.
- Check whether keys embed tenant or request IDs that drive high cardinality.
- Check whether TTL actually removes entries or only marks them expired.
- Check whether eviction executes properly.
- Check whether entry values hold additional object graphs.
- Compare retained heap before and after removing entries.

### Fixing the design

- Use a cache with a maximum size or weight and eviction.
- Set a TTL aligned with business requirements.
- Avoid holding request contexts or large payloads in cache unnecessarily.
- Expose metrics for entry count, estimated weight, and evictions.
- Test lifecycle behavior when a tenant or session is deleted.

The core fix is removing invalid reference edges. Once no path from a root remains, the object and the portion of the graph retained exclusively by it become eligible for reclamation.

## 16. Workflow for reasoning whether an object can be reclaimed

When inspecting an object that should have reached the end of its lifecycle, follow these steps:

1. Identify the specific instance and its class.
2. Find all direct references pointing to the object.
3. Trace references backward toward GC roots.
4. Classify each edge: strong, soft, weak, or phantom.
5. Check for internal cycles, without concluding a cycle keeps objects alive on its own.
6. Identify which root paths remain active.
7. Identify which owner should have removed the reference when the business operation ended.
8. Check reference processing or `ReferenceQueue` if weak/soft/phantom references are used.
9. Compare heap dumps across multiple points in time.
10. Verify that retained heap decreases after the fix.

If no path from a root is found yet the object still appears in a snapshot, check its reachability state, dump timing, and collector/reference-processing specifics. An unreachable object may simply not have been reclaimed yet at the moment of observation.

## 17. Common misconceptions

| Misconception | Correct Understanding |
|---|---|
| If no local variable points to an object, it is definitely unreachable. | Indirect paths from static fields, threads, collections, or native references may remain. |
| Two objects pointing to each other will not be reclaimed by GC. | Tracing GC reclaims cycles if no path exists from GC roots. |
| GC reclaims an object the instant the last reference disappears. | The object becomes eligible for reclamation; when GC processes it is not guaranteed. |
| Memory leaks only happen when unreachable objects are not reclaimed. | In Java, leaks usually involve objects that remain reachable even though they are no longer needed. |
| Static fields always cause leaks. | Static fields only keep objects alive while the class/loader lives and references remain; the issue is unintended or unbounded retention. |
| `WeakHashMap` always removes keys automatically when local variables are set to null. | Values can indirectly retain keys, and other root paths may exist. |
| `SoftReference` is a cache with a TTL. | There is no guaranteed lifetime; the collector clears them based on policy and memory pressure. |
| `WeakReference` guarantees a cleanup callback will be invoked. | To handle notifications, use `ReferenceQueue`; enqueue timing is non-deterministic. |
| `PhantomReference` can recover the object. | `get()` always returns `null`; it is used to track phantom reachability. |
| `Cleaner` guarantees resources are closed immediately when no longer used. | `Cleaner` is non-deterministic; prefer `close()` and try-with-resources. |
| Shallow heap tells you which object retains the most memory. | Retained heap and the dominator tree identify objects holding large graphs. |
| GC logs fully explain memory leaks. | Heap dumps and paths to GC roots are needed to find the retaining references. |

## 18. Self-check exercises

### Exercise 1: Draw an object graph

An `Application` holds a `Map`; the `Map` holds `UserSession`; `UserSession` holds `User` and `byte[] payload`.

**Question:** Draw the reference graph and identify the path from a GC root to `payload`. If the entry is removed from the `Map` and no other references exist, which objects can become unreachable?

**Hint:** Reachability is transitive across multiple objects.

### Exercise 2: Reference cycle

Two `Node` objects reference each other. Afterward, all references from local and static variables to both nodes are cleared.

**Question:** Why can tracing GC still reclaim both? Why does simple reference counting struggle?

**Hint:** There is no path from a root even though internal edges remain.

### Exercise 3: Static registry leak

A static `List` retains listeners after a screen or component has been destroyed.

**Question:** Why do the listeners stay reachable? Which edge must be removed in the lifecycle?

**Hint:** Trace static root → list → listener → object graph.

### Exercise 4: `WeakHashMap` with value retaining key

A `WeakHashMap` stores keys and values; the value has an `owner` field pointing back to the key.

**Question:** Why might keys fail to be reclaimed even though the map uses weak keys?

**Hint:** The map holds the value strongly; the value holds the key strongly.

### Exercise 5: Choosing a Reference type

You need to store metadata for an object without the registry keeping the object alive, or you need to track when an object reaches phantom reachability.

**Question:** When should you consider `WeakReference`, `ReferenceQueue`, and `PhantomReference`? Why is `SoftReference` not a reliable caching policy?

**Hint:** Distinguish reachability purpose from cleanup mechanisms.

### Exercise 6: Shallow and retained heap

A `Listener` occupies only 64 bytes, yet holds a `RequestContext` containing many large buffers.

**Question:** Why does shallow heap fail to reflect the memory impact? How do you use the dominator tree and paths to GC roots?

**Hint:** Look for the object dominating paths to the large payloads.

### Exercise 7: Analyzing a heap dump

The class histogram shows `byte[]` continuously growing. The heap dump reveals many arrays retained via `ThreadLocalMap` of a worker pool.

**Question:** Describe the reference path and how to fix the lifecycle. Why is `remove()` needed in `finally`?

**Hint:** Worker threads are long-lived; `ThreadLocal` values can persist across multiple requests.

## 19. Takeaways when analyzing reference graphs

When determining whether an object stays alive or can be reclaimed, ask three questions:

1. **Through which path is the object retained?** Start from GC roots and follow references in the proper direction.
2. **Is that path still needed?** Distinguish legitimate strong ownership from unintended retention.
3. **What object graph would be freed if this edge were removed?** Use retained heap, dominator tree, and paths to GC roots to locate major memory retainers.

Tracing GC determines object liveness based on reachability from roots. Reference cycles do not prevent reclamation; only reachable paths keep objects alive. Soft, weak, and phantom references alter how objects participate in reachability and reference processing, but do not replace clear ownership and cleanup. Combine heap dumps, GC logs, JFR, and lifecycle analysis to find reference edges that should be removed, rather than trying to force GC to run or looking only at object counts.
