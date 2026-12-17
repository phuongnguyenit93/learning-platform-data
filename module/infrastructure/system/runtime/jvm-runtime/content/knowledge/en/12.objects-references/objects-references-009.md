# Shallow Size, Retained Size, and Object Graph Size

When investigating Java memory, an object can look very small yet retain a huge amount of data behind it. For example, an `ArrayList` object contains only a few fields, yet an internal field can point to a large array, and that array can point to thousands of other objects. To understand which objects actually occupy memory and which objects are keeping memory alive, you must distinguish **shallow size**, **reachable object graph size**, and **retained size**.

- **Shallow size** is the size of an object itself, excluding the objects it references.
- **Reachable object graph size** is the sum of shallow sizes of unique objects reachable from a root object along the reference edges under consideration.
- **Retained size** is the sum of shallow sizes of that object and all objects reachable only through it; in heap analysis, this set is determined by dominator relationships.

These three numbers answer three different questions: how large is an individual object, how large is the entire graph it leads to, and if this object were no longer held, what memory would simultaneously lose reachability. Failing to distinguish them easily leads to wrong conclusions when hunting memory leaks or picking targets for optimization.

## 1. The object graph model

An object graph is a directed graph:

- Each node represents an object or array instance.
- Each edge represents a reference from a field or array element to another object.
- GC roots are the starting points the JVM/GC uses to determine which objects remain reachable.

Example:

~~~java
class Department {
    Employee manager;
    List<Employee> employees;
}

class Employee {
    String name;
    Department department;
}
~~~

A `Department` can reference a manager and an employee list; the list in turn references an internal array and Employees. Each Employee can reference back to the Department. The graph can therefore contain branches, shared nodes, and cycles.

~~~mermaid
flowchart TD
    R["GC root / static variable"] --> D["Department"]
    D --> M["Employee manager"]
    D --> L["List<Employee>"]
    L --> A["Object[] backing array"]
    A --> E1["Employee #1"]
    A --> E2["Employee #2"]
    E1 --> D
    E2 --> D
    M --> S["String name"]
~~~

GC does not need to count how many variables point to an object. With a tracing collector, what matters is whether a valid path still exists from GC roots to the object. A reference cycle with no path from a root can still be collected.

## 2. What is shallow size?

**Shallow size** is the amount of memory consumed by an object instance itself. It typically includes:

- The object header, holding runtime metadata such as mark/identity information and a reference to class metadata depending on the implementation.
- Instance fields stored in the object, including primitive fields and reference fields.
- Padding or alignment needed to satisfy the JVM's memory layout.

Shallow size does **not** add the size of objects pointed to by reference fields. If object A has a `name` field referencing String B, A's shallow size counts only the reference slot inside A; String B is counted separately.

~~~text
Object A
+-----------------------------+
| Object header               |
| int id                      |
| reference -> Object B       |
| padding / alignment         |
+-----------------------------+
          |
          +------------------------> Object B
                                    +----------------------+
                                    | String header        |
                                    | value / coder fields |
                                    +----------------------+
~~~

In this example:

- A's shallow size counts A's header, `id`, reference, and padding.
- B's shallow size counts B's header and fields.
- A's shallow size does not include B.

### 2.1. Shallow size of objects and arrays

Arrays are also objects. An array's shallow size typically includes:

- The object header.
- Array length information.
- Array elements.
- Padding/alignment if needed.

For primitive arrays, elements are primitive values. For reference arrays, each element is a reference slot; referenced objects are not part of the array's shallow size.

Example:

~~~java
int[] values = new int[100];
User[] users = new User[100];
~~~

The shallow size of `values` includes 100 int elements. The shallow size of `users` includes 100 reference slots, not the 100 User objects those elements may later point to.

### 2.2. What is excluded from shallow size

The shallow size of an instance does not add:

- Objects referenced by fields or array elements.
- Class metadata in Metaspace such as full method metadata and runtime constant pools.
- Native or off-heap memory managed by the object.
- Other objects reachable from the measured object.

For example, a `ByteBuffer.allocateDirect(16 * 1024 * 1024)` may have a small Java wrapper object while managing a large native memory region. The wrapper's shallow size does not reflect that 16 MiB native payload.

### 2.3. Shallow size is not a constant of a Java type

There is no fixed shallow size for `new User()` across all JVMs. Actual size depends on:

- JVM implementation and JDK version.
- 32-bit or 64-bit architecture.
- Compressed ordinary object pointers (compressed oops) and compressed class pointers.
- Object alignment and runtime options.
- Number, types, and order of fields after compiler/JVM layout.

Consequently, an example stating an object is 16, 24, or 32 bytes holds only in a specific environment. When measuring in practice, record the JDK, JVM flags, and tool used.

## 3. Reachable object graph size

In this lesson, **reachable object graph size** means the total shallow size of all unique objects reachable from a root object by following references within the analysis scope. When describing liveness under GC, strong references are considered by default; if a tool is configured to traverse weak/soft/phantom references as well, that must be stated because the resulting graph will differ.

Let `G(r)` be the set of objects reachable from root object `r`, including `r` itself; let `shallow(x)` be the shallow size of object `x`. Then:

~~~text
GraphSize(r) = sum(shallow(x) for each x in G(r))
~~~

Each object is counted once, even when multiple reference paths lead to it. If the graph contains cycles, traversal must mark visited objects to avoid infinite counting.

The term "object graph size" does not have a uniform metric definition across all JVM tools. Some tools use names such as graph footprint, total size, or reachable size. When reading reports, check which nodes and reference kinds the tool includes.

### 3.1. Object graph size includes shared objects

If A and B both reference C:

~~~mermaid
flowchart LR
    A["A"] --> C["C"]
    B["B"] --> C
~~~

The graph size from A includes A and C. The graph size from B includes B and C. If measuring a graph starting from a root containing both A and B, C is counted only once in that root's total.

This matters when using an object as a measurement entry point. Summing graph sizes of multiple individual roots can double-count objects shared across roots.

### 3.2. Graph size is not synonymous with retained size

An object may reach thousands of objects in its referenced graph, yet many of those objects may also be kept alive by other reference paths. If the root object disappears, shared objects remain reachable.

Thus, graph size describes the scope of objects reachable from a node; retained size describes the scope of nodes dominated by that node across the entire graph from GC roots.

## 4. What is retained size?

The **retained size** of object A is the sum of shallow sizes of:

1. A itself.
2. All objects in A's retained set, i.e., objects to which every path from GC roots must pass through A.

An object X **dominates** object Y if every path from any GC root to Y passes through X. If X is removed from the graph, objects dominated by X cease to be reachable from those roots.

~~~mermaid
flowchart TD
    R["GC roots"] --> A["Object A"]
    A --> B["Object B"]
    B --> C["Object C"]
    A --> D["Object D"]
    R --> E["Object E"]
    E --> C
~~~

In the diagram:

- A dominates B because the path from roots to B must pass through A.
- A dominates D because the path to D must pass through A.
- A does not dominate C because C also has a path from roots via E.
- A's retained set consists of A, B, and D; it excludes C.

Summing shallow sizes of those nodes:

~~~text
RetainedSize(A) = shallow(A) + shallow(B) + shallow(D)
~~~

Retained size is often more useful than shallow size when finding objects holding large regions of memory. A node with a small shallow size that dominates a large object tree can have a very large retained size.

### 4.1. Dominator tree

Because dominance forms a tree structure once immediate dominators are identified, heap analysis tools typically present a **dominator tree**. Each node in the tree is the immediate dominator of its direct child nodes; a node's retained set corresponds to that node and its descendants in the dominator tree.

~~~mermaid
flowchart TD
    R["GC root"] --> A["A"]
    A --> B["B"]
    A --> D["D"]
    R --> E["E"]
    R --> C["C"]
~~~

This is the simplified dominator tree for the object graph above. C can be reached via branch A/B or branch E, so it is not dominated by A, B, or E; in this diagram, C's immediate dominator is the root. Tools build the dominator tree from the entire graph, not just one visible branch.

### 4.2. Retained size is an estimate of reclaimable memory

If A ceases to be reachable and is collected, objects whose only paths pass through A can also become unreachable. The sum of their shallow sizes is reflected in retained size.

This is a helpful model for finding what keeps heap alive, yet it should not be interpreted as a promise that setting `A = null` will immediately make the JVM return that exact number of bytes to the operating system. GC may not have run yet; objects may be kept via weak/soft/finalization or other runtime mechanisms; heap regions and native memory also follow their own management policies.

## 5. Example calculating shallow, graph, and retained size

Suppose a snapshot has two independent GC root references pointing to A and B. Graph:

~~~mermaid
flowchart TD
    R1["GC root #1"] --> A["A<br/>32 B"]
    R2["GC root #2"] --> B["B<br/>24 B"]
    A --> C["C<br/>16 B"]
    B --> C
    A --> D["D<br/>40 B"]
~~~

Byte figures in this example are hypothetical data to illustrate calculations, not default Java object sizes.

| Object | Shallow size |
|---|---:|
| A | 32 B |
| B | 24 B |
| C | 16 B |
| D | 40 B |

### 5.1. Shallow size

A's shallow size is simply 32 B. It does not add C or D.

### 5.2. Reachable graph size

From A, you can reach A, C, and D:

~~~text
GraphSize(A) = 32 + 16 + 40 = 88 B
~~~

From B, you can reach B and C:

~~~text
GraphSize(B) = 24 + 16 = 40 B
~~~

The entire object graph reachable from both roots contains A, B, C, and D. C is counted once:

~~~text
GraphSize(R1, R2) = 32 + 24 + 16 + 40 = 112 B
~~~

### 5.3. Retained size

If A is gone, D has no other path from roots and is therefore dominated by A. C remains reachable through B. Hence:

~~~text
RetainedSize(A) = 32 + 40 = 72 B
~~~

If B is gone, C remains reachable through A. Hence:

~~~text
RetainedSize(B) = 24 B
~~~

C and D have their own retained sizes at least equal to their own shallow sizes in this example:

| Object | Shallow size | Reachable graph size from object | Retained size |
|---|---:|---:|---:|
| A | 32 B | 88 B | 72 B |
| B | 24 B | 40 B | 24 B |
| C | 16 B | 16 B | 16 B |
| D | 40 B | 40 B | 40 B |

Retained sizes of nodes must not be summed arbitrarily. D is counted in A's retained set and is also counted as itself in D's retained set. Therefore, summing retained sizes across all rows can exceed the global graph size.

## 6. Practical example: ArrayList retaining a large array

An `ArrayList` typically holds a reference to a backing array:

~~~java
List<Order> orders = new ArrayList<>();
for (int i = 0; i < 100_000; i++) {
    orders.add(new Order(i));
}
~~~

Conceptual graph:

~~~mermaid
flowchart TD
    R["GC root / orders variable"] --> L["ArrayList"]
    L --> A["Object[] elementData"]
    A --> O1["Order #1"]
    A --> O2["Order #2"]
    A --> O3["... Order #100000"]
~~~

- ArrayList's shallow size includes the header and fields of ArrayList itself.
- Backing array's shallow size includes header, length, and reference slots.
- Each Order has its own shallow size.
- Graph size from ArrayList includes the list, backing array, and Order objects reachable from the array, plus child objects if references continue further.
- Retained size of ArrayList can include the backing array and the Orders if all paths from GC roots to them pass through ArrayList.

If an Order is also retained by another cache, that Order may not belong to ArrayList's retained set. Removing the list from a registry would then not free the shared Order.

## 7. String example and shared objects

A String object can reference an array storing its content. In modern JDKs, Compact Strings can use a `byte[]` with a coder to represent Latin-1 or UTF-16 content. Exact details depend on the JDK.

~~~java
String a = new String("runtime");
String b = a;
~~~

`a` and `b` reference the same String object. The String's shallow size does not include the backing array; the graph size from the String can include the backing array. If the backing array is retained only by that String, it can belong to the String's retained set. If another object also references the backing array (in shareable structures), retained size reflects that sharing relationship.

Do not assume all Strings have the same shallow size or the same graph size. Length, coder, JDK, object alignment, and backing storage sharing can produce different results.

## 8. Why is retained size useful when hunting memory leaks?

Histograms often show which classes have many instances or large total shallow heap. Yet the class with the most instances is not necessarily the root cause of a memory leak.

For example:

- A cache manager object has a shallow size of only a few dozen bytes.
- The cache manager holds a map.
- The map holds many entries.
- Entries hold requests, responses, and large payloads.
- A static registry in the application keeps the cache manager alive for the process's lifetime.

The cache manager's shallow size may be tiny, while its retained size is huge because it dominates most of the cache graph. When hunting leaks, retained size helps pinpoint the node responsible for keeping many live objects.

A useful analysis workflow:

1. Find classes or objects growing abnormally.
2. Inspect shallow heap to know individual sizes.
3. Inspect retained heap and dominator tree to locate objects retaining most of the heap.
4. Use Path to GC Roots to see why that dominator remains reachable.
5. Check whether the reference path is valid per business lifecycle or is a leak.

Not every object with a large retained size is a leak. A bounded cache intentionally retaining data may be completely valid. A leak is when objects are held longer than needed or grow without expected bounds.

## 9. Measuring shallow size with Instrumentation

Java Instrumentation provides `Instrumentation.getObjectSize(Object)` to obtain an implementation-specific estimate of the memory occupied by an object. This API excludes referenced objects.

Minimal agent:

~~~java
import java.lang.instrument.Instrumentation;

public final class SizeAgent {
    private static volatile Instrumentation instrumentation;

    public static void premain(String args, Instrumentation inst) {
        instrumentation = inst;
    }

    public static long shallowSizeOf(Object object) {
        if (instrumentation == null) {
            throw new IllegalStateException("Agent has not been loaded");
        }
        return instrumentation.getObjectSize(object);
    }
}
~~~

The agent's manifest must declare:

~~~text
Premain-Class: SizeAgent
~~~

Run the application with the agent:

~~~bash
java -javaagent:size-agent.jar -jar app.jar
~~~

Then call `SizeAgent.shallowSizeOf(object)` in the application. The result is an implementation-specific shallow size estimate; it is not retained size and not a measurement of the full object graph.

Do not call this API continuously on a production application's hot path. Use it for controlled checks or dedicated profiling tools.

## 10. Measuring object layout and graph footprint with JOL

JOL (Java Object Layout) is a tool for observing object layout in a specific JVM. Two useful APIs:

- `ClassLayout`: inspects layout and size of a selected instance/array.
- `GraphLayout`: traverses the object graph reachable from one or more root objects and computes the footprint of the traversed objects.

Example:

~~~java
import org.openjdk.jol.info.ClassLayout;
import org.openjdk.jol.info.GraphLayout;

public class MeasureObjects {
    public static void main(String[] args) {
        Order order = new Order(42);

        System.out.println(
            ClassLayout.parseInstance(order).toPrintable()
        );

        GraphLayout graph = GraphLayout.parseInstance(order);
        System.out.println(graph.toFootprint());
        System.out.println("Graph total: " + graph.totalSize());
    }
}
~~~

`ClassLayout` displays the shallow layout of an instance. `GraphLayout` calculates the footprint of reachable objects according to JOL's traversal. Graph footprint is not equivalent to retained size: JOL does not determine an object's dominator set across the entire heap and GC roots as a heap dump analyzer does.

JOL results depend on the running JVM. Run in the exact JDK and configuration under study; do not take a measurement from a laptop and treat it as a fixed size across all environments.

## 11. Reading shallow heap and retained heap in Eclipse MAT

Eclipse Memory Analyzer (MAT) analyzes heap dumps and displays key columns:

- **Shallow Heap:** total shallow size of the selected object or group of objects.
- **Retained Heap:** amount of heap retained by the object or group per retained-set/dominator calculation.
- **Dominator Tree:** hierarchy of objects and the objects they dominate.
- **Path to GC Roots:** reference paths from GC roots to the selected object.
- **Histogram:** instance counts and total shallow heap by class.

### 11.1. Capturing a heap dump

On HotSpot, you can use:

~~~bash
jcmd <pid> GC.heap_dump ./application.hprof
~~~

Or use `jmap -dump` if supported by the tool and JDK version. Capturing a heap dump can cause pauses and produce large files; consider disk space, application load, and sensitive-data policies.

### 11.2. Workflow in MAT

1. Open the `.hprof` file.
2. View the Histogram to find classes with high instance counts or shallow heap.
3. Select a suspicious instance or group of objects.
4. View the Dominator Tree to identify which objects hold most of the heap.
5. Read Retained Heap to estimate the object region held by the dominator.
6. Select Path to GC Roots to find the static field, thread, cache, listener, or registry keeping the object alive.
7. Verify whether the reference paths match the business lifecycle.

For example, if a `ConcurrentHashMap` in a static registry dominates millions of business objects, the issue may lie in entry removal or cache TTL logic. If a `ThreadLocalMap` retains class loader/plugin objects, the issue may be failing to call `ThreadLocal.remove()` on long-lived worker threads.

### 11.3. Retained size of a group of objects

When selecting a group of objects, retained heap depends on how the tool groups items and computes dominators. It is not always equal to the sum of retained sizes of individual instances. Retained sets can overlap; a shared object is accounted for according to dominance across the whole heap graph.

When reporting, clarify whether you are stating the retained size of a single instance, a dominator subtree, or a group aggregated by MAT.

## 12. Special references and interpreting object graphs

Java has reference types with different semantics:

- Strong reference: ordinarily keeps an object reachable.
- Soft reference: collector may handle according to memory policy.
- Weak reference: does not keep the referent alive like a strong reference.
- Phantom reference: supports post-reachability tracking under corresponding rules.

When reading a heap dump, pay attention to whether the tool treats weak/soft/phantom reference edges as strong edges in graph calculations. For the question "is this object still alive under GC semantics?", do not assume every edge shown in a heap dump is equivalent to a strong reference.

Some tools let you choose how weak/soft references are treated when finding Paths to GC Roots. Note the analysis option used, especially when investigating SoftReference-based caches or WeakHashMap registries.

## 13. Heap object size does not cover all native memory

Shallow size and retained heap focus on objects on the Java heap. An object can manage resources living outside the heap:

- `ByteBuffer.allocateDirect()` manages direct/native memory.
- JNI wrapper objects can hold native allocations.
- Some libraries use memory-mapped files or native arenas.
- Threads have native stacks outside the Java heap.
- Metaspace stores class metadata outside the Java heap.

Example:

~~~java
ByteBuffer buffer = ByteBuffer.allocateDirect(64 * 1024 * 1024);
~~~

The shallow size of `buffer` is not 64 MiB. A heap dump can show the wrapper object and lifecycle-management objects for native memory, yet the native payload is not added to shallow heap or retained heap like a regular Java object.

When a heap dump does not explain RSS or process memory, inspect Native Memory Tracking (NMT) on HotSpot as well:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
jcmd <pid> VM.native_memory summary
~~~

NMT must be enabled at startup to track allocations; it is not a complete measurement of every memory region allocated by all native libraries. Combine JVM, OS, and appropriate native tools.

## 14. Factors that change measurement results

| Factor | Impact |
|---|---|
| JDK/JVM version | Headers, object layout, and String/collection representations can change. |
| Compressed oops | Alters reference width in certain HotSpot configurations. |
| Object alignment | Can cause objects to round up to matching boundaries. |
| Array length | Large arrays have large shallow size even before reference slots point to objects. |
| Shared references | Graph size may count a shared object once; retained size excludes an object if another path retains it. |
| Cycles | Graph traversal must mark visited objects; cycles do not keep objects alive if unreachable from roots. |
| Weak/soft references | Reachability and retained-set calculations depend on semantics and tool options. |
| Native/off-heap memory | Not fully reflected in shallow heap or retained heap. |
| Snapshot timing | Heap dumps represent a point-in-time state; workload and GC can alter numbers. |

When comparing two measurements, use the same JDK, JVM flags, workload, warm-up state, and heap dump method. If the environment changes, document it clearly because figures are no longer directly comparable.

## 15. Choosing metrics by question

| Question to answer | Appropriate metric/tool |
|---|---|
| How many bytes does one instance occupy? | Shallow size; JOL ClassLayout or MAT Shallow Heap |
| How many other objects does an object lead to and what is their total footprint? | Reachable graph size/graph footprint; JOL GraphLayout or heap graph traversal |
| Which object is retaining the most heap? | Retained size and Dominator Tree in MAT |
| Why is an object still alive? | Path to GC Roots |
| Which class has many instances? | Histogram |
| Where is native memory growing? | NMT and OS/native tools |
| Which allocations occur frequently in the workload? | JFR allocation events or profiler |

No single metric answers every question. A sound workflow often uses JFR to find allocation hotspots, heap dumps to inspect live objects, the dominator tree to locate retained heap regions, and Path to GC Roots to identify the cause.

## 16. Example investigating a cache holding large objects

Suppose an application has a cache:

~~~java
class ResponseCache {
    private final Map<String, Response> entries =
        new ConcurrentHashMap<>();

    void put(String key, Response response) {
        entries.put(key, response);
    }
}
~~~

A Response instance can hold:

- A String key.
- A byte array payload.
- A list of items.
- Other metadata objects.

A histogram may show that `byte[]` occupies a large share of shallow heap. Yet that alone does not reveal which cache is retaining those arrays.

Analysis:

1. Open the Dominator Tree and locate `ResponseCache` or the map's backing table.
2. Inspect the retained heap of the map/cache.
3. Open Path to GC Roots for a Response or large byte array.
4. Check whether cache entries have TTL, eviction, or invalidation.
5. Compare heap dumps after loading the cache and after the data's intended lifetime expires.

If the cache dominates the payloads and entry counts grow forever, the cause may be missing eviction. If payloads are also retained by in-flight requests or another registry, clearing the cache may not make the payloads disappear immediately.

## 17. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Shallow size includes objects referenced by fields | Shallow size counts only the current object; target objects are counted separately. |
| An object with small shallow size can be ignored | It can dominate a large graph and have a huge retained size. |
| Reachable graph size equals retained size | Graph size counts all reachable objects; retained size counts only objects dominated by the node. |
| Summing graph sizes of multiple roots never double-counts | Graphs can share objects; nodes must be deduplicated by identity. |
| Summing retained sizes of all nodes gives total heap | Retained sets can nest; summing double-counts. |
| Retained size is the bytes the OS reclaims immediately on setting null | It is a calculation on a heap graph snapshot, not a guarantee of GC timing or RSS drop. |
| Object size is fixed per class | JVM, JDK, alignment, and compressed references can alter layout. |
| Heap dumps reflect all native memory | Heap dumps mainly reflect the Java heap; native memory requires separate tools. |
| Every edge in a dump is a strong reference | Weak/soft/phantom references have distinct semantics; check how the tool handles them. |

## Takeaways

Shallow size measures the size of an object itself. Reachable object graph size sums the shallow sizes of unique objects reachable from a root. Retained size sums the shallow size of an object and the objects it dominates, meaning objects with no path from GC roots if that node were removed.

When hunting memory leaks, use shallow heap to see how large individual objects are, graph footprint to understand the scope of related objects, retained heap and the dominator tree to locate nodes holding the heap, and Path to GC Roots to pinpoint the reference paths. Cross-check heap dumps with JOL, Instrumentation, JFR, and Native Memory Tracking when needed; always record the JDK, JVM flags, snapshot timing, and how the tool treats references.
