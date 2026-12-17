# Inlining and Its Impact on Method Call Overhead

A Java method call may need to determine the call target, pass parameters, transfer control, and resume at the caller site after the method completes. For a small method called very frequently, the overhead around the call can be significant compared to the actual work inside the method. The JIT compiler can use **method inlining** to replace a call with the method body embedded into the caller's code.

Inlining does not only eliminate some call/return operations. When the method body is brought into the same optimization scope, the compiler sees more expressions and conditions, enabling constant propagation, branch elimination, redundant check removal, escape analysis, allocation elimination, or loop optimization. Conversely, excessive inlining can bloat machine code, increase compilation cost, put pressure on the instruction cache, and degrade performance.

In the JVM, the decision to inline is typically based on method hotness, call-site profile, method size, receiver type, compilation tier, and the compiler's optimization budget. This lesson explains how the JIT weighs those benefits and costs, how virtual calls can be inlined using runtime assumptions, when deoptimization occurs, and how to observe HotSpot's decisions.

## 1. What costs does a method call have?

### 1.1 Typical call path

Consider two methods:

```java
final class PriceCalculator {
    int applyDiscount(int price, int discount) {
        return price - discount;
    }

    int total(int price, int discount, int shipping) {
        int discounted = applyDiscount(price, discount);
        return discounted + shipping;
    }
}
```

At the bytecode level, `total()` executes an invocation of `applyDiscount()`, receives the result, and adds the shipping fee. When a method has not been inlined, the JVM must execute a call path matching the invocation type:

1. Prepare the receiver and arguments according to the calling convention of the interpreter or machine code.
2. Determine the target method according to the opcode semantics.
3. Transfer control to the called method.
4. Create or set up execution state for the call.
5. Run the method body and return the result to the caller.

Physical details depend on the JVM, interpreter, JIT compiler, and CPU architecture. Not every call creates a full native stack frame or has the same cost.

### 1.2 Cost components

A method call may include:

- **Dispatch:** determining the implementation to run, especially for `invokevirtual` and `invokeinterface`.
- **Call/return control flow:** transferring to the call target and returning to the caller.
- **Argument handling:** placing the receiver/parameters where the callee expects them.
- **Frame/state management:** maintaining local variables, operand stack, return address, and metadata according to the execution model.
- **Optimization boundary:** the compiler may find it harder to see across the method boundary if the callee has not been inlined.

For large methods or methods involving I/O, database access, lock contention, or large allocations, call overhead is usually small compared to the work inside. For an extremely small method in a hot loop, dispatch and call/return overhead can account for a significant share.

### 1.3 The important cost is often missed optimization opportunities

For example, `applyDiscount()` has only a single subtraction. The call/return itself may not be expensive, but when the method is not inlined, the compiler in the caller may not know that `discount` is a constant on a specific call path, or may be unable to combine the subtraction with adjacent operations.

Inlining opens the optimization boundary: the compiler can see both the caller and callee in the same intermediate representation (IR), and simplify the entire expression. This benefit is sometimes larger than the call overhead removed.

## 2. What is inlining?

### 2.1 Concept

**Method inlining** is a compiler optimization that replaces a method call with the body of the called method at the call site. The compiler operates on an intermediate representation or internal graph, rather than simply copying source code verbatim.

Original example:

```java
int applyDiscount(int price, int discount) {
    return price - discount;
}

int total(int price, int discount, int shipping) {
    return applyDiscount(price, discount) + shipping;
}
```

Conceptually after inlining:

```java
int total(int price, int discount, int shipping) {
    return (price - discount) + shipping;
}
```

This is a language-level illustration. The final machine code may consist of just a few arithmetic instructions, or be simplified further if the compiler knows some arguments are constants.

### 2.2 Inlining does not change Java semantics

Inlining must preserve the observable outcome of the program:

- Expression evaluation order and side effects.
- Exception throwing and catching behavior.
- Dispatch rules and the selected implementation.
- Synchronization rules of `synchronized`.
- Null check, cast, and array bounds check behavior.
- Return values and effects on shared objects.

The JIT may eliminate certain checks or operations only when it proves they are unnecessary in the optimized execution path. If a profile-based assumption no longer holds, the JVM must have a fallback path or deoptimization mechanism to preserve semantics.

### 2.3 Inlining differs from source-level inline or macros

Java has no `inline` keyword to force the JVM to inline a method. Modifiers such as `final`, `private`, or `static` can help the compiler infer the call target, but do not guarantee that a method will definitely be inlined.

Inlining decisions are usually runtime JIT decisions based on profiles and heuristics. The compiler may choose not to inline a small method if the call site is cold or for other technical reasons; conversely, a method that is not tiny may still be inlined if it is hot and yields optimization benefits.

## 3. Invocation types in bytecode

The JVM has multiple method invocation opcodes. The opcode type affects how the call target is determined and what optimizations are possible:

| Opcode | General semantics | Characteristics for JIT |
|---|---|---|
| `invokestatic` | Calls a static method. | Call target is determined by the method reference; no virtual dispatch on a receiver is needed. |
| `invokespecial` | Calls a constructor, private method, or certain special calls such as `super`. | Special method selection semantics; target is usually easier to determine than a virtual call. |
| `invokevirtual` | Calls an instance method based on the runtime class of the receiver. | May require virtual dispatch; receiver profile helps the JIT devirtualize and inline. |
| `invokeinterface` | Calls a method through an interface. | May have multiple implementations; type profile and guards assist inlining. |
| `invokedynamic` | Calls a call site linked through a bootstrap method. | After linkage and profiling, the JIT can optimize the target; behavior depends on the call site. |

The JIT does not necessarily keep a literal call instruction corresponding to each opcode. After analysis and optimization, a call may disappear via inlining, be replaced by an intrinsic, or be kept as a direct/indirect call.

## 4. When does the JIT consider inlining?

### 4.1 Method and call-site hotness

The JIT typically prioritizes optimizing code that actually consumes execution time. Signals may include:

- The method is called frequently.
- The call site resides inside a hot method/loop.
- The profile shows certain receiver types appearing frequently.
- The callee is small or can be optimized well after inlining.
- The current compilation level and amount of profile data collected.

A small method called only once on a startup path is usually not worth heavy compiler optimization effort. That same method called millions of times in a request loop can become a good inlining candidate.

### 4.2 Callee size and code growth budget

Inlining increases IR size and can increase machine code size. The compiler must balance:

- Callee size and the number of nodes/bytecodes to bring into the caller.
- Depth of the inline chain (a method inlining another method, which inlines another).
- Call-site frequency.
- Number of call sites inlining the same callee.
- Compilation cost and optimization time.
- Expected speedup versus code growth.

There is no single size threshold applying to every JDK and every tier. HotSpot has different heuristics and control flags depending on version, tier, and configuration.

### 4.3 Call-site simplicity

A call site with a single clear implementation is usually easier to inline than a call site with many receiver types. However, virtual calls can still be inlined if the profile is sufficiently stable and the compiler can emit appropriate guards.

### 4.4 Tiered compilation

HotSpot typically uses tiered compilation:

| Component | Role related to inlining |
|---|---|
| Interpreter | Executes bytecode and collects initial counters/profiles. |
| C1 | Compiles quickly, can inline simple methods, and collects profiles at some tiers. |
| C2 | Can use deeper profiles to inline and perform stronger interprocedural optimizations. |
| Code Cache | Stores compiled nmethods along with required metadata. |

Tier details and heuristics depend on HotSpot version, architecture, and flags. You should not assume every method must go through a fixed C1-then-C2 sequence before being inlined.

## 5. Monomorphic, polymorphic, and megamorphic call sites

Virtual call inlining depends heavily on the actual receiver types at the call site.

### 5.1 Monomorphic call site

A call site is called **monomorphic** when the profile observes a single or dominant receiver class at that call location.

```java
interface Formatter {
    String format(int value);
}

final class DecimalFormatter implements Formatter {
    public String format(int value) {
        return Integer.toString(value);
    }
}

String render(Formatter formatter, int value) {
    return formatter.format(value);
}
```

If `render()` always receives `DecimalFormatter` at this call site, the JIT can speculate that the target is `DecimalFormatter.format()`. Machine code can check the receiver's class, execute the inlined body if the guard passes, and take a fallback path otherwise.

### 5.2 Polymorphic call site

A call site is polymorphic when multiple receiver types appear. If there are only a few common types, the JIT can inline multiple targets with type guards:

```java
final class HexFormatter implements Formatter {
    public String format(int value) {
        return Integer.toHexString(value);
    }
}
```

If the call site mainly receives `DecimalFormatter` and `HexFormatter`, the compiler can emit a sequence of type checks:

```text
if receiver is DecimalFormatter:
    run inlined DecimalFormatter.format body
else if receiver is HexFormatter:
    run inlined HexFormatter.format body
else:
    take general dispatch path
```

This is pseudo-code illustrating the idea, not mandatory assembly. The benefit is eliminating virtual dispatch for common targets; the cost is added guards and code size.

### 5.3 Megamorphic call site

A call site becomes megamorphic when many different receiver types appear, making inlining multiple implementations uneconomical or the profile unstable. The JIT may keep a general virtual/interface call instead of inlining.

For example, a framework calls `serialize()` on a shared interface, but each request creates or uses many different serializer implementations. If a call site genuinely observes a large number of receiver classes, it is difficult for the compiler to construct a profitable guard chain.

There is no fixed class count that every JVM uses to classify monomorphic, polymorphic, or megamorphic. Thresholds and heuristics are implementation details; inspect the actual profile and logs.

### 5.4 Call-site profile differs from variable declared type

A variable declared as `Formatter` does not mean the call site is necessarily megamorphic. What matters is the actual receiver classes appearing at the call location in the workload. Conversely, a variable declared with a concrete class also does not guarantee inlining if the method is cold, the callee is large, or the compiler lacks budget.

## 6. Devirtualization and inline caches

### 6.1 Devirtualization

**Devirtualization** is the process of determining or narrowing the target of a virtual call so the compiler can treat it as a direct call or inlining target. The JIT can rely on:

- Receiver type known from static types or class structure.
- `final` method/class or `private` method.
- Hierarchy analysis showing only one matching implementation in the currently known scope.
- Runtime profile showing the call site primarily receives one or a few receiver types.

Devirtualization does not always imply inlining. After knowing the target, the compiler may still keep a direct call if the callee is too large, cold, or inlining is not beneficial.

### 6.2 Inline caches and type guards

HotSpot can use profiling and inline-cache mechanisms to record receiver types at a call site. When compiled code relies on a specific receiver type, a guard verifies that assumption before running the inlined body.

```mermaid
flowchart TD
    A[Virtual call site] --> B[Read receiver type/profile]
    B --> C{Target stable?}
    C -- Single target --> D[Devirtualize]
    D --> E[Type guard]
    E --> F[Inline target]
    C -- Few targets --> G[Polymorphic guards]
    G --> H[Inline common targets]
    C -- Many targets --> I[Keep generic dispatch]
    F --> J[Fallback or deopt if guard fails]
    H --> J
```

The diagram illustrates general decision paths. Specific inline cache, guard, and fallback structures depend on compiler tier and HotSpot version.

### 6.3 Type profiles change with workload

A call site may be monomorphic during warmup but polymorphic when production traffic changes. If the JIT inlined based on a stable receiver assumption, the runtime must ensure new receivers are still handled correctly via guards, uncommon traps, deoptimization, or new compilation.

Therefore, a benchmark using only one implementation may evaluate performance too optimistically compared to production with multiple implementations.

## 7. Interprocedural optimizations unlocked by inlining

Much of inlining's value comes from letting the compiler see both the caller and the callee together.

### 7.1 Constant propagation and constant folding

```java
static int scale(int value, int factor) {
    return value * factor;
}

int calculate() {
    return scale(10, 4);
}
```

After inlining, the compiler can see that the arguments are constants and fold the expression to `40`. If the result is not needed for other side effects, part or all of the computation can be eliminated.

### 7.2 Dead-code elimination

```java
static int choose(boolean enabled) {
    if (enabled) {
        return 100;
    }
    return 200;
}

int fixedPath() {
    return choose(true);
}
```

Inlining lets the compiler see that `enabled` is `true`; the other branch can be eliminated. If the method is not inlined, the compiler might not be able to prove this at the caller.

### 7.3 Redundant check elimination

After inlining, the compiler can prove that a null check, cast check, or bounds check cannot fail along a specific execution path. Removal is valid only when exception semantics and side effects remain preserved.

### 7.4 Escape analysis and scalar replacement

```java
final class Pair {
    final int left;
    final int right;

    Pair(int left, int right) {
        this.left = left;
        this.right = right;
    }
}

int sumPair(int value) {
    Pair pair = new Pair(value, value + 1);
    return pair.left + pair.right;
}
```

If `Pair` does not escape the method and the JIT sees enough of the constructor body and field reads via inlining, escape analysis can prove the object does not need to exist as an ordinary heap object. The compiler can scalar-replace the object with two numeric values and eliminate the allocation.

This is a conditional optimization, not a guarantee that every local object will be stack-allocated. If the reference escapes, is stored in a shared field, or passes through an unanalyzable code path, the allocation may remain.

### 7.5 Lock elimination and lock coarsening

Inlining can help the compiler see object and monitor scopes more clearly. If an object is proven not to escape the thread, the JIT can eliminate certain lock operations because no other thread can contend on that monitor. In some cases, adjacent synchronized regions can be merged (lock coarsening) to reduce overhead.

These optimizations must preserve synchronization semantics and are applied only when the compiler proves appropriate conditions. Inlining by itself does not arbitrarily strip `synchronized`.

### 7.6 Loop optimization

If a small method is called inside a loop, inlining it helps the compiler optimize across the call boundary:

```java
for (int i = 0; i < values.length; i++) {
    total += normalize(values[i]);
}
```

If `normalize()` is inlined, the JIT can hoist loop-invariant conditions out of the loop, simplify branches, or combine operations with the loop body. This is why a small method called in a hot loop can be an important inlining candidate.

## 8. Benefits and costs of inlining

### 8.1 Benefits

- Reduces or eliminates call/return and part of dispatch overhead.
- Enables cross-method constant propagation and constant folding.
- Creates opportunities for dead-code elimination and redundant check removal.
- Assists escape analysis, scalar replacement, and lock optimization.
- Opens opportunities for loop body optimization and register allocation over a larger code region.
- Can reduce indirect branches and improve branch predictability at the call site.

### 8.2 Costs and risks

| Cost | Why it can happen |
|---|---|
| Code bloat | The callee body is duplicated into multiple call sites, increasing code size. |
| Instruction-cache pressure | Larger code can make the CPU instruction cache less effective. |
| Increased compile time | Larger IR makes optimization and register allocation take longer. |
| Register pressure | More live values at once can increase spills/reloads. |
| Branch complexity | Inlining multiple targets or many branches can complicate code. |
| Code Cache pressure | More nmethods or larger machine code occupy more Code Cache space. |
| Startup/warmup cost | The JIT must perform more compilation before reaching steady state. |

More inlining is not always better. A large method inlined into many places can significantly bloat code, cause instruction-cache misses, and reduce throughput even though the number of calls drops.

### 8.3 Why small methods are often inlined, but not always

Small methods have low code growth cost and are easy to optimize. However, the compiler also considers hotness, call-site profile, compilation tier, inline depth, exception paths, recursion, and optimization budget. A small but very cold method may not be worth inlining; a large but hot method may be partially inlined or inlined only at certain call sites.

## 9. Cases where inlining is restricted

The JIT may reject or limit inlining in situations such as:

- The callee is too large or inlining would push the caller over its code growth budget.
- The call site is cold or does not yet have a reliable profile.
- A virtual call has too many receiver types with no dominant target.
- The method has special structures, native boundaries, or bytecodes the compiler cannot inline under current rules.
- Inlining depth has reached a heuristic limit.
- Recursion or mutual recursion prevents bounded useful code expansion.
- The compiler queue/CPU budget or Code Cache is under pressure.
- Inlining could increase register pressure or worsen code layout.

Some native or library methods may be handled by an **intrinsic**: the JIT replaces the call with a specialized machine operation sequence instead of inlining a normal Java body. Intrinsics are a separate mechanism; not every fast JDK call should be assumed to be inlining.

## 10. Recursion and inlining

A method that calls itself or participates in a recursive call chain cannot be expanded infinitely in machine code. The JIT may inline a few levels of recursion when beneficial, but must cap depth and code size.

```java
static int factorial(int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}
```

The compiler may optimize some small cases or inline part of a call chain, but that does not mean all recursion turns into a finite block of code by expanding every call. If you need to avoid recursion overhead or stack depth, evaluate an iterative algorithm; do not rely on assuming the JIT will automatically convert recursion into a loop.

## 11. Inlining and deoptimization

### 11.1 Speculative inlining

For a monomorphic virtual call site, the JIT can inline the common implementation and insert a guard checking the receiver type. This is **speculative optimization**: the compiler optimizes based on the profile while keeping a mechanism to handle cases where the assumption fails.

For instance, at compile time the call site only observed `DecimalFormatter`. Machine code can verify the receiver has that exact class, then run the inlined `format()` body. If another receiver appears, the JVM takes a fallback path or triggers an uncommon trap/deoptimization depending on the situation.

### 11.2 When the profile changes

If the workload later passes `HexFormatter` to the call site, the guard may fail. The JVM must still invoke the right implementation according to Java dispatch semantics. The runtime can:

- Enter the general/fallback call path.
- Record the new type in the profile.
- Deoptimize the compiled frame if the current code cannot safely continue under the old assumption.
- Recompile with the new polymorphic profile or a different strategy.

Not every new receiver type necessarily causes deoptimization; behavior depends on the guard structure, inline cache, and compiler.

### 11.3 Deoptimization reconstructs logical frames

When deoptimization occurs, the JVM uses compiled code metadata to reconstruct the required Java state: logical frames, local variables, operand stack, and bytecode position. An inlined method can reappear as a logical frame in a stack trace or debugger even though it previously had no separate native frame.

This allows the JVM to preserve exception semantics, stack traces, and execution continuity when a speculative assumption no longer holds.

## 12. Synchronized, exceptions, and stack traces after inlining

### 12.1 Synchronized methods

Inlining a synchronized method does not allow the JVM to ignore monitor semantics. The compiler must preserve monitor acquisition and release according to the method's semantics. If it proves the object cannot be shared or the lock cannot be contended, some lock operations may be optimized via escape analysis/lock elimination; that is a separate conditional optimization.

### 12.2 Exceptions and finally

Inlining must preserve exception table protection ranges, catch handler order, and `finally` behavior. If the callee throws an exception, the caller still observes the exception under Java semantics as if the method had been called normally. The JIT may merge code paths, but must not alter the exception type or observable side-effect order.

### 12.3 Stack traces and debuggers

An inlined method may not have its own native stack frame. Nevertheless, the JVM retains metadata so runtime tools can reconstruct logical inline frames when needed. Java stack traces typically still display inlined methods according to Java semantics, though exact visibility depends on the JVM, optimization state, and observation tool.

For this reason, whether a method appears in a native profiler stack should not be used as sole proof of whether it was inlined. Combine compilation logs, JFR, and profilers that support inline frames.

## 13. Observing inlining decisions on HotSpot

### 13.1 PrintCompilation and PrintInlining

HotSpot provides diagnostic flags to see which methods are compiled and why calls are inlined or not inlined:

```bash
java -XX:+UnlockDiagnosticVMOptions \
     -XX:+PrintCompilation \
     -XX:+PrintInlining \
     -jar app.jar
```

`PrintCompilation` shows compilation events, tiers, and methods. `PrintInlining` prints the call tree and whether the compiler inlined callees. Depending on the version, output may include reasons such as `inline`, `hot`, `too big`, `virtual call`, `callee is too large`, or `not inlineable`.

Reason strings and formats are not stable APIs across all JDK versions. Read the output of the exact runtime being executed. Diagnostic logging can produce large output and affect runtime timing; do not enable it during normal production latency measurements.

### 13.2 XML compilation logs

HotSpot can write detailed compilation logs:

```bash
java -XX:+UnlockDiagnosticVMOptions \
     -XX:+LogCompilation \
     -XX:LogFile=hotspot-compilation.xml \
     -jar app.jar
```

This log can be analyzed with JITWatch to inspect compilations, inline trees, nmethods, and related information. Flags, schemas, and analysis details depend on the HotSpot/JITWatch version.

### 13.3 JFR

JFR helps place compilation and method activity in workload context:

```bash
jcmd <pid> JFR.start name=runtime settings=profile duration=60s filename=runtime.jfr
jfr summary runtime.jfr
jfr print --events jdk.Compilation runtime.jfr
```

The `jdk.Compilation` event can provide compilation information depending on the JDK and recording settings. JFR is useful for correlating compilation timing with CPU samples, thread states, allocations, and GC. To inspect detailed inline/not-inline reasons, `PrintInlining` or compilation logs are usually more direct.

### 13.4 javap does not show whether the JIT inlined a call

Using:

```bash
javap -c -p com.acme.PriceCalculator
```

`javap` displays the bytecode stored in the class file, such as `invokevirtual` or `invokestatic`. It does not show the JIT's inlining decisions in a given run. Bytecode still contains the invoke instruction even when the JIT has inlined the method at runtime.

## 14. Measuring the impact of inlining with JMH

### 14.1 Why hand-written benchmarks are easily wrong

A benchmark using `System.nanoTime()` around a few method calls can mistakenly measure:

- Class loading and initialization.
- Interpreter execution before warmup.
- JIT compilation and OSR.
- Dead-code elimination if the result is unused.
- Constant folding if inputs are always constants.
- Noise from scheduler, CPU frequency scaling, and GC.

Inlining also makes benchmarks comparing two small methods tricky: both may be inlined and optimized into the exact same code even though the source code has different call structures.

### 14.2 Representative benchmark

A simple JMH example:

```java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class InlineBenchmark {
    private int value = 17;

    private int addOne(int input) {
        return input + 1;
    }

    @Benchmark
    public int callSmallMethod() {
        return addOne(value);
    }

    @Benchmark
    public int inlineEquivalent() {
        return value + 1;
    }
}
```

The JIT can inline `addOne()` and make the two benchmarks equivalent in machine code. That is not a failed benchmark; it reflects an optimization that a real application may also receive. Inspect compilation logs to understand how the code was optimized.

### 14.3 Controlled experiments

JMH provides the `@CompilerControl` annotation for certain compilation-control experiments, such as preventing a method from being inlined in a benchmark:

```java
import org.openjdk.jmh.annotations.CompilerControl;

@CompilerControl(CompilerControl.Mode.DONT_INLINE)
private int addOneNoInline(int input) {
    return input + 1;
}
```

This is an experimental tool for comparing an inlined versus non-inlined path; it alters optimization conditions and does not fully represent a production application. Do not use annotations or flags forcing no-inline as a default optimization in business code.

### 14.4 Benchmarking rules

- Use warmup and multiple forks to separate compilation state across runs.
- Use representative inputs; avoid benchmarking only one receiver type if production is polymorphic.
- Return results or use `Blackhole` to prevent dead-code elimination.
- Measure throughput and latency according to real goals.
- Observe allocation, GC, and CPU profiles concurrently.
- Run on the same JDK, flags, hardware, and CPU quota configuration.
- Do not enable heavy diagnostic logs during official measurement runs; use a separate run to understand compiler decisions.
- Do not conclude an optimization is good solely from a tiny microbenchmark; verify with an application workload.

## 15. When should design be tuned to support inlining?

You should not rewrite every method just to "help the JIT inline." Consider the following principles when profiles show a hot call site:

- Keep hot-path methods small with clear responsibilities, and avoid packing many rare branches into the same callee if it bloats inlined code.
- Avoid passing excessive receiver implementations through a single call site when the architecture allows reasonable grouping or workload partitioning.
- Keep interface abstractions when they aid design; the JIT can devirtualize when profiles are stable. Do not strip abstractions merely out of fear of virtual calls.
- Avoid adding unnecessary wrapper methods on the hot path if they bring no design or reuse value.
- Do not break a large method into dozens of tiny methods expecting every one to be inlined; the compiler has heuristics and a code growth budget.
- Keep side effects and synchronization clear so the compiler can optimize when conditions are safe.
- Measure before and after on a real workload; if the bottleneck is I/O, memory bandwidth, or lock contention, inlining may make no significant difference.

## 16. Common scenarios

| Symptom | Possible interpretation | Evidence to inspect |
|---|---|---|
| Small method inside a hot loop | Inlining can reduce call overhead and unlock cross-method optimizations. | CPU profile, `PrintInlining`, JMH. |
| Interface call not inlined | Call site may be polymorphic/megamorphic or profile is insufficient. | Receiver type profile, inline log. |
| `too big` in inline log | Callee exceeds heuristic/code growth budget at that call site. | Method size, call frequency, tier, and caller. |
| Lots of inlining yet lower performance | Code bloat, instruction-cache pressure, or higher compile cost. | CPU profile, code size/Code Cache, benchmark. |
| Performance shifts when workload shifts | Type profile changes may cause guard failures, deopt, or recompilation. | Compilation/deoptimization log, JFR, receiver distribution. |
| Stack trace shows inlined method | JVM reconstructs logical frames from metadata. | Stack trace/JFR and compilation log. |
| `javap` still shows `invokevirtual` | That is original bytecode; JIT may inline at runtime. | `PrintInlining` or JIT compilation log. |
| JIT does not inline native method | Native boundary or intrinsic policy may govern it. | Compiler log and specific JDK intrinsic docs. |

## 17. Procedure for investigating method call cost

1. Use a CPU profiler or JFR to identify genuinely hot methods/call sites.
2. Inspect bytecode and invocation types with `javap -c -p` to understand dispatch semantics.
3. Enable `PrintCompilation` and `PrintInlining` in a test environment to see whether the compiler inlined or rejected the call.
4. For virtual/interface calls, check the number of receiver types and profile stability.
5. Evaluate cross-method optimizations that may appear: constant propagation, dead-code elimination, escape analysis, lock elimination, and loop optimization.
6. If inlining was rejected, read the reason and consider code size, call-site hotness, polymorphism, recursion, or compiler budget.
7. If the workload changes, check for guard failures, deoptimization, and recompilation.
8. Benchmark with JMH using warmup/forks and representative data; check throughput, latency, allocation, and GC.
9. Only change design or JVM flags when backed by evidence and validated at the application level.

## 18. Key takeaways

- Inlining is a JIT optimization that replaces a method call with the callee body within the caller's code scope.
- The benefit is not only removing call/return; importantly, it opens interprocedural optimization opportunities.
- The JIT weighs hotness, call-site profile, receiver types, callee size, inline depth, and code growth budget.
- `invokestatic`/`invokespecial` usually have clearer targets; `invokevirtual`/`invokeinterface` may require devirtualization and type guards.
- Monomorphic call sites are easier to inline; polymorphic sites may inline multiple targets; megamorphic sites are usually hard to inline profitably.
- `final`, `private`, and `static` help target inference but are not commands forcing inlining.
- Inlining can unlock constant propagation, dead-code elimination, bounds-check elimination, escape analysis, scalar replacement, lock optimization, and loop optimization.
- Excessive inlining causes code bloat, higher compile time, register pressure, instruction-cache pressure, and Code Cache usage.
- Speculative inlining based on profiles requires guards; if assumptions change, the JVM can fall back, deoptimize, or recompile.
- Inlining must preserve exceptions, finally, monitor semantics, and observable Java behavior.
- `javap` shows bytecode, not whether the JIT inlined at runtime. Use `PrintInlining`, compilation logs, and JFR to observe.
- Use JMH with warmup/forks and representative workloads; avoid tiny homegrown benchmarks or concluding from a single number.

When a method call appears on a hot path, consider both the call cost and the optimization opportunities blocked by the method boundary. Inlining can help the JIT eliminate dispatch and simplify an entire computation path, but it can also bloat code and increase runtime costs. The right decision must rely on profiles, inline logs, and benchmarks reflecting real workloads.
