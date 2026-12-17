# Stepping Load Up to Identify the Saturation Point

## Objective

Step-load testing increases load in discrete steps, holding each step long enough for the system to stabilize and for application behavior to be measured. This method finds the highest load at which the service still satisfies SLOs, identifies which resource or dependency becomes the bottleneck, and pinpoints the region where additional load only worsens latency, queues, or errors.

The saturation point is not simply when CPU hits 100%. A service can saturate on connection pools, executor queues, database quotas, file descriptors, memory, network, or downstream concurrency while CPU remains low. Conversely, CPU can be high while throughput still climbs and latency remains within SLO; in that case, the service has not necessarily exceeded its committed capacity.

After this lesson, learners can:

- Design a step-load profile with a baseline, load steps, and plateaus.
- Choose an appropriate open-loop or closed-loop model.
- Measure offered, accepted, and completed throughput separately.
- Monitor latency percentiles, queueing, rejections, and resource budgets.
- Identify the saturation knee and safe capacity relative to SLOs.
- Distinguish bottlenecks in the service, load generator, and downstream dependencies.
- Estimate concurrency using Little's Law.
- Measure CPU, heap, GC, direct memory, threads, FDs, sockets, pools, and disk.
- Verify capacity per replica and total downstream quotas.
- Repeat comparable experiments and use results to set load limits.

Examples use a containerized HTTP service. Load thresholds, plateau durations, and resource limits must come from your SLOs, workload, and test environment; no single fixed set of numbers fits every service.

## 1. What Is a Step-Load Test?

A step-load test increases offered load in discrete levels. At each level, the test holds load for a period to observe throughput, latency, and resource usage.

~~~text
Offered load
  |
  |                         +-----------+
  |               +---------+           |
  |      +--------+                     |
  |  +---+                               
  +--+--------------------------------------> Time
     S1      S2       S3          S4
       plateau at each step
~~~

An illustrative profile:

| Phase | Offered load | Purpose |
| --- | ---: | --- |
| Baseline | 50 req/s | Measure initial stable state |
| Step 1 | 100 req/s | Observe low load |
| Step 2 | 150 req/s | Measure throughput scaling |
| Step 3 | 200 req/s | Observe queues and latency |
| Step 4 | 250 req/s | Approach saturation region |
| Step 5 | 300 req/s | Identify limit if test remains safe |

These levels are examples only. Choose step sizes based on estimated capacity and risk; near saturation, use smaller steps to pinpoint the knee more accurately.

## 2. Why Step Load Up Incrementally?

A continuous ramp can pass through saturation too quickly to observe clearly. Step-load creates plateaus that allow:

- The JVM to finish JIT compilation and warm-up.
- Caches to reach a near-stable state.
- GC to run through several cycles.
- Queues to reveal upward or downward trends.
- Connection pools and thread pools to expose limits.
- Downstream quotas to show their response.
- Metrics to gather enough samples for more reliable percentiles.

Step-load also makes it easier to compare load levels under identical conditions. However, each plateau must be long enough; if too short, results may reflect only transient startup or bursts.

## 3. Distinguishing Step-Load, Ramp, and Spike Tests

| Test type | Load shape | Primary question |
| --- | --- | --- |
| Step-load | Step up discretely, hold plateaus | What is capacity at each level and where is the saturation knee? |
| Ramp test | Increase continuously over time | How does the system respond as load climbs steadily? |
| Spike test | Sudden jump then hold/drop | Do bursts cause queueing, timeouts, or instability? |
| Soak test | Hold steady load long term | Are there leaks, drift, pool growth, or time-based degradation? |
| Stress test | Controlled excursion past expected capacity | What are the failure modes and recovery behavior? |
| Breakpoint test | Increase until SLOs or limits break | Where is the operational boundary? |

A capacity campaign typically combines baseline, step-load, stress, and soak tests. Never rely on a short spike to claim sustained capacity.

## 4. Defining Questions Before Running

Before generating traffic, document:

- Service/endpoint or workload class under test.
- Latency and availability SLOs.
- Workload mix and payload size distribution.
- Target offered load.
- Replica count, CPU/memory requests/limits, and JVM configuration.
- Dependencies called and their corresponding quotas.
- Resource budgets to validate.
- Safe stop conditions.
- Operator responsible for watching the test.

Do not start with a vague question like "how many requests can the service handle?" A single number is meaningful only when tied to specific payloads, endpoint mixes, dependencies, SLOs, and topology.

## 5. Defining a Representative Workload

Different requests have different costs. A small cached GET is not equivalent to a large POST that parses JSON, queries a database, and calls three dependencies.

Describe the workload using:

- Endpoint/operation proportions.
- Request and response bytes.
- Payload size distributions.
- Cache hit/miss ratio.
- Read/write ratio.
- Downstream fan-out.
- Transaction duration.
- Authentication/serialization/compression.
- Think time or arrival patterns if applicable.

Record random seeds and test data for repeatability. Use representative payloads and datasets without sensitive production data.

## 6. Choosing Open-Loop vs. Closed-Loop

The two load generation models produce different behaviors:

| Model | Request emission | Consequence |
| --- | --- | --- |
| Closed-loop | Client sends next request after previous completes | When service slows, offered rate drops automatically |
| Open-loop | Client sends requests on schedule independent of response time | Preserves target arrival rate even when service slows |

Closed-loop fits certain user workloads with a finite number of concurrent clients. Open-loop fits fixed arrival rates, message ingestion, or continuous API traffic.

Do not compare results from the two models as if they shared the same semantics.

## 7. Coordinated Omission

A closed-loop load generator can mask tail latency. When the service slows down, the generator waits for responses before sending the next requests; during that time it fails to record arrivals that should have occurred.

This phenomenon is called coordinated omission. Latency results can look better than reality under a fixed arrival rate.

Mitigations:

- Use an open-loop generator when target offered rates must be maintained.
- Use tools with coordinated omission correction where appropriate.
- Record planned send time and actual send time.
- Report both generator queueing delay and service queueing delay.
- Do not exclude timed-out or unfinished requests from statistics.

## 8. Offered, Accepted, and Completed Throughput

Do not collapse every request rate into a single number:

- Offered: how many requests the generator intends to send.
- Sent: how many the generator actually transmits.
- Accepted: how many the service admits.
- Completed: how many the service finishes.
- Rejected: how many the service actively rejects.
- Failed/timed out: how many fail or exceed deadlines.

In steady state, completed throughput tracks accepted throughput closely if no backlog is growing. When queues grow, accepted may exceed completed temporarily while the system accumulates unprocessed work.

If 250 req/s are offered but the generator only sends 180 req/s, you cannot conclude service capacity is 180 req/s. The load generator or the network between generator and service may be the bottleneck.

## 9. Preparing the Load Generator

The load generator is also a system requiring capacity:

- Enough CPU to build requests, handle TLS, and record results.
- Sufficient network bandwidth.
- Sufficient file descriptors and ephemeral ports.
- Unblocked threads/event loops.
- No excessive synchronous logging.
- Ability to maintain the arrival schedule accurately.
- Metrics tracking dropped/late scheduled sends.

Run generators on dedicated machines or multiple generator nodes when needed. Measure generator CPU, memory, network, socket counts, and scheduled-versus-actual request rates.

If the generator saturates before the service, test results are invalid for determining service capacity.

## 10. Baseline Before Stepping Up Load

Run a known-safe low load level to verify:

- Request mix is accurate.
- Authentication and routing work properly.
- Test dependencies function correctly.
- Metric labels/traces are populated properly.
- Latency histograms receive samples.
- Load generator delivers full rate.
- Service has no configuration errors.

Record baselines for CPU, heap, GC, threads, direct memory, connection pools, FDs, sockets, queues, and downstream latencies.

The baseline also serves as the reference point to spot shifts as load steps up.

## 11. Warm-Up Before Measuring Plateaus

The JVM and service experience transients right after startup:

- Class loading.
- JIT compilation.
- Cache population.
- Connection pool creation.
- TLS/session establishment.
- Lazy initialization.
- Initial GC cycles.

Do not count the entire warm-up period as steady-state results. Define a warm-up policy before testing, such as discarding an initial interval or waiting until metrics stabilize.

Do not skip warm-up if startup latency is part of the SLO under test; in that case, measure cold-start behavior separately.

## 12. Choosing Step Size

Step sizes that are too large can overshoot the saturation knee. Step sizes that are too small drag out the test and introduce too many transitions.

A practical approach:

1. Use capacity estimates or prior tests to choose the initial load region.
2. Step by 20–30% while far below saturation.
3. Once p99, queues, or resource pressure begin shifting noticeably, narrow steps to 5–10%.
4. Hold a plateau at each level.
5. Stop when SLOs/guardrails are breached or safe limits are reached.

Percentages are examples for choosing increments. Adjust according to workload sensitivity and required precision.

## 13. Choosing Plateau Duration

Each plateau must last long enough for:

- Sufficient request samples for latency percentiles.
- Queues to exhibit clear trends.
- GC to traverse relevant cycles.
- Caches and pools to reach representative states.
- Metrics backends to ingest stable readings.

Plateaus that are too short measure only transients; plateaus that are too long increase cost and risk when testing past capacity.

For each step, record the transition warm-up portion and the measurement window separately. Do not mix step transitions into steady-state measurements when measuring sustained capacity.

## 14. Checking Steady State

A plateau can be considered stable when primary signals show no sustained upward or downward trend:

- Completed throughput is roughly steady.
- Queue depth/age does not climb steadily.
- In-flight count does not drift continuously.
- Latency distribution does not keep degrading.
- Post-GC heap and retained memory do not grow abnormally.
- Connection pool and thread usage do not grow unboundedly.

CPU may fluctuate cyclically; do not require every gauge to be perfectly flat. Look for trends and variance within defined bounds.

## 15. Defining the Saturation Point

The saturation point is the load region where the system no longer increases completed throughput proportionally with offered load, while one or more quality/capacity indicators begin crossing thresholds.

Common signs:

- Completed throughput flattens even as offered load increases.
- p95/p99 jumps rapidly or breaches SLO.
- Queue depth/age grows continuously.
- Rejections, timeouts, or retries climb.
- A resource budget hits its cap.
- Downstream latency or quota breaches thresholds.

The saturation knee is the transition zone from roughly linear load scaling to rapidly rising latency/queues. It is typically a zone rather than a sharp mathematical point.

## 16. Throughput and Latency by Step

Illustrative example:

| Offered req/s | Completed req/s | p99 latency | Queue trend | Conclusion |
| ---: | ---: | ---: | --- | --- |
| 50 | 50 | 80 ms | Stable | Ample headroom |
| 100 | 100 | 95 ms | Stable | Ample headroom |
| 150 | 149 | 130 ms | Stable | Within SLO |
| 200 | 198 | 210 ms | Slight uptick | Near knee |
| 250 | 205 | 620 ms | Growing steadily | Saturated |
| 300 | 207 | 1.4 s | Growing rapidly | Overloaded |

Assuming a p99 SLO of 300 ms, 200 req/s still meets SLO in this example, whereas 250 req/s fails. Safe operating capacity should retain headroom below the saturation zone rather than equaling peak throughput once the system loses stability.

## 17. Computing Marginal Throughput

Examine incremental throughput gained as offered load rises:

\[
\Delta T = T_{i} - T_{i-1}
\]

And step efficiency:

\[
E_i = \frac{\Delta T}{\Delta O}
\]

Where O is offered load and T is completed throughput.

If offered load rises by 50 req/s while completed throughput rises by only 5 req/s, marginal efficiency drops sharply. If queues and latency climb at the same time, the service is entering saturation.

Do not rely on efficiency in isolation; workload mix, caching, and noise can cause non-linear throughput even before the service saturates.

## 18. Little's Law to Verify Concurrency

Little's Law:

\[
L = \lambda \times W
\]

Where:

- L: average work inside the system.
- lambda: steady throughput.
- W: average time spent in the system.

For example, with 200 req/s completed throughput and 150 ms average time in service:

\[
L = 200 \times 0.15 = 30
\]

On average, roughly 30 requests are inside the system. When latency rises to 500 ms at the same throughput:

\[
L = 200 \times 0.5 = 100
\]

Average concurrency rises to roughly 100. This can increase thread, buffer, heap, and connection pressure.

Little's Law applies to stable systems with consistent boundaries and units. Use completed throughput and residence time measured within the exact same boundary.

## 19. Queue Growth Signals Imbalance

Queues grow whenever arrival rate exceeds service rate over the observation window:

\[
\frac{dQ}{dt} \approx \lambda_{\text{in}} - \mu_{\text{out}}
\]

If queues grow steadily, the plateau has not reached steady state. A service may temporarily accept more requests than it completes, using the queue only to defer failure.

Monitor both queue depth and queue age. Low queue depth with aging items can indicate stuck tasks; high queue depth with low age can indicate an actively draining burst.

## 20. Latency Percentiles and Sample Size

Report:

- p50: median experience.
- p90/p95: typical tail region.
- p99/p99.9: deep tail latency.
- Maximum: extreme observation, sensitive to sample size.

Percentiles at each step need sufficient samples and consistent calculation. A p99 from 100 requests has limited reliability; do not compare it directly to a p99 from millions of requests as equally precise.

Store histogram buckets or raw latencies where appropriate so they can be recomputed. Avoid relying solely on averages, which hide tail latency.

## 21. Monitoring CPU and Throttling

CPU metrics:

- CPU cores consumed or CPU time rate.
- Container CPU utilization.
- Process CPU.
- Runnable threads.
- CPU pressure.
- Cgroup throttled periods/time.

If CPU hits its quota and throttling climbs, latency can increase even with idle CPU on the host. Distinguish service CPU saturation from quota throttling and node contention.

High CPU while throughput still scales and p99 stays within SLO can represent an efficient operating zone. CPU should not be the sole signal used to declare saturation.

## 22. Monitoring Heap and GC

Monitor:

- Heap used/committed/max.
- Post-GC heap occupancy.
- Allocation rate.
- GC count and duration.
- Pause percentiles.
- Concurrent cycle duration.
- Promotion/old-generation trends.
- OOMs and allocation failures.

A load step can raise allocation rates before heap used rises. If post-GC heap climbs steadily across plateaus, inspect the live set, caches, queues, and retained requests.

Do not use instantaneous heap used as the sole proxy for memory capacity.

## 23. Monitoring Off-Heap and Native Memory

At each step, measure:

- Direct buffer count/capacity/memory used.
- Pooled allocator active/reserved bytes.
- Mapped buffer bytes.
- Thread stack/native memory where available.
- RSS and cgroup memory current/max.

Heap can stay low while direct buffers or native memory push the container to its memory limit. Looking only at heap can miss the cause of an OOM kill.

Distinguish active from reserved pool memory and avoid double-counting the same allocation across multiple metrics.

## 24. Monitoring Threads and Executors

Monitor:

- Platform thread count.
- Virtual thread count if the workload uses virtual threads.
- Runnable/blocked/waiting distribution.
- Executor active workers.
- Queue depth and queue age.
- Rejection count.
- Task execution time.

Rising thread count alone does not prove saturation. What matters is worker utilization, queue wait, runnable backlog, and what resource tasks are waiting on.

If executor queues grow while CPU is low, workers may be blocked on I/O or downstream pools. If runnable threads rise alongside CPU/throttling, CPU scheduling may be the bottleneck.

## 25. Monitoring File Descriptors and Sockets

Monitor:

- Open FD count relative to process limits.
- Socket counts and TCP states.
- Connection creation/close rates.
- `TIME_WAIT`/`CLOSE_WAIT` trends.
- Accept queue and connection backlog.
- Ephemeral port usage if relevant.

Increasing load can raise socket counts with concurrency. If counts do not drop after load decreases, investigate connection lifecycle or leaks.

Do not measure only total FD count; distinguish files, pipes, eventfds, and sockets when identifying owners.

## 26. Monitoring Connection Pools and Downstream

For JDBC/HTTP pools, measure:

- Active/idle/maximum connections.
- Pending acquisitions.
- Acquisition latency.
- Connection hold duration.
- Timeouts/rejections.
- Query or downstream request latency.
- Downstream quotas/429/503 responses.

If active pool connections hit max and pending climbs, the bottleneck may be the pool or downstream. Raising pool size only makes sense if the database/provider has remaining capacity and the global connection budget permits it.

## 27. Monitoring Disk and Network

Disk:

- Read/write bytes per second.
- IOPS and latency.
- Queue depth.
- fsync/flush latency.
- Free bytes and inodes.

Network:

- Bytes/packets per second.
- RTT and retransmissions.
- Connection establishment time.
- Socket send/receive queues.
- Remote dependency latency.

Cross-reference application phase timings with OS metrics. Low CPU and high latency can stem from waiting on network, disk, pools, or locks.

## 28. Resource Budget per Step

Maintain a table for each plateau:

| Resource | Budget/cap | Measured metric | Guardrail |
| --- | --- | --- | --- |
| CPU | Container quota | CPU usage/throttling | Must not breach latency SLO |
| Heap | Xmx/heap budget | Used, post-GC, allocation | No uncontrolled upward trend |
| Direct/native | Native budget | Buffer pools, RSS | Headroom below cgroup max |
| Threads | Pool/thread cap | Active, runnable, queues | No unbounded queue growth |
| File descriptors | ulimit/process cap | Open FDs | Reserve remaining for accept/logs |
| Sockets | Connection budget | Active/TCP states | No port/FD exhaustion |
| DB pool | Per-Pod/global cap | Active/pending/wait | Do not exceed DB capacity |
| Queue | Count/byte cap | Depth/age/bytes | Controlled backpressure/rejection |
| Disk | Ephemeral/storage budget | Used/free/inodes | Do not touch reserve |

Guardrails must have quantitative thresholds before testing. Never wait for OOM or FD exhaustion to stop.

## 29. Total Budget Across Replicas

Local resources multiply by replica count:

\[
B_{\text{total}} \approx
N_{\text{replicas}} \times B_{\text{per replica}}
\]

For example, 8 replicas, each Pod having a max connection pool of 25:

\[
K_{\text{DB potential}} = 8 \times 25 = 200
\]

Account for rollout surge, background workers, migration jobs, and other services sharing the database. A safe per-Pod cap does not guarantee a safe aggregate cap.

## 30. Fan-Out Amplifies Downstream Load

If each request calls F downstream operations and the service receives R requests/s:

\[
\lambda_{\text{downstream}} \approx R \times F
\]

If a request has a fan-out of 4 and the service receives 200 req/s, the dependency can receive roughly 800 calls/s before accounting for retries or background traffic.

In step-load tests, measure downstream request rate and concurrency separately. A service may not yet be CPU-saturated while already saturating its dependency.

## 31. Capacity by SLO, Not by Crash Point

Distinguish three levels:

- **Observed maximum**: highest load observed during testing.
- **Saturation capacity**: zone where efficiency degrades or SLOs/guardrails fail.
- **Safe operating capacity**: load below saturation with headroom for bursts and variance.

Never treat the load just prior to OOM as production capacity. Operating capacity must sustain SLOs under representative load and dependency conditions.

## 32. Computing Headroom

Headroom is the remaining capacity below saturation:

\[
H = \frac{C_{\text{safe}} - L_{\text{current}}}
{C_{\text{safe}}}
\]

Where `C_safe` is verified SLO-compliant capacity and `L_current` is current load. If safe capacity is 200 req/s and current load is 150 req/s:

\[
H = \frac{200-150}{200}=25\%
\]

Headroom must be evaluated per workload mix and bottleneck. 25% CPU headroom does not guarantee 25% DB connection headroom.

## 33. Identifying the Saturation Knee

One practical workflow:

1. Plot offered load and completed throughput by step.
2. Plot p95/p99 latency and the SLO threshold.
3. Plot queue depth/age and rejections.
4. Plot CPU, throttling, GC, memory, and pool metrics.
5. Locate the region where completed throughput starts flattening.
6. Check which metric shifted before or simultaneously with latency.
7. Repeat the region near the knee using smaller steps.
8. Run a longer plateau to confirm it is not transient.

The knee can shift with endpoint mix, payloads, replica count, and dependency state. Document the conditions for every result.

## 34. When Multiple Resources Saturate Together

An incident can exhibit an amplification chain:

~~~text
DB latency increases
       |
       v
Connections held longer
       |
       v
Pool pending grows
       |
       v
Request lifetime increases
       |
       v
More in-flight payloads
       |
       v
Heap / GC pressure grows
       |
       v
CPU and latency worsen
~~~

There is not necessarily a single bottleneck. Identify the initiating signal and secondary effects using timelines, dependency metrics, and controlled tests.

## 35. Step-Load with Autoscaling

HPA changes replica count during a test. Record:

- Desired replicas.
- Ready replicas.
- Pending replicas.
- Pod startup/readiness time.
- CPU/memory requests/limits.
- Node capacity.
- Total downstream concurrency.

Run two separate experiment types:

- Fixed-replica tests to measure the capacity of a fixed topology.
- Autoscaling tests to measure end-to-end system response as replicas change.

Do not merge results when goals and topologies differ. HPA can scale slower than load rises; during short plateaus, new capacity may not yet be ready.

## 36. Choosing Step Profiles for Fixed Replicas

Fixed-replica tests are useful for comparing:

- One Pod vs. two Pods.
- Different CPU limits.
- Different heap sizings.
- Different executor caps.
- Different connection pool caps.

Keep workload mix, dataset, dependencies, and generators constant. Vary one primary variable between runs to understand its effect.

Record both per-Pod throughput and total throughput. If total throughput rises while p99 worsens or downstream quotas are hit, the change may not improve usable capacity.

## 37. Step Profiles for Autoscaling

For autoscaling:

1. Start at `minReplicas`.
2. Step offered load up incrementally.
3. Hold plateaus long enough for metrics, HPA, and Pod startup.
4. Observe time from saturation signal to ready capacity.
5. Check downstream budgets as replicas scale up.
6. Step load down and observe scale-down/stabilization.

Measure both transient and steady states. A system may eventually reach target capacity yet violate SLOs during the scale-out delay.

## 38. Controlling Downstream Dependencies in Tests

Use test dependencies with clear boundaries:

- Representative dataset and query mix.
- Connection caps matching production or test targets.
- Known quotas/rate limits.
- Repeatable latency profiles.
- No uncontrolled sharing with unrelated workloads.

If using mocks, explicitly document what they do not simulate: lock contention, query plans, network behavior, transactions, storage I/O, or real quotas.

Never accidentally trigger outages on production dependencies. Use approved environments with bounded load.

## 39. Test Stop Conditions

Define abort criteria before running:

- Error/timeout rate exceeds threshold.
- p99 exceeds safety threshold for a defined duration.
- Queue age/depth exceeds cap.
- Memory headroom nears cgroup limit.
- FDs/sockets/connection pools near hard limits.
- Disk free bytes/inodes fall below reserve.
- Downstream 429/503 or latency crosses guardrails.
- Generator can no longer sustain the offered rate.

When aborting:

1. Stop increasing load.
2. Reduce offered load or stop the generator per runbook.
3. Retain sufficient telemetry for analysis.
4. Confirm queues and in-flight work drain.
5. Verify service/dependency recovery before the next run.

## 40. Ramp-Down and Recovery

After the final step, reduce load on schedule and observe:

- Do queues drain back to baseline?
- Do in-flight requests finish?
- Do connection pools return connections to idle?
- Does post-GC heap return to its normal range?
- Do direct allocators retain reserved capacity while active usage drops?
- Do FD/socket counts drop appropriately?
- Do errors and retries keep rising after load drops?

Recovery time is part of capacity behavior. A service must not only handle load; it must also recover without restarts or resource leaks.

## 41. Soak Testing After Identifying the Knee

After step-load testing, pick a level below safe capacity and run longer:

- Check heap/live-set drift.
- Check direct/native retention.
- Check FD/socket leaks.
- Check cache/queue growth.
- Check pool churn and connection leaks.
- Check latency drift.
- Check whether GC frequency shifts over time.

Step-load determines load response; soak tests determine time-accumulated issues. The two test types complement each other.

## 42. Analyzing Results by Step

Store a record for each plateau:

| Group | Data |
| --- | --- |
| Test setup | Run ID, build, config, topology, dataset |
| Offered load | Target rate, actual sent rate, request mix |
| Service result | Accepted/completed/rejected, errors |
| Latency | p50/p95/p99/p99.9, timeouts |
| Queue | Depth, age, bytes, in-flight |
| CPU | Usage, throttling, runnable |
| Memory | Heap, post-GC, direct, RSS, cgroup |
| Runtime | GC pauses, allocation, threads |
| OS | FDs, sockets, disk, network |
| Dependency | Pool wait, downstream rate/latency/errors |
| Decision | Stable, near knee, saturated, aborted |

Save raw results and test config with timestamps. A dashboard screenshot alone is not enough to reproduce analysis.

## 43. Example Capacity Decision

Suppose steps yield:

| Offered req/s | Completed req/s | p99 | DB pending | CPU |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 100 | 90 ms | 0 | 35% |
| 150 | 150 | 120 ms | 0 | 48% |
| 200 | 199 | 180 ms | 2 | 65% |
| 225 | 218 | 290 ms | 12 | 74% |
| 250 | 220 | 700 ms | 45 | 76% |

Assume the p99 SLO is 300 ms and the DB pending threshold is 10. The 225 req/s step is near the threshold, while 250 req/s is saturated even though CPU has not reached 100%.

Initial conclusion: the bottleneck is likely related to database connections/concurrency or query capacity. Verify DB latency, connection hold duration, and pool wait before raising CPU or thread counts.

The safe operating point may lie below 225 req/s to preserve headroom; pick the margin based on bursts and variability.

## 44. Distinguishing Service Bottlenecks from Downstream Bottlenecks

If:

- Service CPU is low.
- Local queues or pool pending grow.
- Downstream latency/429s/connection saturation rise.

then adding replicas can increase total callers and worsen downstream overload.

If:

- Service CPU is high.
- Downstream latency is stable.
- Local queues grow.
- Throughput per Pod scales when replicas are added.

then scaling the service can help, provided nodes and downstream have remaining headroom.

Check both per-replica and global limits before deciding.

## 45. Repeating Tests and Controlling Variables

To keep results comparable:

- Use the same build or clearly note build differences.
- Use the same request mix and dataset.
- Keep replica topology fixed when measuring fixed capacity.
- Record CPU/memory limits and JVM flags.
- Record dependency versions and quotas.
- Use the same generator mode and connection reuse policy.
- Repeat runs near thresholds.
- Record environmental noise such as node contention or background jobs.

If multiple variables change at once, you cannot tell which factor altered capacity.

## 46. Common Pitfalls

| Pitfall | Consequence | Remedy |
| --- | --- | --- |
| Looking only at CPU to identify saturation | Misses pool/queue/downstream bottlenecks | Monitor all resource budgets |
| Ramping too fast | Skips plateaus and knee | Step load incrementally |
| Plateaus too short | Measures transients instead of steady state | Separate warm-up and measurement windows |
| Closed-loop when fixed arrival rate is needed | Coordinated omission, offered rate drops automatically | Use open-loop or correction |
| Failing to measure the generator | Mistakes generator saturation for service saturation | Monitor CPU/network/scheduled sends |
| Reporting only average latency | Hides tail latency | Report p50/p95/p99 and sample counts |
| Merging sent with completed | Hides backlogs/rejections | Measure offered/accepted/completed separately |
| Calling a plateau stable while queue grows | Ignores accumulating work | Inspect queue slope and age |
| Ignoring fan-out | Underestimates downstream load | Count calls/request and retries |
| Ignoring rollout surge | Exceeds DB connection budget | Use peak concurrent replica count |
| Increasing thread pools to fix I/O | Increases waiters and memory retention | Identify the resource being waited on |
| Running stress tests without abort criteria | Crashes test environments/dependencies | Set guardrails and stop procedures |
| Using a single run as standard capacity | Results distorted by noise | Repeat and document conditions |
| Taking crash point as production capacity | Leaves no headroom | Pick safe capacity below saturation |

## 47. Step-Load Test Execution Runbook

1. Finalize SLOs, workload mix, topology, and dependency budgets.
2. Verify the load generator has sufficient capacity.
3. Verify dashboards, histograms, and alerts are operational.
4. Run baseline and warm-up.
5. Step offered load upward according to plan.
6. Hold plateaus, separating warm-up from measurement windows.
7. Record offered/sent/accepted/completed/rejected rates.
8. Monitor latency, queues, CPU, memory, threads, FDs, sockets, pools, and downstream.
9. Narrow step size near the saturation knee.
10. Stop when SLOs or guardrails are breached.
11. Ramp down and verify recovery.
12. Save configuration, raw results, metrics, and conclusions.

## 48. Runbook When Throughput Flattens

1. Confirm the generator is still emitting the full offered rate.
2. Compare accepted throughput against completed throughput.
3. Inspect queue depth, age, and slope.
4. Identify which resource budget hits its threshold first.
5. Check CPU/throttling, GC, and memory.
6. Check executors, threads, FDs, and sockets.
7. Check connection pools and downstream quotas/latency.
8. Sum total fan-out and concurrency across replicas.
9. Run dependency-isolated tests or vary a single variable.
10. Determine safe capacity and headroom, not just observed maximum.

## 49. Saturation Point Identification Checklist

- [ ] Test questions and SLOs defined upfront.
- [ ] Workload mix/payloads representative and repeatable.
- [ ] Open-loop/closed-loop chosen deliberately.
- [ ] Coordinated omission controlled.
- [ ] Load generator has headroom and is monitored.
- [ ] Baseline and warm-up policy established.
- [ ] Step size narrows when approaching saturation.
- [ ] Each step has a clear plateau and measurement window.
- [ ] Offered, sent, accepted, completed, and rejected are separated.
- [ ] Latency percentiles accompanied by sample counts.
- [ ] Queue depth, age, bytes, and slope measured.
- [ ] CPU, throttling, heap, GC, and direct/native measured.
- [ ] Threads/executors, FDs/sockets, and connection pools measured.
- [ ] Disk, network, and downstream latency/quotas measured.
- [ ] Total connections/concurrency summed across replicas, fan-out, and surge.
- [ ] Abort criteria and ramp-down procedure prepared.
- [ ] Saturation knee confirmed with smaller steps and longer plateaus.
- [ ] Safe operating capacity has headroom below saturation.
- [ ] Recovery after load reduction verified.
- [ ] Results, config, raw data, and environmental conditions saved.

Step-load testing identifies the saturation point by stepping offered load upward, holding plateaus, and observing throughput, latency, queues, and resource budgets. The key is separating offered, accepted, and completed throughput; if queues grow or the generator falls short of sending full load, results are easily misread. Saturation typically appears when completed throughput flattens while tail latency, queue age, rejections, or a CPU, memory, thread, FD, pool, or downstream limit degrades. Use open-loop when arrival rates must be sustained, control coordinated omission, verify the generator, and sum downstream load across replicas and fan-out. Operating capacity must lie below the saturation knee with headroom suited to SLOs, then be confirmed via ramp-down and soak testing.
