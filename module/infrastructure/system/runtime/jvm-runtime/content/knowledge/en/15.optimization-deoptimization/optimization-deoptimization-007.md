# Deoptimization and State Reconstruction to Resume Execution

The JIT compiler can generate very fast machine code by relying on assumptions observed while an application runs. For example, a method call site may almost always receive the same object type, or at compile time a class may not yet have any subclasses. Those assumptions help the compiler inline calls, eliminate generic branches, or omit certain checks.

Yet program behavior can change. A new object type may appear, a new subclass may be loaded, or a rare branch may execute. When optimized machine code no longer matches actual state, the JVM needs to fall back to general execution while preserving program semantics. That mechanism is called **deoptimization**.

Deoptimization is not simply stopping the JIT or restarting the entire method from the beginning. The JVM must reconstruct the program's logical state at an appropriate bytecode point: local variables, operand stack, inlined frames, and even objects whose physical allocation the compiler had previously eliminated. After reconstruction, the JVM can continue with the interpreter or less optimized code, collect more profiles, and then recompile.

This lesson belongs to the Optimization and Deoptimization section of the `RUNTIME_JVM_RUNTIME` module. Understanding deoptimization explains why the JIT can optimize based on profiles while preserving correctness, why a method can be compiled multiple times, and why compilation logs sometimes contain uncommon trap events or `made not entrant` states.

## Objectives

After this lesson, you will be able to:

- Explain the relationship among speculative optimization, deoptimization, and program correctness.
- Recognize common reasons compiled machine code becomes unsuitable.
- Describe how the JVM reconstructs local variables, the operand stack, and inlined frames.
- Explain why an object eliminated via scalar replacement can still be materialized when deoptimization occurs.
- Distinguish deoptimization from Java exceptions, OSR, and compiled code invalidation.
- Read several JIT indicators in `PrintCompilation`, compilation logs, and JFR.
- Investigate the impact of deoptimization without prematurely concluding that every deopt is a performance bug.

## 1. Why does the JIT need deoptimization capability?

Java bytecode describes general program behavior. The JIT compiler can emit faster machine code by specializing execution paths according to runtime data. However, specialized code is valid only as long as the assumptions it relies on remain in effect.

For example, an interface may have multiple implementations:

~~~java
interface PriceRule {
    int apply(int price);
}

final class DiscountRule implements PriceRule {
    public int apply(int price) {
        return price - 10;
    }
}

final class TaxRule implements PriceRule {
    public int apply(int price) {
        return price + 5;
    }
}

int calculate(PriceRule rule, int price) {
    return rule.apply(price);
}
~~~

Initially, the call site in `calculate` may receive only `DiscountRule`. The runtime profile records that receiver type. The JIT can inline `DiscountRule.apply` into `calculate` and emit a guard checking the receiver type before executing the specialized code.

Later, the application passes `TaxRule` to the same call site. The assumption "only `DiscountRule`" no longer holds. The JVM must transition to a general execution path or a more suitable code version.

Without deoptimization, the JVM would have to reject profile-based optimizations or risk executing incorrect semantics when assumptions change. Deoptimization enables the JIT to optimize aggressively for common cases while still handling other cases accurately.

### 1.1. Speculative optimization

Speculative optimization is optimizing based on an assumption supported by profiles or runtime state. Examples include:

- A call site usually receives only one receiver type (monomorphic).
- A call site usually receives a small number of receiver types (polymorphic).
- A class currently has no other subclasses and the compiler can rely on the class hierarchy.
- A conditional branch usually goes one way.
- A data type or value exhibits stable characteristics in the workload.

The JIT can emit fast code for the expected case and place guards or dependencies to detect when the assumption ceases to hold.

### 1.2. Guards and dependencies

Two common mechanisms:

- **Guard:** checks a condition directly in machine code, such as whether the receiver has the optimized type. If the guard fails, execution can enter an uncommon trap or a general handling path.
- **Dependency:** the compiler records that compiled code depends on a runtime condition, such as a class hierarchy assumption. When the condition changes, the JVM can invalidate the affected code version.

Guards usually check at the execution site; dependencies can cause code to be marked unsuitable when runtime state changes. Both prevent the JVM from having to assume behavior observed in the past will always hold.

## 2. What is deoptimization?

Deoptimization is the process of transitioning execution out of optimized machine code into a more general execution representation, typically the interpreter or a less optimized code version. The goal is to resume the program from a logical state equivalent to what bytecode specifies.

This process typically involves the following key steps:

1. The JVM detects that machine code no longer satisfies an assumption or needs to transition back to bytecode state.
2. The runtime identifies the deoptimization point and state metadata stored by the compiler alongside the machine code.
3. The JVM reconstructs logical frames, local variables, the operand stack, and needed state.
4. Objects optimized away from the heap can be recreated if resumed execution needs them.
5. The JVM resumes at the appropriate bytecode index (BCI) using the interpreter or suitable execution path.
6. The profile can be updated; the method may be recompiled later.

Deoptimization is an internal JVM mechanism. Normal Java application code does not receive an exception merely because a method was deoptimized.

### 2.1. Deoptimization does not mean restarting the entire method

The JVM must resume at the matching bytecode point, not arbitrarily restart the method from the beginning. If the method has already written data, sent a request, or updated state, restarting from the top could repeat side effects and alter program behavior.

Therefore, the compiler stores enough metadata for the runtime to know the logical state at deoptimizable points. The JVM selects the appropriate continuation or re-execution point to preserve semantics without losing or repeating completed operations.

## 3. Situations that commonly lead to deoptimization

Not every deoptimization shares the same cause. Common situations on HotSpot include:

### 3.1. A new receiver type appears

A call site initially sees only one implementation. The JIT inlines that method and places a guard on the receiver type. When another implementation arrives, the guard no longer holds.

~~~java
interface Renderer {
    int render(int value);
}

final class FastRenderer implements Renderer {
    public int render(int value) {
        return value * 2;
    }
}

final class SafeRenderer implements Renderer {
    public int render(int value) {
        return Math.max(0, value);
    }
}

static int renderValue(Renderer renderer, int value) {
    return renderer.render(value);
}
~~~

If the warmup workload uses only `FastRenderer`, the JIT can specialize the call site. When `SafeRenderer` is passed in, the JVM must handle the new case. Depending on profile, compiler, and machine code state, the runtime may go through an uncommon trap, deoptimize the frame, or use a general dispatch path.

This is not guaranteed to happen on every run of the example. The JIT may choose a different strategy, so use logs or JFR to confirm actual behavior.

### 3.2. Class hierarchy changes

The compiler can rely on Class Hierarchy Analysis (CHA) to optimize a virtual call when, at compile time, no subclasses or implementations exist that alter the callable target set.

If a new class is later loaded and breaks the CHA assumption, the JVM can mark the dependent machine code unsuitable (`not entrant`). Frames currently executing the old code may need to be deoptimized at an appropriate runtime point; new calls will not enter the invalidated code version.

This is especially relevant in plugin applications, containers, or dynamic class-loading systems. Loading a new class can invalidate assumptions the JIT used earlier.

### 3.3. Rare branches or uncommon paths execute

If the profile shows a branch almost never occurs, the JIT can optimize the common path and turn the rare branch into an uncommon trap. When the rare branch actually runs, the runtime restores bytecode state to execute the general path.

For example, a method processes almost exclusively valid inputs but occasionally hits an edge case. The JIT can optimize the common path while handling edge cases via a slower path.

### 3.4. Type or state assumptions become invalid

Guards and dependencies can rest on concrete types, class hierarchies, linkage states, or other internal assumptions. When conditions change, the JVM can deoptimize or invalidate the related machine code.

Do not infer root causes merely from seeing a method appear multiple times in logs. Inspect the reason, action, compile ID, tier, and runtime context.

### 3.5. Diagnostic tools or runtime modifications

Operations such as debuggers, JVMTI, or class-redefinition mechanisms may require the JVM to return compiled code to an observable state or recompile. Exact behavior depends on the tool and JVM version.

Hence, when comparing JIT behavior in debug environments versus production, account for the fact that observation tools can alter compilation and optimization activity.

## 4. How does the JVM reconstruct execution state?

This is the core of deoptimization. Optimized machine code does not necessarily keep every Java variable in an easy-to-read location:

- A local variable may reside in a CPU register.
- Two variables may share one value after optimization.
- A variable may be completely eliminated because it no longer affects results.
- Multiple methods may be inlined into one block of machine code.
- An object may be replaced by individual scalar values instead of allocating a real object.

To return to bytecode, the JVM must reconstruct the logical state required by the Java program.

### 4.1. Metadata describing state at deoptimization points

The compiler stores debug information / scope information attached to machine code. This metadata maps machine state back to bytecode state:

- Corresponding method and bytecode index (BCI).
- Local variable values.
- Operand stack values.
- Relationships among inlined frames.
- Logical object state and information needed to materialize objects.
- Monitor state needed to continue with proper synchronization semantics.

This information is not only for debuggers. It also allows the runtime to reconstruct frames when deoptimization occurs.

### 4.2. Restoring local variables and the operand stack

Consider the method:

~~~java
int calculate(int base, int factor) {
    int adjusted = base + 3;
    int result = adjusted * factor;
    return result;
}
~~~

The compiler can keep `base`, `adjusted`, or `result` in registers, or fold the operations into a single machine expression. When deoptimization needs to return to the interpreter, the JVM must recreate local variable values and the operand stack matching bytecode state at the continuation point.

Not every source variable necessarily has a value that needs restoring. If a variable is no longer live (dead) at that point, the runtime does not need to reconstruct it. What must be ensured is that every value used by subsequent bytecode has the correct state.

### 4.3. Restoring inlined frames

Inlining can make multiple method calls disappear from the physical call stack. Example:

~~~java
int normalize(int value) {
    return Math.abs(value);
}

int score(int value) {
    return normalize(value) + 10;
}
~~~

If `normalize` is inlined into `score`, machine code may no longer have a separate physical frame for `normalize`. Logically, however, the program still has execution steps corresponding to both methods.

When deoptimization happens inside inlined code, the JVM can use metadata to reconstruct the merged logical frames. The thread can return to the interpreter with stack frames corresponding to `score` and `normalize`, at the appropriate BCIs.

This is why stack traces or debugger views after deoptimization can still reflect the source method structure even though machine code inlined them.

### 4.4. Materializing scalar-replaced objects

Escape analysis can enable the JIT to eliminate allocating an object if the compiler proves it does not escape the needed scope. Instead of creating a heap object, the compiler can hold its fields as individual scalar values.

~~~java
class Point {
    int x;
    int y;
}

int distanceSquared() {
    Point point = new Point();
    point.x = 3;
    point.y = 4;
    return point.x * point.x + point.y * point.y;
}
~~~

If the JIT scalar-replaces `Point`, the object may not physically exist on the heap in the optimized code path. Yet when deoptimization needs to resume at a point where the object must be observed or used as a real object, the JVM can **materialize** it:

1. Use metadata to identify the `Point` class.
2. Recover the `x` and `y` fields from available scalar values.
3. Allocate the object if required.
4. Populate the fields with the proper logical values.
5. Place the object reference into the reconstructed frame.

Thus, an object previously eliminated physically can reappear right on time when the runtime needs to return to bytecode semantics.

Not every deoptimization must materialize objects. Only logical objects needed for continuing state or runtime observation must be reconstructed.

### 4.5. Preserving monitor and synchronization state

The JIT can optimize some lock operations when it proves lock elimination or coarsening is safe. When deoptimization occurs, the runtime must still preserve `synchronized` semantics and required monitor state.

The compiler/runtime must therefore track lock information in metadata and restore corresponding synchronization state. Deoptimization must never drop a monitor logically held by the program or create an out-of-order lock release/acquisition.

This is one reason state reconstruction must rely on exact metadata rather than simply jumping back to an approximate source line.

## 5. Where does execution resume after deoptimization?

The JVM resumes at a bytecode location matching the reconstructed state. That point is typically identified by the method's BCI (bytecode index).

Depending on the cause, the runtime can:

- Resume in the interpreter at the identified BCI.
- Continue on a more general execution path after a guard failure.
- Re-execute a bytecode operation if that operation has not yet taken effect under program semantics.
- Transition to another compiled code version if a suitable one exists.

The JVM must preserve side effects that have already occurred. For example, if an I/O call completed prior to the deoptimization point, the runtime must not re-execute that call simply because it returned to the interpreter.

### 5.1. Safepoints and state transition points

The JVM needs a consistent state to inspect frames and restore data. HotSpot uses points where the runtime can coordinate thread state, typically tied to safepoints or deoptimization mechanisms at appropriate locations.

Do not interpret this as "every deoptimization pauses the entire application for a long duration." Cost and coordination depend on the cause, number of frames to process, involved threads, and HotSpot version.

### 5.2. Deoptimization in the current frame and calling frames

If code was inlined, the state needing reconstruction may span multiple logical frames. If a method running in optimized machine code calls another method, a deoptimization point may require restoring part of the active frame chain.

Therefore, deoptimization does not necessarily affect only the single method named in logs. It can involve frames residing inside an inlined call chain or depending on an invalidated nmethod.

## 6. Deoptimization, uncommon traps, and invalidation

These terms are related but not synonymous:

| Concept | Meaning |
|---|---|
| Speculative optimization | Optimization based on assumptions from profiles or runtime state |
| Guard failure | A condition checking an assumption is no longer true at the execution site |
| Uncommon trap | Runtime handling path for rare situations or broken optimization assumptions |
| Deoptimization | Leaving optimized machine code and reconstructing bytecode state |
| Invalidation | Marking compiled code invalid / unsuitable for new calls because a dependency changed |
| Recompilation | Compiling again based on updated profiles or state |

An uncommon trap can lead to deoptimization. Invalidation can prevent code from being used for new calls and may require deoptimizing active frames. However, not every invalidation immediately transitions all frames, and not every deoptimization originates from the exact same kind of guard failure.

### 6.1. made not entrant and made zombie

In HotSpot compilation logs, you may encounter states such as:

- **made not entrant:** the compiled code version is no longer selected for new method entries. Frames currently using it may still exist briefly or be handled via an appropriate deoptimization mechanism.
- **made zombie:** the code version is no longer in use and can be reclaimed when runtime conditions allow.

Do not read `made not entrant` as "the method was deleted from the program." Bytecode and the Java method still exist; only that specific machine-code version is no longer chosen for new calls.

## 7. Example illustrating a profile change

The example below intentionally creates a call site receiving multiple implementations in two phases:

~~~java
interface Formatter {
    String format(int value);
}

final class CompactFormatter implements Formatter {
    public String format(int value) {
        return "v=" + value;
    }
}

final class VerboseFormatter implements Formatter {
    public String format(int value) {
        return "value is " + value;
    }
}

public class ProfileChange {
    static String render(Formatter formatter, int value) {
        return formatter.format(value);
    }

    public static void main(String[] args) {
        Formatter compact = new CompactFormatter();
        Formatter verbose = new VerboseFormatter();

        for (int i = 0; i < 2_000_000; i++) {
            render(compact, i);
        }

        System.out.println(render(verbose, 42));
    }
}
~~~

In a specific HotSpot run:

1. The loop phase can make `render` and the call site hot.
2. The profile may show `CompactFormatter` as the dominant receiver type.
3. The JIT may inline `CompactFormatter.format` with a guard.
4. The final call passes `VerboseFormatter`, breaking the receiver assumption.
5. The JVM may go through an uncommon trap/deoptimization or take another suitable dispatch path.

There is no guarantee that 2,000,000 iterations always promote the method to a particular tier, or that the final call always triggers deoptimization. Outcomes depend on the JDK, compiler policy, profiles, and other optimizations. The example's purpose is to create an observable scenario, not a deterministic deoptimization test.

## 8. Performance impact of deoptimization

Deoptimization has a cost because the JVM must switch state and may return to the interpreter or less optimized code. Impacts can include:

- Increased latency at the moment of the trap or frame transition.
- Temporarily lower throughput while code resumes in the interpreter.
- Cost of materializing objects or reconstructing frames.
- Cost of re-profiling and recompiling.
- Increased compiler thread activity and code cache usage if a method compiles multiple times.

However, deoptimization is a normal part of the JIT. A few deopts during warmup or when workloads change do not automatically prove a problem.

What warrants attention is:

- Whether a method deoptimizes repeatedly for the same reason.
- Whether the workload continuously changes receiver types or class hierarchies.
- Whether code is repeatedly compiled, invalidated, and recompiled.
- Whether those events correlate with unusual latency or CPU spikes.
- Whether deoptimization occurs on a critical code path or only on a rare branch.

## 9. Observing deoptimization on HotSpot

To investigate, combine compilation logs, detailed compilation logs, JFR, and a representative workload. The flags below are specific to HotSpot; check your JDK's documentation because support and formatting can vary.

### 9.1. PrintCompilation

Compilation logging can be enabled:

~~~bash
java -XX:+PrintCompilation -jar application.jar
~~~

Output typically shows compile IDs, tiers, methods, code size or OSR markers, and code version state. Some lines may show methods marked `made not entrant`.

`PrintCompilation` is useful for seeing which methods are compiled and when code states change. However, it does not always provide full reasons for each deoptimization.

### 9.2. LogCompilation

HotSpot can write more detailed compilation logs:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+LogCompilation -XX:LogFile=hotspot-compilation.xml -jar application.jar
~~~

The log file may include compilation tasks, profiles, uncommon traps, reasons, and actions. Log structure can grow very large and varies across versions.

When analyzing, look for:

- Method name and compile ID.
- Tier and compilation type.
- Uncommon trap entries.
- Reason for the trap and runtime action.
- Timestamps when the method became `made not entrant` or was recompiled.

Do not parse the XML assuming a fixed element order or reason naming scheme. Use documentation/tools matching the HotSpot version that generated the log.

### 9.3. JFR

Java Flight Recorder can capture compilation and deoptimization events depending on JDK, recording profile, and event configuration:

~~~bash
jcmd <pid> JFR.start name=jit-analysis settings=profile duration=60s filename=jit-analysis.jfr
~~~

Once the recording completes, inspect event metadata:

~~~bash
jfr metadata jit-analysis.jfr
~~~

If the recording includes deoptimization events, filter them:

~~~bash
jfr print --events jdk.Deoptimization jit-analysis.jfr
~~~

Event names and specific fields depend on the JDK version. Check the metadata of the actual recording file before assuming an event exists. JFR helps place deoptimization activity on a timeline alongside compilation, CPU, GC, and thread activity.

### 9.4. jcmd and code cache

On HotSpot, inspect supported runtime commands:

~~~bash
jcmd <pid> help
~~~

Some versions provide:

~~~bash
jcmd <pid> Compiler.queue
jcmd <pid> Compiler.codecache
~~~

These commands help inspect the compilation queue and code cache status. They do not replace deoptimization logs, but can help detect compiler queue or code cache pressure.

## 10. Reading a JIT event sequence

When logs show a method compiled and then invalidated, correlate events by compile ID and timestamp:

~~~text
Profile accumulates
      |
      v
Compile method at lower/higher tier
      |
      v
Machine code is used
      |
      v
Assumption no longer holds or uncommon path appears
      |
      v
Trap / deoptimization / invalidation
      |
      v
Restore frames and continue via general path
      |
      v
Profile updates
      |
      v
Possible recompilation with new profile
~~~

When reading logs, do not just search for the keyword `deopt`. Ask:

1. Which method was affected?
2. At which tier was the code compiled?
3. Did deoptimization involve OSR or a normal entry point?
4. What was the reason for the uncommon trap or invalidation?
5. Was old code marked `made not entrant`?
6. Was the method recompiled afterward?
7. Did this timing correlate with latency, CPU, or workload shifts?

## 11. Distinguishing deoptimization from other phenomena

| Phenomenon | Nature | Key indicators |
|---|---|---|
| Java exception | Program control flow handling an error or exceptional condition | Exception object, stack trace, and `catch`/`finally` mechanism |
| Deoptimization | JVM transitions from optimized machine code to a more general execution state | Trap, deopt event, frame reconstruction |
| OSR | Transitions a running frame from interpreter/code level into compiled code at loop entry | OSR compilation and special entry point |
| Invalidation | Compiled code is no longer used due to changed dependency/assumption | `made not entrant` or similar state |
| Recompilation | Creates a new machine code version based on current profile or policy | New compile task and new compile ID |
| Thread scheduling | OS/JVM pauses or resumes a thread | `RUNNABLE`, `BLOCKED`, `WAITING`, or OS thread state |
| Garbage collection | Reclaims or relocates objects according to the collector | GC events, pauses, and heap changes |

Deoptimization is not a Java exception and does not mean the thread terminated. The thread continues executing after the JVM restores required state.

## 12. Procedure for investigating repeated deoptimization

When suspecting deoptimization is causing performance instability, follow these steps:

1. **Record runtime details:** JDK version, JVM vendor, architecture, collector, tiered compilation, and compiler flags.
2. **Reproduce the workload:** use the same data, receiver type distribution, request rate, and load pattern as the affected environment.
3. **Collect compilation evidence:** enable `PrintCompilation` or `LogCompilation` in a controlled run.
4. **Capture JFR:** record compilation, deoptimization, and relevant CPU/thread/GC events if supported by the runtime.
5. **Group by method and reason:** find methods with repeated traps, changing receiver types, or invalidated dependencies.
6. **Inspect code paths:** identify which call sites became polymorphic, which branches are rare, or which classes loaded late.
7. **Correlate latency:** check whether events coincide with latency spikes or throughput drops.
8. **Check recompilation:** determine whether the profile stabilizes after the change or the method continually deopts and recompiles.
9. **Change one factor at a time:** if needed, adjust call-site design, class loading, or workload; re-measure before changing JVM flags.

Do not disable the JIT simply because you see deoptimization. Deoptimization is part of the correctness mechanism. Disabling the JIT can alter overall performance and mask the real issue.

## 13. How to reduce unnecessary deoptimization

You should not always try to eliminate every deoptimization. Some deopts are necessary when workloads change and indicate the JVM is preserving semantics. Optimize only when evidence shows they incur significant cost.

Approaches to consider:

- **Keep call sites stable when reasonable:** avoid designing a single call site with unnecessarily many implementations if that causes polymorphism on hot paths.
- **Avoid skewed warmup profiles:** warming up with a single data type when production uses many types can create unrepresentative assumptions.
- **Load plugins deliberately:** dynamic class loading can invalidate CHA assumptions. If the system uses plugins, measure JIT behavior after actual plugin loading phases.
- **Separate hot and rare paths when appropriate:** code structure can help the compiler optimize common cases while keeping rare branches clear.
- **Do not force inlining or tiers with flags without evidence:** compiler policy involves many factors; forcing one decision can inflate code size or lower optimization quality.
- **Re-measure after every change:** deoptimization count alone is not an independent optimization target; evaluate latency, throughput, CPU, and allocations.

## 14. Common misconceptions

1. **"Deoptimization means the JVM restarts the method from the beginning."** Incorrect. The JVM restores state at an appropriate BCI and continues under program semantics.
2. **"Deoptimization is a Java exception."** Incorrect. It is an internal runtime mechanism, not a normal application exception.
3. **"The JIT can optimize only if assumptions always remain true."** Incorrect. The JIT can use guards/dependencies and deoptimization to handle broken assumptions.
4. **"A single deoptimization is always a performance bug."** Incorrect. Deoptimization is a normal mechanism; measure frequency and impact.
5. **"`made not entrant` means the Java method was deleted."** Incorrect. Only that specific machine-code version is no longer used for new calls.
6. **"An object eliminated by scalar replacement can never reappear."** Incorrect. The JVM can materialize objects when bytecode state reconstruction requires them.
7. **"Inlining completely erases source method frames."** Incorrect. Metadata allows the JVM to reconstruct inlined logical frames.
8. **"Every class loading event deoptimizes the entire application."** Incorrect. Only code depending on affected assumptions needs handling.
9. **"OSR and deoptimization are the same thing."** Incorrect. OSR transitions execution into compiled code mid-method; deoptimization exits optimized code back to a general state.
10. **"Seeing an uncommon trap in logs definitely means there is a bug."** Incorrect. Traps can be expected handling for rare branches or no-longer-valid optimization assumptions.

## 15. Checklist when analyzing a deoptimization event

When recording an event, capture:

- Full JDK, JVM implementation, and version.
- Method name, class loader, and compile ID if available.
- Tier and compilation type (entry or OSR).
- Reason/action of the uncommon trap or deoptimization if provided by logs.
- Receiver types or class hierarchy at the time of occurrence.
- Whether the code became `made not entrant`.
- Whether a new compilation followed afterward.
- Latency, CPU, GC, and workload at the same timestamp.
- Data source: `PrintCompilation`, `LogCompilation`, or JFR.

A report with sufficient context helps distinguish normal warmup deoptimization from continuous profile thrashing on critical code paths.

## Conclusion

Deoptimization enables the JVM to exit machine code optimized under assumptions when runtime conditions change, while continuing the program with valid logical state. The JIT uses metadata attached to compiled code to restore BCI, local variables, operand stack, inlined frames, scalar-replaced objects, and required synchronization state. The JVM then resumes in the interpreter or a more general execution path, updates profiles, and may recompile.

Deoptimization, uncommon traps, invalidation, and recompilation are related yet distinct concepts. When investigating, combine compilation logs, reasons/actions, JFR, and performance metrics along a timeline. Do not try to eliminate all deoptimizations; identify which events genuinely raise latency or reduce throughput, then adjust workloads or code structure based on evidence. This is the right way to understand deoptimization's role in the JVM's optimization and recovery cycle for continuing execution.
