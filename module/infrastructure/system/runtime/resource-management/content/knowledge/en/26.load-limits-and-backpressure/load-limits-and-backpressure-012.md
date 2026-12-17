# Tuning load limits through measurement and stability testing

Rate limits, concurrency limits, and queue capacities should never be chosen by guesswork or copied from another service. The same worker count may work fine for small payloads yet exhaust the heap on large payloads; the same concurrency may be safe against caches yet saturate a database when every operation holds a connection for a long time.

To tune load limits, measure the system under a representative workload, identify the point where throughput stops scaling proportionally while latency, errors, or resource utilization climb sharply, and set operating limits below that saturation knee with appropriate headroom. Load tests must verify ramp-up, steady load, overload beyond capacity, and post-overload recovery.

Within **RUNTIME_RESOURCE_MANAGEMENT**, this lesson connects measurement to CPU, heap/off-heap memory, threads, queues, sockets, connection pools, and downstream services. The goal is finding limits sustainable within SLOs, not hitting a flattering peak throughput number for a few seconds.

## Learning objectives

After this lesson, learners will be able to:

- Define SLIs, SLOs, and workload models before measuring capacity.
- Distinguish throughput, goodput, latency, concurrency, and saturation.
- Select appropriate open-loop or closed-loop load models.
- Avoid coordinated omission and understand load generator impacts.
- Design smoke, ramp, load, stress, spike, soak, and recovery tests.
- Locate the saturation knee and determine sustainable capacity.
- Use Little's Law to estimate concurrency and queue budgets.
- Interpret CPU throttling, GC, direct memory, thread, socket, and pool metrics.
- Tune rate, concurrency, queue, and byte limits according to bottlenecks.
- Compare results across repeatable runs.
- Roll out updated limits via canary deployments and monitor afterward.

## 1. Load tuning is a measurement problem

A load-limit configuration must answer three questions:

1. How much work can the system accept while preserving SLOs?
2. How many resources do waiting or executing tasks retain?
3. When capacity is exceeded, how does the system reject or propagate backpressure?

Do not optimize a single metric in isolation. Adding workers might boost throughput temporarily while driving up database connection waits, GC pauses, and p99 latency. Enlarging queues may cut immediate rejections while stretching wait times and retaining more objects on the heap.

### 1.1. Defining capacity by SLO

Useful capacity is the highest load a service sustains over a sufficient duration while operational conditions remain met:

- p95/p99 latency stays within thresholds.
- Error and timeout rates stay within thresholds.
- Goodput meets targets.
- CPU, memory, file descriptors, sockets, and dependency pools retain headroom.
- Queues do not grow continuously.
- No GC thrashing, throttling, or resource leaks occur.

Never equate brief peak throughput with sustainable capacity. If throughput flattens while latency and queues climb sharply, the system has passed its stable operating region.

### 1.2. SLIs and SLOs

An SLI is an observed metric; an SLO is the target for that metric over a measurement window.

| SLI | Example usage |
|---|---|
| Request rate | Requests received per second |
| Goodput | Business-valid operations completed per second |
| Latency p50/p95/p99 | Distribution of time from receipt to completion |
| Error/timeout rate | Fraction of failed or expired operations |
| Queue wait | Time tasks wait before execution |
| Rejection rate | Fraction rejected by rate/concurrency/queue limits |
| Resource saturation | Saturation of CPU, heap, threads, sockets, and pools |

Illustrative SLO example: 99% of read requests finish under 300 ms, error rate stays below 0.5%, and database connection wait p95 stays under 40 ms. Real SLOs must come from product commitments and dependencies rather than copying these illustrative numbers.

### 1.3. Throughput and goodput

Throughput typically counts processed operations or returned responses. Goodput counts only operations completing with valid desired outcomes.

A service might return 500 responses/second where most are overload `503`s. Surface throughput looks high while goodput is low. When evaluating capacity, separate:

- Offered load: rate the load generator attempts to send.
- Accepted load: rate the service admits.
- Completed throughput: rate at which operations finish.
- Goodput: rate of successful, valid operations.

Never count fast error responses as successful operations.

## 2. Building a representative workload model

Load tests are meaningful only when workloads resemble real or target traffic.

### 2.1. Describing the request mix

Document:

- Ratio of each endpoint/operation.
- Read/write split and CPU-bound vs. I/O-bound tasks.
- Request/response size p50/p95/p99 and hard maximums.
- Downstream calls per request.
- Cache hit/miss ratios and hot-key distributions.
- Tenant/user counts and skew among them.
- Burst frequency, peak hours, and background jobs.
- Processing time vs. dependency wait time.

A workload calling only lightweight health endpoints does not represent a service handling uploads, exports, database queries, and streaming.

### 2.2. Test data

Test datasets need size distributions and complexity matching production:

- Tables with realistic row counts and indexes.
- Small, medium, and large payloads.
- Hot keys and distributed keys.
- Warm and cold cache states.
- Tenants of varying sizes.
- Not-found, validation failure, and retry scenarios.

An overly tiny dataset yields ~100% cache hits with all indexes resident in memory, misrepresenting real databases. An oversized dataset without cleanup plans can corrupt shared environments.

### 2.3. Cache state and lifecycle

Run separate cases for:

- Warm cache: measure steady state once hot data is cached.
- Cold cache: measure after controlled restarts or cache flushes.
- Expiry/refresh: measure when many entries expire concurrently.
- Churn: keys continuously change and cache eviction runs.

Never wipe caches or reset databases arbitrarily in production for cold tests. Use dedicated test environments or approved traffic replay.

### 2.4. User models and arrival rates

Distinguish:

- Virtual users (VUs).
- Outstanding requests.
- Emitted request rate.
- Think time between actions.

Do not equate VU count with requests/second. One VU can issue multiple parallel requests; a sequential VU issues few requests when responses slow down.

## 3. Open-loop and closed-loop load models

These two load generation models behave differently when services slow down.

### 3.1. Closed-loop

Each virtual user sends its next request after the previous request finishes, optionally plus think time. When the service slows down, new request rates drop automatically because VUs wait on responses.

Advantages:

- Simulates sequential interactive users.
- Easy to model user journeys and think times.
- Naturally caps outstanding requests to VU count.

Limitation: as the service slows, offered load drops too. Tests can hide overload because the generator stops maintaining the intended arrival rate.

### 3.2. Open-loop

Open-loop emits requests at a configured arrival rate independent of response times. Configured for 200 requests/second, the generator strives to keep emitting at that rate even as service responses slow down.

Suitable for testing:

- Ability to sustain a fixed arrival rate.
- Queue growth when arrivals exceed service rate.
- Rate limits and rejection behavior.
- Tail latency during bursts or sustained overload.

Open-loop setups must cap outstanding requests and memory on the load generator itself; if the generator exhausts resources, results become invalid.

### 3.3. Coordinated omission

If a load generator sends the next request only after the previous finishes, slow periods cause the generator to emit fewer requests precisely when high latencies occur. Histograms then miss requests that should have arrived during the slowdown. This phenomenon is called coordinated omission.

To avoid it:

- Use arrival-rate/open-loop models when tests must maintain constant offered load.
- Record scheduled arrival times and measure latency from when requests were scheduled to be sent if tools support it.
- Track dropped/late iterations on the load generator.
- Do not inspect only the latency of requests actually sent.

Closed-loop remains useful for user journeys; open-loop fits better when testing against independent arrival rates.

## 4. Preparing environments and load generators

### 4.1. Production-like environments

To make runs comparable, record:

- CPU cores and container CPU quotas/limits.
- JVM version, heap, direct memory, and GC settings.
- Replica counts and resource requests/limits.
- Database/HTTP pool sizes.
- Network paths, TLS, and proxies.
- Cache topology and data state.
- Autoscaling policies.
- Feature flags and runtime configs.

Significantly different environments create different bottlenecks. An unthrottled laptop CPU does not represent a container with a low CPU quota.

### 4.2. Load generators must not become the bottleneck

Monitor CPU, memory, network, file descriptors, sockets, and dropped iterations on generators. If a generator hits 100% CPU or exhausts ephemeral ports, the service appears to have artificially higher or lower capacity.

For high loads, deploy multiple generators with controlled workload distribution. Keep generator metrics separate from service metrics to pinpoint where saturation occurs.

### 4.3. Synchronization and recording configurations

Log timestamps, application builds, config hashes, dataset versions, and test script versions per run. Synchronize clocks across machines when correlating logs/traces; use monotonic clocks for in-process durations.

Never tweak multiple configs between two runs and attribute the outcome to a single knob. Every experiment must isolate documented variable changes.

## 5. Types of load tests

No single test answers all questions. Use distinct profiles to uncover different failure modes.

| Test | Purpose | How to run |
|---|---|---|
| Smoke | Confirm scripts and environment work | Very low, brief load |
| Baseline | Measure behavior under normal load | Low/representative level |
| Ramp/load | Find capacity step by step | Step up load gradually and hold each step |
| Stress | Find overload behavior and failure modes | Push past capacity in controlled manner |
| Spike | Test sudden bursts | Jump rapidly to high load then drop |
| Soak | Detect cumulative leaks/churn | Hold steady load for long duration |
| Recovery | Verify post-overload recovery | Drop load after stress/spike |
| Failover | Test losing a dependency/replica | Inject controlled component disruption |

### 5.1. Smoke test

Run light load to verify:

- Endpoints and auth work.
- Test data is valid.
- Metrics/tracing are collected.
- No config or script errors exist.

Never draw capacity conclusions from smoke tests.

### 5.2. Ramp/load test

Step up offered load incrementally, e.g., 50, 100, 150, 200 requests/second. Hold each step long enough for queues and latency to stabilize, measuring:

- Goodput.
- p50/p95/p99 latency.
- Error/rejection rates.
- Queue depth and queue wait.
- CPU, GC, heap, and downstream pools.

Ramping continuously without holding steps makes it hard to tell transient spikes from steady-state saturation.

### 5.3. Stress test

Push past expected capacity to reveal failure modes:

- Does the rate limiter reject cleanly?
- Do queues stay within capacity?
- Do thread/connection pools exhaust?
- Does heap grow unboundedly?
- Does the service recover once load drops?

Stress tests need explicit stop conditions and safe environments. Never run until bringing down shared systems without prior approval and recovery plans.

### 5.4. Spike test

Inject sudden bursts to test token bucket burst capacity, autoscaling lag, queue absorption, cache stampedes, and downstream protection. Watch the end of the spike too: does draining the queue trigger a secondary load wave?

### 5.5. Soak test

Hold representative load over extended durations to catch:

- Gradual heap or direct memory growth.
- Thread/socket/file descriptor leaks.
- Connection pools failing to return resources.
- Queue depth drifting upward at steady arrival rates.
- Degrading GC pauses and allocation rates.
- Cache churn or accumulating background tasks.

Soak tests must run long enough to exercise periodic lifecycles like evictions, refreshes, scheduled cleanups, and credential rotations.

### 5.6. Recovery test

After inducing overload, drop arrival rates back to normal. Healthy systems must:

- Drain queues within expected time.
- Drop unacked/in-flight counts.
- Return connections and semaphore permits.
- Recover latency and error rates.
- Avoid lingering retry storms or reconnect storms.

Recovery time is critical; a service is not truly resilient if overload passes yet queues take minutes to clear.

## 6. Finding the saturation knee

The saturation knee is the load region where raising offered load yields little or no extra goodput, while latency, queue waits, errors, or resource saturation climb steeply.

~~~text
Goodput
  ^
  |                         _________
  |                    ____/
  |               ____/
  |          ____/
  |     ____/
  |____/________________________________> Offered load
       good scaling       knee / plateau

Latency and queue wait typically steepen past the knee.
~~~

Real curves are rarely smooth. Cache warm-up, autoscaling, GC, and dependencies can create multiple inflection points. Use stepped loads and inspect multiple metrics together.

### 6.1. Do not place operating limits right at the knee

The knee is where the system begins losing headroom. Setting hard limits right on top of it means minor bursts, a lost replica, or a slow dependency will push the service into saturation.

Choose a sustainable operating point below the knee. Required headroom depends on traffic variance, dependency sensitivity, autoscaling speed, and recovery time; no single percentage fits every service.

### 6.2. Locate bottlenecks before raising limits

| Symptom | Likely bottleneck | Check next |
|---|---|---|
| High CPU, rising run queue, throughput plateau | CPU-bound work or throttling | CPU profile, container CPU quota, GC CPU |
| Low CPU, high DB pool pending | Database connections/queries | Active/idle/pending, query latency, DB saturation |
| High HTTP pool pending | Remote dependency | Remote latency, connection limits, timeouts |
| Heap and GC pauses rising with queue | Queues holding objects/payloads | Queue depth, retained heap, allocations |
| Rising direct memory | Buffers/native allocations | Direct buffer pools, lease/release, Netty ref counts |
| High thread counts, many `WAITING`/`BLOCKED` | Blocking or pool starvation | Thread dumps, locks, queues, permit waits |
| Sockets/file descriptors near limit | Network/file resources | Open FDs, connection churn, `TIME_WAIT` |
| Rising latency with low service CPU | Waiting on dependencies or locks | Distributed traces, pool waits, lock contention |

Never raise concurrency when the bottleneck is the database or a remote API. That typically only increases waiting callers.

## 7. Using Little's Law to verify concurrency

Little's Law:

\[
L = \lambda W
\]

Where:

- \(L\): average operations in the system.
- \(\lambda\): steady throughput, operations/second.
- \(W\): average time in the system, seconds.

If a service completes 120 operations/second with an average duration of 0.25 seconds:

\[
L \approx 120 \times 0.25 = 30
\]

Roughly 30 active or waiting operations are in the system on average under those test conditions. This is not a recommendation to set concurrency to 30; separate active work from queuing and check tail latency and resource costs.

### 7.1. Estimating worker concurrency

For sequential CPU/worker execution, useful concurrency depends on worker count and service time. With 8 workers each taking 100 ms per operation on average, theoretical capacity is near 80 operations/second assuming no other bottlenecks.

When operations wait on I/O, concurrency can exceed core count, yet tighter constraints may lie in sockets, connection pools, or remote quotas.

### 7.2. Queue budgets from latency

If sustainable service rate is 100 tasks/second and queue wait budget is 200 ms, average waiting tasks by Little's Law approximate:

\[
L_q \approx 100 \times 0.2 = 20
\]

This serves as a steady-state reference. Queue capacity must still be checked against bursts, service time distributions, payload bytes, and p95/p99 queue waits. Larger queues never raise service rate.

## 8. Measuring runtime resources

### 8.1. CPU and container throttling

Track:

- Process/container CPU usage.
- CPU quotas and throttled time/periods.
- Run queues and runnable threads.
- CPU time per operation or endpoint.
- GC CPU vs. application CPU.

100% of one core is not 100% of a multi-core container. Always compare against actual quotas. Containers can throttle even while host CPUs sit idle.

### 8.2. Heap and garbage collection

Track:

- Heap used/committed/max.
- Allocation rate.
- Old-generation occupancy after GC.
- GC pause p95/p99 and frequency.
- Promotion rates and humongous allocations where supported by the collector.
- Object retention via heap dumps when needed.

Rising heap during load ramps is not necessarily a leak; what matters is the trend post-GC and after load drops. If old-gen climbs across multiple cycles without recovering, inspect retained objects and queues/caches.

### 8.3. Off-heap and direct memory

Track direct buffer pools, native memory tracking if enabled, mapped memory, and container RSS. A steady JVM heap does not guarantee safe container memory.

Payload streaming, TLS buffers, Netty pooled buffers, and native libraries all hold memory off-heap. Calculate byte budgets from actual allocations and verify release/ownership.

### 8.4. Threads and executors

Track:

- Thread counts per pool type.
- Active workers and queue depths.
- Task wait/queue latency.
- Rejections and expired tasks.
- Blocked/waiting threads.
- Context switching and thread dumps on stalls.

Low thread counts do not prove health if all workers block on one dependency. High thread counts do not equate to high throughput.

### 8.5. Sockets, file descriptors, and connection pools

Track:

- Open file descriptors/sockets.
- Connections established/closing/`TIME_WAIT`.
- Active/idle/pending connections.
- Acquire waits and timeouts.
- Connection creation/close rates.
- Remote errors and resets.

Pools can saturate well before reaching file descriptor limits. Measure pending waiters and acquire latency, not just active connection counts.

## 9. Tuning in order

When hitting bottlenecks, change one limit group purposefully and rerun the identical workload.

### 9.1. Rate limits

Set rate limits from sustainable goodput and burst tolerance. When local rate limiters run across replicas, calculate total fleet-wide quotas. For multi-tenant setups, ensure fairness and reserved capacity.

When rate limiters reject heavily while resources show headroom, verify load models, quota scopes, and dependencies before raising limits. Rejections may indicate low rate caps or out-of-contract client bursts.

### 9.2. Concurrency limits

Align concurrency with the capacity of the protected resource:

- CPU workers to CPU quotas and profiling.
- Database operations to connection/query capacity.
- HTTP calls to remote service limits.
- Native allocations to byte budgets.

Raise in small steps. If throughput stalls while pool waits or latencies climb, revert to the prior limit.

### 9.3. Queue capacity

Choose queues large enough to absorb short bursts within latency budgets. Queues need hard count/byte caps and task deadlines. If queues stay consistently full in steady state, cut offered load or expand bottleneck capacity; never merely grow the queue.

### 9.4. Byte budgets

Enforce max payload sizes and total in-flight bytes. When task sizes vary, weighted budgets reflect memory pressure far better than count-only queues.

### 9.5. Retries and timeouts

Retries can multiply offered load. Enforce backoff, jitter, retry budgets, and deadlines. Never hold concurrency permits while sleeping in backoff; never release permits while background operations still hold resources.

### 9.6. Autoscaling

Autoscaling adds replicas, which scales total connections to databases or remote services. Capacity planning must calculate fleet totals:

\[
C_{\text{fleet}} = C_{\text{per replica}} \times N_{\text{replicas}}
\]

Set global dependency budgets or quota leases so replica growth cannot breach downstream capacity. Monitor scale-up delays and scale-down draining.

## 10. Example of a tuning iteration

Suppose testing a reporting API with a fixed workload mix yields:

| Offered rate | Goodput | p99 latency | Container CPU | DB pool pending |
|---:|---:|---:|---:|---:|
| 80 req/s | 80 req/s | 180 ms | 42% | 0 |
| 120 req/s | 119 req/s | 240 ms | 58% | 1 |
| 160 req/s | 154 req/s | 520 ms | 71% | 8 |
| 200 req/s | 158 req/s | 1.8 s | 74% | 25 |

These numbers are synthetic illustrations. Goodput nearly plateaus from 160 to 200 req/s, p99 jumps sharply, and DB pending climbs. The primary sign is database-path saturation rather than CPU.

Workflow:

1. Inspect query latency, connection acquire wait, and DB CPU/locks.
2. Do not add application workers or enlarge queues; that increases waiters.
3. Optimize queries/indexes or cut queries per report if measurements confirm the bottleneck.
4. Cap report concurrency to match allocated DB connections.
5. Keep queues short per latency budget and signal overload when full.
6. Rerun the exact load profile to compare goodput, p99, and DB pending.
7. Run soak and recovery tests to verify zero queue/memory drift.

If DB optimization shifts the knee to 180 req/s, set operating limits below the knee with sufficient headroom for bursts, replica failures, and dependency variance.

## 11. Sizing headroom and fleet-wide capacity

Not every replica can run at peak simultaneously. Leave margin for:

- Replica restarts or rollouts.
- Traffic skew across zones/tenants.
- Background jobs and scheduled tasks.
- GC pauses or CPU throttling.
- Dependency maintenance.
- Unexpected bursts.

### 11.1. N-1 capacity

If a service runs N replicas and must uphold SLOs when losing one replica, verify:

\[
(N - 1) \times C_{\text{safe per replica}} \ge \lambda_{\text{peak}}
\]

Where \(C_{\text{safe per replica}}\) is measured safe capacity, not brief peak throughput. If unmet, add replicas/headroom, lower peak load, or accept intentional degraded modes.

### 11.2. Dependency budgets

If a database allows at most 60 connections for the service, do not configure 20 connections per replica and autoscale to 10 replicas without global coordination. Theoretical aggregate demand will breach the database budget.

Partition pool budgets across replicas, use centralized proxies/pools, or bound fleet-wide concurrency. Account for migrations, admin tasks, and other workloads sharing the database.

### 11.3. Headroom is not a fixed percentage

Headroom depends on traffic volatility, scaling agility, overload detection latency, recovery time, and failure modes. Services with smooth traffic and fast autoscaling need different margins than services facing sudden bursts or slow-scaling dependencies.

Document assumptions and rationales behind operating limits so future reviews can reassess them.

## 12. Before/after tuning comparisons

Valid experiments hold unrelated variables constant:

- Same application build.
- Same dataset and cache state.
- Same request mix and arrival profile.
- Same replica counts/CPU quotas.
- Same dependency versions and capacities.
- Same warm-up and measurement windows.

If any condition must change, document it to avoid false comparisons.

### 12.1. Change one primary variable at a time

Example:

1. Hold rate limits and queues constant; raise concurrency from 8 to 10.
2. Rerun the exact profile.
3. Compare goodput, p99, DB wait, CPU, and memory.
4. If metrics improve with headroom left, test the next step.
5. If metrics degrade, revert and inspect bottlenecks.

Factorial/controlled experiments help when parameters interact strongly, provided enough runs separate effects cleanly.

### 12.2. Repeat runs and report variance

Run multiple trials post-warm-up and compare medians alongside ranges/percentiles. Any single run can be skewed by GC, noisy neighbors, network jitter, or cache state.

Never report an aggregate p99 from tiny sample sizes. Record request counts, durations, dropped iterations, and full histograms.

### 12.3. Statistical confidence

Tail percentiles require large samples. With only a few hundred requests, p99 derives from just a handful of points and fluctuates wildly. Extend measurement windows or generator capacity to gather enough samples for target percentiles.

## 13. Controlling measurement quality

### 13.1. Warm-up and JIT

The JVM undergoes JIT compilation, class loading, connection setup, and cache warm-up. Separate warm-up from the measurement window. Never measure from the very first request and compare against steady state.

### 13.2. GC and allocations

Track allocation rates, GC frequency/pauses, and old-gen after collection. Expanding the heap to mask queue retention may raise short-term capacity while leaving the overload defect unresolved.

### 13.3. Trace sampling and metric cardinality

Tracing 100% of requests in large tests adds overhead and can saturate telemetry backends. Use deliberate sampling, aggregate metrics, and avoid high-cardinality labels like request IDs/user IDs.

### 13.4. Load generators can hide latency

Check dropped iterations, scheduler lag, and request-generation delays. If the generator misses its schedule, actual offered load falls below configuration.

## 14. Tuning adaptive limits

Adaptive concurrency adjusts limits from latency, queue wait, and congestion signals. Controllers must still be measured as part of the system.

### 14.1. AIMD and gradient-based controllers

AIMD-style controllers raise limits slowly when steady and cut quickly on congestion. Gradient controllers compare current latency against baseline to estimate optimal concurrency.

Regardless of algorithm:

- Enforce hard min/max caps.
- Rate-limit adjustments.
- Use smoothing/hysteresis to avoid oscillation.
- Never raise limits while dependencies are failing.
- Emit metrics for current limits and adjustment reasons.
- Provide manual overrides and safe defaults when telemetry disappears.

### 14.2. Avoid fighting controllers

If autoscalers add replicas while adaptive concurrency raises per-replica limits and clients increase retries, fleet-wide load can surge explosively. Analyze controllers together as one coupled system and calculate aggregate capacity.

### 14.3. Rolling out adaptive controllers

Run in shadow mode to compare proposed limits against current static configs. Then canary on a small slice, comparing SLOs, rejections, and dependency pressure. Maintain rollback paths if the controller oscillates or lowers goodput.

## 15. Test stop criteria

Define stop conditions before starting:

- Error/timeout rates cross safety thresholds.
- Databases or remote dependencies hit hard limits.
- Heap/direct memory crosses operational thresholds.
- Queues or pending bytes breach hard caps.
- CPU throttling or latency breaches thresholds for a set duration.
- Load generators fail to sustain offered rates.
- Signs of impacting shared environments.

Stopping a test is not failure; it protects environments and maps failure boundaries. Record load levels, metrics, and stop timestamps.

## 16. Pre-, during-, and post-test checklist

### Before test

- [ ] SLOs and success criteria are defined.
- [ ] Workload mix, payload sizes, and tenant distributions are representative.
- [ ] Open/closed models match test goals.
- [ ] Dataset/cache states are documented.
- [ ] Environment, build, and config hashes are recorded.
- [ ] Load generators have ample CPU/network/file descriptors.
- [ ] Dashboards and tracing are ready.
- [ ] Stop conditions and owners are defined.
- [ ] Test data, side effects, and cleanup plans are in place.

### During test

- [ ] Offered/accepted/completed/goodput are tracked separately.
- [ ] p50/p95/p99 and error rates are recorded per load step.
- [ ] Queue depth and queue wait are monitored.
- [ ] CPU quotas/throttling, heap, direct memory, and GC are observed.
- [ ] Threads, sockets, file descriptors, and connection pools are measured.
- [ ] Downstream latency and saturation are correlated.
- [ ] Generator dropped/late iterations are monitored.
- [ ] Test halts if safety thresholds are crossed.

### After test

- [ ] Queues, in-flight work, and connections return to baseline.
- [ ] Heap/direct memory and thread counts recover as expected.
- [ ] Zero leftover test tasks or resources remain.
- [ ] Multiple runs under identical conditions are compared.
- [ ] Knee, sustainable capacity, and headroom are documented.
- [ ] Rationales for rate/concurrency/queue/byte limits are recorded.
- [ ] Canary and rollback verified before fleet-wide rollout.

## 17. Common mistakes

- **Choosing limits from brief peak throughput:** ignores latency and errors past the saturation knee.
- **Using closed-loop only:** offered load drops as the service slows, hiding overload.
- **Not measuring goodput:** fast errors count as useful throughput.
- **Not measuring queue wait:** queues grow while observers inspect only active workers.
- **Using tiny datasets:** caches/databases fail to reflect production.
- **Saturated load generators:** tests fail to emit configured rates.
- **Measuring before JVM warm-up:** JIT and connection setup skew baselines.
- **Adding workers to fix database saturation:** adds waiters and pool pressure.
- **Enlarging queues to reduce rejections:** drives up latency and memory retention.
- **Ignoring replica failures:** summed per-replica caps fail N-1 capacity.
- **Inspecting heap only:** misses direct/native memory and container RSS.
- **Running ramp tests only:** misses soak leaks and slow recovery.
- **Changing multiple variables at once:** impossible to isolate what caused results.
- **Not recording config hashes:** future runs cannot reproduce results.
- **Lacking stop conditions:** stress tests can disrupt other environments.

## 18. Load-limit tuning workflow

**1. Lock SLOs and workloads.** Define goodput, latency, errors, request mix, payloads, and arrival models.

**2. Establish baselines.** Run smoke/baseline tests and record all resource/dependency metrics.

**3. Step-ramp load.** Hold each tier long enough to verify whether throughput, queues, and latency stabilize.

**4. Find the knee.** Locate where goodput plateaus or latency/errors/resources steepen.

**5. Find the bottleneck.** Use CPU, GC, queues, pool waits, sockets, and traces to pinpoint the truly saturated resource.

**6. Pick an operating point.** Set rate/concurrency/queues below the knee with headroom for bursts, N-1, and recovery.

**7. Change one primary limit.** Rerun the identical workload; never raise queues/concurrency if the bottleneck lies elsewhere.

**8. Stress and spike.** Confirm rejections/backpressure behave properly beyond capacity.

**9. Soak and recover.** Check for leaks, churn, queue drain, and recovery time.

**10. Roll out under control.** Canary, watch SLOs and dependency budgets, then expand.

## 19. Operational checklist

- [ ] Capacity is defined by SLOs, goodput, and headroom.
- [ ] Workload models represent request mixes and payload distributions.
- [ ] Open-loop/closed-loop chosen properly with coordinated omission understood.
- [ ] Load generators are not bottlenecks.
- [ ] Tests include warm-up, measurement windows, and repeatability.
- [ ] Appropriate ramp, stress, spike, soak, and recovery tests executed.
- [ ] Saturation knee identified across multiple metrics.
- [ ] Rate, concurrency, queue, and byte budgets evaluated separately.
- [ ] Queue capacities derive from latency budgets and service rates.
- [ ] CPU quotas/throttling, heap, direct memory, GC, and container RSS measured.
- [ ] Threads, sockets, file descriptors, and connection pools measured.
- [ ] Downstream capacities and fleet-wide/N-1 budgets accounted for.
- [ ] Retries, autoscaling, and adaptive controllers do not amplify load.
- [ ] Stop conditions and post-test cleanup exist.
- [ ] Tests repeated with config/build/data versions recorded.
- [ ] Updated limits canary-tested with rollback ready.

Tuning load limits is a loop of measuring, locating bottlenecks, making controlled adjustments, and re-verifying. Rate limits control arrivals, concurrency limits protect active resources, and queues bound waiting work; their values must derive from real workloads and SLOs. Once the saturation knee is found, place the operating point below it with headroom for bursts, dependency variance, and replica failures, then validate through stress, soak, and recovery testing.
