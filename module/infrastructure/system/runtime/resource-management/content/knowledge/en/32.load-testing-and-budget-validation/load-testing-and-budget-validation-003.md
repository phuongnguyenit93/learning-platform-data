# Load Testing, Stress Testing, Spike Testing, and Soak Testing

## 1. Why Perform Load Testing and Resource Budget Validation?

A service may run fine with a few test requests yet degrade under thousands of concurrent requests, a sudden traffic surge, or a workload lasting many hours. As load increases, the system does not just need sufficient CPU. It must also maintain enough heap and native memory, threads, file descriptors, sockets, connection pools, executor workers, queues, and buffers to complete work within committed latency bounds.

Load testing answers the following questions:
- How many requests/second can the system serve at the target quality level?
- How do latency and error rate change as concurrency grows?
- Which resource hits its limit first: CPU, heap, direct memory, threads, sockets, connection pools, or downstream?
- When load exceeds capacity, does the system degrade gracefully or exhaust resources?
- After a burst or prolonged load, does the system recover to baseline?
- Is current capacity sufficient for peak traffic and expected headroom?

The four common test types are load test, stress test, spike test, and soak test. They can use the same workload while answering different questions. Objectives, duration, load profile, SLOs, and stop criteria must be designed before running.

## 2. Load Test: Verifying Expected Load

A load test examines the system under expected load in normal or near-normal operating conditions. The goal is to confirm the service meets SLOs at design traffic, measure steady throughput, and validate resource budgets.

Example:
- Normal traffic: 300 requests/second.
- Expected peak: 700 requests/second.
- Transaction mix: 60% read, 30% write, 10% report.
- Steady-state hold duration: 30 minutes.
- Objectives: p95 latency under 300 ms, error rate under 0.5%, no continuously growing queue backlog.

These numbers are illustrative only. Real SLOs must come from the service's contracts and traffic profiles.

A load test must measure both business outcomes and resources. If target RPS is achieved while connection pool pending grows indefinitely, heap fails to return to baseline, or CPU throttling persists continuously, the system has not been proven safe.

## 3. Stress Test: Finding Limits and Degradation Behavior

A stress test pushes load past design levels to find the saturation point, failure boundary, and overload behavior. The goal is not to force the system to run forever, but to determine:
- Maximum capacity that still satisfies SLOs.
- Which resource hits its limit first.
- When limits are exceeded, whether the system rejects/applies backpressure or keeps accepting work until memory/threads are exhausted.
- Whether the system recovers automatically after load drops.
- Whether restart, scaling, or manual intervention is needed to recover.

A simple profile can step load upward: 50%, 75%, 100%, 125%, 150%, 200% of expected capacity. Hold each step long enough for queues, pools, and latency to reveal trends.

A stress test must have clear stop conditions. Do not keep increasing load once error rate, memory pressure, connection saturation, or downstream impact crosses agreed guardrails.

## 4. Spike Test: Testing Reaction to Sudden Bursts

A spike test creates a very rapid change in load—for example, jumping from 100 to 1,000 requests/second in a few seconds, holding briefly, and dropping back to baseline.

It verifies:
- Does admission control bound incoming requests?
- Does autoscaling react quickly enough?
- Do executor queues and connection pools absorb the burst within budget?
- Does thread/connection creation cause overshoot?
- Do cache cold starts, JIT warm-up, or connection establishment cause sharp latency spikes?
- Once the burst ends, do queues drain and resources return to baseline?

Spike tests are particularly useful for systems receiving campaign traffic, batch releases, webhook bursts, or reconnect storms.

A service can pass a load test at a steady 500 RPS yet fail a spike test when traffic jumps from 50 to 1,000 RPS in 2 seconds. These two results do not contradict each other: they measure different properties.

## 5. Soak Test: Testing Long-Term Endurance

A soak test (endurance test) maintains steady or cyclic load for many hours—sometimes days—to uncover issues that accumulate over time.

Issues that often appear only after extended runs:
- Gradual heap or direct memory growth from leaks/retention.
- Thread, file descriptor, or socket growth per request.
- Connection pools failing to return all connections along certain exception paths.
- Unbounded growth in caches, queues, or metric cardinality.
- Worsening GC pauses or fragmentation.
- Accumulation of scheduled tasks, retries, or timers.
- Logs/temp files filling disk.
- Stale connections or rising pool churn.

Soak tests require a representative workload, sufficiently large data, and a post-warm-up baseline. Start/end snapshots alone are insufficient; trends and GC/traffic cycles are needed to distinguish cache warm-up from a leak.

## 6. Comparing the Four Test Types

| Test type | Load shape | Primary question | Required output |
|---|---|---|---|
| Load | Target load, steady state held | Does it meet SLOs at expected load? | Throughput, latency, resource budget |
| Stress | Increased past target load to saturation | Where is the limit and how does it degrade? | Capacity boundary, failure mode, recovery |
| Spike | Very rapid increase/decrease | Does it absorb bursts and recover? | Burst latency, rejection, drain/recovery |
| Soak | Extended load, often cyclic | Are there leaks or cumulative degradation? | Resource trends, leak evidence, long-run stability |

Do not substitute one test type for another. A load test does not prove spike resilience; a short stress test does not prove absence of leaks; a low-load soak test does not prove peak capacity.

## 7. Defining the Workload Model Before Generating Load

A workload model describes the real traffic the test must reproduce:
- Request rate over time.
- Share of each operation.
- Payload sizes and size distributions.
- Read/write ratio.
- User think time or pacing.
- Authentication/session behavior.
- Cache hit/miss ratio.
- Database query mix.
- Retry and timeout behavior.
- Concurrent clients/connections.

Do not simply hit a single endpoint repeatedly if production has diverse operations and dependencies. A cache-read-only test can report much higher capacity than a workload containing database write transactions.

### 7.1. Open Model and Closed Model

A **closed workload model** uses a fixed number of virtual users. A user sends a request, waits for the response, and then sends the next request. When the service slows down, the emitted request rate drops automatically.

An **open workload model** emits requests according to a defined arrival rate, independent of response completion. It is suitable for simulating external incoming traffic and observing backlogs/queues when the service falls behind.

A closed model can hide overload because the generation rate drops with latency. An open model preserves the arrival rate but requires generator limits so the generator does not exhaust its own resources.

Choose the model matching the real traffic source and state it clearly in the report. Do not compare RPS between two tests using different models without explanation.

### 7.2. Virtual Users Do Not Equal Concurrent Requests

A virtual user might have only one in-flight request at a time, or a single user might issue multiple parallel requests. VU count does not directly equal server thread count, DB connection count, or active request count.

Measure actual concurrency at the server and dependencies rather than inferring it from load generator configuration.

## 8. Computing Arrival Rate, Concurrency, and Wait Time

Little's Law:

    L = lambda × W

Where:
- L: average number of operations inside the boundary.
- lambda: throughput across the boundary, e.g., requests/second.
- W: average time an operation stays inside the boundary, in seconds.

If a service processes 400 requests/second with an average response time of 0.25 seconds, average concurrency is near 100 requests. When latency rises to 2 seconds while arrival rate stays fixed, average concurrency can rise to around 800.

This is an average relationship in steady state and must use metrics from the same boundary. It does not predict p99 or burst peaks.

### 8.1. Do Not Confuse Throughput with Offered Load

- Offered load: rate the generator attempts to send.
- Accepted rate: rate the server admits requests.
- Completed throughput: rate requests finish.
- Rejected rate: rate requests are rejected.
- In-flight: requests currently processing/waiting.

Under overload, offered load can exceed completed throughput. Reporting only completed RPS hides rejected or unfinished requests; measure all of these quantities.

## 9. Designing the Load Profile

A profile should describe clear phases:

1. **Warmup:** initialize JVM, class loading, JIT, caches, and connection pools.
2. **Ramp-up:** increase load gradually to avoid unintended bursts.
3. **Steady state:** hold target load long enough for metrics to stabilize.
4. **Ramp-down:** reduce load in a controlled manner.
5. **Recovery observation:** continue monitoring queues, pools, heap, and threads after the generator stops.

Example 45-minute load test:
- Warmup 5 minutes at 20% load.
- Ramp-up 10 minutes from 20% to 100%.
- Steady state 25 minutes at 100%.
- Ramp-down and recovery observation 5 minutes.

Stress tests can use a step profile; spike tests use a sudden step; soak tests hold steady or day/night cycles over an extended period.

Do not count warmup toward steady-state SLOs if the objective is post-warmup capacity, though cold-start behavior should still be reported if it is a production requirement.

## 10. Choosing Duration and Repetitions

Duration must be sufficient to observe what you want to measure:
- Load test: long enough for throughput, latency, and queues to reach steady state.
- Stress test: long enough per step to see saturation and resource response.
- Spike test: long enough to measure the burst and recovery.
- Soak test: long enough for leaks or drift to accumulate.

Repeat runs at least when results are anomalous or the environment changes. Different outcomes from the same profile can stem from noisy neighbors, cache state, JIT, GC, data skew, or downstream load.

Record run count, seed/randomness, version, configuration, and timestamps. Do not cherry-pick the best run to report.

## 11. Preparing the Test Environment

The environment must resemble production in factors affecting capacity:
- CPU quota/core count and memory limit.
- JVM vendor/version, GC, and JVM flags.
- Container/cgroup version.
- Replica count and autoscaling policy.
- Executor size/queue capacity.
- HTTP/JDBC connection pools.
- Database schema, indexes, data volume, and query plans.
- Cache size/eviction/TTL.
- Network latency, TLS, and DNS.
- Sidecars, agents, and observability overhead.

Full production scale is not always required for a test to be useful, provided differences and extrapolation limits are understood. If the DB is smaller than production, DB bottleneck results cannot directly represent production DB capacity.

### 11.1. The Load Generator Can Also Be a Bottleneck

Monitor CPU, memory, network, open file descriptors, and generator-side latency. Use multiple generators when necessary, distribute load in a controlled manner, and confirm total offered rate actually reaches the target.

If generator CPU hits 100% or sockets are exhausted, the server may appear to have remaining capacity simply because the test failed to send enough load.

## 12. Data Preparation and Repeatability

Test data directly impacts caches, indexes, locks, and transactions:
- Use sufficient volume and key distributions close to production.
- Avoid a single key if production has a wide key distribution.
- Create dedicated test data or isolated namespaces.
- Establish reset/cleanup procedures.
- Record cold/warm cache state.
- Control data growth during soak tests.
- Avoid irreversible side effects on real data.

A test using a small dataset may keep all data in cache and fail to reflect real I/O. Conversely, overly skewed data can create unrepresentative hot rows/hot partitions.

## 13. Mandatory Application-Layer Metric Set

Measure at minimum:
- Offered, accepted, completed, and rejected request rates.
- Latency p50, p90, p95, p99, and max with context.
- Error rate by status/error class.
- Timeout and cancellation counts.
- In-flight requests.
- Queue depth, oldest task age, and rejections.
- Executor active/max threads.
- Connection pool active/idle/pending and acquisition wait.
- Retry count and circuit breaker state.
- Payload size and response size if they impact memory/network.

Average latency can hide tail latency. A service with p50 of 50 ms but p99 of 5 seconds can still severely violate SLOs.

### 13.1. Histograms and Coordinated Omission

Use histograms with sufficient resolution around latency SLOs. With a closed-loop load generator, when the server slows down, the generator sends fewer requests; periods when requests should have been sent but were not can be missing from the latency distribution (coordinated omission).

Use open-loop/`constant-arrival-rate` or appropriate correction when measuring latency under fixed offered load. Report the load model and histogram calculation method so readers understand measurement bounds.

## 14. CPU and Scheduler Metrics

Monitor:
- Process/container CPU utilization.
- CPU quota and throttled time/periods.
- CPU run queue/load if available.
- Per-thread CPU or profiler samples.
- GC CPU and JIT compilation CPU.
- Context switching if needed.

100% CPU in a container can mean 100% of a 1-core quota, not 100% of the entire host. Container throttling can increase latency even while the host has idle CPU.

If CPU is high:
- Inspect profiler output for hot methods.
- Check serialization, regex, compression, and crypto.
- Check lock contention and context switching.
- Distinguish application CPU from GC/JIT CPU.

If CPU is low while latency is high, look for I/O wait, executor queues, connection pool pending, locks, or downstream waits.

## 15. Heap, GC, and Native Memory Metrics

Monitor:
- Heap used/committed/max and allocation rate.
- Post-GC old generation occupancy.
- GC count, pause duration, and concurrent cycles.
- Metaspace and class count.
- Direct buffer pool used/capacity.
- RSS/PSS and container memory current/max.
- Native Memory Tracking categories when enabled.
- OOM events and memory pressure.

Heap growing during warmup and then plateauing can be normal cache/JIT/class loading. Heap after full GC steadily rising over time can suggest retention/leaks, though heap dumps and object ownership are needed to confirm.

In soak tests, watch post-GC trends and compare windows under equal load. Do not look only at heap max or a single snapshot.

## 16. Thread, Executor, and Queue Metrics

Monitor:
- Platform thread count and virtual thread count if supported by the runtime.
- Executor pool size, active workers, and queue capacity.
- Queue depth/utilization and oldest task age.
- Queue wait and processing duration.
- Rejection rate and completion rate.
- Thread states: RUNNABLE, BLOCKED, WAITING, TIMED_WAITING.
- Thread creation/failures and cgroup PID usage.

An executor whose active threads hit max while its queue grows continuously is typically saturated. However, if active workers are blocked waiting on DB connections, adding threads only increases waiters. Use thread dumps to identify whether workers are doing CPU work, waiting on locks, or waiting on I/O.

## 17. File Descriptors, Sockets, and Network

Monitor:
- Open FD count relative to process/container limits.
- Socket counts by state if exposed by the OS.
- Connection establishment/close rates.
- `TIME_WAIT`, `CLOSE_WAIT`, and connection resets.
- Accept queue/backlog.
- Network throughput, retransmits, and errors.
- TLS handshake and DNS latency.

An FD count steadily climbing through a soak test can indicate a file/socket leak. Persistent `CLOSE_WAIT` usually calls for checking whether the application fails to close sockets after peer close. Rising `TIME_WAIT` may reflect high connection churn; do not assume it is a leak.

Both load generator and server need FD headroom. Socket exhaustion on either side can invalidate the test without pointing to a service flaw.

## 18. Connection Pool and Downstream Metrics

For JDBC/HTTP pools, monitor:
- Active, idle, pending borrowers.
- Maximum pool size and remaining capacity.
- Acquire wait p50/p95/p99.
- Connection hold duration.
- Create, validate, evict, and close rates.
- Timeouts/leak detection.
- Downstream latency/errors/CPU/locks.

If pool active hits max, pending grows, and query times are high, the downstream may be slow. If query times are short while hold times are long, the application may be holding connections across transactions or remote calls.

Do not simply increase pool size. Sum connections across all replicas and compare against downstream capacity.

## 19. Validating Resource Budgets

A resource budget should cover:
- Max in-flight requests.
- CPU quota and target utilization/headroom.
- Heap max and native memory headroom.
- Direct buffer/allocator caps.
- Thread pool sizes and stack budgets.
- Queue capacity and retained bytes.
- File descriptor limit and expected peak.
- Socket/connection budget.
- DB/HTTP pool max and pending limits.
- Retry budget and timeouts/deadlines.
- Safety margins for bursts, GC, and deployments.

For example, a 2 GiB container might allocate 900 MiB heap, 192 MiB direct memory, 160 MiB metaspace, 96 MiB code cache, a 256 MiB thread stack planning envelope, and the remainder for JVM/native/OS headroom. This is only an illustrative example; rely on actual NMT, RSS, and cgroup measurements.

### 19.1. Fleet-Wide Budgets

If each replica has a max JDBC pool of 30 and 20 replicas run, the database can receive up to 600 connections from that service alone. If each replica has 100 executor workers, the fleet can have 2,000 workers. Sizing solely at the pod level easily exceeds downstream limits.

Calculate using min/max replicas under autoscaling, rolling deployment overlap, and other clients sharing the dependency.

### 19.2. Headroom and Safety Margins

Do not size every resource at 100% capacity in steady state. Leave headroom for bursts, GC pauses, slow queries, reconnects, rolling deployments, and traffic skew.

Headroom is not a fixed percentage across all resources. Determine it from burst profiles, variance, SLOs, and scaling/queue-drain capabilities.

## 20. Pass/Fail Criteria and Guardrails

Set criteria before running:
- p95/p99 latency within SLO.
- Error/timeout/rejection rate below thresholds.
- Completed throughput meets target.
- Queues do not grow continuously and oldest age stays below deadline.
- CPU is not persistently throttled past guardrails.
- Heap/GC pauses remain stable, with no OOMs.
- RSS/cgroup memory maintains headroom.
- Threads/FDs/sockets do not approach hard limits.
- Connection pool pending/acquire wait stay within budget.
- After ramp-down, queues/pools/resources return to baseline.
- In soak tests, no unexplained upward trends appear.

Separate pass criteria per test type. A stress test can be considered successful when it identifies the capacity boundary and the system degrades safely, even though loads beyond capacity do not meet SLOs.

### 20.1. Stop Conditions

Stop the test if:
- Production-like dependencies or shared environments suffer out-of-scope impact.
- Error rate or latency crosses agreed safety thresholds.
- Memory nears the hard limit or an OOM event occurs.
- FDs/PIDs/sockets/connection pools near exhaustion.
- Queue age exceeds limits and fails to drain.
- The test generator or telemetry system becomes overloaded.
- Data/side effects exceed allowed boundaries.

Stop conditions should be automated where possible, with an owner actively monitoring the test.

## 21. Load Test Execution Procedure

1. Finalize test questions, SLOs, and capacity targets.
2. Define workload mix, open/closed model, and offered rate.
3. Prepare environment, dependencies, dataset, and reset scripts.
4. Verify generator capacity.
5. Enable dashboards, traces, logs, and resource metrics.
6. Record pre-test baseline.
7. Run warmup.
8. Ramp up according to profile.
9. Hold steady state.
10. Monitor SLOs and stop conditions throughout the run.
11. Ramp down and observe recovery.
12. Archive raw results, config, version, and timestamps.
13. Analyze bottlenecks and compare against prior runs.
14. Document capacity recommendations and verified limits.

Do not change configuration mid-run without recording it. If tuning is needed, run a new iteration with clearly versioned config.

## 22. Interpreting Results and Finding Bottlenecks

| Observation | Likely cause | Investigation path |
|---|---|---|
| CPU quota throttling rises, latency rises | CPU saturation | Profiler, CPU-heavy code, quota |
| CPU low, executor active=max | Workers waiting on I/O/locks | Thread dump, downstream waits |
| Queue grows, completed rate flat | Arrival exceeds service capacity | Worker throughput, backpressure |
| Post-GC heap rises steadily | Retention/leak or unbounded cache | Heap dump, dominator tree |
| RSS rises while heap is stable | Native/off-heap/mmap/file cache | NMT, direct buffers, cgroup stats |
| FDs/sockets grow over time | Leak or connection churn | FD inventory, socket states |
| Pool pending rises, DB latency high | DB bottleneck | Query plans, DB CPU/locks |
| Pool pending rises, queries fast, hold long | App holds connections too long | Transaction scope, lease tracking |
| p99 poor while p50 stable | Tail latency, queueing, or noisy dependency | Histogram, critical-path traces |
| Queue fails to drain after spike | Insufficient recovery/capacity | Autoscaling, workers, downstream |
| Soak test resources climb hourly | Leak, cache growth, or scheduled accumulation | Trends, post-GC baseline, queues/pools |

Do not optimize around a single metric in isolation. Increasing workers may reduce executor queue depth while increasing DB pool pending, memory usage, and context switching.

## 23. Analyzing Recovery After Load Drops

Recovery is a critical part of stress and spike testing:
- Does queue depth drop back to 0 or baseline?
- Does oldest task age disappear?
- Do active connections properly return to idle/closed?
- Does heap stabilize after GC?
- Does RSS/direct memory plateau or drop according to lifecycle?
- Does CPU throttling stop?
- Does error rate return to baseline?
- Does autoscaling scale down without failing requests?
- Does retry backlog trigger a secondary burst?

Measure recovery time from when offered load returns to baseline until SLIs and resource metrics return to the stable zone. Define "return to baseline" using tolerances and a time window, not a single sample.

## 24. Soak Testing and Leak Detection

In soak tests, plot trends over time:
- Post-GC heap used.
- RSS/cgroup memory.
- Direct buffer used/capacity.
- Metaspace/class count.
- Thread count.
- FD/socket count.
- Connection active/idle/pending.
- Queue depth/oldest age.
- Cache size and scheduled task count.

Look for continuous upward slopes, step increases after events, or baselines failing to return after load cycles. Cross-check against throughput and data growth to rule out legitimate increases.

Examples:
- FDs rising by 10 per hour under steady traffic: check file/socket close paths.
- Thread count rising after each redeploy: check executor/listener lifecycles.
- Metaspace rising after each plugin reload: check classloader retention.
- Direct memory rising with request count without plateauing: check buffer leases/pools.
- Queue depth rising over time: producer rate exceeds completion rate or consumers are stuck.

An upward trend alone does not automatically prove a leak. Confirm with heap/native diagnostics and ownership paths.

## 25. Data Safety and Test Operations

Load tests can cause severe side effects:
- Sending real emails/SMS.
- Creating real payments/orders.
- Writing production data.
- Calling rate-limited or billed partner APIs.
- Creating uncleaned files/objects.
- Publishing messages to production queues.
- Triggering real autoscaling or alerts.

Use test tenants, sandboxes, synthetic data, mock/sandbox dependencies, or isolated namespaces. Bound test duration, request rate, and data volume. Have a cleanup plan and active operator.

Do not run stress/spike tests against production or shared dependencies without authorization, capacity agreement, scheduling, and an abort procedure. If production validation is necessary, use canary/controlled experiments with a small blast radius and explicit stop conditions.

## 26. Reproducible Result Reporting

A report should document:
- Test type and objective.
- Build/version/commit.
- JVM flags, container limits, and replica count.
- Workload model, operation mix, and data profile.
- Offered/accepted/completed/rejected throughput.
- Warmup/ramp/steady/spike/soak durations.
- p50/p95/p99 latency and error breakdown.
- CPU, heap, GC, RSS, direct memory, threads, FDs/sockets.
- Executor queue/age/rejections.
- Connection pool active/pending/hold/acquire metrics.
- Autoscaling events and downstream health.
- Pass/fail criteria and stop events.
- Identified bottlenecks.
- Recovery time.
- Limitations, environmental differences, and capacity recommendations.

Save raw results and dashboard snapshots alongside the configuration. A standalone "max RPS" number is insufficient without accompanying latency, error rate, and resource utilization.

## 27. Common Mistakes

1. Running a load test at only a single load level.
2. Using a stress test as a substitute for a soak test.
3. Failing to distinguish open-loop and closed-loop workloads.
4. Reporting only completed RPS while omitting offered/rejected rates.
5. Using small datasets that skew cache hit ratios.
6. Skipping JVM warmup or failing to document warmup.
7. Letting the load generator become the bottleneck.
8. Failing to measure CPU throttling inside containers.
9. Measuring only heap while ignoring RSS/direct/native memory.
10. Ignoring threads, FDs, sockets, and connection pools.
11. Misinterpreting high queue depth as automatic justification to add workers.
12. Failing to monitor recovery after spikes/stress.
13. Having no stop conditions.
14. Running stress tests on shared/production dependencies without controls.
15. Cherry-picking the best run and ignoring variance.
16. Failing to save configuration/versions/raw results.
17. Comparing results across different workload models or environments.
18. Using average latency instead of p95/p99.
19. Mistaking memory growth during warmup for a leak, or ignoring soak trends.
20. Sizing only per replica while forgetting the fleet.

## 28. Design and Operations Checklist

Before publishing capacity figures, verify:
- Load/stress/spike/soak objectives are defined separately.
- Workload mix and open/closed model represent real traffic.
- Offered, accepted, completed, rejected, and in-flight counts are measured.
- Warmup, ramp-up, steady state, ramp-down, and recovery observation are included.
- Load generators have adequate CPU/network/FDs.
- Environment documents CPU quota, memory limits, JVM, replicas, and dependencies.
- Latency histograms capture p50/p95/p99 and handle coordinated omission properly.
- CPU throttling, heap/GC, and RSS/native/direct memory are monitored.
- Threads/executors/queues and task age are monitored.
- FDs/sockets/network and connection pools are monitored.
- Resource budgets are calculated both per-container and fleet-wide.
- Pass/fail criteria and stop conditions exist before execution.
- Recovery time is measured after bursts or overload.
- Soak tests have long enough trends and post-warmup baselines.
- Side effects/datasets are isolated with a cleanup plan.
- Reports store configuration, raw data, versions, limitations, and conclusions.
- Repeated tests confirm capacity changes.

Load testing verifies the service meets expected load; stress testing finds saturation and degradation modes; spike testing checks burst response; soak testing uncovers cumulative degradation over time. For valid results, simulate the right workload, measure offered/completed/rejected traffic alongside latency and the full resource budget, set stop conditions before running, and observe recovery after load drops. Capacity is only validated when the service upholds SLOs within provisioned CPU, memory, thread, FD, socket, queue, and connection pool bounds.
