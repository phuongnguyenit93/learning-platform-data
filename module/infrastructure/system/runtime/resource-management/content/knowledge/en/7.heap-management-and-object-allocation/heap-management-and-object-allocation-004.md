# Object graph sizing and retained size

## Objectives

When a JVM heap grows, knowing which class has many instances is only the first step. An object may be small yet hold a reference to a large array, a cache, or an entire object graph. Conversely, an object may be able to reach many other objects through references without being the sole component keeping them alive. To find where memory is actually being held, one must understand object graph structure and distinguish direct size from retained memory.

In the runtime resource management module, the heap is the memory region containing objects and arrays created by the application. How objects reference one another determines garbage collector reclaimability, live set scale, and memory leak risk. After this lesson, learners can:

- Model an object graph from GC roots.
- Distinguish shallow size, reachable graph size, and retained size.
- Explain the dominator tree and the role of shared reference paths.
- Estimate object/collection sizes using JVM layout and the JOL tool.
- Collect heap dumps and analyze retained heap using Eclipse Memory Analyzer (MAT).
- Find reference paths keeping objects alive and verify leak hypotheses.

## 1. How is an object graph formed?

In Java, objects can reference other objects via fields, array elements, collections, or internal library structures. The set of objects and these reference relationships form an **object graph**.

It can be represented as:

- **Node:** a specific object or array in the heap.
- **Edge:** a reference from one node to another.
- **Root:** a reference originating from an area the garbage collector treats as a source of liveness, such as a thread stack, static field, or JNI handle.

Example:

~~~text
GC Root
  |
  v
ApplicationContext
  |
  +----> UserCache
  |         |
  |         +----> User A
  |         |        |
  |         |        +----> Profile A
  |         |
  |         +----> User B
  |                  |
  |                  +----> Profile B
  |
  +----> SharedConfig
~~~

The garbage collector determines object liveness based on reachability from GC roots according to JVM reachability rules. Objects that are no longer reachable can be reclaimed in an appropriate GC cycle. A Java variable leaving a block does not automatically mean the object has lost all references; the object may still be held by a field, collection, callback, thread, or another root.

### Types of references starting from roots

Common reference sources include:

- Local variables or parameters still held in the stack frame of a running thread.
- Static fields of classes still kept alive by their corresponding class loader.
- Active threads and thread-associated objects.
- JNI global references or handles managed by native code.
- Certain internal JVM and class loader structures.

The exact list and representation of roots depend on the JVM and the heap dump tool. During analysis, use the GC root information provided by MAT or an equivalent tool, then trace back to application components you can control.

### Object graphs can have cycles

Two objects can reference each other:

~~~text
A ----> B
^       |
|       v
+-------+
~~~

Reference cycles alone do not make objects live forever. If there is no path from any GC root to the cycle, the entire group of objects can still be reclaimed. Therefore, counting references or finding cycles is not enough to conclude a memory leak; reachability from roots must be checked.

## 2. Three size concepts to distinguish

When reading heap reports, the following three concepts answer three different questions.

| Concept | Meaning | Question answered |
| --- | --- | --- |
| Shallow size | Direct memory of the object or array itself | How many bytes does this object itself occupy? |
| Reachable graph size | Sum of shallow sizes of distinct objects reachable from the root object | If traversing references from this object, how many total bytes can be reached? |
| Retained size | Total memory of the object and objects exclusively kept alive by it under dominator relations | If this object became unreachable, how many bytes would become unreachable in the current graph? |

Tools may use slightly different terminology and presentation. When comparing results, verify the exact column or measurement the tool displays.

## 3. Shallow size: direct size of an object

**Shallow size** is the size of the object at its own location in the heap. It includes the object header, instance fields, and any padding required by JVM layout rules. For an array, shallow size includes the array header and the storage for its elements.

Shallow size does not add the size of other objects referenced via fields. For example, an ArrayList only holds fields such as size and a reference to its backing array. The sizes of the array's elements and the objects those elements reference are not part of the ArrayList's shallow size.

### Why does size depend on the JVM?

Actual object size depends on:

- Process architecture, typically 32-bit or 64-bit.
- Object header and class pointer size.
- Compressed ordinary object pointers (compressed oops) and compressed class pointers if used by the JVM.
- Field data types, field ordering, and alignment.
- Object alignment and layout rules of the JVM version.
- Array type and element count.

On a 64-bit JVM, object references may be compressed to use fewer bytes in certain configurations. Do not assume every reference is always 4 bytes or 8 bytes. Likewise, do not deduce object size simply by adding up field types in source code because headers and padding also apply.

### Example with String

A String may hold a char or byte data array depending on the JDK version and implementation. A String's shallow size does not include the referenced data array. If you need to calculate how much memory a String retains, consider the String, its backing array, and any other objects retained by it.

### Example with ArrayList

An ArrayList contains a reference to a backing array and several size-management fields. The shallow size of an ArrayList does not equal the total size of its elements.

~~~text
ArrayList
  |
  v
Object[] backing array
  |       |       |
  v       v       v
Item A  Item B  Item C
~~~

The reachable graph size from the ArrayList may include the ArrayList, the backing array, and all element objects reachable from those elements. Retained size, however, depends on whether those objects are also referenced from elsewhere.

## 4. Reachable graph size: total reachable objects

Reachable graph size is the sum of shallow sizes of unique objects reachable from a starting object along references traversed by the tool. Each object identity is counted only once in a single traversal, even when multiple reference paths point to the same object.

Example:

~~~text
Root A
  |
  v
Object X ------> SharedConfig <------ Object Y
~~~

From Root A, traversal can see Object X and SharedConfig. From Root B holding Object Y, traversal can also see SharedConfig. When computed per graph separately, SharedConfig appears in both results; adding the two results together would double-count the same object.

Reachable graph size is useful for understanding the scope of data an object can access. However, it does not answer whether that object is the sole owner keeping the downstream objects alive. Therefore, do not use reachable graph size in place of retained size when hunting for causes of heap retention.

## 5. Retained size and retained set

The **retained set** of an object is the set of objects that would lose reachability if that object were no longer held, given the object graph and GC roots of the analyzed heap dump. **Retained size** is the sum of shallow sizes of the objects in this set.

An object with a large retained size is often an important candidate to investigate because it holds a large amount of memory. However, a large retained size does not automatically prove a leak. Bounded caches, registries, or active session data may intentionally hold large amounts of memory.

### Example of exclusively retained objects

~~~text
GC Root
  |
  v
ReportCache
  |
  v
Report
  |
  v
byte[20 MB]
~~~

If there is no other reference path from any root to Report or the byte array, ReportCache can dominate Report and the byte array. When ReportCache becomes unreachable, the downstream objects also lose reachability. The retained size of ReportCache can approximate the total size of the entire group, including the cache itself.

### Example of a shared object

~~~text
GC Root 1             GC Root 2
   |                     |
   v                     v
User A                User B
   |                     |
   +-------> SharedConfig <-------+
~~~

User A can reach SharedConfig, but User B can also reach that object. If User A is dropped, SharedConfig remains reachable through User B. Therefore, SharedConfig is not in User A's exclusive retained set.

This is a key distinction between reachable and retained: an object may be able to see lots of data while exclusively keeping only a subset of it alive.

## 6. Dominator tree: understanding who keeps whom alive

In a directed graph starting from GC roots, object A **dominates** object B if every path from any GC root to B must pass through A. If A becomes unreachable, B also has no path from any root and will lose reachability.

A dominator tree represents this relationship as a tree so analysis tools can compute retained sets and retained sizes. Each node has an immediate dominator, which is the closest node dominating it.

~~~text
GC Root
  |
  v
ApplicationContext
  |
  +----> UserCache
  |         |
  |         +----> User A
  |         |        |
  |         |        +----> Profile A
  |         |
  |         +----> User B
  |
  +----> SharedConfig
~~~

This is an illustrative reference graph; the dominator tree is computed by the tool from all actual paths. If an object has reference paths from multiple branches, it may not be dominated by an object on a single branch.

### Reading a dominator tree

When opening the dominator tree in MAT:

1. Sort by retained heap descending to find nodes retaining the most memory.
2. Expand large nodes to inspect child object groups they dominate.
3. Check classes, instance counts, and shallow heap to understand what types of objects consume memory.
4. Use paths to GC roots to find the application component holding the node.
5. Cross-check against business requirements: are the objects still needed or expired?

The retained size of a parent node normally includes the retained sets of its child nodes in the dominator tree. Do not add a parent's retained size to a child's retained size to compute total heap, as that will double-count.

### Dominator is not synonymous with business owner

Dominator is a mathematical relationship on the object graph at the time of the heap dump. It does not by itself tell which class is the owner by application design. A static field or thread local may dominate an object even though in business terms a cache or request context is what needs fixing. Follow the reference paths and understand the code that creates, updates, and clears references.

## 7. Estimating object layout with JOL

Java Object Layout (JOL) is a tool for inspecting object layout and footprint on a running JVM. JOL is useful when checking assumptions about headers, fields, alignment, and collection sizes.

Add the JOL Core dependency according to the project's build system, then use:

~~~java
import org.openjdk.jol.info.ClassLayout;
import org.openjdk.jol.info.GraphLayout;

public class ObjectSizeExample {
    public static void main(String[] args) {
        String value = new String("runtime");

        System.out.println(
            ClassLayout.parseInstance(value).toPrintable()
        );

        System.out.println(
            GraphLayout.parseInstance(value).toFootprint()
        );

        System.out.println(
            "Reachable bytes = "
                + GraphLayout.parseInstance(value).totalSize()
        );
    }
}
~~~

The measurements have different meanings:

- ClassLayout.parseInstance(value) prints the layout and shallow size of that instance.
- GraphLayout.parseInstance(value) traverses the object graph reachable from the root object and summarizes its footprint.
- totalSize() is the total size of unique objects in the traversed graph, not retained size.

JOL does not replace heap dumps and dominator analysis. An object graph may contain objects shared across multiple roots; JOL does not isolate the retained set the way MAT does.

### Measuring collections

Example:

~~~java
List<String> names = new ArrayList<String>();
names.add("alpha");
names.add("beta");
names.add("gamma");

System.out.println(
    ClassLayout.parseInstance(names).toPrintable()
);
System.out.println(
    GraphLayout.parseInstance(names).toFootprint()
);
~~~

Results depend on JDK, backing array size, element count, and shared references. A String literal may be interned and shared; graph measurements may see objects that already existed outside the list scope. Use test objects created in a controlled manner if you want to isolate the cost of a data structure.

### When to use JOL?

- Checking the shallow size of a class or array.
- Comparing layouts across JDK versions or JVM configurations.
- Estimating the cost of a collection with specific capacity and element count.
- Verifying the impact of compressed oops and object alignment.

JOL typically requires permissions or ability to attach/read layout matching the JVM. Results describe the measured environment; do not treat a number from a laptop as a constant for every production JVM.

## 8. Collecting a heap dump with jcmd

A heap dump is a snapshot of objects in the heap at a point in time. It is the primary input for retained heap and dominator analysis.

Before collecting, identify the exact PID and a JDK that can attach:

~~~bash
jcmd -l
~~~

Check the command help on the exact JDK:

~~~bash
jcmd <pid> help GC.heap_dump
~~~

Then create the heap dump:

~~~bash
jcmd <pid> GC.heap_dump C:\temp\runtime-heap.hprof
~~~

The path is just an example for Windows; on Linux or macOS, use a valid writable path. Option syntax may vary by JDK, so rely on the help output you checked.

Generating a heap dump can cause a significant pause, trigger garbage collection depending on options, and produce a very large file. Collect dumps in an appropriate operational window, ensure sufficient disk space, and avoid continuous captures on latency-sensitive systems. If the application runs in a container, the file is usually written to the container filesystem or a mounted volume; verify the storage location and capacity limits.

### Heap dumps can contain sensitive data

Heap dumps can contain tokens, passwords, personal data, request payloads, key material, or other internal information still residing in the heap. Store them in locations with appropriate access permissions, encrypt when needed, share only with authorized personnel, and follow retention limits. Do not upload production heap dumps to external services without approval.

### Class histogram does not replace a heap dump

A per-class histogram can be captured:

~~~bash
jcmd <pid> GC.class_histogram
~~~

A histogram typically shows instance counts and shallow bytes per class. It is useful for spotting classes with large counts or total shallow size. However, a histogram does not show reference paths retaining objects and does not compute retained size per instance. Use it for initial scoping, then capture a heap dump when object graph analysis is required.

Heap inspection commands can impact the application, especially when the heap is large or many objects must be traversed. Check JDK documentation and assess impact before running them in production.

## 9. Analyzing heap dumps with Eclipse MAT

Eclipse Memory Analyzer (MAT) can open HPROF-format heap dumps and provides views such as Histogram, Dominator Tree, Top Consumers, and Paths to GC Roots.

Recommended analysis workflow:

1. Open the HPROF file in MAT and wait for indexing to finish.
2. Review the heap overview, object count, and class histogram.
3. Open the Dominator Tree and sort by Retained Heap.
4. Select a node with a large retained size and inspect its retained set.
5. Open Paths to GC Roots to find the reference path holding the node.
6. Inspect the root type and the chain of fields leading to the object.
7. Cross-reference with code, lifecycle, and business requirements.
8. Compare heap dumps at different times or after equivalent load cycles.

### Histogram

The Histogram groups objects by class and typically shows:

- Class name.
- Instance count.
- Shallow heap or total shallow size.
- Retained heap, if the tool is computing and displaying that column in the corresponding view.

A class with millions of small instances can consume a lot of heap. A class with only a few instances where each instance holds a large array can also be the main culprit. Inspect both counts and retained heap, rather than picking only the class with the highest instance count.

### Dominator Tree

The Dominator Tree shows which objects or object groups dominate most of the heap. Sort by retained heap descending to find nodes retaining the most memory.

Questions to ask:

- Is the large node a cache, session, queue, listener, or business object?
- Are there large arrays or collections inside the retained set?
- Does the element count match the expected load and lifetime?
- Are objects cleared when the request/session ends?
- Is an unexpected root such as a static field, thread local, or class loader holding it?

### Paths to GC Roots

This feature traces reference paths backward from an object to GC roots. It helps identify why an object has not been reclaimed.

When examining paths:

- Start from an object with a notable retained size or footprint.
- Pick the shortest and most meaningful reference path to locate potential owners.
- Check static fields, ThreadLocals, listeners, executor queues, or caches.
- Verify whether the object is still needed by business logic or retained due to missing cleanup.
- Do not dismiss a reference path just because a class name looks like a framework class; understand its lifecycle.

MAT may offer options to exclude certain weak/soft/phantom references or display multiple paths. Review the reference types and analysis settings before concluding an object is definitely strongly held.

## 10. Example of analyzing a large retained size

Suppose a heap dump shows a CacheManager with a retained heap of 600 MB. Opening the dominator tree reveals a ConcurrentHashMap holding hundreds of thousands of entries. Each entry holds a DTO, and the DTO references a byte array containing parsed content.

~~~text
GC Root
  |
  v
ApplicationContext
  |
  v
CacheManager
  |
  v
ConcurrentHashMap
  |
  +----> Entry 1 -> DTO 1 -> byte[]
  +----> Entry 2 -> DTO 2 -> byte[]
  +----> Entry 3 -> DTO 3 -> byte[]
  ...
~~~

To evaluate whether this is a leak:

1. Check whether the cache has an entry count or capacity limit.
2. Inspect TTL and eviction policy.
3. Compare entry count with traffic and expected unique keys.
4. Check whether keys contain timestamps or unique values preventing entry reuse.
5. Compare retained heap across multiple equivalent load cycles.
6. Determine whether cache entries are cleared or closed when a tenant/session expires.

If the cache is designed to retain at most 10,000 entries and the heap stabilizes around the expected level, a large retained size may be valid behavior. If entry count continues growing after load ends, keys are never evicted, or request data remains retained, fix the lifecycle or cache bounds.

### Case of small retained size but large reachable graph

A request object may reference a large singleton service, yet that service is also referenced by ApplicationContext or many other requests. The request can see the service and many downstream objects, but if the request is dropped, the service stays alive via other roots. Thus, the reachable graph size from the request can be large while the request's retained size is small.

Do not use the total graph size traversable from a request to conclude that the request is keeping the entire singleton service alive.

## 11. Estimating collection size

When estimating the memory of a collection, separate:

1. Shallow size of the collection object.
2. Shallow size of the backing array or internal nodes.
3. Shallow size of individually created elements.
4. Child objects referenced by elements.
5. Data shared with other objects.

### ArrayList

For an ArrayList, memory typically comprises the ArrayList object, the backing Object array with its capacity, and the element objects. Capacity can exceed current size, so the active element count does not fully reflect backing array size.

~~~text
ArrayList object
  |
  v
Object[capacity]
  |       |       |       |
  v       v       v       v
Item 1  Item 2  Item 3  null
~~~

If elements are Strings or DTOs, the array's shallow size only stores references. The memory for Strings/DTOs resides in separate objects. If elements are shared elsewhere, the ArrayList's retained size may exclude them.

### HashMap

A HashMap typically has a table array and nodes/entries storing key, value, hash, and link pointers. Depending on the implementation, tree bins or other structures may appear under collisions. Thus, per-entry cost is not just key/value sizes, but also nodes and unused table capacity.

Do not use a single fixed number for every HashMap. Load factor, capacity, collisions, key/value types, and JDK all affect layout. Use JOL and heap dumps on the actual configuration to measure.

### Arrays and primitives

Primitive arrays such as byte[] or long[] store data directly in the array element area; they do not create a separate object per primitive. Object arrays such as Object[] store references, while the referenced objects live elsewhere in the heap.

This is why a large byte[] can have a large shallow size and stand out in a histogram, whereas an Object[] has a shallow size reflecting its reference slots rather than all the objects behind it.

## 12. Comparing heap dumps over time

A single heap dump is only a snapshot at one point in time. To identify retention trends, compare multiple dumps under equivalent conditions:

- Same application and JDK version.
- Same heap limits and GC configuration.
- Same workload, concurrency, and load duration.
- Same point in the lifecycle, such as after requests finish and the system has stabilized.
- Note whether GC was performed before dumping and which tool options were used.

Compare instance counts, shallow heap, retained heap, and paths to GC roots. If the retained heap of a cache group or listener increases after every cycle without returning to baseline, that is a sign warranting investigation.

Do not directly compare two heap dumps taken under different GC conditions, loads, or configurations and conclude a leak. Temporary objects, cache warming, and in-flight data can make snapshots differ.

### Retained size is not total process memory

Heap dumps primarily describe heap objects. Total process memory may also include:

- Metaspace and class metadata.
- Thread stacks.
- Direct buffers and native allocations.
- Code cache and JIT.
- Native libraries, allocators, and OS-managed memory regions.
- Memory mappings and other runtime regions.

Therefore, total retained heap in MAT does not equal process RSS or container memory usage. If container memory climbs while heap stays stable, check off-heap/native memory and non-heap limits.

## 13. Common mistakes

| Mistake | Why it is wrong | Right approach |
| --- | --- | --- |
| Treating shallow size as total retained memory | Ignores referenced objects | Inspect reachable graph and retained size separately |
| Adding parent and child retained sizes | Parent's retained set can include child's retained set | Use the dominator tree and do not sum across levels |
| Treating reachable graph size as retained size | Child objects may be shared via other roots | Analyze dominators and paths to GC roots |
| Using class histogram to conclude who retains heap | Histograms do not provide reference paths | Use heap dumps and the dominator tree |
| Assuming reference cycles cause leaks | GC can reclaim unreachable cycles | Check paths from GC roots |
| Assuming an object with large retained size is always a leak | Caches or business data may be retained intentionally | Compare against bounds, TTL, and expected lifecycle |
| Using fixed object sizes across all JDKs | Headers, alignment, and compressed references may differ | Measure on the target JVM with JOL |
| Treating heap dumps as runtime-free snapshots | Dumping can cause pauses, GC, and heavy I/O | Choose appropriate timing, disk space, and collection approach |
| Treating heap dumps as total process memory | Native/off-heap and metaspace are outside typical retained heap | Cross-check with Native Memory Tracking and container metrics |

## 14. Workflow for investigating objects retaining heap

Use this workflow when heap or live set grows abnormally:

1. **Identify symptoms:** heap used rises, frequent GC, Full GC fails to lower live set, or container memory climbs.
2. **Record baseline:** JDK, heap limits, GC, load, concurrency, and lifecycle timing.
3. **Capture histogram:** find classes with many instances or high shallow bytes to narrow the scope.
4. **Take heap dump:** use jcmd during an appropriate operational window and store the file safely.
5. **Open in MAT:** inspect Histogram and Dominator Tree.
6. **Select nodes with large retained heap:** identify underlying object groups and collections.
7. **Trace to GC roots:** find statics, threads, queues, caches, listeners, or classloaders retaining objects.
8. **Cross-check business logic:** determine whether objects are still needed or past expiration.
9. **Fix root cause:** add bounds, eviction, remove listeners, clear ThreadLocals, or end tasks per lifecycle.
10. **Re-measure:** repeat the workload and compare retained heap after equivalent cycles.

When suspecting a classloader leak, check which classloader retains classes, static fields, or the thread context classloader. When suspecting a ThreadLocal leak, trace from the thread to ThreadLocalMap and value; request completion does not automatically clear all values if code fails to call remove or the thread stays alive.

## 15. Checklist for reading object graphs and retained size

- [ ] Identified GC roots and understood reference paths leading to objects.
- [ ] Distinguished shallow size from reachable graph size.
- [ ] Used retained size to locate objects dominating substantial heap.
- [ ] Checked for shared references before concluding exclusive retention.
- [ ] Read the dominator tree without double-counting retained sizes.
- [ ] Traced Paths to GC Roots to identify where objects are retained.
- [ ] Checked caches, queues, listeners, ThreadLocals, and classloaders.
- [ ] Used JOL on the exact JDK when verifying object layout.
- [ ] Understood that histograms provide per-class statistics, not per-instance retained size.
- [ ] Recorded GC, load, and configuration conditions when capturing heap dumps.
- [ ] Protected heap dumps as data that may contain sensitive information.
- [ ] Cross-checked heap against off-heap/native memory if RSS or container memory stays high.
- [ ] Verified trends using snapshots under equivalent conditions.

Shallow size shows how many bytes an object occupies directly; reachable graph size shows which objects can be reached; retained size and the dominator tree show which objects exclusively keep a portion of the heap alive. Combining heap dumps, MAT, JOL, and lifecycle understanding helps locate the exact references to remove or bound in order to control runtime memory.
