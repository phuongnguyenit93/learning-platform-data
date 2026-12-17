# Setting Goals for Throughput, Latency, Memory, and Startup Time

Calling a program "fast" or "lightweight" is meaningful only when we know what workload it is serving, from which point to which point it is measured, and what level it must meet. A service can achieve high average throughput yet still leave a group of requests waiting a very long time. A process can use little heap yet exceed the container memory limit due to native memory or page cache. An application can start its process quickly yet take a long time before it is truly ready to receive traffic.

Therefore, performance goals need to describe at least four dimensions:

- **Throughput:** the amount of work completed per unit of time.
- **Latency:** the time from a defined start milestone to a completion milestone.
- **Memory:** the amount and type of memory consumed by a process or workload over time.
- **Startup time:** the time from a launch event to a defined ready state.

Goals must be tied to the workload, environment, measurement conditions, and pass/fail criteria. Without those conditions, a number such as "100 ms", "1,000 requests/s", or "under 512 MB" is easily interpreted differently among development, operations, and users.

This lesson belongs to **RUNTIME_FUNDAMENTALS – Understanding runtimes independent of programming languages**. Runtime here means program and software runtime in general, not belonging to a specific language. The principles apply to executables, services, workers, desktop applications, containers, devices, and distributed systems; specific measurement methods depend on the OS, runtime, architecture, and tools.

## 1. A performance goal is a conditional contract

A good performance goal does not merely state a value. It must specify:

- Which workload is measured: operation type, input size, and request ratio.
- Which environment: CPU, memory limit, OS, runtime, network, and configuration.
- Load level: arrival rate, concurrency, burst, and run duration.
- Measurement milestones: start/end of latency, timing of memory measurement, startup readiness.
- Statistics: average, percentile, peak, rate, or rolling window.
- Correctness conditions: error rate, business outcome, and completion level.
- Acceptance thresholds: target, warning, and hard limit.
- Verification method: benchmark, load test, production metric, or startup test.

For example, "p95 under 200 ms" is still insufficient without knowing which operation, whether measured from the client or server, at what load, whether queuing is included, and over what window.

## 2. The four performance dimensions are interrelated

Throughput, latency, memory, and startup are not independent.

- Increasing concurrency can increase throughput until resources saturate, after which queuing increases latency.
- Caching can reduce latency and increase throughput, but increases memory footprint.
- Warm-up can make startup readiness take longer but reduces the latency of the first request.
- Lowering the memory limit can increase GC or reclaim pressure, driving latency up.
- Spawning more workers can increase parallel processing capability but increases stack, memory, and scheduling overhead.

~~~mermaid
flowchart TD
    W["Workload and goals"]
    T["Throughput"]
    L["Latency"]
    M["Memory"]
    S["Startup / readiness"]
    R["Resources and runtime configuration"]
    W --> T
    W --> L
    R --> T
    R --> L
    R --> M
    R --> S
    T <--> L
    L <--> M
    M <--> S
~~~

A change that improves only one metric may worsen another. Goals must be set as a combination with clear priorities, rather than optimizing individual numbers in isolation.

## 3. Define the workload before setting a target

The workload describes the actual work the program must handle. At minimum, model:

- Operation mix: read/write ratio, query/API, background tasks.
- Input size: small, medium, large, and distribution.
- Arrival pattern: steady, bursty, scheduled, or event-driven.
- Concurrency: number of concurrent requests/tasks.
- Session behavior: short/long-lived connections, cache hit/miss.
- Data shape: record count, object size, payload, and locality.
- Dependency behavior: latency, error rate, and throughput of external services.
- Load timing: peak hours, batch windows, and post-reconnect bursts.

A benchmark using only small payloads or an always-warm cache may produce attractive results but fail to represent production. Derive workloads from telemetry scrubbed of sensitive data, test scenarios, or an agreed-upon load model.

## 4. Baseline and comparison scope

A baseline is the reference result of a version or configuration under defined conditions. It helps determine whether a change genuinely improves performance or causes a regression.

A baseline should record:

- Build ID, commit, or artifact hash.
- Runtime and dependency versions.
- OS, architecture, CPU, and memory limit.
- Configuration and feature flags.
- Dataset/input and workload generator version.
- Warm-up, cache state, and test duration.
- Concurrency/arrival rate and background load.
- Throughput, latency distribution, memory, and startup results.

In A/B comparisons, keep factors outside the variable under test constant. Changing the runtime, machine class, cache, and workload at the same time makes it difficult to isolate the cause of differences.

## 5. What is throughput?

Throughput is the number of work units completed per unit of time. The unit must be tied to a specific operation:

- Requests completed per second.
- Messages processed per second.
- Transactions committed per second.
- Bytes read/written per second.
- Jobs completed per minute.
- Events processed per partition per second.

You must distinguish **offered load/arrival rate** from **completed throughput**. If a system receives 2,000 requests/s but only completes 1,200 requests/s, the remainder may be queued, dropped, or rejected. Looking only at incoming requests exaggerates processing capacity.

Measure successful throughput, total throughput, and error/rejection rate separately. A service should not be considered faster merely because it rejects more requests.

## 6. Throughput, concurrency, and Little's Law

Throughput, the number of operations inside the system, and the time spent in the system are related by Little's Law:

\[
L = \lambda W
\]

Where:

- \(L\): average number of operations in the system (in-flight).
- \(\lambda\): average throughput of the stable system.
- \(W\): average time an operation spends in the system.

For example, if a service completes an average of 500 requests/s and each request spends 0.1 s in the system, the average number of in-flight requests is approximately 50. This is an average relationship under steady conditions, not a formula for predicting percentiles or bursts.

When the arrival rate exceeds service capacity over a sustained period, queues grow. Then latency and memory for waiting requests can also increase even though throughput does not.

## 7. Capacity and saturation point

Capacity is the load level a system can handle while still meeting the set goals. The saturation point is the region where a resource or component becomes the primary limit.

Common limits include:

- CPU utilization or CPU quota.
- Memory limit, heap pressure, or native memory.
- Disk/network bandwidth and IOPS.
- Database connection/session limit.
- Worker/thread/concurrency limit.
- Lock contention and queue capacity.
- Downstream service throughput.
- File descriptors, handles, or kernel resources.

Throughput may scale nearly linearly at low load, then plateau as resources saturate. Pushing load higher does not necessarily produce more throughput; it may only increase queuing, timeouts, and errors.

## 8. Latency requires clear measurement milestones

Latency is the duration between two defined events. For a request, milestones can include:

- Client starts sending.
- Gateway receives the request.
- Server receives the full request body.
- Request is placed into the queue.
- Worker starts processing.
- Downstream call starts/finishes.
- Server sends the response.
- Client receives the full response.

"Server latency" may exclude DNS, connect, TLS, gateway queuing, or response transmission time. "End-to-end latency" usually includes more segments. When setting a target, explicitly state the start and end points.

## 9. Breaking latency down into components

An operation can spend time across multiple steps:

~~~mermaid
flowchart LR
    A["Client / ingress"]
    Q["Queue wait"]
    P["Processing"]
    D["Dependency"]
    R["Response"]
    A --> Q --> P --> D --> R
~~~

It can be broken down into:

- Queueing time.
- Scheduling delay.
- Application processing time.
- Lock/resource wait.
- Network/connect/TLS time.
- Database or downstream time.
- Serialization/deserialization.
- Response transfer.

Total latency can contain sequential and parallel parts. Do not mechanically sum all child spans if they overlap. Distributed traces help identify the critical path and the segments that actually extend end-to-end time.

## 10. Average is not enough: percentiles and tail latency

An average can hide a group of very slow operations. For example, most requests finish in 20 ms while a small fraction take several seconds; the average may still look acceptable.

Commonly used percentiles:

- **p50:** median; half of the samples are faster than or equal to this value.
- **p90:** 90% of samples are at or below this value.
- **p95:** 95% of samples are at or below this value.
- **p99:** 99% of samples are at or below this value.
- **p99.9:** observes the very small tail, requiring a sufficiently large sample size.

Latency goals usually combine p50/p95/p99 and error rate. Tail latency can come from queueing, GC pauses, lock contention, retries, noisy neighbors, or downstream services. A percentile does not reveal the cause; traces/profiles and workload context are needed.

## 11. Histograms, windows, and sample count

To compute meaningful percentiles, the system must collect latency distributions using appropriate histograms or sample data.

Pay attention to:

- Do bucket boundaries have sufficient resolution around the target?
- How are histograms merged across instances?
- Are percentiles computed from raw samples or from lossy aggregates?
- How long is the measurement window?
- Are there enough requests in the window for p99 to be stable?
- Does sampling miss slow or failed requests?
- Do clocks and timestamps share the same semantics?

Do not average per-instance p99 values and call that the fleet-wide p99. Use proper histogram aggregation or an appropriate statistical method.

## 12. SLOs and performance objectives

An SLO (Service Level Objective) is a quantitative goal for a service metric over a time window. A performance objective can be part of an SLO or an internal engineering criterion.

Example:

~~~text
Workload: API read requests, payload <= 32 KB
Load: 400 completed requests/second
Latency: p95 <= 150 ms, p99 <= 400 ms
Errors: server error rate < 0.1%
Memory: container working usage < 1.5 GiB
Startup: readiness <= 20 seconds
Window: rolling 10 minutes, production-like environment
~~~

This is an illustrative example, not a universal recommended threshold. Targets should originate from user experience, dependency budgets, operational cost, and actual capability.

## 13. Error budgets and success conditions

A system cannot optimize latency by dropping slow requests at any cost if doing so increases errors or data loss.

Goals should combine:

- Successful throughput.
- Latency percentiles.
- Error/rejection/timeout rate.
- Correctness and durability.
- Availability.
- Resource consumption.

If an SLO permits a small error rate, the error budget represents the acceptable error allowance within the window. When the budget is consumed rapidly, prioritize reliability and investigate before increasing load or deploying risky changes.

Do not count requests rejected due to overload as fast, successful completions. Separate the outcome statuses.

## 14. Setting a memory budget

A memory goal must define its scope:

- A single process or the entire container/pod.
- Managed heap or the entire process.
- Current, peak, or high-water mark.
- RSS/working set, PSS, or cgroup usage.
- Anonymous, file-backed, shared, or native memory.
- Whether sidecars/workers are included.
- Measured at steady state, burst, or startup.

For example, a service has a 2 GiB container budget, but the main process is only allowed to use 1.4 GiB to leave headroom for sidecars, page cache, and runtime overhead. The budget must reflect how the platform actually enforces memory limits.

Do not use an undefined "RAM" figure. Heap used, RSS, and container memory are different quantities.

## 15. Current, peak, and memory growth

Memory objectives can be set in several ways:

- **Steady-state memory:** the stable level after warm-up.
- **Peak memory:** the highest level during a scenario.
- **Memory growth:** the rate of growth over time or per operation.
- **Per-request memory:** average memory cost or distribution per request.
- **Startup peak:** highest memory during initialization.
- **Headroom:** distance from the hard limit.

A process with a steady RSS of 700 MiB but a startup peak of 1.8 GiB can still OOM when many instances restart simultaneously. Conversely, a very brief high peak may not cause issues if limits and platform policies allow it, though it must be measured and verified.

## 16. Memory budget by component

The total budget can be broken down into components:

~~~text
process_memory_budget =
    managed_heap
  + native_allocations
  + thread_stacks
  + runtime_metadata_and_code
  + mapped_and_shared_pages
  + allocator_overhead
  + safety_headroom
~~~

This is a conceptual decomposition model, not an exact sum of OS metrics because some regions may overlap or be accounted for differently.

Breaking down the budget helps identify owners: application heap, direct buffers, native libraries, thread count, JIT cache, or sidecars. Setting only an aggregate hard limit without a breakdown makes it difficult for engineering teams to know where to optimize.

## 17. Startup time and lifecycle milestones

Startup time must clearly define the start point and end state. Milestones can include:

1. Process creation.
2. Loader mapping the executable and native libraries.
3. Runtime initialization.
4. Module/class/plugin loading.
5. Configuration parsing and validation.
6. Dependency connection and authentication.
7. Cache/index/model warm-up.
8. Worker/listener initialization.
9. Readiness check succeeding.
10. Receiving the first request and completing the first request.

"Process is running" is not synonymous with "service is ready". Readiness is usually a more appropriate milestone for deployment orchestration; first useful response may be more appropriate for user experience.

## 18. Cold start, warm start, and first-request latency

Cold start and warm start have different conditions:

- **Cold start:** the process/runtime or caches are uninitialized; it may need to load modules, compile code, open connections, and read data.
- **Warm start:** some caches, file pages, or runtime state may already be prepared.
- **First-request latency:** the first request may incur JIT compilation, lazy initialization, DNS, connection establishment, or cache population.

Do not report startup time solely from process creation to readiness if users still have to wait for a very slow first request. Startup-to-ready and first-request latency can be set separately.

To benchmark cold start properly, control page cache, image pull, DNS, dependency availability, and runtime state; do not clear caches or restart the environment in ways unrepresentative of production.

## 19. Readiness, liveness, and startup probes

Health checks serve different purposes:

- **Startup probe:** gives the process time to initialize before other checks are applied.
- **Readiness probe:** determines whether an instance can receive traffic yet.
- **Liveness probe:** determines whether a process needs to be restarted because it is no longer functioning properly.

Readiness should reflect serving capability according to the contract. If a service requires a database to serve every request, readiness may check that dependency; however, overly deep or frequent probes can generate load on the dependency itself.

Liveness should not fail simply because a remote dependency is temporarily slow, if restarting the process will not solve the problem. Misconfigured probes can cause restart loops and worsen an outage.

## 20. Startup budget and dependency ordering

A startup budget can allocate time per phase:

| Phase | Example budget | What to control |
| --- | --- | --- |
| Process/loader | 1 s | Binary, library resolution |
| Runtime initialization | 2 s | Runtime host, JIT, metadata |
| Config/validation | 1 s | File/secret access, schema |
| Dependency connect | 5 s | Timeout, retry, DNS/TLS |
| Warm-up | 6 s | Cache/model/index |
| Readiness | 1 s | Health checks and listener |
| Headroom | 4 s | Variance and scheduling |

These numbers only illustrate how to allocate a budget. The total budget does not necessarily equal the sum of all timeouts if some phases run in parallel. Identify the critical path, timeout nesting, and retry policies to avoid unexpectedly prolonged total startup.

## 21. Targets by application type

Different types of software have different priorities:

| Workload type | Common priorities |
| --- | --- |
| Interactive API | Tail latency, error rate, throughput |
| Batch processing | Throughput, completion time, memory peak |
| Desktop application | Time-to-interactive, memory, responsiveness |
| Serverless/short-lived worker | Cold start, first-task latency, per-invocation cost |
| Streaming system | Sustained throughput, lag, memory boundedness |
| Embedded/device runtime | Memory footprint, startup, power, worst-case timing |
| Database/engine | Throughput, p99 latency, cache/memory budget, recovery time |

Do not apply the same target to every workload type. For real-time systems, deadlines and worst-case execution time may matter more than average or p99.

## 22. Load testing: ramping load to find capacity

Load tests must increase load in a controlled manner to determine the point where the system still meets its goals.

Several forms:

- **Baseline/load test:** expected normal load.
- **Stress test:** increase load until goals are no longer met.
- **Spike test:** rapid burst to observe reaction.
- **Soak test:** sustained load to detect leaks, drift, or degradation.
- **Capacity test:** find maximum throughput within latency/error limits.
- **Recovery test:** observe system recovery after load drops or dependencies return.

As load increases, simultaneously record offered rate, completed throughput, queue depth, latency percentiles, error rate, CPU, memory, and downstream saturation. Measuring only maximum throughput may miss that latency crossed its threshold earlier.

## 23. Closed-loop and open-loop workload generators

The workload generator affects results:

- **Closed-loop:** sends a new operation after the previous one completes. When the system slows down, the sending rate automatically drops.
- **Open-loop:** issues operations on a schedule/arrival rate independent of completion time. It simulates continuous incoming load better.

Closed-loop can mask overload because as latency rises, the generator automatically sends fewer requests. This relates to coordinated omission: intervals during which the system should have been processing requests, but the generator did not issue them because it was waiting for responses, may not be properly accounted for in the latency distribution.

Open-loop requires controlling backlog and drop policies so the generator itself does not become a bottleneck. Record both scheduled arrival time and actual start time when evaluating queueing.

## 24. Capacity planning and headroom

Capacity planning relies on expected workload, SLO goals, per-instance resources, and growth/failure scenarios.

Account for:

- Peak traffic and seasonal/burst factors.
- Throughput/latency per machine type.
- Replica count needed for normal and peak load.
- CPU/memory/network headroom.
- N+1 or zone failure.
- Rolling deployment surge.
- Background jobs and operational traffic.
- Downstream quotas and connection limits.

Do not operate continuously right at the saturation point. Headroom absorbs bursts, failovers, GC variation, and partial incidents. However, excessive headroom increases cost; balance according to risk and scaling capability.

## 25. Per-request or per-operation performance budgets

A request can have an overall budget, allocated across layers:

~~~text
end_to_end_latency_budget = 500 ms

gateway_and_queue       = 40 ms
application_processing  = 100 ms
database                 = 180 ms
other_dependencies       = 100 ms
serialization_and_send   = 30 ms
safety_margin            = 50 ms
~~~

These segments are illustrative. If dependencies run in parallel, the critical path budget differs from the arithmetic sum. If a layer retries, account for attempts and backoff. Each service should receive the remaining deadline rather than setting an unrelated fresh timeout.

Budgets can also be set for memory per request, CPU time, bytes transferred, or downstream call count to prevent a single operation from consuming excessive resources.

## 26. Setting targets accounting for variance and failure

Performance in real environments fluctuates due to noisy neighbors, schedulers, network, cache state, garbage collection, and dependencies. Targets should distinguish:

- **Normal operating target:** desired level under normal conditions.
- **Degraded target:** acceptable level when a dependency or zone is degraded.
- **Hard limit:** threshold that must not be exceeded for safety or capacity.
- **Alert threshold:** warning level before violating the goal.
- **Recovery objective:** time/resource level needed to return to normal state.

Do not use a hard limit as the daily operating target. Leave a buffer to alert before the system loses responsiveness.

## 27. Measuring startup and memory during rollout

Rolling deployments can create concurrent startup load: many processes simultaneously loading the runtime, opening connections, warming caches, and receiving traffic. This makes startup time and memory peak quite different from a single instance starting alone.

When testing rollouts, measure:

- Startup-to-ready of each instance.
- First-request latency after readiness.
- Startup memory peak.
- Concurrent connections created.
- Warm-up CPU and I/O.
- Readiness failure rate.
- Traffic distribution during rollout.
- Drain time for old instances.

Jitter, batch size, and max surge can be used to avoid thundering herds. Do not test startup only on a laptop or a single container if production starts dozens of instances simultaneously.

## 28. Regression gates and performance acceptance

A change can be accepted when defined goals remain met. CI or release pipelines can check:

- Throughput does not drop beyond a threshold for a standard workload.
- p95/p99 stays within budget.
- Steady-state and peak memory stay within limits.
- Startup/readiness stays within budget.
- Error rate and correctness do not degrade.
- Results are sufficiently stable across multiple runs.

Avoid gates overly sensitive to shared runner noise. Use dedicated/controlled runners when needed, repeat measurements, store baselines, and fail only when differences exceed a meaningful threshold. Regression gates should have an owner and a process for handling benchmark environment changes.

## 29. Performance objective template

An objective document can use this structure:

~~~text
System / operation:
Business purpose:
Workload profile:
Environment / hardware:
Build and runtime:
Concurrency / arrival rate:

Throughput:
  unit:
  target:
  success/error definition:

Latency:
  start event:
  end event:
  p50 / p95 / p99:
  measurement window:

Memory:
  scope (process/container/fleet):
  metric (heap/RSS/cgroup/etc.):
  steady-state:
  peak:
  headroom:

Startup:
  start event:
  ready event:
  cold/warm condition:
  target percentile:

Correctness / availability:
Test method:
Baseline:
Alert and hard limits:
Owner / review date:
~~~

This template forces target setters to clarify semantics before choosing numbers. If a field is missing, record assumptions and verification methods rather than leaving them implicit.

## 30. Process for setting and verifying performance goals

1. Identify the users or workload to serve and the correct outcome.
2. Model operation mix, input size, arrival pattern, and concurrency.
3. Choose the throughput unit and distinguish offered from completed rate.
4. Define latency start/end events and percentiles/window.
5. Choose memory scope, metric, steady-state/peak, and headroom.
6. Define startup start/end states, cold/warm, and readiness.
7. Record environment, runtime, hardware, configuration, and dependency assumptions.
8. Collect a baseline using a representative workload.
9. Run appropriate load, stress, spike, soak, and startup tests.
10. Simultaneously measure queues, errors, CPU, memory, dependencies, and resource saturation.
11. Set targets, warning thresholds, hard limits, and degraded behavior.
12. Determine capacity/headroom for scale-out, rollout, and failure.
13. Create regression gates and store results with artifact identity.
14. Monitor production SLIs/SLOs and update targets when workload or product changes.

## 31. Misconceptions to avoid

**"High throughput means fast requests."** No. A system can complete many requests while tail latency remains high.

**"Arrival rate is throughput."** No. Incoming requests may be waiting, rejected, or failing; throughput is the completed amount as defined.

**"Average latency is enough for setting goals."** No. Percentiles and error rates reveal the tail and outcomes.

**"Averaging per-instance p99 gives fleet-wide p99."** No. Aggregate histograms or appropriate sample data must be used.

**"Memory is a single number."** No. Heap, RSS, PSS, native memory, and cgroup usage measure different scopes.

**"Process start means startup is complete."** No. Readiness or first useful response may occur later.

**"Increasing concurrency always increases throughput."** No. Once saturated, queues and contention can grow while throughput stays flat.

**"Closed-loop benchmarks always simulate production."** No. They can hide coordinated omission when the system slows down.

**"One benchmark run proves a regression."** No. Workload, environment, run count, and variance must be controlled.

**"Optimizing one metric does not affect others."** No. Caches, pools, workers, and warm-up all involve trade-offs.

**"Targets never need updating after workload changes."** No. Goals must reflect current needs and environments.

## 32. Takeaways

Performance goals must be tied to clear workloads and measurement methods:

1. **Throughput:** amount of completed work, distinguished from arrival/offered load.
2. **Latency:** duration between two defined milestones, examining percentiles and tail.
3. **Memory:** specify process/container/fleet, heap/RSS/cgroup, steady-state/peak, and headroom.
4. **Startup:** define process start, readiness, and first useful response; distinguish cold/warm.
5. **Workload:** describe operation mix, input, burst, concurrency, and dependencies.
6. **Capacity:** find saturation point, queueing, and headroom for failures/rollouts.
7. **Trade-offs:** evaluate throughput, latency, memory, startup, and correctness together.
8. **Verification:** use baselines, repeatable benchmarks/load tests, regression gates, and production SLOs.

A good goal helps everyone understand how much work the system must complete, in how much time, with how much memory, and how long it takes to become ready. When units, workloads, measurement scopes, and acceptance criteria are clearly defined, performance becomes a testable and operable contract applicable to program and software runtimes in general, independent of programming language.
