# Diagnosing Recursion, Multiple Advice Executions, or Wrong Ordering in Aspect-Oriented Programming (AOP)

## 1. The Problem to Understand

In AOP, an `aspect` encapsulates cross-cutting behavior (logging, authorization, timing, auditing, etc.), a `pointcut` selects target `join points`, and `advice` is the logic executed before, after, or around those join points. Advice application can occur via bytecode weaving, compile-time weaving, load-time weaving, or another interception layer. Consequently, how many times a business method is called **does not necessarily equal** how many times an advice runs.

Three symptom groups are frequently confused:

- **Recursion or reentrancy:** advice or a method invoked by advice enters an execution path that matches the pointcut again, creating an unintended loop or nested calls.
- **Advice running multiple times:** an operation appears to happen once from the outside, yet matches multiple join points, matches multiple advices, calls `proceed` multiple times, or involves retries.
- **Wrong advice ordering:** before/after order across aspects differs from expectations due to precedence, `around` nesting, `before`/`after` semantics, exceptions, or reliance on unguaranteed ordering.

The diagnostic goal is finding **which join points matched, which advices ran, why they ran, and their nesting relationships**. Do not jump to conclusions solely from seeing two similar log lines.

## 2. Execution Model for Reading Traces Accurately

Components to distinguish:

| Component | Diagnostic Question |
| --- | --- |
| Join point | Which execution event is observed: method `call`, method `execution`, object construction, field access...? |
| Pointcut | Which expression selects that event, across which class/package/method scope? |
| Advice | `before`, `after`, `after returning`, `after throwing`, or `around`? How many declarations apply? |
| Weaving/interception | Is code affected at call sites or execution sites? Which classes are actually instrumented/woven? |
| Control flow | Are there nested calls, callbacks, loops, or thread handoffs? |
| Precedence | When multiple advices apply, what rule determines outer vs. inner order? |

Example of nested `around` wrappers with outer `Trace` and inner `Guard`:

```text
Trace.before
  Guard.before
    Target.execute
  Guard.after
Trace.after
```

`after` lines appearing **in reverse order** of `before` is normal stack/unwinding behavior, not a sign of misordered advice. If `Target.execute` throws an exception, only `finally` blocks or matching advice types are guaranteed to run; `after returning` does not run on the exception path.

Specifically in AOP supporting both `call` and `execution` join points: a single logical call can trigger advice matching the call site at the caller **and** advice matching method body execution at the callee. These are two distinct join points despite sharing a method name. Check whether code on both sides is woven.

## 3. Diagnosing Recursion or Reentrant Advice

### 3.1. Advice Calls a Helper That Also Matches the Pointcut

Classic pattern: a pointcut matches every method in `demo.service`; the advice calls `AuditService.record`, which sits inside that very scope.

```java
// AspectJ syntax example for analysis; requires weaving toolchain,
// not a standalone Java file compiled with javac.
public aspect BroadAuditAspect {
    before(): execution(* demo.service..*.*(..)) {
        demo.service.AuditService.record("entered");
    }
}
```

If `AuditService.record` also matches `execution(* demo.service..*.*(..))`, the flow can become:

```text
PaymentService.pay
  -> BroadAuditAspect.before
       -> AuditService.record
            -> BroadAuditAspect.before
                 -> AuditService.record
                      -> ... (StackOverflowError)
```

Symptoms: stack traces alternating between advice and helper frames; the same signature repeating with monotonically increasing depth; log volume spiking abruptly.

**Root fix:** narrow the pointcut to actual business targets, move logger/audit sinks outside the matched region, or explicitly exclude infrastructure code. For instance:

```java
public aspect NarrowAuditAspect {
    before(): execution(* demo.service.PaymentService.pay(..)) {
        System.out.println("payment entered");
    }
}
```

A reasonable exclusion condition when a broad pointcut is still needed:

```java
pointcut tracked():
    execution(* demo.service..*.*(..))
    && !within(demo.service.AuditService);
```

`within(T)` checks the **lexical declaration location** of the join point; it is useful for excluding executions defined inside class `T`. However, `!within(MyAspect)` **is insufficient** to stop advice from calling a method in another business class that re-triggers the pointcut: that business method's execution is still lexically defined outside the aspect.

### 3.2. Business Logic Recursion Simply Observed by Advice

Sometimes `A.f()` calls `A.f()` or two functions cycle `A.f() → B.g() → A.f()`. Advice before each `execution` runs once per **recursion level**. Do not "fix" it by disabling advice when the true bug is a missing base case or circular business call.

How to identify: stack traces primarily repeat business functions; disabling the observational advice leaves the cycle intact. Count **join point entries** and **advice executions** separately to avoid misattributing blame.

### 3.3. Preventing Nested Logging with Control-Flow Pointcuts

When the goal is measuring only an outermost task, exclude events occurring **below** an already-matched execution:

```java
public aspect OutermostTraceAspect {
    pointcut task():
        execution(* demo.service.PaymentService.pay(..));

    before(): task() && !cflowbelow(task()) {
        System.out.println("outermost payment");
    }
}
```

`cflowbelow(task())` matches join points in the dynamic execution flow strictly beneath an active `task()`. Negating it records only the outermost entry in that control flow. In return, intentional nested calls are omitted from logs. This is an **observation filter**, not a cure for business recursion or advice-calling-helper loops. `cflow` and `cflowbelow` depend on runtime features of your AOP tool; verify tool support before adopting.

### 3.4. Reentrancy Guard Using Per-Thread State

In custom interception, you can prevent logging itself from re-triggering logging using a per-thread guard, with mandatory `try/finally` to clear the flag. The following **standalone Java 17** example simulates an advice wrapper (not a weaving example):

```java
public final class ReentryGuardDemo {
    private static final ThreadLocal<Boolean> ACTIVE =
            ThreadLocal.withInitial(() -> false);

    static void advised(Runnable action) {
        if (ACTIVE.get()) {
            action.run(); // Still lets business behavior continue.
            return;
        }

        ACTIVE.set(true);
        try {
            System.out.println("enter");
            action.run();
        } finally {
            System.out.println("exit");
            ACTIVE.remove();
        }
    }

    static void audit() {
        advised(() -> System.out.println("audit"));
    }

    public static void main(String[] args) {
        advised(() -> {
            System.out.println("work");
            audit();
        });
    }
}
```

Run:

```bash
javac ReentryGuardDemo.java
java ReentryGuardDemo
```

```text
enter
work
audit
exit
```

This guard prevents **repeated logging wrapper entry on the same thread**; it does not stop `action.run()` from recursing infinitely on its own—fixing that requires fixing the call graph and termination conditions. Always call `remove()` in `finally` so reused threads do not retain stale flags. Do not treat `ThreadLocal` as a propagation mechanism across async tasks: work on another thread has separate state and requires an explicit context-propagation policy.

## 4. Why Does Advice Run Multiple Times?

| Cause | Typical Observation | Check and Remediation |
| --- | --- | --- |
| One request hits multiple join points | One request ID, multiple signatures or delegation layers | Record signature and depth; intercept only the intended layer |
| Both `call` and `execution` matched | Same behavior with different event kinds | Check join point kind and weave sites; pick the proper event |
| Multiple aspects/advices match one join point | Same signature, different advice/aspect IDs | List all advices and pointcuts; separate duties or set precedence |
| `around` advice calls `proceed()` multiple times | Target runs twice from a single advice invocation | Count `proceed()`, inspect retries and conditional branches |
| Retries, callbacks, listeners, loops, or nested calls | Join point is genuinely invoked repeatedly | Track each attempt; separate request ID from invocation ID |
| Weaving/interception registered or applied twice | Trace shows duplicate identical wrapper layers | Inspect build config, agents, classloaders, and instrumentation sites |
| Function compiled into multiple call paths (e.g., bridge/delegation) | Different descriptor signatures, similar names | Inspect bytecode/signatures; test by real join point rather than display name |

**Key `around` insight:** many AOP APIs let advice decide whether to proceed to the target; calling `proceed` twice can intentionally re-execute business logic along with double side effects. In retry policies, check idempotency and retry only on permitted failures. Without intentional retries, `proceed` is normally called once on the success branch.

Do not conclude from two identical log lines that the same advice ran twice. One advice might log on both entry and exit; two aspect instances might print identical text; the logging system might have two appenders. Tag logs with `phase`, `aspect`, `advice`, `event-kind`, `invocation-id`, and sequence numbers to distinguish them.

## 5. Why Is Advice Ordering Different from Expectations?

### 5.1. Precedence and Nesting

When multiple aspects apply at one join point, never deduce order from class names, instantiation order, or file order in the project. In AspectJ-style AOP, declare precedence explicitly (placed inside an `aspect`):

```java
declare precedence: SecurityAspect, TraceAspect, MetricsAspect;
```

Under this declaration, higher-precedence aspects act as outer wrappers: their `before` runs earlier, and the completion of their `after`/`around` runs later during unwinding. Do not confuse "Trace before Metrics" on entry with "Trace before Metrics" on exit.

If another AOP tool does not support `declare precedence`, use its documented ordering/priority mechanism and write tests verifying execution order. Without deterministic rules, order across independent aspects may be unspecified; do not rely on an order observed accidentally in one run.

### 5.2. Java 17 Example of `around` Ordering

The following standalone program models a nested advice chain; it illustrates ordering principles without needing an AOP library:

```java
public final class AdviceOrderDemo {
    interface Action {
        void run();
    }

    static Action around(String name, Action next) {
        return () -> {
            System.out.println(name + " before");
            try {
                next.run();
            } finally {
                System.out.println(name + " after");
            }
        };
    }

    public static void main(String[] args) {
        Action target = () -> System.out.println("business");
        Action chain = around("Trace", around("Guard", target));
        chain.run();
    }
}
```

Run:

```bash
javac AdviceOrderDemo.java
java AdviceOrderDemo
```

```text
Trace before
Guard before
business
Guard after
Trace after
```

Explanation: `Trace` wraps outside `Guard`, so "before" runs outside-in while `finally` runs as the stack unwinds inside-out. If you see "after" reversed relative to "before", first check against this nesting model.

### 5.3. After Advice, Exceptions, and the Impact of `around`

- `before`: runs before the join point; if it throws an exception, the target may not execute.
- `after returning`: runs only when the join point completes normally; do not use it to guarantee cleanup after errors.
- `after throwing`: runs when the join point exits with an exception of the caught type.
- `after` (finally-style): applies whether the join point exits normally or abruptly.
- `around`: can wrap, catch/translate exceptions, skip `proceed`, or invoke `proceed` multiple times; thus it controls both target execution counts and which inner advices are reached.

On an exception path, an "end" log placed after `proceed()` outside `finally` will disappear. That is a different execution branch, not proof of "wrong order." Analyze order on both success and failure paths.

### 5.4. Multiple Advices Inside the Same Aspect

Relative order may obey language/weaver-specific rules, including advice kind and declaration order. When business logic requires strict ordering, avoid relying on fragile details: consolidate dependent steps into one `around` with explicit `try/finally`, or split into separate aspects with declared precedence verified by tests.

## 6. Repeatable Diagnostic Workflow

1. **Stabilize a reproducer.** Record inputs, expected call counts, success/failure paths, thread count, and weaving config. Disable incidental retries in the baseline test if controllable.
2. **Separate counting levels.** Log `requestId` for outer operations, `invocationId` per join point entry, `adviceId` per advice, `thread`, and `depth` for nesting. One request can legitimately contain multiple invocations.
3. **Collect low-intrusion traces.** Log static signatures (class, method, event kind), advice name, phase, and timestamp/sequence. Avoid calling arbitrary `toString()` on parameters: it may cause side effects or re-match pointcuts.
4. **Build the call graph.** If depth grows endlessly for the same ID, trace the `advice → helper → join point → advice` cycle or business recursion cycle. If invocation count grows without depth growing, check loops, retries, callbacks, repeated `proceed`, or multiple requests.
5. **Enumerate actual match sites.** Match each advice against its pointcut: `execution` vs. `call`, package/type patterns, `within`/`withincode`, argument conditions, control flow, and weave config. Do not read only method names printed in logs.
6. **Verify deterministic ordering.** Sketch `around` wrappers; confirm precedence and `before`/`after` order. Exercise at least one success path and one exception path.
7. **Apply minimal fixes.** Narrow pointcuts, exclude helpers, or adjust precedence; compare invocation counts and side effects before/after. If fixing recursion, verify business logic completes properly.
8. **Re-enable real-world conditions.** Test concurrency, async callbacks, intentional retries, and the real weaving build. Note any thread/classloader differences.

Useful trace format:

```text
seq=01 req=R7 inv=I1 depth=0 thread=T1 event=execution:PaymentService.pay aspect=Trace advice=around phase=enter
seq=02 req=R7 inv=I1 depth=0 thread=T1 event=execution:PaymentService.pay aspect=Guard advice=around phase=enter
seq=03 req=R7 inv=I2 depth=1 thread=T1 event=execution:AuditService.record aspect=Trace advice=before phase=enter
seq=04 req=R7 inv=I1 depth=0 thread=T1 event=execution:PaymentService.pay aspect=Guard advice=around phase=exit
seq=05 req=R7 inv=I1 depth=0 thread=T1 event=execution:PaymentService.pay aspect=Trace advice=around phase=exit
```

These lines illustrate **a trace format**, not output from the Java code above. `I2` highlights another join point occurring inside `I1`. If `I3`, `I4`, ... keep appearing at rising depth, investigate reentrancy. If `I1` appears with two `aspects` at the same depth, that may simply be valid multiple advice.

## 7. Deep Diagnosis by AOP Mechanism

### 7.1. Weave Site and Join Point Definition

- For `execution`, advice runs at **method body execution**; callers anywhere invoking that woven body are observed.
- For `call`, advice attaches at the **call instruction site**; an unwoven caller will not trigger call advice there.
- A class instrumented at multiple layers, or called through decorators/delegates, can create nested wrappers. Inspect actual runtime classes, classloaders, and instrumentation sites.
- Bridge methods, overloads, compiler-generated methods, or internal forwarding can inflate event counts beyond intuition. Do not deduplicate by method name alone; compare full signatures and event kinds.

With direct bytecode weaving, an internal call from one method to another can still hit the target's `execution` join point if woven. With interception models operating only at call boundaries, internal calls may skip the interceptor. Identify **which mechanism is in use** rather than applying a universal rule to all AOP.

### 7.2. Multi-Threading and Asynchronous Execution

Completion events on another thread can interleave with the first thread's trace. Timestamps alone do not establish cross-thread causality. Propagate correlation IDs explicitly and maintain per-invocation sequences; to establish cross-thread ordering, track schedule/start/complete events or parent/child relationships.

A `ThreadLocal` guard only prevents reentrancy on the current thread. Never use it to enforce "at most once" across an entire request spanning multiple threads. Async, callback, and executor flows require dedicated context-propagation and scoping policies.

### 7.3. Investigating StackOverflowError

Capture the full stack trace when possible; locate the shortest repeating frame cycle. If logging/auditing helpers sit in the cycle, temporarily replace them with minimal side-effect-free output to isolate the loop. Avoid adding logging to every call during severe failures: the new instrumentation itself can overflow the stack earlier or create new loops. In live processes, bound sampling and log sizes, and reproduce in a controlled environment before changing pointcuts.

## 8. Fix Strategy Matched to Confirmed Cause

| Confirmed Root Cause | Priority Fix | Post-Fix Verification |
| --- | --- | --- |
| Advice calls helper matching pointcut | Narrow pointcut; exclude helper or move sink out of scope | Single operation emits expected events; no repeating frames |
| True business recursion | Fix base case or cyclic dependency | Business outcome is correct; no infinite recursion |
| Observing both `call` and `execution` | Pick the right join point kind or separate the two counters | Recorded count matches metric definition |
| `around` calls `proceed` repeatedly | Invoke only as required; isolate controlled retries | Side effects do not duplicate outside design |
| Multiple advices lack ordering | Declare precedence or build an explicit pipeline | Entry/exit nesting correct on success and exception paths |
| Cleanup wrong on exception path | Use `finally` or matching advice kind | Resource cleanup runs on both branches |
| Duplicate interception/weaving | Fix registration/config sites and build/load cycles | Each class carries expected interceptor count |
| Async drops correlation | Explicitly propagate context across task boundaries | Traces link requests and invocations accurately |

Avoid "fixes" such as deleting all observational aspects, suppressing all nested calls, or sharing a process-wide `static boolean`: these mask real bugs and make concurrent requests interfere with each other. Guards belong only on reentrant-risk operations, with explicit scope and cleanup in `finally`.

## 9. Confirmation Tests

Test the following cases thoroughly, specifying expectations by **join point counts**, **individual advice execution counts**, **business execution counts**, and event order:

1. **Single successful non-nested call:** each matching advice runs once per definition, `around` wraps in exact order, one side effect.
2. **Single call throwing an exception:** verify which advices run; `finally` cleans up resources and errors are not silently swallowed.
3. **Intentional nested call:** decide whether to measure inner calls or only the outer one; verify `!cflowbelow` filters as expected.
4. **Helper/audit invoked by advice:** creates no reentrant cycle; audit still executes exactly once as designed.
5. **Multiple matching aspects:** ordering verified on both enter and exit phases, not assumed from one lucky run.
6. **Intentional retry:** total attempts and side effects obey contract; repeated `proceed` happens only when policy permits.
7. **Multi-threading or async:** traces preserve correlation; guards neither leak nor affect unrelated requests.
8. **Running with real weaving config:** test results reflect production `call`/`execution`, classloaders, and instrumentation scope.

## 10. Common Reasoning Errors

- "One request only called the method once, so advice should run once." False when the request hits multiple join points, nested calls, retries, or multiple advices.
- "`after` printing in reverse order of `before` proves wrong precedence." False if that is normal stack unwinding of nested wrappers.
- "Adding `!within(AspectName)` always fixes recursion." Wrong if advice calls **another method** still inside pointcut scope.
- "Using `!cflowbelow(...)` cures recursion." It may merely hide child events while business recursion continues.
- "Dropping `finally` is fine because there's a log after `proceed`." On exceptions, code after `proceed` may never run.
- "`ThreadLocal` is a request-wide flag." It is bound to a thread, not automatically propagated across other threads.
- "Same method name means same join point." Check event kind, signature, declaring class, and weave location.
- "Two logs mean double weaving." Rule out duplicate appenders, two distinct advices, and enter/exit logging first.

## 11. Investigation Completion Checklist

- [ ] Identified exact pointcut, join point kind, signature, and all matching advices.
- [ ] Reconstructed `caller → advice → helper → target` relationships and pinpointed reentrancy or duplication.
- [ ] Separated real business calls, `proceed`, retries, nested calls, and multiple aspects.
- [ ] Verified precedence, nesting order, and exception-path behavior.
- [ ] Fixed the root cause: match scope, call graph, guard/scope, or weaving config.
- [ ] Verified execution counts and side effects across success, failure, concurrent, and async paths where applicable.
- [ ] Ensured diagnostic instrumentation itself neither creates call loops nor materially alters observed behavior.

**Core principle:** always map "one advice execution" to a **concrete join point and actual control-flow chain**, then fix the exact point causing reentrancy, duplication, or non-deterministic ordering.