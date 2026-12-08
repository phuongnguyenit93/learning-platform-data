# Reading Call Stacks with Advice and Generated Code

## 1. Why Does an AOP Program's Stack Trace Look Different from Source Code?

In Aspect-Oriented Programming (AOP), a business call can be wrapped by multiple **advices**: logging, timing, authentication, retries, transaction control, or altered exception handling. Depending on the AOP mechanism, the runtime may also generate **proxies**, call forwarders, helper methods, or **woven** bytecode. Consequently, the call stack can contain frames with no direct corresponding line in the business code a developer is reading.

The goal of this lesson is to learn how to **read the actual execution path accurately**, recognize boundaries between target, advice, and tool-generated code, and trace root causes without blaming unfamiliar generated frames in the trace.

After this lesson, you will be able to:

- Read stack traces from the throw site back to the caller while distinguishing root exceptions from wrappers and causes.
- Recognize the potential presence of advice, target, proxy, reflection, bridge, lambda, and woven-code frames.
- Understand why the same exception can produce different stack trace shapes depending on observation point and advice order.
- Use a standalone Java 17+ program to reproduce and classify actual frames.
- Use full traces, proxy/weaving metadata, bytecode locations, and diagnostic signals to verify hypotheses.

**Scope limitation:** this is general AOP knowledge. The Java dynamic proxy in the example is a learning vehicle for call interception and runtime-generated code. AOP systems using compile-time or load-time weaving can exhibit different frames; check the specific mechanism and version before concluding.

## 2. Distinguishing the "Live Call Stack" from an "Exception's Stack Trace"

A **stack frame** represents one method activation: the executing method, return address, and associated execution data. When method A calls B, frame B typically sits above frame A on the active stack. When B returns, frame B is popped off the stack.

Two types of information are often loosely called "the stack":

| Type | When Is It Captured? | What Question Does It Answer? |
| --- | --- | --- |
| **Throwable's stack trace** | Usually recorded when the Throwable object is constructed/filled; can change if `fillInStackTrace` is called or the Throwable is replaced. | Through what call path did the exception arise? |
| **Current call stack** | At the moment `Thread.getStackTrace`, `StackWalker`, or a thread dump is read. | What is this thread executing right now? |

This leads to a very common trap: inside an advice `catch` block, **the target may have already unwound from the current stack**, yet the target still appears in the stack trace **stored inside the original exception**. If the advice captures a fresh stack via `Thread.currentThread().getStackTrace()`, that trace describes the moment of catching, not necessarily where the failure originated.

In Java, a `StackTraceElement` typically contains:

- Class and method names (`getClassName`, `getMethodName`).
- File name and line number if debug info is present (`getFileName`, `getLineNumber`).
- Native method indicator (`isNativeMethod`).
- In modern JDKs, module/class loader info may appear in the frame representation.

**Do not assume every frame has a file name and line number:** runtime-generated code, classes stripped of debug information, native methods, or transformed classes can appear as `Unknown Source` or without line numbers. Runtime-generated proxy class names can also vary across JDKs and runs.

## 3. How to Read a Stack Trace Containing Advice

Consider this illustrative diagram, not a fixed log across all JVMs:

~~~text
java.lang.IllegalArgumentException: invalid
    at example.OperationImpl.run(OperationImpl.java:...)
    at ...reflective invocation...
    at example.TraceHandler.invoke(TraceHandler.java:...)
    at ...$Proxy0.run(Unknown Source)
    at example.Application.main(Application.java:...)
~~~

In stack traces printed by `Throwable.printStackTrace()`, the **topmost frame** typically points to where the `Throwable` recorded its trace; reading downward shows the call steps leading to that point. For an exception thrown by the target in the diagram:

1. **OperationImpl.run**: business code creating/throwing `IllegalArgumentException`; start root-cause analysis here.
2. **Reflection**: intermediary layer forwarding the call via `Method.invoke`; its presence does not mean it caused the business failure.
3. **TraceHandler.invoke**: the call passed through an advice or interceptor wrapping the target.
4. **$Proxy0.run**: forwarding method generated at runtime for the proxy; it connects caller to handler.
5. **Application.main**: outer caller that invoked through the proxy.

**Read bottom-to-top to reconstruct call flow:** caller at bottom → proxy → advice → reflection → target at top. Conversely, to trace an exception from where it was thrown, read top-to-bottom. The same trace read in two directions answers two different questions.

### 3.1. Classifying Frames by Role, Not Just Name

| Role | Identification Clues | What to Verify |
| --- | --- | --- |
| Business target | Class/method you wrote, where error or computation occurred. | Did the error truly originate from target, or was target only re-invoked? |
| Advice | Advice function, handler, interceptor, or code woven by tool into flow. | Did advice run before, around, or after target; did it alter return/exception? |
| Proxy/dispatcher | Dynamically generated class name or forwarding class. | Did caller go through proxy; which methods does proxy cover? |
| Reflection/method handle | `java.lang.reflect`, invoke mechanisms, or adapters. | Is there an exception wrapper? Must you inspect `cause` to see the root error? |
| Generated helper | Helper function, accessor, bridge, lambda, bytecode-tool-generated method. | What generated/transformed code is this, and is there source/line mapping? |
| Caller | Code calling API/proxy/target. | Who triggered the call, via which path, did it bypass interception? |

These clues are only **hints**, not universal naming rules across all tools. Advice woven directly into a target may **have no separate advice frame** as an independent method. A proxy might not follow the `$Proxy` naming pattern. A generated-looking frame name alone is insufficient to confirm its origin; verify via the application mechanism and bytecode if needed.

### 3.2. Join Points and Pointcuts Shape Trace Interpretation

A **join point** is an execution location/event where AOP can intervene; a **pointcut** specifies the selected set of join points. An AOP system may support join points at method **call**, method **execution**, field access, exception handling, or other event kinds; there is no guarantee every system supports the same set.

Specifically, distinguish **call site** from **execution site**. When a target executes under a proxy layer, the trace can contain the proxy as a forwarding step. When bytecode is woven into the target, advice can live inside the transformed code body. Frame differences are consequences of the execution model, not necessarily functional bugs.

## 4. Advice Ordering Determines Observed Frames

Suppose there are two around advices: **TRACE** records traces and **RETRY** retries on transient errors. They can nest in two ways:

~~~text
TRACE outside RETRY:
caller
  TRACE.enter
    RETRY.enter
      target attempt 1 -> error
      target attempt 2 -> success
  TRACE.exit

RETRY outside TRACE:
caller
  RETRY.enter
    TRACE.enter
      target attempt 1 -> error
    TRACE.error
    TRACE.enter
      target attempt 2 -> success
    TRACE.exit
~~~

A `Throwable` raised on the first attempt captures the layers currently on the call path to the target. If an outer advice handles and swallows the exception, the caller may receive only the successful result with **no error stack trace propagated**. If advice catches and **rethrows the same `Throwable` object**, the original trace still describes the earlier site; if advice constructs a **new `Throwable`**, the new exception's top frame reflects where the new stack was created/recorded. Reading the entire **cause chain** becomes essential.

With `before` or `after` advice, do not infer solely from the advice kind name whether a frame will appear before or after a target frame in a stack trace. Only methods **actively on the stack when the trace was recorded** appear in that trace. For example, an `after` block running in `finally` during unwinding may execute without appearing in the exception's previously captured stack trace.

Therefore, to determine actual execution order:
- Emit events right at **advice enter/exit**, **before/after proceed**, target enter, and exception catch boundaries.
- Log a logical call identifier and attempt number if retries exist.
- Cross-check stack traces and event logs. Do not deduce precedence from file order on disk or method names.

## 5. Java 17+ Example: Identifying Target, Advice, Dynamic Proxy, and Caller Frames

This example uses a JDK dynamic proxy to simulate an `around`-style advice. The target throws `IllegalArgumentException`. The handler invokes the target via reflection, catches `InvocationTargetException`, extracts the **original exception**, inspects its stack trace, and rethrows that same exception.

Save the entire code as **AdviceStackTraceDemo.java**:

~~~java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class AdviceStackTraceDemo {
    interface Operation {
        String run();
    }

    static final class OperationImpl implements Operation {
        @Override
        public String run() {
            throw new IllegalArgumentException("invalid");
        }
    }

    static final class TraceHandler implements InvocationHandler {
        private final Operation target;

        TraceHandler(Operation target) {
            this.target = target;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            System.out.println("advice: enter");
            try {
                return method.invoke(target, args);
            } catch (InvocationTargetException wrapper) {
                Throwable original = wrapper.getCause();
                System.out.println("advice: caught "
                        + original.getClass().getSimpleName());
                printRelevantFrames(original);
                throw original;
            } finally {
                System.out.println("advice: exit");
            }
        }
    }

    private static void printRelevantFrames(Throwable failure) {
        for (StackTraceElement frame : failure.getStackTrace()) {
            String owner = frame.getClassName();
            String method = frame.getMethodName();
            if (owner.equals(OperationImpl.class.getName())) {
                System.out.println("frame: TARGET." + method);
            } else if (owner.equals(TraceHandler.class.getName())) {
                System.out.println("frame: ADVICE." + method);
            } else if (owner.contains("$Proxy") && method.equals("run")) {
                System.out.println("frame: GENERATED_PROXY." + method);
            } else if (owner.equals(AdviceStackTraceDemo.class.getName())
                    && method.equals("main")) {
                System.out.println("frame: CALLER." + method);
            }
        }
    }

    public static void main(String[] args) {
        Operation operation = (Operation) Proxy.newProxyInstance(
                Operation.class.getClassLoader(),
                new Class<?>[] { Operation.class },
                new TraceHandler(new OperationImpl()));
        try {
            operation.run();
        } catch (IllegalArgumentException failure) {
            System.out.println("caller: " + failure.getMessage());
        }
    }
}
~~~

Compile and run from the directory containing the file:

~~~bash
javac AdviceStackTraceDemo.java
java AdviceStackTraceDemo
~~~

**Stdout verified on JDK 21** (code uses Java 17-compatible syntax):

~~~text
advice: enter
advice: caught IllegalArgumentException
frame: TARGET.run
frame: ADVICE.invoke
frame: GENERATED_PROXY.run
frame: CALLER.main
advice: exit
caller: invalid
~~~

The program prints **filtered and labeled key frames**, so this output is not verbatim `Throwable.printStackTrace()`. Java reflection may insert additional frames depending on JDK version. The filter intentionally omits line numbers and proxy packages so the illustrative output stays stable.

### 5.1. Explaining Why That Order Appears

- When `main` calls **`operation.run()`**, the invoked object is the proxy implementing `Operation`. The dynamically generated proxy method forwards to `InvocationHandler`.
- **`TraceHandler.invoke`** corresponds to an around-invocation point: prints "enter", invokes `method.invoke` on target, then observes result/failure.
- **`Method.invoke`** throws `InvocationTargetException` wrapping the `Throwable` thrown by target. The handler calls `getCause` to retrieve the original `IllegalArgumentException`.
- **`failure.getStackTrace()`** captures the path when the original exception was created, from `OperationImpl.run` back through handler, proxy, and `main`. Hence the filtered frames appear in order `TARGET → ADVICE → GENERATED_PROXY → CALLER`.
- The handler rethrows **the same object** `original`. The `finally` block prints "advice: exit" as the handler finishes; `main` then catches `IllegalArgumentException` with message "invalid".

**Subtle point:** while `printRelevantFrames(original)` is running, `OperationImpl.run` is no longer executing on the live call stack, yet the `TARGET` frame remains in **the exception's saved trace**. Replacing `original.getStackTrace()` with `Thread.currentThread().getStackTrace()` would show frames describing execution inside the diagnostic helper itself.

### 5.2. What Does the Example Prove and Not Prove?

The example proves that a proxy call can produce a call path mixing business code, reflection layer, an advice-like handler, and a dynamically generated class; the trace saved in `Throwable` still lets you trace back to the error's source.

The example does **not** automatically prove every AOP system uses JDK proxies, `Method.invoke`, or a class named with `$Proxy`. If a mechanism weaves bytecode at compile time or class load time, frame presence and ordering will differ. Use this program only as an explanatory model; to establish a real bug's cause, reproduce with the application's actual AOP mechanism.

## 6. Seeing Through Exception Wrappers and Cause Chains

When reading traces, move from the **observed exception layer** toward the **meaningful root cause**, without ignoring wrappers: wrappers tell you which layer translated the error.

### 6.1. Reflection: InvocationTargetException

When a method is invoked via `Method.invoke` and throws an exception, reflection reports `InvocationTargetException`. In the example, the handler's `catch` receives the wrapper and extracts **`wrapper.getCause()`**. The wrapper's stack trace describes reflection reporting the error; the cause's stack trace describes where the business failure occurred.

Two very different behaviors exist:
- **`throw original`**: propagates the same `Throwable`; the original trace remains intact.
- **`throw new IllegalStateException("context", original)`**: adds context and preserves the original inside the cause chain; the outer trace starts at the advice layer.

A common mistake is creating a new `Throwable` **without setting its cause**, erasing the causal trail. Conversely, always rethrowing the exact exception type is not always valid for API contracts; preserve the required error-handling policy.

### 6.2. Proxies and Undeclared Checked Exceptions

Under certain Java proxy mechanisms, if an `InvocationHandler` throws a **checked exception** not declared on the interface method signature, the caller may receive `UndeclaredThrowableException`. Read the inner **`cause`** to find the original checked exception. This rule belongs to JDK dynamic proxy exception contracts; do not impose it on every weaving system.

### 6.3. Cause Chains, Suppressed Exceptions, and Trace Elision

When printing errors with `Throwable.printStackTrace`, you may see:

~~~text
java.lang.IllegalStateException: higher-level failure
    at ...
Caused by: java.lang.IllegalArgumentException: invalid
    at ...
    ... 3 more
Suppressed: java.io.IOException: close failed
    at ...
~~~

- **Caused by** indicates the causal chain linked via `Throwable.getCause()`.
- **Suppressed** indicates secondary exceptions attached to the `Throwable`, commonly from resource cleanup or secondary failures alongside the primary error.
- **... N more** abbreviates trailing frames identical to the enclosing trace; it does not mean *n* extra method calls or *n* extra errors occurred.

For serious investigation, capture **full classes, messages, cause chains, suppressed chains, and frames**, preserving relationships among them. A single "message" line rarely suffices to decide whether a bug belongs to target or advice.

## 7. Where Generated Code Comes From and Why It Has No Matching Source

### 7.1. Runtime-Generated Proxies

The runtime can generate a class sitting between caller and target. The call stack may show names like **`jdk.proxy1.$Proxy0.run`**; the number `0`, module/package name, and source info are illustrative and may vary. Rely on actual objects and inspection tools rather than guessing from numeric suffixes.

In the Java example, you can check directly:

~~~java
boolean generatedProxy =
        java.lang.reflect.Proxy.isProxyClass(operation.getClass());
~~~

This is an **illustrative snippet to insert in `main` after creating `operation`**, not a standalone program. `isProxyClass` accurately answers whether a `Class` is a **JDK dynamic proxy class**; it does not detect every proxy type or weaving from other tools.

### 7.2. Bytecode Woven into the Target

With weaving, tools can modify compiled bytecode or transform it during class loading. At least three trace shapes are possible:

1. Advice runs via an auxiliary method, creating a **separate frame**.
2. Advice instructions are inlined directly into the target method body, so the stack trace shows only **the target frame** at the failure point.
3. An intermediate dispatch/trampoline class or synthetic method appears due to how the compiler/weaver structures code.

You cannot definitively conclude "advice did not run" just because no aspect name appears in the stack trace. Inspect bytecode, boundary events, and how the engine selects join points.

### 7.3. Lambdas, Bridges, Accessors, and Runtime Helpers

A Java trace can also include lambda methods, bridge methods from generics/covariant returns, compiler accessors, reflection, method handles, or runtime helpers. They can appear even **without AOP**. Names containing special symbols or lacking a source file **are not enough** to attribute everything to aspects.

When unsure who owns a frame, ask: "Where was this class loaded from, who created/transformed it, what method does it call, and what logs/bytecode confirm it?" Analyze the frame's responsibility rather than only its name.

## 8. Verification Technique from Stack Trace to Bytecode

### Step 1 — Preserve the Original Trace

Capture the full `Throwable.printStackTrace`, including causes and suppressed exceptions. Do not strip "internal" frames before locating the failure point. When logging across multiple threads, include thread name, logical call identifier, and timestamp. Avoid logging sensitive data in exception messages or arguments.

### Step 2 — Mark the Boundaries

Highlight: **target throw site**, **advice catching/transforming errors**, **proxy/dispatcher**, and **caller**. Note which frames have exact line numbers and which do not. Trace flow from caller down to target, then trace the exception back out through catch/finally blocks.

### Step 3 — Inspect Actual Class and Application Mechanism

Confirm whether the object used by the caller is a proxy; if not, check whether the target class is woven. Inspect proxy generator, classloader, module, and selected methods. Code invoking the raw target directly can behave differently from code going through a proxy; in specific proxy mechanisms, internal calls on the same target can skip interceptors.

### Step 4 — Compare With and Without Advice

Rerun deterministic inputs with advice enabled/disabled per aspect; capture identical trace formats and event sequences. If disabling a logging advice still reproduces the error, logging may simply be observing a target failure. If the error disappears when reordering aspects, check catch/proceed scopes, exception translation, and side effects.

### Step 5 — Inspect Bytecode When Source Code Does Not Explain Frames

If compiled `.class` files exist, **`javap`** shows bytecode and line-number tables:

~~~bash
javac -g AdviceStackTraceDemo.java
javap -c -l -p 'AdviceStackTraceDemo$TraceHandler'
~~~

In the `javap` command, the nested class name is single-quoted so **`$`** is not expanded by the shell. This reads the compiled `TraceHandler` bytecode on disk; it does not automatically dump **in-memory generated proxy classes**.

For JDK dynamic proxies, some JDK versions allow saving generated classes via **`-Djdk.proxy.ProxyGenerator.saveGeneratedFiles=true`**. This diagnostic option depends on the implementation and writes `.class` files in the working directory; test in a temporary directory and inspect the actual files produced. If bytecode is woven in deployment, obtain the **post-transformation class** or a weaver-supported dump; running `javap` on **pre-weaving** classes may not match executing code.

A frame showing `Unknown Source` is not necessarily a source-map bug; it may simply lack file/line attributes. When `LineNumberTable` is present, compare trace line numbers against the **exact deployed class version**, not source edited after the build.

### Step 6 — Confirm Fixes with the Exact Same Reproducer

After adjusting pointcuts, ordering, or exception handling, rerun **the exact same inputs and conditions**. Compare stacks and business invariants: do target execution counts, advice counts, retries, logs, and side effects still hold? A "shorter" trace does not by itself prove the bug is fixed.

## 9. Distinguishing Commonly Misleading Cases

### 9.1. Exception Rethrown After Advice Has Run

If advice executes `finally` and rethrows the same `Throwable`, the original stack trace can still stop at the target and contain the advice frame from **when the Throwable was constructed**. That does not contradict `finally` having executed afterward; execution state and stack snapshot are from two different points in time.

If advice creates a new exception when rethrowing, the outer trace starts in the advice. Inspect `cause` instead of stopping at the wrapper's top frame and concluding the target never participated.

### 9.2. Error Originating Inside Advice Itself

If advice throws **before `proceed`**, the target may never have run at all. If advice throws **after `proceed` returns**, the target may have succeeded while the caller receives an error from the advice. Track `proceed` counts, target return, and throw site. Even a handler "only for logging" can fail a call if logging itself throws an exception.

### 9.3. Thread Handoffs or Asynchronous Execution

When the target runs on another thread, the worker's exception stack trace describes **the call path inside the worker**, not necessarily containing the caller on the initiating thread. If the caller observes failures through a `Future` or async result, separate exception wrappers and caller-side traces may appear.

Do not stitch two stack traces into one fake synchronous chain. Use **correlation IDs**, task relationship metadata, and schedule/completion timestamps to reconstruct a **logical causal flow**. If using `ThreadLocal` to track advice, verify context propagation and cleanup across tasks; do not assume automatic propagation across all threads.

### 9.4. Multiple Advices and Recursion

Advice calling a helper function that itself matches the pointcut can re-enter or trigger unintended recursion. Traces can show repeating frame cycles. Inspect pointcuts, call depth, reentrancy guards, and `proceed` counts. Do not collapse repeating frames before determining whether it is true recursion, intentional retry, or duplicate display.

### 9.5. No Advice Frame Appears

Possible explanations include: join point not selected; caller bypassed proxy; advice filtered out by runtime conditions; bytecode woven without creating a separate frame; frame stripped by logging pipeline; or stack captured **after advice already exited**. Verify with evidence rather than declaring "aspect did not run" from one trace.

### 9.6. Truncated Stacks, Negative Line Numbers, or Unfamiliar Class Names

Log sinks may cap frame depth; runtime-generated code lacks line numbers; JVM optimizations or mechanisms can affect how stacks are exposed. Compare on identical JDK and configuration when reproducing. Never write regression assertions on names like `$Proxy0` or generated-code line numbers—they are not stable APIs.

## 10. Step-by-Step Workflow for Diagnosing a Real Case from a Trace

Suppose a business API fails while logs only surface a proxy-layer exception. Follow this short workflow:

1. **Confirm the actual error:** get the exception type/message the caller received; retain causes and suppressed exceptions. Distinguish the final failure from an earlier failed attempt that recovered.
2. **Locate the origin:** from the deepest meaningful cause's stack trace, find the business or advice frame nearest the throw site. Read code at the **exact deployed class version**.
3. **Label the call path:** tag caller, generated dispatcher/proxy, advice, reflection, and target. Read bottom → top to see who called whom.
4. **Reconstruct advice order:** use before/after `proceed` and catch/finally events; determine which advice wraps outside and which lies inside. Do not rely solely on frame positions once rethrowing occurs.
5. **Test one change at a time:** disable one aspect, tighten the pointcut, change precedence if supported, or adjust exception rules. Record changes in return values, errors, call counts, and side effects.
6. **Confirm the mechanism:** if it fails only when woven, reproduce with the woven build. If it fails only through a proxy, compare the actual class held by the caller against the target object.
7. **Create regression tests:** assert outcome contracts, exception types/causes, and meaningful invariants; avoid asserting verbatim every frame that varies across JDKs.

**Sample Diagnostic Table:**

| Observation | Hypothesis to Test | Verification Check |
| --- | --- | --- |
| Trace has proxy but no target | Advice threw before `proceed`, or target was never invoked. | Count `proceed` and target-enter events. |
| Outer Throwable originates in advice | Advice wrapped/rethrew an error or threw directly. | Inspect `cause` and where `Throwable` was created. |
| Target appears twice in event logs | Retry or loop inside advice. | Tag attempt IDs and count continuations. |
| Generated frame lacks line number | Generated code lacks source info. | Identify runtime class; check bytecode/source mapping. |
| Worker thread trace lacks caller's `main` | Async boundary crossed. | Link via correlation ID and task relationship. |
| Enabling an aspect changes frame names | Dispatch chain or bytecode changed. | Compare full stacks, precedence, and applied config. |

## 11. Common Mistakes When Reading AOP Stacks and How to Avoid Them

- **Blaming the first frame with an unfamiliar name:** a wrapper/dispatcher may sit along the path without being where the error formed. Always inspect root cause and throw site.
- **Treating top-to-bottom order as call order:** stack traces run from throw site back to caller; to describe call flow, usually read frames in reverse.
- **Assuming `catch` always appears as a new frame:** `catch` can run after target frames have unwound; the exception keeps an older trace snapshot.
- **Ignoring `cause`/`suppressed`:** hides the original target error or cleanup errors occurring as advice exits.
- **Attributing every synthetic/helper frame to AOP:** compilers, reflection, lambdas, and the runtime also generate intermediary code.
- **Treating proxy class names and line numbers as stable contracts:** proxy names, internal frame order, and file/line metadata vary by implementation and build.
- **Using a proxy sample to assert weaving bugs:** different interception mechanisms have different join point sets and bytecode structures.
- **Checking only stack traces without measuring behavior:** without `proceed` counts, retries, exception transforms, and side effects, interaction bugs are hard to prove.
- **Merging multiple threads' call stacks into one:** async relationships require explicit correlation/causality tracking.
- **Editing stack traces to hide frames before analysis:** if filtering for readability, always keep the original copy for reference.

## 12. Self-Check Exercises

**Exercise 1 — Change observation point.** In the example, add a print of `Thread.currentThread().getStackTrace()` inside `catch`. Highlight differences from `original.getStackTrace()`. Explain why the target frame disappears from the live snapshot while remaining in the exception's trace.

**Exercise 2 — Wrap exception.** Replace the rethrow line in the handler with:

~~~java
throw new IllegalStateException("advice failed", original);
~~~

This is **a single replacement line**, not a standalone program. Rerunning requires updating the `catch` in `main` to catch `IllegalStateException` and print `cause`. Prediction: the outer exception starts at the handler, while `cause` still points to `OperationImpl.run`. Verify with the actual trace.

**Exercise 3 — Distinguish business errors from advice errors.** Move the `throw` statement from `OperationImpl.run` into `TraceHandler.invoke` **before `method.invoke`**. Predict how the target frame and event lines will change. Add a target-entry counter and prove the target never ran.

**Exercise 4 — Compare mechanisms.** Using your actual AOP engine, build the same target/advice using weaving instead of proxy interception if supported. Capture the live trace, label each frame by role, and explain added/missing frames. Do not force both mechanisms to produce identical traces.

## 13. Stack Trace Analysis Completion Checklist

- [ ] Identified whether this is a `Throwable` stack trace or a live call stack, and when it was captured.
- [ ] Obtained full trace including exception type, message, causes, and suppressed exceptions.
- [ ] Found the actual throw site; distinguished target, advice, dispatch/generated, and caller frames.
- [ ] Know the join point/pointcut and AOP mechanism in use; did not guess from class names.
- [ ] Cross-checked precedence, `proceed` count, catch/rethrow/wrap, and side effects against the trace.
- [ ] For generated frames, identified when code was generated/transformed and which class version is running.
- [ ] For async processing, preserved correlation IDs or causal trails across threads/tasks.
- [ ] Conclusions backed by an MRE or deterministic test; regression tests protect business contracts.

**Core takeaway:** an AOP stack trace is **a snapshot of the actual execution path at the moment the Throwable recorded its trace**, potentially containing runtime- or compiler-generated code. Unfamiliar frame names are clues to trace interception boundaries; decisive evidence lies in where the exception originated, the cause chain, advice/`proceed` ordering, and the actual AOP application mechanism.