# Distinguishing JMM Visibility from CPU Caches, GC Barriers, and Safepoints

## 1. Four Frequently Confused Concepts

When one thread writes data and another thread reads it, the critical question is: **what guarantees that the reading thread sees the written value in the order the program requires?** The Java Memory Model (JMM) answers this question with rules on memory actions and *happens-before* relationships.

Meanwhile, CPU caches, memory ordering, GC barriers, and safepoints solve problems at different layers:

| Concept | Operating layer | Primary purpose | Automatically creates happens-before for application code? |
|---|---|---|---|
| JMM visibility | Java semantics | Determines which written values a thread is allowed to observe | Yes, when a JMM-defined synchronization relationship exists |
| CPU cache coherence | Hardware | Maintains consistency of cache-line copies across cores | No |
| CPU/compiler memory ordering | Compiler and CPU | Controls load/store order and execution optimizations | Only when the JVM uses it to implement a Java synchronization operation |
| GC read/write barrier | Garbage collector / JVM runtime | Tracks or transforms references so the collector manages objects safely | No; not an application synchronization mechanism |
| Safepoint / handshake | JVM runtime | Brings threads to a safe state for runtime operations | No; does not replace `volatile`/locks |

One word easily causes confusion: *barrier*. A memory barrier/fence is a concept about memory access ordering. A GC barrier is code inserted around reference reads/writes to assist the collector. A synchronization barrier like `CyclicBarrier` is a thread coordination construct. Their names sound similar, yet their semantics differ.

The JMM is the contract Java programs must follow. Cache protocols, instruction fences, GC barriers, and safepoints are implementation mechanisms the JVM may use to satisfy that contract or perform other runtime work. Do not assume a lower-layer mechanism automatically creates Java-layer guarantees.

## 2. How Does the JMM Define Visibility?

### 2.1. The JMM Is a Semantic Model, Not a Diagram of Physical RAM

The JMM describes which values a thread can observe when multiple threads access shared data. It permits the compiler and CPU to optimize programs while constraining observable results so properly synchronized code works correctly.

Do not picture the JMM as a rule that "every write must immediately flush data out to main RAM". On modern systems, data can reside in registers, caches, store buffers, or other storage tiers. The JMM does not require applications to manage these layers directly.

Instead, the JMM defines ordering relationships between program actions. When an appropriate happens-before relationship exists, the reading thread must observe the effects of preceding write actions according to the model's rules.

### 2.2. What Is a Data Race?

A data race occurs when two threads have conflicting accesses to the same variable, at least one access is a write, and those accesses are not ordered by a happens-before relationship.

Example:

```java
final class SharedValue {
    int value;
}

SharedValue shared = new SharedValue();

// Thread A
shared.value = 42;

// Thread B
int observed = shared.value;
```

Without synchronization connecting these two operations, thread B may read an old value. There is no guarantee B will see 42 merely because A executed the assignment earlier in wall-clock time.

A data race does not mean the JVM must return a random value on every run. It means the program lacks the necessary visibility/ordering guarantees; compiler and CPU optimizations can produce results different from reading source code sequentially.

### 2.3. Happens-Before

Happens-before is a partial ordering relationship. If action A happens-before action B, A's effects are guaranteed visible to B under the JMM.

Important rules:

- **Program order:** within a single thread, an action earlier in program order happens-before a later action according to JMM rules.
- **Monitor rule:** unlocking a monitor happens-before every subsequent lock on the same monitor.
- **Volatile rule:** writing to a `volatile` variable happens-before every subsequent volatile read of that same variable in synchronization order.
- **Thread start:** calling `Thread.start()` happens-before all actions in the started thread.
- **Thread join:** all actions in a thread happen-before another thread detects that thread's termination via a successful `join()`.
- **Transitivity:** if A happens-before B and B happens-before C, then A happens-before C.

Happens-before is not synonymous with one thread's wall-clock timestamp being earlier than another's. It is a semantic relationship used to determine visibility and ordering.

### 2.4. Without Happens-Before, Visibility Cannot Be Assumed

One thread may run after another according to logs or a wall clock and still have no JMM-recognized synchronization relationship. `Thread.sleep()`, `Thread.yield()`, or raising priority does not automatically create happens-before.

Similarly, a GC cycle having just run or the JVM having passed a safepoint is not a way to publish application data. Relying on timing events instead of synchronization is a design flaw.

## 3. Java Mechanisms That Create Happens-Before

### 3.1. `volatile`

Writing to a `volatile` variable and a subsequent volatile read of the same variable establish a synchronization relationship. This is commonly used to publish state or references.

Example:

```java
final class Configuration {
    int timeoutMillis;
    String endpoint;
}

final class ConfigHolder {
    private volatile Configuration current;

    public void publish(Configuration config) {
        config.timeoutMillis = 3000;
        config.endpoint = "https://service.example";
        current = config; // volatile write
    }

    public Configuration read() {
        return current; // volatile read
    }
}
```

If a reading thread reads the new reference from the `volatile` field, configuration writes occurring before the volatile write are published under happens-before. The reader can see fields initialized before the reference was published.

`volatile` does not make all operations on an object atomic. If multiple threads concurrently modify `config.timeoutMillis` after publication, proper synchronization is still needed.

### 3.2. `volatile` Does Not Make Read-Modify-Write Atomic

Example:

```java
private volatile int count;

void increment() {
    count++;
}
```

`count++` consists of reading, adding, and writing. Two threads can read the same value and overwrite each other's results. `volatile` guarantees visibility/ordering semantics of individual volatile reads/writes, yet does not turn the whole sequence into an atomic operation.

Use `AtomicInteger`, `LongAdder`, or a lock depending on requirements:

```java
private final java.util.concurrent.atomic.AtomicInteger count =
    new java.util.concurrent.atomic.AtomicInteger();

void increment() {
    count.incrementAndGet();
}
```

### 3.3. `synchronized` and Monitors

Unlocking a monitor happens-before the next lock on the same monitor. This is the foundation for protecting shared state:

```java
final class Counter {
    private int value;

    public synchronized void increment() {
        value++;
    }

    public synchronized int get() {
        return value;
    }
}
```

Both methods use the monitor of `this`. When thread A exits `increment()` and unlocks the monitor, thread B acquiring the same monitor in `get()` sees the writes performed before unlock under the JMM.

### 3.4. Thread Start and Join

```java
int[] result = new int[1];

Thread worker = new Thread(() -> {
    result[0] = 99;
});

worker.start();
worker.join();

System.out.println(result[0]);
```

Actions before `start()` are ordered before actions in the new thread. When `join()` returns because `worker` terminated, `worker`'s actions happen-before subsequent actions in the thread calling `join()`.

There is no need to make `result[0]` `volatile` in this example if the main thread reads only after `join()` completes and there are no other concurrent accesses.

### 3.5. Other Concurrency APIs

Abstractions in `java.util.concurrent` typically define their own memory consistency effects. For example, submitting tasks to an `ExecutorService` or synchronizing via `CountDownLatch`, `Semaphore`, `Lock`, `Future.get()`, or concurrent collections carries documented publication/visibility rules.

When using an abstraction, rely on that API's memory consistency guarantees. Do not guess solely from method names or current implementation behavior.

## 4. CPU Cache Coherence Is Not Equivalent to JMM Visibility

### 4.1. Why Do CPUs Have Caches?

CPUs use multiple levels of cache to reduce data-access latency. Multiple cores can hold copies of the same cache line. Cache coherence protocols coordinate copies so cores do not observe inconsistent data under the architecture's rules.

This is necessary, yet it does not replace the JMM. Cache coherence mainly addresses hardware cache-line consistency; it does not by itself define Java operation ordering or prevent compilers from moving reads/writes.

### 4.2. Compilers Can Also Reorder

Before the CPU runs code, `javac` and the JIT can transform a program as long as observable behavior allowed under Java semantics is preserved. In an unsynchronized program, a write may be kept in a register, eliminated, coalesced, or reordered relative to source code by the compiler if the changes do not violate JMM guarantees.

Example:

```java
class Holder {
    int data;
    boolean ready;
}
```

Writer thread:

```java
holder.data = 42;
holder.ready = true;
```

Reader thread:

```java
if (holder.ready) {
    System.out.println(holder.data);
}
```

If `ready` is not `volatile` and no other synchronization exists, the reader can see `ready == true` yet still have no guarantee of seeing `data == 42`. The JMM does not mandate visibility order between the two threads in this data-race scenario.

Fix with volatile publication:

```java
class Holder {
    int data;
    volatile boolean ready;
}
```

The writer writes `data` before the volatile write `ready`; the reader reads volatile `ready` and only reads `data` after seeing `true`. Volatile write/read creates the required happens-before relationship.

### 4.3. Store Buffers and Memory Ordering

CPUs can use store buffers to defer making stores visible to other cores. A core can continue executing after placing a store into the buffer. Different CPU architectures have different hardware memory models.

x86-64 generally has stronger ordering than some ARM architectures, yet Java code should never be written against assumptions of a specific ISA. The JMM lets the JVM emit appropriate instructions/fences per architecture to preserve Java semantics.

### 4.4. Cache Lines Are Not Java Variables

Two Java fields can share the same cache line or sit on different cache lines. False sharing occurs when cores update independent variables that happen to reside on the same cache line, generating coherence traffic and hurting performance.

False sharing is a hardware performance issue; it neither creates nor breaks happens-before. Padding or data layout adjustments can reduce cache-line contention, yet do not replace synchronization when a data race exists.

## 5. Memory Barriers/Fences Are Used by the JVM to Implement the JMM

### 5.1. Barriers at the Compiler and CPU Layers

Memory barriers/fences are ordering constraints on memory accesses. Compiler barriers prevent certain compiler transformations; CPU fences/ordered instructions prevent or restrict the CPU from observing loads/stores in undesirable orders.

The JVM can use these mechanisms when compiling volatile accesses, monitor enter/exit, atomic operations, or other memory-ordering APIs.

### 5.2. Acquire and Release

Conceptually:

- **Release:** operations preceding the release are not allowed to be observed as occurring after the release.
- **Acquire:** operations following the acquire are not allowed to be observed as occurring before the acquire.
- **Full fence:** imposes stronger ordering constraints in both directions between operations before and after the fence.

These names describe ordering, not necessarily a single instruction on every CPU. The JVM may emit specific instructions, instruction sequences, lock prefixes, or other mechanisms depending on the architecture.

### 5.3. Not Every `volatile` Maps to the Same Fence Instruction

The implementation cost of `volatile` depends on:

- CPU architecture and hardware memory model.
- Operation type (`volatile` read vs. write).
- Compiler and JDK version.
- Surrounding optimizations.
- Instruction set and how the JVM lowers intermediate representations.

A volatile access may need fewer instructions on one architecture and stronger ordering instructions on another. Never claim as a universal rule that "`volatile` always flushes cache" or "`volatile` always emits a full fence".

### 5.4. Java Has Multiple Memory Ordering Levels

Beyond `volatile` fields, `VarHandle` and certain atomic APIs offer access modes such as plain, opaque, acquire, release, and volatile. Each mode carries its own ordering guarantee.

Use weaker modes only when you thoroughly understand the contract and have measured justification. When uncertain, use `volatile`/locks or concurrency APIs with clear semantics first.

## 6. What Is a GC Barrier?

### 6.1. Purpose of GC Barriers

Garbage collectors need to know which objects reference which other objects to identify live objects, manage generational heaps, or move objects safely. Some collectors must insert extra operations around reading/writing references. These operations are commonly called **GC barriers**.

GC barriers serve the GC algorithm. They are not a way for applications to publish state between two threads and do not automatically create happens-before relationships under the JMM.

A GC barrier can be emitted into machine code whenever the application reads or writes a reference field. It may run very frequently, yet its goal is preserving collector invariants, not business synchronization.

### 6.2. Write Barriers in Generational GCs

In generational collectors, objects are often separated by age or region. When an object in the old area references an object in the young area, the collector needs to know about this reference edge so it does not miss live objects when collecting only the young generation.

A post-write barrier may mark a corresponding card in a card table after writing a reference. The collector uses remembered sets / card tables to locate edges from uncollected regions into the region being collected.

Conceptual example:

```java
oldObject.child = youngObject;
```

After the reference write, the GC barrier may mark the memory card containing the `child` field so the collector knows that area must be scanned during an appropriate collection.

Specific barriers and remembered-set structures depend on the collector. Not every collector uses the same card table or strategy.

### 6.3. SATB Pre-Write Barriers

Some concurrent collectors use Snapshot-At-The-Beginning (SATB) algorithms. Before overwriting a reference, a pre-write barrier may record the old value into a buffer so concurrent marking does not miss objects belonging to the preserved snapshot.

Conceptual example:

```java
node.next = replacement;
```

Before replacing `next`, the collector may need to record the old reference. This preserves marking correctness while application threads continue mutating the object graph.

An SATB barrier does not mean the Java assignment is published to another thread. It merely assists the collector in tracking the object graph during concurrent marking.

### 6.4. Read/Load Barriers

Some collectors use read barriers when the application loads a reference from a field or array. The barrier can check reference state, remap pointers, or support concurrent relocation/compaction.

ZGC is an example of a collector using load barriers and colored pointers in its corresponding designs/releases. Details evolve across JDKs and ZGC modes. Do not generalize one collector's implementation into a universal rule for all GCs.

### 6.5. GC Barriers Have Cost but Are Not Synchronization Barriers

GC barriers may involve branches, extra loads/stores, buffer updates, or atomic operations. These operations can affect performance and sometimes use hardware primitives with ordering.

However, their purpose is ensuring the collector does not lose track of objects and handles references or relocation properly. They do not protect business invariants such as "thread B must see the updated balance after thread A updates it".

Never omit `volatile` or locks thinking a GC barrier already makes reference writes "visible". GC barriers and JMM synchronization have different contracts.

## 7. Safepoints and Thread Handshakes

### 7.1. What Is a Safepoint?

A safepoint is a HotSpot runtime mechanism to bring Java threads to a state where the JVM can perform global operations or operations requiring consistent thread state.

At a safepoint, the runtime knows each thread's execution location and live references according to required metadata. This supports GC, deoptimization, certain runtime operations, and diagnostic tools.

Safepoints are a JVM implementation mechanism, not a synchronization keyword or API in the Java Memory Model.

### 7.2. Stop-the-World

Certain GC phases or runtime operations require pausing Java threads for a duration. This is stop-the-world (STW). The JVM requests threads to reach a safepoint, performs the needed work, and then lets them resume.

STW does not mean every collector pauses the entire application for the entire GC cycle. Concurrent collectors can alternate brief STW pauses with phases running concurrently alongside application threads.

### 7.3. Safepoint Polls

The JIT can insert safepoint polls into compiled code at suitable locations. When the JVM requests a safepoint, threads detect the request at a poll or at another safe state transition point.

Not every bytecode has its own poll. The compiler and runtime pick locations ensuring threads can pause with enough metadata for the JVM to resume cleanly afterward.

### 7.4. Thread Handshakes

Some operations only require a single thread or subset of threads to perform a handshake, rather than bringing the entire JVM to a global safepoint. Handshakes allow the JVM to ask a thread to perform an action at that thread's own safe point.

Supported mechanisms and scope depend on JDK/HotSpot. Both handshakes and safepoints are runtime mechanisms; do not treat them as synchronization signals between application threads.

### 7.5. Safepoints Do Not Create Happens-Before for Application Data

Suppose thread A writes a plain field, then the JVM executes a safepoint, and then thread B runs. You cannot rely on the safepoint to conclude B is guaranteed by the JMM to see the value A wrote.

Safepoints can alter timing and force runtime thread coordination, yet they do not create application-defined synchronization edges like volatile write/read or monitor unlock/lock.

When data must be published, use `volatile`, `synchronized`, locks, atomics, or concurrency APIs with memory consistency guarantees.

## 8. Comparing Across Three Scenarios

### 8.1. Reader Does Not See New Data

```java
class Message {
    int payload;
    boolean ready;
}
```

Writer:

```java
message.payload = 7;
message.ready = true;
```

Reader:

```java
if (message.ready) {
    consume(message.payload);
}
```

If both fields lack synchronization and are accessed concurrently, the reader may fail to see the expected value. CPU cache coherence or a GC cycle does not fix this data race.

Fix with volatile publication:

```java
class Message {
    int payload;
    volatile boolean ready;
}
```

The writer writes `payload` before the volatile write `ready = true`; the reader reads volatile `ready` and then reads `payload`. The happens-before relationship provides the needed visibility.

### 8.2. GC Needs to Remember a Reference Edge

```java
oldContainer.child = youngItem;
```

A GC barrier may mark a card or update a remembered set so the collector knows the old object references the young object. This says nothing about whether another thread is allowed to read `child` without synchronization.

If another thread reads/writes `child` concurrently, the application must still obey the JMM.

### 8.3. GC or Runtime Needs a Safepoint

The JVM may request threads to reach a safepoint to perform a GC phase or deoptimization. Threads pause and resume from a valid state. This supports the runtime, yet is not a protocol for publishing a Java variable between two threads.

## 9. Memory Visibility, GC Barriers, and Safepoints Can Co-Occur

A single reference write can simultaneously involve multiple layers:

1. Java code writes a reference field.
2. The JMM requires ordering/visibility if the field or publication path has synchronization.
3. The JIT emits loads/stores and memory ordering matching the semantics.
4. A GC barrier may mark a card, write an SATB buffer, or handle relocation.
5. A safepoint/handshake may occur afterward for the runtime to perform other work.

These are distinct responsibilities. The JVM can optimize or combine instructions at the machine level, yet the semantics of each mechanism must still be preserved.

For example, a `volatile` reference write may require both JMM ordering and a GC write barrier to maintain remembered sets. That does not mean the GC barrier creates volatile semantics; volatile semantics come from the `volatile` operation and how the JVM implements it.

## 10. How to Properly Diagnose Issues

### 10.1. When Visibility Bugs Are Suspected

- Identify which variables are accessed by multiple threads.
- List all reads/writes and the threads executing them.
- Find happens-before relationships between writers and readers.
- Inspect `volatile`, monitors, locks, atomics, thread start/join, or concurrency APIs.
- Use `jcstress` to explore competing outcomes in small tests.
- Do not use `sleep()` to "give the other thread time to write".

For instance, a test may run thousands of times without observing a bad outcome yet still have a data race. Testing does not replace JMM proof.

### 10.2. When GC Barrier Cost Is Suspected

GC barriers are implementation details; they usually cannot be diagnosed merely by reading Java source code. You can:

- Compare allocations, GC pauses, and throughput across representative workloads.
- Inspect GC logs and JFR to understand what the collector is doing.
- Use profilers/assembly when analyzing load/store barrier cost in hot paths.
- Compare the exact JDK, collector, and CPU.
- Avoid switching collectors merely because barriers exist; profile to prove they are the bottleneck.

### 10.3. When Safepoint Pauses Are Suspected

With HotSpot unified logging, you can enable logs:

```bash
java -Xlog:safepoint=info,gc*=info:file=runtime.log:time,uptime,level,tags -jar app.jar
```

Depending on the JDK, you can increase detail:

```bash
java -Xlog:safepoint*=debug:file=safepoint.log:time,uptime,level,tags -jar app.jar
```

Read the following information:

- When the JVM entered and exited the safepoint.
- Time spent waiting for threads to reach the safepoint.
- Time spent executing the safepoint operation itself.
- Total observed pause duration.
- Which thread or state slowed reaching the safepoint, if logged.

Tag names and log fields vary across JDKs. Do not copy syntax from one JDK release without checking the running runtime.

### 10.4. Combining JFR and Thread Dumps

You can capture a JFR recording:

```bash
jcmd <pid> JFR.start name=runtime-sync settings=profile duration=60s filename=runtime-sync.jfr
jfr summary runtime-sync.jfr
```

Available JFR events depend on the JDK and recording configuration. Safepoint-related events may include `jdk.SafepointBegin`, `jdk.SafepointEnd`, or state synchronization events on some releases. Inspect the recording's event metadata rather than assuming every name exists.

Capture a thread dump when needed:

```bash
jcmd <pid> Thread.print -l
```

Thread dumps help locate blocked threads, lock owners, or abnormal stacks. They do not prove a happens-before relationship and do not replace JMM analysis.

## 11. Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| CPU cache coherence guarantees every thread sees every write in source order | Coherence does not replace the JMM, compiler ordering, or synchronization |
| `volatile` only "flushes caches" | `volatile` defines ordering/visibility semantics; the JVM implements it per CPU |
| Every memory barrier is a GC barrier | Memory fences and GC read/write barriers serve different purposes |
| GC write barriers make reference writes safe across threads | They serve the collector; applications still need synchronization under the JMM |
| Once GC finishes, every thread sees the latest writes | GC does not create a publication protocol for application variables |
| A safepoint is Java's global lock | A safepoint is a runtime mechanism, not a monitor or happens-before rule |
| `Thread.sleep()` creates visibility | `sleep` does not by itself create happens-before |
| `volatile` makes `count++` atomic | Read-modify-write requires atomic APIs or locks |
| A test not reproducing stale reads proves code is thread-safe | Data races can occur rarely; JMM analysis is required |
| All GCs use the same write/read barriers | Barriers depend on collector and JDK |
| Every GC pauses the whole application for the entire cycle | Concurrent collectors can interleave STW and concurrent phases |
| Safepoint pauses can replace latches/locks | Safepoints are not an application thread-coordination API |

## 12. Process for Choosing the Right Mechanism

When encountering an issue that appears related to "visibility", ask in order:

1. **Is this application data or GC reference tracking?** If application data, start with the JMM. If collector behavior, inspect the algorithm and GC logs.
2. **Is there a data race?** List conflicting reads/writes and happens-before relationships.
3. **Which publication mechanism fits?** `volatile` for simple state; `synchronized`/`Lock` for multi-operation invariants; atomics for atomic updates; concurrent utilities where suitable.
4. **Is it purely a hardware performance issue?** If correctness holds yet throughput is low, inspect false sharing, cache misses, memory bandwidth, and profilers.
5. **Is there GC barrier cost?** Compare collectors/JDKs and inspect assembly or profilers if needed.
6. **Are there safepoint pauses?** Read safepoint logs/JFR and separate time-to-safepoint from time inside the safepoint operation.
7. **Verify with tests and measurements:** use `jcstress` for concurrency outcomes and JMH/JFR for performance, each tool for its proper purpose.

Do not try to fix visibility bugs by switching collectors, increasing heap, calling `System.gc()`, adding `sleep()`, or relying on safepoints. None of those actions establish the synchronization relationships required by the JMM.

## 13. Key Takeaways

The JMM defines visibility and ordering through happens-before. `volatile`, monitors, thread start/join, and concurrency APIs create specified synchronization relationships. CPU cache coherence merely maintains cache-line consistency; compiler and CPU memory ordering are lower-layer mechanisms the JVM uses to implement Java semantics.

GC read/write barriers serve collector algorithms: remembered sets/card marking, SATB, or relocation/load barriers depending on the GC. They do not replace `volatile` or locks. Safepoints and thread handshakes help the JVM execute runtime operations safely; they are not publication mechanisms for application data either.

When diagnosing, first determine whether the issue belongs to JMM visibility, CPU performance, GC barrier cost, or safepoint pauses. Use JMM analysis and `jcstress` for correctness; profilers/assembly for instruction cost; GC logs/JFR for collector behavior; and safepoint logs for pauses. Choosing the right layer avoids fixes that leave the root cause unresolved.
