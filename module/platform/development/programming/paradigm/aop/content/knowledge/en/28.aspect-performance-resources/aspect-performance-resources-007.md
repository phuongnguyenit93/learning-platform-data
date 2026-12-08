# Designing AOP Benchmarks with Baselines and Representative Load Conditions

An aspect can keep business code cleaner yet still consume CPU, memory, time, and shared resources. That cost depends on how the aspect is applied (compile-time weaving, load-time weaving, or call interception via proxies), advice kind, join point frequency, and actual load. Consequently, concluding "AOP is fast/slow" is meaningful only when **comparing equivalent configurations under identical load conditions, with a baseline and a repeatable measurement method**.

This article focuses on performance and resource measurement methodology for **Aspect-Oriented Programming (AOP) in general**: experiment design, baseline construction, load reproduction, and result interpretation. The Java example illustrates only one interception mechanism; its numbers do not represent every aspect-weaving technology.

## 1. Define the Exact Cost to Measure

In AOP, a *join point* is an extensible execution point; a *pointcut* selects matching points; *advice* runs additional logic before, after, or around join points; *weaving* integrates aspect behavior into the program. An advised call can incur several layers of cost:

1. **Initialization or weaving:** build time, class loading, startup, increased class/bytecode count, or metadata memory. This may be a one-time cost, distinct from per-call cost.
2. **Routing/pointcut matching:** condition checks, dispatch, proxies, reflection access, or inhibited inlining, depending on the mechanism used.
3. **Advice itself:** clock reads, logging, condition checks, metric collection, span creation, parameter copying, and catching/rethrowing exceptions.
4. **System-wide effects:** object allocations, GC pressure, lock/counter contention, logger/exporter I/O, full queues, CPU saturation, and tail latency.

Specify the unit of measurement: **cost per join point**, **end-to-end request latency**, **system throughput**, or **resources per unit of work**. Each answers a different question. Advice that runs very fast at one join point can still be costly if a single request crosses hundreds of join points; conversely, per-call overhead may be minor next to an I/O operation lasting tens of milliseconds.

Formulate a falsifiable experimental question, for example:

> "Under the expected load mix at 1,000 requests/second, enabling timing advice increases p95 by at most 5%, keeps throughput at least 97% of baseline, and does not push CPU past operational thresholds."

These thresholds are purely **examples of acceptance criteria**. Real values must come from your system's SLOs and resource budgets.

## 2. Build a Baseline and Comparable Variants

To isolate causes, include at least the following variants:

| Label | Configuration | Question Answered |
| --- | --- | --- |
| B0 | Business logic running without the aspect interception/weaving mechanism under evaluation | Baseline of the work itself |
| B1 | Same interception/weaving mechanism and join point set, with empty or nearly empty advice | Cost from the AOP/dispatch mechanism |
| B2 | Same mechanism as B1, enabling the intended advice (e.g., timer/counter) without out-of-scope tasks | Incremental cost of the advice |
| B3 | Production-like configuration: multiple aspects, sampling, telemetry export, realistic exporter/queue settings | Combined system-level impact |

B0 → B1 estimates structural call-path overhead; B1 → B2 isolates advice logic cost; B2 → B3 reveals integration, multi-advice interaction, and data-export costs. Differences **do not necessarily add linearly** because JIT, GC, contention, and queues can shift across configurations.

**Preserve semantic equivalence:** every variant must return the same results, propagate the same exceptions, and perform the same business work. If an advice enforces mandatory business behavior (authorization, transactions, validation), never turn it off in production calling that an equivalent comparison. Construct a safe experimental workload isolating only the part under study. If switching from compile-time weaving to runtime proxies, treat that as **a separate experimental variable**, not mixed into an "advice on/off" comparison.

**Control pointcut scope:** record which join points were actually advised, how many times advice ran, and aspect ordering. A broader pointcut than expected or advice intercepting the measurement infrastructure itself can cause loops, double-counting, or skewed metrics. Baselines must keep business code, arguments, data, build optimizations, JVM flags, and machine resources constant.

## 3. Design Representative Load Before Measuring

"Representative load" encompasses **work types, frequency distributions, payload sizes, arrival patterns, and concurrency levels**, not simply picking a requests/second number.

- **Execution path mix:** measure ratios of short/long requests, success/failure, cache hit/miss, and paths with few/many join points. For example, if reference traffic is 60% light queries, 30% medium processing, and 10% heavy processing, B0–B3 must all receive that same mix.
- **Sizes and data:** use realistic input distributions (not one fixed input). Mix small/large payloads, element counts, cached/uncached data, and exceptions if they occur in production.
- **Arrival cadence:** steady load, ramps, bursts, and post-burst recovery produce different outcomes. If real traffic is driven externally, prefer an *open-loop* model with a fixed arrival rate; *closed-loop* load generators throttle down when responses slow, masking bottlenecks.
- **Concurrency levels:** measure at low load, normal daytime load, near capacity, and short overload bursts. Once CPU or queues saturate, tiny overhead can drive p99 sharply higher.
- **Advice characteristics:** join points per request, sampling rate, log message length, attribute/span count, metric label cardinality, batch size, and telemetry export rate.
- **Environment:** CPU quotas, RAM, JDK version, GC, JVM flags, worker/thread count, heap size, network/disk setup, and load-generator specs must remain stable and documented.

A viable test matrix:

| Scenario | Suggested Load Level | What to Observe |
| --- | --- | --- |
| S1 — idle / cold start | Fresh start followed by a few requests | Class load/weave time, startup, class metadata; keep separate from steady-state numbers |
| S2 — normal operation | Steady load at target throughput; exact request mix | p50/p95/p99 latency, throughput, CPU, GC, allocations |
| S3 — peak | Above-normal traffic with bursts | Queues, timeouts, errors, contention, tail latency, saturation point |
| S4 — soak | Sustained steady load long enough to cover GC/exporter cycles | Heap growth, backlog, resource leaks, periodic costs |

This is an **experimental structure**, not four universal load figures for every app. Run each scenario across B0, B1, B2, and B3. If real traffic data is unavailable, state assumptions explicitly and test multiple mixes to see which assumptions conclusions depend on.

## 4. Choose Metrics and Measurement Placement

**Measure outside the system under test** to capture end-to-end cost, including dispatch, advice, metric recording, thread scheduling, and queueing. Use a monotonic clock in the load generator or reliable benchmark tool, combined with in-process metrics to explain causes. Do not rely solely on timers recorded inside the advice itself, as internal timers miss work before/after the timer and the export step itself.

| Observation Layer | Metrics | How to Use |
| --- | --- | --- |
| Service quality | Completed throughput, offered rate, error/timeout rate, p50/p95/p99 latency | Track user-facing impact; inspect both errors and dropped requests |
| CPU and JVM | Process/host CPU, CPU time, GC count/pauses, heap used, allocation rate/bytes per operation | Explain processing and allocation overhead |
| Concurrency | Active threads, lock contention, queue depth, wait time | Identify bottlenecks when advice uses shared resources |
| AOP | Advice/join-point counts, advised-call ratio, spans/logs/metrics created and exported | Verify identical instrumentation scope and emission counts |
| Lifecycle | Startup time, load/weave time, post-startup footprint | Separate one-time cost from steady state |

For eligible requests, store histograms/distributions and sample counts; **never use a single mean** to draw conclusions about tail latency. B2's p95 minus B0's p95 is the shift between two quantiles, **not the exact p95 overhead of an individual request**. Measuring join-point-level overhead requires isolated micro-experiments or paired data; at the system level, quantile shifts remain useful for SLO checks.

Standardize units when reporting: milliseconds/request, completed requests/second, CPU-seconds per 1,000 requests, bytes allocated/operation. For positive metrics with non-zero baselines, relative change can be computed as:

```text
Relative change (%) = 100 × (variant value − baseline value) / baseline value
```

For latency, CPU, and allocations, increases are usually unfavorable. For achieved throughput under equivalent competing load, decreases are usually unfavorable. Always report **absolute values, percentage change, and variance**; a large percentage on a tiny call can still have negligible overall impact.

## 5. Experimental Procedure to Reduce Bias

1. **Freeze configuration:** same code commit, dataset, join point count, JDK, GC, resource limits, hardware, network, and load generator. Record weaving mode, aspect list, and advice ordering.
2. **Prove functional equivalence:** verify outputs, exceptions, side effects, and advice counts with independent tests. Variants B0–B3 must handle the same requests.
3. **Calibrate load generator:** ensure neither the load generator nor the telemetry receiver becomes the bottleneck. Record both offered rate and completed rate; identify timeouts or dropped requests.
4. **Warm up:** let JIT, class loading, pools, caches, and connections stabilize; measure startup/cold separately. Never fold warm-up into steady-state latency.
5. **Run paired, repeated trials:** execute multiple independent runs at each load level; alternate or randomize B0/B1/B2/B3 order to avoid time-of-day and thermal drift. Allow cooldown between runs; save raw data, not just dashboard screenshots.
6. **Monitor noise:** CPU throttling, unusual GC, background jobs, cache changes, network jitter, clock drift, and noisy neighbors. If the environment becomes unstable, log the incident and re-run for documented reasons.
7. **Analyze variance:** compare medians across runs, ranges, or confidence intervals; inspect latency/throughput time-series and saturation curves. Never judge from a single best run.
8. **Verify across scales:** microbenchmarks pinpoint dispatch/advice cost; load tests evaluate combined impact. The two complement each other and cannot replace one another.

For Java, use dedicated microbenchmarking tools like **JMH** when measuring at nanosecond/microsecond scale to avoid JIT traps, dead-code elimination, and constant folding. A DIY loop with `System.nanoTime` cannot prove micro-level overhead. End-to-end load tests require dedicated environments and generators, properly controlling think time and request pacing.

## 6. Java 17 Example: Building B0/B1/B2 and Verifying Identical Results

The example below illustrates three call paths: direct, proxy with empty advice, and proxy with timing-accumulator advice. JDK dynamic proxy is **one technique for implementing cross-cutting behavior**, not covering every pointcut kind or weaving strategy; it intercepts calls through interfaces. The program's goal is verifying variants and advice counts before designing a real benchmark.

Save as **AopBaselineDemo.java**:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.concurrent.atomic.LongAdder;

public class AopBaselineDemo {
    public interface Calculator {
        int compute(int value);
    }

    private static final Calculator CORE = value -> value * 31 + 7;

    private static Object invokeTarget(
            Method method, Calculator target, Object[] args) throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException ex) {
            throw ex.getCause(); // Preserve original exception from business code.
        }
    }

    private static Calculator wrap(
            Calculator target,
            boolean recordTime,
            LongAdder invocations,
            LongAdder totalNanos) {
        return (Calculator) Proxy.newProxyInstance(
                Calculator.class.getClassLoader(),
                new Class<?>[] { Calculator.class },
                (proxy, method, args) -> {
                    if (!recordTime) {
                        return invokeTarget(method, target, args); // B1
                    }

                    long started = System.nanoTime();
                    try {
                        return invokeTarget(method, target, args); // B2
                    } finally {
                        long elapsed = System.nanoTime() - started;
                        invocations.increment();
                        totalNanos.add(elapsed);
                    }
                });
    }

    public static void main(String[] args) {
        LongAdder count = new LongAdder();
        LongAdder nanos = new LongAdder();

        Calculator noOpAdvice = wrap(CORE, false, count, nanos);
        Calculator timedAdvice = wrap(CORE, true, count, nanos);

        int b0 = CORE.compute(10);
        int b1 = noOpAdvice.compute(10);
        int b2 = timedAdvice.compute(10);

        if (b0 != b1 || b1 != b2) {
            throw new AssertionError("Variants produced different results");
        }

        System.out.println("All three variants match: " + (b0 == b1 && b1 == b2));
        System.out.println("Timing advice executions: " + count.sum());
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac AopBaselineDemo.java
java AopBaselineDemo
```

Deterministic output:

```text
All three variants match: true
Timing advice executions: 1
```

**How to read the example:** B0 calls Calculator directly; B1 passes through the proxy without recording time; B2 passes through that same proxy and adds the timer/counter. Total nanos are collected yet intentionally not printed as a "benchmark result": a single call without warm-up JIT stabilization and with measurement inside the advice cannot yield accurate overhead. The timer measures the target invocation without covering all counter writes or dispatch outside it. In real benchmarks, feed identical input distributions, warm up, measure end-to-end outside the call path, repeat trials, and analyze variance.

The example does not verify semantics of every join point kind; if weaving at method/constructor/field level, build variants and verification tailored to the supported join points.

## 7. From Microbenchmarks to End-to-End Load

Separate two questions:

**Micro — how much does one join point cost?** Pick a few join point types with distinct base costs: near-empty method, CPU-bound method, allocating method, throwing call. In JMH, write separate benchmarks for B0/B1/B2, separate setup from measured methods, vary input parameters to prevent constant folding, consume outputs properly, and measure allocations with an appropriate profiler. Keep data/call counts identical, pick suitable forks/warm-up/measurements, and report JDK version and weaving mechanism. The result reflects relative cost in isolation, not a direct prediction of HTTP p99.

**System — how is user traffic affected?** Drive the defined mixed workload against the complete application. Record timestamps externally, measuring actual throughput, latency percentiles, errors/timeouts, CPU, GC, and queues. Run B0–B3 at each load tier; compare SLO adherence as the system nears saturation. A tiny call can show high relative overhead while scarcely affecting total request latency; conversely, advice writing blocking I/O can make p99 grow nonlinearly as queues fill.

Do not compare "B0 requests/second at 30% CPU" directly against "B3 requests/second at 100% CPU" to claim per-advice cost. Decide whether you are comparing **at equal offered load** or finding **maximum sustainable capacity under identical SLOs**. Those are two distinct experiments and conclusions.

## 8. Example Result Analysis (Hypothetical Numbers)

Suppose on identical hardware, with identical load generation at **1,000 requests/second** and identical endpoint mix, multiple runs yield this illustrative summary:

| Metric | B0 — no AOP | B1 — empty advice | B2 — timer/counter | B3 — full telemetry |
| --- | ---: | ---: | ---: | ---: |
| p95 latency (ms) | 12.0 | 12.2 | 12.8 | 16.4 |
| p99 latency (ms) | 21.0 | 21.5 | 23.0 | 31.0 |
| Process CPU (%) | 42 | 43 | 46 | 62 |
| Errors/timeouts (%) | 0.0 | 0.0 | 0.0 | 0.2 |
| Completed requests/s | 1,000 | 1,000 | 1,000 | 998 |

From this **hypothetical** table, B1 differs less from B0 than B3 does; the large impact likely stems from advice logic or the telemetry export pipeline. Yet one cannot blame a single component without counters, allocations, exporter backlogs, inter-run variance, and proof of environmental stability. For instance, B3's p95 rose by about 36.7% over B0, which is **the increase in the p95 quantile**, not a claim that every individual request incurred exactly 4.4 ms more.

To isolate the cause, run follow-up experiments changing **one dimension at a time**: turn off log emission while keeping the timer; vary sampling 1%/10%/100%; reduce label cardinality; change batch size; increase join point count; or switch advice around CPU-bound vs. I/O-bound work. If p99 climbs alongside exporter queue depth, check backpressure and asynchronous flushing. If allocations scale proportionally with join points, inspect objects allocated per call.

## 9. Common Pitfalls and Fixes

| Pitfall | Why Conclusions Fail | Fix |
| --- | --- | --- |
| Running only the aspect variant without B0/B1 | Cannot separate business, interception, and advice costs | Use control variants and verify semantic equivalence |
| Testing an empty method and extrapolating to the whole system | Overhead percentage is exaggerated; misses I/O, queues, sampling | Pair microbenchmarks with realistic mixed loads |
| Reporting only mean latency | Hides slow spikes and saturation points | Report p50/p95/p99, errors, distributions, and time-series |
| Comparing runs with different offered load rates | Queueing and saturation levels are unequal | Hold offered load constant and report achieved load/latency |
| Measuring right at startup | Class loading, weaving, JIT, pools, and caches add noise | Measure cold start separately; warm up before steady state |
| Using timers inside advice as the sole metric | Misses part of interception, metric emission, queueing | Combine external measurement with internal profiling |
| Synchronous logging on every join point | Logger I/O and locks become the bottleneck | Evaluate sampling/batching and realistic exporter load |
| Recursive advice or overly broad pointcuts | Multiplies call counts and corrupts metrics | Narrow pointcuts, exclude telemetry infrastructure, count invocations |
| Ignoring error/exception paths | Around advice may miss finally or alter behavior | Use try/finally, preserve exceptions, and benchmark error paths |
| Cherry-picking the single best run | Ignores noise, GC, and run-to-run variance | Repeat multiple trials, alternate order, store raw results |

## 10. Reproducible Report Template

Every conclusion about AOP should include enough detail for someone else to reproduce the measurement:

- **Hypothesis and thresholds:** expected impact, SLOs, CPU/RAM/tail latency limits, success criteria, and formulas.
- **Versions and mechanism:** commit, JDK/JVM flags, hardware/quotas, weaving/dispatch type, pointcuts, advice ordering, join points per request, sampling, and exporters.
- **Workload:** distribution data source, request types, error rate, offered load, concurrency, payload sizes, open-/closed-loop mode, warm-up and measurement durations.
- **Controls:** B0/B1/B2/B3 setups, evidence of identical outputs/exceptions, and any permitted differences.
- **Evidence:** per-run numbers (not just aggregated averages), p50/p95/p99, throughput, errors, CPU, allocations, GC, queues, invocation counts, cross-run variance, and profiles when needed.
- **Scoped conclusion:** at which load tiers advice stays within or breaches thresholds; whether cost stems mostly from AOP mechanism, advice logic, or export pipeline; confidence and sample limits.
- **Next actions:** narrow pointcuts, cut allocations, lower cardinality, sample, batch, or move I/O off the request path; **re-measure under the exact same workload** after optimizing.

Example of a properly scoped conclusion: "Across three steady-load runs of scenario S2 on the recorded machine and build, B2 raised p95 within the observed margin over B0 while still meeting SLO; under S3, B3 violated SLO due to telemetry exporter queue buildup." This states exact conditions and impact sources, avoiding blanket claims that all AOP is always fast or slow.

**Core principle:** valid baseline + variants differing only in the factor under study + load reflecting actual usage + measuring both latency and resources + repeating and saving evidence. Only with all five elements do AOP measurements justify decisions about pointcuts, advice, and operational settings.
