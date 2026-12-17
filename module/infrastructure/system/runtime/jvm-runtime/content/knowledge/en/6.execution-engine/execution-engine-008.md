# Impact of Inlining and Deoptimization on Stack Observation

## 1. Why Does the Java Stack Not Always Match the Machine Stack?

When reading a stack trace, thread dump, or Java Flight Recorder (JFR) recording, we tend to picture each stack line corresponding to one method calling the next. That is an intuitive source-level mental model, yet it does not necessarily reflect the exact way the JVM is executing code at the time of observation.

The JVM can interpret bytecode, compile methods into machine code using the Just-In-Time (JIT) compiler, and optimize that machine code. A crucial optimization is **inlining**: replacing a method call with the called method's body directly inside the caller's machine code. When that happens, a method still exists in the logical execution flow but no longer has a separate physical stack frame.

If an assumption the JIT relied upon ceases to hold, the JVM can perform **deoptimization**: exiting optimized machine code and restoring execution state at the interpreter level or in a less-optimized form. This process can reconstruct the logical frames that were previously merged by inlining.

Therefore, when observing stacks, distinguish:

- **Logical stack:** the chain of method calls according to Java program semantics.
- **Physical stack:** the actual frames and state storage used by the runtime at that instant.
- **Native stack:** the stack at the level of machine code, native libraries, JVM internals, and the operating system.
- **Java stack trace:** the stack representation the JVM exposes to Java tools; it can reconstruct logical frames rather than merely listing physical frames.

An inlined method does not mean the method "did not run." It only means JIT optimized how the call executes, while the JVM must retain sufficient information to preserve observable Java behavior.

## 2. What Is Inlining?

### 2.1. Optimizing Method Calls

Consider the example:

```java
public final class PriceService {
    public int finalPrice(int base, int discount) {
        return applyDiscount(base, discount);
    }

    private int applyDiscount(int base, int discount) {
        return base - normalizeDiscount(discount);
    }

    private int normalizeDiscount(int discount) {
        if (discount < 0) {
            return 0;
        }
        return Math.min(discount, 100);
    }
}
```

At the bytecode level, `finalPrice` calls `applyDiscount`, and `applyDiscount` calls `normalizeDiscount`. If these methods are small enough and called frequently, JIT may inline them.

The generated machine code may be conceptually close to:

```java
public int finalPrice(int base, int discount) {
    int normalized;
    if (discount < 0) {
        normalized = 0;
    } else {
        normalized = Math.min(discount, 100);
    }
    return base - normalized;
}
```

This is a logical illustration, not the exact machine code JIT is required to emit. After inlining, the compiler can further perform branch elimination, constant folding, common subexpression elimination, or other optimizations based on type information and runtime profiles.

Inlining typically helps:

- Eliminate method call overhead and separate frame management.
- Create continuous optimization opportunities across multiple methods.
- Expose constants, object types, and conditional branches across a wider scope to the compiler.
- Reduce overhead in small, very frequently called methods.

However, excessive inlining can increase machine-code size, instruction cache pressure, and compilation cost. JIT must balance the benefits of expanding methods against code size and optimization quality.

### 2.2. How Does JIT Decide to Inline?

Inlining is a dynamic optimization decision depending on the implementation and runtime-observed data. HotSpot may consider:

- Whether the method is hot enough.
- Bytecode size and method complexity.
- Whether the receiver type at the call site is monomorphic, polymorphic, or megamorphic.
- Profiles of object types, branches, and call frequencies.
- Inlining size limits and compiler budgets.
- Assumptions about the class hierarchy and whether a method can be overridden.

There is no rule that every small method is guaranteed to be inlined, or that every large method is never inlined. Outcomes can vary by JDK, compiler version, JVM flags, input data, and application execution history.

A method being inlined at one call site does not mean all call sites of that method are inlined. The same method may be inlined at one caller and invoked normally at another.

### 2.3. Inlining Does Not Change Java Semantics

JIT must preserve program behavior under Java's contract. If an inlined method throws an exception, returns a result, or performs side effects, those behaviors must still be preserved.

What must be distinguished is that **physical execution shape** can differ while the **logical call chain** can still be reconstructed by the JVM for stack walking, exceptions, and diagnostic tools.

## 3. Logical Frames vs. Physical Frames When Methods Are Inlined

### 3.1. Before and After Inlining

Suppose the call chain is:

```text
CheckoutController.handle()
  -> CheckoutService.checkout()
      -> PriceService.finalPrice()
          -> PriceService.normalizeDiscount()
```

If all methods execute in the interpreter or are compiled without inlining, each method can correspond to a separate logical frame on the stack.

After JIT inlines `finalPrice` and `normalizeDiscount` into the caller, machine code may have only a single physical compiled frame containing the work of multiple methods. The JVM retains metadata to track which logical methods are represented inside that frame.

```mermaid
flowchart TB
    subgraph A["Before inlining: separate frames"]
      A1["CheckoutController.handle"]
      A2["CheckoutService.checkout"]
      A3["PriceService.finalPrice"]
      A4["PriceService.normalizeDiscount"]
      A1 --> A2 --> A3 --> A4
    end
    subgraph B["After inlining: one compiled frame with multiple logical scopes"]
      B1["Compiled frame of checkout"]
      B2["Logical scope: finalPrice"]
      B3["Logical scope: normalizeDiscount"]
      B1 --> B2 --> B3
    end
    A -. "JIT inline" .-> B
```

The diagram illustrates only the logical relationship. An actual compiled frame can contain multiple code regions, registers, spill slots, and more complex metadata; not every method chain is always merged into a single frame.

### 3.2. What Information Does the JVM Keep to Reconstruct the Stack?

The compiler must store metadata mapping machine code back to bytecode and corresponding Java state. In HotSpot, scope/debug metadata describes details such as:

- Which Java method is executing.
- The bytecode index (BCI) corresponding to the machine-code location.
- The chain of logical methods inlined into the compiled method.
- Locations of local variables and operand stack values in registers or stack slots.
- Required monitor/synchronization state.
- Information about virtual objects that may not have been allocated as physical heap objects.

When a stack walker needs to display the stack, the JVM can use this metadata to represent inlined methods as logical frames. That is why a Java stack trace in HotSpot can still show an inlined method even without a separate physical frame for it.

Do not regard this metadata as an untouched snapshot of the pre-optimization stack. JIT can eliminate unneeded variables, hold values in registers, merge branches, or eliminate objects. Metadata stores enough state for observation points and deoptimization supported by the implementation.

### 3.3. A Stack Trace Is Not a Map of the Physical Stack

`Throwable.getStackTrace()` returns `StackTraceElement` objects describing the stack at the time the throwable was constructed or refilled. This is a logical representation supplied by the JVM.

Several important points:

- A stack trace can include inlined methods.
- Some frames may be hidden or filtered by APIs/frameworks.
- Reflection, lambdas, proxies, generated code, and native methods can make the stack look different from source code.
- The JVM may not provide every frame in every circumstance; the API should not be treated as a contract on physical frame counts.
- File names and line numbers depend on debug/source metadata compiled into the class file and the runtime's mapping capability.

Example:

```java
public final class StackTraceDemo {
    static void outer(boolean fail) {
        middle(fail);
    }

    static void middle(boolean fail) {
        inner(fail);
    }

    static void inner(boolean fail) {
        if (fail) {
            throw new IllegalStateException("diagnostic");
        }
    }

    public static void main(String[] args) {
        for (int i = 0; i < 100_000; i++) {
            outer(false);
        }
        try {
            outer(true);
        } catch (IllegalStateException e) {
            e.printStackTrace();
        }
    }
}
```

The loop builds a profile so the methods have an opportunity to become hot; afterward, the error branch runs once to print the trace. JIT may optimize some methods in the call chain, though the example does not guarantee a specific inlining or deoptimization decision. When the exception is constructed, the stack trace usually still describes the logical call chain. Whether a method is inlined must not alter the business outcome of the program.

## 4. What Is Deoptimization?

### 4.1. Leaving Optimized Machine Code to Restore Java State

JIT optimizes based on profiles and assumptions. When an assumption no longer holds, continuing to run optimized machine code may be unsafe or suboptimal. The JVM can deoptimize compiled code or an active activation.

Deoptimization typically involves these concepts:

1. Identify a point in compiled code where the runtime can transition state.
2. Read metadata to determine the logical method, BCI, and state of each frame.
3. Reconstruct interpreter frames or an equivalent execution state.
4. Recreate required local variables, operand stacks, monitors, and objects.
5. Resume execution along an appropriate path, returning to the interpreter or eventually another compiled version later.

Deoptimization is a normal runtime technique, not by default an application error or JVM crash. It can temporarily add overhead due to frame reconstruction and potential recompilation afterward.

### 4.2. Why Does Deoptimization Occur?

Common causes in HotSpot:

- **Invalidated speculative assumption:** the compiler optimized based on a previously observed receiver type or class hierarchy, and at runtime a new type appears that invalidates the assumption.
- **Uncommon trap:** a rare branch or infrequent scenario occurs at a point the compiler optimized assuming that branch does not happen often.
- **Class loading or class hierarchy change:** loading a new class can invalidate assumptions about dispatch or method implementations.
- **Failed runtime guard:** a condition relied upon by optimized code is violated, forcing the runtime back to a more general Java state.
- **Tooling or runtime request:** certain debugging, profiling, or runtime operations may require more easily observable frame state. Passing through a safepoint by itself does not mean a method was deoptimized.

Not every exception causes deoptimization. An ordinary Java exception can be handled directly inside compiled code if the compiler generated the appropriate handling path. Deoptimization occurs when the runtime needs to restore state or leave the compiled path according to implementation mechanisms.

### 4.3. Example of a Changed Type Assumption

Suppose a method accepts an interface:

```java
interface Formatter {
    String format(String value);
}

final class PlainFormatter implements Formatter {
    public String format(String value) {
        return value.trim();
    }
}

final class LocalizedFormatter implements Formatter {
    public String format(String value) {
        return "[" + value.trim() + "]";
    }
}

public final class FormatService {
    public String render(Formatter formatter, String value) {
        return formatter.format(value);
    }
}
```

If a call site initially receives almost exclusively `PlainFormatter`, JIT can optimize based on that profile, potentially inlining the observed implementation alongside an appropriate guard.

Later, `LocalizedFormatter` appears at the same call site. When the guard fails, the runtime can take an uncommon trap/deoptimization or a general dispatch path depending on the generated code. The JVM must still invoke the right implementation according to dynamic dispatch semantics.

This is a conceptual example. You cannot deduce from source code alone that HotSpot will definitely inline this method or definitely deoptimize upon encountering the second type; check compiler logs/JFR on the actual runtime and workload.

### 4.4. Deoptimization and Materialization of Virtual Objects

Another optimization often paired with inlining is escape analysis and scalar replacement. If JIT proves an object does not escape a required scope, it may avoid allocating the object normally and represent its fields as individual values in registers/stack slots.

Example:

```java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

static int distanceSquared(int x, int y) {
    Point point = new Point(x, y);
    return point.x * point.x + point.y * point.y;
}
```

If the `Point` object does not escape and the compiler can optimize it, the object may be scalar-replaced rather than existing as an ordinary allocation. If deoptimization is later needed at a point where the logical object must remain observable, the JVM can **materialize** the object: allocate a real object and restore its fields from the saved values.

This helps explain why a debugger or heap inspection might show different states before and after deoptimization. Not every object in source code corresponds to a heap object at every execution instant.

## 5. How Do Inlining and Deoptimization Affect Stack Traces?

### 5.1. Stack Traces When an Exception Is Thrown from an Inlined Method

Suppose `outer()` calls `middle()`, `middle()` calls `inner()`, and JIT inlines both inner methods into `outer()`. When `inner()` throws an exception:

- Physically, the CPU may be executing code inside a compiled frame for `outer`.
- Logically, the exception originates in `inner`.
- The JVM uses compiled code metadata to identify the corresponding logical method and BCI.
- The Java stack trace can display `inner`, `middle`, `outer` following the logical call chain.

This is a classic illustration that a stack trace does not necessarily reflect physical frames. When analyzing, read the stack as a logical call path reconstructed by the runtime, not as the list of native frames sitting on the CPU stack.

### 5.2. Stack Traces After Deoptimization

When deoptimization happens, the JVM can reconstruct interpreter frames for logical methods that had been inlined. Once reconstructed, a stack walker can traverse those frames like normal Java execution frames.

This does not guarantee that stack traces before and after deoptimization are character-for-character identical. Capture timing, throw location, already-returned frames, hidden frames, compiler metadata, and implementation details all affect what is observed.

Example:

- A stack trace created before deoptimization may obtain info from a compiled frame and inline metadata.
- A stack trace created after deoptimization may walk reconstructed interpreter frames.
- Two traces may share a similar logical method chain while differing in line numbers, hidden frames, or display details.

Do not use stack trace line count as a measure of physical frame count or degree of inlining.

### 5.3. Deoptimization Does Not Mean "Restarting the Method from the Beginning"

Deoptimization must restore program state at a corresponding execution point, not arbitrarily rerun the entire method from the start. Rerunning from the beginning could repeat side effects and violate Java semantics.

The JVM uses bytecode indices, local state, the operand stack, and metadata to resume at the appropriate logical position. This is one reason the compiler must emit accurate safepoints, uncommon traps, and debug information.

## 6. Observing the Stack with Java APIs

### 6.1. `Throwable.getStackTrace()`

You can read a stack trace via the API:

```java
static void inspectException() {
    try {
        callService();
    } catch (RuntimeException e) {
        for (StackTraceElement frame : e.getStackTrace()) {
            System.out.printf(
                "%s.%s(%s:%d)%n",
                frame.getClassName(),
                frame.getMethodName(),
                frame.getFileName(),
                frame.getLineNumber()
            );
        }
    }
}
```

`Throwable` captures the stack when constructed or when `fillInStackTrace()` is called. If you hold an exception for a long time before printing it, the trace still represents the capture moment, not necessarily the current stack at print time.

If you want to capture the current location for diagnostics, you can construct a new exception at the measurement site or use `StackWalker`. Avoid creating exceptions continuously on hot paths just to observe the stack, because stack capture has overhead.

### 6.2. Using `StackWalker`

Since Java 9, `StackWalker` provides an API to traverse the current stack in a controlled manner:

```java
import java.lang.StackWalker;

public final class StackInspector {
    private static final StackWalker WALKER =
        StackWalker.getInstance(StackWalker.Option.RETAIN_CLASS_REFERENCE);

    public static void printCurrentStack() {
        WALKER.forEach(frame -> {
            System.out.printf(
                "%s.%s:%d%n",
                frame.getClassName(),
                frame.getMethodName(),
                frame.getLineNumber()
            );
        });
    }
}
```

`StackWalker` is useful when you need to:

- Filter frames by class or package.
- Identify the caller.
- Retain `Class` references via `RETAIN_CLASS_REFERENCE`.
- Choose how reflection/hidden frames are shown via corresponding options.

Common options:

| Option | Effect |
|---|---|
| Default | Hides certain reflection and hidden frames per API rules |
| `SHOW_REFLECT_FRAMES` | Displays reflection frames |
| `SHOW_HIDDEN_FRAMES` | Displays hidden frames |
| `RETAIN_CLASS_REFERENCE` | Allows accessing the frame's `Class` |

StackWalker reports the Java stack provided by the runtime, not the complete native stack. Results remain subject to runtime limits and must not be used to infer physical frame counts.

### 6.3. Exception Stack Traces and the Current Stack Are Different Points in Time

This is a critical distinction:

```java
RuntimeException failure = createFailure();

// Execution may have passed through many other methods since the exception was created.
printCurrentStack();

// The trace inside failure still points to where the exception was created.
failure.printStackTrace();
```

`StackWalker` traverses the current thread's stack at the time of invocation. `Throwable.getStackTrace()` reads the trace already captured inside the throwable. When analyzing asynchronous errors or exceptions passed across multiple layers, verify when the trace was captured.

## 7. Thread Dumps, Debuggers, and JFR

### 7.1. Thread Dumps Represent Logical Java Frames

You can capture a thread dump of a running process:

```bash
jcmd <pid> Thread.print -l
```

A thread dump usually displays each thread's Java stack, thread state, monitors/locks, and some native details depending on the runtime. For compiled code, the JVM can use metadata to display inlined methods in the Java stack.

Do not read thread dump line count as physical frame count. An inlined method may still appear as a logical frame; conversely, some internal or hidden frames may be hidden/omitted.

If a thread passes quickly through a method, a thread dump is just a snapshot. Not seeing a method in a single dump does not prove the method never ran. Take multiple dumps over time if you need to spot lock contention, deadlocks, or stuck threads.

### 7.2. Debuggers and Local Variables

When debugging a method optimized by JIT:

- Local variables may sit in registers or be eliminated if no longer needed.
- A source-level variable might have no independent physical location.
- Inlined methods may be presented by the debugger as logical scopes if the runtime and debug metadata support it.
- Setting breakpoints or inspecting state may cause the runtime to deoptimize some compiled frames to expose more observable state.

If a debugger reports a variable as "not available" or optimized out, that is not necessarily a logic error. The compiler may have eliminated the variable or stopped keeping the value in a form the debugger can fetch at that breakpoint.

For accurate debugging, compile with appropriate debug information and try reproducing with a runtime configuration close to the failing environment. Running in interpreter mode can aid comparison, though it alters timing and performance behavior.

### 7.3. JFR and Compiler Events

JFR can help correlate compiler compilation, inlining, and deoptimization timing with runtime behavior. Depending on JDK version, vendor, and recording settings, events may include:

- `jdk.Compilation`: information about method compilation activity.
- `jdk.CompilerInlining`: compiler inlining decisions or details, if the runtime emits this event.
- `jdk.Deoptimization`: deoptimization details, if provided and enabled.
- `jdk.ExecutionSample`: stack samples of executing threads.
- Thread, allocation, monitor contention, and GC events to put compiler behavior in the context of application load.

Event names, fields, thresholds, and defaults can vary across JDK versions. Check the recording's metadata and event settings rather than assuming every JDK emits the exact same event set.

Start a recording on a running process:

```bash
jcmd <pid> JFR.start name=execution settings=profile filename=execution.jfr
```

Dump a recording:

```bash
jcmd <pid> JFR.dump name=execution filename=execution-dump.jfr
```

Stop a recording:

```bash
jcmd <pid> JFR.stop name=execution
```

Inspect events using Java Mission Control or the JDK's `jfr` CLI tool:

```bash
jfr summary execution-dump.jfr
jfr print --events jdk.Compilation,jdk.ExecutionSample execution-dump.jfr
```

Syntax and events may differ between JDK releases. When investigating specific deoptimizations, inspect `jfr metadata` or the runtime's event list to verify available event names.

## 8. Observing Inlining Decisions in HotSpot

### 8.1. Enabling Diagnostic Compiler Logs

HotSpot provides diagnostic flags to print compilation and inlining decisions:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -XX:+PrintInlining -jar app.jar
```

- `UnlockDiagnosticVMOptions` unlocks diagnostic VM options.
- `PrintCompilation` prints information about compiled methods.
- `PrintInlining` prints inlining decisions and why the compiler accepted or rejected inlining at a call site.

These are HotSpot-specific options, not standard flags across all JVMs. Output can be massive and affects timing; enable them only during controlled diagnostic runs.

An inlining output line may show whether a method was inlined or rejected due to size, profile, or a compiler limit. Read both the caller and call-site context rather than just searching for a method name.

### 8.2. Comparing Interpreter vs. JIT

You can run a small workload in interpreter mode for comparison:

```bash
java -Xint -jar app.jar
```

`-Xint` instructs the JVM to execute bytecode using the interpreter, disabling JIT compilation for that run. This is a diagnostic mode that is significantly slower and alters timing, observable allocation behavior, scheduling, and runtime profiles.

If stack traces differ between `-Xint` and default JIT mode, check:

- Which methods were compiled/inlined.
- Whether deoptimization or uncommon traps occurred.
- Whether reflection/hidden/native frames were filtered.
- Whether stack traces were captured at the same point and time.
- Whether fast-throw optimization or framework mechanisms altered the trace.

Do not use `-Xint` as proof that a bug exists only in JIT without ruling out timing and concurrency differences.

### 8.3. Fast-Throw and Omitted Stack Traces

HotSpot has a fast-throw optimization for certain repeated implicit exceptions under specific conditions. The exception's stack trace may be omitted or not captured as on the first occurrence. This is a distinct mechanism from inlining/deoptimization.

When investigating repeated exceptions whose stack traces lack details, you can test diagnostically with:

```bash
java -XX:-OmitStackTraceInFastThrow -jar app.jar
```

This flag is a HotSpot option and is not a default production solution. Identify the exact exception and runtime before modifying settings.

## 9. Other Factors That Alter Stack Traces

Inlining and deoptimization are only two factors. When comparing stack traces across environments, also check:

| Factor | Observable effect |
|---|---|
| Reflection | Reflection frames may appear or be hidden depending on the API and how the stack is captured |
| Lambdas and generated code | Method/class names may be synthetic or hidden |
| Proxies/frameworks | Adds intermediate or wrapper frames |
| Native methods/JNI | Native frames or Java/native boundaries may appear |
| Exception created elsewhere | Trace reflects capture point, not print point |
| Fast-throw | Some repeated implicit exceptions may lack full stack traces on HotSpot |
| Missing debug metadata | File name/line number may be absent or unknown |
| JIT and deoptimization | Physical layout changes; runtime reconstructs logical frames from metadata |

In particular, do not compare stack traces by counting lines to conclude whether a method was or was not inlined. Inlining is a machine-code optimization; a stack trace is a product of stack walking with metadata and its own display rules.

## 10. Workflow for Investigating When Stack Traces Differ Between Environments

When the same error produces different stack traces in development vs. production, follow this workflow:

1. **Standardize the capture point:** confirm the exception is constructed in the same method and the stack is captured at the same point.
2. **Record runtime details:** collect JDK version, vendor, VM name, OS/architecture, and JVM flags.
3. **Verify artifacts:** ensure identical bytecode, debug metadata, and dependencies.
4. **Inspect logical frames:** use `Throwable.getStackTrace()` or `StackWalker` to examine logical frames.
5. **Inspect JIT:** on HotSpot, enable `PrintCompilation` and `PrintInlining` in a controlled reproduction run.
6. **Inspect deoptimization:** use JFR and compiler diagnostics if the runtime provides corresponding events.
7. **Rule out fast-throw:** check whether the exception is a repeated implicit exception; test `-XX:-OmitStackTraceInFastThrow` in a diagnostic environment if applicable.
8. **Cross-check thread dumps:** if the issue involves threads or locks, take multiple snapshots to see which methods are active and whether threads are blocked.
9. **Compare interpreter mode:** use `-Xint` only as a comparison test, not as sole proof of root cause.
10. **Document limits:** distinguish what is confirmed by logs from what is merely a hypothesis about compiler/runtime behavior.

A good investigation report should record: runtime and flags, capture time, logical stack trace, compiler logs, JFR recording, thread dumps if any, and a conclusion stating the confidence level of the inlining/deoptimization hypothesis.

## 11. Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| A method appearing in a stack trace has a separate physical frame | The method may have been inlined and reconstructed as a logical frame. |
| Not seeing a method in a thread dump means it never ran | A dump is only a snapshot; the frame may have returned, been hidden, or not been represented. |
| Inlining changes program output | JIT must preserve Java semantics even though the physical layout changes. |
| Every exception causes deoptimization | Exceptions can be handled within compiled code; deoptimization occurs only when the runtime needs to transition state. |
| Deoptimization restarts a method from the beginning | The runtime restores state at the corresponding point to resume, avoiding repeated side effects. |
| Deoptimization is a JVM bug | It is a normal runtime mechanism to leave optimized code when necessary. |
| A stack trace is a copy of the native stack | A Java stack trace is a logical stack representation provided by the runtime. |
| Stack trace line count measures degree of inlining | Line count depends on stack walking, hidden frames, metadata, and capture timing. |
| `-Xint` is identical to production without JIT | Interpreter mode changes timing and many runtime characteristics, so use it only for comparison. |

## 12. Key Takeaways

Inlining helps JIT reduce method call overhead and expand optimization scope. A single physical compiled frame can represent multiple logical method frames. The JVM retains metadata mapping machine code back to methods, bytecode indices, and Java state, enabling stack traces, thread dumps, and debuggers to reconstruct part of the logical call path.

Deoptimization occurs when the runtime needs to exit optimized machine code or restore a more general state. The JVM can reconstruct interpreter frames, local state, monitors, and materialize objects that had been optimized off the heap. This is normal execution-engine behavior, not direct evidence of a bug.

When investigating stacks, separate logical frames from physical frames, determine when an exception was captured, and correlate stack traces with JIT compiler logs, JFR, thread dumps, and runtime flags. Do not infer inlining decisions solely from stack trace line counts; use the right JVM's metadata and diagnostic tools to confirm.
