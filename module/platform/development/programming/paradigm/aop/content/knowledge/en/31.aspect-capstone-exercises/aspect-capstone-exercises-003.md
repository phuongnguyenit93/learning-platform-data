# AOP Capstone Exercise: Timing Calls While Preserving Return Values and Exceptions

## 1. Problem requirements and completion criteria

Build a **timing advice** that wraps business methods. The advice records execution duration whether the call **succeeds or throws an exception**, while preserving the method's contract: return value, exception object, execution count, and processing order.

This is a critical capstone exercise because `around advice` has full control over whether to run the original call (`proceed`), how many times to run it, and whether to alter return values or translate exceptions. One small mistake in observation logic can silently turn a simple method call into behavior that diverges from the original logic.

**Mandatory requirements:**

1. Measure the execution duration of the call using an appropriate time source for elapsed intervals.
2. Invoke the target **exactly once** per intercepted call, unless the business specification explicitly permits retries.
3. If the target returns normally, the advice returns **the exact value** produced by the target, including `null`, primitive values, and object references.
4. If the target throws an exception, the advice lets that exact exception propagate to the caller: do not swallow it or silently alter its type, message, cause, or identity.
5. Record measurements on both success and failure paths; distinguish outcomes so a failed call is never reported as a success.
6. Prevent logging/metrics from altering business results; define an explicit policy for when the metric recorder fails.
7. Test a normal return case, a `null` return case, a runtime exception case, and a checked exception case (if the API declares one).
8. Distinguish **method execution** duration from full request duration, network time, retries, or waiting on asynchronous tasks.

**Expected outcome:** the caller observes the exact same behavior as without the aspect, while the observability system gains records of method name, duration, and outcome.

## 2. AOP concepts applied

In aspect-oriented programming:

| Concept | Application in this exercise |
| --- | --- |
| Aspect | Encapsulates timing logic, separated from business code |
| Join point | Observed execution event, e.g., `execution` of a method |
| Pointcut | Selects exact calls to measure, avoiding intercepting metric helpers themselves |
| Around advice | Wraps business logic and uses `proceed` to continue execution |
| Advice precedence | Determines whether measured duration includes inner advice |
| Weaving or interception | Mechanism routing calls through advice, not merely pointcut syntax |

For an AOP tool supporting weaving at method execution, the conceptual model is:

```text
caller
  |
  v
[around advice: start = nanoTime()]
  |
  +--> proceed() --> [business method]
  |                      |
  |                      +--> return value
  |                      +--> throw exception
  |
[finally: elapsed = nanoTime() - start, record sample]
  |
  +--> return exact original value
  +--> throw exact original exception
```

For proxy-based AOP, the intercepted event is a call passing through the **proxy boundary**. If a caller holds a direct reference to the target, calls may bypass advice. With method-execution weaving, observed scope may include internal calls as well, depending on woven bytecode and configuration. When evaluating solutions, state explicitly **which AOP mechanism is being simulated**.

### 2.1. Measurement formula

```text
startNs = monotonicClock()
try:
    return proceedExactlyOnce()
finally:
    elapsedNs = monotonicClock() - startNs
    record(elapsedNs, outcome)
```

`System.nanoTime()` is suited for measuring **elapsed intervals** within a single JVM. Its origin is arbitrary; never convert it directly into wall-clock date/time. Meanwhile, `System.currentTimeMillis()` is wall-clock time, which can jump due to clock adjustments, making it less suitable for short duration measurement. Compute elapsed duration by **subtracting two `nanoTime()` readings**, never comparing an absolute timestamp with one from another JVM or machine.

In extremely long-running applications, subtracting two `long` values can wrap when an interval exceeds roughly 292 years; for a typical method invocation, subtraction works properly. Avoid converting prematurely to milliseconds when nanosecond resolution is needed. **Nanosecond unit resolution does not imply absolute precision down to single nanoseconds.**

### 2.2. Preserving semantics matters more than logs

An observational `around advice` should remain equivalent to the original logic in everything the caller sees:

- **Values:** for references, preserve **reference identity** when the contract requires it; for primitives, preserve exact values and types.
- **Exceptions:** preserve the exact `Throwable` instance whenever possible, especially exceptions thrown by the target; do not accidentally wrap checked exceptions into another wrapper.
- **Invocation count:** never call `proceed()` twice just to “compare before/after”; re-execution can duplicate transactions or writes.
- **Ordering:** do not return before mandatory logic completes; do not swallow exceptions or throw new ones from `finally` while the target is failing.
- **Flow:** measure the right boundaries; a synchronous method call may return a `Future`/`CompletionStage` before async work finishes.

This does not mean all advice must be purely observational; authorization, retry, or transaction advice can intentionally alter control flow. This exercise implements only a **semantics-preserving timing aspect**.

## 3. Why must measurement happen in `finally`?

An error-prone approach:

```java
long started = System.nanoTime();
Object result = proceed();
record(System.nanoTime() - started);
return result;
```

This is an **illustrative snippet**: `proceed()` represents an around-advice API rather than a built-in JDK method. When the target throws an exception, `record(...)` never runs. As a result, metrics only capture successful calls and skew latency and error data.

The principled approach:

```java
long started = System.nanoTime();
try {
    return proceed();  // Execute exactly once.
} finally {
    long elapsedNs = System.nanoTime() - started;
    recordSafely(elapsedNs);
}
```

In real code, `recordSafely` also needs the outcome. If `finally` throws a new exception, it can replace the target's exception. Therefore, the recorder should be designed **not to disrupt business flow**, or isolate failures according to operational policy.

Never put `return` inside `finally`: Java gives precedence to that return, silently discarding both return values and exceptions from the `try` block. Similarly, throwing from `finally` masks the original failure.

## 4. Standalone Java 17 example: simulating around advice with JDK dynamic proxy

The following example uses `java.lang.reflect.Proxy` to create an interceptor equivalent to around advice. This is **principled AOP practice**, requiring no external weaving tool. The key focus is **properly forwarding returns and exceptions**.

Save the code as **`TimingAspectExercise.java`**:

```java
import java.io.IOException;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;

public final class TimingAspectExercise {
    interface Service {
        String value();
        String absent();
        int divide(int left, int right);
        void read() throws IOException;
    }

    static final class RealService implements Service {
        final String expectedValue = new String("READY");
        final IOException expectedFailure = new IOException("read failed");

        @Override
        public String value() {
            return expectedValue;
        }

        @Override
        public String absent() {
            return null;
        }

        @Override
        public int divide(int left, int right) {
            return left / right;
        }

        @Override
        public void read() throws IOException {
            throw expectedFailure;
        }
    }

    record Sample(String method, boolean success, long durationNanos) {}

    static final class TimingHandler implements InvocationHandler {
        private final Service target;
        private final List<Sample> samples;

        TimingHandler(Service target, List<Sample> samples) {
            this.target = target;
            this.samples = samples;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            long started = System.nanoTime();
            boolean success = false;

            try {
                // Reflection returns Object; primitive values are boxed.
                Object result = method.invoke(target, args);
                success = true;
                return result;
            } catch (InvocationTargetException wrapper) {
                // Unwrap the exact exception thrown by the target.
                throw wrapper.getCause();
            } finally {
                long elapsed = System.nanoTime() - started;
                samples.add(new Sample(method.getName(), success, elapsed));
            }
        }
    }

    public static void main(String[] args) {
        RealService real = new RealService();
        List<Sample> samples = new ArrayList<>();
        Service service = (Service) Proxy.newProxyInstance(
                Service.class.getClassLoader(),
                new Class<?>[] {Service.class},
                new TimingHandler(real, samples)
        );

        String returned = service.value();
        System.out.println("same reference: "
                + (returned == real.expectedValue));

        System.out.println("null kept: " + (service.absent() == null));
        System.out.println("divide result: " + service.divide(8, 2));

        try {
            service.divide(1, 0);
        } catch (ArithmeticException error) {
            System.out.println("runtime type: "
                    + error.getClass().getSimpleName());
        }

        try {
            service.read();
        } catch (IOException error) {
            System.out.println("same checked exception: "
                    + (error == real.expectedFailure));
        }

        for (Sample sample : samples) {
            System.out.println("sample " + sample.method()
                    + " success=" + sample.success()
                    + " durationNonnegative="
                    + (sample.durationNanos() >= 0));
        }
    }
}
```

Run with **JDK 17 or later**:

```bash
javac TimingAspectExercise.java
java TimingAspectExercise
```

**Standard output** for the program (actual durations are not printed because they vary by machine):

```text
same reference: true
null kept: true
divide result: 4
runtime type: ArithmeticException
same checked exception: true
sample value success=true durationNonnegative=true
sample absent success=true durationNonnegative=true
sample divide success=true durationNonnegative=true
sample divide success=false durationNonnegative=true
sample read success=false durationNonnegative=true
```

Explanation of how semantics are preserved:

1. `value()` returns **the exact same `String` instance** created by the target; reference comparison with `==` evaluates to `true`.
2. `absent()` returns `null` untouched; the advice does not replace it with an empty string or another object.
3. `divide(8, 2)` returns `int 4`, even though `Method.invoke` boxes primitives to `Integer` across the reflection boundary. The proxy unboxes it when returning through the interface signature.
4. `divide(1, 0)` still throws `ArithmeticException`. The advice records `success=false` via `finally` without catching and converting the exception into a default value.
5. `read()` throws checked `IOException`; reflection wraps target exceptions in `InvocationTargetException`, so the handler uses `wrapper.getCause()` to forward **the exact original exception object**. Declaring `Service.read() throws IOException` allows the proxy to propagate this checked exception.
6. Each method call creates exactly **one `Sample`**. `success` is set to `true` only after `method.invoke` returns normally; any exception leaves the sample recorded as failed.
7. Actual `durationNanos` measurements are stored inside each `Sample` record. Output intentionally checks only non-negativity so stdout remains deterministic; actual durations depend on JVM/CPU/GC and workload.

**Example limitations:** `List<Sample>` is an `ArrayList` in a sequential program. Under concurrent requests, use a thread-safe collector or proper metrics system instead of an unsynchronized shared `ArrayList`. Measurement here wraps **`Method.invoke`**, which may not reflect total caller proxy overhead or a full network request.

### 4.1. Why not `catch (Exception) { return null; }`?

A common mistake in interceptors:

```java
try {
    return method.invoke(target, args);
} catch (Exception ignored) {
    return null; // WRONG: swallows errors and can cause NullPointerException on unboxing.
}
```

This snippet is **intentionally wrong for analysis**, never for the final solution. For primitive-returning methods like `int`, `null` even causes a `NullPointerException` during proxy unboxing and hides the original `ArithmeticException`. For object-returning methods, the caller may mistake `null` for a valid business result. Thus, merely “measuring latency” does not prove an advice is correct.

### 4.2. Why unwrap only `InvocationTargetException`?

`Method.invoke` throws `InvocationTargetException` when **the target method** throws an exception. Other reflection errors like `IllegalAccessException` indicate reflection/interceptor setup mistakes, not equivalent business exceptions from the target method. The exercise requires preserving exceptions thrown by the target; do not hide configuration bugs by translating every exception into an arbitrary cause.

JDK dynamic proxies impose a constraint on checked exceptions: if a handler throws a checked exception not declared on the interface method, the proxy wraps it in `UndeclaredThrowableException`. To preserve checked-exception contracts, **the interface declares `throws` properly** and the interceptor forwards matching types.

### 4.3. Exceptions thrown by the metric recorder

`samples.add(...)` in `finally` assumes the collector works. If the collector itself throws an exception, it can **replace** the target's return value or exception. In observability systems where telemetry must not disrupt business operations, use error isolation:

```java
// Illustrative idea; assumes recorder is an existing object.
try {
    recorder.record(methodName, success, elapsedNs);
} catch (RuntimeException measurementFailure) {
    // Increment an independent measurement-error counter or drop the sample per policy.
    // Do not rethrow so business results/exceptions remain unaltered.
}
```

This snippet is only an **illustrative fragment**, not a standalone compilable Java program: `recorder`, `methodName`, `success`, and `elapsedNs` must be declared in real code. Avoid blindly catching `Throwable` and swallowing serious JVM errors; policy must distinguish recoverable telemetry failures from system errors. If audit recording is mandatory, error-handling policy may differ from timing metrics per business contract.

## 5. Applying to a woven aspect

When an AOP tool supports around advice with `proceed`, the algorithm is equivalent: capture start time immediately before `proceed` and record the sample in `finally`. The following **AspectJ code-style** example illustrates **a specific `int`-returning method**; it requires a weaving toolchain and a matching `demo.Calculator` class, so it **does not run standalone with `javac`**:

```java
package demo;

public aspect TimingAspect {
    int around(): execution(int demo.Calculator.divide(int, int)) {
        long started = System.nanoTime();
        try {
            return proceed();
        } finally {
            long elapsed = System.nanoTime() - started;
            System.out.println("durationNanos=" + elapsed);
        }
    }
}
```

The aspect selects the **execution** join point of `Calculator.divide(int, int)`. `proceed()` preserves the `int` value or lets exceptions escape; `finally` still runs when the target throws. The printed duration varies per run. In real applications, if logging can alter behavior, replace it with an error-isolated recorder, avoid logging sensitive data, and ensure helpers do not match the pointcut and cause recursion.

Note: if a pointcut covers `void`, reference, and primitive-returning methods together, design `around`/`proceed` signatures according to the **specific AOP engine's rules**. Never assume every tool auto-converts types or accepts a single `Object around` for all methods. In this snippet, the pointcut is intentionally narrow to keep `int` clear.

### 5.1. Meaning of advice precedence

Suppose both `TimingAspect` and `ValidationAspect` match a method. If timing is the outer `around` layer, measured duration includes validation, inner advice, and target execution. If timing sits inside, measurement starts after validation and excludes outer advice overhead.

```text
Timing.before (start)
  Validation.before
    Target
  Validation.after
Timing.after (stop)
```

This is a **nesting illustration**, not an automatic claim about every engine's precedence order. To compare latencies across deployments, advice ordering and measurement boundaries must be stably defined. Also note that outer `after` advice executes during stack unwinding.

### 5.2. Choosing the right join point

- `execution` measures execution of a woven method body.
- `call` measures the event at a woven call site, potentially including different overhead.
- Proxy interception measures forwarding through the proxy, which may skip self-invocation depending on proxy type.
- If a method is called repeatedly via retries, recursion, or callbacks, each invocation has its own duration; never lump them arbitrarily into one request duration.
- `around` advice may skip `proceed` or call it multiple times, yet this exercise requires **exactly once and preserving business semantics**.

Tests should explicitly verify the count of execution join points and advice invocations. Two identical log lines do not prove the target ran twice: they could come from two advice, two nested calls, or entry/exit logging.

## 6. Extended exercises for hands-on practice

### Exercise A — preserving values and exceptions

Starting from `TimingAspectExercise`, add a method:

```java
// Snippet to add to the interface and corresponding implementation.
String echo(String input);
```

Have `echo("x")` return a reference supplied by the implementation and `echo(null)` return `null`. Assert with `==` for references when identity is required by contract; compare content with `equals` when only equality matters. Next, add a method throwing a checked exception subtype and verify both type and identity arrive intact at the caller.

**Passing criteria:** the 5 existing cases still pass, new `echo` cases pass, sample count equals invocation count, and no unwanted exception wrapping occurs.

### Exercise B — exceptions and cleanup

Intentionally move `samples.add` right after `method.invoke` instead of inside `finally`. Re-run `divide(1, 0)` and `read()`: the sample count drops, showing that success-only measurement drops failing requests. Restore `finally`, then simulate the recorder throwing `IllegalStateException` to see how it masks business exceptions when unisolated.

**Passing criteria:** both successes and failures are recorded while preserving target exceptions. Never work around failures by returning `null` or `0`.

### Exercise C — proxies, pointcuts, and weaving

Narrow the interceptor to measure only `divide`; keep `value`/`absent`/`read` working normally through the proxy. Next, call `real.divide(8, 2)` directly to observe the raw target path is unmeasured. If implemented via method-execution weaving, compare and explain why the raw target path **can** still be observed once the target class is woven.

**Passing criteria:** explain in terms of **where interception sits**, avoiding confusing a non-matching pointcut with a call bypassing a proxy.

### Exercise D — outcome-based statistics

Compute total count, success/failure counts, min/max, and average duration from `List<Sample>`. Use sample data solely to measure methods; never attach patient, user, or payment IDs as metric labels. For production histograms, avoid storing unbounded samples in RAM.

`LongSummaryStatistics` works for simple duration sets, yet remember averages do not replace percentiles and do not directly expose tail latency. Any p95/p99 comparison requires sufficient samples under comparable workload distributions.

### Exercise E — concurrency and async

Have multiple threads call the proxy; replace `ArrayList` with a thread-safe collector and verify no samples are lost. Next, test a method returning `CompletableFuture`: synchronous `around` advice only measures up to **returning the future**, not until the future completes. When full async task duration is required, attach a dedicated completion callback, measure from start to completion, and forward success, exceptions, or cancellation untouched per contract.

**Passing criteria:** no race conditions, no leaked thread state, and no altered completion exceptions or cancellation propagation.

## 7. Comprehensive equivalence testing

The following test matrix helps verify that instrumentation does not alter calls:

| Case | Direct target behavior | Behavior with advice applied | Sample |
| --- | --- | --- | --- |
| Returns object | Same reference returned | Identity preserved, no cloning | success |
| Returns `null` | `null` | Still `null` | success |
| Returns primitive | Exact value | Same exact value | success |
| Normal `void` | Throws nothing | Throws nothing | success |
| Runtime exception | Exact type/message/cause | Same original exception if mechanism allows | failure |
| Checked exception | Exception declared by method | Not replaced by another wrapper | failure |
| Repeated or concurrent calls | One execution per business call | Advice and sample counts match | one sample/invocation |
| Metric recorder throws | Business does not depend on metrics | Follows telemetry isolation policy; never masks result | sample may be dropped |
| Async return | Returns task/future | Future untouched; time to completion measured separately | scoped explicitly |

### 7.1. What can unit tests verify?

- Use a stub target with a counter to verify **each intercepted invocation calls the target exactly once**.
- Use a dedicated object reference to verify return **identity**.
- Use a distinct exception instance to assert `caught == expected`; test both checked and unchecked exceptions.
- Verify a sample is emitted even when the target throws, with accurate method name and outcome.
- Use a deliberately failing recorder to verify telemetry isolation policy.
- For durations, assert `>= 0` on short calls and avoid asserting exact nanosecond/millisecond bounds due to OS, JIT, and GC jitter.

### 7.2. What should integration tests verify?

- Aspect/weaver/proxy is actually configured and the pointcut matches the intended targets.
- Real callers actually traverse the interception boundary.
- Advice precedence matches intent; measured time includes or excludes other advice as configured.
- Annotated methods, overloads, generic bridges, or compiler-generated bytecode do not match unintentionally.
- Behavior of **post-weaving** classes/JARs matches the deployed artifact.
- Under concurrency, sampling, exporting, and logging, no deadlock, recursion, or budget-breaking overhead occurs.

## 8. Advanced pitfalls

### 8.1. Do not use `System.currentTimeMillis()` for very short durations

`currentTimeMillis()` is wall-clock time suited for calendar timestamps, whereas `nanoTime()` suits elapsed time. If both are needed, record timestamps and durations separately. Never compute latency by subtracting timestamps sent from two different machines without synchronized clocks and sufficient clock accuracy.

### 8.2. One external call can emit multiple samples

One request may traverse multiple methods and join points; other around advice may also record durations. Recursion, retries, and nested calls are not necessarily errors. To aggregate, use `traceId`/`spanId` or invocation IDs, and distinguish **exclusive time** (self time) from **inclusive time** (including child calls). The basic exercise measures inclusive elapsed time at the selected boundary.

### 8.3. Logging can trigger recursive calls

If a pointcut also matches loggers, serializers, metric exporters, or an object's `toString()`, timing advice can invoke itself recursively. Narrow the pointcut, exclude helpers, or use a clearly scoped reentrancy guard. A `ThreadLocal` guard must be cleared in `finally` and does not propagate automatically across async tasks.

### 8.4. Measuring time does not mean zero overhead

`System.nanoTime()` itself has cost, while building strings, capturing stack traces, synchronous logging, or exporting metrics can cost far more. Measurement itself can slow down the application. Evaluate overhead under realistic workloads, proper sampling, bounded collectors, and low-cardinality labels.

### 8.5. Exceptions from inner advice also fall inside outer measurement depending on nesting

If an inner advice throws **before the target runs**, outer timing advice still records a failure for the chain entry even though the business body never executed. Thus an “execution latency” metric must specify whether it measures **target body** or **interception chain**. Results also depend on whether the pointcut selects `call`, `execution`, or proxy calls.

### 8.6. Be careful with `InterruptedException`, cancellation, and deadlines

Never swallow `InterruptedException`. If advice catches exceptions to record outcomes, rethrow according to contract; if touching interrupt status, understand the API in use. On `CancellationException` or canceled futures, never convert cancellation into success. Timing code must never inadvertently alter timeout or cancellation policies.

### 8.7. Distinguish monitoring from benchmarking

One run measuring 120 ns does not mean the method always takes 120 ns. JIT warmup, tiered compilation, CPU scheduling, GC, caches, dead-code elimination, and contention make naive microbenchmarks misleading. Use dedicated benchmarking tools for accurate performance figures, and production observability to track latency across real workloads.

## 9. Sample problem-solving workflow

1. **Specify the target contract** including return type, throwable exceptions, expected call count, and `null` behavior.
2. **Pick clear join points**; never start with a system-wide wildcard.
3. **Capture the start timestamp right before forwarding**; avoid expensive logging or network I/O right before the timestamp if you want meaningful bounds.
4. **Invoke `proceed` or the target exactly once**; forward all arguments and preserve results.
5. **Track outcome:** normal return means success, exception means failure; never mark success before the target completes.
6. **Use `finally`** to compute elapsed time and record the sample, isolating metric recorder errors from business flow when semantics preservation is required.
7. **Test both success and failure**; specifically assert reference and exception identity.
8. **Test on the actual AOP engine** in build/runtime; do not treat the JDK proxy example as the only model.
9. **Interpret numbers in context**: synchronous vs. async, inclusive vs. exclusive, and whether other advice sit inside the measured span.

## 10. Self-assessment checklist

- [ ] Clearly defined the goal: measure duration **and** leave returns/exceptions unchanged.
- [ ] Used `System.nanoTime()` as an elapsed-time source, subtracting two readings properly.
- [ ] Advice/handler invokes the target exactly once in normal cases.
- [ ] Placed sample recording in `finally` for both return and throw paths.
- [ ] Recorded success/failure outcomes accurately; never reported success when the target threw.
- [ ] Did not swallow, retype, alter message, drop cause, or change identity of target exceptions.
- [ ] Did not convert `null` into another value or break primitive boxing/unboxing.
- [ ] When using JDK reflection, unwrapped `InvocationTargetException` at the right place.
- [ ] Handled recorder failures per a policy that preserves business contracts.
- [ ] Distinguished proxy interception from `execution` weaving and know where calls can bypass.
- [ ] Ran Java 17 code, checked stdout, and tested return, runtime exception, and checked exception branches.
- [ ] Defined the measurement scope within advice chains and for asynchronous returns.
- [ ] Excluded timing/logging helpers from the pointcut to prevent recursion; avoided high-cardinality metrics.

**Criterion for a correct timing aspect:** for every supported input and execution branch, if sample recording were removed, the caller would still receive **the exact same value or exact same exception**, and the target would never execute extra times because of timing.