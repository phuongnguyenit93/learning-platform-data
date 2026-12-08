# Timing with a Start Timestamp and a Cleanup Block

## 1. Purpose of timing in around advice

In Aspect-Oriented Programming (AOP), an **around advice** wraps a join point selected by a pointcut. It can run work before transferring control to the original operation, invoke the original operation via **`proceed`** or an equivalent forwarding function, and run work when the operation finishes. The classic timing pattern is:

> **Capture a start mark before forwarding, invoke the operation to measure, and compute elapsed time inside a cleanup block guaranteed to run upon leaving the scope.**

In Java, we typically use `System.nanoTime()` to measure **elapsed time**, combined with `try/finally` to record both normal-return cases and exception-throwing cases.

In this lesson, **the start timestamp** is the reading captured before calling `proceed`; **the cleanup block** is the `finally` enclosing that call. The word "cleanup" does not strictly require closing a file or connection: in the example, it is where we **finalize the measurement and update metrics** right before exiting the around advice scope.

For instance, a `checkout()` method may succeed on one call yet throw `IllegalArgumentException` on another. Measuring only on the success branch omits data from failed cases — sometimes the exact slow cases needing investigation. Placing the elapsed calculation inside `finally` observes both branches **without forcing us to catch and swallow business exceptions**.

## 2. Core control flow

Conceptual diagram:

~~~text
Caller
  |
  v
[Join point matches pointcut]
  |
  v
[Around advice]
  |
  +-- start = monotonicNow()
  |
  +-- try -------------------------+
  |      |                         |
  |      v                         |
  |    proceed()                  |
  |      |                         |
  |      +--> normal return -------+
  |      |                         |
  |      +--> exception -----------+
  |                                |
  +-- finally ---------------------+
         |
         +-- end = monotonicNow()
         +-- elapsed = end - start
         +-- record(elapsed)
  |
  v
Caller receives result or exception
~~~

With `try/finally`, code inside `finally` runs when the `try` path **exits scope under normal Java execution rules**. It runs when `proceed` returns normally or throws an exception, even if the `try` branch executes `return`. However:

- `finally` is not an absolute guarantee if the process is forcibly killed, the JVM halts abnormally, or the advice scope was never entered.
- If code inside `finally` itself throws another exception, that exception **can replace the original error** or prevent the caller from receiving an already computed result.
- If the pointcut does not match or a call path bypasses proxy/weaving, no advice triggers and the advice's `finally` block does not run either.
- If around advice intentionally **does not call `proceed`**, the measurement may reflect the fallback/cache/rejection path inside the advice rather than original business duration.
- If `proceed` is called multiple times for retries, duration may mean the whole retry chain or each individual attempt, depending on placement.

Therefore, beyond writing `try/finally` correctly, the designer must define **the exact scope being measured**.

## 3. How does `System.nanoTime()` differ from `System.currentTimeMillis()`?

Java provides several time-related APIs, not all meant for measuring elapsed time.

| API | Meaning | What measurement is it for? |
| --- | --- | --- |
| `System.nanoTime()` | Nanosecond-resolution timer counter with an arbitrary origin | **Measuring intervals** between two readings in the same process |
| `System.currentTimeMillis()` | Wall-clock/epoch timestamp in milliseconds | Recording real-world timestamps, correlating with external systems |
| `Instant.now()` | Timestamp object on the real-time clock | Auditing wall-clock times, calendar-meaningful data |
| `Duration` | Represents a time span with explicit units | Storing, displaying, and computing determined durations |

**Why prefer `nanoTime`?** Duration measurement needs **the difference between two marks** from the same monotonic interval clock. Wall clocks can jump due to time synchronization or system configuration changes, making calendar-time differences non-ideal for latency measurement.

Calculation:

~~~java
long started = System.nanoTime();
try {
    return operation();
} finally {
    long elapsedNanos = System.nanoTime() - started;
    recordElapsed(elapsedNanos);
}
~~~

This is an **illustrative snippet**, not standalone because `operation()` and `recordElapsed()` are placeholder names. A complete runnable Java snippet appears in a later section.

Notes:

1. **Nanosecond units do not mean one-nanosecond real-world accuracy.** Resolution and jitter depend on the JVM, OS, hardware counters, and system load.
2. Absolute values of `nanoTime()` **have no calendar meaning** and may be negative due to an arbitrary origin. Only `end - start` within the same clock matters.
3. Never read `nanoTime()` and interpret it as nanoseconds since Unix epoch. To log when a call started in wall-clock time, record a separate timestamp.
4. For practical intervals shorter than `long` subtraction overflow (roughly 292 years), standard subtraction works properly. Do not persist start marks across processes assuming they share the same `nanoTime` origin.
5. To display milliseconds, convert **after taking the difference**: `TimeUnit.NANOSECONDS.toMillis(elapsedNanos)`. Rounding can cause many fast calls to show `0 ms`.
6. Measuring on a real execution path has variance. **Never claim** a single run's measurement is an exact constant or always identical across runs.

## 4. Using `try/finally` to preserve both exit paths

Pattern worth remembering:

~~~java
long started = System.nanoTime();
try {
    return proceed();
} finally {
    long elapsed = System.nanoTime() - started;
    metrics.record(elapsed);
}
~~~

In Java semantics:

- If `proceed()` returns a normal value, `finally` runs **before the caller receives** the `return` value from the wrapper; then the value is forwarded.
- If `proceed()` throws an exception, `finally` still runs during stack unwinding; if `finally` creates no other exception, the original exception keeps propagating.
- If the wrapper must support `void` methods or `null` values, the adapter/engine must honor the return-type contract; never force every result into `String`.
- If `metrics.record(...)` is slow or fails, it can alter the latency and outcome seen by the caller. **`finally` only guarantees where code runs; it does not make metrics code safe by itself.**

In a measurement-only advice, **returning the original result unchanged and rethrowing the original exception unchanged** is a solid design invariant. There is no need to `catch (Throwable)` around the whole target just to measure elapsed time; `finally` suffices to finalize timing on both branches. Add `catch` only when there is a published error-classification or translation policy.

## 5. What exactly is included in the measured duration?

The elapsed span equals:

\[
\Delta t = t_{\mathrm{end}} - t_{\mathrm{start}}
\]

If started right before `proceed` and ended right after `proceed` leaves scope:

- Includes execution time of the original operation **plus all inner advice layers** inside the measurement boundary.
- Can include lock wait time, I/O, scheduling delay, garbage collection, or synchronous tasks performed by the operation.
- Does not measure **CPU time** separately. Elapsed/wall-clock duration can be large even when the thread spends most of the time waiting.
- Does not necessarily include logic running **before measurement started** or **after `end` was computed**, including emitting the metric if `end` is captured before recording.
- Does not automatically include asynchronous work continuing after the method returned a Future or scheduled a task.

Example:

~~~text
Around outer metric: start
  Audit before
    Authorization check
      Business performs I/O
    Authorization after
  Audit after
Around outer metric: end
Send metric
~~~

If `outer metric` wraps the entire chain, the measurement includes audit, permission checks, and inner business logic. To measure **only business execution time after authorization**, choose a different boundary or precedence. Never name a metric `business_duration` when it actually measures a whole wrapper stack.

### 5.1. Overhead introduced by metrics themselves

Usually, authors capture `end` **before calling the metrics sink** to avoid adding metric emission into the measured operation's duration. That does not mean metrics are free: if the sink runs synchronously on the same call, the caller still waits for the sink to finish. When evaluating **end-to-end caller latency**, measure at an outer boundary or use an independent measurement covering overhead too.

### 5.2. Nested join points and double-counting

If `checkout()` calls `reserve()` and both match the pointcut:

~~~text
measure(checkout)
  checkout
    measure(reserve)
      reserve
~~~

We get two measurements. `checkout` duration may **include** `reserve` duration. Summing both and calling the total "CPU time" or "non-overlapping total latency" causes **double-counting**. Distinguish inclusive duration from exclusive duration or analyze via parent-child trace/spans.

### 5.3. Retries and timing per attempt

If retry advice sits inside a stopwatch:

~~~text
Stopwatch
  Retry
    attempt 1 -> failed
    attempt 2 -> success
~~~

`Stopwatch` reports the time of **both attempts plus wait intervals**. If the stopwatch sits inside retry, each attempt gets its own measurement. Both are valid when clearly named `request_duration` and `attempt_duration`. When timing retries, never let measurement accidentally change how many times `proceed` is called.

## 6. Java 17+ example: timing around advice with `finally`

This standalone example uses a **JDK dynamic proxy** to simulate an around advice around `buy(int)`; `health()` sits outside the selector and is not measured. `CheckoutCore` holds business logic, `StopwatchAdvice` solely wraps and records time, and `Metrics` is the dedicated sink.

To make output **deterministically verifiable**, the program uses a **fake monotonic clock** returning `0, 100, 200, ...` in sequence. In real deployments, pass `System::nanoTime` instead of the fake clock. The `100ns` values in the output are **purely simulated measurements for testing**, not a claim that real code always takes 100 nanoseconds.

Create the file `AroundTimingDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.function.LongSupplier;

public final class AroundTimingDemo {
    interface Checkout {
        String buy(int quantity);
        String health();
    }

    static final class CheckoutCore implements Checkout {
        private int successes;

        @Override
        public String buy(int quantity) {
            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity must be positive");
            }
            successes++;
            System.out.println("BUSINESS buy " + quantity);
            return "order:" + quantity;
        }

        @Override
        public String health() {
            return "READY";
        }

        int successes() {
            return successes;
        }
    }

    @FunctionalInterface
    interface Proceeding {
        Object proceed() throws Throwable;
    }

    static final class Metrics {
        boolean unavailable;

        void record(String operation, long elapsedNanos) {
            if (unavailable) {
                throw new IllegalStateException("sink unavailable");
            }
            System.out.println("METRIC " + operation + " " + elapsedNanos + "ns");
        }
    }

    static final class StopwatchAdvice {
        private final LongSupplier clock;
        private final Metrics metrics;

        StopwatchAdvice(LongSupplier clock, Metrics metrics) {
            this.clock = clock;
            this.metrics = metrics;
        }

        Object around(String operation, Proceeding next) throws Throwable {
            long started = clock.getAsLong();
            try {
                return next.proceed();
            } finally {
                long elapsed = clock.getAsLong() - started;
                try {
                    metrics.record(operation, elapsed);
                } catch (RuntimeException sinkFailure) {
                    System.out.println("METRIC_ERROR " + operation + " "
                            + sinkFailure.getClass().getSimpleName());
                }
            }
        }
    }

    static Object targetCall(Checkout target, Method method, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapper) {
            throw wrapper.getCause();
        }
    }

    static Checkout instrument(Checkout target, StopwatchAdvice timer) {
        return (Checkout) Proxy.newProxyInstance(
                Checkout.class.getClassLoader(),
                new Class<?>[] { Checkout.class },
                (proxy, method, args) -> {
                    if (!method.getName().equals("buy")) {
                        return targetCall(target, method, args);
                    }
                    return timer.around("buy",
                            () -> targetCall(target, method, args));
                });
    }

    public static void main(String[] args) {
        // Fake monotonic clock: 0, 100, 200, ... for stable demo output.
        final long[] ticks = {0L};
        LongSupplier fakeClock = () -> {
            long now = ticks[0];
            ticks[0] += 100L;
            return now;
        };
        Metrics metrics = new Metrics();
        CheckoutCore core = new CheckoutCore();
        Checkout api = instrument(core, new StopwatchAdvice(fakeClock, metrics));

        System.out.println("STATUS " + api.health());
        System.out.println("RESULT " + api.buy(2));
        try {
            api.buy(0);
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER " + error.getMessage());
        }
        metrics.unavailable = true;
        System.out.println("RESULT " + api.buy(3));
        try {
            api.buy(-1);
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER " + error.getMessage());
        }
        System.out.println("BUSINESS_SUCCESSES " + core.successes());
    }
}
~~~

Compile and run on JDK 17 or newer:

~~~bash
javac --release 17 -encoding UTF-8 AroundTimingDemo.java
java AroundTimingDemo
~~~

Verified output:

~~~text
STATUS READY
BUSINESS buy 2
METRIC buy 100ns
RESULT order:2
METRIC buy 100ns
CALLER quantity must be positive
BUSINESS buy 3
METRIC_ERROR buy IllegalStateException
RESULT order:3
METRIC_ERROR buy IllegalStateException
CALLER quantity must be positive
BUSINESS_SUCCESSES 2
~~~

### 6.1. Analyzing the three measurement branches

**Success branch, working sink:** `buy(2)` returns `"order:2"`, `finally` reads two fake marks `100ns` apart, the sink records the metric, and the caller receives the original result. No return transformation occurs.

**Target-throws branch, working sink:** `buy(0)` throws `IllegalArgumentException` before printing `BUSINESS buy`. `finally` still runs and logs `METRIC buy 100ns`. The caller receives the business error message. Advice does not turn a failure into "success."

**Failing sink branch, target succeeds or fails:** after `metrics.unavailable=true`, the `buy(3)` and `buy(-1)` calls cause the sink itself to throw `IllegalStateException`. The example catches **specifically `RuntimeException` from the sink** and prints `METRIC_ERROR`, preventing it from masking `"order:3"` or `IllegalArgumentException` from the target. This is a **fail-open choice specific to the metrics sink** in the example, not a mandatory policy for every system. If metrics are mandatory obligations, fail-closed or other guarantees may be required.

`BUSINESS_SUCCESSES 2` shows only two valid-quantity purchases succeeded. **Four measurements were attempted**, yet the last two hit sink failures so no normal metric appeared. Never treat `finally` execution count as "successful transactions."

### 6.2. Contract and limitations of the program

- `fakeClock` is implemented with a `long[]` array for predictable stdout. It is **not thread-safe** and not a production timer. In real applications, instantiate `new StopwatchAdvice(System::nanoTime, metrics)` and replace the sink with a proper metrics backend.
- `targetCall()` uses `Method.invoke()` and unwraps `InvocationTargetException` to forward the original exception. Without unwrapping, reflection wrapping can distort the error type seen by callers.
- `Method.getName().equals("buy")` is only a simulated pointcut. If an interface has multiple `buy` overloads, select by full signature.
- The proxy intercepts only calls **through the `api` object**. Direct calls to `core` or self-invocation bypass this proxy.
- `catch (RuntimeException)` around `metrics.record` handles only infrastructure errors per demo policy. Do not use a broad `catch (Throwable)` to swallow severe `Error`s in real systems. Even error reporting inside `catch` can fail; stronger fail-open guarantees require an independent, tested observability strategy.
- The `operation` label is a fixed `"buy"` string, avoiding putting user/order identifiers into metric labels that blow up cardinality and leak data.

## 7. Where to place the start mark properly?

A common bug is capturing the start mark **after calling `proceed`**:

~~~java
Object result = next.proceed();
long started = System.nanoTime(); // Wrong if aiming to time proceed()
~~~

Here the measurement never includes the operation that just ran. Another bug is setting `started` inside a conditional branch not taken by all paths, then reading an improperly initialized variable.

Consistent pattern:

~~~text
start = clock.now()
try:
    result = proceed()
    return result
finally:
    elapsed = clock.now() - start
    recordSafely(elapsed)
~~~

This is **pseudocode**, not Java syntax. Rule: capture the start mark right before the work region to time; finalize the end mark right after that region inside `finally`. If pre-processing before `proceed` must also be timed, move `start` before pre-processing; to time only the target, place `start` right next to forwarding.

### 7.1. Per-invocation state

`started` must be a **local variable of a single advice invocation** or managed with equivalent scoping. Never store `startTime` in a shared advice field across threads because call B can overwrite call A's mark.

Software timing concurrent calls must keep a pair of marks for **each execution**, and the metrics sink must support concurrent updates.

### 7.2. Nested and recursive calls

Each entry into around advice should have its own start mark. For example, if `factorial(5)` calls `factorial(4)` and deeper levels, and all are intercepted, you collect multiple duration observations. Do not use a `static started` variable or global counter as a single mark because nested calls will overwrite each other.

### 7.3. When around intentionally skips `proceed`

On a cache hit, advice may return a result without calling the target. If the clock starts before the cache check and ends in `finally`, the measurement remains valid **for the call wrapper**, though not as "target execution time." When aiming for cache metrics, separate `cache_lookup_duration` from `business_execution_duration` per actual scope.

## 8. When `finally` itself throws: preserving the exception contract

Consider:

~~~java
long start = System.nanoTime();
try {
    return next.proceed();
} finally {
    metrics.record(System.nanoTime() - start); // may throw exception
}
~~~

This is a non-standalone illustrative Java snippet (`next` and `metrics` missing). If `next.proceed()` throws `IllegalArgumentException` and `metrics.record(...)` then throws `IllegalStateException`, the caller may receive the **metrics exception** instead of the original business error. That breaks observability and complicates debugging.

The design must state a policy:

| Metrics error policy | Approach | Consequences to accept |
| --- | --- | --- |
| **Fail-open** | Handle anticipated sink errors; report via separate channel; return/rethrow as before | Measurement gaps possible; needs health monitoring |
| **Fail-closed** | Let measurement errors affect the call when obligation is mandatory | Business availability depends on observability infra |
| **Buffered/async sink** | Push observations to bounded queue/buffer with backpressure policy | Must decide sample drops, flushing, and lifecycle; not automatically durable |

A typical metrics system prefers minimizing impact on business logic, yet **not all observational data is optional**; mandatory audits may demand different guarantees. This is an architectural decision, never to be hidden behind an unconditional `catch`.

If `clock.getAsLong()` itself fails before entering `try`, `finally` has not started so finalizing the metric cannot be guaranteed. Therefore, reading the clock must be lightweight with a stable contract. `System.nanoTime()` is generally suitable; fake clocks should be tested separately.

## 9. Measuring success and failure: elapsed time is not outcome

`finally` only guarantees the finalization point; it does not automatically supply a **business success** label. To classify:

- **Normal completion:** `proceed` returned normally, including returning `null`, `false`, or `Result.failure`.
- **Exceptional completion:** `proceed` threw an error out of the observed scope.
- **Business success/failure:** defined by domain rules, which may differ from the two categories above.
- **Cancellation/timeout:** depends on sync/async mechanism; may appear as exception, result status, or distinct completion.

Around advice can record `outcome=normal` when `proceed` returns normally and `outcome=exceptional` when it throws, then record duration in `finally`. Yet if the requirement is only elapsed time, avoid cramming all business classification rules into timing advice. Consider a dedicated classification advice or service with its own tests.

### 9.1. Do not let metric-recording errors become "business errors"

If the sink fails after the target succeeds, an outer wrapper sees an exception from the sink rather than the target. Distinguish error sources before computing business error rates; otherwise reliability numbers become skewed. The error-wrapping structure in the example deliberately catches sink exceptions separately to avoid this under a fail-open policy.

### 9.2. Do not treat every `finally` as one target run

With caching, authorization denials, or other around advice skipping `proceed`, the stopwatch's `finally` block still runs even though the target never executed. The wrapper's measurement count equals **join point entries through the wrapper**, not automatically business execution count.

## 10. Asynchronous code: measuring method return vs measuring task completion

Suppose:

~~~java
CompletableFuture<String> startWork() {
    return CompletableFuture.supplyAsync(() -> performWork());
}
~~~

This is a **non-standalone illustrative snippet**; `performWork()` is an application-supplied operation.

If around advice captures `start`, calls `proceed`, and finalizes `finally` immediately after `startWork()` returns `CompletableFuture`, the measurement is **time to create/return the Future**. The inner task may run for seconds later, fail, or be cancelled. `finally` having run **does not mean the entire task completed**.

To measure "task duration until completion," design an **end point** bound to the real completion event, such as using a callback or runtime instrumentation:

~~~java
long started = System.nanoTime();
CompletableFuture<String> future = startWork();
future.whenComplete((value, error) -> {
    long elapsed = System.nanoTime() - started;
    recordTaskDuration(elapsed, error);
});
~~~

This is an illustrative snippet, not standalone because `startWork` and `recordTaskDuration` are undefined. It measures the interval from task creation until the `future` stage completes, **not CPU time** of the task. The callback may run on a different thread; context state, cancellation, callback errors, and clock lifecycles must be accounted for.

Important: `whenComplete` in Java returns **a new stage**; ignoring that stage can make callback errors hard to observe. When instrumenting multiple Future layers, ensure attaching metrics does not alter API results, cancellation, or exceptions.

## 11. Fake clocks and testing measurements

Tests using `Thread.sleep(50)` and asserting duration is exactly `50ms` are highly flaky due to OS scheduling, CPU load, and JVM warmup. A better pattern is **injecting a clock source** or `LongSupplier` into the advice and having it return predetermined values.

Example from the runnable program:

~~~java
final long[] ticks = {0L};
LongSupplier fakeClock = () -> {
    long now = ticks[0];
    ticks[0] += 100L;
    return now;
};
~~~

The fake clock provides marks differing by `100` fake nanosecond units per `buy()` call. Whether `buy()` runs fast or slow in reality does not affect test assertions. It proves **the clock is read twice, subtracted in the right order, and recorded after `proceed` exits**, instead of accidentally measuring after the target already finished.

Notes:

- In this example, the fake clock is called sequentially and is **not thread-safe**. Concurrent tests need a synchronized or dedicated fake clock.
- A fake clock proves only **calculation logic and control paths**, not production performance.
- In real-clock tests, you may assert elapsed is **non-negative** within reasonable bounds, avoiding strict "must equal N nanoseconds" assertions for real clocks.
- Test success branches, exception branches, and failing-sink branches. A test measuring only normal returns does not prove `finally` is used properly.
- If recording histograms, verify measurement units and buckets. Confusing `ns` with `ms` skews numbers by a factor of one million.

## 12. Instrumentation cost and metrics side effects

Timing advice still carries overhead: reading the clock, pointcut matching, wrapper invocation, boxing, recording metrics, and possibly shipping events elsewhere. On join points invoked millions of times, small per-call overhead adds up noticeably.

Helpful practices:

1. **Restrict pointcuts**: do not time every trivial getter/helper if the goal is critical API latency.
2. **Use low-cost clock reads**: `System.nanoTime()` is vastly preferable to a network call for time.
3. **Capture end time before emitting metrics**: separate target duration from metric-export cost if that is the desired definition.
4. **Avoid full log lines per sample** at high volume; consider histograms, aggregated stats, or sampling as needed.
5. **Use clear metric names and units**, such as `operation_duration_seconds` or `elapsed_nanos` labels depending on the backend. If the backend expects seconds, convert nanoseconds to seconds accurately.
6. **Cap label cardinality**: normalized operation names suffice in most cases; never attach `orderId`, `userId`, or full parameterized URLs to labels.
7. **Clear sink failure and backpressure policies**: never let business calls hang indefinitely on an unresponsive metrics backend, unless application contracts explicitly require it.

### 12.1. Histograms, percentiles, and averages

One stopwatch execution produces **one duration sample**. Answering "p95 of checkout over 5 minutes" requires collecting properly scoped samples with suitable distributions/histograms. An average hides tail latency; percentiles computed incorrectly over pre-averaged data also mislead.

If multiple around layers exist, verify whether samples for the same call are recorded twice before statistical analysis. Attach outcome, operation, and path type using bounded label sets, avoiding unbounded dynamic labels.

### 12.2. Concurrency and shared timers

`long started` inside `around` is a local variable so each call gets its own mark. Never store `started` as a mutable field on a singleton advice: two threads will overwrite each other and produce wrong differences. If metrics use shared counters or histograms, the sink must be thread-safe by contract.

## 13. Scope of proxies, weaving, and measurement points

An AOP tool generally intercepts only the join points its model supports. With the JDK dynamic proxy in the example, only calls through the `Checkout` proxy interface are wrapped. Direct calls to `CheckoutCore` do not run `StopwatchAdvice`. Internal calls via `this.otherMethod()` can also bypass the proxy.

With other weaving mechanisms, the join point set may include method execution, constructors, or deeper points, **if the technology truly supports them** and the code falls within weaving scope. Never assume `private`, `final`, `static` methods, or external libraries are automatically instrumented.

Measurement definitions must specify **call join point** versus **execution join point**. A caller-side measurement may include dispatch/forwarding overhead differing from a measurement starting when the callee's method body executes.

If a pointcut selects multiple calls along the same call stack, nested timing can occur. If a call does not match, no observation appears: that may be correct pointcut behavior, not a timer bug.

## 14. Advice order: timing which part?

With three wrappers:

~~~text
Audit (outer)
  Timer (middle)
    Authorization (inner)
      Business
~~~

`Timer` in the middle includes `Authorization` and `Business`, excluding outer audit. Moving `Timer` outside includes audit too. Placing `Timer` after authorization means requests rejected before reaching `Timer` produce no observation.

With `Retry`, Timer placement decides whether metrics measure the entire request or each attempt. With cache, a Timer outside cache measures cache hits too; a Timer solely inside the miss branch may never see cache hits. **There is no single "always right" order for every policy.**

Publish explicitly:

- Name of the duration measured: caller-observed request, business execution, downstream I/O, cache lookup, or attempt.
- Start and end boundaries.
- Whether rejected/exceptional calls are timed.
- Whether `proceed` is timed when the target is skipped or repeated.
- At which layer outcomes are classified.
- Whether metric-recording cost is included in the measurement.

Multiple-advice ordering must never be guessed from file order or class names; rely on precedence contracts and weaving rules of the AOP technology in use.

## 15. Design and testing workflow

A brief yet rigorous process:

1. **Write the measurement goal:** "Elapsed time from before forwarding into `buy` until it returns/throws through the wrapper."
2. **Choose pointcut granularity:** restrict by join point kind, signature, and business scope; avoid matching wrong overloads.
3. **Decide Timer placement in the advice chain:** measure request, attempt, or business; document scope.
4. **Inject or pick a monotonic clock:** `System::nanoTime` is the practical choice for intra-process elapsed intervals.
5. **Capture mark before `proceed`, compute difference in `finally`:** never miss the exception branch.
6. **Preserve caller contracts:** do not alter results or mask target errors; define policy when the metrics sink fails.
7. **Use an appropriate sink:** accurate units, bounded labels, thread-safe, with overhead and backpressure policies.
8. **Test with a fake clock:** success, exception, pointcut bypass, sink failure, nested calls, multiple advice, retry, and async if applicable.
9. **Verify real instrumentation:** a unit test calling `around()` directly does not prove proxy/weaving applied properly.
10. **Measure production overhead:** compare latency/throughput with and without advice under representative load.

Suggested test matrix:

| Scenario | Measurement expectation | Business expectation |
| --- | --- | --- |
| `buy(2)` succeeds | One elapsed observation | Caller receives `"order:2"` |
| `buy(0)` throws | Duration still finalized in `finally` | Caller receives original `IllegalArgumentException` |
| `health()` does not match | No metric emitted | Runs normally |
| Metrics sink fails, target succeeds | Per example fail-open policy: separate sink error logged | Caller still receives result |
| Metrics sink fails, target throws | Sink error does not mask target error | Caller still receives original exception |
| Around cache hit skips target | May measure wrapper if matched | Do not assume target ran |
| Retry wrapped inside timer | Measures total across attempts if timer outside retry | Call count follows retry policy |
| Timer inside retry | Measures each attempt | Does not alter attempt count itself |
| Concurrent calls | Independent start marks per call | No cross-thread measurement mixing |
| Future returns pending | Measures time to return Future | Not equated with task completion |
| Direct target call bypassing proxy | No proxy metric expected | Target still runs per contract |

## 16. Common mistakes

- **Capturing `start` after `proceed`:** fails to measure the original operation's duration.
- **Recording duration only on normal return:** omits failing calls, skewing latency statistics.
- **Using a wall clock as an elapsed timer:** measurements can be distorted by system clock adjustments.
- **Reading `nanoTime` and treating it as a Unix timestamp:** fundamentally misunderstands its arbitrary origin.
- **Confusing nanoseconds with milliseconds:** misreports units.
- **Letting metrics code in `finally` throw and mask the original exception:** callers see the wrong failure cause.
- **Catching every `Throwable` and ignoring it:** hides fatal errors and loses incident visibility.
- **Storing start marks in a shared advice field:** race conditions under concurrent calls.
- **Summing parent and child durations and calling it non-overlapping total:** double-counting.
- **Ignoring retry and cache:** metric counts diverge from target execution counts.
- **Treating returned Future as completed task:** misses asynchronous latency and failures.
- **Placing Timer at the wrong layer:** accidentally includes audit or skips authorization denials.
- **Labeling metrics with unbounded data like user IDs:** high cardinality and potential data leaks.
- **Timing every tiny helper without checking overhead:** measurements get skewed by instrumentation itself.
- **Assuming pointcut definition is enough:** calls bypassing proxy/weaving are not automatically measured.

## 17. Self-check questions

**Question 1.** Why should duration recording sit in `finally` instead of right after the `proceed` statement?  
**Answer:** If `proceed` throws an exception, statements after it in the same branch are skipped. `finally` ensures duration is finalized when leaving scope across both normal paths.

**Question 2.** `System.nanoTime()` returns a large number. Can it be converted directly into a calendar date/time?  
**Answer:** No. Its origin is arbitrary; only differences between two readings are valid for elapsed time.

**Question 3.** If the metrics sink inside `finally` throws an exception, what can happen?  
**Answer:** It can mask a business error or prevent the caller from receiving the result. A clear policy and tests for sink error handling are needed.

**Question 4.** A single `checkout` calls two helpers, each with a timer. Can all three durations be summed into a non-overlapping total latency?  
**Answer:** No. `checkout` duration already includes helper durations, so summing creates double-counting.

**Question 5.** Why is testing with a fake monotonic clock more useful than `sleep` followed by exact millisecond comparisons?  
**Answer:** It lets you deterministically test subtraction and control paths without depending on system load and scheduling.

**Question 6.** A method returns `CompletableFuture` immediately while work keeps running. What does `finally` in around advice on the method measure?  
**Answer:** Time until the method returns the Future, not the full task; measuring task completion requires observing completion separately.

**Question 7.** Why does the `METRIC buy` count not automatically equal successful orders?  
**Answer:** `finally` also runs when the target throws an error or a wrapper skips the target; the metric means calls observed within scope, not business success.

## 18. Summary

**The pattern of timing with a start timestamp and cleanup block in around advice** consists of capturing a mark from a suitable clock such as `System.nanoTime()`, invoking `proceed` per contract, and computing `elapsed = end - start` inside `finally` before recording the metric. This structure captures duration on both normal and exceptional completions, yet is safe only when **recording metrics never accidentally masks errors or alters business results**. Clearly define measurement scope, advice ordering, retry/cache interactions, nested calls, and async limits; inject a fake clock to test the calculation, and test real proxy/weaving call paths. A timer is most valuable when measurements have **accurate units, clear semantics, controlled overhead, and preserved caller contracts**.
