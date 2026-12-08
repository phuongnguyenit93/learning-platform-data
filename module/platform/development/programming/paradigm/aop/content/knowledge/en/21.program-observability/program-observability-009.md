# Testing Observation Overhead Under Realistic Load with Aspect-Oriented Programming (AOP)

## 1. Problem: Observation Itself Consumes Resources

Aspect-Oriented Programming (AOP) attaches cross-cutting behaviors such as metrics, tracing, auditing, or logging at many execution points without editing every business method. Yet every advice invocation also consumes **CPU, memory, bandwidth, wait time, and inter-thread synchronization**. When an aspect is applied to a very hot method, a tiny per-call cost can turn into a major bottleneck under real traffic.

The problem is not merely "how many nanoseconds slower is a single call?". You must test whether **the system still meets committed request volume, latency, error rate, and resource limits with observation enabled**, especially at high load, when downstream services slow down, and when the telemetry pipeline malfunctions.

For example: advice adding 5 µs per call may seem negligible on a 100 ms I/O operation. Yet if one request traverses 20 join points of the same kind, nominal direct overhead can reach roughly 100 µs/request—not counting synchronization, allocations, GC, and external writes. At 20,000 requests/second, 100 µs/request equals roughly **2 CPU-seconds per second** just for that extra work (an idealized estimate, not a measured benchmark). That is why testing at realistic workload scale is essential.

### Learning Outcomes

After this lesson, learners can:

- List sources of overhead introduced by proxies, weaving, and advice.
- Define comparable baseline and variant tests.
- Measure throughput, percentile latency, CPU, allocation, GC, queues, and error rates with instrumentation toggled on/off.
- Distinguish microbenchmarks measuring mechanism cost from load tests evaluating whole-system impact.
- Spot noise caused by warm-up, environment, load saturation, sampling, and measurement skew.
- Make rollout decisions grounded in observation cost budgets and overload degradation behavior.

## 2. Scoping AOP Observation Accurately

Before measuring cost, identify the **actual set of instrumented join points** and the advice types running. Proxies, bytecode weaving, and load-time instrumentation each carry distinct cost profiles; comparisons are credible only when interception scope is stated clearly.

These mechanisms have different cost surfaces:

| Component | Potential Sources of Overhead | What to Check |
| --- | --- | --- |
| Proxy / indirect dispatch | Extra forwarding hop, reflection or method-handle dispatch, reduced optimization/inlining opportunities in some cases | Hot-path overhead and growth as join-point count rises |
| Weaving / bytecode instrumentation | Extra branches, timestamp instructions, code-size changes, JIT optimization impact | Runtime cost; startup, class-loading, and compilation cost separately |
| Around advice | Timing calls, exception handling, opening/closing scopes, call-stack changes | p50/p95/p99 and failure-path overhead |
| Metrics | Updating counters, histograms, labels, maps/registries | Contention, new series creation, allocation, and export cost |
| Tracing | Creating spans, propagating context, recording attributes/events, finishing spans | Spans/request, allocations, sampling, and latency |
| Logging / audit | String formatting, stack traces, serialization, queue appends, file/network I/O | Throughput, backpressure, queue-full policy |
| Async collection | Queues, batching, workers, collector connections | Memory/queue depth, retries, telemetry loss, and background cost |

**Where you observe determines what you measure.** Advice wrapping a synchronous method measures the entire call. For methods returning a `CompletionStage`, `Future`, or event publisher, time from invocation to return is only **object creation/return time**, not asynchronous processing time to final completion. To measure the lifecycle, instrumentation must attach to the corresponding completion/cancellation/subscription/terminal signal.

Record the exact number of selected points: one request crossing API, service, and repository layers can trigger multiple advice invocations. Three separate measurements do not mean three user requests. If join-point counts grow, know whether cost increased because scope widened or because each advice became pricier.

## 3. Which Costs Need Measuring?

### 3.1 Latency and Throughput

- **Latency**: time for an operation to finish, measured between clear start/end markers. Track p50, p95, p99; optionally add p99.9 when sample count and requirements warrant it.
- **Throughput**: completed operations per unit time, e.g. requests/second. Distinguish *offered* request rate from *completed* processing rate.
- **Concurrency / in-flight**: operations currently executing. At constant arrival rate, higher latency increases concurrent operations, saturating thread pools, connection pools, and queues.
- **Error rate and timeout rate**: fraction of failed operations out of operations reaching terminal states, using identical status definitions in baseline and variant.
- **Queueing delay**: waiting time prior to execution, which can surge sharply as load approaches serving capacity.

Under the same workload, a system may keep throughput nearly flat while p99 climbs steeply right before timeouts start appearing. Comparing requests/second alone is therefore insufficient.

### 3.2 CPU, Memory, GC, and Operations

Track at least the following groups when the environment supports measuring them:

- CPU utilization, CPU time, and effective core count; in VMs/containers, check quotas/throttling so CPU starvation is not mistaken for advice overhead.
- Allocation rate (`bytes allocated per request`), live heap set, post-GC heap, GC pause counts and durations; allocation changes can degrade p99 even when average CPU looks modest.
- Thread counts, blocked/waiting states, lock/atomic contention, context switching; a metrics registry or logger with a hot lock can create long latency tails.
- I/O and network to collection backends, events/spans/logs per second, batch sizes, queue depths, retry counts, and dropped telemetry records.
- Startup time, class loading/JIT duration, and memory footprint when instrumentation affects startup.

**Never infer cause from a single chart.** Higher CPU may come from extra computation; higher p99 may come from GC, contention, telemetry I/O, or capacity saturation. Combine application, runtime, and infrastructure metrics.

### 3.3 Metrics About the Observation System Itself

Add measurements for the observation tooling itself:

- `aspect_invocations_total`: actual advice executions, keyed by normalized operation name.
- `telemetry_events_enqueued_total`, `telemetry_events_dropped_total`: counts enqueued and dropped.
- `telemetry_export_latency`, `telemetry_export_failures_total`: export latency and failure counts.
- `telemetry_queue_size`, `telemetry_queue_capacity`: current queue occupancy and limit.
- `sampled_traces_total` or configured sampling rates applied.

Merely observing "enabling tracing slowed requests" without seeing queue/logging behavior makes it hard to tell fixed advice overhead from collector-congestion overhead.

## 4. Overhead Calculation Model and Interpretation

Assuming identical workload and measurement points:

`delta_latency = latency_instrumented − latency_baseline`

`relative_overhead = (latency_instrumented − latency_baseline) / latency_baseline × 100%`

Illustrative example (hypothetical numbers, **not real benchmarks**):

| Metric | Baseline (observation advice off) | Variant (observation advice on) | Interpretation |
| --- | ---: | ---: | --- |
| p50 latency | 8.0 ms | 8.3 ms | +0.3 ms, or 3.75% |
| p95 latency | 20 ms | 22 ms | +2 ms, or 10% |
| p99 latency | 42 ms | 61 ms | +19 ms, or ~45.2% |
| Throughput | 9,800 req/s | 9,300 req/s | -500 req/s, or ~5.1% |
| CPU | 62% | 76% | +14 **percentage points** |
| GC pause p99 | 15 ms | 24 ms | Signal to investigate allocation/GC |

A single mean overhead figure cannot replace the full table. p99 can degrade far worse than p50 due to locks, queues, or GC. **Percentage change** and **percentage points** also differ: CPU moving from 62% to 76% is +14 percentage points, or a relative increase of about 22.6%.

When comparing percentiles, take p99 over **the same operation type, measurement window, and workload distribution**. Subtracting two sample p99s is not "the p99 of per-request overhead"; measuring per-call overhead distributions requires paired sampling or dedicated experiment designs.

### When One Request Hits Multiple Cut Points

A simple model:

`estimated_extra_cpu ≈ request_rate × invocations_per_request × cpu_cost_per_advice`

This formula is only an **order-of-magnitude estimate** when costs are roughly additive, not a substitute for load testing. It omits nonlinearities from contention, caches, GC, queues, branch prediction, or JIT. Notably, asynchronous advice may shift CPU cost onto background workers; lower request latency does not mean total resource cost disappeared.

## 5. Designing Conclusive Experiments

### Step 1: Define Questions and Acceptance Thresholds

Before measuring, write down explicitly:

- Which load conditions matter: normal load, peak load, bursts, or slow downstream dependencies?
- How much increase in p95/p99, CPU, allocations, lost logs, or throughput drop is acceptable?
- Are you measuring a single advice, a pointcut set, or the entire telemetry pipeline?
- Must latency, error rate, hardware cost, and audit completeness targets be met simultaneously?

An **illustrative internal criterion**, not a universal rule: "At 5,000 req/s for 30 minutes, p99 increases under 5 ms, throughput keeps pace with arrival rate, errors rise by at most 0.1 percentage points, at least 20% CPU headroom remains, queues do not grow unboundedly, and telemetry drops stay below the defined limit." Real thresholds depend on SLOs and tolerance for telemetry loss.

### Step 2: Create Baseline and Variants

Use **the same application version, machine/CPU quota, heap, GC, JDK, thread pool sizing, test dataset, cache state, and traffic generator**. The intentional difference must be instrumentation configuration:

- **A – Baseline:** keep business code and workload; exclude the observation advice under evaluation.
- **B – Aspect enabled:** attach the exact pointcut/advice set; verify advice actually executes and metrics/traces are produced.
- To break down costs: add isolated variants such as **proxy-only**, **timestamp/counter-only**, **logging-only**, **tracing with sampling**, and **full export**. Avoid toggling too many factors at once or you will not know which factor drove the cost.

If using one binary with feature flags and comparable codepaths to limit build differences, check whether the disabled flag still pays dispatch/branch costs. "Disable export while still building spans" **is not equivalent** to turning off instrumentation completely.

### Step 3: Keep Workload Representative of Production

Test using anonymized, aggregated characteristics:

- Read/write mix, hot/cold APIs, payload sizes, query complexity, downstream call counts, cache-hit rates.
- Inter-request arrival distributions, concurrency levels, session think times, and bursts; never just a tight synchronous loop.
- Failure, timeout, retry, and cancellation scenarios; error paths often generate far more stack traces and logs than happy paths.
- Environment matching production for network latency, database/queue behavior, thread pool sizes, JIT warm-up, and runtime.
- Run the **load generator** on separate resources or monitor its CPU to ensure the generator itself is not the bottleneck.

Never copy user identifiers or secrets into test workloads. Use synthetic data reproducing observed load distributions.

### Step 4: Test Across Multiple Load Levels

Do not test at a single point. Test at least:

1. **Idle / low:** establish fixed baseline and background resource usage.
2. **Typical load:** measure everyday overhead.
3. **Valid peak load:** verify SLOs and remaining resource headroom.
4. **Near saturation:** find the knee of latency, queue, CPU, and error curves; determine if instrumentation lowers capacity.
5. **Bursts and recovery:** check whether telemetry queues swell, retries pile up, or recovery lags.
6. **Slow or disconnected collector:** see how advice, exporters, and buffers behave without OOMs or blocking business threads.

Avoid intentionally overloading live user-serving environments. Run bounded tests with proper isolation.

### Step 5: Warm-Up, Steady-State Measurement, and Repetition

The JVM has JIT compilation, class loading, memory optimizations, and caches. Initial runs can be unusually slow or fast compared to steady state. Start the application, drive representative warm-up traffic, then measure equal intervals.

Run multiple A/B pairs across trials, alternating A/B order on a fixed schedule to reduce thermal, resource, and time-of-day drift; record run order, configuration, build hash, runtime, machine specs, and timestamps. Never compare an A run in the morning against a B run while background jobs are active.

Report variability: median across runs, error ranges, or confidence intervals when sample size permits. A few percent difference may just be noise unless stability is demonstrated.

### Step 6: Verify the Actual Executed Workload

A test is meaningful only when A and B processed equivalent counts and content:

- Compare **offered load** (submitted requests) against **achieved throughput** (completed work).
- Verify success/error counts, payloads, checksums, or business invariants.
- Confirm no hidden retries/timeouts, altered cache-hit ratios, or dropped requests at the load generator.
- Fixed-duration tests measure throughput; fixed-work tests measure completion time. Both are useful yet support different conclusions.

### Open-Loop, Closed-Loop, and Coordinated Omission

In a **closed-loop** model, clients send a new request only after the previous one completes. When the server slows down, clients slow down too, inadvertently hiding queueing and tail latency. **Open-loop** generators issue requests on a schedule independent of completion, closer to external traffic in many systems, yet must track rejected requests and delays when generators or queues overload.

**Coordinated omission** occurs when measurements omit the delay requests *would* have experienced had the generator not waited. To avoid artificially rosy p99s, configure the generator and arrival/completion timestamping to match the target traffic model. Explicitly clarify whether you are measuring **service time**, **end-to-end latency**, or **latency including queue wait**.

## 6. Java 17+ Example: Comparing Direct Calls vs. Calls Through Advice

The Java program below is a **standalone educational illustration** of constructing a baseline and a variant. It uses a JDK dynamic proxy for interface calls: inside advice, it reads `System.nanoTime()` twice, updates `LongAdder`s, and forwards original exceptions. The driver uses multiple threads, a shared start gate, and identical inputs, comparing checksums to catch semantic bugs.

**Important:** this is a **small learning experiment for mechanics**, not a rigorous benchmark suite for production overhead conclusions. For reliable microbenchmarks, use a harness like JMH to handle warm-up, forking, dead-code elimination, and distribution stats; for SLO decisions, run end-to-end load tests under production-like workloads.

**File: `AopObservationCostDemo.java`**

~~~java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.LongAdder;

public class AopObservationCostDemo {
    interface Work {
        long compute(int input);
    }

    static final class PlainWork implements Work {
        @Override
        public long compute(int input) {
            long value = input;
            for (int i = 0; i < 64; i++) {
                value = (value * 1664525L + 1013904223L) & 0x7fffffffL;
            }
            return value;
        }
    }

    static final class Metrics {
        final LongAdder calls = new LongAdder();
        final LongAdder failures = new LongAdder();
        final LongAdder durationNanos = new LongAdder();

        void record(long elapsed, boolean failed) {
            durationNanos.add(Math.max(0L, elapsed));
            if (failed) {
                failures.increment();
            }
            calls.increment();
        }
    }

    static Work observed(Work target, Metrics metrics) {
        InvocationHandler advice = (Object proxy, Method method, Object[] args) -> {
            if (method.getDeclaringClass() == Object.class) {
                try {
                    return method.invoke(target, args);
                } catch (InvocationTargetException ex) {
                    throw ex.getCause();
                }
            }

            long start = System.nanoTime();
            boolean failed = true;
            try {
                Object result = method.invoke(target, args);
                failed = false;
                return result;
            } catch (InvocationTargetException ex) {
                throw ex.getCause();
            } finally {
                metrics.record(System.nanoTime() - start, failed);
            }
        };

        return (Work) Proxy.newProxyInstance(
            Work.class.getClassLoader(),
            new Class<?>[] { Work.class },
            advice
        );
    }

    record Trial(long elapsedNanos, long checksum) {}

    static Trial run(Work work, int threads, int callsPerThread)
            throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        CountDownLatch ready = new CountDownLatch(threads);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<Long>> tasks = new ArrayList<>();

        try {
            for (int t = 0; t < threads; t++) {
                Callable<Long> task = () -> {
                    ready.countDown();
                    start.await();
                    long checksum = 0L;
                    for (int i = 0; i < callsPerThread; i++) {
                        checksum += work.compute(i);
                    }
                    return checksum;
                };
                tasks.add(pool.submit(task));
            }

            ready.await();
            long beganAt = System.nanoTime();
            start.countDown();

            long checksum = 0L;
            for (Future<Long> task : tasks) {
                checksum += task.get();
            }
            return new Trial(System.nanoTime() - beganAt, checksum);
        } finally {
            pool.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        final int threads = 4;
        final int callsPerThread = 20_000;

        Work plain = new PlainWork();

        // Warm up both execution paths; discard measurements from this phase.
        Work warmObserved = observed(plain, new Metrics());
        for (int i = 0; i < 2; i++) {
            run(plain, threads, 2_000);
            run(warmObserved, threads, 2_000);
        }

        Metrics metrics = new Metrics();
        Work withAdvice = observed(plain, metrics);

        Trial a = run(plain, threads, callsPerThread);
        Trial b = run(withAdvice, threads, callsPerThread);

        boolean equal = a.checksum() == b.checksum();
        long expected = (long) threads * callsPerThread;

        System.out.printf(
            Locale.ROOT,
            "calls=%d failures=%d equal=%s expected=%d%n",
            metrics.calls.sum(), metrics.failures.sum(), equal, expected
        );

        double msA = a.elapsedNanos() / 1_000_000.0;
        double msB = b.elapsedNanos() / 1_000_000.0;
        double extraNsPerCall =
            (b.elapsedNanos() - a.elapsedNanos()) / (double) expected;

        System.out.printf(
            Locale.ROOT,
            "plain=%.3f ms observed=%.3f ms delta=%.1f ns/call%n",
            msA, msB, extraNsPerCall
        );

        if (!equal || metrics.calls.sum() != expected) {
            throw new IllegalStateException("Incorrect observation");
        }
    }
}
~~~

Compile and run:

~~~bash
javac AopObservationCostDemo.java
java AopObservationCostDemo
~~~

The first stdout line (on a normal successful run) is deterministic:

~~~text
calls=80000 failures=0 equal=true expected=80000
~~~

The next line has the form:

~~~text
plain=<measured> ms observed=<measured> ms delta=<measured> ns/call
~~~

The three numbers on the second line **vary by machine, JIT, scheduler, load, and measurement conditions**. A single run can even produce a negative delta due to noise; never interpret a negative result as proof that "advice speeds things up". Run multiple iterations, alternate baseline/variant ordering, and inspect distributions before drawing conclusions.

Each thread sums the results of all `compute(i)` calls, and the program sums checksums across threads. When baseline and variant yield equal checksums, both paths computed identical results for this workload. The advice counter is read **only after all `Future`s complete**, so `LongAdder.sum()` reflects all 80,000 variant calls during the measured trial. `Trial` duration measures wall-clock time around the entire thread group; it is not the per-call p99 latency of `compute`.

**Why isn't this code automatically a production-grade benchmark?**

- Baseline uses direct calls while variant adds proxy/reflection/timestamps/counters; the measurement bundles all those costs together.
- Warm-up is very brief, without separate JVM forks or background-task isolation; running A before B can introduce order bias.
- It does not simulate multi-host traffic, network/database I/O, log exporters, request distributions, or real GC pressure.
- It does not measure p95/p99, allocations, sustained throughput, saturation behavior, queues, or telemetry export failures.

Treat this sample as a scaffold for understanding **what to measure and why controls matter**. It proves the aspect behaves correctly before progressing to proper benchmarks and load tests.

## 7. Isolating Overhead Sources to Find Root Causes

A stepped series of tests from minimal to full helps separate costs:

1. **Business only:** target operation alone.
2. **Proxy/weaving only:** interception enabled with empty advice or pure single forwarding.
3. **Counting:** increment counters, without formatting logs or network writes.
4. **Timing:** add timestamps and histograms.
5. **Tracing:** create scopes/spans, attach attributes, apply sampling.
6. **Logging / serialization:** build messages and push into the logging pipeline.
7. **Exporter end-to-end:** batching, queues, networking, retries, and collectors.

Deltas between adjacent steps pinpoint overhead sources, provided load conditions and configurations stay constant. If step 7 degrades sharply relative to step 6, inspect queues/exports/backpressure instead of blaming `nanoTime()` calls.

### Metrics Are Not Always "Cheap"

Updating a `LongAdder` usually outperforms a global lock on contended hot paths, yet still has a cost; registries may allocate entries whenever new series appear. Histograms can maintain many buckets, update multiple structures, or contend on shared memory. Using dynamic labels like arbitrary user IDs or URLs causes unbounded series growth, inflating CPU and heap on both the application and the metrics backend.

Define finite-cardinality labels such as normalized operation, outcome, and grouped exception category. Request IDs, emails, or granular business parameters fit access-controlled traces/logs better. Measure series counts and registry memory under changing workloads, not just with a handful of label values.

### Trace Sampling and Its Impact on Measurements

**Head sampling** chooses traces early; **tail sampling** may retain extra data in memory before deciding. Sampling lowers export costs yet may still incur context/span creation overhead internally; actual savings depend on where sampling occurs and pipeline structure. Test at least low sampling, planned production sampling, and heavy tracing scenarios. Document sampling probabilities and which events are always collected.

Never confuse "storing only 1% of traces" with "running advice on only 1% of requests". If advice still executes on 100% of requests, proxy dispatch and sampling checks still hit 100% of the hot path.

### Logging, I/O, and Queues

Synchronous logging directly to files/network can block request-handling threads. Offloading logs to a dedicated queue reduces request latency while the queue has room, yet requires a size cap. If the collector stays slower than log production over sustained periods, the queue will fill. Decide upfront: block caller, drop records, throttle sampling, write fallback, or apply upstream backpressure. Every choice trades off latency, reliability, and audit completeness.

If every audit event must be preserved, dropping logs cannot be the default. Data durability costs and failure policies belong in acceptance criteria and architectural design from the start.

## 8. Reading Results Under System Saturation

Below saturation, advice may raise CPU while latency rises only slightly. Once CPU, thread pools, connection pools, or queues hit limits, even a small extra resource demand can send p99, timeouts, and queueing skyrocketing. Testing only at 10% load therefore fails to predict behavior at 90% peak load.

Consider a simple queueing model:

- Arrival rate `λ` (requests/second).
- Maximum service rate `μ` (requests/second), assuming the model fits the system under study.
- As `λ` approaches `μ`, queues and waiting times become far more sensitive to each increment of overhead.
- When `λ` exceeds sustainable capacity, backlogs grow or the system must reject/shed load.

Do not apply a textbook queueing formula blindly to every architecture. In practice, always plot **load -> p95/p99 -> throughput -> errors -> CPU/queues** to find the inflection point for both baseline and variant. Instrumentation is problematic if that knee shifts down into the operating load range that must be supported.

**Little's Law** in steady state (`L = λ × W`) sanity-checks average in-flight requests, throughput, and average wait time, provided request sets and measurement boundaries match. It describes steady-state averages, not a formula for p99 or transient queue spikes.

## 9. Intentional Fault Injection on the Telemetry Path

An observational aspect may behave well normally yet cause secondary incidents when monitoring slows down or disconnects. In a controlled test environment, test:

| Condition | Signals to Observe | Desired Design Behavior |
| --- | --- | --- |
| Collector responds slowly | Queue grows, exporter latency rises | Bounded queue, timeouts, and full-queue strategy |
| Collector disconnects | Retries rise, background threads persist, heap shifts | Bounded retries, no unbounded accumulation |
| Log/span spikes during errors | Logging spikes CPU and network | Quotas/sampling/batching or adequate headroom |
| Backend rejects data | Export failure counts | Accurate drop/error metrics and health status |
| Bugs inside advice logic | Instrumentation exceptions affect requests | Defined isolation or fail-closed policy |
| Telemetry thread pool/queue full | Business p99 and throughput shift | Never push unbounded work onto request paths |
| App shutdown / redeploy | Flushes interrupted, events left in queue | Clear timeouts and flush/at-least-once policy |

When observation serves operations alone, most apps want telemetry failures not to alter business outcomes; yet some security/audit controls require halting processing when recording fails. **No single fail-open/fail-closed policy fits every case**. Tests must validate whichever contract was chosen.

## 10. Correctness Still Comes First

Low overhead that alters program output is a failure. Pre/post-instrumentation tests must ensure:

- Identical outputs, side effects, and exact call counts to target operations; observation advice never re-invokes, retries, or filters responses.
- Callers still receive the exact original exceptions and proper cancellation/timeout semantics.
- No context loss across thread hops, and no scope or `ThreadLocal` leaks between requests.
- On backpressured event sources, never issue extra `request(n)`, create extra subscribers, or add unbounded queues.
- No recursion from pointcuts matching the telemetry library itself, and no missed recordings from self-invocations bypassing proxies.
- Accurate counters per chosen logical unit: per-attempt, per-method, per-request, or per-subscription. Never add quantities of different units together.

Also validate the **measurement data itself**: did counters capture all hot paths, are metrics timing individual methods or async flows, do samples cover both successes and failures, are exporter drops tracked, and are labels cleanly separated across workload groups?

## 11. Test Reports and Decision Criteria

A useful report needs a reproducible structure. Example:

~~~text
Scope: around advice for operation catalog.lookup
Runtime: JDK 17, CPU/heap/GC settings documented
Scenario: mixed traffic following predefined request distribution
A: observation advice disabled
B: same pointcut set + counters + histograms + tracing/export enabled
Load: 500 / 2,000 / 5,000 / 8,000 req/s; bursts and slow collector
Warm-up: per verified steady-state criteria
Measurement: multiple runs, equal windows; A/B run order recorded
Business correctness: checksums, success/failure, retries, and timeouts
Performance: achieved throughput, p50/p95/p99, errors, CPU, allocations, GC
Telemetry: span/log volume, queue depth, drops, export errors/latency
Decision: pass/fail against preset thresholds; uncertainties noted
~~~

This is an **illustrative report template**, not results from an executed experiment.

To avoid unsupported conclusions, final results should answer four questions:

1. **How much?** What is the absolute and relative cost at each load tier, and what is the variance?
2. **Where?** Does the cost sit in dispatch, advice, counters, histograms, tracing, logging, exporters, GC, or queues?
3. **When?** Is overhead stable at normal load yet triggering earlier saturation or p99 spikes during bursts?
4. **At what trade-off?** Is the observability gained worth the resources, risks, telemetry loss, or semantic caveats?

Change only one configuration group per investigation cycle. For instance, if instrumentation is too expensive, try narrowing pointcuts, reducing label cardinality, capping attributes and stack traces, tuning sampling, aggregating locally before batch exporting, and then re-measure under the identical workload. Never optimize by silently dropping mandatory data without policy agreement.

## 12. Common Reasoning Errors

**"In a single-thread test advice cost only 50 ns, so in production it will also cost 50 ns."** False: multi-thread contention, JIT, GC, exporters, I/O, and queues can shift costs dramatically; a microbenchmark answers questions only for its exact setup.

**"Throughput stayed flat, so there is zero overhead."** False: while spare CPU remains, throughput can hold steady even as CPU and tail latency climb; capacity headroom has been eroded.

**"Enabling async logging won't affect requests."** False: enqueueing still costs work; full queues can block or drop; background workers/exporters share machine resources.

**"1% tracing costs exactly 1%."** False: sampling decisions, context propagation, and partial data preparation can still execute on every request.

**"Guarantee 100% logs by leaving queues unbounded when the collector dies."** False: unbounded queues trade away stability for OOM crashes. If audits must not be lost, use durable architectures and resources, or handle failures at the business level.

**"Fleet-wide p99 equals the mean of per-instance p99s."** False: percentiles cannot be added or averaged directly. Merge compatible histograms or distribution sketches using matching conventions.

**"Test A ran in the morning and B in the afternoon, so B being slower proves advice is slow."** Insufficient evidence: environment and background load profiles may have changed. Run repeated paired controls, manage noise, and document conditions.

**"Only check the duration reported by advice itself."** Insufficient: timers inside advice usually exclude dispatch, measurement, export, GC, or external queueing effects. Cross-check client-side and system-wide metrics so you do not observe only what instrumentation chooses to record.

## 13. Practical Checklist

- [ ] Pointcuts and join-point sets verified; advice invocations per logical request are known.
- [ ] Baseline and variant share identical business code, workload, and resource conditions.
- [ ] Warm-up, multiple runs, and sufficient steady-state measurement windows performed.
- [ ] Load generator is not a bottleneck; offered load and achieved throughput are separated.
- [ ] Measured p50/p95/p99, throughput, errors/timeouts, CPU, allocations, GC, and key queues.
- [ ] Observed normal load, peak load, saturation, bursts, and collector failures.
- [ ] Broken down costs across proxy/weaving, counters, histograms, tracing, logging, and exporters.
- [ ] Telemetry buffer limits, backpressure, sampling, series counts, and full-queue policies documented.
- [ ] Business semantics, exceptions, retries, cancellations, and context remain intact.
- [ ] Decision thresholds defined upfront; conclusions include variance and experiment limits.

## 14. Conclusion

**Observation cost is a real system cost**, even when isolated into an aspect or offloaded to background workers. Verify it through controlled comparisons and representative loads, watching tail latency, capacity headroom, CPU, memory, GC, queues, errors, and resilience when telemetry backends degrade. Microbenchmarks reveal single-join-point mechanics; load tests and fault tests reveal overall behavior under real operating regimes. Consider observation satisfactory only when **measurements are accurate, business behavior stays intact, and performance/resource budgets meet operational requirements**.