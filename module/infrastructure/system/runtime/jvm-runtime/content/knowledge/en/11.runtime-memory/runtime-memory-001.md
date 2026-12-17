# Heap and Shared Data Across Threads

The heap is the memory area that holds most objects and arrays created in a JVM. Every thread in the same JVM can access the objects to which it receives a reference. Therefore, when multiple threads concurrently read or mutate an object, we need to understand how references are passed, how threads observe each other's changes, and how object lifecycles relate to the Garbage Collector (GC).

This lesson focuses on the relationship between the heap, references, and safety when sharing data across threads. It is part of exploring the JVM runtime: from memory areas, the Java Memory Model, and GC to using thread dumps, heap dumps, and Java Flight Recorder (JFR) to investigate root causes of issues.

After this lesson, you will be able to:

- Distinguish the shared heap from each thread's private stack.
- Explain why multiple threads can access the same object simultaneously.
- Identify data races, visibility bugs, and non-atomic operations.
- Choose safe data-sharing mechanisms using immutability, synchronization, volatile, atomics, or concurrent data structures.
- Explain why an object remains alive or is retained for a long time on the heap.
- Choose the appropriate runtime tools to investigate shared data and memory usage.

## 1. Where Does the Heap Sit in Runtime Memory?

A running JVM has multiple data areas serving different purposes. The JVM Specification describes runtime data areas such as the heap, method area, runtime constant pool, program counter register, each thread's Java Virtual Machine stack, and native method stacks. How a specific JVM organizes these areas in physical memory depends on the implementation.

### Heap: the shared memory area

The heap is created when the JVM starts up and is the primary memory area for allocating objects and arrays. Threads within the same JVM can access the heap. The GC manages reclaiming memory for objects that are no longer reachable from a GC root.

An important point: **a shared heap does not mean every thread automatically sees every object**. A thread can only access an object when it has a reference path to that object, directly or indirectly. References can be passed via:

- A static field or a shared object.
- A field of an object to which multiple threads hold a reference.
- Arguments or results of a task in an executor, queue, or future.
- An object passed when starting a thread.

### Stack: each thread's private execution area

Each Java thread has its own JVM stack. When invoking a method, the thread creates a stack frame containing execution information such as local variables, an operand stack, and data supporting method invocation.

For example:

~~~java
void process() {
    User user = new User("An");
    // ...
}
~~~

The local variable **user** is a reference variable belonging to the frame of the thread executing the method. The created **User** object typically resides on the heap under the JVM model. If another thread receives the same reference, both threads can access that same object.

Therefore, we must distinguish:

- **Where the reference is stored:** it may be a local variable in a stack frame, a field of an object on the heap, a static field, or another runtime structure.
- **Where the object is stored:** under the Java model, objects and arrays are allocated on the heap; the JIT compiler may optimize away some allocations via escape analysis and scalar replacement, so not every object creation statement necessarily produces a physical object living on the heap in the final machine code.

A reference variable residing on the stack does not make the object it points to a stack object.

### Conceptual diagram

~~~text
JVM process
|
+-- Heap (shared across threads)
|   |
|   +-- User object <-------------------+
|   +-- Account object                  |
|                                       |
+-- Thread A                            |
|   +-- Stack frame                     |
|       +-- variable user --------------+
|       +-- variable account -----------+
|                                       |
+-- Thread B                            |
    +-- Stack frame                     |
        +-- variable currentUser -------+
~~~

In the diagram, **user** and **currentUser** are two references in two different stack frames pointing to the same object on the heap. Mutating the object's state from one thread can affect the other thread. Whether the other thread observes that change at the expected time is a question governed by the Java Memory Model.

## 2. How Are Objects Allocated and Retained on the Heap?

Consider the code snippet:

~~~java
User first = new User("An");
User second = first;
~~~

One **User** object is created. Both reference variables point to that same object. If we execute:

~~~java
second.setName("Binh");
System.out.println(first.getName());
~~~

The output is **Binh**, because both variables reference the same object. This is **aliasing**: multiple reference paths leading to the same object.

If two threads receive **first** and **second** respectively, they are still sharing the same object. Renaming from the first thread changes the state accessed by the second thread. Without proper synchronization, concurrent reads and writes can cause a data race.

### Allocation does not imply sharing

An object created inside a method is not automatically shared across threads. If the reference is only held within the thread that created the object and never escapes that thread, the object can be considered thread-confined.

~~~java
void calculate() {
    List<Integer> values = new ArrayList<>();
    values.add(10);
    values.add(20);
    // Only the current thread uses values.
}
~~~

Conversely, when a reference is placed into a static field, a singleton, a shared queue, or a task running on a thread pool, the object can become shared data.

### Heap structure is a JVM implementation detail

The JVM Specification defines observable behavior and does not mandate a specific generational heap layout. With HotSpot and certain collectors, the heap may be organized into regions for short-lived allocations and long-term retention. For example, generational organization often refers to Eden, Survivor, and Old Generation; G1 organizes the heap into regions. Different collectors have different organizations and algorithms.

In HotSpot, threads can often allocate rapidly in a Thread-Local Allocation Buffer (TLAB), a small allocation buffer carved out of the heap. The term thread-local here describes a thread's private allocation buffer; it does not mean objects allocated inside it are always private or cannot be shared. An object published outside the thread can still be accessed by other threads.

You should not infer that an object belongs to a specific generation solely based on its lifetime in source code. Object relocation, allocation, and reclamation depend on the collector, JVM configuration, and runtime state.

## 3. Why Can Sharing Objects Across Threads Cause Bugs?

When multiple threads concurrently access mutable state, three distinct aspects must be considered:

1. **Atomicity:** can an operation be observed in an intermediate state or interleaved with another operation?
2. **Visibility:** are changes made by one thread observed by another thread according to defined memory ordering relationships?
3. **Ordering:** are the JVM, JIT, and CPU permitted to reorder operations without altering single-threaded behavior?

### Data race with a counter

~~~java
class Counter {
    private int value = 0;

    void increment() {
        value++;
    }

    int get() {
        return value;
    }
}
~~~

If two threads concurrently call **increment()** on the same instance, the **value++** operation is not atomic. Conceptually, it consists of reading the value, computing the new value, and writing it back. Two threads can both read **0**, both compute **1**, and both write **1** back. The final result is **1** even though two increments occurred.

This is a lost update. Having the **value** field be an **int** variable does not make the entire increment operation atomic.

A **data race** occurs when two threads access the same variable, at least one access is a write, and the conflicting accesses are not ordered by a happens-before relationship. Data races can cause inconsistent results, logic errors, or states unpredictable to the programmer.

### Visibility: does another thread see the change?

~~~java
class Worker {
    private boolean running = true;

    void stop() {
        running = false;
    }

    void work() {
        while (running) {
            // Do work.
        }
    }
}
~~~

If one thread runs **work()** and another thread calls **stop()**, the code above has no mechanism establishing a happens-before relationship between the write **running = false** and the read inside the loop. The worker thread is not guaranteed to observe the change as the program expects.

The JIT compiler may optimize variable reads when proper synchronization is absent. You should never rely on a thread accidentally observing a change during one run to conclude that the code is thread-safe.

## 4. The Java Memory Model and the Happens-Before Relationship

The Java Memory Model (JMM) defines the rules regarding ordering and visibility of data between threads. The JMM allows the JVM and hardware to optimize performance while defining the guarantees that multithreaded programs can rely upon.

**Happens-before** is a memory ordering relationship. If action A happens-before action B, the memory effects of A are guaranteed to be visible to B under JMM rules.

Some common relationships:

| Relationship | Guarantee |
|---|---|
| Program order | Within a single thread, an action earlier in program order happens-before an action later in program order. |
| Monitor unlock → lock | An unlock of a monitor happens-before every subsequent lock of that same monitor. |
| Volatile write → volatile read | A write to a volatile variable happens-before every subsequent read of that same variable in synchronization order. |
| Thread start | A call to **Thread.start()** happens-before any action in the newly started thread. |
| Thread join | All actions in a thread happen-before another thread detects that the thread has terminated via **join()**. |
| Transitivity | If A happens-before B and B happens-before C, then A happens-before C. |

Concurrent utility classes in **java.util.concurrent** also define memory consistency guarantees. For example, actions prior to submitting a task to an executor happen-before the execution of that task; actions inside the task happen-before the result is successfully retrieved via **Future.get()**.

### Visibility is different from atomicity

A volatile variable helps threads coordinate through a state variable and establishes proper visibility/ordering relationships. However, volatile does not turn a read-modify-write sequence into an atomic operation.

~~~java
class Counter {
    private volatile int value = 0;

    void increment() {
        value++; // Still not atomic.
    }
}
~~~

The code above can still lose increments. If you need to increment a counter safely across multiple threads, use **AtomicInteger**, a lock, or an equivalent mechanism.

## 5. Safe Ways to Share Data

There is no single mechanism suited for every case. Choose an approach that clearly expresses data ownership and update rules.

### 5.1. Prefer immutable objects

Immutable objects do not allow their observable state to change after initialization. Multiple threads can read the same object without coordinating locks for each read.

~~~java
import java.util.List;

public final class UserProfile {
    private final String name;
    private final List<String> roles;

    public UserProfile(String name, List<String> roles) {
        this.name = name;
        this.roles = List.copyOf(roles);
    }

    public String name() {
        return name;
    }

    public List<String> roles() {
        return roles;
    }
}
~~~

**final** helps guarantee final-field semantics when the constructor completes properly and **this** does not escape before initialization finishes. **List.copyOf** creates an unmodifiable list via the returned reference, preventing callers from mutating the input list after creating the profile.

However, this is only shallow immutability if elements inside the list remain mutable. For deep immutability, referenced objects must also be immutable or protected through appropriate copying and encapsulation.

### 5.2. Use synchronized to protect state and invariants

~~~java
class SafeCounter {
    private int value;

    public synchronized void increment() {
        value++;
    }

    public synchronized int get() {
        return value;
    }
}
~~~

All reads and writes to **value** use the same instance monitor. Only one thread can execute one of the synchronized methods on that instance at a time. Unlocking the monitor also establishes a happens-before relationship with the next lock on that same monitor, ensuring visibility.

If using synchronized blocks, all operations related to the same state must be protected by the same lock:

~~~java
class Account {
    private final Object lock = new Object();
    private long balance;

    void deposit(long amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }

        synchronized (lock) {
            balance += amount;
        }
    }

    long balance() {
        synchronized (lock) {
            return balance;
        }
    }
}
~~~

Locks should be encapsulated and have consistent scope. Do not lock on an object that external code could hold or unexpectedly replace. When an invariant spans multiple fields, protect the entire group of operations with the same mechanism; locking individual fields separately can still expose invalid intermediate states.

### 5.3. Use volatile for simple state

~~~java
class Worker {
    private volatile boolean running = true;

    void stop() {
        running = false;
    }

    void work() {
        while (running) {
            doOneUnitOfWork();
        }
    }

    private void doOneUnitOfWork() {
        // Process one unit of work.
    }
}
~~~

When one thread writes **false** to **running**, another thread reading this volatile variable receives visibility guarantees under the JMM. This pattern fits stop flags or simple state where each update does not depend on a multi-step read-modify-write sequence.

Do not use volatile in place of a lock when you need to protect a complex invariant or update multiple variables as an atomic transaction.

### 5.4. Use atomics for atomic operations on a single value

~~~java
import java.util.concurrent.atomic.AtomicInteger;

class AtomicCounter {
    private final AtomicInteger value = new AtomicInteger();

    void increment() {
        value.incrementAndGet();
    }

    int get() {
        return value.get();
    }
}
~~~

Classes such as **AtomicInteger**, **AtomicLong**, and **AtomicReference** provide atomic operations backed by appropriate runtime synchronization mechanisms, typically leveraging compare-and-set (CAS). They are useful for counters, simple state, and concurrently updated references.

Atomicity on a single variable does not automatically protect an invariant spanning multiple variables or multiple objects. When you need to update a group of states consistently, consider locks or redesigning the data model.

### 5.5. Use concurrent data structures

If multiple threads access a collection concurrently, standard collections like **ArrayList** and **HashMap** do not become thread-safe simply because they reside on the heap.

Use structures in **java.util.concurrent** when appropriate:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

class UserCache {
    private final ConcurrentMap<String, UserProfile> profiles =
            new ConcurrentHashMap<>();

    void put(UserProfile profile) {
        profiles.put(profile.name(), profile);
    }

    UserProfile get(String name) {
        return profiles.get(name);
    }
}
~~~

**ConcurrentHashMap** supports concurrent access with defined guarantees for its operations. However, if values in the map are mutable objects, retrieving a value safely does not mean internal mutations on that object are also safe. Mutable state inside values must be protected by its own design.

### 5.6. Thread confinement and passing copies

A simple way to avoid contention is not sharing mutable state. Each thread owns its own data, or each task receives an independent copy.

~~~java
void processRequest(Request input) {
    Request localCopy = input.copy();
    // The current task owns and mutates localCopy.
}
~~~

The copy must be genuinely detached from shared mutable objects. A shallow copy only copies references to child objects; two copies could still point to the same mutable inner data.

Thread confinement fits local variables, objects used only within a single task, or the actor model where each processing unit owns private state and receives messages.

### 5.7. ThreadLocal for thread-bound state

**ThreadLocal** gives each thread an independent value:

~~~java
private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

void handle(String requestId) {
    REQUEST_ID.set(requestId);
    try {
        process();
    } finally {
        REQUEST_ID.remove();
    }
}
~~~

This pattern can be useful for thread-bound context, but special care is needed when using thread pools. Pooled threads are typically reused across multiple tasks; failing to call **remove()** upon completion can leave the previous task's data retained and mistakenly read by a later task. ThreadLocal can also contribute to holding objects on the heap for a long time if value lifecycles are unmanaged.

## 6. Safe Publication: How Do Other Threads Receive an Object Properly?

An object may be fully initialized in one thread yet still need to be **published** through a mechanism with memory guarantees so that other threads use it properly under the JMM.

For example, writing a reference to an ordinary shared field and having another thread read it without synchronization can create a data race. The reading thread has no guarantee that it observes the initialized state as intended.

Several ways to publish safely:

- Write and read the reference via the same volatile field.
- Write inside a synchronized block and read after locking the same monitor.
- Place the object into a concurrent structure with appropriate memory consistency guarantees.
- Initialize the object in a static initializer.
- Initialize the object before calling **Thread.start()** and let the new thread access it after starting.
- Use an immutable object with proper final fields; a sound reference-passing path for all state is still required.

Example with a volatile reference:

~~~java
final class Config {
    final int timeoutMillis;
    final String endpoint;

    Config(int timeoutMillis, String endpoint) {
        this.timeoutMillis = timeoutMillis;
        this.endpoint = endpoint;
    }
}

class ConfigHolder {
    private volatile Config current;

    void install(Config config) {
        current = config;
    }

    Config current() {
        return current;
    }
}
~~~

The installing thread creates **Config** and writes the reference to the volatile field. Reading threads fetch the reference through the same volatile field. The volatile write-read relationship guarantees that initialization actions prior to the write are visible to the reading thread under the JMM.

Avoid letting **this** escape from a constructor. For instance, registering a listener using **this**, starting a thread passing **this**, or writing **this** to a static field before the constructor finishes can allow other threads to observe a partially initialized object.

## 7. The Heap and Garbage Collector When Objects Are Shared

The GC reclaims objects based on reachability, not simply on whether a thread has terminated or a local variable has gone out of source scope.

### Reachability and GC roots

An object remains reachable if there is a reference path from a GC root to that object. Common types of roots include:

- References currently in use on a thread's stack.
- Static fields and references held by loaded classes.
- References from JNI or native areas that the JVM must consider.
- Other runtime references such as monitors or internal JVM structures.

If two threads hold references to the same object, that object remains reachable as long as at least one reference path from a GC root exists. When one thread finishes, the object is not necessarily reclaimed because another thread, a cache, or a static field may still hold it.

### Sharing an object does not make it live forever

A shared object can be reclaimed once no reachable reference path from GC roots remains. Sharing merely increases the number of reference paths that can keep an object alive; it does not automatically prevent GC.

Conversely, an object that is no longer business-useful can stay alive because it is retained in:

- An unbounded cache or a cache without an eviction policy.
- Static collections accumulating data over time.
- Registered listeners or callbacks that are never unregistered.
- Task queues holding old tasks or large payloads.
- Uncleaned ThreadLocals on thread pools.
- ClassLoaders or plugin structures retained by unintended references.

These are common causes of application-level memory leaks: objects remain reachable so the GC cannot reclaim them, even though the program no longer needs them.

### Shallow size and retained heap

- **Shallow size** is the amount of memory directly occupied by an object, excluding the objects it references.
- **Retained heap** is the amount of memory that could be freed if the object or set of objects under inspection were no longer retained, based on dominator and reference-path analysis in the heap graph.

A small object such as a cache root can retain millions of child objects. Therefore, looking solely at shallow size or a class histogram may not suffice to locate where memory is retained. You need to inspect Path to GC Roots and the dominator tree in a heap dump.

### GC does not fix race conditions

The GC ensures memory lifecycle management based on reachability. The GC does not automatically lock objects, make collections thread-safe, or ensure visibility for mutable fields. An object may be managed completely correctly by the GC while the application still suffers lost updates, stale reads, or broken invariants.

## 8. Investigating Shared Data with Runtime Tools

When investigating a bug, start from the symptoms and select the appropriate observability data. A heap dump answers questions about objects retained in memory; a thread dump shows where threads are running or waiting; GC logs reveal reclamation activity; JFR helps correlate allocations, GC, locks, and thread activity over time.

The commands below use **jcmd**, **jstack**, and **jfr** from the JDK. Replace **<pid>** with the process ID of the JVM under investigation.

### 8.1. Viewing heap info and class histogram

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
~~~

**GC.heap_info** provides overview information about the heap according to the active collector. **GC.class_histogram** summarizes instance counts and memory sizes by class. A histogram helps identify classes occupying many objects or bytes, though a class having many instances is not by itself proof of a memory leak.

### 8.2. Capturing and analyzing a heap dump

~~~bash
jcmd <pid> GC.heap_dump /tmp/runtime-heap.hprof
~~~

Open the heap dump with an analysis tool such as Eclipse MAT or equivalent. Focus on:

1. Total size and classes with large retained heap.
2. The dominator tree to find objects retaining many child objects.
3. Path to GC Roots to see which references keep an object alive.
4. Collections, caches, listeners, ThreadLocals, or queues of abnormal size.
5. Comparing multiple heap dumps taken at different times if needed to confirm a growth trend.

Taking a heap dump can pause the application and create large files; account for disk space and how to protect sensitive data inside the dump. Objects on the heap may contain sensitive application information.

### 8.3. Capturing a thread dump to inspect thread data access

~~~bash
jcmd <pid> Thread.print
~~~

Or use:

~~~bash
jstack <pid>
~~~

Thread dumps help identify:

- Which methods threads are executing.
- Whether threads are **BLOCKED**, **WAITING**, or **TIMED_WAITING**.
- Which monitors are held or awaited.
- Whether multiple threads are contending on the same lock.
- Whether stack traces repeatedly appear at a bottleneck.

Thread dumps do not display all heap reference relationships. When you need to know which object retains another object, combine them with a heap dump.

### 8.4. Collecting Java Flight Recorder data

You can record a short JFR session using **jcmd**:

~~~bash
jcmd <pid> JFR.start name=runtime-check settings=profile duration=60s filename=/tmp/runtime-check.jfr
~~~

Once recording finishes, view the summary and events:

~~~bash
jfr summary /tmp/runtime-check.jfr
jfr print --events jdk.ObjectAllocationInNewTLAB,jdk.ObjectAllocationOutsideTLAB,jdk.JavaMonitorEnter /tmp/runtime-check.jfr
~~~

JFR can provide data on object allocations, GC, pause times, monitor contention, and thread activity. Depending on the JDK version, recording configuration, and enabled events, event names or fields may vary. Check **jfr summary** and the actual recording configuration before drawing conclusions.

### 8.5. Reading GC logs

On JDK 9 and later, unified logging can be enabled:

~~~bash
-Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags
~~~

When analyzing, pay attention to:

- Does heap occupancy drop significantly after GC, or does it keep climbing across multiple cycles?
- Are pause frequency and duration increasing?
- Are there signs of high allocation rates or abnormal promotion?
- Does a memory spike coincide with increased traffic or a specific task type?
- After a full GC, does remaining heap usage trend upward?

High heap usage after GC can indicate many objects are being retained, but it is not alone sufficient to conclude a memory leak. Combine heap dumps, class histograms, JFR, and knowledge of application workload.

### 8.6. Practical investigation workflow

Suppose a Java service's memory grows continuously after handling requests:

1. Establish the trend using heap used metrics, GC time, and request count.
2. Read GC logs to check whether post-collection heap occupancy trends upward.
3. Use a class histogram to find classes whose instance count or size grows abnormally.
4. Capture a heap dump and trace Path to GC Roots for representative objects.
5. Inspect thread dumps if you suspect multiple threads are holding locks or concurrently updating a shared structure.
6. Use JFR to pinpoint allocation timing, allocation sites, and related contention.
7. Cross-reference with the lifecycle of caches, listeners, tasks, request contexts, or ThreadLocals in application code.

A solid conclusion should identify which objects are growing, who holds references to them, why those references persist, and what design change will terminate that lifecycle.

## 9. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| A variable is on the stack, so the object is also on the stack. | The stack can hold references; objects are managed under the heap model. |
| A shared heap means every thread automatically accesses every object. | A thread needs a reference path to an object. |
| **int++** is an atomic operation. | Incrementing is a read-modify-write operation; atomics or synchronization are needed when shared. |
| Using volatile makes every operation on an object thread-safe. | Volatile applies to reads/writes of the volatile variable and related ordering guarantees; it does not protect arbitrary invariants. |
| Shared objects will never be garbage-collected. | Objects are reclaimed when no longer reachable from GC roots. |
| The GC fixes race conditions. | The GC manages memory; the JMM and synchronization mechanisms govern data-sharing behavior. |
| Using ConcurrentHashMap makes all value objects thread-safe. | The map protects map operations; mutable state inside values needs its own mechanism. |
| ThreadLocal cannot cause memory leaks. | Thread pools reuse threads; uncleaned ThreadLocal values can be retained for a long time. |
| A histogram with many instances proves a leak. | You must check the trend over time and the reference paths retaining the objects. |

## 10. Self-Check Exercises

### Exercise 1: Two references, one object

~~~java
User a = new User("Lan");
User b = a;
b.setName("Mai");
~~~

**Question:** What does **a.getName()** return? Why?

**Hint:** Draw the object graph and determine how many objects are created. Do both reference variables point to the same object?

### Exercise 2: Shared counter

A **Counter** instance is passed to two threads. Each thread calls **increment()** one million times. The counter field is an **int** and the method is unsynchronized.

**Question:** Can you expect the result to always be two million? Explain the role of atomicity and propose two fixes.

**Hint:** Compare **synchronized** with **AtomicInteger**. Explain why merely changing **int** to **volatile int** is still insufficient.

### Exercise 3: Publishing configuration

One thread creates a **Config** object and assigns it to an ordinary static field. Another thread reads that field while the application is running.

**Question:** Which guarantees are missing? Fix it using a volatile reference or synchronized and point out the happens-before relationship.

### Exercise 4: Unreclaimed object

An application handles requests using a thread pool. Each request puts a large object into a ThreadLocal without calling **remove()**.

**Question:** Why can the object remain reachable after the request finishes? Describe the reference path that can retain the object and how to clean up its lifecycle properly.

### Exercise 5: Interpreting runtime signals

After multiple GC cycles, post-GC heap usage steadily rises. A histogram shows increasing **SessionContext** instances. A heap dump reveals a static collection retaining these contexts.

**Question:** What is the evidence for the cause of object retention? What session expiration policy or collection bounds should be checked before fixing?

## 11. Key Takeaways When Designing Shared Data

Whenever an object can be accessed by multiple threads, clearly answer four questions:

1. Which thread owns the object and which threads are permitted to access it?
2. Is the object mutable? If so, what mechanism protects each operation and invariant?
3. Through which happens-before relationship is the reference published?
4. What condition ends the object's lifecycle so the GC can reclaim it?

Prefer immutable data or thread confinement whenever the business model allows. When mutable state must be shared, choose locks, volatile, atomics, or concurrent collections based on the kind of operations requiring protection. When the runtime shows memory growth or contention, combine GC logs, heap dumps, thread dumps, and JFR to identify the objects, reference paths, and threads acting upon them.
