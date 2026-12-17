# Choosing Latency, Throughput, Memory, and CPU Cost Targets

A Java service can become faster on one metric while getting worse on another. Increasing the number of threads can increase throughput within a certain load range, but worsen p99 latency and memory footprint. Increasing the heap can reduce GC frequency, but bring the container closer to its memory limit. Choosing a collector that prioritizes short pauses can consume more CPU and native memory. Therefore, the first question when measuring performance is not "Which JVM flags do we need?", but "What outcomes must the service achieve, under what workload, and within what resource budget?".

Latency, throughput, memory, and CPU cost are four complementary perspectives. Latency describes the time it takes for an operation to complete. Throughput describes the amount of work completed per unit of time. Memory describes the resources required to hold state and process the workload. CPU cost describes the amount of compute capacity required per operation or over a given interval. A sound runtime decision must balance them according to product goals, SLOs, infrastructure limits, and operational cost.

This lesson belongs to the **Performance Measurement** chapter of the **RUNTIME_JVM_RUNTIME** module. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to threading mechanisms and resource management; it also covers practical reading of GC logs, thread dumps, heap dumps, and Java Flight Recorder to explain failures and optimize the runtime.

After this lesson, you will be able to:

- Distinguish between latency, response time, throughput, concurrency, and capacity.
- Choose latency percentiles appropriate for user experience and SLOs.
- Understand queueing, saturation, Little’s Law, and the relationship between concurrency and throughput.
- Measure CPU utilization, CPU time/request, and CPU cost per unit of work.
- Distinguish between heap used, live set, committed, RSS, and container memory.
- Understand allocation rate, GC overhead, direct memory, and native memory.
- Select priority targets based on workload type and business requirements.
- Design appropriate workloads, baselines, benchmarks, and load tests.
- Read trade-offs when optimizing one metric degrades another.
- Write a verifiable performance objective and guardrails.

## 1. Starting from service goals

Performance is a property of a service under specific usage conditions. The same application may need different profiles depending on the environment: an interactive API needs fast responses; a batch worker needs to finish data before a deadline; a stream processor needs to sustain steady throughput; a utility process needs a low footprint and fast startup.

Describe goals in terms of outcomes that users or dependent systems care about:

- How soon must users receive a response?
- How many requests or records per second must the system handle?
- How large can peak traffic and bursts be?
- How much CPU is a single request or record allowed to consume?
- How much memory and CPU is allocated to the process?
- How fast must the service scale up/down or restart?
- When load exceeds capacity, how should the system reject, queue, or degrade?

### Goals must have conditions

"p99 under 200 ms" is incomplete without specifying the endpoint, traffic mix, concurrency, region, dependencies, and measurement window. "10,000 requests/second" is also incomplete without stating error rate, payload, latency, and resource consumption.

A verifiable objective typically includes:

1. Metric and unit.
2. Operation or service scope.
3. Workload and environment.
4. Target threshold or range.
5. Observation window.
6. Correctness, reliability, and cost guardrails.

## 2. Latency, response time, and the components of a request

**Latency** is the time an operation takes to complete between defined start and end points. For an API, users usually care about the time from sending a request to receiving a response. In internal systems, it is necessary to distinguish processing time within a service from end-to-end time across multiple services.

A request can pass through multiple stages:

~~~text
Client
  |
  v
Network / gateway
  |
  v
Queue wait
  |
  v
Application processing
  |       |        |
  |       |        +--> CPU / JIT / allocation / GC
  |       +-----------> Lock / executor wait
  +-------------------> Database / downstream I/O
  |
  v
Serialization / response
  |
  v
Network back to client
~~~

Total response time can include network, gateway, queueing, application work, dependency wait, and serialization. Optimizing CPU inside the JVM only affects a portion of the total time.

### Decomposing latency

Use tracing or instrumentation to measure key spans:

- Queue wait before a worker starts.
- Code execution time inside the service.
- Time waiting on locks or executors.
- Time spent calling databases/brokers/downstream services.
- Serialization/deserialization time.
- Network and gateway overhead.

Do not arbitrarily sum nested spans because some spans may include child span durations. Understand how the tracing tool calculates duration.

### Operation latency vs. dependency latency

An endpoint can have a high p99 even when Java methods consume only a few milliseconds of CPU, because requests are waiting on a connection pool or database. In that case, micro-optimizing a method may not change the user experience.

## 3. Percentiles: p50, p95, p99, and tail latency

Latency usually has a skewed distribution: most requests are fast, while a few requests are very slow. The average does not adequately describe the tail.

- **p50:** 50% of operations complete at or below this value; usually represents the median experience.
- **p95:** 95% of operations complete at or below this value; useful for tracking the slow request group.
- **p99:** 99% of operations complete at or below this value; sensitive to tail behavior.
- **p99.9:** focuses deeper on very slow requests and requires a sufficiently large sample size.
- **Maximum:** the slowest request in the window; very sensitive to outliers and sample size.

### Why percentiles matter

For example, an API has a p50 of 35 ms, a p95 of 90 ms, and a p99 of 900 ms. The average might still look acceptable, yet a small group of users experiences responses near one second. If the SLO is set at p99, optimizing the average is not enough.

### Sufficient sample size is required

Tail percentiles require a sufficient number of requests. With only a few hundred requests, p99 is estimated from very few observations and fluctuates easily. Record sample count and measurement duration alongside percentiles.

### Do not average percentiles across instances

The p99 of instance A and the p99 of instance B cannot simply be summed or averaged to produce a fleet-wide p99. Histograms or raw observations must be merged properly.

### Histograms and buckets

Histograms allow merging latency distributions across instances. Buckets need sufficient resolution around the SLO threshold. Buckets that are too wide can hide small but meaningful regressions.

## 4. Throughput and capacity

**Throughput** is the number of operations completed per unit of time, such as requests/second, records/second, or jobs/hour.

Distinguish between:

- Offered load: the amount of work sent to the system.
- Accepted rate: the amount of work accepted by the system.
- Completion throughput: the amount of work completed.
- Successful throughput: the amount of work completed correctly, excluding errors as defined by business semantics.

If the system returns errors quickly, completion rate can be high while successful throughput is low.

### Capacity

Capacity is the load level the system can handle while maintaining SLOs and guardrails. Capacity is not simply the highest throughput ever achieved. If throughput increases while p99 violates the SLO or the error rate spikes, that is not useful capacity.

### Throughput curve

As offered load increases, throughput usually increases until a resource saturates. Beyond that point, throughput may plateau or drop while queues and latency grow.

~~~text
Throughput
   ^
   |                 _________
   |              __/
   |           __/
   |        __/
   |_______/____________________> Offered load
                    saturation
~~~

This curve only illustrates a common shape. Each system has a different saturation point and overload behavior.

### Measuring throughput properly

- Count completed operations, not just sent operations.
- Distinguish success/error/timeout/retry.
- Keep the workload mix stable when comparing.
- Record resource consumption alongside throughput.
- Monitor queue depth and backlog.
- Measure both peak and steady-state.

## 5. Concurrency, queueing, and Little’s Law

Concurrency is the number of operations actively being processed or in flight in the system at the same time. High concurrency can help hide I/O wait time, but also increases queueing, memory retention, lock contention, and pressure on dependencies.

Little’s Law describes the relationship in a stable system:

\[
L = \lambda W
\]

Where:

- L is the average number of operations inside the system.
- λ is the average throughput/arrival rate in steady state.
- W is the average time an operation spends in the system.

For example, if a system completes 500 requests/second and the average time in the system is 0.2 seconds, the average number of in-flight requests is approximately 100.

This is a statistical relationship for a stable system, not a formula to automatically choose a thread pool size. It helps explain why rising latency increases the number of in-flight requests and the amount of state that must be retained.

### Queueing and saturation

When the arrival rate approaches or exceeds service capacity, queues can grow rapidly. Requests retain payloads, contexts, futures, buffers, or object graphs while waiting, increasing memory usage. Long queues also degrade latency even when CPU is not necessarily fully busy.

### Bounded queues and backpressure

An unbounded queue can turn overload into memory exhaustion. Use bounded queues, timeouts, rejection, or backpressure according to service semantics. When unable to process more, controlled early rejection is usually safer than holding unbounded requests.

## 6. Open-loop and closed-loop workloads

The request generation model affects how a load test reflects the system.

### Closed-loop

A client sends the next request after the previous request completes. When the service slows down, the sending rate drops with response time. This model suits some systems with a fixed number of clients, but can mask overload because the load generator automatically reduces offered load.

### Open-loop

The load generator emits requests at a defined arrival rate, more independent of response time. This model is suited for simulating continuously arriving traffic and observing queueing when the service falls behind.

### Coordinated omission

If a load generator only issues a new request after an old request completes, intervals during which the service is stalled may not be fully reflected in latency samples. This is coordinated omission: the measurement omits requests that should have been sent while the system was stalled.

Choose tools and modes that can properly record scheduled send time, actual send time, and response time. Reports must clearly state how latency was measured.

### Choosing a model based on the question

- An API receiving traffic from many independent clients: consider open-loop.
- A worker pool processing a finite set of tasks: closed-loop may describe actual concurrency.
- An interactive system based on active user count: a user/session model with think time may fit.
- Batch jobs: measure records/second, completion time, and backlog.

## 7. CPU utilization and CPU cost

CPU utilization indicates how busy the CPU is over an interval. It does not indicate how much CPU a single request consumes, nor does it prove by itself that CPU is the bottleneck.

### CPU metrics to distinguish

- Process CPU utilization: the fraction of CPU the process is using.
- Container CPU usage: CPU accounted for by cgroups.
- Host CPU utilization: machine-wide CPU usage.
- CPU time: actual CPU time spent running for the process/thread.
- CPU throttling: time the container is throttled due to quota.
- CPU per request: CPU time attributed to each completed operation.
- CPU per record/job: compute cost per unit of work.

### CPU cost per operation

An effective way to measure this is:

\[
CPU/op = \frac{\text{CPU time in window}}{\text{completed operations in window}}
\]

Units can be CPU-milliseconds/request or CPU-seconds/1,000 records. Calculate using successful operations if the goal is cost per useful unit of work.

### Why utilization alone is misleading

- 100% CPU can be application code, GC, JIT, spin loops, or agents.
- 30% CPU can still experience throttling if the container is only allocated a fraction of cores or has quota burst behavior.
- Low CPU with high latency may indicate I/O wait, lock wait, queueing, or a dependency bottleneck.
- Lower CPU utilization may be due to dropped throughput, not more efficient code.

### CPU-seconds and cost

If two versions process the same number of requests, the version using fewer CPU-seconds can reduce compute cost. However, you must also check latency, error rate, memory footprint, and required replica count.

## 8. CPU quota and throttling in containers

Containers can be CPU-limited by quota/period or cpuset. The CPU count visible on the host is not necessarily the CPU capacity the process is allowed to use.

### Factors to record

- CPU request and limit in orchestration.
- cgroup quota/period.
- cpuset.
- JVM available processors.
- Container CPU usage.
- Throttled periods and throttled time.
- Host CPU pressure.

### JVM container awareness

HotSpot can read certain container limits depending on JDK/vendor/version and cgroups. Verify what processor count and memory limit the JVM perceives using runtime diagnostics, `VM.info`, and metrics. Do not blindly infer them from deployment YAML.

### ActiveProcessorCount

The `ActiveProcessorCount` option can control the number of processors the JVM uses for some internal decisions. It does not create extra CPU and does not bypass cgroup quotas. Only set it when you have proven the JVM detects the wrong CPU capacity or when you intentionally need to limit internal concurrency.

### Throttling skews benchmarks

If the candidate is throttled more than the baseline, differences in throughput/latency may be due to quota or noisy neighbors. Record throttled time alongside CPU/request and application results.

## 9. Memory: not just the heap

Memory is a budget made up of multiple components. The Java heap holds objects; the JVM process also uses metaspace, code cache, thread stacks, direct buffers, JNI/native allocations, memory-mapped files, and shared libraries.

### Different metrics

| Metric | Meaning |
|---|---|
| Heap used | Object memory currently in use according to JVM metrics |
| Live set | Objects still reachable after an appropriate collection |
| Heap committed | Heap the JVM has committed for use |
| Heap max | Maximum heap limit |
| Metaspace | Off-heap class metadata |
| Direct memory | Backing memory for direct buffers |
| RSS | Resident pages of the process according to the OS |
| PSS | Shared resident pages allocated proportionally |
| Cgroup memory | Memory accounting at the container/cgroup scope |

Do not sum metrics from different scopes to create a bogus total memory number. Know the measurement source and definition.

### Low heap used but high RSS

This can be caused by direct buffers, thread stacks, metaspace, code cache, native libraries, mapped files, or shared pages. Cross-check JMX, `BufferPoolMXBean`, NMT, `smaps`, and cgroup metrics.

### GC does not guarantee RSS decreases

GC reclaims objects, but the JVM/allocator may retain committed regions for reuse. RSS may not drop immediately. This is not automatically a memory leak.

## 10. Allocation rate, live set, and GC overhead

Two applications with the same max heap can have very different GC behavior.

- Allocation rate: amount of object memory created per unit of time.
- Live set: objects remaining reachable after collection.
- Promotion rate: amount of objects moved to longer-lived regions according to the collector model.
- GC frequency: frequency of collections.
- Pause time: time the application is paused due to collections/related safepoints.
- GC CPU: CPU spent on collector work.
- Reclaimed bytes: capacity reclaimed according to collector metrics/logs.

### High allocation rate

Many short-lived objects can make young collections occur frequently. Reducing allocation can reduce GC work, but you must check whether the code change increases retained heap or CPU cost.

### High live set

Reachable objects occupy heap after GC. Increasing `Xmx` does not eliminate retention; it may only delay hitting the limit. Use heap dumps, dominator trees, and path to GC roots to find the cause when needed.

### GC overhead

Do not measure pauses alone. Concurrent collectors can reduce stop-the-world pauses while consuming more CPU and native memory. A better latency profile may come at the cost of higher CPU usage or lower capacity.

## 11. How CPU cost, memory, and latency relate

A runtime change often creates ripple effects.

| Change | Potential benefit | Potential cost/risk |
|---|---|---|
| Increase heap | Fewer collections in some workloads | Higher RSS/commit, container OOM |
| Switch collector | Pause/throughput changes by workload | GC CPU, native memory, tuning complexity |
| Increase thread count | Hides I/O wait, increases concurrency | Stack memory, queueing, context switches, downstream overload |
| Increase queue capacity | Absorbs short bursts | Request retention, tail latency, memory growth |
| Add cache | Reduces CPU/I/O on hits | Retained heap, invalidation, contention |
| Use direct buffers | Reduces copying or fits I/O APIs | Native memory, lifecycle/cleanup |
| Reduce allocation | Can reduce GC work | Code complexity or object retention |
| Increase batch size | Reduces per-record overhead | Peak memory, per-batch latency, recovery cost |

### Local optimization can worsen the whole

Reducing a method's latency can make requests reach the database faster, but if concurrency increases and database capacity does not, downstream queues can grow longer. Optimizing one component requires measuring the full request path.

### Shifting bottlenecks

When one bottleneck is removed, the next bottleneck can become prominent. After reducing parsing CPU, a service may become database-bound. After reducing GC pauses, p99 may be dominated by locks or network.

## 12. SLOs, SLAs, and error budgets for performance

An SLO is a measurable internal target; an SLA is a commitment to customers or partners; an error budget is the allowable level of violations within a window according to organizational policy.

### Example SLOs

- 99% of requests to critical endpoints complete under 300 ms over a 30-day window.
- Minimum successful throughput of 800 requests/second at the defined peak profile.
- Error rate under 0.1%.
- Peak container memory under 80% of the limit during the standard workload.
- CPU-seconds per 1,000 requests does not exceed budget.
- Startup-to-ready under 20 seconds.

These thresholds are only examples. Use the service's real requirements to choose them.

### Do not optimize a single SLO in isolation

If p99 improves while error rate rises, the service may fail its overall SLO. If throughput rises while CPU cost doubles, operational cost may become unacceptable.

### Guardrails

Guardrails are metrics that must stay within limits when testing an optimization. For example, p99 must decrease while error rate, peak memory, and CPU/request must not exceed thresholds. Define guardrails before the experiment to avoid picking favorable metrics after seeing results.

## 13. Choosing priority metrics by service type

There is no single priority order. Choose a leading metric based on business impact, then set the other metrics as guardrails.

| Service type | Leading metric | Key guardrails |
|---|---|---|
| Interactive API | p95/p99 latency | Error rate, throughput, CPU/request, memory |
| High-traffic public API | Successful throughput | p99, saturation, cost/request |
| Batch worker | Completion time or records/second | Correctness, peak memory, retry/recovery |
| Stream processor | Events/second and consumer lag | Processing latency, duplicate/loss, CPU/memory |
| Cache service | Hit ratio and request latency | Memory, eviction, consistency, CPU |
| Search/indexing | Query p99 or indexing throughput | Heap/live set, disk I/O, CPU |
| Startup-sensitive service | Time-to-ready and first-request latency | Steady-state throughput, footprint |
| Cost-sensitive worker | CPU-seconds/record and memory-hours | Deadline, error rate, backlog |

### Interactive API

Users feel response times and errors. Prioritize latency percentiles and successful response rate. Throughput still matters to ensure the service withstands peak traffic without building long queues.

### Batch worker

Batches are usually evaluated by completion time or records/second. A batch can tolerate higher latency than an API if the completion deadline is met and peak memory is safe. Measure checkpoints, retries, and recovery time on worker restart.

### Stream processor

High throughput is not enough if consumer lag grows continuously. Monitor processing latency, lag, ordering, duplicates/loss, and catch-up time after bursts.

### Cost-sensitive service

If the goal is cost reduction, measure CPU-seconds and memory-hours per unit of useful work. Do not reduce replicas or heap to the point where error rate and tail latency violate SLOs.

## 14. CPU cost per request and cost per unit of work

CPU cost helps compare resource efficiency between two versions or configurations.

### Basic formula

If within a measurement window the process uses 120 CPU-seconds and completes 60,000 successful requests:

\[
CPU/request = \frac{120}{60\,000} = 0.002 \text{ CPU-seconds}
\]

That is about 2 CPU-milliseconds per successful request.

This can be normalized:

\[
CPU/1000\ requests = \frac{CPU\ seconds}{successful\ requests} \times 1000
\]

### Must be calculated with useful output

If the candidate returns errors faster, CPU/request may drop while successful throughput also drops. Therefore, the denominator should be successful operations according to business semantics, while reporting errors/timeouts separately.

### Attributing CPU

With multiple processes in the same container, isolate processes or use properly scoped cgroup metrics. For multi-instance services, total CPU cost can be calculated fleet-wide, provided the same window and workload type are used.

### CPU utilization and CPU cost can move in opposite directions

A candidate may have higher CPU utilization yet complete more requests, lowering CPU/request. Or utilization may be lower because throughput dropped. Looking only at utilization leads to wrong conclusions.

## 15. Memory cost per request and footprint

Memory can be viewed in several ways:

- Fixed footprint when the process is idle.
- Peak memory during warm-up or traffic bursts.
- Heap live set after GC.
- Allocation bytes/request.
- Native/direct memory.
- RSS/PSS and cgroup memory.
- Memory-hours across replicas and time.

### Allocation bytes/request

\[
Allocation/request = \frac{\text{bytes allocated in window}}{\text{completed requests}}
\]

This metric helps identify code creating many objects per request. However, allocation is not retained memory. Objects may be reclaimed quickly; conversely, caches or queues can retain objects long-term even with a low allocation rate.

### Memory-hours

A service running 10 replicas, each holding an average of 2 GiB for 24 hours, consumes approximately 480 GiB-hours on a capacity-times-duration basis. Monetary cost conversion depends on platform and instance type.

### Peak matters for limits

Container OOMs are usually tied to peaks or memory pressure, not just averages. Track peak cgroup memory and headroom during warm-up, GC, batches, cache fills, and traffic bursts.

### RSS is not heap

Cross-check heap used/committed with metaspace, code cache, thread stacks, direct buffers, JNI/native, mapped files, and shared pages. If heap is stable while RSS grows, expand the investigation to off-heap and OS mappings.

## 16. Cost efficiency and capacity planning

Capacity planning answers how many resources the system needs to meet the target workload. Cost efficiency measures the amount of resources needed per unit of work.

### Some efficiency metrics

- CPU-seconds / 1,000 successful requests.
- GiB-hours / 1 million records.
- Cost / completed transaction.
- Successful requests / vCPU.
- Records / GiB-hour.
- Peak memory / replica.
- Throughput at the p99 latency limit.

### Capacity is not just the maximum throughput point

Choose an operating point before saturation so the system retains headroom for bursts, GC, noisy neighbors, and dependency incidents. Running continuously at 100% CPU or with full queues can cause latency and reliability to degrade rapidly.

### Headroom

Headroom is the reserve capacity buffer. The required amount depends on traffic variability, autoscaling delay, recovery time, dependency limits, and SLOs. Do not apply a single fixed percentage across every service.

### Autoscaling

Autoscalers can react to CPU, memory, queue depth, or custom metrics. If the scaling signal lags behind a traffic burst, queues can build before new replicas are ready. Measure startup-to-ready and warm-up time alongside scaling behavior.

## 17. Designing an appropriate measurement workload

Benchmark results are only meaningful within the scope of the tested workload.

### Describing the workload

Specify:

- Request/operation mix.
- Payload sizes and distribution.
- Dataset and cardinality.
- Cache warm/cold state.
- Arrival rate, concurrency, and bursts.
- Read/write ratio.
- Error/retry ratio.
- Dependency latency and connection pool.
- Duration, warm-up, and steady-state window.

### Representative workloads and boundary workloads

Test normal, peak, burst, large payload, high cardinality, cold cache, slow dependency, and failure/retry paths. An optimization may work well on common inputs while causing memory spikes on large inputs.

### Open-loop/closed-loop

Choose the load model based on the traffic pattern. Record offered rate, actual completion rate, queue depth, and coordinated omission handling. Ensure the load generator has enough capacity so it does not become a bottleneck.

### Reproducibility

Save artifacts, JDK, flags, container limits, dataset, commands, tool versions, and raw results. Run baseline and candidate under equivalent conditions.

## 18. JMH, load tests, and production measurement

The three measurement approaches answer three different questions.

| Method | Suitable question | Limitations |
|---|---|---|
| JMH microbenchmark | Which Java method/operation is faster? | Does not fully simulate services/dependencies/queues |
| Load test | How does the service behave under traffic? | Depends on workload, environment, and load generator |
| Production telemetry | What is the real behavior under live traffic? | Harder to control variables; requires safe rollout |

### JMH

Use JMH to compare narrow code paths, control warm-up, forks, and measurements, and avoid dead-code elimination. Do not infer an entire API's p99 directly from a microbenchmark.

~~~java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class TransformBenchmark {
    private byte[] input;

    @Setup(Level.Trial)
    public void setup() {
        input = createRepresentativeInput();
    }

    @Benchmark
    public int transform() {
        return transformInput(input);
    }
}
~~~

This is an illustrative skeleton; `createRepresentativeInput` and `transformInput` represent application logic. Results must be consumed to avoid the compiler eliminating unobservable work.

### Load test

Use a production-like workload to measure latency distribution, throughput, CPU, memory, queues, and dependencies. Keep the environment fixed or record any differences.

### Production telemetry

Use canary/A-B testing or small-percentage rollouts to verify on real traffic. Compare the same endpoint group, tenant, region, instance class, and traffic mix. Define rollback thresholds before starting.

## 19. Warm-up, JIT, and distinguishing cold-start from steady-state

The Java runtime changes over time after process startup.

Cold-start can include:

- JVM process startup.
- Class loading and initialization.
- Dependency injection and framework scanning.
- Connecting to databases/brokers.
- TLS setup.
- JIT compilation and profile collection.
- Cache population.

Steady-state is measured after these mechanisms have stabilized.

### Do not mix the two questions

If a service is long-lived, steady-state throughput may be the primary goal. If processes scale-to-zero or jobs are short-lived, startup and first-request latency can be just as important as steady state.

### Warm-up must be representative

Warming up with small inputs or a single request type can produce a JIT profile unlike production. Use a workload close to the real distribution and explicitly record warm-up duration.

### Forks and process isolation

JMH forks isolate JVM state across runs. Service load tests should also use fresh baseline processes or a consistent warm-up procedure when comparing candidates.

## 20. Analyzing results and avoiding false conclusions

When comparing two configurations, do not look at a single metric in isolation.

### Example results table

| Metric | Baseline | Candidate | Assessment |
|---|---:|---:|---|
| p50 latency | 40 ms | 38 ms | Better |
| p99 latency | 180 ms | 240 ms | Worse |
| Successful throughput | 900 req/s | 980 req/s | Better |
| Error rate | 0.05% | 0.08% | Worse |
| CPU/request | 2.4 ms | 2.1 ms | Better |
| Peak cgroup memory | 4.8 GiB | 5.7 GiB | Worse |

The candidate has better throughput and CPU/request, but worse p99, error rate, and peak memory. The decision depends on SLOs and guardrails; if p99 or memory exceeds thresholds, you cannot keep the configuration based on throughput alone.

### Noise and effect size

Repeat benchmarks/load tests. Examine distributions and variance. An improvement smaller than the noise is not solid evidence.

### Compare equivalent windows

Baseline and candidate need the same duration, warm-up, request mix, cache state, and dependency conditions. If one run had easier traffic, conclusions are biased.

### Correlation is not causation

CPU increasing alongside latency does not prove CPU caused the latency. Use profiles/traces to determine where requests spend time. A GC pause occurring at the same time as a p99 spike must also be checked to see if pauses are long enough and frequent enough to explain the spike.

## 21. Example: choosing targets for an interactive API

Suppose a user-facing API has an SLO of p99 under 300 ms, error rate under 0.1%, and peak of 1,000 successful requests/second.

### Baseline

Measure p50/p95/p99, throughput, error rate, CPU/request, throttling, heap live set, allocation, GC pauses, RSS, direct memory, and database latency.

Suppose p99 rises to 700 ms at peak traffic, CPU is only 55%, GC pauses are low, and queue wait and database connection wait increase.

### Hypothesis

The main bottleneck may be in the connection pool or concurrency exceeding database capacity, not the collector.

### Experimental changes

- Limit concurrency and queues.
- Tune the connection pool within database limits.
- Add appropriate timeouts and backpressure.
- Keep the current collector/heap in the first experiment.

### Decision metrics

p99, successful throughput, error rate, queue wait, pool wait, database utilization, CPU/request, and peak memory.

If p99 drops and successful throughput meets the target without worsening errors/memory, keep the change. If throughput falls below target, continue tuning the operating point or increase dependency capacity.

## 22. Example: choosing targets for a batch worker

A worker processing large files needs to complete within 45 minutes. The primary targets are records/second and completion time; peak memory must not exceed the 5 GiB container limit.

### Baseline

Record records/second, completion time, CPU-seconds/record, allocation bytes/record, heap live set, GC CPU, pauses, direct buffers, RSS/cgroup peak, and downstream rate.

### Options

- Increase batch size: can reduce per-record overhead but increases peak memory.
- Increase worker count: can increase throughput but increases queues, stacks, and dependency load.
- Reduce allocation: can reduce GC work, but avoid overly complex code or long-lived object retention.
- Switch collector: should only be tried when GC evidence shows the collector dominates completion time.

### Decision metrics

Completion time, successful records/second, CPU-seconds/record, peak cgroup memory, GC overhead, errors/retries, and checkpoint recovery time.

Choose a configuration that meets the deadline with safe headroom. Do not pick the largest batch size if it causes OOM kills or makes recovery too expensive.

## 23. Example: cost-sensitive service

A continuously running worker has high enough throughput, but high compute cost.

### Goal

Reduce CPU-seconds per 1,000 successful records and memory-hours per 1 million records while maintaining completion deadlines and error rates.

### How to measure

- Record total CPU time and successful records.
- Measure memory footprint over time.
- Measure allocation, GC CPU, and direct memory.
- Monitor replica count and autoscaling.
- Record workload mix and dependency latency.

### Trade-offs

Reducing concurrency can lower peak memory and throttling, but prolong completion time. Increasing batch size can reduce CPU overhead, but increase peak memory. Compare cost per unit alongside deadlines rather than optimizing one side only.

## 24. Process for choosing and prioritizing targets

1. **Identify users and business outcomes.** Do users need fast responses, does a batch need to finish on time, or does the system need lower cost?
2. **Write SLOs and guardrails.** Choose latency percentiles, successful throughput, error rate, peak memory, and CPU cost.
3. **Describe the workload.** Request mix, payload, concurrency, arrival model, cache, dependencies, and peak.
4. **Measure the baseline.** Use the same artifact/JDK/environment and record all relevant metrics.
5. **Find bottlenecks.** Combine traces, JFR, GC logs, thread dumps, heap/NMT, and OS metrics.
6. **Pick one leading objective.** Keep remaining metrics as guardrails.
7. **Test controlled changes.** One primary factor, same workload, multiple runs.
8. **Evaluate benefits and costs.** Inspect percentiles, throughput, CPU/request, peak memory, correctness, and noise.
9. **Controlled rollout.** Canary, dashboards, stop criteria, and rollback.
10. **Document the decision.** Record configurations, evidence, trade-offs, and rationale for keeping/rejecting.

## 25. Metric selection checklist

### Before measuring

- [ ] Business goal is described.
- [ ] SLOs and guardrails have metrics, units, and windows.
- [ ] Workload, payload, concurrency, and arrival model are clear.
- [ ] Dependencies and resource limits are recorded.
- [ ] Baseline includes JDK, flags, image, and artifact identity.
- [ ] Load generator has sufficient capacity.

### During measurement

- [ ] Latency includes p50/p95/p99 and sample count.
- [ ] Throughput distinguishes offered, completed, and successful.
- [ ] Errors/timeouts/retries are recorded.
- [ ] CPU utilization is paired with CPU/request and throttling.
- [ ] Heap/live set/allocation/GC are tracked.
- [ ] RSS/PSS/direct/native/cgroup memory are distinguished.
- [ ] Queue depth, concurrency, and dependency wait are observed.
- [ ] Cold-start and steady-state are measured separately when needed.

### When making decisions

- [ ] Results are repeatable and exceed noise.
- [ ] Leading metric meets the target.
- [ ] Guardrails are not violated.
- [ ] Correctness and business outcomes are preserved.
- [ ] CPU/memory cost and capacity are calculated.
- [ ] Canary, rollback threshold, and decision record are in place.

## 26. Self-check exercises

### Exercise 1: Good average but bad p99

An API's average latency drops by 15%, but p99 increases from 250 ms to 900 ms.

**Question:** Why can't we conclude the candidate is better? Which metrics and traces should be inspected?

**Hint:** Queue wait, locks, GC, dependency tail, histograms, and error rate.

### Exercise 2: High throughput but rising errors

The candidate processes 1,500 requests/second compared to 1,200 in the baseline, but error rate rises from 0.05% to 2%.

**Question:** What is the successful throughput? Does it meet target capacity?

**Hint:** Distinguish offered/completed/successful throughput and apply the error guardrail.

### Exercise 3: Low CPU utilization but high latency

CPU is only 35%, p99 violates the SLO, and queue depth is growing.

**Question:** Which bottlenecks could explain this symptom? How should thread dumps/JFR/traces be used?

**Hint:** I/O wait, connection pool, locks, downstream services, and executor queues.

### Exercise 4: Lower CPU cost but higher memory

The candidate reduces CPU-seconds/request by 20%, but RSS increases by 1.5 GiB and the container nears its limit.

**Question:** Which memory areas need inspection? When is this trade-off acceptable?

**Hint:** Heap live set, direct buffers, metaspace, thread stacks, native memory, and peak cgroup usage.

### Exercise 5: Choosing a load model

A service receives traffic from many independent clients. A closed-loop load test creates no queueing even though production frequently overloads.

**Question:** Why? How would you change the load model and latency recording?

**Hint:** Open-loop, independent arrival rate, and coordinated omission.

### Exercise 6: Cost-sensitive batch worker

A batch completes in 30 minutes but uses a lot of CPU. Reducing worker count lowers CPU cost, but the batch takes 60 minutes, missing the 45-minute deadline.

**Question:** Which configuration meets the goal? Which metrics should be optimized next?

**Hint:** The deadline is a guardrail; test batch size/algorithm/allocation instead of only reducing concurrency.

### Exercise 7: Writing a performance objective

Pick a Java service and write an objective covering latency or completion time, successful throughput, peak memory, CPU cost, workload, and guardrails.

**Question:** How would you prove the objective is met in staging and production?

**Hint:** Baseline, representative load model, multiple runs, canary, and post-deploy telemetry.

## 27. Key takeaways when choosing performance targets

Four metric groups answer four different questions:

1. **Latency:** How long does an operation take, and does the tail of the distribution meet user experience/SLOs?
2. **Throughput:** How much useful work does the system complete per unit of time, and is there headroom before saturation?
3. **Memory:** How much memory does the process/cgroup need in steady state and at peak, including both heap and native/off-heap?
4. **CPU cost:** How much compute capacity does each successful operation consume, and does that cost fit capacity/budget?

Do not pick targets from a single dashboard or a single benchmark run. Start from business outcomes, describe the workload and environment limits, measure a baseline with clearly defined metrics, then pick one leading target along with guardrails. A configuration is only truly good when latency, successful throughput, memory, and CPU cost meet service priorities while correctness, reliability, and operability remain intact.
