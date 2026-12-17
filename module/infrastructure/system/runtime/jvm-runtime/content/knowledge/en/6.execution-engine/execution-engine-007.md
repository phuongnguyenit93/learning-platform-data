# Distinguishing Logical Stack Traces from Optimized Machine-Code Frames

## 1. Why Does a Java Stack Trace Look Different from the Machine Stack?

When a Java application encounters an error, a stack trace typically shows a familiar method sequence such as `main()`, `handleRequest()`, `createOrder()`, and `validate()`. This sequence describes the **logical call path of the Java program**. However, the JVM may have compiled those methods into machine code and optimized them by inlining, eliminating certain operations, or keeping values in CPU registers. In such cases, physical frames on the native stack do not necessarily correspond one-to-one with the Java methods in the stack trace.

To read diagnostic data accurately, distinguish three perspectives:

- **Logical stack trace (Java-level stack):** the Java methods along the call path that developers need to understand, typically accompanied by class, file, and line number.
- **JVM frame in the specification model:** the abstract frame of a single method invocation, consisting of local variables, an operand stack, and linking information. This is the JVM's semantic model.
- **Machine-code frame (native/machine frame):** the physical execution state of machine code on the CPU, including return addresses, saved registers, stack space, and management data governed by ABI/JVM conventions.

When running in the interpreter, the relationship between Java calls and execution frames is usually more direct. When running optimized JIT-compiled code, one physical frame may represent multiple logical Java frames, or certain methods may be inlined into the caller and no longer have a separate machine frame.

```mermaid
flowchart TD
    A[Java source: main -> service -> helper] --> B[Bytecode and JVM frame model]
    B --> C{Execution mode}
    C -->|Interpreter| D[Execute bytecode with runtime frames]
    C -->|JIT compiled| E[Machine code in code cache]
    E --> F[Inlining and optimizations]
    D --> G[Logical stack trace]
    F --> H[Metadata describing inlined frames and bytecode offsets]
    H --> G
    E --> I[Native stack / machine frame]
```

Therefore, a Java stack trace is not a raw printout of the native stack. The JVM uses runtime metadata to present a meaningful Java call path, even when the code has been optimized.

## 2. Three Types of Frames to Distinguish

### 2.1. Java Logical Frame

A Java stack trace typically consists of `StackTraceElement` entries, each representing a call or execution point in a class/method. Example:

```text
java.lang.IllegalArgumentException: invalid order
    at demo.Validator.validate(Validator.java:18)
    at demo.OrderService.create(OrderService.java:42)
    at demo.ApiHandler.handle(ApiHandler.java:27)
    at demo.Main.main(Main.java:11)
```

This is a useful representation for answering: which method called which method, at which source location the error occurred, and how control flowed across classes. It does not indicate whether each method occupies a separate machine frame or was inlined.

A stack trace may include additional information such as module, class loader, `Native Method`, or `Unknown Source`. If code was compiled without debug line information, the JVM may be unable to provide source line numbers. Reflective or internal frames may also be presented according to runtime rules.

### 2.2. JVM Frame in the Specification

The JVM specification describes each method invocation using a frame. A frame has conceptual components:

- **Local variable array:** holds parameters and local variables; for instance methods, the first slot typically contains `this`.
- **Operand stack:** workspace for intermediate bytecode values.
- **Dynamic linking and supporting data:** supports runtime references, returning to the caller, and exception handling.

A frame belongs to a thread's private JVM stack. When a method is called, a new frame is created conceptually; when the method returns or terminates due to an unhandled exception, the frame is popped from the call stack.

This is the abstract model bytecode relies upon. An optimized JVM is not required to store every component in that exact physical form at all times. A JIT compiler can map local variables to CPU registers, hold values on the machine stack, eliminate variables no longer needed, or inline a method into its caller.

### 2.3. Physical Machine-Code Frame

When JIT compiles a method, the JVM generates a piece of machine code, often called a compiled method or `nmethod` in HotSpot. This code is stored in the **code cache** and executed directly on the CPU.

The native stack contains frames following machine-code and platform conventions. A physical frame can correspond to a single compiled Java method, but not always:

- A Java method can be inlined into the calling method and thus create no independent machine frame.
- A compiled method can contain the code of multiple Java methods after inlining.
- Some values may reside in registers instead of stack memory.
- The interpreter, JNI, or native libraries can create physical frames through different mechanisms.

Hence, the number of frames on the native stack does not necessarily equal the number of lines in a Java stack trace.

## 3. How Does JIT Optimize Calls via Inlining?

**Inlining** is a technique that replaces a method call with the called method's body inserted directly into the caller's code. The goal is to eliminate call overhead and enable the compiler to optimize across method boundaries.

Example:

```java
static int addTax(int price) {
    return price + price / 10;
}

static int total(int price) {
    return addTax(price);
}
```

If JIT inlines `addTax()` into `total()`, the machine code for `total()` can compute the arithmetic directly without a separate function call instruction for `addTax()`. The `addTax()` method still exists in bytecode and remains part of the Java model, yet it does not necessarily have an independent native frame during that execution.

Inlining also unlocks further optimizations:

- **Constant propagation:** propagating known values across calls to simplify expressions.
- **Dead code elimination:** removing operations that do not affect observable results.
- **Escape analysis and scalar replacement:** if an object does not escape an eligible scope, the JVM can eliminate actual object allocation or replace it with individual scalar values.
- **Lock elimination:** in certain cases, removing unnecessary synchronization when the JVM proves a lock cannot be observed by another thread.
- **Loop optimization:** optimizing loops, branches, and data accesses based on profiles.

These optimizations must preserve observable Java behavior. They change physical execution, not the program's logical contract.

### 3.1. How Does JIT Decide to Inline?

JIT typically gathers runtime profiles such as call frequency, actual receiver types, and frequently taken branches. A small method called often with a stable receiver type can be a good inlining candidate.

Decisions depend on many factors: method size, inlining depth, machine code budget, profiles, compilation tier, and implementation. There is no rule that every small method is always inlined or that every `private`/`final` method is guaranteed to be inlined.

HotSpot can compile across multiple tiers. A method may start in the interpreter or a lower compilation tier, then be compiled with higher optimization once hot. Running loops can also transition into compiled code via **On-Stack Replacement (OSR)**. Consequently, the same method may run in several execution forms within a single process.

## 4. How Does the JVM Reconstruct Logical Stack Traces from Optimized Code?

JIT must retain metadata describing how machine-code state maps back to Java state. In HotSpot, compiled code metadata contains information mapping machine-code addresses back to bytecode indices, method scopes, and inlined frames. This information also supports exception handling, deoptimization, debugging, and stack walking.

When a tool requests a stack trace, the JVM can walk active execution frames and use metadata to reconstruct logical Java frames. If `normalize()` was inlined into `calculate()`, the stack trace can still show both `normalize()` and `calculate()` even though the native stack only has a physical frame for the compiled method containing both bodies.

Key points to remember:

- A Java stack trace is a logical representation provided by the runtime.
- The native stack is a physical execution structure that may not hold a separate frame per Java method.
- Compiled code metadata helps the JVM map machine-code positions to Java methods and corresponding bytecode offsets.
- Reconstruction capability and detail level depend on the runtime, frame type, optimization state, and the tool collecting the data.

Therefore, do not conclude a method did not run just because its name is absent from a raw native frame list. Know whether your tool is showing Java frames, native frames, or a mixed-mode stack.

## 5. Deoptimization: Returning to Interpretable Java State

JIT may optimize based on profile assumptions—for example, that a receiver always has a particular type. When an assumption no longer holds, or the runtime needs an interpretable execution state, the JVM can **deoptimize** compiled code.

Deoptimization is the process of transitioning from optimized machine-code state back to an equivalent Java state where the interpreter or another execution tier can continue. The JVM uses compiled code metadata to reconstruct logical frames, local variables, and required state at the corresponding point.

For instance, JIT might optimize a virtual call assuming the receiver is always `CardPayment`. Later, the program receives `WalletPayment`. If the optimization relied on that assumption, the JVM can cancel the optimization at an appropriate point and continue along a more general execution path.

Deoptimization does not mean the application has a bug. It is a valid runtime mechanism to preserve semantics when optimization assumptions stop holding. It can increase CPU cost temporarily, so unusually frequent deoptimization may be a signal worth analyzing during performance tuning.

Not every stack trace capture forces the entire method to deoptimize. The JVM usually has metadata to walk compiled frames and reconstruct inlined frames. Certain situations requiring interpreter-compatible state or specific runtime operations may trigger deoptimization.

## 6. Exception Stack Traces and the Current Stack Differ

Java provides several ways to inspect stacks, and they answer different questions.

| Method of retrieval | Meaning |
|---|---|
| `Throwable.printStackTrace()` | Prints the stack trace stored inside the throwable object |
| `Throwable.getStackTrace()` | Returns the `StackTraceElement` array recorded for the throwable |
| `StackWalker` | Walks the current logical stack of the calling thread |
| Thread dump (`jcmd ... Thread.print`) | Snapshot of thread stacks in the process at the time of capture |
| Native/mixed stack | Shows physical frames and may include both Java and native frames, depending on the tool |

A `Throwable`'s stack trace is typically recorded when the throwable is constructed, not necessarily when it is caught or printed. If an exception is created in method A, passed through B and C, and printed later, the stack trace still centers on where the exception was created. `fillInStackTrace()` can re-record the stack at the time it is called.

Example:

```java
static void validateOrder() {
    throw new IllegalArgumentException("invalid order");
}

static void createOrder() {
    validateOrder();
}

static void handleRequest() {
    createOrder();
}

public static void main(String[] args) {
    try {
        handleRequest();
    } catch (IllegalArgumentException ex) {
        ex.printStackTrace();
    }
}
```

The exception's stack trace shows the call path when the exception was created, even if some calls were JIT-inlined. To inspect the thread's current stack, you can use `StackWalker`:

```java
StackWalker.getInstance().forEach(frame ->
        System.out.println(
                frame.getClassName() + "." + frame.getMethodName()
                + ":" + frame.getLineNumber()
        )
);
```

`StackWalker` has been available since Java 9. It walks the current logical stack via an API, not a raw native stack reader. Hidden frames or access restrictions may depend on options passed when creating `StackWalker` and runtime rules.

## 7. Experimenting to Observe Inlining and Stack Traces

The following example creates a small call chain and repeats it to warm up the methods before throwing an exception:

```java
public class InlineTraceDemo {
    static int normalize(int value) {
        if (value == 0) {
            throw new IllegalArgumentException("zero is invalid");
        }
        return value < 0 ? -value : value;
    }

    static int calculatePrice(int value) {
        return normalize(value) * 110 / 100;
    }

    static int checkout(int value) {
        return calculatePrice(value);
    }

    public static void main(String[] args) {
        long total = 0;
        for (int i = 1; i < 500_000; i++) {
            total += checkout(i);
        }

        try {
            checkout(0);
        } catch (IllegalArgumentException ex) {
            ex.printStackTrace();
        }

        System.out.println("total=" + total);
    }
}
```

Compile:

```bash
javac -d out InlineTraceDemo.java
```

Run normally:

```bash
java -cp out InlineTraceDemo
```

The stack trace can show the logical methods `normalize`, `calculatePrice`, `checkout`, and `main`, depending on how the runtime reconstructs frames at the exception site. This is a logical representation and does not prove that each method had a separate machine frame.

On HotSpot, compilation and inlining decisions can be observed with diagnostic flags:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -XX:+PrintInlining -cp out InlineTraceDemo
```

`PrintCompilation` shows compiled methods; `PrintInlining` displays inlining decisions during compilation. Output can be verbose and varies by HotSpot version, compilation tier, profile, and hardware. If a method is not inlined in one run, that does not prove it is never inlined under another workload.

More detailed compilation logs can be recorded on HotSpot:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+LogCompilation -XX:LogFile=jit.xml -cp out InlineTraceDemo
```

The XML file can be analyzed with JITWatch to inspect compilation tasks, inlining decisions, and related information. JITWatch is an external tool outside the JDK; log format and detail depend on HotSpot.

## 8. Observing Java Stacks, Mixed Stacks, and JIT with Tools

No single tool answers every question. Choose the tool according to the stack view needed.

| Tool | Perspective | When to use |
|---|---|---|
| `jcmd PID Thread.print -l` | Java thread dump and logical stack | Finding running, waiting, blocked, or deadlocked threads |
| `jstack -l PID` | Java thread dump; options and capabilities vary by JDK | Collecting stacks from a running process |
| `jstack -m PID` on supported HotSpot | Mixed-mode stack that can include Java and native frames | Investigating JNI/native boundaries or needing machine frames |
| `-XX:+PrintCompilation` | JIT compilation activity on HotSpot | Identifying compiled methods and compilation tiers |
| `-XX:+PrintInlining` | Inlining decisions on HotSpot | Checking which methods were inlined or why inlining was rejected |
| JFR | Runtime events and execution samples over time | Analyzing CPU, sampled call stacks, compilation, and thread activity |
| Assembly/disassembly | Actual machine code | Investigating low-level optimizations once you have a specific question |

### 8.1. Java Thread Dump

Capture a thread dump using:

```bash
jcmd 24680 Thread.print -l
```

Replace `24680` with the actual PID. A thread dump typically shows thread names, states, and Java stacks. This is the first choice when needing to see where logical threads are waiting or which methods they are calling.

### 8.2. Mixed-Mode Stack

On HotSpot, `jstack -m PID` can display both Java frames and native frames. Mixed-mode data is helpful when an application calls JNI, native libraries, or gets stuck in native code. However, native stacks can be hard to read without symbols, debug information, or appropriate tools; nor do they guarantee a physical frame for every inlined Java method.

Do not compare the frame count of a mixed stack directly against the line count in `Throwable.printStackTrace()`. The two tools may represent two different layers of the same execution.

### 8.3. Java Flight Recorder

JFR collects runtime events and execution samples with timestamps. On HotSpot with JFR support, you can start a recording:

```bash
jcmd 24680 JFR.start name=stack-analysis settings=profile duration=60s filename=stack-analysis.jfr
```

Open the file in Java Mission Control to examine execution samples, stack traces, and related events. Stacks in JFR are typically presented from the Java/runtime perspective provided by the recording; this is not a full dump of every native frame at every instant. Detail level depends on recording settings, JDK version, and event types.

### 8.4. Assembly and Disassembly

When you need to confirm actual machine code, you can use a disassembler or profiler capable of mapping machine addresses back to Java methods. On HotSpot, `-XX:+PrintAssembly` is a diagnostic option requiring `UnlockDiagnosticVMOptions` and usually a matching `hsdis` disassembler library. Tooling, output, and support vary across JDKs, operating systems, and CPU architectures.

Do not start by reading assembly before knowing which method is hot or which inlining decision needs verification. Use stack traces, JFR, and compilation logs to narrow down the scope first.

## 9. How to Interpret Differences Between Two Stack Views

Suppose a Java stack trace displays:

```text
at demo.Validator.normalize(Validator.java:12)
at demo.PriceService.calculate(PriceService.java:28)
at demo.CheckoutService.checkout(CheckoutService.java:41)
at demo.Main.main(Main.java:9)
```

Yet a mixed-mode stack shows only a single compiled frame for `CheckoutService.checkout` before returning to the caller or a runtime stub. `normalize()` and `calculate()` may have been inlined into that compiled method. The JVM can use metadata to reconstruct the corresponding Java frames in the logical stack trace.

When analyzing, ask:

1. Is the tool showing a Java-level stack, JVM frames, or native frames?
2. Could the missing method have been inlined into its caller?
3. Is metadata or debug information available to map machine code to bytecode/source?
4. Was the stack captured when the exception was created, when a stack walker ran, or when a thread dump was taken?
5. Was the method running interpreted, compiled, or deoptimized at the time of observation?

Do not treat differences in frame count as proof of a runtime bug. First identify the representation layer and capture timing.

## 10. Factors Making Stack Traces Differ

| Factor | Observable effect |
|---|---|
| JIT inlining | Multiple Java methods may reside inside a single physical compiled method |
| Deoptimization | The runtime reconstructs Java state and may continue in the interpreter or another compilation tier |
| Interpreter vs. compiled code | Physical frame representation differs even though the logical call path is similar |
| JNI/native calls | The stack contains additional native frames and Java-to-native transition boundaries |
| Missing debug line information | Stack traces may lack source line numbers or show `Unknown Source` |
| Reflection, proxy, generated code | The stack may contain intermediate frames or auto-generated class names |
| Exception created before being caught | The stack trace reflects where the throwable was created, not necessarily where it was printed or caught |
| Stack sampling | Profilers only sample at intervals, so not every call appears |

A stack trace is also not a complete graph of all threads in an application. It usually describes a single call path at a point in time or a path stored in a throwable. To see relationships across multiple threads, you need a thread dump or appropriate recording.

## 11. Diagnostic Workflow When Logical Stack and Machine Code Do Not Match

1. **Clarify the question:** do you need the Java call path, thread state, inlining decision, or specific machine instructions?
2. **Collect the logical stack:** obtain an exception stack trace, `StackWalker`, thread dump, or JFR depending on the situation.
3. **Record runtime details:** note JDK version, vendor, CPU architecture, and JVM flags; optimization differences across versions can change results.
4. **Inspect JIT:** on HotSpot, use `PrintCompilation` and `PrintInlining` to check whether the method was compiled and inlined.
5. **Align timestamps:** throwable stack traces, thread dumps, and JFR may have been captured at different moments.
6. **Capture native/mixed stacks only when needed:** use mixed-mode or an appropriate profiler if suspecting JNI, native libraries, or machine-code issues.
7. **Check metadata:** verify symbols/debug information and proper mappings if reading assembly or machine addresses.
8. **Compare steady workloads:** JIT requires warm-up and profiling time; avoid drawing conclusions from a short run or a single sample.

When evaluating performance, distinguish stack traces used to explain call paths from execution samples used to estimate CPU hotspots. A method appearing frequently in stack traces is not automatically the most CPU-intensive method.

## 12. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Every Java stack trace line corresponds to a native frame | Inlining can merge multiple Java methods into one machine frame |
| Not seeing a method in the native stack means it did not run | The method may have been inlined or optimized into other code |
| A Java stack trace is a direct printout of the CPU stack | The JVM uses metadata to present the logical Java call path |
| JIT inlining changes call semantics | Inlining must preserve observable Java behavior |
| Every stack trace capture deoptimizes all code | The runtime can walk compiled frames using metadata; only certain cases require deoptimization |
| `Throwable.getStackTrace()` is always the current stack | It returns the stack saved in the throwable, typically recorded at throwable creation time |
| Thread dumps and JFR are the same kind of data | A thread dump is a stack snapshot; JFR records events and samples over time |
| One execution sample represents total runtime | Sampling is statistical observation and can miss short or rare segments |

## 13. Knowledge Self-Check

1. Distinguish a Java logical stack trace, a specification JVM frame, and a physical machine-code frame.
2. Why can a single compiled method represent multiple Java methods after inlining?
3. What metadata does JIT need to reconstruct logical frames from optimized machine code?
4. What optimizations does inlining enable beyond reducing function call overhead?
5. What is deoptimization and why does it not necessarily indicate a bug?
6. Distinguish the stack trace stored in `Throwable` from the current stack returned by `StackWalker`.
7. What evidence do `PrintCompilation` and `PrintInlining` provide on HotSpot?
8. When is a mixed-mode stack or assembly/disassembly needed?
9. Why should you not directly compare the frame count of a Java stack trace against a native stack?
10. How do JFR and thread dumps complement each other during performance investigations?

## 14. Key Takeaways

A Java stack trace describes the logical call path; a JVM frame is the abstract model of a bytecode invocation; a machine-code frame reflects how the CPU executes compiled code. JIT can inline multiple methods into a single compiled frame, while metadata allows the runtime to reconstruct meaningful Java frames. When analyzing discrepancies, identify the stack type and capture timing, inspect JIT decisions with the right tools, and drop down to mixed stacks or assembly only when your question genuinely requires the machine-code level.
