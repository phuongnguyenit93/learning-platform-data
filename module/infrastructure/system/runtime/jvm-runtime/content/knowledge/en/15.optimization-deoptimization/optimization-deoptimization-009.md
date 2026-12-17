# Distinguishing Guaranteed Java Semantics from Non-Guaranteed Optimizations

Java is designed so programs can run across multiple JVMs, operating systems, and CPU architectures. To achieve that goal, the Java specifications define the behavior a program is allowed to observe, while leaving compilers and runtimes free to choose efficient implementations. A method may be executed by the interpreter, compiled by the JIT, inlined, optimized based on profiling, or deoptimized when assumptions no longer hold. Those choices can vary across runs without changing guaranteed Java semantics.

When reading or optimizing code, distinguish three layers:

1. **Semantic guarantees:** behavior specified by the Java Language Specification (JLS), Java Virtual Machine Specification (JVMS), Java Memory Model (JMM), and API contracts.
2. **Implementation details:** how a specific JVM realizes that behavior, such as HotSpot using TLABs, C1/C2, code cache, compressed oops, or a particular GC strategy.
3. **Observed performance outcomes:** execution time, allocation rate, throughput, latency, and CPU/memory usage on a specific workload.

Do not turn an observed optimization into a language guarantee. The JIT may inline a method today yet not inline it on another JDK; an object may be scalar-replaced in a benchmark yet allocated for real after a code edit; a loop may run smoothly on a developer machine yet expose a data race on another architecture. Writing correct code starts with Java contracts, followed by measuring performance and checking the deployed implementation.

## 1. Three layers: specification, implementation, and observation

### 1.1 What does the specification define?

The JLS specifies syntax, types, expression evaluation order, exceptions, variable initialization, constructors, class initialization, and Java program semantics. The JVMS specifies the virtual machine model, class files, bytecodes, frames, operand stack, linking, loading, and execution. The JMM specifies memory relationships across threads, including happens-before, `volatile`, monitors, and `final`-field semantics. The Java API specification defines the behavior of library classes and components.

These specifications form the contract. Compilers and JVMs may employ different internal techniques, yet valid programs must behave according to applicable contracts.

### 1.2 What are implementation details?

Examples of implementation details:

- HotSpot commonly uses TLABs to allocate many small objects quickly.
- HotSpot may use C1 and C2 under tiered compilation.
- A JIT compiler may inline methods, scalar-replace objects, or eliminate locks.
- A collector may relocate objects during collection.
- HotSpot may use compressed oops on certain 64-bit configurations.
- Compilers may emit string concatenation via `invokedynamic` and `StringConcatFactory`.
- Compilation thresholds, compiler thread counts, and code cache partitioning can depend on flags and versions.

These details are useful for understanding and operating a specific JVM, yet not all of them are guaranteed by the JLS or JVMS across every implementation.

### 1.3 What are benchmark results?

A benchmark may show version A is faster than version B on JDK 21, Linux x86-64, a certain CPU model, and a specific data distribution. That result is evidence for the measured environment and workload. It does not automatically prove A is faster on every JVM, every input, every concurrency level, or every architecture.

| Layer | Appropriate question | Example |
|---|---|---|
| Semantics | What must the program do? | `volatile` write/read establishes synchronization order under the JMM. |
| Implementation | How is the JVM doing it? | HotSpot may compile the method with C2. |
| Observed performance | In this workload, what is the cost? | JMH measured 18 ns/op and 24 B/op. |

## 2. The as-if rule: optimizations allowed as long as guaranteed behavior holds

The compiler has the right to transform a program if the outcome still conforms to Java semantics. In optimization contexts, this principle is often called the **as-if rule**: an implementation may apply arbitrary transformations provided observable program behavior remains preserved under specification rules.

Example:

    int calculate() {
        int first = 10;
        int second = 20;
        int total = first + second;
        return total;
    }

The compiler can return the constant `30` directly without creating intermediate variables. Local variables are not objects observable via reflection; if no side effects or exceptions change, the transformation preserves the result.

Conversely:

    int calculate(int value) {
        System.out.println("start");
        return value * 2;
    }

The compiler cannot omit the `println` call if printing is observable behavior the program must retain. Likewise, optimization must not arbitrarily drop an exception required by semantics or reorder side effects in a way that alters guaranteed behavior.

### 2.1 As-if is not a promise to preserve individual instructions

Source code is not a physical execution schedule. The JIT can:

- Combine multiple computations.
- Keep variables in registers instead of repeated loads/stores.
- Inline methods.
- Eliminate code that cannot affect results.
- Hoist invariant computations outside loops.
- Vectorize or unroll loops when valid.
- Scalar-replace non-escaping objects.

Debuggers, profilers, or logs may show state differing from reading source code literally because the compiler transformed execution. The JVM can use metadata to reconstruct appropriate state when needed for deoptimization or safepoint observation, yet does not guarantee every local variable always occupies a fixed physical memory slot.

### 2.2 As-if must be understood together with the JMM

In multithreaded programs, one cannot reason about a single thread in source-code order alone. The JMM defines permitted cross-thread behaviors. Compilers, the JIT, and CPUs are allowed to reorder within JMM boundaries; a program with a data race can observe surprising outcomes that still lie within allowed behaviors.

Java does not use C/C++-style undefined behavior for data races in the same way often described for C/C++, yet that does not make data races safe. If a program fails to establish happens-before, you cannot assume writes will automatically become visible in the intended order.

## 3. Language guarantees and JIT optimizations

### 3.1 Inlining

Inlining replaces a method call with the method body at the call site. It can lower dispatch cost and unlock follow-on optimizations such as constant propagation, dead-code elimination, and scalar replacement.

    static int square(int value) {
        return value * value;
    }

    static int score(int input) {
        return square(input) + 1;
    }

The JIT may inline `square` into `score`. However, Java does not guarantee a method will be inlined, nor does it guarantee small methods are always inlined. Decisions depend on compiler, profiling, method size, call-site polymorphism, code cache, and flags.

Do not write code assuming a method is guaranteed to inline. Keep abstractions clear first; if profiling shows call overhead is a bottleneck, inspect compilation logs/JFR on the real JVM.

### 3.2 Devirtualization and speculative optimization

For virtual calls, the JVM may observe that a call site usually encounters only one implementation. The compiler can speculate on the receiver type and emit direct-call code with a guard. If another subtype appears later, the guard can fail and the runtime deoptimizes or transitions to a more general handling path.

This is a conditional optimization. Compiler assumptions are not program contracts. Code must remain correct when another valid subtype arrives, plugins load, or profiles change.

### 3.3 Escape analysis and scalar replacement

Java guarantees object semantics, not that every `new` expression allocates a separate heap region. If the JIT proves an object does not escape and its identity cannot be observed in a way requiring a physical object, the compiler can replace the object with scalar values.

    final class Pair {
        final int left;
        final int right;

        Pair(int left, int right) {
            this.left = left;
            this.right = right;
        }
    }

    static int sum() {
        Pair pair = new Pair(4, 7);
        return pair.left + pair.right;
    }

The JIT can represent the computation with two numeric values and skip allocating `Pair` on the heap. Yet if `pair` is returned, stored in a field, added to a collection, or passed to code the compiler cannot analyze, the object may need to be allocated.

Do not say an object was "moved onto the stack" as a Java guarantee. Scalar replacement can make the physical object disappear; fields may reside in registers or other internal storage locations.

### 3.4 Lock elimination and lock coarsening

`synchronized` has monitor semantics guaranteed by the JLS/JMM. The JIT can eliminate a lock if it proves the object is unshared and the lock cannot be observed by another thread. The JIT can also merge adjacent synchronized blocks to cut lock/unlock overhead while preserving semantics.

This does not give applications permission to omit `synchronized` on the excuse that "the JIT will definitely optimize it." If an object is actually shared, omitting synchronization changes semantics and can create data races.

## 4. Speculation and deoptimization

### 4.1 The JIT can optimize based on profiling

The JIT commonly collects information on:

- Which methods are called frequently.
- Which receiver types call sites encounter.
- Which branches are traversed most often.
- Which loops are hot.
- Which values or types appear commonly.

Based on that data, the compiler can generate optimized code for common paths and emit guards for key assumptions.

For example, if a call site has only ever seen `Dog`, the JIT can optimize the virtual call into a direct `Dog.sound()` path. If `Cat` later enters the call site, the guard detects that the assumption no longer holds.

### 4.2 Deoptimization restores execution state

When a guard fails or a dependency is invalidated, the JVM can deoptimize the frame running compiled code. The runtime uses `nmethod` metadata to restore local variables, operand stack, and bytecode position, then continues in the interpreter or another execution tier.

Deoptimization is an internal mechanism to uphold semantics when assumption-based optimizations cease to fit. It never permits the program to produce wrong results prior to deoptimization.

### 4.3 Optimization is not a performance guarantee

The JIT can recompile methods at higher optimization tiers, yet:

- There is no guarantee which methods will be compiled.
- There is no fixed compilation timing guarantee.
- There is no guarantee C1/C2 or any specific compiler exists on every JVM.
- There is no guarantee an optimization occurs on every run.
- There is no guarantee deoptimization will not happen in production.

If a service has warmup-sensitive latency, measure cold start, warmup, and steady state separately. A benchmark measuring only after the JIT settles may not reflect real startup experience.

## 5. Java guarantees commonly confused with optimizations

### 5.1 Integer overflow has specified semantics

Integer operations on `int` and `long` use fixed-width two's-complement arithmetic. Overflow does not automatically throw an exception; the result preserves the corresponding low bits.

    int max = Integer.MAX_VALUE;
    int wrapped = max + 1;
    System.out.println(wrapped); // Integer.MIN_VALUE

The compiler cannot assume `int` addition never overflows and turn code into real-number arithmetic or delete branches based on that assumption.

If business logic needs overflow detection, use `Math.addExact()`, `Math.multiplyExact()`, or check bounds prior to performing the operation.

### 5.2 Floating-point has its own rules

Java specifies `float` and `double` according to the IEEE 754 model plus language rules. Since Java 17, floating-point expressions are always strict under JEP 306; the `strictfp` modifier is no longer needed to request strict evaluation.

Still, do not assume every math function returns bit-identical results across all implementations if the API specifies only an accuracy bound. `Math` and `StrictMath` have different accuracy/reproducibility contracts for certain functions. When reproducible behavior matching `StrictMath`'s contract is required, use the appropriate API.

If fused multiply-add with a single rounding step under defined semantics is needed, call `Math.fma()` explicitly. Do not rely on assuming the compiler will automatically turn `a * b + c` into FMA on every platform.

### 5.3 Expression evaluation order and exceptions

Java specifies operand evaluation order and behavior when an expression completes abruptly. For example, method arguments evaluate left to right. The compiler may optimize yet must preserve side effects and exception behavior semantically.

    static int mark(String label, int value) {
        System.out.println(label);
        return value;
    }

    int result = mark("left", 1) + mark("right", 2);

The program must preserve the observable order of the two `mark` calls. Do not assume the compiler can swap two calls with side effects merely because arithmetic addition is commutative.

## 6. What does the JMM guarantee and what does it not guarantee?

### 6.1 Happens-before is a guarantee; accidental visibility is not

The JMM specifies `synchronizes-with` and `happens-before` relationships. For example:

- Unlocking a monitor happens-before the subsequent lock on the same monitor.
- A `volatile` write synchronizes-with a corresponding `volatile` read in synchronization order.
- Actions before `Thread.start()` happen-before actions in the newly started thread.
- Actions inside a thread happen-before another thread detects that thread's termination, such as `join()` returning.

These relationships establish the basis for publishing data. A writer assigning a plain field and a reader reading it without happens-before has no guarantee the reader will observe the new value.

### 6.2 Volatile does not make compound operations atomic

    volatile int count;
    count++;

`count++` remains a read-modify-write: read, increment, write. Two threads can read the same value and both write back the same result, losing updates. Use `AtomicInteger.incrementAndGet()` or a monitor if atomic increment is required.

### 6.3 Synchronized protects monitors, not external accesses

If a field is read/written exclusively inside `synchronized` blocks using the same monitor, operations are ordered appropriately. If any code path reads the field outside the lock, the protection invariant can break.

The `synchronized` keyword is neither a "speedup" nor a comment. It establishes synchronization semantics that the compiler/runtime must preserve, even if the JIT optimizes how the lock is implemented when proven safe.

### 6.4 Final fields have initialization safety but do not make object graphs immutable

`final` fields assigned in a constructor carry special semantics when the constructor completes properly and `this` does not escape prematurely. Other threads can receive JMM guarantees regarding `final` values even under certain unsynchronized publication scenarios.

However:

- A `final` field does not make the referenced object immutable.
- A `final List` can still hold and allow modifying elements if the list is mutable.
- Post-constructor mutations require proper synchronization or ownership.
- Never let `this` escape from a constructor before initialization finishes.

## 7. Garbage collection: guaranteed semantics and JVM-specific collection

### 7.1 Java does not guarantee when objects are reclaimed

Once an object becomes unreachable under GC rules, it is eligible for reclamation. Java does not guarantee GC runs immediately at that moment or that objects are collected before a specific deadline.

`System.gc()` is only a hint/request to the runtime; the JVM may ignore it or handle it per policy. Never rely on `System.gc()` as a mechanism to release resources on time.

### 7.2 Collectors and compaction are implementation details

The JVM may use Serial, Parallel, G1, ZGC, Shenandoah, or other collectors depending on implementation and version. Some collectors relocate objects; some run phases concurrently; pause times and throughput depend on workload, heap, configuration, and hardware.

Java applications must not rely on physical object addresses. If a collector moves objects, the JVM maintains reference semantics and object identity. Use JNI handles or official native APIs when interacting with Java objects from native code.

### 7.3 Finalization and cleanup do not have deterministic release timing

Do not use `finalize()` to release files, sockets, or native memory. Finalization is deprecated for removal; execution timing is unguaranteed and can delay object reclamation. Use `try-with-resources`, `AutoCloseable`, `Cleaner` where suitable, or explicit lifetime management APIs.

## 8. Thread scheduling and timing are not optimization guarantees

### 8.1 Thread scheduler

Java does not guarantee a particular thread will be scheduled first or receive a fixed share of CPU time. Thread priority is a scheduler hint and must not be used as a synchronization mechanism.

`Thread.sleep(duration)` requests that a thread pause for at least the duration per API semantics within environmental limits, yet resume timing still depends on the scheduler and OS. `Thread.yield()` is a hint to yield the CPU with no guarantee another thread will run.

### 8.2 Thread.onSpinWait()

`Thread.onSpinWait()` is a hint to the runtime/CPU inside busy-wait loops. It can help some architectures optimize spin loops, yet establishes no happens-before, does not replace `volatile`/atomics, and guarantees no fixed performance improvement.

### 8.3 Do not use timing to replace synchronization

    writer.write(value);
    Thread.sleep(10);
    reader.read();

Sleeping does not publish `value` to `reader`. When waiting for a writer to finish, use `CountDownLatch`, `Future`, `join`, `BlockingQueue`, or a synchronization protocol with an explicit contract.

## 9. Common optimizations: what is guaranteed and what is not?

| Topic | Semantic guarantee | Non-guaranteed optimization/detail |
|---|---|---|
| Method call | Method dispatched per Java rules and runtime type. | Whether it is inlined, inline thresholds, and compiler tier. |
| Virtual call | Matching override invoked under dispatch semantics. | Devirtualization or speculative direct call. |
| Object creation | Object exhibits equivalent identity/field/exception semantics. | TLAB allocation, scalar replacement, allocation elimination. |
| Synchronized | Monitor semantics and happens-before preserved. | Lock elimination, lock coarsening, and lock implementation. |
| String concatenation | Resulting `String` value conforms to language rules. | `StringBuilder`, `invokedynamic`, `StringConcatFactory`, or other strategy. |
| Loop | Results and side effects conform to Java semantics. | Unrolling, vectorization, hoisting, and optimization level. |
| GC | Reachable objects not prematurely collected; reference semantics preserved. | Collector choice, GC timing, compaction, pauses, and throughput. |
| Thread scheduling | Synchronization contracts and lifecycle APIs preserved. | Which thread runs first, run duration, and fairness. |
| Tail recursion | Recursive calls preserve semantics. | Java does not guarantee tail-call optimization. |
| Constant folding | Results conform to type and overflow rules. | Whether the compiler folds a specific expression. |

## 10. Examples: do not rely on non-guaranteed optimizations

### 10.1 Tail recursion

    static long sumTail(int n, long accumulator) {
        if (n <= 0) {
            return accumulator;
        }
        return sumTail(n - 1, accumulator + n);
    }

This is tail-recursive in form, yet Java does not guarantee the compiler reuses stack frames. If $O(1)$ stack usage is needed, write a loop:

    static long sumIterative(int n) {
        long result = 0;
        for (int current = n; current > 0; current--) {
            result += current;
        }
        return result;
    }

### 10.2 Object allocation

Do not write code assuming the JIT will eliminate an object:

    Point point = new Point(x, y);
    consume(point);

If `consume` stores the object in a field or returns the reference, the object can escape. Design the API correctly first, then measure actual allocations.

### 10.3 String concatenation

A single concatenation expression can be optimized by the compiler:

    String label = "id=" + id + ",state=" + state;

Yet accumulating concatenations inside a loop can allocate many intermediate Strings:

    String output = "";
    for (String part : parts) {
        output += part;
    }

Use `StringBuilder` or chunked writes if the workload proves it is needed. There is no need to replace every `+` in source code.

### 10.4 Constant variables and compile-time inlining

    public class Limits {
        public static final int MAX = 100;
    }

The compiler can embed constant variable values into consuming classes. If `MAX` changes to `200` and only the declaring JAR is replaced without recompiling consumers, old consumers may still use `100`. This is binary-compatibility semantics of constant variables, not JIT runtime optimization.

For values that must change independently at deployment, use runtime configuration or getter APIs rather than public compile-time constants when appropriate.

## 11. Why can performance vary between runs?

Even with identical inputs, performance can differ due to:

- Whether the JVM is in the interpreter, C1, or C2.
- Differences in accumulated profiling data.
- Changing code cache pressure or compiler queues.
- Different GC cycles, heap occupancy, and allocation rates.
- CPU frequency scaling, thermal throttling, and process scheduling.
- JIT deoptimization or class loading occurring during measurement.
- CPU caches, NUMA placement, I/O, and background workloads.
- Different JDK builds, vendors, flags, and OS environments.

That is why a single run or number from a personal machine must not serve as a production performance guarantee.

### 11.1 Cold start and steady state

A Java application incurs class loading, verification, interpreter execution, profiling, and compilation costs early on. After warmup, hot methods can be compiled and run faster. Yet not every application reaches the same steady state; short-lived workloads may finish before the JIT optimizes deeply.

If startup latency matters, measure cold start separately. For long-running services, measure steady state as well as load-transition phases.

### 11.2 Deoptimization can cause variability

When optimization assumptions stop holding, the JVM can deoptimize and recompile. Latency spikes can appear at certain moments. This is not a semantic bug; it is an adaptive runtime mechanism. Use JFR or compilation/deoptimization logs to inspect if correlation evidence exists.

## 12. How to measure without confusing observation with guarantees

### 12.1 Use JMH for microbenchmarks

JMH provides warmup, measurement iterations, forks, and anti-dead-code-elimination mechanisms. When benchmarking:

1. Compare identical semantics and identical data.
2. Isolate setup from measured code if setup is not part of the workload.
3. Use multiple forks to reduce single-JVM state bias.
4. Return results or pass them to `Blackhole` so results are not eliminated.
5. Measure allocations with the GC profiler when needed.
6. Run on a JDK, CPU, and flags close to the deployment environment.

Example skeleton:

    @State(Scope.Thread)
    public class CalculationBenchmark {
        private int input = 12345;

        @Benchmark
        public int calculate() {
            return input * 31 + 7;
        }
    }

Do not benchmark with hand-written loops and conclude from a single `System.nanoTime()`. The JIT can constant-fold or eliminate computations if results are unobserved.

### 12.2 Use JFR to observe runtime behavior

JFR can record compilation, deoptimization, allocation sampling, GC, thread scheduling, and lock events depending on JDK/recording profile. It helps explain why a workload behaves differently from expectations.

Start a recording:

    java -XX:StartFlightRecording=filename=runtime.jfr,settings=profile,duration=120s -jar service.jar

Or attach:

    jcmd <pid> JFR.start name=runtime settings=profile duration=120s filename=runtime.jfr

Open the recording in Java Mission Control and align timestamps of compilation/deoptimization, GC pauses, allocations, and latency. Event schemas change across JDKs; inspect the metadata of the recording in use.

### 12.3 Reading compilation and deoptimization logs

HotSpot can provide compilation logs:

    java -XX:+PrintCompilation -jar service.jar

Unified logging can record finer detail depending on supported tags:

    java -Xlog:compilation*=debug,deoptimization*=debug -jar service.jar

Run `java -Xlog:help` to see available tags in the build. Verbose logs can generate heavy I/O and affect performance, so enable them only during controlled investigation windows.

### 12.4 Do not use profilers to define semantics

Profilers report what happened during a run, not what Java guarantees. If a profiler shows a method was inlined, code must remain correct if it is not inlined on another runtime. If an allocation profiler shows no object due to scalar replacement, code must still preserve semantics if object identity becomes observable after a valid change.

## 13. Decision process when optimizing

1. **Specify behavior requirements:** define outputs, side effects, exceptions, ordering, and concurrency semantics.
2. **Check specifications:** identify what is guaranteed by the JLS/JVMS/JMM/APIs.
3. **Separate implementation assumptions:** note which assumptions hold only for HotSpot, a specific JDK, or a specific architecture.
4. **Measure baseline:** use JMH for microbenchmarks and JFR/metrics for real workloads.
5. **Find the bottleneck:** CPU, allocation, GC, lock contention, I/O, code cache, or scheduling.
6. **Make small changes:** optimize one factor while preserving semantics.
7. **Test correctness:** unit/integration tests for behavior; jcstress for concurrency outcomes; benchmarks for performance.
8. **Compare on the target environment:** identical JDK, flags, data, and representative load.
9. **Document limits:** state clearly that results apply only to the measured configuration and workload.
10. **Avoid relying on accidental optimizations:** if correctness depends on a specific optimization, the design relies on something unguaranteed.

## 14. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| The JIT always inlines small methods. | Inlining is an optimization decision depending on compiler, profiling, and configuration. |
| Every `new` object performs a real heap allocation. | The JIT can scalar-replace non-escaping objects; Java does not guarantee stack allocation. |
| Java optimizes tail recursion. | There is no tail-call optimization guarantee; use loops when bounded stack is needed. |
| `synchronized` always incurs a physical lock operation. | The JIT can optimize locks when proven safe, while monitor semantics remain preserved. |
| `System.gc()` definitely runs GC. | It is a request/hint, not a guarantee of immediate collection. |
| `Thread.sleep()` creates visibility. | Sleep does not create happens-before. |
| `volatile` makes `count++` atomic. | `volatile` does not turn read-modify-write into a single atomic operation. |
| Code running fine on one CPU is enough. | Different architectures can expose different JMM-permitted outcomes when synchronization is missing. |
| One fast benchmark proves universal optimization. | Results describe only the measured JVM, environment, and workload. |
| Deoptimization means the JIT generated wrong code. | Deoptimization is a valid mechanism to exit optimized code when assumptions stop holding. |
| Java has no undefined behavior so data races are harmless. | Data races can still produce unexpected results not guaranteed by sequential intuition. |
| HotSpot details apply to every JVM. | TLAB, C1/C2, compressed oops, and code cache are implementation details. |

## 15. Key takeaways

- The JLS, JVMS, JMM, and API specifications define the contract; compilers, the JIT, and GC may choose how to implement within those bounds.
- The as-if rule permits optimizations as long as observable behavior under Java semantics is preserved; it does not require keeping individual source statements or machine steps.
- Inlining, devirtualization, escape analysis, scalar replacement, lock elimination, loop optimization, and speculative optimization are not guaranteed to happen.
- Deoptimization enables the JVM to restore state when optimization assumptions no longer hold; it is not fixing semantic bugs.
- Java specifies integer overflow, expression evaluation order, exception behavior, and floating-point semantics; do not reason as if the compiler can ignore those rules.
- The JMM guarantees happens-before via `volatile`, monitors, thread lifecycles, and concurrent APIs; timing, sleep, logging, or source order do not create visibility on their own.
- `volatile` does not make compound operations atomic; `final` fields have initialization safety yet do not make an entire object graph immutable.
- Java does not guarantee GC timing, specific collectors, thread scheduling, tail-call optimization, or performance levels.
- Code cache, TLAB, C1/C2, compressed oops, and HotSpot flags are implementation details to verify on the real runtime.
- Use JMH, JFR, GC logs, and compilation/deoptimization logs to measure and explain behavior; do not turn observations into universal promises.
- Proper optimization starts from semantics, preserves correctness, and only then evaluates performance on the target environment and workload.
