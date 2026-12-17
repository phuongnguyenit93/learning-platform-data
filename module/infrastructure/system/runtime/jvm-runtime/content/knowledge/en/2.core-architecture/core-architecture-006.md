# Shared Components and Per-Thread Components

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish shared data areas in a JVM from data areas private to each thread.
- Explain the roles of the heap, method area, runtime constant pool, code cache, JVM stack, PC register, and native method stack.
- Describe how multiple threads can concurrently access an object on the heap while each thread still has its own stack and execution flow.
- Recognize common HotSpot structures such as Metaspace, TLAB, and JIT code cache, while distinguishing them from the model specified by the JVM.
- Understand the relationship between shared data, `ThreadLocal`, synchronization, and the Java Memory Model.
- Use thread dumps, heap dumps, and Java Flight Recorder to find signs of stalls, contention, and per-thread resource usage.

## 1. Why Does the JVM Have Both Shared and Per-Thread Components?

A Java process typically has multiple threads performing work concurrently. They may handle different requests, run background tasks, perform GC, or JIT-compile methods. For these threads to share one program, the JVM needs shared data areas; for each thread to execute independently, the JVM also needs per-thread state.

Imagine a web server handling many concurrent requests. Request-handling threads typically share loaded classes, read common configurations, access shared caches, and may update a shared business object. Those objects usually reside on the shared heap. Meanwhile, each thread has its own method call flow, local variables, operand stack, and execution position. When a thread calls a method, a new frame is created on that thread's own stack; frames from other threads do not mix into it.

The key point is that **a private stack does not mean private objects**. A local variable can hold a reference to a shared object on the heap. Two threads can have two separate local variables that both reference the exact same object. If the object has mutable state and both threads modify it without coordination, a race condition can occur.

Runtime areas described in the Java Virtual Machine Specification (JVMS) are typically divided into two groups:

- **Shared among threads in a JVM:** heap and method area. The runtime constant pool is a per-class or per-interface structure belonging to the method area, so it also falls into the shared runtime data group.
- **Per-thread:** PC register, JVM stack, and native method stack.

This is the logical model of the JVM. A concrete implementation like HotSpot may subdivide, place, or manage physical structures in its own way. Therefore, you should not equate a JVMS region name with a single physical memory area in every JVM.

## 2. The Big Picture

The following diagram illustrates common components in a JVM. Regions inside the JVM frame are used by multiple threads in different ways; each thread column has its own execution state.

```mermaid
flowchart TB
    subgraph JVM[A JVM instance]
        subgraph SHARED[Shared components]
            H[Heap - objects and arrays]
            M[Method area - class metadata]
            R[Runtime constant pools]
            C[JIT code cache]
            G[GC and runtime services]
        end
        subgraph THREADS[Per-thread state]
            T1[Thread A]
            T2[Thread B]
            T3[Thread C]
            T1 --> P1[PC register]
            T1 --> S1[JVM stack and frames]
            T1 --> N1[Native method stack]
            T2 --> P2[PC register]
            T2 --> S2[JVM stack and frames]
            T2 --> N2[Native method stack]
            T3 --> P3[PC register]
            T3 --> S3[JVM stack and frames]
            T3 --> N3[Native method stack]
        end
        T1 -. references .-> H
        T2 -. references .-> H
        T3 -. references .-> H
        T1 -. uses class .-> M
        T2 -. uses class .-> R
        T3 -. runs code .-> C
        G -. manages .-> H
    end
```

The diagram is a conceptual model. For example, the runtime constant pool is not a single table separate from the method area: each class or interface has its own runtime constant pool. Similarly, the code cache is an implementation structure commonly seen in HotSpot, not a runtime data area defined by the JVMS like the heap or JVM stack.

## 3. Shared Components in the JVM

### 3.1. Heap: Where Objects and Arrays Live

The heap is a runtime area shared across threads. Objects and arrays are allocated on the heap; one thread can create an object and pass its reference to another thread, or multiple threads can access the object through a shared structure.

Example:

```java
final class SharedState {
    int requestCount;
}

public class Example {
    private static final SharedState STATE = new SharedState();

    static void handleRequest() {
        // Multiple threads may concurrently access STATE.
        STATE.requestCount++;
    }
}
```

`STATE` is a shared reference. The `SharedState` object it points to is stored on the heap. If multiple threads call `handleRequest()` concurrently, the increment `requestCount++` can lose updates because it is a read, add, and write sequence, not an atomic operation. Having an object on the shared heap does not automatically make operations on it thread-safe.

The heap does not have to be a contiguous address range. The garbage collector may organize the heap into regions or generations, relocate objects, reclaim memory, and adjust allocation strategies. Details such as young generation, old generation, regions, or humongous objects depend on the collector and implementation.

In HotSpot, many collectors partition the heap into distinct managed regions. Still, from the application's perspective, objects reside in the JVM's shared heap. GC may have to coordinate with application threads to determine live objects and reclaim unused space. Some GC phases pause application threads at safepoints; other phases can run concurrently with the application. You should not infer that every GC activity stops all threads for the same duration.

### 3.2. Method Area and Class Metadata

The method area is a shared logical area containing per-class structures such as class, method, and field information, the runtime constant pool, and method code under the JVM model. It stores metadata required for the JVM to understand types, inheritance relationships, method signatures, and class attributes.

The method area is a JVMS concept; the specification does not force every JVM to implement it as a specific physical region. In modern HotSpot, most class metadata is managed in **Metaspace**, a native memory region outside the Java heap. Consequently:

- Do not call Metaspace part of the Java heap.
- Do not assume all class-related data lives in Metaspace. For instance, the `java.lang.Class` object representing a class is an object on the heap; some related data may be managed in other regions.
- Do not treat method area and Metaspace as absolute synonyms. Method area is the specification concept; Metaspace is how HotSpot implements most class metadata.

Class metadata is shared so multiple threads can use the same class definition. Once a class is loaded and linked, threads can invoke its methods. Class loading is also tied to class loaders. Two classes with the same binary name defined by two different class loaders can be two distinct types in the JVM.

Class metadata can be reclaimed when classes are unloaded. Unloadability usually depends on whether the defining class loader can be garbage-collected and whether implementation unload conditions are met. An application holding onto a class loader long-term—such as via static references or long-lived threads—can retain metadata for many classes and contribute to Metaspace pressure.

### 3.3. Runtime Constant Pool

Each class or interface has its own runtime constant pool, constructed from the constant pool in the class file when the type is loaded. It holds literals and symbolic references serving runtime execution, such as references to classes, fields, and methods. During linking and execution, symbolic references are resolved into direct references or internal representations suited to the JVM.

The runtime constant pool belongs to the method area in the JVMS model, so it is not a per-thread private stack. Multiple threads can share a class and its runtime constants. However, the execution state of each method invocation still lives in a separate frame on the calling thread's stack.

Do not confuse three concepts:

| Concept | Role |
|---|---|
| Constant pool in class file | Binary table of entries stored inside a `.class` file |
| Runtime constant pool | Runtime structure corresponding to each class or interface after loading |
| String pool / interned strings | Mechanism for sharing interned strings; in modern HotSpot, the corresponding String objects reside on the heap |

They are related but not the same structure. For example, a string literal may be represented via the constant pool and handled by the runtime's string interning mechanism; that does not mean the entire constant pool is the String pool.

### 3.4. JIT Code Cache

The JIT compiler can compile bytecode of hot methods into machine code to reduce interpretation overhead. In HotSpot, compiled machine code is typically stored in the **code cache**, a shared native memory area for code generated within the JVM.

Multiple application threads can call the same JIT-compiled method. They share the machine code in the code cache, yet each call still maintains its own stack frame and execution state. The code cache is neither where Java objects live nor part of the heap.

When the code cache runs low on space or becomes fragmented in a way that affects runtime behavior, JIT may struggle to store new compiled code. HotSpot may emit warnings about a full code cache; the severity depends on JVM version and configuration. When investigating, examine compilation logs, JFR, and code cache flags instead of reflexively attributing every performance issue to the heap.

The JIT compiler also uses internal threads to perform compilation. These are JVM-managed threads, distinct from application threads invoking methods. Having a JIT thread compile a method does not turn application thread stacks into shared regions.

### 3.5. GC and Shared Runtime Services

The garbage collector manages the JVM heap. It tracks reachable objects, identifies reclaimable regions, and executes steps dictated by the collector's algorithm. GC threads are internal JVM threads; they operate on the shared heap and coordinate with application threads according to the collector's design.

Other runtime services also serve the whole JVM, such as the class-management system, symbolic reference linking, JIT code manager, monitor tracking structures, and native resource management systems. Exact organization varies by JVM. What matters is that they serve shared state or resources; each application thread does not own an independent copy of the heap or method area.

### 3.6. Object Monitors and Locking Mechanisms

Objects on the heap can be accessed by multiple threads. When using `synchronized`, a thread must acquire the monitor associated with the corresponding object or class. A monitor coordinates concurrent access; it does not turn the object into private data of the lock-holding thread.

If thread A holds an object's monitor, thread B attempting to enter a `synchronized` block using the same monitor must wait until it can acquire the lock. The lock-holding thread has its own execution state, while the object and monitor act as coordination resources among threads. Details such as object headers, thin locks, inflated monitors, or how lock state is stored are implementation details, not mandatory JVMS layout requirements.

`java.util.concurrent.locks.ReentrantLock`, semaphores, queues, and other synchronization primitives provide library-level coordination mechanisms. These objects are usually shared via references; their lock states and wait queues are managed by the library and runtime.

## 4. Per-Thread Components

### 4.1. PC Register

Each JVM thread has its own **PC register** (program counter register). It represents the position of the JVM instruction that the thread is executing. While the thread executes a Java method, the PC identifies the next instruction under the JVM model. While the thread executes a native method, the JVMS defines the PC value as undefined.

The PC register allows multiple threads to have independent execution positions. Thread A may be at an instruction in `OrderService.process()`, while Thread B is at an instruction in `PaymentService.charge()`. When the CPU switches execution between threads, the runtime and OS maintain enough state for each thread to resume at its exact position.

The PC register is a per-thread logical area, not a Java variable directly readable by application code. Thread dumps usually indicate which method and line a thread is at, rather than exposing a raw PC register value like a field in a Java object.

### 4.2. JVM Stack

Each thread has its own JVM stack. The stack holds frames corresponding to active method invocations on that thread. When a thread calls a method, the JVM creates a frame; when the method returns normally or exits via an uncaught exception, the frame is popped from the stack.

A frame typically includes these components:

- **Local variables:** area holding parameters and local variables used by the method. For instance methods, one slot is used for `this`.
- **Operand stack:** intermediate stack used by bytecode to fetch operands, perform operations, and place results.
- **Linking and return information:** internal data supporting dynamic linking, call completion, and returning results to the caller under the JVM model.

Example:

```java
static int calculate(int price, int quantity) {
    int subtotal = price * quantity;
    return subtotal;
}

static void processOrder() {
    int total = calculate(120, 3);
    System.out.println(total);
}
```

When `processOrder()` calls `calculate()`, the thread's stack holds a frame for `processOrder()` and a new frame for `calculate()`. Parameters `price`, `quantity`, and variable `subtotal` belong to `calculate()`'s frame. When that method returns, its frame ends and the return value is received by the caller. Another thread calling `calculate()` has an independent frame on its own stack.

Primitive local variables hold their values inside the frame. Reference local variables hold references; the referenced object typically resides on the heap. Therefore, having a reference variable on the stack does not mean the object it points to is also on the stack.

```java
final class Cart {
    int quantity;
}

static void update(Cart cart) {
    cart.quantity++;
}
```

The parameter `cart` resides in local variables of the frame while `update()` runs. The referenced `Cart` object typically resides on the heap. If two threads receive the same `Cart` reference, each thread has its parameter variable in its own frame while operating on the same object.

The JVM stack may be fixed-size or expandable depending on implementation and configuration. If a thread needs a deeper stack than permitted, the JVM may throw `StackOverflowError`. If the JVM cannot allocate a new stack for a thread, `OutOfMemoryError` may occur. These are distinct errors: one comes from exceeding stack depth/size limits, the other from failing to allocate required memory resources.

### 4.3. Native Method Stack

A thread may invoke native methods, such as code written in C/C++ via JNI. The JVM may use a native method stack to support native code execution. The JVMS permits implementations to organize the native method stack in their own way; a JVM may use a dedicated native stack or avoid separating it into an independently observable structure.

The native stack is not the JVM stack. When investigating errors involving JNI, native libraries, I/O, or OS calls, inspect both Java stacks and native stacks if tools provide them. A thread can have Java frames calling down into native code; native code can in turn call back into the JVM or Java following JNI rules.

Native code can also allocate off-heap memory, hold handles, or create native threads. These resources are not necessarily managed directly by GC like Java objects. Therefore, ample heap capacity does not mean the process cannot run out of native memory or exhaust OS resources.

### 4.4. TLAB: Per-Thread Fast Allocation Area Inside the Shared Heap

In HotSpot, a **Thread-Local Allocation Buffer (TLAB)** is a small region reserved per thread for faster object allocation. Each TLAB is part of the shared heap. A thread can usually allocate objects within its TLAB without contending on a global allocation pointer for every object.

Common points of confusion:

- A TLAB is associated with a thread, yet objects allocated from a TLAB are still heap objects.
- A TLAB is not a JVM stack and does not hold frame local variables.
- When an object escapes the thread's usage scope or is shared with another thread, it remains an ordinary heap object.
- TLAB is a HotSpot optimization; it is not a mandatory named area in the JVMS runtime data areas.

Very large objects or special cases may be allocated via other paths instead of a TLAB. Exact allocation behavior depends on the collector, object size, and implementation.

### 4.5. ThreadLocal and Per-Thread State

`ThreadLocal<T>` gives each thread its own value when accessing the same `ThreadLocal` variable. This mechanism is useful for contextual data tied to a thread's execution pass, such as correlation IDs, formatters, or helper objects that are unsafe for concurrent sharing.

```java
private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

static void handle(String requestId) {
    REQUEST_ID.set(requestId);
    try {
        processRequest();
    } finally {
        REQUEST_ID.remove();
    }
}
```

Each thread gets its own value from `REQUEST_ID`. However, `ThreadLocal` is not a new JVMS memory area alongside the heap or stack. In HotSpot and standard JDKs, data is managed via structures attached to the `Thread` object; the values it holds are still objects on the heap.

In a thread pool, a platform thread can process many requests over time. Without calling `remove()` or overwriting the value properly, data from a prior request can linger when the thread is reused, causing reference leaks or cross-request context contamination. Set values inside `try` and clear them in `finally` when the data lifecycle ends.

`ThreadLocal` provides per-thread isolation, not immutability guarantees for stored objects. If a thread stores an object reference in `ThreadLocal` and also passes that same object to another thread, the object can still be shared and requires normal synchronization.

### 4.6. Thread Objects, State, and Thread Resources

Each Java thread is represented by an object of type `java.lang.Thread` or a subclass. The `Thread` object is a Java object on the heap and can be referenced by other threads to call `join()`, check state, or perform API-permitted operations.

Do not equate the `Thread` object on the heap with the entirety of the thread's execution state. The PC, stack frames, native stack, scheduling state, and many internal structures managed by the JVM or OS live outside that Java object. One thread may hold references to shared objects; other threads may hold references to that `Thread` object itself.

A thread can also retain lifecycle-bound resources such as thread-local values, a context class loader, interrupt status, and synchronization metadata. A long-lived thread can prolong the lifetime of objects or class loaders it still references.

## 5. Platform Threads and Virtual Threads

With platform threads, one Java thread typically maps relatively directly to one native OS thread. The native thread has its own stack and OS resources; the JVM maintains the JVM stack and PC state under the thread model.

Virtual threads, introduced in Java 21, enable creating vast numbers of lighter-weight Java threads to handle many I/O-bound tasks. The JVM schedules many virtual threads onto a pool of platform threads, commonly called carrier threads. When a virtual thread pauses at an unmount-capable point, it can yield its carrier so another virtual thread can run. The stack and logical state still belong to the virtual thread; the carrier is the underlying thread executing it at a given moment.

Therefore, when working with virtual threads, distinguish:

- **Virtual thread:** concurrency unit created and managed by the application; has its own execution state, logical stack, and context.
- **Carrier/platform thread:** native thread executing a virtual thread for a span of time; one carrier can serve many virtual threads over time.
- **Heap and metadata:** remain shared JVM areas. A virtual thread does not receive a separate heap.
- **ThreadLocal:** semantics attach to the virtual thread when accessed from a virtual thread; do not treat carrier ThreadLocal data as private to the virtual thread or vice versa.

Virtual threads change scheduling and thread maintenance cost, but do not eliminate shared mutable state issues. If multiple virtual threads concurrently update a heap object, the same concurrency safety rules apply as with platform threads.

## 6. When Shared Data Is Accessed by Multiple Threads

Sharing memory lets threads exchange data quickly, yet also creates risks when concurrent reads and writes occur. Distinguish three concepts:

- **Atomicity:** whether an operation executes as an indivisible unit without interleaving.
- **Visibility:** whether modifications made by one thread become visible to other threads in a timely manner.
- **Ordering:** within what bounds operations can be reordered by the compiler or CPU.

The Java Memory Model (JMM) defines relationships between memory operations of threads. Simply referencing the same object on the heap does not establish a happens-before relationship.

### 6.1. Race Conditions with Mutable State

```java
final class Counter {
    private int value;

    void increment() {
        value++;
    }

    int get() {
        return value;
    }
}
```

If multiple threads call `increment()` on the same `Counter` instance, the result may be smaller than the total number of calls. Essentially, `value++` consists of reading the value, adding one, and writing it back. Two threads can read the same value and write the same result, losing an increment.

You can protect state with a monitor:

```java
final class SynchronizedCounter {
    private int value;

    synchronized void increment() {
        value++;
    }

    synchronized int get() {
        return value;
    }
}
```

Or use an atomic type:

```java
import java.util.concurrent.atomic.AtomicInteger;

final class AtomicCounter {
    private final AtomicInteger value = new AtomicInteger();

    void increment() {
        value.incrementAndGet();
    }

    int get() {
        return value.get();
    }
}
```

The choice depends on data invariants. `AtomicInteger` fits a single independent value; if multiple fields must be updated as a single consistent transition, locks or an appropriate synchronization design may be required.

### 6.2. Happens-Before and Visibility

Key happens-before relationships include:

- A call to `Thread.start()` happens-before any action in the started thread.
- All actions in a thread happen-before another thread successfully returns from `join()` on that thread.
- Unlocking a monitor happens-before every subsequent lock of that same monitor.
- A write to a `volatile` variable happens-before every subsequent read of that same variable in synchronization order.

These relationships allow threads to coordinate publishing and observing data. Using plain variables to share flags or state without proper synchronization can cause other threads to miss updates.

Example publishing state with `volatile`:

```java
final class Worker {
    private volatile boolean running = true;

    void stop() {
        running = false;
    }

    void runLoop() {
        while (running) {
            doOneUnitOfWork();
        }
    }

    private void doOneUnitOfWork() {
        // Perform one unit of work.
    }
}
```

`volatile` guarantees visibility and certain ordering rules for the `running` variable; it does not make compound multi-step operations atomic. To increment a counter safely, use atomic types or appropriate synchronization.

### 6.3. Thread Confinement and Immutable Objects

Not all data requires locks. Two ways to reduce contention are:

- **Thread confinement:** keep an object used by only a single thread for its needed lifetime, never sharing mutable references externally.
- **Immutability:** use objects whose state cannot change after construction and publish them safely. Multiple threads can read shared immutable objects without locking on every read.

For example, an immutable configuration object can be shared across many requests. Conversely, a mutable builder should remain thread-confined or be protected if multiple threads genuinely need to share it.

Thread confinement is a property of design and reference flow, not an automatic guarantee merely because a variable is declared local. A local variable may hold a reference that gets stored into a static field or passed to another executor; the object has then escaped confinement.

## 7. Lifecycle When Threads Use Shared Components

Trace a request through the steps:

1. The JVM has already loaded controller, service, and repository classes. Class metadata is managed in the method area under the JVM model; in HotSpot, most class metadata lives in Metaspace.
2. The request-handling thread has its own PC register and JVM stack. As it calls methods, it creates corresponding frames.
3. Frames hold parameters and local variables. If a local variable references a request object, that object typically resides on the shared heap.
4. Services may read immutable configuration or access a shared cache. If updating the cache, they must use thread-safe structures or appropriate synchronization.
5. If a method becomes hot, JIT can compile it into machine code placed in the code cache. The thread continues executing with its own private state.
6. When the request finishes, its frames are popped from the stack. Objects can only be reclaimed by GC when no live reference paths retain them.

```mermaid
sequenceDiagram
    participant A as Thread A
    participant B as Thread B
    participant S as Shared heap object
    participant C as Class metadata / code cache
    A->>C: Call loaded method
    B->>C: Call same method
    A->>S: Read or update object
    B->>S: Read or update object
    Note over A,B: Each thread has its own PC and JVM stack
    Note over S: Object remains shared on the heap
```

Two threads can call the same method and access the same object. What determines safety is not the number of stacks, but whether the object is mutated concurrently and whether operations are coordinated under the JMM.

## 8. Reading Signals from JVM Observability Tools

When investigating performance or concurrency bugs, choose tools according to the kind of state you need to observe. No single dump describes every runtime area completely.

### 8.1. Thread Dump: Observing Per-Thread State

A thread dump shows existing threads, their states, stack traces, and certain lock or wait details. It is useful when:

- Many threads are `BLOCKED` waiting on the same monitor.
- Many threads are `WAITING` or `TIMED_WAITING` on queues, conditions, I/O, or timers.
- Many threads share identical stack traces, suggesting a bottleneck or hot loop.
- One thread holds a lock while many others wait for it.
- There are too many threads or abnormally long-lived threads.

Illustrative hypothetical stack snippet:

```text
"http-worker-17" BLOCKED
    at com.example.Cache.update(Cache.java:42)
    - waiting to lock <0x00000000abc123>

"http-worker-03" RUNNABLE
    at com.example.Cache.rebuild(Cache.java:88)
    - locked <0x00000000abc123>
```

This snippet suggests `http-worker-03` holds the monitor needed by `http-worker-17`. Inspect additional threads and take multiple dumps spaced apart to verify whether the lock is held for a long time or only momentarily. A thread in `RUNNABLE` state may also be waiting on a native resource or I/O; this state does not always mean the thread is burning CPU.

You can capture a thread dump with tools such as `jcmd`:

```bash
jcmd <pid> Thread.print
```

In production, verify the exact PID and consider capture timing. A single capture is a point-in-time snapshot; multiple spaced dumps help distinguish brief waits from deadlocks or prolonged bottlenecks.

### 8.2. Heap Dump: Observing Shared Objects

A heap dump records objects and reference relationships in the heap at capture time. It helps investigate:

- Which objects occupy the most heap space.
- Why an object is not reclaimed by GC.
- Shared caches or collections growing abnormally large.
- An object retaining references to a class loader or request data for too long.
- Reference paths from GC roots to objects suspected of causing a memory leak.

A heap dump does not replace a thread dump. It shows objects and references, not a complete record of current frames for every thread. Some tools display thread-related or stack-local roots, yet the primary purpose of a heap dump remains the heap object graph.

### 8.3. GC Log: Observing Heap Management

GC logs track collection timestamps and durations, heap occupancy before/after collections, collection goals or causes, and collector-specific region metrics. When many threads create objects on the shared heap, allocation rates and object lifetimes affect GC frequency.

GC logs do not tell you fully which thread holds which object. To find retaining reference paths, combine with a heap dump. To find which threads generate CPU load or wait on locks, inspect thread dumps or JFR.

### 8.4. Java Flight Recorder: Combining Time, Threads, and Allocations

Java Flight Recorder (JFR) records runtime events over time. Depending on configuration and event types, data can help observe:

- CPU usage and thread execution time.
- Thread parking, monitor contention, and synchronization events.
- Allocations by thread or stack trace.
- GC pauses, heap usage, and collector behavior.
- Class loading, compilation, and other runtime activity.

JFR excels at correlating per-thread activity with its impact on shared resources. For example, threads may spend significant time contending on the same monitor, or one thread may allocate heavily and drive GC pressure. Verify that relevant events are enabled and recorded before concluding data is absent.

You can start a recording with `jcmd` in supported environments:

```bash
jcmd <pid> JFR.start name=runtime-diagnosis settings=profile duration=60s filename=runtime-diagnosis.jfr
```

This command illustrates a 60-second recording using the `profile` configuration. Check syntax and permissions for your deployed JDK; the profile configuration can introduce extra overhead, and output files must be protected as sensitive operational data.

### 8.5. Tool Selection Map

| Investigation Question | Tool to Start With | Reason |
|---|---|---|
| Which threads are waiting on locks or stuck? | Thread dump | Shows thread states, stack traces, and monitor info |
| Which objects retain heap or are not reclaimed? | Heap dump | Enables object graph and reference path analysis |
| How long is GC taking and how does heap fluctuate? | GC log | Records collections, pauses, and heap sizes |
| Which threads consume CPU, allocate, or contend over time? | JFR | Links runtime events to threads and stack traces |
| Which classes are loaded or why is metadata growing? | JFR, class-loading logs, and Metaspace metrics | Tracks class-loading activity and metadata areas |
| Are there signs of abnormal code cache or JIT behavior? | JFR, compilation logs, and JVM metrics | Observes compilation, code cache activity, and runtime state |

## 9. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Each thread has its own heap | The heap is shared within a JVM; objects can be referenced by multiple threads |
| Local variables are on the stack so their objects are also on the stack | Local reference variables live in frames; referenced objects typically live on the heap |
| Method area is literally Metaspace | Method area is a JVMS concept; Metaspace is how HotSpot manages most class metadata |
| Runtime constant pool is the String pool | Runtime constant pool is per class/interface; String pool is the string interning mechanism |
| TLAB is a separate heap | TLAB is a per-thread allocation buffer inside the shared heap |
| ThreadLocal makes objects thread-safe | ThreadLocal isolates values per thread; objects can still be shared if references escape |
| `volatile` makes all operations atomic | `volatile` provides visibility and ordering; compound operations like `count++` remain non-atomic |
| GC threads are application threads | GC threads are internal runtime threads coordinating on the shared heap |
| A thread dump reveals all objects on the heap | Thread dumps focus on thread states and stacks; heap dumps focus on the object graph |
| Virtual threads have separate heaps or runtime data areas | Virtual threads have independent logical execution state but still share the JVM heap and class metadata |

## 10. Walkthrough for Analyzing a Real Incident

Suppose a Java service experiences rising latency as request volume increases. CPU is not always high, waiting threads climb, and heap fluctuates sharply. You can investigate as follows:

1. **Establish scope:** record JVM version, thread type in use (platform or virtual), collector, heap configuration, and when latency began.
2. **Capture multiple thread dumps:** compare thread states, stack traces, and monitors across snapshots. Look for groups of threads waiting on the same lock or stuck at the same call.
3. **Inspect JFR:** review CPU time, monitor contention, thread parks, allocations by stack trace, and GC events around the incident window.
4. **Read GC logs:** determine whether collections are frequent, prolonged, or causing pauses aligned with latency spikes.
5. **Take a heap dump if object retention is suspected:** analyze the dominator tree, retained sizes, and paths to GC roots to find abnormally growing caches or collections.
6. **Cross-reference runtime areas:** distinguish heap pressure from Metaspace, code cache, or native memory; available heap space does not rule out native memory exhaustion.
7. **Fix the root cause and re-measure:** for contention, shrink critical sections or change concurrency structures; for excessive allocation, reduce object churn or adjust data lifecycles; for retained class loaders, fix references blocking class unloading.

Do not immediately increase thread counts when requests slow down. If the bottleneck is contention on a shared object, adding threads can increase waiting threads and lower throughput. Likewise, expanding the heap will not resolve lock contention, Metaspace leaks, or native memory exhaustion.

## 11. Post-Lesson Self-Check

1. In the JVMS model, which runtime data areas are shared among threads and which are attached to individual threads?
2. Two threads have separate local variables `cart` referencing the same `Cart` object. Which area does that object belong to? Why do private stacks not prevent race conditions?
3. How do the method area and Metaspace differ? Why should they not be treated as synonyms?
4. A TLAB is tied to a thread, so why are objects allocated in a TLAB still shared heap objects?
5. How does `ThreadLocal` isolate data per thread? Why must `remove()` be called when using thread pools?
6. A thread dump shows many `BLOCKED` threads on the same monitor. What additional evidence would you gather to identify the lock-holding thread and wait duration?
7. When the heap still has free capacity yet the process fails to allocate native memory, which areas or resources should be inspected?
8. How do virtual threads change scheduling, and which rules regarding shared objects remain unchanged?

## Takeaways

In a JVM, the heap and method area are shared areas under the specification model; the runtime constant pool belongs to the method area. Each thread has its own PC register, JVM stack, and native method stack. HotSpot introduces implementation mechanisms such as Metaspace, TLAB, and the JIT code cache, which should not be confused with the areas defined by the JVMS. Local variables may reside in stack frames while the objects they reference reside on the shared heap. Understanding this boundary between per-thread state and shared data is fundamental to diagnosing race conditions, lock contention, memory pressure, and runtime incidents using thread dumps, heap dumps, GC logs, and JFR.