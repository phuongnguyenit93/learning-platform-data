# Bytecode Interpretation and Compilation to Machine Code

Once the JVM loads a class and is ready to execute a method, the bytecode in the class file can be run by an interpreter or compiled into machine code. The interpreter lets the program start quickly because the JVM can execute bytecode without compiling the entire application beforehand. The JIT compiler (Just-In-Time compiler) observes actual runtime behavior, selects frequently executed code, and compiles it into optimized machine code.

In modern JVMs, these two mechanisms typically work together. A method may start interpreted, be compiled at a moderate optimization level to gather profiling information, and then be recompiled at a deeper optimization level when it becomes hot code. If an assumption the compiler used to optimize no longer holds, the JVM can deoptimize and fall back to a less optimized execution state while still preserving program semantics.

This lesson focuses on the path from bytecode to machine code, how the JVM identifies hot code, how JIT optimizes, and how to observe this process when analyzing runtime performance.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how the interpreter executes JVM bytecode and the role of the operand stack.
2. Distinguish platform-independent bytecode from CPU-architecture-dependent machine code.
3. Describe how the JVM collects profiling data and decides to compile hot code.
4. Explain tiered compilation and the roles of compilation levels in HotSpot.
5. Identify common optimizations such as inlining, constant folding, dead code elimination, and escape analysis.
6. Explain speculative optimization, deoptimization, and On-Stack Replacement (OSR).
7. Use JDK tools, compilation logs, and JFR to observe interpreter/JIT activity.
8. Evaluate Java benchmarks properly, accounting for warm-up and JVM optimization state.

## 1. Bytecode and Machine Code Are Two Different Representation Layers

### 1.1. Why Does Java Have Bytecode?

A typical Java compiler translates source code into class files containing bytecode. Bytecode is an intermediate instruction set defined for the JVM. A class file can run across multiple operating systems and CPU architectures provided the environment has a compatible JVM.

~~~text
Java source code
      |
      | javac
      v
.class file
Bytecode + metadata + constant pool
      |
      | JVM runtime
      +----------------------------+
      |                            |
      v                            v
Interpreter                  JIT compiler
executes bytecode            compiles bytecode
      |                            |
      |                            v
      |                       Native machine code
      |                            |
      +-------------+--------------+
                    |
                    v
              CPU executes
~~~

Bytecode is not CPU machine code. For example, the JVM instruction **iadd** means adding two integers on the operand stack. A JVM on x86-64 and a JVM on ARM64 must both guarantee the behavior of this instruction, but the resulting machine code can differ.

This yields two benefits:

- **Portability:** the same bytecode can execute on platforms with a compatible JVM.
- **Runtime-tailored optimization:** JIT can leverage the CPU, actual object types, frequently taken branches, and method call frequency in the current process.

### 1.2. Bytecode Uses a Stack-Based Model

The JVM is a stack-based virtual machine. Each time a Java method is invoked, the JVM creates a frame. A frame has local variables and an operand stack. Bytecode instructions typically fetch data from local variables or the operand stack, perform an operation, and place the result back onto the operand stack.

Consider the method:

~~~java
public static int add(int a, int b) {
    int result = a + b;
    return result;
}
~~~

You can use the JDK to inspect bytecode:

~~~bash
javac Example.java
javap -c -p Example
~~~

Typical bytecode for the add method looks like:

~~~text
0: iload_0
1: iload_1
2: iadd
3: ireturn
~~~

Interpretation:

| Instruction | Behavior |
|---|---|
| iload_0 | Reads local variable at slot 0 and pushes its value onto the operand stack. |
| iload_1 | Reads local variable at slot 1 and pushes its value onto the operand stack. |
| iadd | Pops two integers from the stack, adds them, and pushes the result onto the stack. |
| ireturn | Pops the int result and returns it to the calling method. |

Conceptually, the operand stack transforms as follows:

~~~text
Start         iload_0       iload_1        iadd         ireturn
  []             [a]          [a, b]        [a+b]          []
~~~

This is a simplified illustration. The JVM also checks data types and the method's stack limits during bytecode verification. Types long and double occupy two slots in the local variable array under the JVM model; the operand stack also has specific rules for these values.

### 1.3. Common Bytecode Instruction Groups

Several instruction groups make bytecode easier to read:

| Group | Examples | Role |
|---|---|---|
| Constants | iconst_0, bipush, ldc | Pushes constants onto the operand stack. |
| Local variables | iload, aload, istore, astore | Reads or writes local variables. |
| Arithmetic | iadd, isub, imul, idiv | Computes on numeric values. |
| Objects | new, checkcast, instanceof | Creates objects or checks types. |
| Fields | getfield, putfield, getstatic, putstatic | Reads and writes instance or static fields. |
| Method invocation | invokevirtual, invokestatic, invokespecial, invokeinterface, invokedynamic | Dispatches method calls. |
| Control flow | ifeq, if_icmpge, goto, tableswitch | Branching and looping. |
| Return | ireturn, areturn, return | Completes a method and returns a result. |

Bytecode is the behavioral contract that the JVM must enforce. The interpreter and JIT may employ very different strategies, but observable results must conform to the Java and JVM specifications.

## 2. How Does the Interpreter Execute Bytecode?

### 2.1. Role of the Interpreter

The interpreter reads bytecode instructions and performs the corresponding behavior. For each instruction, the JVM identifies the operation to perform, reads operands, updates the relevant frame or object, and proceeds to the next instruction.

For example, with the instruction sequence:

~~~text
iload_0
iload_1
iadd
ireturn
~~~

The interpreter sequentially reads two local variables, adds them on the operand stack, and returns the result to the caller.

The interpreter enables the application to start executing early. The JVM does not need to spend time compiling every method before running. This is especially useful for:

- Short-lived applications that finish before many methods become hot.
- Rarely executed branches.
- Methods called only a few times.
- Startup phase when the JVM does not yet have sufficient profiling data.

### 2.2. Overhead of Interpretation

The interpreter must process each bytecode instruction. Depending on the implementation, overhead can include reading the opcode, dispatching to the instruction handler, fetching operands, updating the stack, and checking runtime state.

A method executed millions of times repeats those dispatch steps very frequently. Compiled machine code can perform many operations directly via CPU instructions, eliminating part of the interpretation overhead and leveraging cross-method optimizations.

Still, one cannot conclude the interpreter is always slower in every scenario. For short code or code executed very few times, compilation and optimization time can exceed the time saved. The JVM must balance startup cost, compilation cost, and steady-state performance.

### 2.3. The Interpreter Still Participates in Optimization

The interpreter is not merely a fallback. In JVMs that profile during interpretation, this process can gather useful information:

- How many times a method is called.
- How many times a loop branches back.
- Which control-flow branches are commonly taken.
- Actual object types observed at a polymorphic call site.
- Certain behaviors related to allocation and method calls.

This information helps the JIT compiler optimize based on actual behavior rather than looking solely at static bytecode structure.

## 3. The JIT Compiler and Hot Code Detection

### 3.1. What Is JIT?

The JIT (Just-In-Time) compiler compiles bytecode into machine code while the application is running. The JVM may choose to compile a method or a loop when runtime data shows that the code executes frequently.

JIT generates machine code suited to the current CPU architecture. In HotSpot, compiled machine code is typically stored in the code cache so it can be invoked again without recompiling on every execution.

JIT differs from standard Java compilation:

| Criterion | Java Compilation (javac) | JIT Compiler |
|---|---|---|
| Input | Java source code | Bytecode and runtime information |
| Timing | Before running the application | While the JVM is running |
| Output | Class files containing bytecode | Native machine code |
| Optimization info | Mainly from source code and program structure | Can use profiling from the current run |
| CPU dependency | Bytecode is largely CPU-independent | Machine code depends on CPU architecture |

### 3.2. Hot Code

The JVM does not need to compile every method. It prioritizes hot code, typically:

- Methods called repeatedly.
- Loops with high iteration (backedge) counts.
- Code frequently invoked along primary execution paths.
- Code where profiling indicates a significant impact on execution time.

HotSpot can use method invocation counters and loop (backedge) counters to track activity levels. When an internal threshold is exceeded, the JVM can enqueue the method or loop for compilation.

These thresholds depend on the JVM version, runtime options, compilation mode, and profiling state. You should not treat a fixed number as a universal rule across every JDK.

### 3.3. What Information Does Profiling Provide?

Dynamic profiling helps JIT make optimization decisions. For example, consider the method:

~~~java
interface PriceRule {
    int apply(int price);
}

final class DiscountRule implements PriceRule {
    public int apply(int price) {
        return price - 10;
    }
}

static int calculate(PriceRule rule, int price) {
    return rule.apply(price);
}
~~~

If at a call site, profiling shows almost every invocation receives DiscountRule, JIT can optimize under the assumption that the receiver is usually of this type. It can inline the apply method into calculate and reduce dispatch overhead.

If another implementation type later appears, the JVM must still ensure correct behavior. It can place a guard to check the assumption before running the optimized code; when the assumption does not hold, execution transfers to an alternative path or deoptimizes.

The key point is that profiling describes observed behavior, not a guarantee that such behavior will always continue in the future.

## 4. Tiered Compilation in HotSpot

### 4.1. Why Are There Multiple Compilation Levels?

A deeply optimizing compiler usually takes longer to compile. If the JVM only waited for enough data to produce the most optimized machine code, the application might suffer slower startup. If it used only a very fast compiler, the machine code might not reach peak performance.

HotSpot addresses this trade-off with tiered compilation: a method can progress through multiple execution and compilation levels. The JVM both improves performance early and continues collecting profiling data to optimize critical code.

### 4.2. Common Levels

In HotSpot with tiered compilation enabled, the levels are commonly described as:

| Level | Form | High-Level Purpose |
|---|---|---|
| 0 | Interpreter | Begins bytecode execution and gathers runtime information. |
| 1 | C1 without full profiling | Fast compilation for basic machine code. |
| 2 | C1 with limited profiling | Produces machine code and collects partial data. |
| 3 | C1 with full profiling | Collects richer runtime information. |
| 4 | C2 deep optimization | Produces more optimized machine code based on profiling and analyses. |

C1 and C2 are names of compilers inside HotSpot. They are not mandatory level names for every JVM. Another JVM may have different compilers, optimization tiers, and profiling strategies.

~~~mermaid
flowchart TD
    A["Method bytecode"] --> B["Level 0: Interpreter"]
    B --> C{"Eligible for compilation?"}
    C -->|Not yet| B
    C -->|Yes| D["C1: fast machine code"]
    D --> E["Continue profiling"]
    E --> F{"Still hot with sufficient data?"}
    F -->|Not yet| D
    F -->|Yes| G["C2: deeply optimized machine code"]
    G --> H["Execute optimized code"]
    H --> I{"Optimization assumptions still valid?"}
    I -->|Yes| H
    I -->|No| J["Deoptimization or alternate path"]
    J --> B
~~~

The diagram is a high-level model. The JVM may transition across different levels, recompile, skip a level, or choose execution paths depending on data and configuration.

### 4.3. Compiler Threads and the Compilation Queue

JIT compilation is typically performed by JVM compiler threads. When a method becomes eligible for compilation, a request can be placed into a queue. Compiler threads pick up requests, analyze bytecode, build an intermediate representation, optimize, and generate machine code.

Compilation usually runs concurrently with the application, yet still consumes CPU and memory. When a system has a large amount of hot code or many compilation requests, JIT activity can contribute to increased CPU load during the warm-up phase.

If the compilation queue becomes overloaded or compilers cannot keep up with the rate at which hot code emerges, optimization of some methods may be delayed. This is why compilation activity should also be observed when analyzing startup latency and early-phase performance.

## 5. How Does JIT Turn Bytecode into Machine Code?

The internal pipeline varies by compiler and JVM version, but can be pictured through these steps:

~~~mermaid
flowchart TD
    A["Bytecode and metadata"] --> B["Method parsing"]
    B --> C["Build intermediate representation"]
    C --> D["Apply profiling and assumptions"]
    D --> E["Optimization"]
    E --> F["Machine code generation"]
    F --> G["Store in code cache"]
    G --> H["Route calls to compiled code"]
~~~

### 5.1. Bytecode Parsing

The compiler reads bytecode and identifies control structure, data types, method invocations, field accesses, and paths within the method. It combines this information with profiling data if available.

A method can contain many branches. If one branch is taken frequently and the other rarely occurs, the compiler can optimize the common path while still preserving correct behavior when the rare branch executes.

### 5.2. Intermediate Representation (IR)

Rather than optimizing directly on individual opcodes, the compiler typically converts the method into an intermediate representation (IR). The IR conveniently describes computations, control flow, data dependencies, and assumptions for analysis.

Different compilers can use various IR forms and transformation passes. There is no single IR structure mandated across every JVM.

### 5.3. Optimization

The compiler analyzes relationships between computations and data to eliminate unnecessary work, combine operations, reduce branches, and leverage CPU characteristics. Common techniques are described in the next section.

### 5.4. Code Generation and Code Installation

After optimization, the compiler selects appropriate CPU instructions, allocates registers, handles branches, and generates machine code. In HotSpot, the code is placed in the code cache and the JVM updates necessary metadata so subsequent calls can route to the compiled version.

Native machine code depends on CPU architecture and capabilities. Thus, code compiled on one architecture cannot simply be used as-is on another.

## 6. Common JIT Optimizations

### 6.1. Method Inlining

Inlining replaces a call to a method with the body of that method at the call site. Example:

~~~java
static int square(int x) {
    return x * x;
}

static int total(int value) {
    return square(value) + 5;
}
~~~

If JIT inlines square, the optimized code may be equivalent to:

~~~java
static int total(int value) {
    return value * value + 5;
}
~~~

Benefits:

- Reduces method call and return overhead.
- Exposes contiguous expressions to the compiler for deeper optimization.
- Can eliminate intermediate checks or operations when the compiler proves conditions hold.

Inlining is not limited to tiny methods. Decisions depend on size, call frequency, hotness, inline depth, type analysis capability, and compiler budgets. Over-inlining can also increase machine code size and put pressure on the instruction cache.

### 6.2. Constant Folding

If the compiler proves an expression depends solely on constants, it can precompute the result:

~~~java
int limit = 20 * 5;
~~~

Instead of performing the multiplication every time, the compiler can replace the expression with the value 100.

In real applications, a value might not be a compile-time constant, yet become constant according to runtime information or checked assumptions. In that case, the JVM must preserve a correct fallback path if the assumption changes.

### 6.3. Constant Propagation

When a variable has a known value at a point in control flow, the compiler can propagate that value into subsequent expressions. Example:

~~~java
int threshold = 50;
if (threshold > 10) {
    process();
}
~~~

If the compiler proves the condition is always true in that context, it can eliminate the unreachable branch.

### 6.4. Dead Code Elimination

If a computation does not affect observable results and has no side effects that must be preserved, the compiler can eliminate that computation.

~~~java
int unused = calculateExpensiveValue();
return 42;
~~~

If the call to calculateExpensiveValue has no side effects and its result is unused, the compiler can remove both the call and computation. If the method has side effects, such as logging or mutating observable state, the compiler must preserve the corresponding behavior.

### 6.5. Loop Optimization

Loops are often where repetitive computations occur. JIT can apply:

- Loop invariant code motion: moves loop-invariant computations outside the loop when safe.
- Loop unrolling: expands several loop iterations to reduce loop-control overhead and create further optimization opportunities.
- Strength reduction: replaces expensive operations with cheaper equivalent operations.
- Range-check elimination: removes array bounds checks if the compiler proves accesses are always valid.

For instance, if array length and loop bounds can be analyzed, the compiler can remove repeated bounds checks. These optimizations depend on code structure, runtime data, and the ability to prove safety.

### 6.6. Escape Analysis and Scalar Replacement

Escape analysis determines whether an object escapes the scope in which it was created. An object may not escape a method or thread if it is not returned, stored in a shared area, or passed somewhere that might retain a reference longer.

Example:

~~~java
class Point {
    int x;
    int y;
}

static int distanceSquared() {
    Point point = new Point();
    point.x = 3;
    point.y = 4;
    return point.x * point.x + point.y * point.y;
}
~~~

If the compiler proves the point object does not escape the method, it can replace the fields with scalar values and eliminate object allocation in compiled machine code. This technique is commonly called scalar replacement.

Distinguish clearly:

- Escape analysis is the step that analyzes an object's escape potential.
- Scalar replacement is an optimization enabled by the analysis result.
- You should not assume every local object is allocated on the stack. The Java specification does not require objects to reside on the heap or stack in a simple physical sense; the JVM is free to optimize as long as observable behavior is preserved.

### 6.7. Lock Elimination and Lock Coarsening

If the compiler proves an object is not shared outside the current execution scope, synchronization operations on that object may be unnecessary. JIT can eliminate the corresponding lock (lock elimination).

Lock coarsening can merge consecutive lock regions on the same object into a wider lock region to reduce lock/unlock overhead, provided the transformation does not alter observable synchronization behavior.

Lock optimizations depend on the JVM and program structure. You should not design code assuming the compiler will always eliminate every unnecessary lock.

### 6.8. Devirtualization and Inline Caches

Virtual or interface calls must determine the actual method based on the object's type. When profiling indicates a call site predominantly sees one type, JIT can use a type assumption to turn the dynamic call into a guarded direct call.

An inline cache stores information about receiver types seen at a call site. Depending on behavior, a call site may be:

- Monomorphic: primarily observes one receiver type.
- Polymorphic: observes a small number of types.
- Megamorphic: observes many types and is difficult to optimize into a simple call path.

These terms describe common behaviors in dynamic call optimization. Exact inline cache structures depend on the JVM implementation.

## 7. Speculative Optimization, Deoptimization, and OSR

### 7.1. Assumption-Based Optimization

JIT can generate fast code based on profiling information. For example, if a call site always receives an object of type DiscountRule, the compiler can inline that class's method.

However, future data may differ. Another implementation type may appear, a rare branch may become frequent, or a newly loaded class may invalidate an assumption about the class hierarchy.

The JVM can place guards to verify assumptions. If the condition holds, optimized code continues running. If the condition fails, the JVM must transition to an execution path that preserves semantics.

### 7.2. Deoptimization

Deoptimization is the process where the JVM exits an optimized machine-code version and returns to a state where execution can continue safely, usually the interpreter or a less optimized code version.

Possible causes include:

- An object-type guard no longer holds.
- A class hierarchy assumption is invalidated when a new class is loaded.
- A rare branch executes and does not match the optimized code path.
- The JVM needs to restore an appropriate state to handle a situation not directly supported by the optimized code.

When deoptimizing, the JVM must reconstruct the logical state of frames, local variables, and the operand stack so the program continues as if it had been executing bytecode all along. Users must observe no discrepancy in results from this transition.

Deoptimization is not inherently an error. It is a mechanism allowing the JVM to exploit assumptions when they hold and still execute accurately when they fail. However, repeated deoptimization can degrade performance if the application changes data types or execution paths too frequently relative to optimization assumptions.

### 7.3. On-Stack Replacement (OSR)

A loop may run for a very long time inside a method that started in the interpreter. If the JVM only compiled when the method was invoked again from the beginning, the current loop could keep spending time being interpreted.

OSR allows the JVM to transition an active frame into compiled machine code at a safe point inside the loop. The JVM maps the current frame state into the state needed by the compiled version to continue.

~~~mermaid
flowchart TD
    A["Method starts in interpreter"] --> B["Loop iterates many times"]
    B --> C{"Backedge counter hot enough?"}
    C -->|Not yet| B
    C -->|Yes| D["JIT compiles OSR version"]
    D --> E["Map current frame state"]
    E --> F["Continue loop in machine code"]
    F --> G{"Optimization assumptions still valid?"}
    G -->|Yes| F
    G -->|No| H["Deoptimization"]
    H --> B
~~~

OSR is especially beneficial for long-running loops. It does not mean the JVM modifies original bytecode in the class file; the JVM generates and uses a corresponding machine-code version at runtime.

### 7.4. Safepoints and State Transition Capability

Certain JVM operations need to observe a consistent thread state, such as certain GC operations, deoptimization, or other runtime actions. A safepoint is a state where threads can pause at a safe location so the JVM can perform necessary work.

The compiler must generate metadata enabling the JVM to determine the corresponding Java state while a thread executes optimized machine code. This ensures the JVM can still handle GC, exceptions, stack walking, and runtime operations even though Java code has been compiled to native code.

Not every transition pauses the entire application in the same way. Safepoint duration and scope depend on the JVM operation and collector.

## 8. Code Cache and Compiled Code Lifecycle

### 8.1. What Is the Code Cache?

In HotSpot, the code cache is a memory area used to store machine code generated by the JIT compiler along with certain runtime stubs. Once a method has a compiled machine-code version, the JVM can route matching calls to that version.

The code cache differs from the Java heap:

- The heap stores Java objects and is managed by GC.
- The code cache stores machine code and structures associated with compiled code.
- The -Xmx option limits the heap, not the code cache.

Code cache is a HotSpot implementation detail. Other JVMs may manage compiled code using different structures.

### 8.2. When the Code Cache Is Under Pressure

If the code cache reaches its limit, the JVM may struggle to store additional compiled code. Depending on version and configuration, the JVM may sweep unused nmethods, adjust compilation activity, or emit code cache warnings.

Signs to watch for:

- Log warnings indicating the code cache is full or nearly full.
- Rapid growth in the amount of compiled code.
- The compiler halting or reducing compilation due to lack of space.
- Performance degrading after warm-up even though application CPU load has not changed significantly.

Do not increase the code cache size mechanically. Inspect the number of hot methods, code generation behavior, compiler configuration, and JVM version before altering limits.

## 9. Observing Interpreter and JIT in Practice

### 9.1. Viewing Bytecode with javap

Create the program:

~~~java
public class JitDemo {
    static int sum(int n) {
        int total = 0;
        for (int i = 0; i < n; i++) {
            total += i;
        }
        return total;
    }

    public static void main(String[] args) {
        long checksum = 0;
        for (int i = 0; i < 100_000; i++) {
            checksum += sum(100);
        }
        System.out.println(checksum);
    }
}
~~~

Compile and view bytecode:

~~~bash
javac JitDemo.java
javap -c -p JitDemo
~~~

Focus on:

- Instructions loading and storing local variables.
- Integer addition instructions.
- Comparison and jump instructions forming the loop.
- The call to sum from main.
- Return instructions.

Exact offsets and bytecode sequences can differ across compiler versions, JDKs, and source code. Use the javap output of the actual program under study rather than memorizing a fixed instruction sequence.

### 9.2. Observing Compilation Activity on HotSpot

With HotSpot, you can enable compilation logging:

~~~bash
java -XX:+PrintCompilation JitDemo
~~~

Depending on the JDK version, diagnostic flags may differ or require unlocking diagnostic options. On JDKs supporting unified logging, you can try:

~~~bash
java -Xlog:jit+compilation=debug JitDemo
~~~

Compilation logs typically show which methods were compiled, compilation levels, OSR status, or related details depending on the version. When reading logs, note the PID, timestamp, method name, and level/OSR columns if printed.

Specific log flags may vary across releases. When a tag is unsupported, check java -Xlog:help to view available tags.

### 9.3. Using LogCompilation and Analysis Tools

HotSpot can generate more detailed logs using appropriate diagnostic options:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+LogCompilation -XX:LogFile=jit.log JitDemo
~~~

This log file has an XML structure and contains extensive information on compilation requests, profiling, optimization decisions, and code state. You can use JITWatch or a compatible analysis tool to correlate compilation logs with bytecode and assembly code when supported by configuration.

Do not read large XML logs manually from start to finish. Filter by method name, compile ID, or timestamp to locate events related to the method under investigation.

### 9.4. Using jcmd to Inspect Compiler State

For a running JVM, jcmd can provide diagnostic information:

~~~bash
jcmd <pid> help
jcmd <pid> Compiler.queue
jcmd <pid> Compiler.codecache
~~~

- Compiler.queue displays compilation queue information on JVMs supporting this command.
- Compiler.codecache displays code cache status on JVMs supporting this command.
- help lists diagnostic commands actually available on the running process.

Replace PID with the process ID of the Java process. Not every command is present in every JDK version or every JVM distribution.

### 9.5. Using Java Flight Recorder

Java Flight Recorder (JFR) can record runtime events related to compilation, CPU, threads, allocation, and GC. You can start a recording with the profile configuration:

~~~bash
jcmd <pid> JFR.start name=JitInvestigation settings=profile duration=60s filename=jit-investigation.jfr
~~~

Once recording finishes, view relevant events:

~~~bash
jfr summary jit-investigation.jfr
jfr print --events jdk.Compilation jit-investigation.jfr
~~~

Event lists may vary by JDK and recording configuration. If an event does not appear, use jfr metadata or jfr summary to inspect which events are actually present in the file.

JFR helps answer questions such as:

- Is there significant compilation activity during startup?
- Which methods are compiled multiple times?
- How much CPU do compiler threads consume?
- Does compilation coincide with periods of increased latency?
- Does hot code emerge after a certain warm-up period?

### 9.6. Tool Selection Table

| Question | Tool to Start With |
|---|---|
| Which bytecode does a Java method produce? | javap -c -p |
| Which methods are being compiled? | -XX:+PrintCompilation or unified compilation logs |
| Why was a method compiled at a certain level? | LogCompilation, JITWatch, or appropriate profiling data |
| Is the compiler queue backing up? | jcmd PID Compiler.queue if supported |
| How much space remains in the code cache? | jcmd PID Compiler.codecache if supported |
| Is compilation related to CPU or latency? | JFR and profiler |
| Which method accounts for high CPU? | JFR, async-profiler, or compatible profiler |

## 10. Java Benchmarking and the Warm-Up Phenomenon

### 10.1. Why Do Initial Runs Differ from Subsequent Runs?

When the JVM first starts, many methods are not yet compiled. The program may begin in the interpreter, after which some methods become hot and are JIT-compiled.

Consequently, performance can change over time:

~~~text
Performance
  ^
  |                         _____________
  |                    ____/
  |               ____/
  |          ____/
  |_________/
  +--------------------------------------> Time
       startup         warm-up      steady-state
~~~

This is an illustrative model. Not every application exhibits this curve; some applications are short-lived, some are stable from the start, and some experience workloads that change over time.

### 10.2. Common Benchmarking Mistakes

**Measuring startup time and drawing conclusions about steady-state.** If the goal is long-term performance, startup and warm-up time must be separated from the measurement phase.

**Running too few iterations.** A handful of runs can be skewed by JIT, GC, OS scheduling, CPU frequency scaling, and background load.

**Letting the compiler eliminate the computation.** If a result is unused and the computation has no side effects, JIT may remove it. The benchmark then no longer measures the work the author thinks is being measured.

**Using overly simplistic data.** Constants or overly predictable data structures can allow the compiler to optimize far more aggressively than on real workloads.

**Ignoring GC and allocation.** A measurement can be skewed by GC or allocation pressure. Record allocation rates and GC events if relevant to the problem.

**Not using a proper harness.** For microbenchmarks, use Java Microbenchmark Harness (JMH) instead of writing manual timing loops with System.nanoTime() without controlling warm-up, forks, dead-code elimination, and noise factors.

### 10.3. Conceptual JMH Example

A minimal JMH benchmark can look like:

~~~java
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(java.util.concurrent.TimeUnit.NANOSECONDS)
public class SumBenchmark {
    @Param({"100", "1000"})
    int size;

    @Benchmark
    public long sum() {
        long total = 0;
        for (int i = 0; i < size; i++) {
            total += i;
        }
        return total;
    }
}
~~~

JMH manages warm-up, measurement, and forks according to benchmark configuration. Returning the result from the benchmark method lets the harness consume the computed value, reducing the risk of complete dead-code elimination.

This is only the benchmark body. To run it, the project needs JMH dependencies and plugins configured according to the version in use. You should not compare results across different machines or JDKs without recording environmental configuration.

## 11. Analyzing JIT-Related Performance Symptoms

| Symptom | Possibilities to Check | Data to Collect |
|---|---|---|
| High response time after startup | Hot code not yet compiled or compiler busy | JFR, compilation logs, latency over time |
| CPU spike during warm-up | Many methods being compiled | JFR compilation events, compiler thread CPU |
| Performance drop after a new object type appears | Profiling assumptions or inline cache changed | Compilation logs, JFR, receiver type profile |
| Method repeatedly deoptimized | Unstable optimization assumptions | LogCompilation and deoptimization events if available |
| Code cache nearly full | Too much machine code or low code cache limit | Compiler.codecache, JVM logs |
| Benchmarks vary widely across runs | Differences in warm-up, forks, GC, JIT, or system load | JMH results, JFR, JVM configuration |
| High CPU without heap growth | Hot computations, loops, lock contention, or compiler activity | CPU profile, JFR, compilation logs |

Do not conclude JIT is the cause from a single sign such as high CPU or increased latency. Correlate compilation timestamps, thread states, GC, and CPU profiles to pinpoint where actual cost lies.

## 12. Misconceptions to Avoid

1. **Treating bytecode as machine code.** Bytecode consists of JVM instructions; machine code consists of instructions for a specific CPU.
2. **Assuming the JVM always compiles the entire program before running.** The interpreter allows immediate execution; JIT compiles only segments matching runtime policy.
3. **Assuming a JIT-compiled method is compiled only once.** The JVM may recompile at a different tier or deoptimize when assumptions no longer hold.
4. **Assuming smaller methods are always inlined.** Inlining decisions also depend on profiling, compiler budgets, call sites, and other constraints.
5. **Assuming compiled code is always faster in every situation.** For code run very few times, compilation cost may not pay off.
6. **Assuming deoptimization means an application bug.** It is a valid mechanism to restore state when optimization assumptions are no longer appropriate.
7. **Assuming every JVM uses C1 and C2.** Those are HotSpot details; other JVMs may use different compilers and policies.
8. **Assuming increasing the code cache always solves performance issues.** You must verify the code cache is actually the bottleneck before changing configuration.
9. **Assuming simple loop benchmarks reflect real workloads.** JIT can eliminate or heavily optimize computations in carelessly designed benchmarks.

## Conclusion

The interpreter allows the JVM to begin executing bytecode quickly and collect runtime information. The JIT compiler uses that information to identify hot code, compile it into machine code, and apply optimizations such as inlining, constant folding, loop optimization, and escape analysis. Tiered compilation balances startup time against long-term performance.

Because JIT can rely on assumptions about observed data types and behavior, the JVM needs guards, deoptimization, and OSR to transition safely when runtime conditions change. When investigating performance, combine bytecode from javap, compilation logs, JFR, code cache info, and benchmarks with clear warm-up phases. These data points help determine whether the program is interpreting, compiling, running optimized machine code, or losing performance because an assumption no longer holds.