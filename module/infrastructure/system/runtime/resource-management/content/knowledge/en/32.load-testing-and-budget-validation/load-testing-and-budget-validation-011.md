# Multi-Tenant Testing to Evaluate Isolation and Fairness

## 1. Objectives of Multi-Tenant Testing

In a multi-tenant service, multiple customers share processes, CPU, heap, thread pools, connection pools, caches, and downstream infrastructure. One tenant experiencing a load spike or abnormal behavior can inflate queue wait, GC, CPU throttling, or pool contention for other tenants. Testing must prove the system enforces resource bounds and distributes serving capacity according to published policies.

Two properties must be evaluated separately:

- **Isolation:** load, errors, or resource exhaustion from tenant A must not push tenant B past its SLOs or deprive B of committed resources beyond allowed degradation bounds.
- **Fairness:** when multiple tenants have concurrent demand, serving capacity is distributed according to configured policy—such as equal share, weighted share, quotas, or priorities.

Isolation does not mean every tenant must run in its own process. Fairness does not mean every tenant always receives identical throughput. Tenants with different weights, quotas, workload costs, or priorities may receive different service levels; what matters is that outcomes follow policy without unintended starvation.

Tests must answer:

- Does a saturated tenant raise latency, timeouts, or errors for other tenants?
- Can a tenant exceed its rate, concurrency, queue, memory/cache, or connection budget?
- Does the scheduler distribute CPU/worker/pool capacity by weight when all tenants have backlogs?
- Do low-load tenants get fast service without being starved or over-reserved?
- Do bursts, retry storms, or tenant churn cause persistent unfairness?
- When one tenant is throttled, do other tenants' data and state remain intact?

## 2. Resource Model and Tenant Policies

Before generating load, document which resources are shared and what controls exist at each layer.

| Resource | Typical sharing pattern | Controls to test |
|---|---|---|
| CPU | Thread pools, executors, process/container | Tenant weights, concurrency caps, fair queues |
| Heap | Object graphs and caches inside the same JVM | Request size caps, tenant cache quotas, eviction |
| Off-heap/direct memory | Shared buffer pools or native allocators | Buffer ownership, pool bounds, release, and admission |
| Threads | Platform/virtual threads and executors | Per-tenant in-flight caps, bounded task queues |
| Files/sockets | Process FD table and network namespace | Connection pool bounds, timeouts, cleanup |
| Connection pools | Shared pool or per-tenant pools | Max connections, acquire fairness, pending queues |
| Cache | Shared cache or per-tenant namespaces | Quotas, eviction policies, key isolation |
| Queues | Shared queue or per-tenant queues | Bounded depth, fair scheduling, queue age |
| Downstream | Database, broker, API, storage | Tenant quotas, global budgets, circuit breakers |

Create a policy table for each tier or tenant class:

| Attribute | Example values to lock down |
|---|---|
| Tenant ID/tier | `tenant-A`, `standard` |
| Weight | 1 or 3 |
| Request rate limit | requests/second |
| In-flight concurrency | max concurrent requests |
| Queue limit | max tasks and max queue age |
| Burst allowance | token capacity or burst duration |
| CPU/service share | weight or budget if supported by the system |
| Cache/data budget | bytes, entry count, or quota |
| Connection budget | pool max or granted share |
| SLO | latency percentiles and error budget |

Values in the table must come from product configuration or service agreements. Never invent numbers arbitrarily and treat them as system commitments.

Tenant identity must be established via trustworthy authentication/authorization mechanisms. Do not rely on an arbitrary header sent by the load generator as proof of tenant isolation if production extracts tenants from tokens or credentials. Separate test data and tenant IDs to detect cross-tenant access.

## 3. Defining Isolation and Fairness Before Running

Translate qualitative expectations into measurable criteria.

**Isolation criteria** may include:

- When tenant A runs at its maximum permitted load, tenant B still meets its latency/error SLOs.
- Tenant A hits rate limits or queue limits without exhausting global queues, threads, or connection budgets.
- Tenant B does not suffer starvation while A sends requests continuously.
- Cache eviction, data, quotas, and job states of A never alter B's data.
- When A's dependency fails or slows down, bulkheads/circuit breakers prevent cascading impact to other tenants.

**Fairness criteria** may include:

- Tenants in the same tier with identical workloads receive comparable service shares when saturated together.
- Higher-weight tenants receive shares matching published policy.
- Low-demand tenants are not forced to take excess load simply to equalize shares.
- Throttled tenants do not hold slots or permits indefinitely.
- Queue wait and tail latency do not diverge unreasonably among equivalent tenants.

Fix measurement windows, tolerance bounds, SLOs, and recovery times upfront. A failing run must never be reinterpreted after seeing results by changing the definition of fairness.

## 4. Designing a Representative Workload

Use workloads with varied costs because raw request counts do not reflect resource consumption. A small request may use minimal CPU/memory, while another request carries a large payload, runs expensive queries, or holds connections long.

Build the workload mix across dimensions:

- **CPU-bound:** serialization, compression, hashing, or computation.
- **Memory-bound:** large payloads, object allocations, aggregations, and cache population.
- **I/O-bound:** databases, object storage, brokers, or HTTP dependencies.
- **Concurrency-bound:** requests waiting on locks, semaphores, executors, or connection pools.
- **Long-lived:** streams, WebSockets, subscriptions, or long-running jobs.
- **Burst:** rapid load spikes followed by return to steady state.
- **Churn:** creating/deleting tenants, tokens, cache namespaces, or connections while load is active.

Document operation proportions and payload distributions. Using uniform requests can hide a tenant imposing heavy load despite a low request rate.

## 5. Multi-Tenant Scenario Matrix

Include at least the following scenarios; scale tenant counts and load levels to your target capacity.

| Scenario | Tenant behavior | Objective |
|---|---|---|
| Individual baseline | Each tenant runs alone | Measure baseline capacity and SLOs |
| Equal load | N tenants, equal load and tier | Verify equal sharing |
| Weighted load | Tenants with different weights, all backlogged | Verify weighted fairness |
| Noisy neighbor | One tenant runs near or past quota | Measure impact on other tenants |
| Skewed demand | One high-load tenant, many low-load tenants | Verify admission and absence of starvation |
| Burst collision | Multiple tenants burst simultaneously | Verify queues, token buckets, and headroom |
| Slow tenant | One tenant has slow requests/dependencies | Verify slot holding and bulkheads |
| Retry storm | One tenant retries after timeouts/429/503 | Verify retry budgets and containment |
| Tenant churn | New tenants appear/leave continuously | Verify state, caches, and scheduler |
| Large population | Many tenants, most idle or very low load | Verify metadata, queue, cache namespace, and pool overhead |
| Hot tenant data | One tenant hits hot keys or partitions | Verify cache/DB contention |
| Resource leak | One tenant generates climbing buffers/sockets/tasks | Verify cleanup and bounds |
| Recovery | Stop noisy load and watch remaining tenants | Measure recovery time and backlog drain |

Do not merge all scenarios into one run. Isolate variables to pinpoint causes when a criterion fails.

## 6. Fairness When Tenants Have Different Weights

If N tenants all sustain continuous backlogs with the same service unit, a weight policy `w_i` defines expected share:

\[
share_i = \frac{w_i}{\sum_{j=1}^{N} w_j}
\]

Under weighted fair scheduling, observed throughput `s_i` should be compared against weights within the same window and workload type. One normalization is:

\[
x_i = \frac{s_i}{w_i}
\]

If all tenants are saturated with equivalent workloads, similar `x_i` values indicate distribution matches weights. Jain's fairness index can be computed over normalized values:

\[
J(x) = \frac{(\sum_{i=1}^{N}x_i)^2}{N\sum_{i=1}^{N}x_i^2}
\]

A Jain index near 1 indicates relatively uniform `x_i` values. For equal weights, use throughput or completed work directly; for weighted policies, normalize by weight before computing.

Compute the fairness index only across tenants that genuinely maintain backlogs throughout the evaluation window using the same service unit. Under-demanding tenants should not be treated as receiving insufficient share. When workloads have varying costs, measure completed work or normalized service units; raw requests/second alone can mislead.

Jain's index does not replace SLOs, quota enforcement, or starvation checks. A system can achieve a high fairness index while all tenants run slowly, or one tenant can breach its SLO even when total shares look balanced.

## 7. Choosing the Right Load Generation Model

The load generator must model how requests reach the system, not just blast large volumes.

- **Closed-loop:** each virtual user sends the next request after the previous completes. When the service slows down, emission rate drops automatically. This fits response-waiting user behavior but can mask overload as offered load shrinks with latency.
- **Open-loop:** the generator sends requests at a scheduled arrival rate independent of response time. This exposes queue growth and overload at fixed offered load; requires bounding pending work and monitoring the generator.
- **Arrival-rate ramp:** gradually increases request rate to find SLO violation and resource saturation points.
- **Burst:** jumps rapidly for short intervals to test token buckets, admission control, and queue bounds.

With closed-loop, record both virtual users and achieved request rate. With open-loop, record offered, started, completed, dropped, and rejected rates. Do not inspect only completed throughput; when queues fill, requests may be dropped before processing.

Avoid coordinated omission: if a generator waits for old responses before emitting new requests, it misses recording latency for arrivals that would have occurred during stalls. Use arrival-rate models or tools supporting scheduled-time latency tracking when testing overload.

Generators also have CPU, network, ephemeral port, and connection limits. Monitor generator CPU/memory/network, distribute across multiple generators when needed, and verify generator headroom. If the generator saturates before the service, results are invalid.

## 8. Controlled Distribution of Tenant Traffic

Create a fixed tenant set per scenario and keep the mapping unchanged throughout the measurement window. Example:

| Group | Tenant count | Weight | Behavior |
|---|---:|---:|---|
| Premium | 2 | 4 | Continuous load, standard workload mix |
| Standard | 6 | 1 | Continuous load, standard workload mix |
| Low demand | 4 | 1 | Sparse requests and brief bursts |
| Noisy neighbor | 1 | 1 | Runs up to rate/concurrency cap |
| Slow dependency | 1 | 1 | Requests hold connections long |

This is only a sample layout; replace tenant counts and weights with actual policies.

Traffic distribution must be reproducible. Use fixed random seeds or deterministic arrival schedules when comparing two builds. Record tenant ID, tier, weight, operation type, and payload class for every sample. Never let one tenant accidentally receive heavier operations and then blame the scheduler for unfairness.

Separate tenant identity from worker/VU identity. A VU may send for one tenant throughout a scenario or switch tenants per a defined churn plan; do not randomize blindly when measuring per-tenant fairness.

## 9. Tagging Metrics with Tenant Identity

Every request sample should carry a tenant label in load-test outputs. In production metrics systems, avoid putting millions of tenant IDs into high-cardinality labels if the tenant population is huge.

Separate two telemetry tiers:

- **Load-test detail:** full tenant IDs in dedicated test outputs, traces, or controlled logs for per-tenant breakdown.
- **Operational aggregate:** tenant tier, shard, quota class, or bounded top-N tenants, grouping remaining tenants into an aggregate bucket.

Per-tenant metrics should include:

- Offered, admitted, completed, rejected, and timed-out requests.
- Throughput/completed work by operation class.
- p50/p95/p99 latency and queue wait.
- In-flight requests, active workers, and pending queues.
- CPU/service time if reliable attribution exists.
- Rate-limit hits, quota consumption, and retry counts.
- Connection acquire wait, active/idle connections, and timeouts.
- Cache entries/bytes and hit/miss/evictions per tenant if cache attribution is supported.

Global metrics should include CPU, heap, GC, direct memory, thread counts, FDs, cgroup pressure, queue totals, pool utilization, and downstream saturation. Watch both per-tenant and global views because a tenant can look fine in its own metrics while exhausting shared resources.

Never tag tenant identity solely from untrusted request headers. Extract identity after authentication/authorization to avoid spoofed tenants and corrupted analysis.

## 10. Measuring Isolation via Impact on Control Tenants

Maintain a control group of tenants running steady workloads throughout the test. Compare them under two conditions:

1. Baseline: only control tenants active.
2. Interference: keep control load unchanged, add noisy tenants or pressure scenarios.

For latency metrics, compute slowdown:

~~~text
slowdown_i = latency_i_during_interference / latency_i_at_baseline
~~~

Compare identical percentiles, identical operation mixes, and stable windows. For example, control-tenant p99 during interference must be compared against that same group's baseline p99—never compare p99 against an average.

Also monitor:

- Error/timeout rates of control tenants.
- Queue wait and pending age.
- Rate-limiting or rejections on noisy tenants.
- CPU throttling, GC pauses, memory pressure, and pool waits.
- Time for control tenants to return to baseline after stopping noisy tenants.

Isolation passes when control tenants remain within SLOs and slowdown stays within approved thresholds while noisy tenants are bounded at the right resource layer. If the whole system slows down because aggregate capacity is insufficient, that is a capacity issue—do not attribute everything solely to missing tenant isolation.

## 11. Isolation Mechanisms to Include in Tests

A service may employ one or more mechanisms. Each requires corresponding operational proof:

| Mechanism | Objective | How to test |
|---|---|---|
| Per-tenant rate limit | Cap request rate | Tenant A exceeds limit; B continues being served |
| Concurrency limit | Cap active requests | A holds slots long; B does not lose all workers |
| Bounded per-tenant queue | Cap pending work | A's queue fills; B's queue still drains |
| Weighted fair queue | Split worker/service shares | Saturated tenants receive shares matching weights |
| Bulkhead executor/pool | Isolate failure domains | A's pool saturates while B's pool retains capacity |
| Admission control | Reject early when capacity lacks | Reject before creating tasks/buffers/connections |
| Circuit breaker | Stop failing dependencies from spreading | A's specific dependency fails; B's breaker stays closed |
| Cache quota/eviction | Bound tenant data footprint | A inserting many keys does not evict B below quota |
| Per-tenant retry budget | Block retry amplification | A retrying heavily does not seize all downstream capacity |

Rate limiting alone does not ensure fairness when request costs differ. Concurrency caps alone do not guarantee bounded memory if requests carry unbounded payloads or buffers. Per-tenant queues also require a global bound so the sum of queues cannot exceed process budgets.

## 12. Shared Pools vs. Per-Tenant Pools

Each model carries trade-offs:

- **Shared pool:** saves connections/threads when tenants are quiet, though one tenant can hog slots if acquisition scheduling is unfair.
- **Per-tenant pool:** simplifies quotas and containment, though total max connections can grow with tenant count and add overhead.
- **Hybrid:** shared global pool with per-tenant permits/queues, or pools by tenant tier. Requires testing both fairness and aggregate bounds.

For connection pools, measure acquire wait, active, idle, pending, timeouts, and connection lifetime per tenant if attribution is available. For executors, measure active workers, queue size, queue age, rejected tasks, and task service time.

Do not inspect only per-tenant max connections. Total budget must satisfy downstream and process limits:

~~~text
sum(pool_limit_i) <= global_connection_budget
~~~

If the tenant population fluctuates, verify new pool creation, idle pool cleanup, and total pool count caps. Per-tenant pools must never grow unboundedly simply because new tenants appear.

## 13. Heap, Caches, and Off-Heap in Multi-Tenant Systems

Inside a JVM sharing a single heap, there is no natural hard memory boundary between tenant A's and tenant B's objects. Per-tenant cache quotas or request size limits can bound specific data structures, but do not turn the heap into isolated memory partitions.

Measure per tenant where supported:

- Cache bytes/entries, hits/misses, and evictions.
- In-flight payload sizes and request body buffering.
- Direct buffer allocations/retention by subsystem or tenant context.
- Retained job/result counts and long-lived objects.
- Serialization/decompression expansion.

Measure globally at the same time:

- Heap used/committed/max and post-GC occupancy.
- Allocation rate, GC pauses/time, and promotion.
- Direct/mapped buffer pool usage.
- Native memory/RSS/cgroup memory.
- Total cache size and eviction pressure.

One tenant can elevate allocation rates or churn another tenant's cache even without retaining objects long-term. Tests must monitor GC activity and tail latency of control tenants—not only memory directly attributed to the noisy tenant.

For off-heap/direct memory, ownership and release must be explicit. Tenant cancellations or timeouts must free buffers, permits, and tasks; check for leaks after stopping tenant workloads.

## 14. CPU, Worker, and Queue Fairness

When CPU is the primary shared resource, request throughput may misrepresent fairness if operations have differing costs. Collect service time or CPU time per operation class where reliable attribution exists.

For executors or schedulers, measure:

- Active/idle workers and task service times.
- Queue depth, queue age, and rejected task counts.
- Tenant share of completed work within the window.
- Context switches, CPU usage, and cgroup throttling.
- Workers blocked on I/O or locks.

If the scheduler uses weighted fair queueing, test first with all tenants continuously backlogged and equal operation costs. Only then switch to heterogeneous operation costs to test weighted service by work unit.

A tenant sending many tiny tasks should not be compared directly against a tenant sending fewer CPU-heavy tasks. Measure CPU milliseconds, bytes processed, or operation-class costs as service units. Document conversion formulas and never rely on unverified estimates to claim fairness.

Per-tenant queues prevent a single huge queue from being monopolized by a high-traffic tenant, yet separate queues alone do not create fairness. The scheduler still needs a dequeue policy across queues; queue counts and total queued bytes must also remain bounded.

## 15. Configuring Load Generators for Distinct Tenants

A k6 script can use `constant-arrival-rate` to keep offered load independent of response time. With Gatling or JMeter, use equivalent arrival-rate models and record requests dropped prior to hitting the service.

Configuration should include:

| Component | Configuration details |
|---|---|
| Tenant list | Fixed list of test tenants |
| Credentials | Separate tokens or client certificates per tenant |
| Arrival rate | Total rate split evenly or per defined demand |
| Scenarios | Operation mix and payload class tied to each tenant |
| Tagging | Tenant ID and operation tags in test output |
| Duration | Warm-up, steady-state, burst, and recovery |
| Generator capacity | CPU, memory, network, VU/worker headroom |

For equal-demand fairness, distribute arrivals evenly and raise total rate enough so all tenants stay backlogged. For weighted fairness, ensure low-weight tenants still maintain continuous demand; weights should govern granted service share, not accidentally scale offered demand and make outcomes indistinguishable.

Retrieve credentials from secret stores or CI secrets—never commit them in scripts. Tenant identity must come from production-equivalent authentication. Tenant tags can be granular in load-test outputs, but should not become unbounded metric labels in production.

Example iteration pseudocode:

~~~text
tenant = tenants[scenario_iteration mod tenant_count]
credential = secret_store.lookup(tenant)
request = build_request(operation_mix[tenant])
send(request, credential, tags={tenant, operation})
record(offered_time, start_time, end_time, status)
~~~

Record `offered_time` to compute latency from scheduled dispatch time, even when generators or services are busy. Measuring solely from when a worker actually sends hides queueing inside the generator.

## 16. Verifying Data Isolation and Correctness

Resource fairness does not guarantee data isolation. Each tenant needs separate datasets and clear markers to catch cross-tenant reads/writes.

Checks should cover:

- Tenant A cannot read, update, or delete B's records.
- Cache keys and invalidations use proper tenant namespaces.
- Jobs, events, messages, and callbacks preserve tenant context end-to-end.
- Retries or replays never apply side effects to another tenant.
- A's rate limit/quota counters never deduct from B.
- Tenant deletion/cleanup never deletes another tenant's data or cache entries.
- Background workers never reuse stale tenant context from previous tasks.

During load tests, run correctness assertions alongside load metrics. Capture tenant identity from authenticated credentials and match it against the owner of returned records. Do not check only HTTP 200; responses can succeed while returning another tenant's data.

Use non-overlapping test IDs, tenant markers, and checksums if needed. After tests, audit record counts, owners, events, and side effects, confirming deletions and updates applied strictly to the right tenant.

## 17. Tenant Churn, Lifecycle, and Cleanup

Changing tenant populations can create costs outside the request path. Test creating new tenants, short-lived tenants, suspended tenants, and deleted tenants while other tenants continue sending load.

Observe:

- Live tenant contexts, cache namespaces, and scheduler queues.
- Pools/connections created, reused, and closed.
- Background tasks still running after a tenant is disabled.
- Memory, FDs, and threads after tenants depart.
- Time to reclaim quotas, permits, and state.
- Success rate of new-tenant requests during warm-up.

After stopping tenant load, wait through lifecycle cleanup and verify resources return to reasonable baselines. Do not demand RSS drop immediately post-test since the JVM/allocator may hold committed arenas; inspect heap occupancy, cache entries, direct buffers, FDs, pool states, and cgroup trends.

## 18. Evaluating Fairness Algorithms

If the system uses a specific scheduler or queue policy, test that exact policy rather than comparing only total throughput.

- **Round robin:** each tenant gets alternating turns. Suitable when task costs are nearly equal; differing task costs can skew CPU-time fairness.
- **Weighted round robin:** turns or service ratios scale by weight. Evaluate shares over long enough windows so short-term variance is not mistaken for policy failure.
- **Deficit round robin:** tenants accrue deficit per quantum and tasks consume deficit by cost. Suitable when task sizes vary; verify cost estimates and quanta.
- **Weighted fair queueing:** models sharing by weight and service cost. Measure actual service units, queue wait, and latency of large vs. small tasks.
- **Max-min fairness:** steadily raises allocations for low-share tenants until they hit demand or capacity. Useful when demand is uneven.

For all policies, inspect both short and long windows. Short windows reveal latency and burst behavior; long windows reveal cumulative shares. A policy may look fair on cumulative service while inflicting high p99 queue waits on tenants with large tasks.

Record policy configuration, weights, quanta, priorities, admission limits, and scheduler versions. If config shifts between runs, comparisons are no longer equivalent.

## 19. Executing a Multi-Tenant Test Campaign

A campaign can be structured in phases:

1. **Validate setup:** use production-like test/staging environments; verify tenant credentials, data namespaces, image/config versions, limits, and generator headroom. Run in production only with approval, bounded blast radius, test tenants, and emergency kill switches.
2. **Single-tenant baseline:** run each workload class individually to measure baseline service time and resource costs.
3. **Equal-share baseline:** run same-tier tenants with identical workloads and sufficient demand.
4. **Weighted-share run:** keep workloads equivalent and vary weights per policy.
5. **Noisy-neighbor run:** hold control tenants fixed and add a tenant stressing one resource at a time.
6. **Combined pressure:** after understanding individual resources, combine CPU, memory, I/O, or pool pressure under control.
7. **Recovery:** stop noisy tenants and measure queue drain time, latency recovery, pool cleanup, and resource trends.
8. **Repeat:** rerun with identical seeds/config at least three times or until variance stabilizes; report median and inter-run range/percentiles.

Before each run, reset or version test data, queues, and cache states identically. Record warm-up separately; never blend JIT/cache warm-up into steady-state results. Wait for resources and backlogs to stabilize between runs, or explicitly document remaining deltas.

Vary only one primary factor in each diagnostic test. Once individual factors are understood, run combined scenarios to test interactions among schedulers, pools, caches, and downstream systems.

## 20. Metrics to Collect in the Same Window

| Group | Per-tenant | Global/runtime |
|---|---|---|
| Traffic | Offered/admitted/completed/rejected, operation mix | Total arrival/completion/drop rates |
| Latency | p50/p95/p99, queue wait, acquire wait | End-to-end and downstream latency |
| Fairness | Completed work, weight, backlog duration | Scheduler shares and total capacity |
| CPU | Service time or CPU attribution if available | Process CPU, CPU quota, throttling, node pressure |
| Memory | Cache/data footprint and in-flight payloads | Heap, GC, direct memory, RSS, cgroup memory |
| Threads | In-flight, task counts, tenant queues | Platform threads, virtual threads, executor active/queued |
| Connections | Pool leases, pending acquires, timeouts | FD count, socket count, global pool utilization |
| Reliability | Tenant errors, timeouts, 429/503, retries | Restarts, OOMs, circuit breakers, downstream saturation |
| Recovery | Tenant backlog drain and cleanup | Time to recover, resource baseline trends |

Every metric requires scope, units, statistic type, and source. For instance, CPU time is a cumulative counter needing deltas; queue depth is a gauge; latency needs windowed percentiles; fairness share derives from completed work and weights.

Synchronize clocks and windows across load generators, application metrics, JMX/JFR, process metrics, and cgroups. Keep tenant identities in load-test outputs; production dashboards can aggregate by tier or top-N to control cardinality.

Report per-run outcomes alongside median and spread across runs. If the fairness index or slowdown swings sharply across runs, locate noise sources such as node contention, cache state, generator saturation, or tenant assignment before drawing conclusions.

Never rely solely on system-wide averages. One tenant can violate p99 while the fleet average looks fine. Always examine distributions by tenant class and control groups.

## 21. Pass/Fail Criteria and Acceptance Thresholds

Define thresholds upfront tied to real SLOs and commitments. The table below is a template to fill in, not product defaults:

| Criterion | Pass condition |
|---|---|
| Tenant SLOs | Every tenant/tier stays within latency and error SLOs |
| Noisy-neighbor isolation | Control-tenant slowdown stays within allowed threshold |
| Quota enforcement | Over-quota tenants are rejected/throttled per policy |
| Fairness | Normalized service shares stay within allowed deviation over long enough windows |
| Starvation | Backlogged tenants are served within queue-wait bounds |
| Resource bounds | Queues, threads, FDs, pools, caches, and buffers stay within hard bounds |
| Data isolation | Zero cross-tenant reads/writes/caches/events |
| Recovery | Latency and backlogs return to target thresholds within defined time |
| Generator validity | Generator never bottlenecks and drops no unexpected requests |

For equal-weight tenants with shared backlogs, set thresholds on fairness index and normalized-share spread. For weighted tenants, compute `x_i = service_i / weight_i` and evaluate dispersion. Base thresholds on policy, window duration, and measurement noise.

A test PASSES only when both fairness and SLOs pass. High fairness while every tenant is slow is a capacity failure. High aggregate throughput while one tenant starves is a fairness/isolation failure. Never rely on total throughput as the sole criterion.

## 22. Checking Aggregate Budgets and Headroom

Per-tenant budgets must sum within global limits. If every tenant gets an independent quota whose sum exceeds downstream capacity, the system can still overload.

For connection pools:

~~~text
sum(tenant_connection_limit) + system_reserve
    <= downstream_connection_capacity
~~~

For bounded queues:

~~~text
sum(tenant_queue_limit) + shared_queue_limit
    <= process_pending_task_budget
~~~

For tenant caches:

~~~text
sum(tenant_cache_budget) <= tenant_cache_global_budget
~~~

These formulas apply only when quotas are genuinely enforced and components share consistent units. Reserve capacity for health checks, background tasks, migrations, control planes, and operational tasks.

Use Little's Law to estimate average concurrency:

~~~text
average_in_flight = arrival_rate * average_response_time
~~~

This is a steady-state average relationship, not a safe concurrency bound. When latency rises, in-flight can climb rapidly unless bounded by admission control. Test queue caps, concurrency caps, and timeouts to ensure pending work never grows without bound.

For shared heap, never sum tenant quotas and assume hard heap partitioning. Only structures with explicit accounting/enforcement such as cache namespaces or per-tenant data budgets can be directly capped. Always retain global heap/native headroom for runtime overhead and non-tenant-attributed workloads.

## 23. Interpreting Result Patterns

| Observed pattern | Possible cause | Verification step |
|---|---|---|
| Tenant A has high throughput, B low despite equal weights | Unfair scheduler or differing workload costs | Compare operation mix, service time, and normalized share |
| High Jain index yet all tenants have poor p99 | Insufficient total capacity or overload | Check SLOs, queue age, and CPU/memory/pool saturation |
| Control tenant slows when A bursts | Shared queue, pool, or GC contention | Cross-check queues, acquire wait, GC, and cgroups |
| A gets 429s yet CPU/queues still spike | Rejection happens too late or retry amplification | Inspect admission point, retry budget, and request allocations |
| A's queue fills and B also gets rejected | Improper shared queue/global cap or scheduler | Inspect global bounds, queue isolation, and reserved capacity |
| New tenants cause FDs/threads to climb continuously | Pool/context lifecycle lacks cleanup | Stop churn, measure resource trends, check idle cleanup |
| Throughput looks fair yet queue waits diverge | Differing task costs/priorities or queue scheduling | Measure service units, queue age, and per-operation latency |
| RSS rises after tenant churn while heap stays flat | Native/direct/mapped memory or allocator retention | Inspect NMT, buffer pools, `smaps`, and cgroups |
| Control tenant fails when A's dependency slows | Insufficient bulkhead or circuit breaker isolation | Inspect pools, timeouts, breaker scope, and dependency routes |
| Data correctness fails despite passing SLOs | Tenant context or data namespace leakage | Inspect auth identity, cache keys, events, and background context |

Never jump to a cause from a single table row. Pick a hypothesis, gather independent evidence, and rerun a narrowed scenario to confirm.

## 24. Common Pitfalls

- **Using requests/second as fairness for all workloads:** request costs can vary widely.
- **Computing Jain's index on tenants without backlogs:** low-demand tenants skew the index.
- **Scaling offered load by weight while evaluating service share:** stops measuring scheduler allocation.
- **Looking only at aggregate throughput:** one tenant can starve while totals stay high.
- **Looking only at average latency:** small tenants' p95/p99 can be masked.
- **Running only noisy-neighbor scenarios:** misses equal share, weighted share, churn, and recovery.
- **Running closed-loop and claiming fixed arrival-rate capacity:** offered load shrinks when the service slows.
- **Failing to monitor the load generator:** generator saturation invalidates results.
- **Extracting tenants from unauthenticated headers:** tests may measure wrong tenants or bypass auth paths.
- **Putting all tenant IDs into production metric labels:** cardinality can explode uncontrollably.
- **Assuming per-tenant queues create fairness automatically:** schedulers still need cross-queue selection policies.
- **Assuming per-tenant pools need no aggregate cap:** growing tenant counts can exhaust downstream connections.
- **Assuming shared heap supports hard per-tenant quotas:** distinguish cache/data budgets from JVM heap partitions.
- **Not keeping control tenants steady:** makes interference unmeasurable.
- **Failing to reset/version test data:** makes runs incomparable.
- **Skipping recovery checks:** queues, caches, pools, or buffers may fail to release after tenants stop.
- **Changing multiple settings simultaneously:** prevents attributing which change produced the outcome.

## 25. Pre- and Post-Run Checklist

- [ ] Identify tenant identities, tiers, weights, quotas, and SLOs from current policies.
- [ ] Confirm dedicated credentials and proper tenant data namespaces.
- [ ] Lock down workload mix, payload distribution, and service units.
- [ ] Select open-loop/closed-loop matching the questions being answered.
- [ ] Verify generator has adequate CPU, memory, network, and connection capacity.
- [ ] Establish per-tenant baselines and equal-share baselines.
- [ ] Run weighted-share tests with all tenants backlogged.
- [ ] Run noisy-neighbor tests holding control tenants at fixed load.
- [ ] Test bursts, retries, slow dependencies, and tenant churn.
- [ ] Collect offered/admitted/completed/rejected and latency percentiles per tenant.
- [ ] Collect queue, worker, pool, CPU, heap, GC, direct memory, FD, and cgroup metrics.
- [ ] Compute normalized service shares and fairness index on fully backlogged tenants.
- [ ] Confirm quotas, queues, pools, and caches stay within global budgets.
- [ ] Run data-isolation assertions under load.
- [ ] Stop noisy tenants and measure recovery/cleanup.
- [ ] Repeat runs with identical seeds, images/config, and test data versions.
- [ ] Document deviations, measurement limits, and unresolved causes.

## 26. Conclusion Principles

A valuable multi-tenant test measures isolation, fairness, SLOs, and resource bounds simultaneously. Use control tenants to quantify noisy-neighbor impact; use saturated tenants with equivalent workloads to assess equal or weighted shares; compute fairness only over groups with sufficient demand and identical service units.

Watch both per-tenant and global metrics. Rate limits, queues, executors, pools, caches, and retry budgets must be tested together because capping one layer can shift pressure to another. For shared heap, evaluate cache/data quotas and global memory headroom rather than assuming hard per-tenant partitions.

Conclude PASS only when tenants meet SLOs, resource bounds hold, zero starvation or cross-tenant data access occurs, fairness aligns with policy, and the system recovers after noisy load stops. Archive workloads, seeds, credential scopes, images/config, timestamps, and metrics so subsequent runs remain strictly comparable.
