# Measuring Call Counts, Latency, and Error Rates with Aspect-Oriented Programming (AOP)

## 1. Why Measure at Cross-Cutting Points?

When observing a program, three fundamental questions are:

1. **How many times has an operation been called?** Answered with counters (`call count`) and call rates (`calls per second`).
2. **How long does each operation take?** Answered with latency (`latency`), total duration, and duration distribution; where appropriate, also distinguish wall-clock elapsed time (`wall-clock elapsed time`) from CPU time.
3. **How many operations fail?** Answered with error counters and error rates using a clearly defined denominator.

These measurements typically apply across many methods or operations, making them a strong fit for **Aspect-Oriented Programming (AOP)**. An aspect centralizes observation logic in one place and applies it at multiple join points (`join point`), rather than scattering counter increments and clock checks throughout every business method body. Key concepts include:

- **Join point:** an execution point/moment where interception can occur, such as a method call or method execution; available join points depend on the AOP mechanism.
- **Pointcut:** a condition selecting which join points to measure.
- **Advice:** behavior running before, after, upon returning, upon throwing, or around a join point.
- **Around advice:** can start a measurement, let the target operation run, record the outcome, and return the original value or rethrow the error. It is well suited for observing both success and failure outcomes along the same code path.
- **Weaving / proxy / instrumentation:** mechanisms for attaching advice to the execution flow. Call interception scope can vary; verify which points are actually instrumented.

The goal is not merely to "print that a call happened", but to produce **meaningful, comparable measurements that do not alter the business contract**.

## 2. Defining Measurements Before Writing Advice

### 2.1 Call Count Differs from Completion Count

Suppose a request starts and must wait 10 seconds on I/O. During the wait, the system has received a call, yet no final outcome exists yet. Therefore, separate:

- `started_total`: number of operations entering the measurement point.
- `completed_total`: number of operations finished and recorded.
- `failed_total`: number of operations ending under the failure definition.
- `in_flight`: number of operations currently executing. Within the same measured target set and cumulative window, conceptually `in_flight ≈ started_total − completed_total`; account for non-atomic snapshots and cancellation policies.
- `duration_seconds` or `duration_nanos`: duration of each completed operation; use histograms or summary structures to view distributions.

If you claim "call count" while actually incrementing a counter in `finally`, that counter measures **completions**, not starts. Both are useful, but they must not be misnamed.

### 2.2 Error Rate Formula and Denominator

Within a predefined window:

`error_rate = failed / completed × 100%`

For example, with 240 finished operations and 12 classified as errors: the error rate is `12 / 240 × 100% = 5%`. If no operations completed (`completed = 0`), the error rate is **undefined**; displaying "N/A" or omitting the rate is more honest than pretending there is a 0% error rate.

The denominator must match the goal:

| Metric | Denominator / Unit | What It Reflects |
| --- | --- | --- |
| Attempt error rate (`attempt error rate`) | All completed attempts | Probability a single attempt fails, including retries |
| Logical operation error rate (`operation error rate`) | Finished logical requests | Probability the end user receives a failure after retry policies |
| Incoming request failure rate (`request failure rate`) | Requests reaching a terminal state in the window | Request service quality; requires status and timeout rules |
| Error throughput (`error throughput`) | Errors / second | Absolute error load; **different** from percentage error rate |
| Per-method rate | Completions of that specific method | Quality at an individual cross-cutting point |

If 1 request is tried up to three times, failing the first two and succeeding on the third, there are three attempts, two failed attempts, yet one logical task that ultimately succeeded. Mixing these measurement levels skews dashboards and alerts.

**The definition of "error" must be explicit:** an exception escaping the method, a result carrying a failure status, timeout, cancellation, a protocol status code, or a specific domain condition? For instance, a business code "not found" might be a valid response rather than a system error; conversely, a method returning a `Result.failure(...)` object is still an error even though it never threw an exception.

### 2.3 Measuring Duration with the Right Clock

When computing **an interval's length** within a single JVM, use `System.nanoTime()`:

~~~java
long startedAt = System.nanoTime();
try {
    return operation.run();
} finally {
    long elapsedNanos = System.nanoTime() - startedAt;
    recordDuration(elapsedNanos);
}
~~~

This is an **illustrative snippet**: `operation` and `recordDuration` must be supplied at the usage site. `nanoTime()` measures relative elapsed intervals, not absolute calendar timestamps. `System.currentTimeMillis()` is for wall-clock time and can jump when the system clock adjusts; do not subtract two calendar timestamps for elapsed measurements when stability is needed.

The `elapsed` interval in this example is **wall-clock elapsed time**: it includes time the thread spends waiting on locks, waiting on I/O, paused by the scheduler, or blocked. Do not call it "CPU time". The exact measured duration depends on start/end boundaries: just the method body, including proxy/advice, or the full lifecycle of an asynchronous task.

## 3. Where Advice Sits and What Gets Counted

For a synchronous operation, the per-method measurement pattern is:

~~~text
caller
  -> [AOP point: start]
       -> increment started
       -> capture nanoTime timestamp
       -> execute target operation exactly once
          -> succeeds OR throws exception
       -> record duration and outcome
       -> increment completed
     [advice end]
  -> caller receives exact result or error
~~~

`before` advice can count invocations but does not directly know the outcome. `after returning` advice covers only successful returns, whereas `after throwing` advice reveals exceptions. **Around advice combines both branches** and is useful when measuring a single duration across all exit paths.

Foundational rules:

- Execute target logic **exactly once** when measurement is purely observational. Re-invoking for telemetry can duplicate side effects.
- Return the exact value and type and preserve the original exception, without turning a business exception into a success value or a reflection wrapper (`InvocationTargetException`).
- Record abnormal exits as well; `finally` ensures duration is not missed when the operation throws.
- Avoid duplicate measurements across nested layers if the goal is counting logical requests once. One external call can traverse multiple join points; each measured join point maintains its own counter.
- Specify whether to measure calls to `Object.toString()`, `equals()`, getters, internal methods, or only the public API. Some proxy mechanisms only intercept calls passing through the proxy; internal self-calls directly on the object may bypass it.
- If an aspect invokes a metrics library that itself matches the same pointcut, infinite recursion can occur. Exclude instrumentation code or use a reentrancy guard when needed.

## 4. Java 17+ Example: Advice Measuring Calls, Duration, and Error Rate

This example uses a **JDK dynamic proxy** to represent around advice on interface methods. No external AOP library beyond the JDK is needed. Results are stored using `ConcurrentHashMap` and `LongAdder` to support multi-threaded updates. The program calls an operation successfully twice and intentionally triggers one error once.

**File `AopMetricsDemo.java`:**

~~~java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Locale;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

public class AopMetricsDemo {
    public interface Catalog {
        String lookup(String code);
    }

    public static final class CatalogImpl implements Catalog {
        @Override
        public String lookup(String code) {
            if ("missing".equals(code)) {
                throw new IllegalArgumentException("not found");
            }
            return code.toUpperCase(Locale.ROOT);
        }
    }

    public static final class Stats {
        private final LongAdder completed = new LongAdder();
        private final LongAdder errors = new LongAdder();
        private final LongAdder durationNanos = new LongAdder();

        void record(long duration, boolean failed) {
            durationNanos.add(Math.max(0L, duration));
            if (failed) {
                errors.increment();
            }
            completed.increment();
        }

        long completed() {
            return completed.sum();
        }

        long errors() {
            return errors.sum();
        }

        double errorRatePercent() {
            long count = completed();
            return count == 0 ? Double.NaN : errors() * 100.0 / count;
        }

        double averageMillis() {
            long count = completed();
            return count == 0 ? Double.NaN
                : durationNanos.sum() / 1_000_000.0 / count;
        }
    }

    public static final class MetricsAdvice implements InvocationHandler {
        private final Object target;
        private final ConcurrentHashMap<String, Stats> registry;

        MetricsAdvice(Object target, ConcurrentHashMap<String, Stats> registry) {
            this.target = target;
            this.registry = registry;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            // Do not count Object methods as business operations.
            if (method.getDeclaringClass() == Object.class) {
                try {
                    return method.invoke(target, args);
                } catch (InvocationTargetException ex) {
                    throw ex.getCause();
                }
            }

            String key = method.toGenericString();
            Stats stats = registry.computeIfAbsent(key, ignored -> new Stats());

            long startedAt = System.nanoTime();
            boolean failed = true;
            try {
                Object result = method.invoke(target, args);
                failed = false;
                return result;
            } catch (InvocationTargetException ex) {
                // Reflection wraps errors; surface the exact original error to the caller.
                throw ex.getCause();
            } finally {
                stats.record(System.nanoTime() - startedAt, failed);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        ConcurrentHashMap<String, Stats> registry = new ConcurrentHashMap<>();

        Catalog service = (Catalog) Proxy.newProxyInstance(
            Catalog.class.getClassLoader(),
            new Class<?>[] { Catalog.class },
            new MetricsAdvice(new CatalogImpl(), registry)
        );

        System.out.println(service.lookup("a1"));
        try {
            service.lookup("missing");
        } catch (IllegalArgumentException ex) {
            System.out.println("error=" + ex.getMessage());
        }
        System.out.println(service.lookup("b2"));

        String key = Catalog.class
            .getMethod("lookup", String.class)
            .toGenericString();
        Stats snapshot = registry.get(key);

        System.out.printf(
            Locale.ROOT,
            "completed=%d errors=%d errorRate=%.1f%%%n",
            snapshot.completed(),
            snapshot.errors(),
            snapshot.errorRatePercent()
        );
        // snapshot.averageMillis() can be read to inspect average latency.
    }
}
~~~

Run with JDK 17 or newer:

~~~bash
javac AopMetricsDemo.java
java AopMetricsDemo
~~~

**Deterministic stdout in the single-threaded example:**

~~~text
A1
error=not found
B2
completed=3 errors=1 errorRate=33.3%
~~~

Why are the numbers right?

- All three `lookup` calls through the proxy execute `method.invoke(target, args)` exactly once.
- One call throws `IllegalArgumentException` from the target; `InvocationTargetException` is just Java Reflection's wrapper and is unwrapped via `getCause()` so the caller receives the original error.
- `finally` records duration and status on both the normal and error branches. `completed = 3`, `errors = 1`, so `errorRate = 1/3 × 100 ≈ 33.3%`.
- `durationNanos` is measured, though timing depends on CPU, scheduler, and machine load; **there is no fixed millisecond value** to include in stdout. `averageMillis()` computes the mean across completed calls.
- `method.toGenericString()` is used as the key per method signature; this avoids accidentally merging overloads with the same name in the example.

**Limitations of the example:** This attaches advice via a dynamic proxy on an interface; it only measures calls **going through the proxy**. It does not automatically intercept direct calls on `CatalogImpl` or internal calls bypassing the proxy. It measures **synchronous call time**; if a method merely returns a `Future`/`CompletionStage` or an event source, that duration is only the time to create and return the async handle. In larger applications, telemetry failure policies, tagging, histograms, and cross-cutting configuration are also needed.

### Note on Multi-Threaded Counters

`LongAdder` is well suited when multiple threads concurrently increment counters, yet `sum()` **is not an atomic snapshot** across all counters. A reader may observe `errors` and `completed` at slightly different moments; rates computed under live traffic are point-in-time approximations. Do not use transient skew between counters to conclude the system violated an invariant. If exact financial transaction totals are required, use a more consistent event/ledger source rather than treating a metrics scrape as accounting data.

Likewise, three direct calls in the demo do not define a call rate. Computing `calls/second` requires a measurement time window or calculating `rate` from counter deltas across consecutive samples.

## 5. When Metrics Are Measured on Asynchronous Tasks

Around advice directly on a method does not necessarily observe when the operation actually completes.

### 5.1 With `CompletionStage` / `CompletableFuture`

Suppose `fetch()` returns `CompletionStage<Result>`. The call might merely create the stage and return immediately. Counting "success" upon returning the stage would be wrong if the stage later completes exceptionally.

A sound observation design:

1. When the call creates the task, record `started` and the start timestamp.
2. When the stage completes, record the outcome, end-to-end latency, and `completed` **once**.
3. If the stage completes exceptionally, classify the error by **root cause and business policy**, avoiding counting `CompletionException` merely as a generic error code.
4. If the stage is cancelled, define a separate `cancelled` state and explicitly decide whether it counts toward `failed`.
5. Prevent telemetry callbacks from throwing exceptions that affect the outcome observed by the caller.

**Conceptual code**, illustrating a variant of advice for stages (not a standalone program):

~~~java
long startedAt = System.nanoTime();
CompletionStage<Result> stage = proceedAndGetStage();

stage.whenComplete((result, error) -> {
    long elapsed = System.nanoTime() - startedAt;
    try {
        telemetry.recordCompletion(elapsed, error);
    } catch (RuntimeException telemetryError) {
        // Record via an appropriate fallback channel; do not alter the original result.
    }
});
return stage;
~~~

`proceedAndGetStage()`, `Result`, and `telemetry` are hypothetical application components. Ignoring the dependent stage returned by `whenComplete` ensures the caller receives **the original stage**, while the callback remains registered to observe. Specific telemetry error handling must match policy: instrumentation errors must not propagate to the completing thread or mutate business state.

A subtle point: `whenComplete` may run on the thread completing the stage, and sometimes runs immediately if the stage is already done. Do not perform heavy blocking I/O, massive logging, or expensive histogram processing inside this callback.

### 5.2 With Multi-Element Event Streams

A publisher can accept multiple subscribers, emit multiple `onNext` signals, encounter `onError` or `onComplete`, and receive `cancel`. Choose the **unit of measurement**:

| Unit | Start | End | What Can Be Measured |
| --- | --- | --- | --- |
| Event source creation | Call to method returning publisher | Method return | Cost of constructing the source, not stream runtime |
| A subscription | `subscribe` / `onSubscribe` per measurement contract | `onComplete`, `onError`, or cancellation per policy | Subscription lifecycle duration; terminal/error/cancel counts |
| An event | Event emitted or `onNext` callback starts | Processing callback finishes, or business ack | Delivery/receive rate and per-element processing time |
| A logical request spanning sources | Request ID starts | Final outcome reached for request | End-to-end latency and final status seen by user |

**Backpressure** must be preserved: observational advice must not artificially increase `request(n)`, attach extra subscribers just to count, or maintain unbounded buffers. The number of events received on a subscription does not equal the initial API call count. With a source subscribed three times, result counts can differ depending on whether the source is hot/cold and subscription side effects.

### 5.3 Synchronous and Asynchronous Use Two Different "Durations"

An async API may need two histograms: `submit_latency` (time to create/return the stage or publisher) and `completion_latency` (time until final outcome). Giving them the same name without distinction mixes incompatible quantities on dashboards. For timed-out operations, latency should carry the timeout status and explicitly state which start and end markers were used.

## 6. Averages, Percentiles, and Histograms: Reading Latency Properly

Given completed durations `d1, d2, ..., dn`:

- **Total duration:** `sum(d_i)`, useful for computing the mean over the exact set.
- **Mean (average):** `sum(d_i) / n` if `n > 0`. Easily skewed upward by a few very slow calls.
- **Min/max:** show extremes but conceal the overall distribution.
- **p50:** 50th percentile; half of observations have latency at or below this value per the chosen estimation convention.
- **p95/p99:** upper percentiles; represent the experience of slower calls. Results are **estimates** when using histograms/approximations.

For example, take ten measurements (ms): `1, 1, 2, 2, 2, 3, 3, 4, 5, 100`. The mean is `12.3 ms` even though the first nine calls are at most 5 ms. Thus "average 12.3 ms" hides the 100 ms tail. Track histograms and percentiles aligned with service quality goals.

In high-load systems, do not retain every sample indefinitely. Use histograms with buckets chosen around SLOs or bounded-memory distribution sketches. When aggregating across multiple instances:

- Total `calls`, `errors`, and total duration can be summed once units, labels, and windows are normalized.
- **Do not take a simple average of per-instance averages** if traffic differs; use a weighted average by completion count.
- **Do not compute fleet-wide p99 by averaging per-instance p99s**. Merge histograms or distribution summaries whose algorithms support merging with identical bucket definitions.
- Any before/after comparison requires the same operation type, status set, error definition, time unit, and window length.

## 7. Designing Metric Keys, Labels, and Time Windows

A metric typically consists of: **name + fixed label set + value**. Conceptual example:

~~~text
operation_completed_total{operation="catalog.lookup",outcome="success"} 920
operation_completed_total{operation="catalog.lookup",outcome="error"} 30
operation_duration_seconds_count{operation="catalog.lookup"} 950
operation_duration_seconds_sum{operation="catalog.lookup"} 12.4
~~~

This is an **example metric data structure**, not stdout from `AopMetricsDemo`. A total of 950 completions and 30 errors yields roughly a `3.16%` error rate on this dataset. A total duration of 12.4 seconds over 950 calls yields an average of about `13.05 ms`; if total duration only included successful calls, the denominator would also have to change for consistency.

### Labels to Include and Avoid

**Include:** fixed operation name, normalized endpoint group, finite error category, runtime environment, success/failure status.

**Be cautious with or avoid:** request IDs, emails, user IDs, URLs with tokens, dynamic SQL strings, free-form inputs, full stack traces, random filenames. Each distinct label value creates another time series and can cause **cardinality explosion**, increasing memory and storage costs. Identifiers and sensitive data also pose security risks. Use access-controlled logs/traces for per-request details, while metrics should aggregate across low-cardinality categories.

### Cumulative Counters and Windowed Rates

A counter usually increases monotonically from process startup. **Calls in the last 5 minutes** is the counter delta over a 5-minute window, accounting for process-restart resets; **5-minute error rate** is computed as the delta of `failed_total` divided by the delta of `completed_total` over the same window and label set.

Do not divide lifetime `failed_total / completed_total` to represent "health over the last 5 minutes": historical errors can mask recent incidents, or long histories can delay detection. Too short a window introduces noise under low traffic; too long a window reacts slowly. Alerts often need both **error rate and minimum sample count** to avoid overreacting when a single request fails.

## 8. Advanced AOP Pitfalls That Distort Metrics

| Pitfall | Example | Fix |
| --- | --- | --- |
| Overly broad pointcut | Instrumenting the collector so it intercepts itself | Exclude instrumentation code and scope to target APIs |
| Intercepting multiple layers | One request crosses API, service, repository, yielding three counts | Name metrics by layer; define request-level separately |
| Calling target twice | Advice accidentally invokes `proceed()` a second time | Execute exactly once for pure measurement advice |
| Missing the error branch | Only updating metrics on normal `return` | Cover both normal returns and thrown errors; record in `finally` |
| Wrapping in a new exception | Caller sees an unexpected exception type | Preserve original error and stack/causal chain |
| Telemetry throws errors | Registry fails and throws straight out of `finally` | Have clear fallbacks; isolate observation errors per policy |
| Async return values | Incrementing success immediately upon receiving an unfinished future | Attach lifecycle callbacks and define terminal states |
| Multiple threads | Concurrent `count++` loses updates | Use atomics/adders and consistent snapshots as needed |
| Wrong clock | Subtracting wall-clock timestamps for elapsed time | Use `nanoTime()` for elapsed intervals |
| Mixing units | Some places record nanoseconds, others milliseconds in one metric | Standardize names and units (e.g., seconds for exported duration) |
| Overly granular labels | Metric keyed by user ID or full URL | Use low-cardinality categorical labels |
| Retries and caches | Retries inflate attempts; caches skip DB calls | Separate logical operations, attempts, and cache hits |
| Unaccounted sampling | Sampling 1/100 traces but presenting as true total count | Count exact counters when possible; state sample rate and error bounds |
| Measurement causing load | Synchronous I/O logging on every call | Batch/aggregate telemetry within limits, measure real overhead |

### Overhead and the Observer Effect

AOP is not free: pointcut matching, proxies, `nanoTime` calls, metric table updates, label allocation, stack trace capture, and external exports all consume CPU and memory. If the target operation takes only microseconds, advice cost can dominate results. When measuring:

1. Avoid allocating objects or formatting strings per call when only counting is needed.
2. Call `nanoTime()` at least twice; do not perform synchronous logging under hot locks.
3. Avoid performing heavy telemetry work **inside the measured interval** alongside duration capture if the target is business execution time. In the example, `Stats` is looked up before the start mark and recorded after the end mark.
4. Weigh the number of instrumented methods, proxy startup cost, and required accuracy. For ultra-short operations, benchmark with and without advice to know the overhead.
5. For high-reliability requirements, decide whether telemetry failures fail-open or fail-closed; normally observation should not change business results, but the choice must follow explicit policy.

Proxy latency measurements can also be affected by JIT warm-up, GC, contention, CPU throttling, and load state. A few demo runs do not prove production performance characteristics.

## 9. Testing Advice and Metric Correctness

### Unit Testing

Create an operation returning a fixed result and an operation throwing a deterministic exception, then verify:

- Each target operation is invoked exactly once, with original return value and exception preserved.
- `completed` increments once per finish; `failed` increments strictly on endings defined as errors.
- Zero invocations: error rate is undefined (`NaN` or N/A), never divide by zero.
- Non-negative duration per storage representation and consistent units; with a replaceable clock in test design, assert exact durations rather than relying on `Thread.sleep`.
- Calls bypassing the proxy do not accidentally enter metrics; `Object` methods are handled intentionally.
- With overloaded/distinct operations, metric keys do not accidentally merge two distinct datasets.

### Concurrency and Load Testing

Invoke the same pointcut concurrently from multiple threads to catch lost updates, registry contention, and overhead impact. If each thread executes `m` operations across `t` threads, after **all threads finish and all metric writes settle**, expected `completed` is `m × t` (excluding configured exclusions). While threads are running, snapshots across separate counters may momentarily diverge; tests should assert final invariants only after all updates have completed.

### Asynchronous Lifecycle Testing

Verify successful completion, exceptional completion, cancellation, timeout, incomplete tasks, immediate completion, and callback races. The goal is for one logical operation to yield exactly one terminal outcome, without incrementing success upon returning a stage and without dropping duration for counted completions. With streaming, test cancellation and error per subscription rather than assuming one publisher creation equals a single subscriber.

### Post-Deployment Metric Quality Verification

Compare AOP counters against transaction/trace counts at an appropriate boundary, analyzing discrepancies from sampling, retries, caches, and pointcuts. Inspect dashboards over time intervals: is a near-0% error rate at high load genuine, do low-traffic intervals mislead, are p95/p99 mixing operation types, and do histograms have sufficient resolution at SLO thresholds? Configure alerts on uniform metrics annotated with units and denominator definitions.

## 10. Summary of Key Takeaways

- **Started count**, **completed count**, and **failed count** are three distinct counters; compute error rates only when denominator, window, and classification rules are explicit.
- **Around advice** measures synchronous operations with `nanoTime()` before/after, forwarding original results and exceptions. `finally` ensures thrown exceptions are recorded.
- For **asynchronous** flows, returning a stage/publisher is not completion; attach measurements to completion, subscription, or event lifecycles depending on the target unit.
- **Average latency** does not reveal tail behavior; use histograms and p95/p99 when analyzing slow operations.
- **Observation must have controlled cost and scope:** avoid overly broad pointcuts, double counting, non-thread-safe counters, unbounded labels, and telemetry that alters business behavior.

A well-built measurement aspect has **clear metric definitions**, **appropriate execution-point placement**, and **preserves the semantics of the observed program**.