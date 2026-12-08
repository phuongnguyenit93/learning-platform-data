# Woven Code, Debug Information, and Traceability in AOP Architecture

## 1. Goal: What Can Be Seen After Weaving?

In **Aspect-Oriented Programming (AOP)**, an application is organized into business-processing code and cross-cutting behaviors (logging, auditing, timing, access policies...). An **aspect** modularizes a cross-cutting behavior; **pointcuts** select **join points**; **advice** is the code applied at those points. **Weaving** is the process of combining behaviors into an effective execution path.

When debugging, we must distinguish at least three views of the same operation:

1. **Developer-authored source code**: business methods and aspect/advice declarations.
2. **Composed code or execution path**: instructions, bridge methods, interceptors, or proxies created/used by the tool to invoke advice.
3. **What the debugger and observability systems see at runtime**: stack frames, source locations, events, exceptions, trace IDs, durations, and actual call paths.

These three views may be related yet **do not always map one-to-one**. A breakpoint in business code may pause after `before` advice has already run; stack traces may contain intermediary frames; a newly generated method may lack a corresponding Java line; or a weaver may modify bytecode right at load time without writing a "woven code" file to disk.

This article answers:

- What exactly is "woven code" in different AOP architectures?
- Why can breakpoints, line numbers, and stack traces be harder to read after weaving?
- Which debug metadata aids mapping from runtime back to source code?
- How do we trace **which point was selected**, **which aspect/advice ran**, **why it ran**, and **what the final outcome was**?
- What tests and evidence must be collected to verify weaving is accurate, neither over-selecting nor missing points?

The scope is **general AOP knowledge, foundational and advanced**. Examples of bytecode, proxies, Java debuggers, and Java 17 illustrate concrete mechanisms; do not infer that every AOP tool applies the same weaving method or provides identical source-mapping capabilities.

## 2. Entities in the Debugging Story

| Component | What to know when debugging | Useful data |
| --- | --- | --- |
| **Join point** | Which event kind is being intercepted? | Call, execution, field access… if supported |
| **Pointcut** | Why did that point belong to the selected set? | Expression, static/dynamic rules |
| **Join-point shadow** | Which code location can produce the join point? | Signature, location, point kind |
| **Advice** | Which behavior was inserted/executed? | Before, after, around, ordering |
| **Weaver** | Where and when did composition happen? | Compiler, loader, runtime interception |
| **Woven representation** | How does effective code/path differ from original code? | Bytecode, adapter, proxy, handler |
| **Debug information** | Can instructions be mapped back to source? | Source file, lines, local variables, mappings |
| **Runtime trace** | Which steps did a specific call traverse? | Trace ID, join-point ID, events, and outcomes |
| **Build provenance** | Which exact code build is running? | Version, hash, weaving configuration |

Distinguish **code provenance** (which build, which config, which classes were transformed) from **trace of an execution** (which call occurred, on what data, which advice ran). A stack trace alone without knowing which build is running is sometimes insufficient to locate a bug.

## 3. "Woven Code" Is Not Necessarily a New Source File

The term **woven code** usually refers to **the execution representation that has aspect behavior composed into it**. Depending on implementation, it may be:

- A source file generated or transformed prior to compilation.
- A class file/bytecode altered compared to original business source.
- A class transformed while the class loader loads it into runtime.
- One or more adapters, proxies, dispatchers, wrappers, or interceptors participating in the call path.
- A structure inside the runtime or JIT used to execute advice.

There is no universal rule that weaving always generates a `WovenOrderService.java` file a developer can open in an IDE. Even when class files are produced, saving pre- and post-weaving bytecode copies to disk is a tool capability or optional build step.

### 3.1. From Source Code to Effective Behavior

Business code example:

```java
class PaymentService {
    void charge(long amount) {
        System.out.println("charge:" + amount);
    }
}
```

This is an illustrative snippet; there is no standalone `main`.

An AOP policy might want to log events before and after method execution of `charge`. The weaver can produce a conceptual execution path:

```text
beforeAdvice()
try:
    PaymentService.charge(amount)
finally:
    afterAdvice()
```

**This is behavioral pseudocode**; it does not mean woven bytecode always contains literally one `try/finally` block like this. After advice may carry semantics for returning normally only, throwing only, or completion; the transformation must match the exact advice kind.

### 3.2. Woven Representation and Advice Logic Are Distinct

Transformed bytecode may contain only a call to a dispatch/advice function placed elsewhere. A proxy can execute logic inside a handler without editing the target's body. Conversely, a direct weaver might inline instructions right at method boundaries.

Thus, to answer "did the error arise in woven code or in advice?", you must understand **instruction location** and **logic origin**, not just read class names in a stack trace.

## 4. Three Weaving Timings and Debugging Consequences

### 4.1. Compile-Time Weaving

```text
Business source + aspect declarations
                 |
              Compiler/
               Weaver
                 |
        Woven class/bytecode
                 |
              Runtime
```

The weaver can parse ASTs or intermediate representations, locate matching points, emit intermediary methods/code blocks, and compile into executable code.

Debugging support may include:

- Reporting which shadows were selected and which advices applied.
- Preserving or transforming source-mapping metadata.
- Emitting info enabling debuggers to step between original code and advice code.
- Saving woven artifacts to compare against pre-weave artifacts.

Caution: post-transformation line numbers may no longer map one-to-one to original source lines. Know how your tool maintains debug info.

### 4.2. Load-Time Weaving

```text
Unwoven bytecode
       |
   Class loading
       |
 Transformer / Weaver
       |
 Bytecode in runtime
       |
     Execute
```

With this approach, transformed bytecode may exist **only during loading and in runtime memory**. Files on disk may remain the unwoven version. Inspecting original class files on disk and seeing no advice calls is **not enough** to conclude advice was not injected at load time.

Factors to verify:

- Which class loader loaded the class?
- Was the transformer registered before or after the class loaded?
- Which classes/modules does weaving configuration cover?
- Is retransform/redefine supported, and what are its limits?
- Does the runtime provide a mechanism to dump post-transformation bytecode?

Do not assume every transformer allows retransforming already-loaded classes; that depends on the tool and environment mechanisms.

### 4.3. Runtime Interception

```text
Caller -> Proxy/Dispatcher -> Advice chain -> Target
```

With this mechanism, the target body **may be completely untouched**. Instead, callers pass through an intermediary; the handler selects advice and forwards the call.

Common debugging situations:

- Breakpoints in proxy/handler fire before reaching the target.
- Stack traces may include adapter/reflection frames.
- Direct calls on the target bypassing the proxy receive no advice.
- Self-invocation on the target may not pass back through the intermediary object.
- A method-signature filter may be right while execution paths never enter the proxy.

These limits belong to **one style of interception**, not a universal definition of all AOP.

## 5. Debug Metadata in Java Class Files

In Java, debug info inside bytecode helps debuggers link running instructions to source code. Notable elements:

| Metadata or mechanism | Purpose | Limits to remember |
| --- | --- | --- |
| `SourceFile` attribute | Usually records source file name associated with the class | Not a complete per-instruction mapping |
| `LineNumberTable` | Links bytecode positions to source line numbers | One line can map to many instructions; may be missing or shifted |
| `LocalVariableTable` | Local variable names and scopes for debugger display | Depends on compile options and whether debug info is kept |
| `LocalVariableTypeTable` | Generic signature info for locals when present | Not guaranteed to exist for every class |
| `MethodParameters` | Parameter names/attributes when stored | Separate from local-variable debug; depends on compile flags |
| `SourceDebugExtension` / SMAP | Can express extended source mapping in supporting tools | Not all weavers/debuggers produce or consume it |
| Stack trace elements | Class name, method, file, and line when available | Not a full map of applied advice chains |
| Debugger protocol / VM | Inspecting frames, breakpoints, local variables | Stepping through generated code and display depend on tool |

**Not every class file contains all metadata above.** Information may be stripped during compilation, transformed, obfuscated, or lack correspondence with source. A debugger may show unknown lines or an approximate/chosen line for an instruction.

### 5.1. Compiling with Debug Information

For example, a Java program can be compiled with:

```bash
javac -g WovenTraceDemo.java
javap -c -l -p WovenTraceDemo
```

`javac -g` requests generating supported debug information. `javap -c -l -p` displays bytecode instructions, line/local tables, and private members of the inspected class. This is an **inspection command**, not proof that the class underwent AOP weaving.

Comparisons can be made against another build compiled with `javac -g:none` to observe the impact of stripping debug info. When doing so, keep all other build conditions identical, and remember **different compiler/JDK versions can produce different bytecode**.

### 5.2. Source Mapping After Transformation

A weaver inserting instructions, generating bridges/helpers, or relocating logic may need to update line metadata. If the tool maintains proper mappings, debuggers can still jump between business source and advice source.

If mappings are not preserved, symptoms may include:

- Breakpoints on reasonable-looking lines not matching expected instructions.
- Stepping jumping across autogenerated frames.
- Stack traces displaying only intermediary class files/lines or `Unknown Source`.
- Displayed code lines failing to identify which advice took effect.

**There is no guarantee of perfect multi-source mapping.** A woven instruction can represent logic originating from both a join point and advice. Some tools use extended mappings; others use only standard line numbers.

## 6. Why Is Line-by-Line Stepping Harder After Weaving?

Suppose source code has only:

```java
payment.charge(1000L);
```

Yet the effective execution path adds:

```text
before advice
pointcut runtime guard
security advice
business charge()
after returning advice
audit advice
```

When choosing **Step Into** on that call line, the debugger may walk through a proxy, handler, bridge method, or advice code before reaching `charge`. When using **Step Over**, the debugger may run all advices before returning to the caller.

Do not immediately interpret debugger "jumps" from one line to another as programming bugs. Know whether you are viewing **business origin**, **advice**, or **generated code**.

### 6.1. Where to Set Breakpoints to Answer Each Question?

| Want to know | Appropriate breakpoint/log |
| --- | --- |
| Which path did the caller invoke? | At the call site or entry adapter |
| Was the pointcut applied? | Weaving report or interceptor entry |
| What data did the dynamic guard receive? | Before/during guard evaluation, if tool allows inspection |
| Which advice ran first? | Entry of before/around advice |
| Was the target actually called? | Start of business method body |
| Where was the result altered? | Before/after each surrounding advice layer |
| Where did the original error come from? | Throw site in body and catch/translator blocks |
| Did cleanup mask an error? | `finally` paths and secondary error handling |
| Was the proxy bypassed? | Compare proxy path against direct target call |

A breakpoint in the business method proves only **that the body executed**. It does not itself explain why a given advice was or was not selected.

### 6.2. Conditional Breakpoints and Side Effects

Debuggers often allow conditional breakpoints. However, condition expressions must be **evaluated inside the paused runtime**. If a condition calls a method with side effects or I/O, application state can change or debugging can slow down, producing behavior different from normal runs.

Where possible, prefer simple conditions on existing data or structured event traces rather than turning the debugger into part of the business workflow.

## 7. Stack Traces After Weaving: How Should They Be Read?

A Java stack trace shows a sequence of stack frames at the time an exception occurred or a trace was captured. It helps pinpoint where an exception was created/propagated, yet is not a complete log of every advice that ran and finished.

Conceptual example:

```text
IllegalArgumentException: invalid amount
    at payment.RealPayment.pay(RealPayment.java:42)
    at ...reflectiveInvocation(...)
    at ...AdviceDispatcher.invoke(...)
    at ...GeneratedProxy.pay(...)
    at checkout.Caller.checkout(Caller.java:18)
```

**This is an illustrative stack trace, not guaranteed output from the JDK or any specific AOP tool.** Exact frame names, generated classes, line numbers, and order vary by interceptor mechanism, JDK, compiler, and throw site.

How to read it:

1. **Where was the error created?** Distinguish target body from advice or adapter.
2. **What do intermediary frames mean?** They may be created by reflection/proxies/weavers to bridge the path.
3. **Is the error wrapped?** `cause` may hold the original error beneath a translated exception.
4. **Are there secondary errors?** `suppressed` may record broken cleanup or error-reporting failures.
5. **Is source info missing?** `Unknown Source` or inaccurate lines call for checking debug metadata.
6. **Is there a trace ID?** A single-instant stack trace cannot link all phases of a distributed request.

### 7.1. A Stack Trace Does Not Prove Every Advice Ran

A `before` advice may have logged and returned, so its frame is no longer on the stack when the target throws. An after-returning advice has not run at all at the moment the target throws.

To know the **actual execution sequence**, you need event traces or instrumentation with start/end markers, not just a stack snapshot.

### 7.2. Reflection and Wrapped Exceptions

When an interceptor calls the target via `Method.invoke`, Java reflection can wrap exceptions thrown by the target in `InvocationTargetException`. Handlers usually need to distinguish the technical wrapper from `getCause()`, which is the error from the target.

Weaving tools not using reflection may lack this wrapper. Therefore, never assume every AOP error appears wrapped in `InvocationTargetException`.

### 7.3. JIT and Bytecode Optimizations

Modern runtimes apply optimizations like JIT/inlining. Debuggers and stack-walking APIs collaborate with the VM to reconstruct meaningful frames, though granularity, performance, and stepping experience can depend on version/runtime. Do not infer from a single measurement that a stack frame represents an unoptimized physical call.

## 8. Tracing "Why Advice Ran" Needs More Than a Stack Trace

A trace supporting pointcut diagnostics should help answer at least:

- **Which join point?** Kind, signature, and a suitable stable identifier.
- **Which location or shadow?** Source location/call-site identifier when available.
- **Which pointcut?** Rule name or an ID corresponding to configuration.
- **Which advice?** Advice ID/kind, effective ordering.
- **When?** Entry/exit timestamps, duration using an appropriate clock.
- **Which context?** Trace ID, request ID, object type, or permitted attributes.
- **Did dynamic conditions match?** Distinguish excluded by guard vs. outside static scope.
- **What was the outcome?** Return, throw, blocked before proceed, fallback, or retry.
- **Which build?** Woven artifact version, configuration, and applied policies.

Not every tool supplies all fields out of the box. Some fields come from a **weaving report**, some must be added by advice to **runtime logs**, and some come from the build system.

### 8.1. Static Join-Point ID and Dynamic Invocation ID

Suppose the same method `Payment.pay(String,long)` is called 1,000 times. Using only the **signature** cannot tell those 1,000 runs apart.

Think in two layers:

```text
Static identity:
  point = Payment.pay(String,long)
  kind = method execution
  source = running build version

Dynamic identity:
  traceId = req-0042
  invocationId = span-009
  outcome = success / failure
```

This is a sample event structure, not a mandatory API. A method-call join point at two different locations may also need **call-site identity**, even when target method signatures match.

### 8.2. IDs Must Be Attached to the Right Lifecycle

- **Request ID** can span multiple operations.
- **Invocation/span ID** distinguishes nested calls.
- **Build ID** identifies code and weaving configuration.
- **Pointcut/advice ID** describes the applied policy.

Never use a global mutable `currentRequestId` variable across threads. It can cause one request's logs to carry another request's label. Per-invocation/task context with proper propagation and cleanup policies is required.

## 9. Designing Structured Trace Records

An illustrative event:

```json
{
  "buildId": "build-2026-10",
  "traceId": "req-0042",
  "invocationId": "call-03",
  "joinPoint": {
    "kind": "method-execution",
    "signature": "Payment.pay(String,long)"
  },
  "advice": {
    "id": "audit-payments",
    "phase": "before"
  },
  "event": "entered"
}
```

Values in this JSON are illustrative only; this is **not a standard schema emitted by every AOP engine**.

A completion event can reuse the same trace/invocation and describe `outcome=returned`, `outcome=thrown`, or `outcome=short-circuited`. With around advice, record **whether proceed was called**, since an "entered advice" event does not mean "target executed."

### 9.1. Avoiding Over-Logging Data

Join-point context can contain passwords, tokens, payment details, and personal data. Never automatically log `args.toString()` or full return values solely for debugging.

Prefer:

- Logging point name/kind, policy, and general outcome.
- Logging designed correlation IDs, not object references or memory addresses as business IDs.
- Masking, stripping, or controlled hashing of sensitive values if genuinely needed.
- Limiting payload size and retention lifecycles.
- Preventing optional logging errors from masking business results, unless a mandatory audit contract requires otherwise.

### 9.2. Time Accuracy

Measuring duration generally requires an appropriate **monotonic clock** (e.g., `System.nanoTime()` in Java), while timestamps for cross-machine correlation require wall-clock time and synchronization/skew estimates.

Do not compute duration solely by subtracting two wall-clock timestamps if the environment can adjust clocks. And do not treat an `after returning` log on a future-returning method as meaning the async task completed.

## 10. Runnable Java 17 Example: Trace from Caller → Interceptor → Business

Plain Java does not provide a unified AOP pointcut/weaver syntax. To observe a **call path composed through an interceptor**, we can use the JDK's `java.lang.reflect.Proxy`.

This example **simulates a runtime interception mechanism**: interface methods are invoked through a proxy, the handler records advice events, invokes the target, and forwards results/exceptions. It does not perform bytecode weaving across all join points, does not intercept field access, and does not replace a general AOP engine.

Create file `WovenTraceDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.concurrent.atomic.AtomicInteger;

public class WovenTraceDemo {

    interface Payment {
        String pay(String orderId, long cents);
    }

    static final class RealPayment implements Payment {
        @Override
        public String pay(String orderId, long cents) {
            System.out.println("business:pay:" + orderId + ":" + cents);
            if (cents < 0) {
                throw new IllegalArgumentException("negative cents");
            }
            return "RECEIPT:" + orderId;
        }
    }

    public static void main(String[] args) {
        Payment target = new RealPayment();
        AtomicInteger sequence = new AtomicInteger();

        Payment traced = (Payment) Proxy.newProxyInstance(
                Payment.class.getClassLoader(),
                new Class<?>[] { Payment.class },
                (Object proxy, Method method, Object[] values) -> {
                    String traceId = "req-" + sequence.incrementAndGet();
                    String point = method.getDeclaringClass()
                            .getSimpleName() + "." + method.getName();

                    System.out.println("trace:enter:" + traceId + ":" + point);
                    System.out.println("advice:before:" + traceId);

                    try {
                        Object result = method.invoke(target, values);
                        System.out.println("advice:afterReturning:" + traceId);
                        return result;
                    } catch (InvocationTargetException wrapped) {
                        Throwable original = wrapped.getCause();
                        System.out.println("advice:afterThrowing:" + traceId
                                + ":" + original.getClass().getSimpleName());
                        throw original;
                    } finally {
                        System.out.println("trace:exit:" + traceId);
                    }
                }
        );

        System.out.println("caller:start");
        System.out.println("caller:result:" + traced.pay("O-1", 1200));

        try {
            traced.pay("O-2", -1);
        } catch (IllegalArgumentException error) {
            System.out.println("caller:error:" + error.getMessage());
        }

        System.out.println("caller:end");
    }
}
```

Compile and run commands (JDK 17+):

```bash
javac -g WovenTraceDemo.java
java WovenTraceDemo
```

Output:

```text
caller:start
trace:enter:req-1:Payment.pay
advice:before:req-1
business:pay:O-1:1200
advice:afterReturning:req-1
trace:exit:req-1
caller:result:RECEIPT:O-1
trace:enter:req-2:Payment.pay
advice:before:req-2
business:pay:O-2:-1
advice:afterThrowing:req-2:IllegalArgumentException
trace:exit:req-2
caller:error:negative cents
caller:end
```

### 10.1. Reading Output Along Two Axes

**Structural (static) axis:**

- The handler receives the `Method` corresponding to interface method `Payment.pay`.
- The name `Payment.pay` describes the method viewed through the proxy interface in the example.
- `RealPayment` is the actual target class, not necessarily identical to the declaring type of the `Method` received by the handler.
- A tool weaving into method bodies may supply different metadata, especially about call sites or execution.

**Progression (dynamic) axis:**

- `req-1` and `req-2` distinguish the two invocations.
- Both pass through `before` advice.
- `req-1` returns normally, logs `afterReturning`, and the caller gets the receipt.
- `req-2` throws `IllegalArgumentException` from the target; reflection wraps it temporarily in `InvocationTargetException`, the handler extracts `getCause()`, and rethrows the original error for the caller to catch.
- `trace:exit` runs from the handler's `finally` block even on the error path.

### 10.2. Why Does the Example Not Print Full Stack Traces?

Stack traces can contain generated proxy class names, reflection frames, and line info varying across JDKs/executions. The example uses **deterministic structured events** so stdout stays stable rather than guessing a concrete stack trace.

To inspect the real stack on your running machine, add `new Exception("diagnostic").printStackTrace()` at a chosen point and read the actual output. Do not hard-code a fake stack trace as "exact stdout" for every environment.

### 10.3. Limitations and Value of the Example

- Calling `target.pay(...)` directly does **not** pass through this proxy handler.
- Methods on `RealPayment` calling other methods on the same object can bypass the proxy.
- This is **illustrative interception**, not weaving across all method calls/executions.
- `AtomicInteger` serves only as a counter for the example; production trace IDs must be durable/request-scoped, never treating `req-1` as a safe distributed identifier.
- Runtime traces show **chains that actually executed**, yet do not prove the entire **static shadows set** another weaver might select.

## 11. Inspecting Bytecode and Debug Metadata with JDK Tools

Continuing from `WovenTraceDemo.java`:

```bash
javap -c -l -p WovenTraceDemo
```

Meaning of options:

- `-c`: displays compiled bytecode instructions.
- `-l`: displays line number and local variable tables if present.
- `-p`: includes private members in the listing.

To inspect the nested target class, some shells may require quoting/escaping `$` in the binary class name:

```text
WovenTraceDemo$RealPayment
```

Commands inspecting nested classes must match your shell's syntax. Do not assume `$` in class names is Java source syntax or pointcut wildcard syntax.

### 11.1. Comparing "Before" and "After" Weaving Properly

In a system that truly has a compiler/bytecode weaver, an investigation workflow can be:

1. Keep the **unwoven** bytecode from the same source/build.
2. Obtain the **woven** bytecode from build output or a supported dump feature.
3. Confirm identical JDK version, dependencies, configuration, and class names.
4. Use bytecode inspection tools to compare methods/branches/handlers.
5. Check whether `LineNumberTable` and debug metadata were preserved/updated.
6. Cross-check weaving reports: which pointcut matched which shadow.
7. Run tests to confirm actual execution paths are correct.

**Do not simply compare two class files from two different builds** and blame every difference on weaving: compiler flags, source edits, optimizations, and dependencies also change bytecode.

### 11.2. In Load-Time Weaving, Class Files on Disk May Remain Unwoven

A diagnostic rule: if weaving happens at load time, running `javap` on the class file on disk **shows only that file**, not necessarily the post-transformation bytecode defined by the class loader in the VM. To inspect the runtime version, use an observation/dump mechanism permitted by the environment.

## 12. Weaving Reports: Static Traceability Before Running

An AOP tool can emit a report of matched join-point shadows. Useful contents usually include:

- Which aspect and pointcut/advice applied.
- Join point kind (call/execution/...).
- Signature and source/code location of the point if available.
- Woven class or artifact.
- Excluded points, if a diagnostic mode exists.
- Error/warning messages when interception failed.

An **illustrative** report entry, not fixed syntax:

```text
WEAVE matched:
  advice=auditPayment
  kind=method-execution
  point=PaymentService.pay(String,long)
  class=PaymentService
  source=PaymentService.java
```

This report answers **which static points were selected**. It does not prove a call occurred or a dynamic guard matched. A method can be woven yet never run in a test case.

### 12.1. Do Not Confuse "Matched" with "Successfully Applied"

A weaver may find a potentially matching point yet fail to transform the class or lack permission to modify a component. Distinguish:

1. Point selected by the expression.
2. Point within weavable scope.
3. Weaving completed successfully.
4. Runtime actually traverses the point.
5. Dynamic condition holds and advice runs.

If step (3) fails, a positive matcher report is insufficient. If step (4) is missing, no runtime event occurs despite valid weaving. If step (5) fails, the guard filtered out the invocation.

### 12.2. Using Reports in CI

For critical pointcuts, teams can maintain a reviewed inventory of expected join points. In CI, diff new reports against expectations:

- Which new points were selected due to added methods/classes?
- Which points vanished after refactors?
- Were any points selected outside allowed regions?
- Did join point kinds or class loaders change?
- Were there warnings about failing to weave a required class?

Avoid using **the current report itself** as "ground truth" without independent requirements. Checks comparing a report solely to itself do not catch scope mistakes.

## 13. Mapping Source and Bytecode When Generated Code Appears

Compiler- or weaver-generated code may contain:

- Bridge methods.
- Synthetic methods.
- Helper methods holding extracted logic blocks.
- Wrappers or dispatchers for advice.
- Anonymous/lambda classes.
- Runtime-generated proxy classes.

These parts do not necessarily exist as identically named methods in source. Debuggers may display autogenerated frames or hide certain details depending on capability.

### 13.1. Source Maps Cannot Always Point to a Single Line

An instruction "invoking advice around a method" can reflect all of:

- The join point location in business source.
- The advice declaration line in aspect source.
- Autogenerated logic of the weaver.

Not every VM/debugger supports full multi-source mapping on the same instruction. If a stack trace attributes an error to a generated class rather than an advice line, you may need to cross-reference weaving reports and generated code/bytecode.

### 13.2. Obfuscation and Build Optimizations

If class/method names are renamed or debug metadata is stripped, production stack traces become hard to read. Keep artifacts/mappings matching the **exact build** for de-obfuscation. Never apply mappings from another version, because the same shortened name can refer to different code.

If the system signs or checksums artifacts, weaving after signing also affects verifying the running version. Build/release architecture must account for weaving timing.

## 14. Exceptions, Cause, and Suppressed in Woven Paths

Advice can throw an exception **before** the original body runs or **after** the original body succeeded. Therefore:

```text
Caller receives exception
          |
          +-- Business body might not have been called yet
          |
          +-- Body might have thrown original exception
          |
          +-- Body might have succeeded yet after advice failed
          |
          +-- Inner advice error might have been translated by outer advice
```

When debugging:

1. Determine where the first error originated.
2. Determine how many times the original body executed.
3. Determine whether any advice converted error types or returned fallbacks.
4. Inspect `Throwable.getCause()` and `getSuppressed()` where applicable.
5. Check whether any retry re-executed business logic or caused side effects.

A `finally` throwing an error itself can **mask the original exception**; Java's `try-with-resources` suppresses closing errors, yet you must not assume every after/finally advice automatically preserves the primary error that way.

### 14.1. Woven Code vs. Altered Observation Contract

If the business body returns yet after advice throws, the caller can receive an exception. That is not necessarily a "weaver bug": the advice itself may have raised it under configured logic. Distinguish **code-transformation bugs** from **advice behavior**.

## 15. Multithreading, Recursion, and Async Complicate Traces

### 15.1. Two Invocations Can Interleave

```text
T1: before(A) --- business(A) ------- after(A)
T2:     before(B) --- business(B) --- after(B)
```

Looking only at timestamp order in one log file, lines for A and B can interleave. That does not prove advice ran out of order **within each invocation**.

Attach trace IDs and invocation/span IDs to events. These IDs must never come from an unsynchronized shared mutable variable.

### 15.2. Recursion Creates Multiple Frames for the Same Join Point

A recursive method can produce multiple nested invocations of the same shadow. If advice measures duration using a shared `startTime` variable, deeper calls can overwrite outer timestamps.

A safe design stores state per invocation/frame accordingly.

### 15.3. Method Return Differs from Task Completion

A method returning `CompletableFuture<Result>` can return the handle rapidly while work continues on another thread.

- Traces around **method execution** may end when returning the Future.
- Traces for **async tasks** must track until proper completion.
- Exceptions occurring later may sit in completion state rather than appearing in a synchronous `catch` around the Future-creating call.
- Context must propagate across task boundaries if tracing spans them.

A trace with wrong boundaries easily reports "success" too early. Name events distinctly as `method-returned` and `task-completed` if both are genuinely needed.

### 15.4. Do Not Treat Thread ID as Trace ID

A thread pool serves many requests sequentially or interleaved. Thread IDs can aid diagnostics, yet **do not uniquely identify a request**. With async execution, one request can run across multiple threads.

## 16. When Does Trace Logging Alter the System Itself?

Instrumentation is not "free." It can:

- Increase CPU and allocations.
- Cause contention from synchronous loggers.
- Perform I/O on hot paths.
- Expose sensitive data.
- Throw exceptions from formatters or sinks.
- Cause loops if logging functions also match the pointcut.
- Alter thread scheduling, making race conditions harder to reproduce.

Therefore, diagnostic tracing should be **minimal yet sufficient**, bounded, and governed by an explicit error policy.

### 16.1. Is Sampling Acceptable?

For diagnostic telemetry, sampling can cut overhead provided it does not drop events required for measurement goals. However, for mandatory auditing, sampling may be unacceptable. Never apply sampling to compliance data merely because tracing is heavy.

### 16.2. Avoiding Self-Triggering Aspects

If advice logs via a method also matched by the pointcut, it can create a chain:

```text
advice -> logger.log() -> same pointcut -> advice -> ...
```

Design explicit filter boundaries or proper anti-reentrancy mechanisms. A global flag ignoring invocation identity can cause other requests to lose advice.

## 17. When Should You Dump Woven Code?

Dumping bytecode or transformed representations can help to:

- Confirm advice/guards were actually inserted.
- Compare instruction placement before and after.
- Explain unusual generated frames or line numbers.
- Verify a method went unwoven due to being out of scope.
- Diagnose verifier/loader errors or transformation limits.

Yet dumping requires caution:

- May contain proprietary code, sensitive constants, module names, and file paths.
- Can be huge, impacting I/O and memory.
- May not reproduce identically in another runtime.
- Must be tagged with exact build ID/config and capture timestamp.
- Never publish or share production dumps without authorization and security review.

In many cases, **weaving report + structured trace + error stack trace + exact-version build artifacts** are enough to pinpoint the issue without dumping the entire VM.

## 18. Workflow for Investigating a "Missing" Advice

Scenario: `Payment.pay` ran, yet no audit log appeared.

Systematic procedure:

1. **Confirm source and build**: which exact class version is running? Is weaving config right?
2. **Confirm pointcut**: is the join point kind call or execution? Do signature, modifiers, package, and annotations match?
3. **Check weaving scope**: which modules/classes apply? With load-time weaving, was the transformer active before class load?
4. **Check weaving report**: was the corresponding shadow selected and woven successfully?
5. **Check runtime conditions**: is a guard on args, target, or control flow evaluating false?
6. **Check call path**: did calls pass through proxy/interceptor? Was there self-invocation or direct target calls?
7. **Check outer advice**: did another advice skip `proceed`, reject, or alter execution flow?
8. **Check logger**: did logging fail or did a log filter drop the event?
9. **Create minimal repro**: call once matching and once failing the condition, tagged with invocation IDs to observe.
10. **Cross-check report + trace**: separate static matching from runtime advice and rule out causes one by one.

Do not change a wildcard to "select all methods" to treat an unverified symptom. That can spread advice into dangerous areas without fixing the weaving path bug.

## 19. Workflow for Investigating a "Strange" Stack Trace

Scenario: the application throws an exception in an unfamiliar frame name, and the debugger jumps into generated methods.

Actions to take:

1. Save the **complete stack trace**, including `cause` and `suppressed`.
2. Record build version, JDK version, weaving type, and configuration.
3. Identify which frames belong to target, advice, proxy/reflection, or generated code.
4. Inspect `SourceFile`/`LineNumberTable` of the exact running class or matching artifact.
5. Where appropriate, inspect weaving reports and woven bytecode.
6. Reproduce with breakpoints/logs at entry/exit of both advice and target.
7. Compare output **with** and **without** advice in a controlled test environment, if the tool allows without changing business semantics.
8. Check for errors from post-success advice, outer advice translating errors, or cleanup masking original errors.
9. Write conclusions backed by **evidence-supported execution paths**, not solely from the method name near the top of the stack.

Do not "strip proxy frames" during analysis, because sometimes the adapter/handler itself is where the bug occurred. You may summarize presentation for readers while preserving the raw trace for diagnosis.

## 20. Testing Weaving and Traceability

A reliable test suite must prove both **right scope** and **right observability**:

| Test case | What to verify |
| --- | --- |
| Method that must receive advice | Weaving/matching accurate and advice runs right count |
| Method outside policy | Advice does not run, even after refactoring |
| Overload/override | No wrong signature or type selection |
| Call vs. execution | Observes expected boundary |
| Dynamic guard true/false | Advice runs/skips accordingly |
| Calls via proxy vs. direct | Interception scope clearly understood |
| Self-invocation | Behavior matches tool limits |
| Advice returning result | Caller receives expected result per contract |
| Target throwing exception | Cause and after-throwing branch accurate |
| Advice throwing exception | No misattributed origin or unintended masking of original error |
| Two matching advices | Effective ordering accurate |
| Recursion/multithreading | Trace ID, invocation ID, and state remain independent |
| Method returning Future | Return not confused with task completion |
| With/without debug info | File/line reliability in stack traces understood |
| Build changes | Reports, mappings, and traces stay aligned with version |

### 20.1. Testing Traces with Deterministic Events

In tests, use an in-memory event recorder instead of an async logger if comparing exact ordering. Example expectation:

```text
before#req-1
business#req-1
afterReturning#req-1
exit#req-1
```

With an exception:

```text
before#req-2
business#req-2
afterThrowing#req-2
exit#req-2
```

Then assert **per-invocation event sequences**, avoiding assuming events from two threads must sit adjacently in a shared log.

### 20.2. Testing Debug Metadata

If a project requires accurate debugger/source mapping, build artifacts with required debug info, inspect real classes, and verify line mappings at critical locations. Do not rely solely on source in the IDE, since running code may be a transformed version.

## 21. Common Misconceptions

**"Weaving always creates a modified Java file."** No. It can produce bytecode, adapters, or transform classes only during loading.

**"Code in the repository always matches running bytecode verbatim."** Not guaranteed with weaving, code generation, proxies, compiler optimizations, or differing build versions.

**"A breakpoint in the target not hitting means the pointcut missed."** The target may not have been called because advice blocked early, a different path ran, or breakpoint line mapping shifted.

**"A stack trace is the complete history of advice."** No. It is an instantaneous stack snapshot, not recording already-completed advice.

**"One stack trace line always maps to one Java line."** Not guaranteed with generated code, transformations, or stripped metadata.

**"Having `LineNumberTable` makes debugging woven code perfect."** No. Line tables do not necessarily represent multi-dimensional origins of advice and join points.

**"Having a weaving report means advice definitely ran."** Insufficient. Real invocations and matching runtime conditions are required.

**"No log means advice did not run."** Loggers may fail, filters may drop logs, sampling may skip them, or advice may write events to the wrong place.

**"Proxies intercept every call to the target."** No. Direct calls and internal calls can bypass proxies.

**"Trace ID is just the thread ID."** No. One request can hop threads, while one thread serves many requests.

**"An exception received by the caller definitely came from business logic."** No. Before/after/around advice can create or transform exceptions.

**"A woven dump from one build proves production runs identical bytecode."** No if configuration, class loaders, JDK, or artifacts differ.

## 22. Self-Practice Questions

**1.** A class underwent load-time weaving, yet the `.class` file on disk contains no advice calls. Is weaving broken?

Not necessarily. The disk file may be pre-transformation bytecode. Check transformers, class loaders, logs/reports, and actually loaded bytecode if the environment permits.

**2.** A weaving report says five shadows matched. Can we conclude advice runs exactly five times?

No. Each shadow can execute multiple times, zero times, or fail dynamic guards.

**3.** A stack trace shows a proxy frame before the target. Was the original source edited directly?

No. Proxy frames can indicate calls through an adapter while the target body stayed untouched.

**4.** The debugger pauses on a source line, yet the running instruction belongs to injected advice logic. How do you verify?

Cross-check weaving kind, source-line mappings, bytecode of the exact artifact, weaving reports, and advice entry points; do not rely solely on a single line number.

**5.** A method returns `CompletableFuture`, and advice logs "success" as soon as the method returns the Future. Did the task succeed?

No. Method return and task completion are two separate boundaries.

**6.** Two requests invoke the same join point concurrently. Is logging only the signature enough to distinguish them?

No. Invocation/span IDs or correlation IDs are needed, and context must travel per invocation/task.

**7.** After advice throws an exception after business logic has already persisted data. The caller receives an error. Can we conclude data was not written?

No. Post-processing errors can arise after side effects. Verify state and retry/idempotency policies.

**8.** Two call sites in different places invoke the same method. To know which call site was intercepted, what minimal metadata is needed?

Besides signature, you need **join point kind** and **call-site/shadow location** (source location or another tool-provided ID); at runtime add invocation IDs to distinguish individual calls.

## 23. Design and Operations Checklist

- [ ] Know whether the tool uses compile-time, load-time, or runtime interception.
- [ ] Know which join point kinds are genuinely supported.
- [ ] Have a source of truth for static matches (report or tests).
- [ ] Have tests for real execution paths and dynamic guards.
- [ ] Know how to retrieve woven bytecode or representations when needed.
- [ ] Keep artifacts, build IDs, weaving config, and mappings version-aligned.
- [ ] Have a policy keeping sufficient debug metadata for target environments.
- [ ] Debugger can distinguish business code, advice, and generated frames.
- [ ] Have trace IDs/invocation IDs for before/after/exception events.
- [ ] Do not treat stack traces as complete advice logs.
- [ ] Have procedures reading `cause`/`suppressed` to trace error origins.
- [ ] Do not confuse success of a Future-returning method with task completion.
- [ ] Do not rely solely on thread ID to correlate events.
- [ ] Do not let instrumentation log sensitive data.
- [ ] Considered overhead and logging reentrancy risks.
- [ ] Have positive/negative tests when modifying pointcuts or refactoring.
- [ ] Have verification plans when production differs from local environments.

## 24. Conclusion

**Woven code is the effective execution representation after AOP behavior has been composed**, not necessarily a new source file. Debug info such as source lines, local variables, source mappings, and stack frames connect runtime back to developer-authored code, yet weaving can add frames, insert instructions, or create intermediary components that make mapping non-trivial.

For reliable traceability, combine **structural evidence** (pointcuts, shadows, weaving reports, artifact/build IDs), **runtime evidence** (invocations, guards, advice order, returns/exceptions), and **debug evidence** (bytecode/source mappings/stack traces). Only when all three layers align can we answer accurately *which point was woven, why advice ran, how the original body executed, and what outcome the caller observed*.
