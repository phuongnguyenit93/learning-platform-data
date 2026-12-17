# Preserving Stack State and Memory Consumption Impact

Virtual threads allow a Java application to maintain a large number of concurrent tasks without creating a separate platform thread for each task. This mechanism changes how the JVM stores execution state: a virtual thread's stack is represented by stack chunks on the Java heap, which can grow or shrink on demand. When a virtual thread pauses at a blocking operation that the JVM can unmount, the stack state is preserved so the thread can resume later on an appropriate carrier thread.

This storage approach avoids reserving a fixed native stack for every virtual thread, but it does not make virtual threads free in terms of memory. A parked virtual thread still needs to retain state to resume; stack frames can hold object references; `ThreadLocal` and request-bound data can grow the heap; and a huge number of waiting tasks can still cause GC pressure or `OutOfMemoryError`.

This lesson explains how stack chunks are used during mount/unmount, why stack state persists while waiting, how frame references affect reachability, the difference between heap and native memory, and measurement methods using thread dumps, JFR, heap dumps, and Native Memory Tracking.

## Learning objectives

After this lesson, you will be able to:

1. Describe how virtual threads use continuations and stack chunks to store execution state.
2. Distinguish virtual thread stacks from the native stacks of platform/carrier threads.
3. Explain mount, unmount, park, and resume.
4. Analyze why waiting virtual threads can still retain significant heap memory.
5. Identify references in stack frames that keep objects alive across blocking points.
6. Distinguish stack memory, `ThreadLocal` state, task context, and application payload.
7. Understand the impact of concurrent virtual thread counts on heap, GC, and native memory.
8. Use thread dumps, JFR, heap dumps, and Native Memory Tracking for observability.
9. Design code to minimize long-lived data on the stack and avoid oversized `ThreadLocal` values.
10. Plan memory testing with representative virtual thread counts and workloads.

## 1. Memory architecture of virtual threads

### 1.1. Platform threads and virtual threads

A platform thread is an abstraction tied to a native operating-system thread. The JVM typically needs a native stack for each platform thread. This stack memory resides in native memory, with limits and allocation behavior depending on the JVM, operating system, and settings such as `-Xss`.

A virtual thread is a `Thread` object managed by the JVM and scheduled onto a set of platform threads called carrier threads. Many virtual threads can take turns sharing a smaller number of carrier threads.

~~~text
Java Application
  Virtual thread A ----\
  Virtual thread B -----+----> Scheduler ----> Carrier 1 (platform thread)
  Virtual thread C -----+                    \-> Carrier 2 (platform thread)
  Virtual thread D ----/                     \-> Carrier 3 (platform thread)
~~~

A virtual thread does not hold exclusive ownership of a carrier for its entire lifecycle. While running, it is mounted on a carrier. When reaching an unmountable blocking point, it yields the carrier so the scheduler can run another virtual thread.

### 1.2. Why not allocate a fixed native stack for every virtual thread?

If every concurrent task required its own platform thread and native stack, native memory would grow with thread count. Native stacks typically reserve an address region up front and may commit additional pages depending on JVM/OS implementation.

Virtual threads use stack chunks on the Java heap. The stack can grow with call depth and shrink as frames return. Because stack chunks are objects on the heap, they are managed by the garbage collector and can be reclaimed when no longer reachable.

This reduces native stack costs per task, though the heap must still hold the state of live virtual threads.

### 1.3. Continuations and stack chunks

The JVM represents a virtual thread's execution state using a continuation. A continuation holds the ability to pause and resume an execution sequence. The continuation's stack is stored in stack chunks on the heap.

A stack chunk holds the frame state needed to continue execution. The JVM can allocate additional chunks as the stack deepens and reclaim or reuse stack portions as frames finish, depending on the implementation.

Do not rely on fixed chunk sizes, object layouts, or internal class names. These are JVM implementation details that can change across versions.

### 1.4. Stack chunks are not ordinary application objects

Stack chunks are runtime structures managed by the JVM. Applications do not create or directly modify chunks, nor should they depend on internal classes to calculate memory.

From an operational perspective, what needs to be observed is:

- Number of live and parked virtual threads.
- Call stack depth and number of active frames.
- Live references held within frames.
- Data bound to `ThreadLocal` or task contexts.
- Heap occupancy, allocation rate, and GC pauses.
- Number of carrier/platform threads and their corresponding native stacks.

## 2. Mount, unmount, park, and resume

### 2.1. Mounting onto a carrier

When the scheduler picks a virtual thread to run, the JVM mounts it onto a carrier thread. The carrier executes the virtual thread's bytecode.

~~~text
Virtual thread A: READY
       |
       v
Scheduler selects A
       |
       v
A mounted onto Carrier 1
       |
       v
A executes Java code
~~~

While mounted, the virtual thread uses the execution resources of the carrier. Since the carrier is a platform thread, it still has its native stack and corresponding OS resources.

### 2.2. Unmounting when blocking

When a virtual thread calls a blocking operation for which the JVM supports unmounting, the virtual thread can park and yield the carrier. Continuation/stack state is retained on the heap so execution can resume later.

~~~text
Virtual thread A running on Carrier 1
       |
       v
A waits on I/O or a supported blocking operation
       |
       v
JVM saves stack state and unmounts A
       |
       +----> Carrier 1 used by scheduler for another thread
       |
       v
A in PARKED state
~~~

Not every blocking call in every library is guaranteed to unmount. Native/foreign calls or certain pinning cases depending on the JDK version can keep the virtual thread attached to the carrier. Specific behavior must be verified against the running JDK.

### 2.3. Resuming and remounting

When the wait event completes, the virtual thread becomes runnable. The scheduler can mount it onto another carrier, restore the continuation state, and continue from where it paused.

~~~text
Virtual thread A: PARKED
       |
       v
Wait event completes
       |
       v
A becomes RUNNABLE
       |
       v
Scheduler selects available carrier
       |
       v
A mounted and resumes
~~~

The carrier after resuming may differ from the carrier before parking. Therefore, do not rely on a carrier's thread-local state to store business data for a virtual thread.

### 2.4. Parked does not mean terminated

A parked virtual thread is still a live thread. It still retains state for resuming and may hold references to application data.

If a server has hundreds of thousands of waiting requests, each virtual thread may retain:

- Stack chunks of active frames.
- Request context and still-referenced objects.
- `ThreadLocal` values.
- Closures or task state.
- Resource handles such as channels, futures, or timeout management objects.

Therefore, "not occupying a carrier" does not mean "not occupying heap."

### 2.5. Completion and state reclamation

When a virtual thread terminates, its continuation stack is no longer needed for resuming. Stack chunks and related objects become candidates for reclamation once no references retain them.

If the application keeps references to the `Thread`, `Future`, task result, listener, or context after work completes, those other objects may remain reachable. Distinguish the thread's lifecycle from the lifecycle of application objects referenced by the thread.

## 3. Stack growth, shrinkage, and call depth

### 3.1. Stack grows on demand

A virtual thread's stack is not a fixed-size native stack dedicated to each thread. The JVM stores frames in stack chunks and can allocate additional space as call depth grows.

~~~java
void handle(Request request) {
    validate(request);
    loadProfile(request);
    calculateResponse(request);
    writeResponse(request);
}
~~~

Each call can add a frame to the stack. A deep call chain or heavy recursion increases the stack state that must be kept.

### 3.2. Stack shrinks as frames complete

When a method returns, its frame is no longer needed to continue execution. The stack can shrink or chunks can be reused/reclaimed according to runtime policies.

This differs from retaining a large fixed native stack region per platform thread. However, do not assume every byte of a chunk is immediately returned to the OS after each return.

### 3.3. Deep recursion still carries risk

Virtual threads do not have infinite stacks. Deep recursion, abnormal call chains, or input data generating many frames can lead to stack overflow or increased heap pressure.

~~~java
int recurse(int depth) {
    if (depth == 0) {
        return 0;
    }
    return 1 + recurse(depth - 1);
}
~~~

If depth depends on external input, impose bounds or convert the algorithm to an iterative approach with an explicit stack when appropriate. Do not use stack-chunk growth as a reason to omit recursion limits.

### 3.4. -Xss and virtual thread stacks

`-Xss` primarily configures stack size for platform threads, including carrier threads. Virtual thread stack chunks live on the Java heap and are not controlled as a separate native stack per virtual thread.

Consequently, increasing `-Xss` is not a general way to grant more stack to virtual threads. If you encounter `StackOverflowError`, check call depth, recursion, and JVM version; if you encounter heap pressure, check the number of live virtual threads and retained stack state.

## 4. References in stack frames and reachability

### 4.1. Stack frames can keep objects alive

A frame may contain references to objects that the code will use after resuming. If a virtual thread parks while that reference is still live, the object can remain reachable through the stack state.

Example:

~~~java
void handleRequest() throws Exception {
    byte[] body = readWholeRequest();
    waitForRemoteService();
    sendBody(body);
}
~~~

While waiting on the remote service, `body` is still needed for the `sendBody` call. Thus a reference to the array may be kept in the virtual thread's stack state. If many large requests wait simultaneously, those arrays can occupy a substantial portion of the heap.

### 4.2. Local variables are not always kept until the end of a method

The JVM/JIT can perform liveness analysis and drop references that are no longer used. Not every local variable that ever appeared in source code is kept in a stack chunk for the entire duration of the method.

What matters is whether a reference is still live at the suspension point and needed for subsequent execution. If an object is no longer used, the compiler/runtime may not need to retain that reference, even if the variable's source scope has not ended.

### 4.3. Shortening the lifetime of large data

You can split a method into smaller steps so large data is no longer live when the thread enters a wait:

~~~java
void handleRequest() throws InterruptedException {
    RequestMetadata metadata = parseMetadata(readHeader());
    processMetadata(metadata);

    waitForRemoteService();
    writeResponse();
}
~~~

If a large payload is only needed for a processing step prior to waiting, finish that step in a separate method or scope so the reference is not live across the blocking point.

Do not rely on simply setting variables to `null` expecting guaranteed heap reduction; liveness optimization depends on the compiler and how code is used. Designing clear scopes and ownership is usually easier to reason about.

### 4.4. Do not keep the payload when only metadata is needed

A request may contain a large payload while the waiting code only needs a request ID or small status. Separate metadata from the payload, process/stream the payload early, or store it in a suitable place and keep only a small handle.

~~~java
String requestId = request.id();
processPayload(request.bodyStream());
awaitResult(requestId);
~~~

This example only applies when the payload has already been processed before waiting. If business logic needs the payload afterward, use streaming or chunking to control the live data retained.

## 5. Memory components of an application using virtual threads

### 5.1. Java heap

The heap holds objects created by the application and runtime, including:

- Objects representing virtual threads and task state.
- Stack chunks storing continuation state.
- `ThreadLocal` maps and values bound to virtual threads.
- Request contexts, closures, futures, and objects referenced by frames.
- Buffers, payloads, collections, and business objects.

Stack chunks on the heap are managed by the garbage collector. While a virtual thread remains parked and reachable, chunks needed to resume cannot be reclaimed.

### 5.2. Native memory

Native memory is still used for:

- Carrier/platform threads and their native stacks.
- JVM runtime structures.
- Native libraries, direct buffers, and other native regions.
- Thread schedulers and OS infrastructure.

The number of carriers is typically much smaller than the number of virtual threads, so native stacks do not scale one-for-one with every live virtual thread. However, carrier count and platform thread stack configuration still affect native memory.

### 5.3. Do not attribute all memory to the stack

A virtual thread may hold a small stack while referencing a huge object graph. Conversely, a deep call chain may retain substantial stack state even with a small application payload.

When investigating, separate:

| Component | Primary consumption area | Influencing factors |
|---|---|---|
| Stack chunks | Java heap | Call depth, live frames, live VT count |
| Thread objects/task state | Java heap | VT count, task metadata, scheduler state |
| `ThreadLocal` values | Java heap | Number of VTs with values, value size, lifetime |
| Request payload/context | Java heap or native/direct memory | Active request count, buffering, retention |
| Carrier native stacks | Native memory | Carrier count and platform thread configuration |
| Direct/native buffers | Native memory | Buffer count, capacity, lifecycle |

### 5.4. Qualitative estimation model

You can use the following model to identify variables to measure:

~~~text
Heap pressure
  ~= virtual-thread objects
   + live stack chunks
   + ThreadLocal/context values
   + task/closure objects
   + still-reachable application objects

Native memory
  ~= carrier/platform thread stacks
   + JVM native structures
   + direct/native buffers
   + native libraries
~~~

This is an analytical model, not an exact sizing formula. There is no fixed number of bytes per virtual thread that applies across every JDK and workload.

## 6. Impact of parked virtual thread counts

### 6.1. Concurrent thread count differs from carrier count

An application can create far more virtual threads than carriers. When most threads are waiting on unmountable I/O or synchronization, the required carrier count can be lower than the concurrent task count.

But if all virtual threads retain large payloads on their stacks or in `ThreadLocal`, the heap still grows with live thread count and retained data.

### 6.2. Example with many concurrently waiting requests

Suppose each request:

1. Reads the entire payload into a byte array.
2. Calls an external service and waits.
3. Processes the payload only after receiving the response.

When tens of thousands of requests wait concurrently, each virtual thread can retain the array and stack state of its request. Carriers are freed to run other threads, but the payloads remain on the heap.

Symptoms may include:

- Heap occupancy rising while throughput fails to rise proportionally.
- More frequent GC cycles.
- Post-GC live set growing with the number of waiting requests.
- Tail latency rising due to GC or allocation pressure.
- OOME even though carrier/platform thread count is relatively low.

### 6.3. Bounding business resources

Virtual threads help express concurrency at lower thread overhead, but they do not give external services extra capacity.

If a database allows only a limited number of connections, bound concurrent requests to the database with a connection pool or semaphore. Otherwise, the application may spawn a vast number of virtual threads all waiting for permits while retaining contexts and payloads on the heap.

~~~java
private final Semaphore databaseSlots = new Semaphore(40);

void queryDatabase() throws InterruptedException {
    databaseSlots.acquire();
    try {
        runQuery();
    } finally {
        databaseSlots.release();
    }
}
~~~

The semaphore limits concurrent database accesses. The number of virtual threads waiting for a permit can still be large, so control the data they hold while waiting.

### 6.4. Virtual thread per task, not virtual thread pools

Usually, creating one virtual thread per task is the right model. There is no need to pool virtual threads for reuse the way platform threads are pooled.

Limit the resources that actually require limiting: database connections, API rates, file descriptors, memory buffers, or CPU-heavy workloads. Pooling virtual threads typically sacrifices the benefits of the task-per-thread model and can complicate state management.

## 7. ThreadLocal and context retention

### 7.1. ThreadLocal is bound to each virtual thread

A `ThreadLocal` value is stored per thread. If each request runs in its own virtual thread and each thread creates a large `ThreadLocal` value, total value count can grow with the number of live requests.

~~~java
static final ThreadLocal<byte[]> SCRATCH =
        ThreadLocal.withInitial(() -> new byte[1024 * 1024]);
~~~

If many virtual threads access this `ThreadLocal`, each thread can retain its own array. The 1 MiB value in this example is illustrative; actual size depends on the application.

### 7.2. Cleaning up data when no longer needed

If a `ThreadLocal` holds large data or binds to a resource, clean it up after use:

~~~java
try {
    CONTEXT.set(createContext());
    handleRequest();
} finally {
    CONTEXT.remove();
}
~~~

A virtual thread usually terminates after its task, but while the thread remains alive or parked, `ThreadLocal` values can still be retained. `remove()` helps end their lifecycle early when appropriate.

### 7.3. Do not use ThreadLocal as a global cache

`ThreadLocal` is suited for state tied to an execution thread. With virtual-thread-per-task, it no longer carries the long-lived reuse characteristic of a platform thread worker pool.

If a shared cache is needed, use a bounded cache structure with an eviction policy. If immutable context scoped to a call range is needed, consider scoped context APIs supported by the JDK/framework while checking version and support status.

### 7.4. InheritableThreadLocal and context propagation

`InheritableThreadLocal` can pass values from parent thread to child thread. If many virtual threads are created and each receives a large context, data may be duplicated or retained longer than intended depending on whether values are shared by reference or copied.

Do not store large object graphs in inherited contexts. Pass only essential information and know clearly whether values are shared references or newly created.

## 8. Stack memory, pinning, and carrier occupancy

### 8.1. Retained stack does not mean held carrier

A virtual thread can unmount and still keep its stack chunks on the heap. The carrier can then run another virtual thread.

This is an important distinction between stack state and carrier occupancy: stack state remains to allow resuming, while the carrier is reused.

### 8.2. Pinning

In certain cases, a virtual thread cannot unmount from its carrier at a blocking point. The virtual thread is then pinned and the carrier stays occupied.

Native/foreign calls and certain runtime-dependent paths can cause pinning. Pinning mechanisms and monitor cases have changed across JDK releases; for example, JDK 24 improves unmounting when blocking inside `synchronized`. Check the actual JDK version rather than assuming every `synchronized` block pins virtual threads.

Pinning primarily affects carrier reuse and concurrency. It does not mean stack chunks turn into a separate native stack for each virtual thread.

### 8.3. Observing pinning

JFR provides events related to virtual thread lifecycles and pinning on supported JDKs, such as `jdk.VirtualThreadPinned`. Recordings can be used to identify stack traces and timestamps when virtual threads are pinned.

~~~bash
jcmd PID JFR.start name=vt settings=profile duration=60s filename=virtual-threads.jfr
jfr summary virtual-threads.jfr
~~~

Event names, configurations, and detail levels depend on the JDK version. Inspect the recording's event metadata before concluding that no pinning occurred.

## 9. Measuring and observing virtual thread memory

### 9.1. Thread dumps for virtual threads

You can instruct the JVM to write a thread dump to a file:

~~~bash
jcmd PID Thread.dump_to_file -format=json virtual-threads.json
~~~

JSON format is useful when there are many virtual threads. Inspect:

- Number of live virtual threads.
- `RUNNABLE`, `WAITING`, or `PARKED` states.
- Stack traces of thread groups sharing the same call path.
- Frames retaining state while waiting.
- Which threads are pinned or running for a long time.

A thread dump is a snapshot at one point in time. It does not directly report stack chunk sizes or the retained size of referenced objects.

### 9.2. JFR for thread lifecycle and activity

JFR can record events related to virtual thread start/end, pinning, scheduling, and allocation depending on JDK/configuration.

Use recordings to answer:

- At what rate are virtual threads being created?
- How many threads are active or terminated?
- Are groups of threads getting pinned?
- Are wait times and scheduling behaving abnormally?
- Does allocation rate rise with concurrency?

JFR helps identify trends and stack traces, but it does not replace heap dumps when determining which objects retain heap space.

### 9.3. Heap summary and histograms

You can inspect the heap summary:

~~~bash
jcmd PID GC.heap_info
~~~

You can capture a class histogram:

~~~bash
jcmd PID GC.class_histogram
~~~

A histogram shows instance counts and shallow sizes by class. It can help uncover large numbers of `ThreadLocal` values, request objects, byte arrays, or runtime structures. Histograms do not directly show the retained size of each object graph.

Some diagnostic commands can cause significant pauses or overhead. Consider the environment and timing before running them.

### 9.4. Heap dumps and retained object graphs

Heap dumps are useful when post-GC heap usage grows. Use a heap analysis tool to examine:

- Which virtual threads or task objects remain reachable.
- Which stack/continuation-related objects are retaining state.
- Which `ThreadLocal` values consume the most heap.
- Which request contexts or payloads remain referenced.
- Paths from GC roots to large arrays/objects.
- Which objects have large retained sizes and why they cannot yet be reclaimed.

Do not rely on internal class names for stack chunks. Names and layouts can change across HotSpot builds.

### 9.5. Native Memory Tracking

If Native Memory Tracking (NMT) was enabled at JVM startup, you can inspect a native memory summary:

~~~bash
jcmd PID VM.native_memory summary
~~~

NMT helps view native memory for threads, code cache, class metadata, and other runtime categories. Carrier/platform threads have native stacks; virtual thread stack chunks live on the Java heap and thus require heap metrics and heap dumps for evaluation.

NMT does not replace heap analysis, and not all native allocations are tracked by NMT in every configuration.

## 10. Distinguishing heap pressure from native memory pressure

| Symptom | Area to investigate | Data to inspect |
|---|---|---|
| Post-GC heap grows with waiting request count | Stack chunks, `ThreadLocal`, payloads, and contexts | GC logs, heap dump, dominator tree |
| Native memory grows with carrier count | Native stacks and thread runtime | NMT, thread counts, JVM flags |
| Many parked virtual threads, stable heap | May simply be lightweight waiting state | Thread dump, JFR |
| Few carriers yet heap OOME | Many VTs retaining large object graphs | Heap histogram, heap dump |
| Carriers occupied during blocking | Pinning or non-unmounting blocking path | JFR virtual thread pinned, thread dump |
| High allocation rate yet low live set | Short-lived object churn | JFR allocation, GC logs |

Do not conclude stack memory is the culprit based solely on virtual thread count. Inspect the heap retained by stacks and the objects referenced by those stacks.

## 11. Practice: a request retaining payload across a blocking point

### 11.1. Pattern that can retain large payloads

~~~java
void handle(Request request) throws Exception {
    byte[] body = request.readAllBytes();

    RemoteResult result = remoteService.submitAndWait();
    responseWriter.write(body, result);
}
~~~

While `submitAndWait()` waits, `body` is still needed for the code afterward. If the virtual thread unmounts, stack state and necessary references are retained to resume. Many concurrent requests can hold many large arrays.

### 11.2. Streaming and chunk-based processing

~~~java
void handle(Request request) throws Exception {
    try (InputStream input = request.openBodyStream()) {
        byte[] buffer = new byte[64 * 1024];
        int length;

        while ((length = input.read(buffer)) >= 0) {
            processChunk(buffer, length);
        }
    }

    RemoteResult result = remoteService.submitAndWait();
    responseWriter.writeResult(result);
}
~~~

This example processes the payload before waiting on the remote service. The buffer has a bounded size and avoids retaining the entire body in one large array.

If business logic needs the payload after waiting, you can write it to a file/object storage or suitable backing store and retain a small handle instead of keeping the whole byte array in stack state.

### 11.3. Avoiding large contexts in ThreadLocal

~~~java
void handle(Request request) {
    REQUEST_CONTEXT.set(buildLargeContext(request));
    try {
        process(request);
        awaitCompletion();
    } finally {
        REQUEST_CONTEXT.remove();
    }
}
~~~

`remove()` only releases the `ThreadLocal` reference if no other references remain. If `process()` or another task stores the context elsewhere, the object graph can stay alive.

Identify the context truly needed during the wait and retain only the minimal data.

## 12. Investigation workflow for heap growth with virtual threads

### Step 1: Identify live virtual thread count

Capture a JSON thread dump or inspect JFR. Separate running, parked, and terminated threads.

### Step 2: Find thread groups with the same stack trace

Many threads parked at the same API may indicate the application is waiting on a dependency. Identify which request payloads or contexts they retain.

### Step 3: Compare heap before and after GC

If post-GC heap occupancy grows with concurrency, object graphs may be retained by virtual threads, `ThreadLocal`, queues, or task registries.

If allocation rate rises while live set stays stable, the issue may be allocation churn rather than retention.

### Step 4: Capture histograms and heap dumps

Look for classes with large shallow sizes, then use the dominator tree and paths to GC roots to determine which objects retain heap space.

### Step 5: Inspect local references and ThreadLocal

Look for payloads, buffers, request contexts, or resources held across blocking points. Check whether `ThreadLocal` creates a large value per virtual thread.

### Step 6: Check carriers and pinning

Use JFR pinning events and thread dumps to determine whether virtual threads hold carriers while blocking. Distinguish carrier starvation issues from heap retention.

### Step 7: Change one factor and re-measure

Try streaming, chunking, shortening local reference lifetimes, bounding dependency concurrency, or cleaning up `ThreadLocal`. Compare post-GC heap, allocation rate, p95/p99 latency, and parked thread counts.

## 13. Tuning and memory design

### 13.1. Bound data, not just threads

Virtual threads lower thread overhead, but they do not make payloads, buffers, or connections free.

Set limits for:

- Request bodies and message sizes.
- Number of active large buffers.
- Concurrent database operations.
- Concurrent external API calls.
- Queue capacities and wait timeouts.
- Number of tasks retaining long-lived results or contexts.

### 13.2. Reduce data kept alive across wait times

If a method holds a large object and then blocks, check whether you can:

- Process data before waiting.
- Switch to streaming/chunking.
- Store data in a backing store and hold only a handle.
- Split methods to end the scope of references no longer needed.
- Keep small metadata instead of the entire request.
- Clear `ThreadLocal` after use.

### 13.3. Base heap sizing on the live set

Virtual thread stack chunks and related objects use the Java heap. If parked virtual thread counts are high, factor the heap needed for that state alongside payloads/contexts.

Do not immediately raise `-Xmx` upon seeing an OOME. First determine whether heap is retained by stacks, `ThreadLocal`, payloads, queues, or a leak. A larger heap may merely delay failure if the application holds objects without bounds.

### 13.4. Carrier and native stack tuning

Carrier counts and native stacks affect native memory as well as parallel execution capacity. Do not raise carrier counts just because virtual thread counts are high. Measure CPU utilization, blocking, pinning, and throughput.

`-Xss` affects platform/carrier thread stacks; it is not a direct knob to grow virtual thread stack chunks.

## 14. Misconceptions to avoid

1. **Assuming each virtual thread has its own native stack.** Virtual thread stack state is stored as stack chunks on the Java heap.
2. **Assuming parked virtual threads consume no memory.** They still retain stack state and reachable objects.
3. **Assuming virtual thread count equals carrier count.** Many virtual threads take turns sharing a smaller set of carriers.
4. **Assuming stack chunks have a fixed size for all threads.** Stacks grow according to call depth and JVM implementation.
5. **Assuming stack chunks are reclaimed as soon as a thread parks.** They must be kept in order to resume.
6. **Assuming every local variable is kept in stack chunks.** The JVM can drop references that are no longer live; only references needed for later execution must be preserved.
7. **Assuming stack memory is the entire cost of virtual threads.** `ThreadLocal`, task objects, payloads, and contexts can exceed stack size.
8. **Assuming -Xss increases virtual thread stack chunks.** It primarily configures native stacks for platform/carrier threads.
9. **Assuming virtual threads cannot throw StackOverflowError.** Deep recursion and large call chains can still exceed limits.
10. **Assuming ThreadLocal is cheap because virtual threads are lightweight.** One large value per virtual thread can rapidly grow the heap.
11. **Assuming that once a queue publishes an object, the producer can keep mutating it freely.** Mutation after handoff requires its own synchronization protocol.
12. **Assuming fewer carriers mean less heap.** Live virtual thread counts and the object graphs they retain determine this heap usage.
13. **Assuming every blocking operation unmounts.** Certain native/foreign/runtime-specific paths can pin virtual threads depending on the JDK.
14. **Assuming pinning and stack retention are the same issue.** Pinning holds the carrier; stack retention keeps state and references on the heap.
15. **Assuming thread dumps report exact stack chunk byte counts.** Thread dumps show stack traces and states, not retained-size reports.
16. **Assuming NMT displays all virtual thread stack memory.** Stack chunks reside on the heap; NMT primarily tracks native memory.
17. **Assuming increasing -Xmx always fixes OOME.** If virtual threads retain unbounded payloads or `ThreadLocal` values, raising heap only delays the failure.
18. **Assuming virtual thread pools are mandatory to control concurrency.** Limit business resources and use task-per-virtual-thread when appropriate.

## Conclusion

Virtual threads store execution state using continuation stack chunks on the Java heap. When mounted, they run on carrier platform threads; when hitting an unmountable blocking point, stack state is preserved so the thread can resume later while the carrier is reused. Stack chunks can grow and shrink on demand, yet parked virtual threads still consume heap if they retain stack state, `ThreadLocal` values, or request object graphs.

When assessing memory, separate Java heap from native memory. Stack chunks, thread state, `ThreadLocal`, and payloads live on the heap; native stacks belong to carrier/platform threads and other JVM/native structures. `-Xss` is not a direct way to increase virtual thread stack chunks.

If the heap grows when many virtual threads are waiting, combine thread dumps, JFR, heap histograms, and heap dumps to locate frames, `ThreadLocal`s, or tasks retaining large objects. Streaming, chunking, shortening reference lifetimes, bounding dependency resources, and clearing contexts help control the live set. The goal is to preserve the state needed to resume without holding large data longer than the business lifecycle requires.
