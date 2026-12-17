# Object Reachability and GC Root Groups

## 1. How does the garbage collector determine which objects are alive?

Java manages object memory lifecycles using garbage collection (GC). Applications do not need to call `free()` for each object. Instead, the garbage collector determines which objects can still be used by the program through existing references.

An object is considered alive from the GC's perspective when it can be reached from a set of starting points that the JVM considers **GC roots**, by following references that have life-preserving semantics. If there is no longer an appropriate path from a root to the object, the object becomes eligible for reclamation.

Example:

```text
GC root
   |
   v
 Object A ------> Object B
   |
   v
 Object C

Object D ------> Object E
```

In the diagram, A, B, and C are reachable from the root. D and E have no path from the root, so they can be reclaimed even though D and E still reference each other.

Key point: **GC does not rely on whether an object is still held by a variable in source code; GC relies on the actual reference state that the runtime can determine.** A local variable may already have reached the end of its lifetime before a method finishes if the compiler knows it is no longer used. Conversely, an object can continue living after the method that created it has returned if another root still holds a reference path.

## 2. Reachability graph

The heap can be modeled as a directed graph:

- Each object is a node.
- Each reference from a field to another object is an edge.
- GC roots are starting points outside or at the boundary of heap management.
- A reachable object is a node that can be reached from a root according to the corresponding reachability rules.

```mermaid
flowchart TD
    R1[Thread stack root] --> A[RequestContext]
    A --> B[User]
    A --> C[ShoppingCart]
    C --> D[CartItem]
    R2[Static cache root] --> E[Configuration]
    F[Temporary object] --> G[Temporary child]
    H[Object X] --> I[Object Y]
    I --> H
```

In the figure, `RequestContext`, `User`, `ShoppingCart`, `CartItem`, and `Configuration` have paths from a root. `Temporary object` along with `Temporary child`, and the X–Y cycle, have no path from a root, so they can be reclaimed.

### 2.1. Reference cycles do not keep objects alive forever

Two objects can reference each other:

```java
class Node {
    Node next;
}

Node first = new Node();
Node second = new Node();
first.next = second;
second.next = first;

first = null;
second = null;
```

After the external references are dropped, the two objects form a cycle but no longer have a path from any GC root. A tracing garbage collector can determine that both are unreachable and reclaim them.

This differs from pure reference counting: merely counting the number of references pointing to an object may fail to reclaim a cycle without additional mechanisms. The JVM's tracing GC is based on reachability from roots and therefore handles rootless cycles.

### 2.2. Unreachable does not mean reclaimed immediately

When an object is no longer reachable under the applicable rules, it becomes a candidate for reclamation. When the memory region is actually reclaimed depends on the collector, GC cycle, reference types, finalization, and runtime policy.

Applications must not rely on when GC runs to perform external resource cleanup such as closing files, sockets, or transactions. Use `try-with-resources`, `close()`, or an appropriate lifecycle management mechanism.

## 3. What is a GC root?

A **GC root** is a reference or a location holding a reference that the garbage collector uses as a starting point when determining live objects. A GC root is not necessarily a regular Java object. It can be a slot on a stack or in a register, a handle managed by JNI/JVM, or a reference in a runtime structure.

GC roots are commonly grouped into several conceptual categories:

1. References in thread stacks and execution state.
2. JNI local/global references and native handles managed by the JVM.
3. References related to classes, class loaders, and static state.
4. Objects held by monitors or synchronization/runtime structures.
5. VM internal roots, handles, and other runtime structures.
6. References in compiled code and metadata that GC needs to scan via oop maps.

The exact list and classification depend on the JVM implementation, collector, and version. The JVM Specification does not require every implementation to use the exact same names or GC root structures as HotSpot.

## 4. Roots from Java threads: stack, registers, and frames

A Java thread can hold references to objects during execution:

- Method local variables.
- Method parameters.
- Bytecode frame operand stack.
- Temporary references held by the interpreter or JIT.
- State of active frames and related frames.

Example:

```java
void handleRequest() {
    Request request = new Request();
    User user = loadUser(request.userId());
    process(request, user);
}
```

While `handleRequest()` is running, `request` and `user` may be held by the thread's frame. GC needs to know where live references reside so it does not reclaim objects still in use.

### 4.1. Not every local variable in source code is a root for the entire method

A variable's lexical scope is not identical to the actual lifetime of the reference. Example:

```java
void example() {
    Object value = new Object();
    use(value);

    // After the last use, value may no longer be a live reference.
    doOtherWork();
}
```

After its last use, the compiler can determine that `value` is no longer needed, even though the variable is still within the enclosing braces. The JIT may drop the reference from live state at an appropriate safepoint. Therefore, you should not assume an object always stays alive until the end of a block or method.

### 4.2. Registers and oop maps

In JIT-compiled code, references may reside in CPU registers instead of stack memory. When GC needs to pause or coordinate threads at a safepoint, the compiler provides metadata such as an **oop map** so the JVM knows which registers or stack slots hold valid object references at that machine-code location.

Oop maps are critical: the collector cannot treat every numeric value in a register as an object address. It must know precisely which slots hold references in order to scan them and, for moving collectors, update the references when needed.

## 5. Roots from active threads and synchronization state

Active threads are a major source of roots because they hold stacks, frames, monitors, and execution state. A thread can retain objects via:

- Live local variables or parameters.
- Object monitors owned by the thread.
- Thread context class loader.
- `ThreadLocal` map.
- Executing tasks or callbacks.

`ThreadLocal` example:

```java
private static final ThreadLocal<RequestContext> CONTEXT =
        new ThreadLocal<>();

void handle(Request request) {
    CONTEXT.set(new RequestContext(request));
    try {
        processRequest();
    } finally {
        CONTEXT.remove();
    }
}
```

The retention path can look like:

```text
Active thread GC root
   -> Thread object / thread state
      -> ThreadLocalMap
         -> Entry
            -> RequestContext
```

If a thread pool keeps platform threads alive for a long time and code forgets to call `remove()`, the `ThreadLocal` value can remain reachable through that thread after the request completes. With virtual threads, each task usually has its own thread that terminates with the task, but large values still consume memory for the virtual thread's lifetime; `ThreadLocal` should not be used as an unbounded heavy cache.

A thread context class loader can also retain an application or plugin class loader. If a long-lived thread keeps holding an old context class loader after a redeploy, the associated classes and objects may fail to unload.

## 6. Roots from JNI and native code

Native code may need to retain Java objects across multiple JNI calls. The JVM provides JNI reference types to manage that lifecycle.

### 6.1. JNI local reference

A local reference is generally valid only within the scope of the current native method invocation and corresponding thread. The JVM tracks local references so objects are not reclaimed while native code is still using them. When the native frame exits, local references belonging to that frame are freed according to JNI rules.

If native code creates many local references inside a long loop, local references must be managed appropriately, such as using `DeleteLocalRef()` or local frame APIs when needed.

### 6.2. JNI global reference

A global reference keeps an object alive until native code calls `DeleteGlobalRef()`. Forgetting to delete a global reference is a possible cause of objects persisting longer than expected.

Illustrative C/JNI example:

```c
// Retain the object across multiple native method invocations.
jobject globalRef = (*env)->NewGlobalRef(env, object);

// ... use globalRef as long as needed ...

(*env)->DeleteGlobalRef(env, globalRef);
```

This snippet illustrates reference lifecycle; production code must handle errors, proper thread/`JNIEnv` context, and synchronization when sharing global references.

### 6.3. JNI weak global reference

A weak global reference does not keep an object alive the way a strong global reference does. The JVM can clear the weak reference when the object is no longer reachable under weak-reference processing rules. Native code must check the reference before using it and release it with `DeleteWeakGlobalRef()` when no longer needed.

### 6.4. Raw native pointers are not automatically GC roots

Do not assume that an object address stored in an arbitrary C/C++ variable will automatically keep a Java object alive. Native code must use JNI references/handles or JVM-supported APIs to maintain reachability properly. Holding an unmanaged raw pointer can lead to use-after-free or accessing invalid data, especially with collectors that move objects.

## 7. Roots from classes, class loaders, and static state

`static` fields are a common source of object retention:

```java
class ApplicationCache {
    static final Map<String, UserSession> SESSIONS = new HashMap<>();
}
```

If `SESSIONS` holds a `UserSession`, that object can be reachable via the class mirror and class/class-loader structures maintained by the JVM. An uncleaned static cache can keep objects alive even after requests have finished.

Conceptual reference path:

```text
GC root / class-loader data
   -> ClassLoader or Class mirror
      -> static field SESSIONS
         -> Map
            -> UserSession
```

Static storage implementation details vary by JVM. In HotSpot, static fields are associated with the class mirror (`java.lang.Class`) and class loader data structures; how the collector identifies roots may include related runtime structures.

### 7.1. A class loader can retain an entire group of objects

A class loader is not only tied to class metadata. It can also be a link in the object graph:

- A class loader retains its defined classes.
- Class mirrors retain static field values.
- Static caches can hold services, listeners, callbacks, or business objects.
- Threads or global registries can retain the class loader.

If a plugin class loader remains reachable from a root, the classes defined by that loader and the objects they hold can stay alive. This is a common cause of class-loader leaks after redeploy.

## 8. Roots from VM internals, handles, and runtime structures

Beyond references visible to the application, the JVM has many internal structures that must keep objects alive during execution. For example:

- VM handles used in the interpreter, runtime stubs, or native transitions.
- Temporary references during exception handling, reflection, or class loading.
- Objects held by monitors or the monitor subsystem.
- References in collector runtime structures or JVM services.
- Certain objects kept directly or indirectly by compiled code.

These roots are generally not managed directly by the application. However, when a heap dump shows a retention path labeled `JNI Global`, `System Class`, `Thread`, `Monitor Used`, or another internal root type, interpret it according to the JVM and tool in use.

Do not hard-code GC root group names from a heap analysis tool into application logic. Label names can differ across Eclipse MAT, VisualVM, JProfiler, YourKit, and HotSpot versions.

## 9. Compiled code, code cache, and references used by the JIT

The JIT compiles bytecode into machine code. Compiled code may embed constants or metadata related to objects/classes and must provide oop maps so the collector can locate live references in registers or stack frames.

When GC occurs:

- The JVM coordinates threads at safepoints or uses a collector-appropriate protocol.
- Oop maps indicate where references are located in compiled frames.
- The collector scans root references and updates them if objects are moved.
- The runtime preserves consistency between compiled code, frames, and the object graph.

The code cache should not be understood as a region where every byte is a GC root. Only references and metadata recognized and managed by the runtime according to specific rules participate in root scanning. Detailed classification is implementation-specific.

## 10. Reachability levels and Java reference types

In Java, reachability has multiple levels. They affect how objects are retained and when references can be cleared.

| Reachability/Reference Type | General Meaning | Behavior When Processed by GC |
|---|---|---|
| Strongly reachable | Has a path from a root through normal strong references | Not reclaimed as an unreachable object |
| Softly reachable | Not strongly reachable, but reachable via `SoftReference` | JVM may keep or clear soft references depending on memory pressure and policy |
| Weakly reachable | Not strongly/softly reachable, and reachable via a weak reference | Weak reference is processed/cleared according to weak-reference processing rules |
| Phantom reachable | No longer strongly/softly/weakly reachable and tracked by a phantom reference | Can be enqueued to support cleanup after the object reaches phantom-reachable state |
| Unreachable | No remaining path from roots under the relevant reachability rules | Can be reclaimed when GC processes appropriately |

### 10.1. Strong reference

Every normal reference assignment creates a strong reference:

```java
User user = new User();
cache.put("current", user);
```

If `cache` remains reachable from a root and the entry still exists, `user` is also reachable. Setting the local variable `user = null` does not make the object unreachable if `cache` still holds a reference.

### 10.2. SoftReference

`SoftReference` allows GC to consider keeping an object until memory pressure occurs. This is not a guarantee that a cache will be retained until a specific time. Applications should not rely on soft references to guarantee cache hits or precisely control footprint.

```java
SoftReference<byte[]> reference =
        new SoftReference<>(new byte[1024 * 1024]);

byte[] value = reference.get();
if (value == null) {
    value = reloadData();
}
```

Code must always accept `get()` returning `null`. For production caches, it is usually better to use a bounded cache with explicit capacity/TTL and eviction policies.

### 10.3. WeakReference

A weak reference does not keep an object alive. When an object is only weakly reachable, GC can clear the weak reference and enqueue the `Reference` into a `ReferenceQueue` if registered.

```java
ReferenceQueue<Metadata> queue = new ReferenceQueue<>();
WeakReference<Metadata> ref =
        new WeakReference<>(new Metadata(), queue);

Metadata value = ref.get();
if (value == null) {
    // The object is no longer kept by any strong/soft path.
}
```

In this example, if no other strong reference keeps `Metadata` alive, the object can be reclaimed. Weak references should not be used to retain objects that code requires to stay present.

### 10.4. PhantomReference and cleanup

`PhantomReference` allows tracking when an object has reached the phantom-reachable state. Calling `get()` on a phantom reference always returns `null`; applications use a `ReferenceQueue` to know the reference has been enqueued and perform cleanup as designed.

For native resources, `Cleaner` can provide fallback cleanup. However, cleanup timing is non-deterministic and does not replace explicitly closing resources with `close()` or try-with-resources.

### 10.5. Finalization

Finalization previously allowed objects with `finalize()` to undergo special handling before reclamation, and objects could resurrect themselves by publishing `this` to a root. This mechanism has non-deterministic timing, can delay GC, and has been deprecated for removal. New resource lifecycles should not be designed around finalizers.

## 11. Retention paths that commonly cause memory leaks

Memory leaks in Java usually happen not because GC fails to collect unreachable objects, but because objects remain reachable through reference paths the application no longer needs.

### 11.1. Uncleaned static collections

```java
class SessionRegistry {
    static final Map<String, Session> SESSIONS = new HashMap<>();

    static void register(String id, Session session) {
        SESSIONS.put(id, session);
    }
}
```

If sessions are not removed when users log out or expire, the static map can retain the sessions and the entire object graph they reference.

### 11.2. ThreadLocal on long-lived thread pools

Thread pools reuse platform threads. `ThreadLocal` values can remain retained across multiple tasks if not cleared properly:

```java
private static final ThreadLocal<byte[]> BUFFER = new ThreadLocal<>();

void process() {
    try {
        BUFFER.set(new byte[8 * 1024 * 1024]);
        doWork();
    } finally {
        BUFFER.remove();
    }
}
```

Failing to call `remove()` promptly can keep large buffers reachable through a long-lived thread. In `ThreadLocalMap`, keys are weak references, but values do not automatically become weak along with the keys; stale entries can retain values until the map is cleaned up.

### 11.3. Unregistered listeners, callbacks, and uncancelled schedulers

A global registry holding listeners can retain an entire component, context, and class loader of an application that has already stopped. Whenever registering a listener, timer, or callback, provide a corresponding unregister/cancel path.

### 11.4. Old class loaders after redeploy

A long-lived thread holding an old context class loader; a static registry holding a class or proxy; or a JNI global reference holding an object from an undeployed application. These paths can prevent class loaders and metadata from being unloaded.

### 11.5. Unbounded queues

Queues hold every submitted task that has not yet been processed. If producer throughput exceeds consumer throughput for an extended period, the queue becomes a strong retention path to task payloads and object graphs. This can be retention due to missing backpressure rather than a GC bug.

## 12. Distinguishing live objects from objects holding large retained heap

A reachable object is not necessarily the main cause of memory pressure. What matters is how many other objects it keeps alive.

- **Shallow size:** the size of the object itself, excluding objects it references.
- **Retained size:** the amount of memory that could be freed if that object and all objects reachable only through it became unreachable.
- **Dominator:** object A dominates object B if every path from GC roots to B must pass through A.

For example, a `HashMap` has a small shallow size, but it can retain millions of entries and payloads, resulting in a very large retained size. When analyzing memory leaks, retained size and the dominator tree are usually more useful than sorting solely by shallow size.

## 13. Finding GC root paths with heap dumps

A heap dump shows objects alive at the time of capture and the reference paths retaining them.

### 13.1. Creating a heap dump with `jcmd`

```bash
jcmd -l
jcmd 24680 GC.heap_dump /tmp/app-heap.hprof
```

Replace `24680` with the actual PID. Taking a heap dump can cause a pause, consume disk space, and generate significant I/O load. Choose an appropriate capture time and protect the file because heap dumps may contain sensitive user data.

### 13.2. Using Eclipse MAT

In Eclipse Memory Analyzer Tool (MAT):

1. Open the `.hprof` file.
2. Check the Histogram to find classes with high instance counts or large total shallow size.
3. Select a suspicious object and use **Path to GC Roots**.
4. Exclude weak/soft references in the query when looking for strong retention paths.
5. Open the Dominator Tree to see which objects hold large retained heap.
6. Trace the root path back to a Thread, static field, JNI global reference, class loader, or runtime structure.

When reading a path, ask: "Is this retention path still needed according to the business lifecycle?" A root path that is valid from the JVM's perspective can still be an application leak if a cache, listener, or task is never released.

### 13.3. Histograms do not replace root paths

You can obtain a histogram directly:

```bash
jcmd 24680 GC.class_histogram
```

A histogram shows which classes have many instances or occupy large shallow bytes. It does not explain which root is retaining the objects. To find the cause of retention, you need a heap dump and path-to-GC-roots analysis.

## 14. Reading GC logs and root scanning

On JDK 9 and later, unified logging allows viewing GC phases:

```bash
java -Xlog:gc*,gc+phases=debug:file=gc.log:time,uptime,level,tags -jar app.jar
```

Logs can show the duration of root scanning or reference processing phases depending on the collector and log level. Phase names, tags, and granularity vary across G1, ZGC, Shenandoah, and other collectors. Do not assume every collector produces the exact same "scan roots" log line.

GC logs help answer:

- How much time is spent on root scanning or related phases?
- Which GC events involve pauses and how long do those pauses last?
- How does heap occupancy change before and after GC?
- Are there notable signs of reference processing or class unloading?

GC logs do not necessarily reveal which specific object is retained by which specific root. To identify concrete root paths, use a heap dump analyzer.

## 15. Investigation workflow when objects are not reclaimed

1. **Confirm the symptom:** examine post-GC heap usage, allocation rate, and upward trends across multiple cycles.
2. **Capture a histogram:** identify classes with abnormally growing counts or sizes.
3. **Take a heap dump:** choose an appropriate time and safeguard the dump data.
4. **Find root paths:** use MAT or a profiler to trace strong reference paths from GC roots to the objects.
5. **Evaluate lifecycle:** determine whether the root is legitimate and still needs to retain the objects.
6. **Check retained size/dominators:** locate the parent object or registry retaining the most data.
7. **Inspect root groups:** thread stack/`ThreadLocal`, static cache, class loader, JNI global ref, monitor, or VM handle.
8. **Fix the retention path:** remove `ThreadLocal`, unregister listeners, clear caches, cancel tasks, close resources, or delete JNI global references promptly.
9. **Reproduce and re-measure:** compare heap histogram, retained heap, and GC behavior after the change.

Do not simply increase `-Xmx` when objects are still held by an unnecessary root. Increasing the heap may delay an OOME, but it does not fix the cause of retention.

## 16. Common misconceptions

| Misconception | Correct Understanding |
|---|---|
| Objects are GC'd immediately when they go out of scope | GC relies on actual reachability, not lexical braces alone |
| Cyclic references between objects can never be reclaimed | If a cycle has no path from a root, tracing GC can reclaim the entire cycle |
| Unreachable objects are reclaimed instantaneously | They are only eligible; actual reclamation timing is decided by the collector |
| Every local variable is a root until the end of the method | The compiler can determine a reference is no longer live after its last use |
| Every value in a register is an object reference | Oop maps identify the exact slots holding references in compiled frames |
| Raw native pointers always keep Java objects alive | Native code requires properly managed JNI references/handles |
| WeakReference guarantees the object exists until `get()` is called | GC can clear weak references at any time according to reference rules |
| Static fields are always standalone roots | Static values are retained via class/class-mirror/class-loader runtime structures |
| Because ThreadLocal keys are weak, values are automatically weak too | Values can still be retained by the `ThreadLocalMap` of a long-lived thread |
| Histograms show who retains the objects | Histograms only summarize classes, counts, and sizes; root paths are needed to find retainers |
| All GC roots have the exact same list on every JVM | Root categories and detailed labels depend on implementation/collector/tool |

## 17. Self-check questions

1. How does a reachability graph represent objects and references?
2. How does a GC root differ from an ordinary object on the heap?
3. Why can a reference cycle with no path from any root still be reclaimed?
4. Distinguish lexical variable scope lifetime from compiler-determined liveness.
5. How do oop maps help the collector locate references in registers and compiled frames?
6. Name the common GC root groups in HotSpot.
7. How do JNI local, global, and weak global references differ?
8. Why can static caches or `ThreadLocal` cause memory leaks?
9. How can class loaders and context class loaders retain object graphs?
10. How do strong, soft, weak, and phantom reachability differ?
11. What do shallow size, retained size, and dominators mean in heap analysis?
12. Why is a histogram alone insufficient to conclude why objects are not reclaimed?

## 18. Key takeaways

GC determines live objects by traversing references from GC roots. Roots typically come from thread stacks/registers, JNI references, class/static state, monitors, VM handles, and compiled runtime state; the exact set depends on the JVM and collector. Objects with no path from a root can be reclaimed, even if they belong to a reference cycle. When objects persist longer than expected, find root paths and retained sizes with a heap dump analyzer, then inspect `ThreadLocal`, static caches, listeners, tasks, class loaders, and JNI global references. Histograms and GC logs help guide the investigation, but root paths pinpoint the retaining structure.
