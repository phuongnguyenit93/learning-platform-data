# Increasing Resource Contention While Keeping the Workload Representative

*Chapter: Concurrency and Contention*

Reliability testing needs to determine how a system responds when multiple operations simultaneously contend for CPU, memory, connection pools, database locks, thread pools, queues, and network. Simply increasing the number of requests is not enough to create a reliable test. If you change concurrency, read/write ratio, payload, tenant distribution, and incoming request rate all at once, the team cannot determine which factor caused degradation. If you only repeat an identical request, the test may miss bottlenecks that only appear when multiple business flows run together.

The goal of this lesson is to increase resource contention in a controlled manner while keeping the workload representative of real-world behavior. The team keeps key business characteristics stable, intentionally varies concurrency step by step, measures throughput, latency, and saturation, and compares them against SLI/SLO. The results must indicate what level of concurrency the system can sustain, which resource becomes the bottleneck, which request group is affected, and whether data remains accurate.

This skill belongs to `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`: evaluating the ability to sustain service when workload or dependencies increase load, detecting contention before it causes SLO violations, data errors, or cascading degradation.

## 1. Distinguishing concurrency, arrival rate, and throughput

The three concepts describe different aspects:

- **Concurrency** is the number of active operations at a given point in time. A request may be processing or waiting for CPU, database, lock, network, or a dependency.
- **Arrival rate** is the rate at which new workload enters the system, typically measured in requests or operations per second.
- **Throughput** is the rate at which the system completes work, typically measured in operations/second or transactions/second.

Increasing concurrency does not mean increasing arrival rate at the same ratio. If requests take longer because they wait for locks, the number of active requests can increase even when the rate of new incoming requests remains unchanged. Throughput can increase as concurrency rises in the low-load region, reach a plateau when resources saturate, and then decline when contention and retry overhead become excessive.

Little's Law describes a stable system:

\[
L = \lambda W
\]

Where L is the average number of work items in the system, λ is the average arrival rate or throughput, and W is the average time a work item spends in the system. For example, if the system completes 100 operations/second and the average residence time is 0.2 seconds, the average number of active operations is approximately 20. If latency rises to 1 second while throughput remains 100 operations/second, average concurrency rises to around 100. This can be a sign that requests are waiting on resources.

Do not use a single concurrency number as a proxy for load. Record arrival rate, in-flight work, throughput, queue depth, and latency simultaneously.

## 2. Defining a representative workload before increasing contention

A representative workload describes how the system is used in practice. It does not need to reproduce every request, but it must preserve the characteristics that affect resources, processing order, and business outcomes.

### 2.1. Building a workload profile

A profile should define at a minimum:

| Characteristic | What to define | Example |
|---|---|---|
| Operation types | Main business flows | Read status, create transaction, update profile |
| Operation ratio | Distribution across request types | 70% reads, 20% writes, 10% reports |
| Arrival pattern | Load rate and shape | Steady, burst, hourly, or event-driven |
| Payload size | Request/response sizes | Small, medium, large |
| Data cardinality | Number of records and diversity | New accounts and long-active accounts |
| Data skew | Degree of concentration on certain keys | Some tenants or products receive heavy traffic |
| Session behavior | Sequence of user actions | Read list, open details, update |
| Think time | Pause between actions | Waiting to view results before the next request |
| Background work | Concurrently running jobs | Consumer, scheduler, cleanup, reconciliation |
| Dependency mix | Services called | Database, cache, identity, payment, object store |
| Failure behavior | Reaction on error | Retry, fallback, queue, circuit breaker |

The ratios in the examples are illustrative only. Use anonymized logs, telemetry, product analytics, or approved business requirements to build the profile. Do not infer the workload solely from a single popular endpoint.

### 2.2. Preserving distributions, not just total requests

Two tests sending the same 10,000 requests can create completely different pressure. Requests reading uniformly distributed keys may mainly stress CPU and cache. Requests updating the same account can cause lock contention and serialization. Large payloads increase network, memory, and garbage collection pressure. Requests calling a shared dependency can exhaust connection pools or quotas. Requests split evenly across many tenants may fail to expose hotspots of large tenants.

Therefore, the profile must preserve request ratios, key distribution, data sizes, and dependency relationships. Total requests are only one part of the model.

### 2.3. Preserving correlation between business steps

Many systems do not receive independent requests. A journey may consist of logging in, reading a list, opening details, updating, and querying status. If the test only calls the update step without the preceding read step, cache hit ratio, session state, and lock patterns will differ.

Model critical sequences as user journeys or transaction groups. Preserve correlation IDs and data relationships so that steps within the same journey act on the same entity when appropriate.

### 2.4. Data with realistic diversity and skew

Create test data with multiple tenants of varying sizes, new and old records, partitions or shards with realistic distributions, hot keys and rarely accessed keys, small/large payloads at measured ratios, and relationships between entities so join queries and concurrent updates resemble production.

If all requests use a single ID, the test may exaggerate lock contention. If all requests use completely random IDs, the test may eliminate hotspots that actually exist in production. Choose the distribution intentionally and document it clearly in the manifest.

## 3. Choosing the right load model

### 3.1. Closed workload model

In a closed model, a fixed number of virtual users send requests, wait for responses, pause for think time, and then send the next request. When the system slows down, these users naturally reduce the rate at which they send new requests.

This model fits when real users wait for a result before continuing, such as a UI workflow with sequential steps. However, it can mask degradation: when latency rises, the generator automatically sends fewer requests, causing the arrival rate to drop right when the system is slowing down.

### 3.2. Open workload model

In an open model, requests arrive according to an arrival-rate schedule independent of response time. If the system slows down, the number of waiting requests can grow. This model fits event ingestion, webhooks, message consumers, scheduled jobs, or APIs receiving traffic from many independent clients.

Limit queue size and run duration to avoid creating uncontrolled load. When arrival rate exceeds serving capacity, observe queue growth, rejections, timeouts, and backpressure.

| Real-world behavior | Suitable model | What to preserve |
|---|---|---|
| Users wait for response before next action | Closed | User count, think time, journey |
| Events arrive at an external rate | Open | Arrival rate, bursts, payload distribution |
| Consumers process a queue continuously | Arrival-driven | Message rate, batch size, redelivery |
| Batch jobs have a fixed worker count | Concurrency-controlled | Worker count, batch size, schedule |
| Mixed system | Combine multiple profiles | Each load source and its contribution ratio |

A system may require multiple models at the same time. For example, API user traffic is a closed workload, webhooks are an open workload, and background consumers have fixed worker concurrency. Separate the profiles to understand each source's contribution before running a mixed load.

### 3.3. Avoiding coordinated omission

Coordinated omission occurs when the load generator only measures the latency of requests it actually managed to send. If the system slows down, the generator also slows down sending, so time intervals when requests should have been issued but were not generated are omitted from statistics. Results can make tail latency look better than reality.

For open workloads, record both scheduled arrival time and actual send time. Measure queueing delay before the request reaches the service, service response time, and end-to-end latency from the moment the request should have been issued until completion. Use a tool capable of correcting for coordinated omission or explicitly record missed/late arrivals. Report clearly how latency is calculated.

## 4. Increasing contention step by step

The goal is to find the relationship between concurrency and system outcomes while keeping the workload profile unchanged.

### 4.1. Baseline

Run the workload at a low level to verify that operations function correctly, test data and dependencies work, the request mix matches the profile, the load generator has spare capacity, latency/throughput/resource metrics are collected, and there are no configuration or data errors that distort results.

The baseline serves as the reference point for subsequent concurrency levels.

### 4.2. Controlled ramp-up

Increase concurrency in predefined steps, for example 10, 20, 40, 60, 80, and 100 workers. These steps are examples only; choose steps small enough to pinpoint where degradation begins.

At each step:
1. Keep the operation mix and data distribution unchanged.
2. Wait for the system to stabilize after increasing load.
3. Measure over a sufficiently long window.
4. Record arrival rate, in-flight work, throughput, latency, and saturation.
5. Check error rate and business invariants.
6. Proceed to the next step only when stability conditions are met.

If you need to change arrival rate, payload mix, or data skew, do so in a separate experiment or record it as an intentional independent variable.

### 4.3. Step-load

Step-load holds a fixed load level for a period of time and then increases to the next level. This helps compare throughput and latency at each contention level.

Observe whether throughput scales proportionally with concurrency, at which step p95/p99 latency begins to climb, whether queue depth keeps growing even when arrival rate is constant, which pool/CPU/memory/lock wait reaches its threshold, and whether the system recovers quickly when load drops.

### 4.4. Burst and spike

Burst tests verify the ability to absorb a rapid surge in load. Keep the operation mix, data skew, and payload distribution unchanged; vary arrival rate over a short interval.

Measure the time to accept and queue requests, ramp up active workers, hit pool or queue limits, return to normal latency, and drain remaining backlog. Burst tests require limits and stop conditions so you do not lose the ability to collect evidence.

### 4.5. Soak at steady contention

After identifying the target load level, run longer to detect connection leaks, memory growth, prolonged garbage collection, long-held locks or transactions, accumulating queue backlog, cache eviction, rising retries, and background jobs contending with main traffic.

Concurrency does not need to be at maximum; it must represent expected load and the headroom to be validated.

## 5. Resource types prone to contention

### 5.1. CPU and scheduler

Many runnable workers can contend for CPU. As CPU approaches saturation, context switching, run queue, and wait times increase. Monitor CPU utilization by process/container and host, CPU throttling, run queue, context switches, and CPU time per operation if available.

High CPU alone does not prove CPU is the root cause. A thread can consume CPU due to retry loops, serialization, compression, or logging. Compare profiles across operations and load levels.

### 5.2. Memory and garbage collection

High concurrency increases the number of live request states, buffers, objects, and responses. Memory pressure can lead to frequent GC, long pauses, paging, or OOM.

Monitor heap/working set and memory limits, allocation rate, GC frequency and pause duration, object retention, buffer/cache size, and OOM/restart count. Keep payload size distribution stable as concurrency increases to distinguish the impact of concurrent request count from data size.

### 5.3. Thread pool and task executor

If tasks exceed thread count or queue capacity, executor wait time rises. An overly large thread pool can also increase context switching and downstream connection counts.

Record configured pool size, active threads, queued tasks, rejected tasks, task wait time, and task execution time. Do not enlarge the thread pool just to make the queue disappear without determining CPU and downstream limits.

### 5.4. Database connection pool

Each request may require one or more connections. When the pool is exhausted, requests wait to acquire a connection even if database CPU is not high. Monitor active/idle connections, pending borrowers, acquisition wait, timeouts, connection lifetime, and actual connection count on the database.

If you increase worker count while keeping pool size fixed, pool contention may be the intentional subject of the experiment. State this explicitly. If you change pool size at the same time, you cannot attribute latency changes solely to concurrency.

### 5.5. Locks, latches, and transactions

Requests updating the same row, index page, aggregate, or shared resource can serialize. Measure lock wait, deadlocks, transaction duration, row conflicts, optimistic retries, and serialization failures.

Distinguish lock contention, hot keys, long transactions, lock convoys, and deadlocks. Record lock owner, wait duration, resource/key class, and query/operation type in a way that does not expose sensitive data.

### 5.6. Cache and distributed coordination

Caches can reduce database load, but they also suffer from hotspots when many requests read/write the same key. Simultaneous cache misses can trigger a stampede. Distributed locks or leases can become serialization points.

Monitor hit/miss, eviction, key concentration, refresh concurrency, lock wait, and lease expiry. Test behavior when the cache is cold, warm, or has lost part of its nodes.

### 5.7. Network and dependency pools

Connection limits, socket exhaustion, DNS, TLS handshakes, bandwidth, and downstream rate limits can all constrain throughput. Monitor connection reuse, pending requests, timeouts, retransmissions, dependency latency, and quota rejections.

Do not conclude an internal service is slow if requests spend most of their time waiting on dependencies. Separate queueing time, local processing time, and downstream wait.

## 6. Keeping the workload representative while changing concurrency

A valid experiment must distinguish controlled variables from observed variables.

| Category | Example | How to handle |
|---|---|---|
| Controlled variable | Concurrency level | Increase on a defined schedule |
| Workload invariant | Operation mix, payload mix, data skew | Keep stable across steps |
| Environment | Build, config, replica count, DB tier | Keep unchanged or explicitly document changes |
| Observations | Throughput, latency, queue, saturation | Collect over the same window |
| Correctness | Duplicates, missing updates, invariant violations | Verify after each step |
| Noise | Background jobs, deploys, noisy neighbors | Record and mark run invalid if impacted |

### 6.1. Keeping operation ratios unchanged

If the workload profile has 70% reads, 20% writes, and 10% report queries, keep those ratios at every concurrency level. Do not let the generator shift to 100% read requests when write workers slow down, unless that is real client behavior you intend to simulate.

### 6.2. Keeping key and tenant distributions unchanged

Use a fixed seed or dataset to reproduce data skew. Each run should store the seed, tenant distribution, key hotness, and number of entities used. If a test varies the random seed, run enough iterations to evaluate variance and avoid comparing a lucky run against an unfavorable one.

### 6.3. Keeping payload and response sizes unchanged

Payload size affects parsing, allocation, network, and storage. Maintain the payload size histogram according to the profile. Response size and returned record counts must also match; holding only request size constant can miss response-side serialization costs.

### 6.4. Keeping session behavior and think time unchanged

If real users wait for results before acting again, preserve think time or session behavior. If the workload is event-driven, do not add artificial think time. The model must match the real traffic source.

### 6.5. Keeping background load consistent

Background consumers, compaction, backups, schedulers, cleanup, and reconciliation can contend for CPU, disk, network, or connections. Decide explicitly whether the test runs them. If production normally runs these jobs, include a dedicated profile or mixed-load run that incorporates them.

## 7. Data design and correctness under contention

Increasing concurrency can expose race conditions, lost updates, duplicate writes, and incorrect event ordering. Do not measure performance alone; verify business invariants.

Examples:
- Balances must not go negative if business rules forbid overdrafts.
- One idempotency key creates at most one transaction.
- Total reservations do not exceed capacity.
- Entity versions do not regress.
- Concurrent updates do not lose committed changes.
- Events are not applied twice if the consumer contract requires deduplication.
- Parent-child relationships and ledgers must be consistent after the workload finishes.

Use unique constraints, optimistic versioning, row locks, atomic updates, idempotency keys, and reconciliation appropriately. Tests must verify results against the authoritative data source after queues drain and transactions complete.

### 7.1. Hot-key scenario

Run a profile where a defined fraction of requests concentrates on a specific set of keys while keeping other operation ratios unchanged. Compare against a uniformly distributed profile to quantify degradation caused by skew.

Do not use a single key if production has multiple hot keys. Document the number of hot keys, concentration ratio of traffic, and lock hold time.

### 7.2. Read/write contention

Run concurrent readers and writers on the same entity or related entity set. Observe read latency, write latency, lock waits, version conflicts, and stale reads if replicas exist.

Verify the consistency contract: read-after-write, monotonic reads, or eventual consistency depending on the system. Do not treat every stale read as a bug if the contract allows eventual consistency; measure convergence lag and verify published bounds.

### 7.3. Transaction size

Long transactions hold locks and connections for longer durations. Compare small versus large transactions only when that is the experiment variable. Record row counts, transaction duration, statement count, and lock duration. Do not mix transaction size changes with concurrency changes if the goal is to isolate contention impact.

## 8. Procedure for running an experiment

**Step 1 — Write a hypothesis.** For example: "When increasing concurrency from 40 to 80 in the standard workload profile, throughput increases, but p99 of update operations rises due to lock wait on the hot account group. There are no duplicates or lost updates." The hypothesis must predict which metrics and resources may be affected.

**Step 2 — Lock the workload manifest.** Record build/commit, service configuration, replica count, resource limits, database tier, pool sizes, index versions, operation mix, arrival model, payload/data distributions, random seed, session/think time, background workload, dependency versions/quotas, concurrency steps, ramp duration, measurement window, SLOs, and stop conditions.

**Step 3 — Verify the generator.** Ensure the load generator has sufficient CPU, memory, network, and connections. Run a small baseline and separately scale generator capacity to confirm it is not the bottleneck. If the generator saturates, service results are unreliable.

**Step 4 — Warm-up.** Warm up the service, connection pools, runtime, caches, and database buffers following a consistent procedure. Exclude warm-up from steady-state measurements if steady state is the goal. If cold-start is the goal, design a separate experiment.

**Step 5 — Ramp concurrency.** Increase step by step while keeping workload invariants constant. Each step has a ramp period, stabilization period, measurement window, cooldown, and stop conditions.

**Step 6 — Collect evidence.** Gather logs, traces, metrics, queue statistics, database statistics, operation results, and fault/event timelines. Synchronize timestamps across components. Tag with run ID and scenario ID to trace data back to the same experiment.

**Step 7 — Reconcile correctness.** Count received, completed, failed, and pending operations; check for duplicate/missing side effects; verify data invariants; reconcile retries/redeliveries; look for open transactions or abnormally long-held locks.

**Step 8 — Analyze and conclude.** Identify the first step with an SLO violation or saturation. Locate the corresponding resource wait. Compare against baseline and repeated runs. If evidence is insufficient to establish causation, mark inconclusive rather than guessing.

## 9. Metrics to monitor

### 9.1. Workload and outcomes

| Metric | Why it is needed |
|---|---|
| Scheduled arrival rate | Intended load demand to issue |
| Actual arrival rate | Rate of requests actually sent |
| In-flight requests | Actual concurrency level |
| Completed throughput/goodput | Valid completed work |
| Queue depth and queue age | Waiting work and wait delay |
| p50/p90/p95/p99 latency | Response time distribution |
| Timeout/error/rejection rate | Quality of service |
| Retry attempts per operation | Retry cost and load amplification |
| Missed/late arrivals | Generator unable to keep up with schedule |

Goodput counts only valid completed operations, excluding duplicate retries or fast error responses.

### 9.2. Resource saturation

Monitor CPU utilization/throttling/run queue; memory working set, allocation rate, GC pauses, and OOM; thread pool active/queued/rejected; database connection active/idle/pending/acquire wait; lock wait, deadlock, transaction duration, and serialization retries; cache hit/miss/eviction/hot-keys; network throughput/sockets/retransmissions; disk IOPS/latency/queue depth; dependency latency/quota/timeout/error rate.

### 9.3. Fairness and grouping

An overall workload can meet SLOs while large tenants or less common operations degrade. Break down metrics by operation type, tenant/traffic class, payload size class, hot-key versus cold-key, read versus write, and interactive versus background.

Use labels with controlled cardinality. Put detailed identifiers in traces/logs rather than putting every operation ID into metrics.

### 9.4. Tail latency

Average latency can hide a subset of requests waiting very long for locks. Use percentiles and histograms with sufficient resolution in the tail. Report sample counts per window; p99 from a very small sample has high uncertainty. Compare using the same percentile calculation across runs and do not improperly merge histograms.

## 10. Detecting when the load generator becomes the bottleneck

A generator can run out of CPU, exhaust sockets, lack file handles, hit network limits, or fail to sustain the arrival schedule. When that happens, the service appears to handle load well because it never actually received the intended load.

Signs:
- Actual arrival rate is lower than scheduled arrival rate.
- Generator CPU or network hits its limit.
- Request generation lag increases over time.
- Active client worker count hits its ceiling.
- Generator experiences local socket errors or timeouts.
- Service throughput stops rising even though no service saturation is observed.
- Service-measured latency and end-to-end latency diverge unusually.

Mitigations:
1. Monitor the generator as part of the test system.
2. Use multiple generators when needed and distribute load in a controlled way.
3. Measure scheduled/actual arrivals and generation lag.
4. Separate client-side, network, and service metrics.
5. Run a smaller test workload to determine generator limits.
6. Mark the run invalid if the generator cannot meet the schedule.

Do not sum throughput across multiple generators if overlapping requests or duplicate retries exist. Each request needs a run ID and attempt ID for deduplication during aggregation.

## 11. Controlling confounding variables

| Factor | Control method |
|---|---|
| Deploy or config change | Pin build/config throughout the entire run |
| Database maintenance/backup | Record schedule and state; separate profiles with/without maintenance |
| Cache cold/warm | Standardize warm-up or separate cold-cache experiments |
| Background jobs | Keep schedule fixed or explicitly log jobs running during the run |
| Noisy neighbor | Monitor host/node contention |
| Data drift | Snapshot or regenerate dataset per manifest |
| Dependency quota | Record quotas and response rates |
| Clock skew | Synchronize clocks or use monotonic durations |
| Generator saturation | Monitor scheduled/actual arrivals and generator resources |
| Different retry policies | Pin policy/version across steps |

If a factor changes unexpectedly, mark the run as impacted. Do not discard outliers just because they worsen results; explain the root cause and decide whether to rerun.

## 12. Stop conditions and safety under load

Before running, set limits on concurrency, arrival rate, queue depth/age, error rate, timeouts, CPU/memory/disk/network, database connections and lock waits, run duration, incorrect/duplicate data thresholds, and emergency stop conditions.

Stop ramping load when SLOs are continuously violated over a defined window, queues grow without draining, errors/timeouts climb rapidly, resources hit safety limits, signs of duplicates/lost updates/corruption appear, the generator or telemetry becomes unreliable, or shared dependencies exceed allocated quotas.

Tests must run in authorized environments and on authorized data. Use dedicated test tenants, accounts, namespaces, and credentials. Have cleanup and post-run verification mechanisms. Never allow tests to create real transactions or irreversible side effects.

## 13. Example: increasing concurrency for a mixed API workload

Suppose a service handles three operation types: reading order status, updating processing status, and creating reservations for capacity-limited resources. The assumed workload profile is 65% reads, 25% updates, and 10% reservations. Read requests spread across many orders; updates partially concentrate on active orders; reservations moderately concentrate on popular resources. Background consumers process events simultaneously.

Experiment design:
1. Create a dataset snapshot with documented tenant and key distributions.
2. Fix operation ratios, payload sizes, and think time.
3. Warm up caches and connection pools following procedure.
4. Run baseline at concurrency 20.
5. Ramp to 40, 60, 80, and 100, keeping a fixed measurement window at each step.
6. Monitor p95/p99 by operation, DB pool wait, lock wait, CPU, queue age, and generator lag.
7. After each step, reconcile reservation capacity and order states.
8. Rerun steps near the degradation point to evaluate variance.

Hypothesis: at high concurrency, reservations may serialize on hot resources. If lock wait increases alongside reservation p99 while read latency stays stable, evidence supports contention on the reservation path. If all operations slow down together and CPU throttling rises, the bottleneck may be compute or host capacity.

Do not conclude from correlation alone. Use traces, database wait events, and repeated runs to verify. If pool size or indexes change between steps, treat that as a separate experiment.

## 14. Sample workload manifest

The YAML template below records variables to hold steady and concurrency steps. Values are placeholders that must be replaced with verified data.

~~~yaml
experiment:
  run_id: "<unique-run-id>"
  service: "VALIDATION_TESTING_TYPE_RELIABILITY_TEST"
  scenario: "representative-workload-resource-contention"
  environment: "<approved-test-environment>"
  build: "<commit-or-image-digest>"
  config_revision: "<config-version>"

workload:
  model: "open"
  arrival_rate_per_second: "<baseline-arrival-rate>"
  operation_mix:
    read_status: 0.65
    update_status: 0.25
    create_reservation: 0.10
  payload_profile: "<payload-distribution-reference>"
  data_snapshot: "<dataset-reference>"
  random_seed: "<seed>"
  tenant_distribution: "<tenant-profile-reference>"
  hot_key_distribution: "<key-skew-profile>"
  think_time: "<duration-or-not-applicable>"
  background_jobs: "<enabled-jobs-and-schedule>"

concurrency:
  levels: [20, 40, 60, 80, 100]
  ramp_duration: "<duration>"
  stabilization_window: "<duration>"
  measurement_window: "<duration>"
  cooldown_window: "<duration>"

environment_profile:
  service_replicas: "<count>"
  cpu_limit: "<limit>"
  memory_limit: "<limit>"
  thread_pool_size: "<count>"
  database_pool_size: "<count>"
  database_tier: "<tier>"
  dependency_quota: "<approved-limit>"

observability:
  metrics_dashboard: "<reference>"
  trace_query: "<reference>"
  log_query: "<reference>"
  generator_metrics: "<reference>"
  correctness_query: "<reference>"

guardrails:
  max_arrival_rate: "<approved-limit>"
  max_queue_depth: "<approved-limit>"
  max_error_rate: "<threshold>"
  max_resource_utilization: "<threshold>"
  max_run_duration: "<duration>"
  stop_on_data_invariant_violation: true

assertions:
  no_duplicate_business_effects: true
  no_lost_updates: true
  reservation_within_capacity: true
  operation_mix_within_tolerance: "<tolerance>"
  actual_arrival_matches_schedule: "<tolerance>"
  generator_has_headroom: true

assessment:
  result: "pass | fail | inconclusive"
  first_slo_violation_level: "<concurrency-or-none>"
  saturated_resource: "<resource-or-unknown>"
  evidence_refs: ["<artifact-reference>"]
  limitations: ["<known-limitation>"]
~~~

Do not fill the manifest with guessed values. Every placeholder must be replaced with verifiable measurements or references. If a field cannot be measured, record `unavailable` and explain its impact on conclusions.

## 15. Interpreting results and identifying bottlenecks

As concurrency increases, examine three signal groups simultaneously:

**Work efficiency:** throughput/goodput, operation completion rate, queue drain rate, and retry rate.

**User experience:** p50/p95/p99 latency, timeouts, rejections, and deadline misses by operation type.

**Resource pressure:** CPU, memory, pool wait, lock wait, queue age, network, and dependency latency.

| Observation | Hypothesis to investigate |
|---|---|
| Throughput plateaus, DB pool wait increases | Pool or database connections are the bottleneck |
| Update p99 increases, lock wait/deadlock increases | Row/key/index contention |
| All operations slow down, CPU throttling increases | Compute capacity or CPU-heavy work |
| Request queue grows, active workers hit ceiling | Executor/consumer concurrency limit |
| Service latency low but end-to-end latency high | Queue in front of service or network/gateway |
| Actual arrival lower than scheduled arrival | Load generator not producing enough load |
| Read latency rises after burst, cache misses rise | Cache churn or stampede |
| Throughput drops while retries rise | Retry amplification or dependency degradation |
| Large tenant is much slower | Fairness issue or tenant-specific hotspot |

These are investigation leads, not automatic conclusions. Confirm with traces, wait events, profiles, and repeated runs. High resource utilization is not necessarily a bottleneck if it does not introduce wait time or limit goodput.

### 15.1. Finding the saturation point

The saturation point is the region where adding concurrency no longer meaningfully increases goodput while increasing latency or errors. Identify it when throughput gains very little between two steps, p95/p99 rises sharply, queue age keeps growing, resource waits rise, retries/rejections increase, or the system takes time to drain backlog after load drops.

Record the concurrency level right before saturation and the first level that violates SLOs. Capacity planning requires headroom below the saturation zone—do not set operational limits equal to the point where overload begins.

### 15.2. Evaluating fairness

Compare latency and success rate across tenants, operation types, and traffic classes. If the overall workload meets SLOs while one group suffers starvation, the system may not meet reliability goals.

Document the fairness policy: FIFO, weighted fair queue, per-tenant limit, priority class, or best-effort. Verify that one load group does not monopolize shared pools or queues.

## 16. PASS, FAIL, and INCONCLUSIVE

**PASS** when the workload profile stays within tolerance, the generator produces full scheduled load, concurrency scales as planned, there are no business invariant violations, SLI/SLO targets are met at the target load, and evidence establishes resource headroom.

**FAIL** when the representative workload causes an SLO violation before the required concurrency level, queues do not drain within limits, duplicates/lost updates/capacity violations occur, a traffic class experiences out-of-contract starvation, or the system fails to recover after load drops.

**INCONCLUSIVE** when the generator saturates, the workload mix drifts outside tolerance, the environment changes uncontrollably, telemetry is missing, the dataset is unrepresentative, or noise prevents attributing causation.

A run with high throughput that produces incorrect data is FAIL. A run that fails to meet scheduled arrivals because the generator ran out of CPU is INCONCLUSIVE for service capacity, not PASS.

## 17. Common mistakes

- **Only increasing worker count:** can change arrival rate and concurrency simultaneously, obscuring the cause of degradation.
- **Repeating a single request:** misses operation mix, sessions, and data distribution.
- **Using a single key:** exaggerates unrepresentative hotspots or lock contention.
- **Using completely random keys:** erases real-world hot-key patterns.
- **Changing payload and concurrency together:** introduces confounding variables.
- **Measuring only average latency:** hides tail latency and starved requests.
- **Not recording scheduled arrivals:** misses coordinated omission and generator lag.
- **Not monitoring the load generator:** mistakes generator limits for service capacity.
- **Increasing pool size to hide queues:** can push pressure down to the database or dependencies.
- **Omitting background workloads:** misses contention that occurs in real operations.
- **Not checking business invariants:** performance looks good while data may be corrupt.
- **Running only once:** fails to evaluate variance or scheduling-dependent races.
- **Having no stop conditions:** can destabilize the test environment and lose evidence.
- **Aggregating all operations into one latency:** hides which operation type or tenant is impacted.
- **Concluding a bottleneck from utilization alone:** requires matching wait, queue, or saturation evidence.

## 18. Pre-conclusion checklist

- [ ] Workload profile is sourced and documented in the manifest.
- [ ] Operation mix remains stable across concurrency levels.
- [ ] Payload sizes and data cardinality are controlled.
- [ ] Data skew and hot-key distribution are described.
- [ ] Session behavior, think time, and background workload match the traffic source.
- [ ] Open/closed model is chosen based on real-world behavior.
- [ ] Scheduled arrival, actual arrival, and generation lag are recorded.
- [ ] Baseline and warm-up are executed consistently.
- [ ] Concurrency ramps in steps with stabilization and measurement windows.
- [ ] CPU, memory, thread pools, connection pools, and lock waits are monitored.
- [ ] Queue depth, queue age, retries, and dependency pressure are recorded.
- [ ] Latency percentiles and goodput are analyzed per operation.
- [ ] Load generator has sufficient headroom.
- [ ] Tenant fairness and hot-key impact are evaluated.
- [ ] Business invariants and post-run data are reconciled.
- [ ] Stop conditions and cleanup are defined.
- [ ] Confounding variables and run limitations are documented.
- [ ] Bottleneck conclusions are backed by trace/wait evidence and repeated runs.
- [ ] Capacity target has headroom below the saturation point.
- [ ] Results are classified as PASS, FAIL, or INCONCLUSIVE per defined criteria.

## 19. Test completion criteria

A test that increases resource contention while keeping the workload representative must answer these questions:

1. Which workload was simulated and why is it representative?
2. Were operation mix, payloads, data skew, sessions, and background load kept stable?
3. How were concurrency and arrival rate controlled, measured, and distinguished?
4. At what load level does throughput plateau or do SLOs begin to be violated?
5. Which resource saturates, and what evidence proves it is the bottleneck?
6. Which operation type or tenant is impacted most?
7. Are there duplicates, lost updates, starvation, or invariant violations?
8. Did the generator issue full load and is telemetry reliable?
9. Does the system drain queues and recover after load drops?
10. Does the safe operating concurrency have sufficient headroom below saturation?

When these questions are answered with a workload manifest, metrics, traces, database evidence, and reconciliation results, the team can distinguish real resource limits from test bias. Scaling concurrency while keeping the workload profile unchanged makes it possible to measure contention effects repeatably and determine whether the system still maintains SLIs/SLOs and business correctness at target load.
