# Around Advice and Execution Flow Control

## 1. Nature of around advice

In **Aspect-Oriented Programming (AOP)**, a **pointcut** selects the **join points** where cross-cutting behavior can be applied. **Advice** is that behavior; **around advice** holds a special position because it does not merely perform work *before* or *after* the selected point: it typically has **the authority to decide whether to proceed into the inner execution, when to proceed, and what result or exception is returned**.

Imagine a business call:

```text
caller -> operation(input) -> result/error
```

With an around advice, the path can become:

```text
caller
  |
  v
around advice
  |-- perform pre-action behavior
  |-- [proceed into the join point or inner advice chain]
  |-- perform post-action behavior
  |-- [may handle/alter the result or error]
  v
caller
```

The part in square brackets **does not automatically have to run**: depending on the tool and contract, around advice can proceed into the target once, zero times, or multiple times. Therefore, this is a powerful tool that can easily alter program correctness.

This lesson helps you:

1. Understand **around advice**, **proceed**, and the control boundary compared to before/after advice.
2. Analyze cases of **proceeding, blocking, replacing results, modifying arguments, throwing/translating errors, retrying**, and their contract consequences.
3. Understand the nesting order of multiple advice, cleanup rules, and exception handling.
4. Distinguish **proxy**, **weaving**, and the call paths that advice actually sees.
5. Run a Java 17 example yourself illustrating around advice on an interface call using a dynamic proxy.
6. Know when to use around advice and when a more explicit mechanism such as decorator, domain policy, or workflow is needed.

**Scope:** This is **general AOP** knowledge. There is no single around advice or `proceed` syntax enforced across all languages/tools. The set of join points, weaving time, argument passing, result type, and allowed number of continuations must be verified in the specific tool.

## 2. Concepts to align before controlling flow

| Concept | Meaning in this lesson | Notes |
| --- | --- | --- |
| **Concern** | A cross-cutting need such as latency measurement, audit, retry, or technical orchestration across multiple locations. | Not every business rule should be hidden inside an aspect. |
| **Join point** | An execution event/point supported by the AOP model, such as a method execution or method call. | Not synonymous with a single source line. |
| **Pointcut** | A predicate/rule selecting the join points to advise. | Can use static information and/or runtime context. |
| **Target** | The code/object executing the primary work. | A call may pass through multiple advice before reaching the target. |
| **Around advice** | A processing layer wrapping the inner part of a join point according to the AOP mechanism. | Can alter flow and outcome if the tool permits. |
| **Proceed / continuation** | The operation continuing execution into the inner advice or target. | Does not necessarily go straight to the target; it may be the next advice. |
| **Weaving/interception** | How advice is combined with running code. | Runtime proxy, class proxy, source/bytecode transformation, or other mechanisms. |

In some APIs, `proceed()` is a method provided by the tool. In others, the continuation may be a callback, wrapper function, closure, or a call to the original object. Regardless of form, always ask: **"When calling proceed, which exact part will run?"**

### 2.1. How around advice differs from before and after in control authority

- **Before:** Usually runs before the selected join point; can cause failure by throwing an error, but does not necessarily provide a mechanism to choose how many times the target is invoked.
- **After returning:** Reacts when the point finishes normally.
- **After throwing:** Reacts when the point finishes with an escaping exception.
- **After/finally:** Cleans up or records when exiting through valid paths.
- **Around:** Can organize all of the above behaviors within a wrapping structure **and actively choose whether or not to invoke the inner execution**.

Do not equate "around can do everything" with "around should be used for every concern." If you only need a counter when a method returns, after-returning advice may express intent more clearly and reduce the risk of accidentally skipping the target.

### 2.2. Why is continuation an important architectural boundary?

A common statement in around advice:

```text
result = proceed()
```

carries multiple simultaneous meanings: transferring control into the inner part, accepting that side effects may occur, waiting for that part to return a result or throw an error, and then resuming the subsequent code of the around advice.

Not every engine guarantees `proceed` only calls the target once. When multiple aspects exist, it may run an inner advice chain; thus an inner advice itself might skip or run multiple times. To analyze accurately, you must examine **the entire continuation chain**, not just a single wrapper.

## 3. Control model: three basic paths

Suppose the target `charge()` is selected and an around advice has wrapping authority.

### 3.1. Proceeding once

```text
around:
    before()
    result = proceed()
    after()
    return result
```

The flow is `before → target/inner advice → after` on the success path. If `proceed()` throws an error, an `after()` written directly below **does not run**, unless there is a suitable `finally` or `catch`.

Use this when you want to observe latency, correlation, or technical logging, while still defining behavior if `before`/`after` itself throws an error.

### 3.2. Not proceeding

```text
around:
    if resultCanBeReused():
        return cachedResult
    return proceed()
```

On the cache hit branch, the target **does not run**. This can be reasonable if the cached value is still valid, the contract allows skipping the target, and no required side effects are omitted.

Other examples: rejecting a request at the boundary, returning a fallback, mocking results in tests, rate limiting. However, blocking a business operation that has side effects is not a light decision: the caller might assume the operation was performed if the advice returns a fake "success result."

### 3.3. Proceeding multiple times

```text
around:
    for attempt in allowedAttempts:
        try:
            return proceed()
        catch transientFailure:
            if canRetrySafely():
                continue
            throw
```

This expresses the **retry** idea, not directly runnable syntax. If proceeding multiple times is permitted, the target or inner advice may execute multiple rounds. You must determine whether the method is **idempotent**, what side effects it might produce, which exceptions are retryable, total backoff/timeout, maximum attempts, and loop prevention.

Some engines **do not support** calling the continuation multiple times with the semantics you expect. Before designing a retry using around advice, verify the tool documentation and test it with a target that has side effects to understand the contract.

## 4. `proceed`: continuation authority, not merely "calling the target function"

### 4.1. `proceed()` usually has a concrete continuation

For example, suppose there are two around advice A and B, where A is outside B:

```text
caller
  |
  v
A.before
  |
  v
A.proceed() ---> B.before
                   |
                   v
                B.proceed() ---> target
                   |
                B.after
  |
A.after
  |
caller
```

If both proceed exactly once and the target returns normally, the order is predictable:

```text
A before
B before
TARGET
B after
A after
```

If B **does not proceed**, the target does not run, yet A may still observe **a normal return result** from B. If B throws an error itself, A can see that error in `catch`. If A does not proceed, B and the target are never reached on that path.

### 4.2. Advice order affects semantics

Reversing the order to put B outside A flips the observation scope. For example, placing latency measurement outside retry measures **the entire duration across multiple attempts**, whereas placing latency measurement inside retry may measure **each attempt** individually.

With caching, one order may check the cache before recording the target trace; the other order records cache hits as well. With auditing, recording "success" before transaction commit does not have the same semantics as confirming durable results after commit.

Do not rely on file declaration order, class names, or accidental load order. Confirm the tool's precedence/order rules and write tests that verify the actual order.

### 4.3. Result type and arguments must obey the contract

A continuation can have signatures equivalent to:

```text
proceed(): Result
proceed(newArguments): Result
```

These signatures are pseudocode only. Not every AOP tool allows replacing arguments when continuing; with a custom proxy mechanism, a handler may pass a different argument array to the target. When allowed, you must preserve the exact count, order, types, `null` rules, generics/primitives, and method invariants.

Similarly, an around advice returning a replacement result must be compatible with the contracted return type. If a Java method returns `int`, attempting to return `null` from a handler can cause an unboxing failure; returning an object of the wrong type can cause `ClassCastException` or other errors when the caller receives the result. For `void`, return values should not be used as arbitrary business signals.

## 5. Around advice can intervene in five different things

### 5.1. Before the target runs

An advice can record the start time, initialize a span, check a technical threshold, or attach context. This is similar to before advice, but belongs to the enclosing around layer.

**Note:** If an operation before `proceed` fails, the target may **not be called**. This is an observable change to the caller; a "best-effort logging" policy should not accidentally break business logic because a logging backend temporarily fails.

### 5.2. Deciding whether to proceed

By returning early or throwing, around advice can block the inner part. For example:

```text
if exceededRateLimit:
    throw TooManyRequests
else:
    return proceed()
```

This pseudocode expresses rate limiting at a **boundary with a clear contract**. Returning an error from advice differs from the target performing partial work and then failing. If the blocking logic is a security/authorization policy, you must also ensure **every path requiring protection actually passes through the interception point**; a bypassable proxy is not a reliable sole line of defense.

### 5.3. Modifying input before proceeding

If supported by the tool, advice can normalize technical data:

```text
newArgs = sanitizeForProtocol(originalArgs)
return proceed(newArgs)
```

However, "sanitize" must not silently alter business commands or change the authorized subject. Input transformations affecting order values, access permissions, or calculation logic belong in an explicit location with domain tests.

### 5.4. Modifying the result after proceeding

```text
result = proceed()
return decorateResult(result)
```

For example, converting a result object into a unified wrapper at an interface boundary. You must control type, `null`, identity, immutability, and side effects. If a method normally returns a success status only after durable operations, advice should not fabricate a result that misleads the caller into thinking the commit succeeded.

### 5.5. Catching, propagating, or transforming exceptions

```text
try:
    return proceed()
catch error:
    recordFailureBestEffort(error)
    throw same error
```

If the goal is purely observation, **rethrowing the original exception** is usually the choice that preserves the contract. If translating an `IOException` into a domain error or fallback, you need an intentional policy, distinguishing which error types are translated and preserving an appropriate `cause`. Avoid masking the original error with a logging/cleanup error.

## 6. `try/catch/finally` structure around `proceed`

For a timing around advice, a typical structure is:

```text
start = monotonicClock()
try:
    return proceed()
catch error:
    recordFailure(error)
    throw same error
finally:
    recordDuration(monotonicClock() - start)
    closeContext()
```

This is general pseudocode. `monotonicClock` is a monotonic time source (unaffected by wall-clock adjustments) used to measure durations. The measured duration **includes any inner advice layers**, not only the target body.

### 6.1. When `proceed` returns normally

- The value from the inner part is returned to the around advice.
- Around advice may keep it unchanged, transform it, or replace it.
- `finally` still needs to clean up context on the `return` path.
- A "success" message may only mean **execution returned normally**, not necessarily that **a transaction committed** or async work completed.

### 6.2. When `proceed` throws an error

- The outer advice's `catch` can see the exception **escaping through the continuation boundary**.
- If a lower advice catches the error and returns a fallback, the upper advice may observe a normal result.
- If a lower advice swaps the error, the upper advice sees the new error.
- `finally` typically runs during unwinding even on error, but code inside `finally` itself can throw an error and **mask the initial error**.

In Java, if `recordDuration` throws an error after the target has already thrown an error, the caller may receive the measurement error instead of the target error. If instrumentation is not required to affect business logic, wrap telemetry operations in an explicit best-effort error policy. There is no one-line solution covering every criticality level of audit, metrics, and cleanup.

### 6.3. Catching `Throwable` does not mean swallowing every `Error`

In Java, `Throwable` includes `Exception` and `Error`. An implementation around `proceed` may need to preserve *any* throwable for cleanup, but should not "handle successfully" serious `Error`s with an arbitrary fallback. Catch → minimal observation → rethrow differs from catch → mask error.

### 6.4. Checked exceptions in proxies

When using JDK dynamic proxies manually, if a handler throws a **checked exception** not compatible with the interface method's `throws` clause, the proxy may wrap it in `UndeclaredThrowableException`. If using reflection `Method.invoke`, a target exception is wrapped in `InvocationTargetException` and `getCause()` must be intentionally unwrapped. Other weaving mechanisms may have different exception contracts.

## 7. Around advice and cache, retry, circuit breaker concepts

### 7.1. Cache hit as a case where `proceed` may run 0 times

```text
around readOperation(key):
    hit = cache.lookup(key)
    if hit is valid:
        return hit
    value = proceed()
    cache.store(key, value)
    return value
```

Prerequisites before use:

- Can the method be considered **read-like**, or does it have critical side effects?
- Does the cache key include sufficient parameters/tenant/user/locale/data version?
- What is the policy for caching error results or `null` values?
- Are there invalidation, TTL, or consistency requirements?
- Is there a race among concurrent callers on a cache miss?
- Does advice change identity or data access permissions?

Cache skipping can suit pure reads; it is very dangerous for a "read that also increments view count" operation if incrementing is a mandatory side effect.

### 7.2. Retry as a case of calling the continuation multiple times

A proper retry requires:

1. **Bounded attempt count** and overall time budget.
2. Retrying only truly declared **transient** errors.
3. **Idempotency key** or other guarantee if the operation has side effects.
4. Reasonable **backoff/jitter** strategy to avoid retry storms.
5. Distinguishing **attempt failure** logs from **logical-operation failure** logs.
6. Defining which advice layers sit inside/outside retry; per-attempt context is properly managed.
7. Never retrying based on arbitrary exception message text.
8. Verifying whether the engine allows calling `proceed` again with appropriate semantics.

For example, a `transferMoney` operation: if the first call already debited the account but the response was lost, proceeding a second time could debit the money again. The issue lies in distributed business semantics and idempotency, **not** solved by merely adding a `for` loop inside around advice.

### 7.3. Circuit breakers and rate limiting

An around advice can return a fallback or reject calls when a circuit is open. However, breaker state is meaningful per endpoint/failure source and requires concurrency control, time windows, half-open probes, and accurate metrics. If every transaction is blocked with a "success" fallback, the system may lose correctness.

Rate limiting can block before the target when quota is exceeded. Define trust boundaries, multi-instance consistency, and exception/error contracts rather than just attaching an aspect to a few invoked methods.

## 8. Complete Java 17 example: continuation, skip, and exception

We illustrate an **around advice** using a JDK dynamic proxy. This is **a simulation mechanism for AOP** with a continuation defined by ourselves; it is not universal syntax across all tools and does not provide every join point kind.

Structure:

- `TaskApi` is the target's interface.
- `TaskService` implements business logic.
- `Proxy.newProxyInstance` creates the proxy through which the caller invokes.
- `traceAround` is the **outer** around advice, logging enter, returning/throwing, and exit.
- `filterAround` is the **inner** around advice, skipping the target if the argument is `"SKIP"`.
- `Proceed` is the continuation simulating `proceed` via a Java functional interface.
- `invokeTarget` uses reflection, unwrapping the wrapper so the original exception continues to the caller.

Create the file **`AroundControlDemo.java`**:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class AroundControlDemo {
    interface TaskApi {
        String run(String input);
    }

    static final class TaskService implements TaskApi {
        @Override
        public String run(String input) {
            System.out.println("TARGET " + input);
            if ("FAIL".equals(input)) {
                throw new IllegalStateException("target failed");
            }
            return "DONE:" + input;
        }
    }

    @FunctionalInterface
    interface Proceed {
        Object call() throws Throwable;
    }

    static Object traceAround(String methodName, Proceed next)
            throws Throwable {
        System.out.println("TRACE enter " + methodName);
        try {
            Object value = next.call();
            System.out.println("TRACE returning " + methodName);
            return value;
        } catch (Throwable original) {
            System.out.println("TRACE throwing "
                    + original.getClass().getSimpleName());
            throw original;
        } finally {
            System.out.println("TRACE exit " + methodName);
        }
    }

    static Object filterAround(Method method, Object[] args, Proceed next)
            throws Throwable {
        if (method.getName().equals("run")
                && "SKIP".equals(args[0])) {
            System.out.println("FILTER skip");
            return "SKIPPED";
        }
        return next.call();
    }

    static Object invokeTarget(TaskApi target, Method method, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException ex) {
            throw ex.getCause();
        }
    }

    static TaskApi wrapped(TaskApi target) {
        return (TaskApi) Proxy.newProxyInstance(
                TaskApi.class.getClassLoader(),
                new Class<?>[] { TaskApi.class },
                (proxy, method, args) ->
                        traceAround(method.getName(),
                                () -> filterAround(method, args,
                                        () -> invokeTarget(target, method, args)))
        );
    }

    public static void main(String[] args) {
        TaskApi target = new TaskService();
        TaskApi proxy = wrapped(target);

        System.out.println("CALLER " + proxy.run("A"));
        System.out.println("CALLER " + proxy.run("SKIP"));

        try {
            proxy.run("FAIL");
        } catch (IllegalStateException ex) {
            System.out.println("CALLER caught " + ex.getMessage());
        }

        System.out.println("CALLER " + target.run("DIRECT"));
    }
}
```

Run with JDK 17 or higher:

```bash
javac AroundControlDemo.java
java AroundControlDemo
```

**Expected stdout:**

```text
TRACE enter run
TARGET A
TRACE returning run
TRACE exit run
CALLER DONE:A
TRACE enter run
FILTER skip
TRACE returning run
TRACE exit run
CALLER SKIPPED
TRACE enter run
TARGET FAIL
TRACE throwing IllegalStateException
TRACE exit run
CALLER caught target failed
TARGET DIRECT
CALLER DONE:DIRECT
```

### 8.1. Explaining the normal path

`proxy.run("A")` enters `traceAround`. The outer advice prints `TRACE enter run`, then calls the continuation into `filterAround`. `filterAround` does not see `SKIP`, so it proceeds to `invokeTarget`; the target prints `TARGET A` and returns `DONE:A`. The outer advice prints `TRACE returning run`, `finally` prints `TRACE exit run`, and finally the caller prints the result.

On this path, the target executes **exactly once**.

### 8.2. Explaining the skip path

`proxy.run("SKIP")` still enters `traceAround` first. The inner advice sees the special argument, prints `FILTER skip`, and returns `SKIPPED` **without calling `next.call()`**. Consequently, there is no `TARGET SKIP`.

Crucially: the outer advice sees `filterAround` **return normally**, so it prints `TRACE returning run`, even though the target never ran. This is precisely why you must not equate "around returned a success result" with "the target executed successfully."

`"SKIP"` is only a practice signal. In a real system, whether skipping is allowed must be grounded in a clear contract regarding cache, policy, or state—not an arbitrary special input string.

### 8.3. Explaining the error path

`proxy.run("FAIL")` passes through both advice layers and enters the target. The target prints `TARGET FAIL` before throwing `IllegalStateException`. Reflection wraps the target error in `InvocationTargetException`; `invokeTarget` unwraps it and throws the exact cause. `traceAround` records `TRACE throwing IllegalStateException`, rethrows the same error, and runs `finally`; the caller catches `IllegalStateException` and prints the message.

If `filterAround` chose to return a fallback instead of propagating the error, `traceAround` would observe a normal return; advice layers do not necessarily observe the same outcome.

### 8.4. Explaining a call bypassing the proxy

`target.run("DIRECT")` calls the real object directly, so it only prints `TARGET DIRECT`; there are no `TRACE` or `FILTER` lines. A JDK dynamic proxy only intercepts **calls made through the proxy**. This is not a limitation that applies identically to every AOP tool with bytecode weaving.

### 8.5. Consequences of advice ordering

Currently `traceAround` is outside `filterAround`. If swapped to `filterAround` outside and `traceAround` inside, on input `SKIP`, `filterAround` could return early **before trace runs**, producing no TRACE lines for cache/skip. The two orders measure two different scopes. Order them according to the observation goal, not merely what looks convenient.

### 8.6. Intentional limitations of the example

- The demo has only one interface method; it does not illustrate pointcut DSL metadata or field/constructor join points.
- There is no retry policy, argument mutation, or result replacement beyond the skip branch; those capabilities are analyzed in other sections.
- This demo cannot be used to infer that every around advice in every engine allows multiple `proceed` calls.
- Print statements can have side effects and errors; here they only serve to make ordering visible in the lesson.
- For methods with checked exceptions, JDK proxies have rules regarding `throws` and `UndeclaredThrowableException`; the demo uses an unchecked exception to avoid distraction while focusing on continuation.
- `TaskService.run` can be called directly, underscoring the need to ensure call paths when using proxies in real applications.

## 9. Around advice in asynchronous environments

A Java method may return `CompletableFuture<Result>`, `CompletionStage<Result>`, or another asynchronous handle. Around advice at method execution may observe:

```text
enter method
  -> target schedules work
  -> returns future immediately
exit method
                  ... work runs later ...
                  -> future completes (success/failure)
```

If advice only measures from before `proceed()` until `proceed()` returns the future, the measurement is **task invocation/creation time**, not total processing time. Similarly, a method returning a future normally can still produce a future that later completes exceptionally.

To observe **completion**, you need to attach a hook to future/task completion via an appropriate API, while verifying:

- Could the hook accidentally **alter the result or exception** of the future returned to the caller?
- Are cancellation and timeout recorded as success, failure, or a distinct status?
- Which thread does the callback run on? Is context propagated and cleaned up properly?
- If the measurement callback throws an error, which stage is affected?
- Does end-to-end duration include queue delay, retry, and scheduling?

Illustrative code snippet **not standalone runnable**:

```java
CompletionStage<String> resultStage = invokeAsync();
resultStage.whenComplete((value, error) -> {
    if (error != null) {
        // Record failure according to policy; do not expose sensitive data.
    }
});
```

This snippet only illustrates a completion hook, assuming `invokeAsync()` already exists. Do not assume that merely calling `whenComplete` preserves all exception/cancellation details; check the API contract, especially if the callback throws an error or if the returned stage from registration is used.

### 9.1. Context and resource lifecycle

An around advice creating a correlation ID or span might use `ThreadLocal`. If continuation offloads work to an executor, thread-bound context does not automatically follow to the other task. Opening a scope at the start and closing it in `finally` on the initial thread is one thing; closing a span when the task actually finishes is another. Avoid leaving resources "open forever" or closing them too early by mistaking future return for completion.

## 10. Proxy, weaving, and limits of control authority

Not every AOP engine sees the same events, even when the advice is called "around."

### 10.1. Interface proxy

With an interface-based dynamic proxy:

```text
caller -> proxy/handler -> target.method(...)
caller ----------------> target.method(...)   // shortcut
```

Only the first path passes through the advice in the handler. Internal calls on `this` inside the target do not automatically route back through the proxy. An around advice cannot control an execution flow that its mechanism never intercepted.

### 10.2. Class proxy

Some technologies create proxies based on subclasses or specialized bytecode. Interception capability may depend on `final`, `private`, `static`, constructors, visibility, dispatch, and how objects are instantiated. You should not infer from interface proxies that class proxies have the exact same set of join points.

### 10.3. Source/bytecode weaving

Weaving can insert or transform behavior at compile-time, load-time, or another tool-supported phase. The set of join points may be broader than simple proxies, depending on build configuration, classloaders, instruction kinds, and runtime version.

A pointcut matching a method on paper does not prove running code was woven. You must verify real artifacts, in-scope class lists, and positive/negative integration tests.

### 10.4. Control authority is only valid within guaranteed scope

If using around advice to guard high-security operations, having a direct target call path or an unwoven module is a major vulnerability. Invariants such as data ownership, transaction limits, or critical state checks should be enforced at **trust boundaries and the domain model**, rather than relying solely on a rule of thumb that "attaching an aspect is enough."

## 11. Advanced risks of around advice

### 11.1. Semantic transparency of the contract

An observational advice is considered "transparent" when the caller receives the same **values, exceptions, side effects, and valid ordering** as without the advice, aside from declared overhead/telemetry. Around advice can break this by skipping, repeating calls, changing arguments, or transforming results or exceptions.

State explicitly whether an advice **only observes**, **transforms under contract**, or **orchestrates control flow**. Do not advertise an orchestrating aspect as "just adding logging."

### 11.2. Reentrancy and unintended recursion

An advice recording a metric via a method also selected by the pointcut can create a loop:

```text
around advice
  -> metrics.record()
       -> around advice
            -> metrics.record()
                -> ...
```

Restrict the pointcut and exclude instrumentation code, rather than merely using a temporary flag while ignoring thread safety and cleanup. If the engine supports control-flow selection (*control-flow pointcut*), verify its semantics under recursion and async.

### 11.3. Thread safety and aspect state

A singleton aspect holding a mutable `currentStartTime` variable can be overwritten by concurrent callers, causing wrong measurements. Start timestamps should usually live in a **per-invocation local variable** or a clearly managed context. If storing per-thread state, cleanup and async context-propagation strategies are required.

### 11.4. Result conversion and nullability

An around advice returning a `null` object for a primitive-returning method can cause an error. Changing exception or result types unexpectedly for the caller can let simple tests pass while failing in polymorphic, generic, serialization, or public API paths. With compile-time type-checked engines, some errors are caught early; with reflection/proxies, they may surface only at runtime.

### 11.5. Advice side effects

Advice does not merely observe "for free": synchronous logging, network I/O, audit writes, locks, allocations, and metric recording can delay the target or throw errors. Around advice can increase per-call latency, cause deadlocks when locks are misordered, or mask original error signals if `finally` throws an exception.

### 11.6. Frequency and performance

A broad pointcut on a hot path can trigger around advice very frequently. If multiple wrappers sit inside, overhead and logger calls multiply. Evaluate by **actual runtime occurrences**, not by counting annotated methods. Use appropriate benchmarks, cap cardinality and sampling, and avoid logging entire sensitive arguments/results.

## 12. Deliberately designing advice ordering

Consider two dimensions: **nesting order** and **meaning of success**.

| Example chain | What is observed | Risk |
| --- | --- | --- |
| `Trace(Retry(Target))` | Outer trace covers all attempts and backoff. | A single trace only sees the final error, missing per-attempt detail unless instrumented inside. |
| `Retry(Trace(Target))` | Each attempt can have its own trace. | Multiple traces for one logical operation; requires correlation. |
| `Metrics(Cache(Target))` | Measures both cache hits and misses. | Fails to distinguish cache hit latency from target latency without labels. |
| `Cache(Metrics(Target))` | Inner metrics may run only on cache miss. | Metrics do not represent total requests. |
| `Audit(Transaction(Target))` | Outer audit can observe the transaction boundary outcome. | Must verify whether audit is durably persisted and the commit order. |
| `Transaction(Audit(Target))` | Audit sits inside the transaction boundary. | Audit success may occur before commit completes. |

Function names in the table are purely **nesting notation**: `Outer(Inner(Target))`. No transaction/audit policy guarantee is achieved solely through aspect order; you must inspect the engine and storage system.

### Principles for choosing order

1. Explicitly state the **outcome definition**: target return, commit, async completion, or logical operation after retries.
2. Determine which advice runs when an inner branch skips.
3. Determine where per-attempt observation is needed versus aggregate observation.
4. Determine who is authorized to swallow/convert exceptions.
5. Use tests that log advice names to verify actual precedence instead of guessing.

## 13. Testing around advice along an execution-flow matrix

You cannot test around advice with just a single case where the target returns "OK." At a minimum, positive/negative tests by control flow are needed:

| Case | Setup | What must be verified |
| --- | --- | --- |
| **Proceed once** | Target returns normally. | Target executes exactly once; result and side effects are unchanged outside declared scope. |
| **Skip** | Condition allowing target skip. | Target does not run, result/fallback matches contract, outer advice cleanup remains accurate. |
| **Exception from target** | Target throws unchecked/checked exception. | Outer advice observes exact error; caller receives appropriate exception. |
| **Exception from advice** | Logging/filter throws an error itself. | Which `catch/finally` blocks run; is the target error masked? |
| **Replace result** | Advice transforms output. | Type, nullability, identity, and consistency are preserved. |
| **Replace args** | Advice changes arguments on proceed (if supported). | Target receives exact arguments and invariants are not broken. |
| **Retry** | Target fails first then succeeds, or always fails. | Target run count, backoff, timeout, idempotency, and metrics are accurate. |
| **Multiple advice** | Two or three wrappers match the same join point. | Nesting order, per-layer outcome, and advice execution counts are accurate. |
| **Direct target call** | Caller holds target reference instead of proxy. | Interception scope matches the mechanism in use. |
| **Self-invocation** | Target calls another method via `this`. | Do not guess: verify actual behavior per proxy/weaving. |
| **Async return** | Target returns a stage that fails later. | Distinguish normal return from completion failure. |
| **Concurrency** | Multiple concurrent callers. | Context does not leak, state does not mix, no races. |
| **Hot path** | High-frequency calls through a broad pointcut. | Acceptable overhead, log/metric cardinality under control. |

For skip/retry, use a **target invocation counter** in tests to prove how many times the target body actually ran. Seeing "before/after" advice logs is insufficient because advice may return early or continue multiple times.

## 14. Comparing around advice with alternative techniques

| Need | Techniques worth considering | Role of around advice |
| --- | --- | --- |
| Timing/error logging across many independent methods. | Before/after advice; boundary instrumentation, decorator. | Useful if needing to wrap and clean up both success/failure; not necessarily the only choice. |
| Caching pure queries with clear keys. | Memoization/decorator/cache client. | Can skip target, but must guarantee cache semantics. |
| Retrying transient I/O. | Retry at client/boundary with idempotency and timeout. | Can orchestrate continuation if engine allows, requiring rigorous testing. |
| Multi-step transaction orchestration. | Domain service, workflow/state machine. | Should not hide business decisions inside pointcuts/advice. |
| Mandatory access control checks. | Trusted boundary + domain authorization. | Can assist at guaranteed points, never the sole defense when bypass is possible. |
| Protocol transformation at a specific boundary. | Explicit adapter/interceptor. | Should only be used if point set and type/result contracts are clear. |
| Observing asynchronous completion. | Completion callback/instrumentation at async boundary. | Single method-call around advice may finish too early. |

**Rule:** Use around advice's control authority when the problem truly requires it and the join point set is guaranteed. If you merely want shorter code for a complex business flow, around advice can make the architecture harder to understand rather than simpler.

## 15. Common misconceptions

**"Around advice always calls the target."** No. It can return early or throw an error before continuation; the target may never run.

**"Around advice can always call `proceed` multiple times."** Cannot be generalized to all tools. You must verify the engine and join point kind in use.

**"One `proceed` means the target runs exactly once."** Not certain when inner layers contain other advice allowing retry/skip. You must inspect the entire chain.

**"Returning normally from around means business succeeded."** Not if the result was produced by cache/fallback/filter without running the target; nor does it guarantee a transaction committed or an async task completed.

**"Catching Throwable and returning a default makes the system resilient."** It can swallow fatal errors or break the caller's contract. Recovery should only happen at boundaries with explicit policies.

**"Putting code after `proceed` guarantees cleanup."** Not if `proceed` throws an exception. Use `finally` and define a cleanup error policy.

**"Attaching a pointcut means every call is wrapped by around."** Depends on the join point model, proxy/weaving, classloader, markers, and actual call paths.

**"Around advice can replace all business validation."** Critical invariants must reside where business outcomes are determined and at trust boundaries.

**"Order A/B does not matter since both run."** Wrong: outer advice measures a different scope than inner advice and may see results/errors already transformed by another layer.

## 16. Self-assessment

### Question 1

Around advice calls `proceed()` exactly once, the target returns `42`, and the advice returns `0`. What does the caller receive? Is this an "observation-only advice"?

**Answer:** The caller receives `0`, if the type/contract allows. The advice **modified the result**, and is no longer merely observing.

### Question 2

An around advice returns a cached value without calling continuation. Outer advice logs "returning." Has the target run?

**Answer:** Not necessarily; if the cache-hit branch did not proceed, the target did not run. "Returning" at the outer layer means **the inner continuation returned normally**, not proof that the target executed.

### Question 3

In `Trace(Retry(Target))`, if retry fails twice and succeeds on the third attempt, how many logical calls does the outer Trace normally observe?

**Answer:** One logical invocation may contain three attempts; the target run count is three if retry actually proceeded three times. To get per-attempt metrics, an appropriate measurement point is needed, not just the outer trace.

### Question 4

Why shouldn't a money transfer operation be retried based solely on a timeout exception?

**Answer:** A timeout does not prove the operation did not commit. Retrying may multiply side effects; you need idempotency, a retry policy, an overall deadline, and the ability to query status.

### Question 5

An around advice records latency in code after `return proceed()` without `finally`. What happens if the target throws an error?

**Answer:** Statements after `return` do not execute; nor do they run on an exception. You must measure inside `finally` or design a separate error path.

### Question 6

The target returns a `CompletableFuture` after 1 ms and the future fails after 2 seconds. What does an around advice timing `proceed` observe?

**Answer:** It typically measures the duration until the method returns the future, not until the future fails. To measure end-to-end, completion must be observed.

### Question 7

You use an interface dynamic proxy; one code path holds the raw target and calls it directly. Does the around advice run?

**Answer:** The proxy handler does not run on that bypass path. You need to unify how callers obtain the proxy or use another mechanism with an appropriate point set.

### Question 8

If inner advice B catches an exception and returns a fallback, will outer advice A observe after-throwing or after-returning?

**Answer:** If B returns normally and throws no error, A may observe normal completion of the continuation; A does not necessarily see the target exception already handled by B.

### Question 9

Why should a timing advice store its start timestamp in the invocation's local scope?

**Answer:** To prevent concurrent calls from overwriting shared aspect state and corrupting latency numbers; a local variable also keeps cleanup clear per invocation.

## 17. Pre-production checklist for around advice

1. **Point set:** Which join point kind does the pointcut select, and does it cover all required call paths?
2. **Call path:** Can the proxy be bypassed, is self-invocation out of scope, and are the woven artifacts correct?
3. **Continuation:** Is 0/multiple invocation allowed? If yes, under what conditions?
4. **Contract:** Are skip/replace conditions understood and accepted by callers?
5. **Result/args:** Are types, nullability, side effects, and security invariants preserved?
6. **Exception:** How are target errors and advice errors handled, cause-preserved, and cleaned up?
7. **Ordering:** Are outer/inner advice ordered properly for metrics, retry, cache, and transaction scopes?
8. **Async:** Does the call return a stage or completed work? Is context propagated/closed properly?
9. **Concurrency:** Is advice state thread-safe, with no leaked ThreadLocals/spans/resources?
10. **Performance:** Have runtime occurrence counts, logging volume, allocations, and latency been measured under realistic load?
11. **Testing:** Are there cases for success, skip, retry, failure, direct target, self-call, multiple advice, and async?
12. **Explainability:** Can maintainers easily determine why the target ran or did not run for a given request?

## Conclusion

**Around advice** does not merely add behavior around a join point; it can **control the execution flow itself**: deciding whether to proceed, wrapping errors and results, or even retrying or transforming data if the mechanism permits. That power introduces risks around idempotency, contract transparency, advice ordering, sync/async boundaries, and weaving scope. To use it safely, explicitly specify **which continuation is called, how many times, what value/error reaches the caller, and which paths might bypass**; then prove it with positive/negative integration tests rather than looking only at pointcut names or annotations.
