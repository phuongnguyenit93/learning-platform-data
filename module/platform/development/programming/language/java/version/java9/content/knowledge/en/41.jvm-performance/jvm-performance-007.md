# Distinguishing JVM Implementation Behavior from Language Guarantees

A Java program can run across many JVMs, operating systems, and CPU architectures. Program correctness must rely on guarantees in the Java Language Specification (JLS), the Java Virtual Machine Specification (JVMS), and Java API contracts. Details such as object layout, GC algorithms, JIT compilation strategies, or when threads are scheduled belong to the implementation and may vary across runtimes or configurations.

The practical rule is: **rely on specifications to write correct logic; measure a specific runtime to optimize performance**. Behavior observed on HotSpot does not automatically become a guarantee of Java.

## 1. Four layers of contracts to distinguish

| Layer | Description | What is it used to decide? |
|---|---|---|
| Java Language Specification (JLS) | Semantics of syntax, data types, exceptions, threads, and memory model | What a Java program is allowed to do and what results may be observed |
| Java SE API specification | Contracts of library classes and methods such as Thread, CountDownLatch, Runtime | What a method guarantees to callers |
| Java Virtual Machine Specification (JVMS) | Class-file format, bytecode, abstract runtime machine, and required VM behaviors | How a conforming JVM must execute bytecode observably |
| JVM implementation | HotSpot, OpenJ9, GraalVM, or a specific runtime along with flags and platform | Execution strategies, layout, GC, JIT, scheduling, and performance characteristics |

The JLS and JVMS are related specifications, not identical ones. The JLS defines Java program semantics; the JVMS defines an abstract machine capable of executing class files. The Java SE API has its own contracts. An implementation is free to choose internal strategies as long as it satisfies the applicable specifications and contracts.

The JVMS explicitly states that it describes an abstract machine, not a concrete implementation. For example, the memory layout of runtime data areas, garbage collection algorithms, and internal bytecode optimizations are left to implementers.

## 2. Language guarantees are what programs are entitled to rely on

The following examples are guarantees that can be relied upon in portable code:

- Primitive types have specified sizes and value ranges; int arithmetic follows Java's 32-bit integer semantics, including overflow.
- Array accesses check bounds; out-of-range indices throw ArrayIndexOutOfBoundsException.
- Dereferencing null throws NullPointerException per access semantics.
- Class initialization rules, type checking, method dispatch, and exception handling are specified.
- The Java Memory Model defines synchronization relationships, happens-before, and values that reads are permitted to observe.
- An unlock on a monitor happens-before a subsequent lock on the same monitor; a volatile write happens-before a subsequent volatile read of the same variable; Thread.start and Thread.join also have specified happens-before relationships.
- API contracts such as CountDownLatch guarantee that actions before countDown happen before actions after await returns successfully.

These are properties a conforming JVM must preserve. Code can rely on them without knowing whether the runtime executes on x86, ARM, Windows, or Linux.

## 3. Implementation behaviors are not language guarantees

The following observations must not be used as correctness conditions in an application:

| Observation | Why it is not a portable guarantee |
|---|---|
| An object always has a 12- or 16-byte header | JVMS does not specify an object header or concrete field layout |
| A reference always occupies 4 or 8 bytes | Compressed oops is an implementation and configuration choice of certain JVMs |
| Every object created with new always incurs a physical heap allocation | JIT may eliminate allocations if unobservable |
| A method is JIT-compiled after exactly N calls | Compile thresholds, profiles, and tiering are implementation policies |
| GC runs immediately after System.gc() | System.gc is only a best-effort hint, not a synchronous command forcing collection |
| Unreachable objects will be cleaned up within a fixed time | Timing of GC and Cleaner depends on runtime, load, and collector |
| Thread.sleep(10) resumes the thread after exactly 10 ms | Timers and schedulers guarantee only a minimum delay per contract; resume timing depends on the system |
| Threads always execute in creation order | Schedulers provide no general FIFO guarantee |
| Fields always lie in objects in declaration order | Layout and padding are decided by the implementation |
| Stack frames always reside on the native stack | JVMS describes logical structure; physical representation is chosen by the VM |

A detail may hold on one HotSpot build and fail on OpenJ9 or another HotSpot release. If an application depends on that detail to produce correct results, the code is tightly coupled to the implementation.

## 4. JVMS describes logical structure, not mandatory physical layout

The JVMS describes runtime data areas such as heap, JVM stack, method area, and frames. This is the model needed to define bytecode behavior. The specification does not require all implementations to use the same physical layout.

For example:

- The heap is a logical area for allocating class instances and arrays; management, expansion, shrinking, and reclamation are determined by the implementation.
- A JVM stack holds a thread's frames; implementations may choose different frame representations and allocation strategies.
- The method area describes per-class data such as the runtime constant pool, field/method data, and code; physical location and management policies are not fixed to a single layout.
- A reference is a value used to access an object. No Java contract allows converting a reference into a native address to deduce layout.

Do not infer from JVMS diagrams that every local variable necessarily lives on a physical stack or that every object necessarily occupies a heap region with a fixed layout. Those are logical models, not a RAM map of every JVM.

## 5. JIT compilers may change execution while preserving semantics

A JVM may interpret bytecode, compile to native code, or combine multiple tiers. HotSpot typically uses tiered compilation: code is executed and profiled first, then compilers generate more optimized code once enough information is gathered.

Common optimizations include:

- **Inlining:** replacing a method call with the inlined body when conditions permit.
- **Dead-code elimination:** removing computations that do not affect observable results.
- **Constant folding:** precomputing expressions with constant values.
- **Escape analysis:** analyzing whether an object escapes its usage scope.
- **Scalar replacement:** replacing a non-escaping object with individual values and potentially eliminating allocation.
- **Lock elimination:** removing certain lock operations when the compiler proves an object cannot be observed by other threads.
- **Deoptimization:** falling back to less optimized code when profile assumptions no longer hold.

These optimizations do not alter the program's contract. The JIT may only apply transformations whose results remain within the set of behaviors permitted by the JLS/JVMS.

### Escape analysis is not synonymous with stack allocation

HotSpot can eliminate allocation of a non-escaping object via scalar replacement. That does not mean the object was allocated on the stack. Under optimization, the object may not exist as a physical object at all; its fields are kept in registers or another representation.

Therefore, do not write code assuming that local objects always sit on the stack or that a non-escaping object is guaranteed to have a stack address.

## 6. Object layout and compressed oops

Java does not specify header size, field order, padding, alignment, or reference size in the heap. These factors vary by:

- JVM implementation and version.
- 32-bit or 64-bit architecture.
- Heap size and startup flags.
- Compressed ordinary object pointers (compressed oops).
- How the VM aligns objects and fields.

In HotSpot, compressed oops can represent references as 32-bit offsets instead of 64-bit native pointers in certain configurations. Enabling/disabling and decoding depend on platform and heap size. Do not assume references are always 4 bytes or that all objects share the same overhead.

If you need to measure object footprint on a specific runtime, you can use Java Object Layout (JOL) in a benchmark or diagnostic environment. JOL results are measurements of the running JVM, version, flags, and platform; they are not a Java language contract.

## 7. String compact storage as an example of an implementation detail

Since Java 9, HotSpot uses Compact Strings to reduce memory for Strings containing Latin-1 characters. The implementation stores content using a byte array along with coder information instead of always using a UTF-16 char array.

This is an internal JDK/HotSpot optimization, not a public API. Application code must not assume String has a backing array field of a specific type, must not use reflection or Unsafe to depend on that layout, and must not alter Unicode handling based on whether a given string is currently stored in Latin-1.

The portable contract is that String represents a character sequence according to the Java API. How bytes/chars are stored internally may change without changing that contract.

## 8. Garbage collection: reachability semantics vs. collection timing

Java guarantees that objects no longer reachable may be reclaimed to reuse memory. However, the language does not mandate a specific collector or collection timing.

Implementations may use different collectors, such as G1, ZGC, Shenandoah, or others depending on the JDK distribution. Each collector has its own trade-offs in throughput, pauses, CPU, heap overhead, and latency.

Do not:

- Call System.gc() and assume objects have been collected.
- Use Thread.sleep() to wait for GC to finish.
- Rely on heap or process RSS shrinking immediately after a GC cycle.
- Assume every collector compacts or moves objects in the same way.
- Rely on finalization/Cleaner timing to close files, sockets, or transactions on schedule.

When resources must be released deterministically, use close(), AutoCloseable, and try-with-resources. GC is a memory management mechanism, not a deterministic resource management API.

When diagnosing a collector, measure the real runtime using GC logs, JFR, or tools from the running JDK. Numbers from one collector do not automatically apply to another collector.

## 9. Scheduling and timing are not synchronization

The JLS specifies synchronization relationships, not which thread always runs first or how much CPU time it gets.

Thread.sleep and Thread.yield do not establish happens-before, do not flush all writes, and do not guarantee another thread has run. Sleep merely pauses a thread according to a timer/scheduler; when the thread resumes also depends on the OS and CPU resources.

Do not use code like:

~~~java
sharedValue = 42;
Thread.sleep(10);
System.out.println(sharedValue);
~~~

to publish data to another thread. Use volatile, synchronized, Lock, CountDownLatch, Future, or an appropriate concurrency primitive.

In concurrent code, prove happens-before relationships instead of relying on results observed in a single run. A test that fails to reproduce a race condition does not prove the code has no data race.

## 10. Java example: relying on contracts, not scheduling

The following example uses CountDownLatch to publish data between two threads. The CountDownLatch contract specifies that actions before countDown happen before actions after await returns successfully.

Create file **JvmContractDemo.java**:

~~~java
import java.util.concurrent.CountDownLatch;

public class JvmContractDemo {
    private static int sharedValue;
    private static final CountDownLatch PUBLISHED =
            new CountDownLatch(1);

    public static void main(String[] args) throws InterruptedException {
        Thread writer = new Thread(() -> {
            sharedValue = 42;
            PUBLISHED.countDown();
        });

        writer.start();
        PUBLISHED.await();

        System.out.println("value after latch: " + sharedValue);
        writer.join();

        int[] values = new int[1];
        try {
            int ignored = values[1];
            throw new AssertionError("Array bounds must be checked");
        } catch (ArrayIndexOutOfBoundsException expected) {
            System.out.println("array bounds: enforced");
        }

        System.out.println("VM implementation: "
                + System.getProperty("java.vm.name"));
        System.out.println("max heap bytes: "
                + Runtime.getRuntime().maxMemory());
    }
}
~~~

Compile and run:

~~~bash
javac --release 9 JvmContractDemo.java
java JvmContractDemo
~~~

The first two lines have fixed outputs per the Java contract:

~~~text
value after latch: 42
array bounds: enforced
~~~

The last two lines reflect the running runtime and configuration:

~~~text
VM implementation: <depends on JVM vendor and build>
max heap bytes: <depends on JVM options and environment>
~~~

CountDownLatch provides the synchronization relationship; the code does not depend on whether the writer runs fast or slow. Array bounds checking is a specified language/JVM behavior. VM name and max heap are merely environment information, and must not be hardcoded as expected values in portable tests.

## 11. Portable testing vs. implementation-specific testing

Distinguish test goals:

| Test type | What it can assert |
|---|---|
| Unit test per JLS/API | Logical results, exceptions, visibility, and method contracts |
| Concurrency test with proper synchronization | Required invariants and happens-before relationships |
| Performance benchmark | Throughput/latency/allocation on a documented runtime and configuration |
| VM diagnostic test | Flags, GC, JIT, or layout of a specific implementation |
| Cross-JVM test | Whether code adheres to contracts across multiple implementations |

In portable unit tests, do not assert:

- Exact object sizes.
- Memory addresses or field offsets.
- When GC runs.
- Number of invocations before JIT compilation.
- Exact Thread.sleep duration or scheduling.
- Thread execution order without synchronization.
- A fixed speed for a method across all machines.

You may write separate tests for HotSpot or OpenJ9 if the product genuinely depends on a specific implementation. When doing so, document vendor, version, architecture, flags, and why verification is required. Do not mix implementation-specific assertions into portable test suites.

## 12. Measuring performance without mistaking measurements for guarantees

Performance is a property of the workload and environment, not a fixed constant of the Java language.

When benchmarking:

1. Record JDK vendor, version, JVM name, OS, CPU, memory, and flags.
2. Use JMH or an appropriate harness instead of a hand-written nanoTime loop.
3. Include warm-up, measurement iterations, and forks.
4. Use representative inputs, avoiding dead-code elimination and constant folding skewing the measurement target.
5. Measure allocation/GC alongside throughput and latency.
6. Inspect p95/p99 if the application is sensitive to tail latency.
7. Re-run on the actual runtime, heap, and collector used in deployment.
8. Do not turn benchmark results from one machine into code correctness limits.

For example, if an object allocation is eliminated by HotSpot in a benchmark, that does not mean every JVM eliminates it. Conversely, a benchmark showing allocation occurring does not prove other implementations behave identically.

## 13. Tools for observing a specific implementation

Useful tools for answering questions about the running runtime:

- java -version: vendor, version, and VM build.
- java -XshowSettings:vm -version: selected VM configuration details.
- jcmd PID VM.flags: active flags on the process, if provided by the JDK.
- JFR: CPU samples, allocation, GC, thread parking, and I/O.
- GC logging: observing collector, pauses, and heap behavior.
- JOL: measuring object layout on the running runtime.

`-XX` flags and certain diagnostic commands depend on implementation/vendor/version. Use them to investigate and tune the target environment; do not embed assumptions about HotSpot-specific flags into portable application logic.

## 14. Common reasoning errors

**A reproducible result on my machine must be a Java guarantee.** Reproducibility only shows how that runtime and workload behaved. To know guarantees, consult the JLS, JVMS, or API specifications.

**JVMS mentions a heap and stack, so every object sits exactly as drawn.** The JVMS describes abstract runtime areas; physical layout and representation are up to the implementation.

**Every new object incurs a physical allocation.** The JIT can eliminate unobservable allocations via escape analysis and scalar replacement.

**Sleeping long enough means another thread sees the data.** Sleep/yield have no synchronization semantics. Use a mechanism that establishes happens-before.

**Once System.gc() is called, GC must run.** It is a best-effort request; do not use it for correctness or test timing conditions.

**Object headers and references have fixed sizes.** There is no portable guarantee regarding physical object/reference layout or size.

**Fast benchmarks on HotSpot prove code is fast on every JVM.** JIT, GC, layout, compilers, and hardware can differ. Benchmarks must state their environment.

**A test showing no race condition means there is no data race.** Race behavior can be rare or timing-dependent. Analyze synchronization and happens-before.

## 15. Checklist when reading a claim about the JVM

- Identify whether the claim comes from the JLS, JVMS, Java SE API, or implementation documentation.
- Check the applicable conditions and versions.
- Distinguish observable behavior from internal runtime execution.
- Check whether the claim depends on vendor, collector, JIT, flags, or architecture.
- For concurrency, trace happens-before edges rather than inferring from timing.
- For performance, benchmark on the target runtime and record full configuration.
- For object layout, treat it as an implementation-specific measurement.
- Do not use an empirical observation to extend Java's contract.
- Write portable tests against guarantees; separate diagnostic tests per implementation when needed.

The safe mental model keeps two layers distinct: specifications determine program correctness; implementations determine how performance is achieved. When switching JDKs or platforms, code written to specification preserves its semantics, while measurements and internal optimizations may change.

## References

- [Java Language Specification, Chapter 17 — Threads and Locks](https://docs.oracle.com/en/java/javase/24/docs/specs/jls/jls-17.html)
- [Java Virtual Machine Specification, Chapter 2 — The Structure of the JVM](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-2.html)
- [Java Virtual Machine Specification, Section 2.7 — Representation of Objects](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-2.html#jvms-2.7)
- [CountDownLatch — Java SE API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/CountDownLatch.html)
- [Java HotSpot VM Performance Enhancements — Java SE 24](https://docs.oracle.com/en/java/javase/24/vm/java-hotspot-virtual-machine-performance-enhancements.html)
