# Validating Queue, Pool, Buffer, and Concurrency Limits

A load test is only valuable when it reveals how much work the system can admit, how much in-flight work it can hold, how long work waits before being rejected, and how it recovers after an overload burst. For JVM applications, queues, connection pools, buffers, and concurrency limiters together determine how much work is retained inside the system. Measuring only throughput or CPU can miss unbounded queue growth, connections held too long, bloated off-heap memory, or concurrent tasks exceeding downstream budgets.

This lesson shows how to turn those limits into quantitative budgets, design load scenarios to validate them, observe behavior at saturation, and confirm the system rejects or applies backpressure properly. The scope covers task queues, executors, connection pools, in-memory buffers, request concurrency, and shared limits across multiple replicas/containers.

## 1. Objectives and Validation Scope

A resource limit must be validated along three dimensions:

1. **Effective enforcement:** the system actually caps items, bytes, or active tasks at the configured bound.
2. **Boundary behavior:** requests wait, reject, slow down, drop, or fall back according to policy.
3. **Predictable impact:** queue wait, acquisition wait, latency, memory, threads, CPU, and downstream load remain within defined budgets.

For example, configuring a queue capacity of 1,000 does not prove the queue is bounded at 1,000. You must generate enough load to reach the threshold, confirm item count never exceeds it, verify behavior on subsequent enqueues, and measure whether the queue drains after load drops.

Similarly, a max connection pool of 40 does not mean the database receives at most 40 connections from the entire service. With 5 replicas, the theoretical total is 200—excluding background workers, migrations, monitoring, and other applications. Testing must validate limits at both the instance level and the downstream level.

### 1.1. Questions to Answer

| Component | Limit to prove | Behavior at limit | Confirmation metrics |
|---|---|---|---|
| Queue | Max items and/or bytes | Block, reject, drop, or backpressure | Depth, capacity, queue age, rejected |
| Connection pool | Max active connections and total system-wide connections | Wait for connection, timeout, or reject | Active, idle, pending, acquire wait, timeouts |
| Buffer | Retained bytes or buffer count | Stop allocating, block, drop, or return buffers | Used bytes, capacity, allocations, releases, direct memory |
| Concurrency | Concurrent requests/tasks running | Semaphore wait, reject, defer, or throttle | In-flight, active workers, permits, queue wait |
| Executor | Worker count, queue capacity, and total outstanding tasks | Rejection or chosen caller-runs policy | Active threads, queue size, completed, rejected |
| Downstream | Resource budget allocated for calling the service | Rate limiting or circuit breaker | Connections, concurrent requests, latency, errors |

Before running load, document where each limit resides: inside a library, inside the process, at the container, on the node, at the database, or at a shared service. Application-level measurements alone cannot replace metrics from the resource owner.

### 1.2. Distinguishing Capacity, Concurrency, and Throughput

- **Capacity** is the amount of work that can be held at one time, e.g., 500 items in a queue or 256 MiB of buffers.
- **Concurrency** is the number of work items actively being processed simultaneously, e.g., 32 workers or 40 borrowed connections.
- **Throughput** is the rate at which work finishes, e.g., 700 requests/second.
- **Latency** is the time a work item spends traversing the system or a specific stage.
- **Backlog** is work that has arrived but has not yet completed.

A system can have large queue capacity yet low throughput. In that case, the queue merely delays rejection and increases latency. A system can also have high concurrency without high throughput if workers spend most of their time waiting on I/O or lock contention.

## 2. Defining Budgets Before Generating Load

Budgets must derive from SLOs, downstream capacity, runtime/container limits, and expected load. Never pick queue sizes, pool sizes, or thread counts merely because they are framework defaults.

For each component, document:

- Hard limits of the platform or dependency.
- Budget allocated to the service.
- Reserve for background tasks, operations, and other clients.
- Target utilization under normal and expected peak conditions.
- Behavior when budgets are exceeded.
- Metrics and test stop thresholds.

### 2.1. Resource Budget Table

Use this table to align assumptions before testing:

| Budget | Value | Scope | Verification source |
|---|---:|---|---|
| Target arrival rate | requests/s or tasks/s | Whole service | Load plan/SLO |
| Max concurrency | tasks | Whole service and per replica | Limiter/executor |
| Queue capacity | items and bytes | Per queue | Config and runtime metrics |
| Pool max | connections | Per replica and whole service | Pool config/database |
| Buffer budget | bytes | Heap, direct/off-heap, per pipeline | JVM/container/config |
| Container memory limit | bytes | Per container | Cgroup/orchestrator |
| CPU quota | equivalent cores | Per container | Cgroup/orchestrator |
| Downstream connection budget | connections | All clients sharing dependency | Dependency owner |
| Queue wait budget | duration | By work type | Business SLO |
| Request deadline | duration | Full request and per dependency | API contract |

Do not merge queues with different purposes into a single number. Request queues, executor queues, producer message queues, and retry queues have different inflow/outflow rates, lifetimes, and data-loss policies. One bounded queue cannot protect the system if another queue remains unbounded.

### 2.2. Calculating Budgets from Shared Limits

Given a dependency with total limit D, the share available to the service is:

\[
D_{service} = D - D_{other} - D_{reserve}
\]

Where `D_other` is demand committed to other clients and `D_reserve` is headroom for administration, failover, or background tasks. The sum across all replicas must stay within `D_service`.

If the service has N replicas and each replica has max pool P, then:

\[
P_{total} = N \times P
\]

If autoscaling can scale up to `N_max`, use `N_max` when verifying the total limit:

\[
N_{max} \times P + P_{background} \leq D_{service}
\]

Include any other pools connecting to the same database, such as separate read/write pools, scheduled jobs, health checks, and consumers. Per-pod limits alone do not protect database-wide limits.

Example: a database has 180 connection slots allocated for applications. Other clients need 30, and administrative tasks plus failover require keeping 20 in reserve. The service budget is 130. If the application can scale to 4 replicas with 10 background connections, each replica cannot be configured with 40 connections because `4 × 40 + 10 = 170`, exceeding the budget. Per-replica pool caps must be recalculated against the real budget, while also checking load distribution across replicas.

### 2.3. Using Byte-Based Memory Budgets

Item count in a buffer does not accurately reflect memory footprint. When payload size varies, calculate in bytes:

\[
M_{buffer} \approx \sum_{i=1}^{n} size_i + overhead
\]

Overhead includes object headers, references, queue metadata, alignment, wrappers, data copies, and allocator overhead. For direct buffers, monitor both native memory and JVM/container direct memory limits.

For example, 5,000 items with an average 64 KiB payload already consume roughly 312.5 MiB of raw data. If the pipeline retains extra copies, metadata, and buffer pools, actual consumption can be substantially higher. That is why actual bytes must be measured alongside item counts.

## 3. Building an Appropriate Load Model

Test results are meaningful only when load generation mirrors how the system actually receives work.

### 3.1. Closed Workloads vs. Open Workloads

A **closed workload** has a fixed number of virtual users or clients. Each client waits for the previous request to finish before sending the next. When the system slows down, the sending rate drops automatically. This model suits some user interactions but can mask overload because latency itself reduces incoming load.

An **open workload** emits requests at a predetermined arrival rate, independent of previous request completion times. This model suits event-driven systems, APIs receiving traffic from many clients, and steady capacity tests. When the system slows down, waiting requests grow just as in production.

When proving queue and concurrency limits, open workloads generally expose the point where arrival rate exceeds service rate. With closed workloads, monitor the actual sending rate because virtual user count does not equate to a fixed arrival rate.

### 3.2. Load Shapes to Execute

| Scenario | Purpose | Load generation | What to observe |
|---|---|---|---|
| Smoke | Confirm environment and metrics work | Very low load, short duration | Configuration errors, baseline |
| Baseline | Measure normal state | Low steady load | Baseline latency, throughput, resources |
| Ramp | Find degradation onset | Stepwise or linear increase | Saturation, queue growth, latency |
| Step | Verify a fixed load level | Jump to levels and hold long enough | Stability or accumulating backlog |
| Spike | Test bursts | Rapid jump then drop | Overflow behavior and recovery |
| Stress | Find limits and failure modes | Controlled push past target load | Rejections, timeouts, memory, crashes |
| Soak | Find long-term accumulation | Sustained load over extended time | Leaks, unreleased buffers, queue drift |
| Recovery | Verify recovery | Drop load below capacity | Queue drain time and resource release |
| Dependency degradation | Verify slow/failing downstream | Controlled downstream latency or errors | Pool wait, in-flight, retries, circuit breakers |

A thorough test suite needs both steady load and bursts. Queue capacity typically matters only during bursts or brief periods when service rate trails arrival rate. It cannot compensate for arrival rate exceeding service rate indefinitely.

### 3.3. Checking Representativeness

Before running, cross-check:

- Payload sizes and small/large payload distribution.
- Read/write ratios, cache hit/miss ratios, and transactions.
- Dependencies called per request.
- Endpoint, tenant, and hot-key distributions.
- Success, error, retry, and timeout rates.
- Downstream processing times and variance.
- Replica count, autoscaling policy, and request distribution.

If every test request has a small payload or hits cache, buffer and pool results will look more optimistic than production. Using a single key can create unrepresentative lock contention. Having each virtual user hold only one outstanding request may fail to generate the concurrency you need to validate.

## 4. Fundamental Laws and Calculations

### 4.1. Little's Law

In a stable system, the relationship between average work in the system, arrival rate, and residence time is:

\[
L = \lambda \times W
\]

- L is the average number of work items inside the measured scope.
- λ is the average arrival rate, in work items/second.
- W is the average time a work item spends inside that scope, in seconds.

For a queue, if W is queue wait time, L is average backlog. For a connection pool, if W is connection hold time, L is average borrowed connections. Measurement scope and units must stay consistent.

Example: 200 tasks/second, each holding a connection for an average of 0.15 seconds:

\[
L = 200 \times 0.15 = 30
\]

Average demand is about 30 connections. This is an average load estimate, not a proven maximum pool configuration. Account for bursts, hold-time distributions, background threads, and database headroom.

Little's Law describes steady state. If a queue grows continuously because arrival rate exceeds service rate, do not take an arbitrary backlog snapshot to infer a stable W.

### 4.2. Arrival Rate and Service Rate

Notation:

- λ: arrival rate, tasks arriving per second.
- μ: total service rate, tasks completing per second.
- Q: waiting tasks.
- C: concurrent workers/concurrency.

When λ is less than μ for long enough, the system can drain backlogs and stabilize. When λ exceeds μ persistently, backlog grows roughly by:

\[
\Delta Q \approx (\lambda - \mu) \times \Delta t
\]

If 600 tasks/second arrive while workers complete only 500 tasks/second, the queue grows by about 100 tasks/second. A queue capacity of 2,000 can fill in roughly 20 seconds if conditions hold and no other mechanism intervenes.

With C independent workers, each with average service rate `μ_worker`, theoretical capacity is roughly:

\[
\mu \approx C \times \mu_{worker}
\]

Actual capacity may be lower due to contention, GC, I/O, locks, CPU quotas, or downstream dependencies. Measure total service rate under realistic contention rather than multiplying single-worker throughput blindly.

### 4.3. Queue Latency and Backlog Bounds

If service rate is steady and the queue is FIFO, approximate wait time for an item at the end of backlog Q is:

\[
W_q \approx \frac{Q}{\mu}
\]

This is an approximation, not a substitute for queue-wait histograms. If the queue uses priorities, batching, diverse task types, or varying service times, the formula is only a rough estimate.

Given a queue wait budget `W_q_budget`, an initial backlog bound can be derived:

\[
Q_{max} \leq \mu \times W_{q,budget}
\]

For example, measured service rate is 500 tasks/second and queue wait budget is 2 seconds. Estimated backlog should not exceed 1,000 tasks if all tasks share the same priority and service rate stays steady. Lower this bound when bursts, large tasks, service-time variance, or tight deadlines exist.

Queue capacity must satisfy two conditions simultaneously: stay within memory budgets and keep queue wait within business budgets.

### 4.4. Concurrency from Arrival Rate and Resource Hold Time

For a downstream stage, average concurrent requests are estimated by:

\[
C_{avg} = \lambda \times W_{hold}
\]

With 800 requests/second and each request holding a connection for an average of 75 ms:

\[
C_{avg} = 800 \times 0.075 = 60
\]

This is average concurrency at that dependency. Do not use total request latency if the connection is held only during part of the request. To set limits, inspect the hold-time distribution, bursts, and dependency budgets.

For requests traversing multiple dependencies, concurrency at each pool can differ. Do not sum connection counts across pools into concurrent request count if a request does not hold them simultaneously.

## 5. Validating Queue Capacity and Overflow Policies

Queues exist to absorb short-term mismatches between arrival rate and processing rate. Queues do not create extra processing capacity. An overly large queue usually turns overload into rising latency and memory instead of early rejection.

### 5.1. Choosing Limit Types

Queues can be bounded by:

- Item count: easy to understand, but ignores payload size.
- Total bytes: protects memory budgets better when payloads vary.
- Both item count and bytes: suitable for queues with heterogeneous payloads.
- Item age/deadline: discards expired work before consuming further resources.

For object queues, convert item caps into estimated memory footprints. For byte-buffer queues, track allocated bytes and retained bytes, not merely logical message size.

### 5.2. Validating Full-Queue Policies

Common policies:

| Policy | Behavior | Suitable when | Risks to verify |
|---|---|---|---|
| Reject | Rejects enqueue immediately | Callers can handle errors or retry safely | Retry storms, cascading upstream errors |
| Block | Producer waits until space frees | Producer can absorb backpressure | Holds threads/requests and risks deadlock if locks are held |
| Caller-runs | Producer executes the task itself | Slowing producer is safe and task is caller-safe | Raises latency on the submitting request |
| Drop newest | Discards incoming item | Newer data is less critical or regenerable | Loss of newest data |
| Drop oldest | Discards oldest item | Only latest state matters | Loss of long-waiting work |
| Spill to disk | Moves backlog to storage | Durability required and disk bounds exist | I/O, disk exhaustion, replay storms |

No single policy fits every queue. A payment-processing queue has different data-loss requirements than a regenerable status-update queue. Policies must align with business semantics, idempotency, ordering, and deadlines.

### 5.3. Queue Test Scenarios

1. Run baseline under low arrival rate and confirm queue depth stays near baseline.
2. Increase arrival rate past measured service rate, holding load until the queue approaches capacity.
3. Confirm the queue does not exceed count and byte limits.
4. Continue enqueueing to trigger overflow policy; record rejections/drops/blocks and producer wait times.
5. Lower arrival rate below service rate; measure time for the queue to drain back to baseline.
6. Repeat with large payloads, slow tasks, downstream latency, and multiple producers.
7. Run a soak test to detect slow queue growth or unreleased items.

Mandatory measurements include queue depth, capacity, bytes, oldest item age, enqueue/dequeue rates, processing time, rejected/dropped counts, producer wait, memory, and active worker count.

### 5.4. Queue Acceptance Criteria

- Queue count and bytes stay within configured bounds.
- Overflow triggers the exact configured policy and increments metrics.
- Queue wait p95/p99 stays within business budgets at target load.
- Backlog drains within the defined recovery time after load drops.
- Producers never block indefinitely and do not hold locks/other resources while waiting on the queue.
- Drops/rejections do not lose critical data or trigger retry storms.
- Memory returns to baseline after the queue is drained.

A full queue that rejects cleanly, triggers alerts, and preserves critical requests can be compliant behavior. A non-full queue whose queue age exceeds deadlines is a budget failure.

## 6. Validating Connection Pools

Pools bound expensive concurrently borrowed resources, such as database connections or HTTP connections. Pools must be tested for connection lifecycle, acquisition wait times, and aggregate demand across replicas.

### 6.1. Metrics to Observe

| Metric | Meaning | Signs requiring investigation |
|---|---|---|
| Active | Borrowed connections | Continuously pinned at max |
| Idle | Free connections ready for use | Always 0 even under light load |
| Pending/waiting | Requests waiting for a connection | Prolonged growth |
| Acquire latency | Time to obtain a connection | Rising p95/p99 |
| Usage/hold time | Duration connection is held | Rising due to slow queries or transactions |
| Timeouts | Failed to acquire within deadline | Rising alongside pending |
| Creation/close rate | Rate of opening and closing connections | High oscillation or constant recreation |
| Leak detection | Connection held past threshold | Repeated warnings |

Active hitting max must be read alongside pending and acquire latency. If active equals max while pending is 0, the pool may be operating cleanly at that load. If pending grows, acquisition wait breaches budget, and requests time out, the pool is a bottleneck.

### 6.2. Calculating Pool Limits

Pool limits must satisfy:

\[
\sum_{i=1}^{N_{max}} P_i + P_{background} \leq D_{service}
\]

Where `P_i` is max pool size of replica i, `P_background` represents background connections opened by the service, and `D_service` is the connection budget reserved for the service after subtracting other clients and reserves.

If all replicas share identical config:

\[
P \leq \frac{D_{service} - P_{background}}{N_{max}}
\]

This gives an upper bound, not a utilization target. Smaller pools may suffice when hold times are short and required throughput is low. Oversized pools can overload the database even while lowering application wait times.

### 6.3. Pool Test Scenarios

- **Saturation:** increase concurrent requests needing connections until active hits max; confirm pending and acquire wait.
- **Slow query:** induce controlled slow queries in a test environment; confirm connection hold time grows and pool waits respond properly.
- **Connection leak:** simulate a code path failing to return connections in an isolated test; confirm leak detection and timeouts take effect.
- **Connection churn:** close or reset connections in a controlled manner; confirm the pool recreates within bounds without a connection storm.
- **Replica scale-out:** scale replicas up to `N_max`; confirm total connections stay within the database budget.
- **Downstream failure:** database rejects or slows responses; confirm request deadlines, pool timeouts, and circuit breakers do not hold resources indefinitely.

Never simulate leaks by leaking connections in production. Use a test harness or isolated environment with bounded run counts and cleanup.

### 6.4. Pool Acceptance Criteria

- Total connections across all replicas and background tasks stay within budget.
- Acquire wait p95/p99 stays below the pool's wait budget.
- Pool timeouts trigger cleanly when capacity runs out and follow the error contract.
- Connections are returned across successes, exceptions, cancellations, and timeouts.
- Hold times match the distribution used in capacity calculations.
- When downstream recovers, the pool reuses connections and pending drains to baseline.
- No retry or reconnect storms occur when the database is slow or disconnected.

If a pool is sized properly yet queries hold connections too long, fixing queries/transactions often boosts capacity more effectively than enlarging the pool. Every pool change must be tested under realistic database load while watching locks, CPU, I/O, and active sessions.

## 7. Validating Buffers and Memory Budgets

Buffers absorb data between producers and consumers, assemble batches, or reduce allocations. Unbounded buffers can consume heap, direct memory, or native memory until the container hits OOM.

### 7.1. Buffer Types

- Heap buffers: reside on heap and are subject to GC.
- Direct/off-heap buffers: reside outside heap; still consume process/container memory.
- Pooled buffers: memory regions reused across requests; track both allocated and actively held regions.
- Batch buffers: accumulate multiple items before sending; increase throughput at the cost of higher latency and memory.
- Network buffers: hold bytes being sent/received; affected by peer speed and backpressure.

### 7.2. Buffer Budgets

Sum budgets across all concurrent pipelines:

\[
M_{total} = \sum_{j=1}^{k} M_{buffer,j}
\]

For byte-bounded buffers, total capacity must fit inside the memory slice remaining after reserving space for heap live set, thread stacks, metaspace, code cache, native libraries, and container headroom.

If a request can create multiple buffers, estimate using in-flight requests and buffers per request:

\[
M_{inflight} \approx C_{request} \times B_{per-request}
\]

This is a rough estimate; if requests span multiple stages or share buffers, measure actual buffer counts. Avoid double-counting the same memory region.

### 7.3. Buffer Test Scenarios

1. Run baseline load and record heap, direct memory, RSS, cgroup memory, and active buffer counts.
2. Step payload sizes across multiple levels to map the relationship between payload and memory.
3. Increase concurrency to test simultaneous buffer counts.
4. Slow down consumers or network peers to verify backpressure and buffer hold times.
5. Trigger cancellations, timeouts, and exceptions at each stage to confirm buffers are released.
6. Run a soak test at steady load to detect monotonic growth.
7. Reduce load and confirm buffer regions return to pools or are freed as expected.

Track allocated bytes, in-use bytes, pool hit/miss rates, allocation rates, release counts, direct buffer counts/capacity, heap live set, RSS, and `memory.current`. With pooled allocators, reserved memory may not immediately return to the OS; distinguish allocated, used, reserved, and released memory.

### 7.4. Buffer Acceptance Criteria

- Total retained bytes do not exceed budget at target load and defined bursts.
- Large payloads do not trigger unbounded allocations.
- Slow consumers throttle or reject producers according to policy.
- Cancellations, timeouts, errors, and disconnects never strand buffers.
- After load drops, used bytes and borrowed buffers return to baseline within the specified time.
- RSS/direct memory does not climb continuously during steady-load soak tests.
- When buffer budgets exhaust, the system fails cleanly without triggering container OOM.

## 8. Validating Concurrency and Executors

Concurrency limits protect CPU, threads, pools, and downstream services from excessive simultaneous tasks. A limiter placed at the wrong layer may fail to protect resources: a top-level request limit is insufficient if a single request fans out into multiple downstream calls.

### 8.1. Defining Concurrency Scope

Document whether a limiter applies to:

- Whole service or per replica.
- Per endpoint, tenant, task type, or dependency.
- Currently executing requests, waiting requests, or total outstanding.
- Synchronous work, asynchronous tasks, scheduled jobs, or message consumers.
- All replicas or an individual process.

If each request makes 4 concurrent downstream calls, 100 concurrent requests can produce 400 calls. A limiter placed after fan-out controls actual call counts better. If placed before fan-out, include the fan-out factor in the budget.

### 8.2. Thread Pools and Queues Are Coupled

For an executor with C workers and queue capacity Q, total retained tasks are roughly `C + Q`, excluding tasks still at callers or held elsewhere by schedulers. When the queue fills, the rejection policy governs producer behavior.

Raising worker count increases thread stacks, context switching, and downstream concurrency. Raising queue capacity extends wait times and memory usage. Therefore, worker count and queue capacity must be validated together.

Virtual threads reduce thread creation costs on many blocking workloads, but they do not make database connections, file descriptors, CPU, or downstream services infinite. Concurrency must still be bounded around finite-capacity resources. If virtual threads wait on a shared semaphore or pool, virtual thread count may be high while borrowed underlying resources remain bounded.

### 8.3. Concurrency Test Scenarios

- Increase arrival rate until the limiter engages and confirm in-flight does not exceed the cap.
- Slow down a dependency to verify the limiter keeps concurrent calls within budget.
- Trigger multi-branch fan-out to confirm per-dependency budgets hold.
- Send load from multiple tenants to check fairness and ensure one tenant cannot exhaust all permits.
- Cancel requests while waiting on permits to verify permits are cleanly released.
- Induce exceptions, timeouts, and cancellations while holding permits to catch permit leaks.
- Scale replicas and confirm total concurrency stays within downstream budgets.
- Run mixed CPU-bound and I/O-bound loads to confirm thread pools and queues do not cause starvation.

### 8.4. Concurrency Acceptance Criteria

- In-flight within the target scope never exceeds the configured limit.
- Permits are released across all success, failure, timeout, and cancellation branches.
- Queue wait or limiter wait stays within deadlines.
- Reject/limit responses expose clear status codes and metrics for callers.
- A single tenant or endpoint cannot monopolize the entire budget against policy.
- Thread counts, CPU, active pools, and downstream in-flight stay within bounds.
- Scaling replicas does not push aggregate concurrency past shared budgets.

## 9. Testing Interactions Across Queues, Pools, Buffers, and Concurrency

Individual limits can pass in isolation while the end-to-end system fails because stages chain sequentially. For example, a request enters a queue, claims a worker, borrows a database connection, allocates buffers, and calls downstream. If each layer holds resources while waiting on the next, the system can hold multiple resources simultaneously.

### 9.1. Mapping Resource Path and Hold Times

Trace a request or task through each stage:

1. Arrive at ingress and request a concurrency permit.
2. Wait in the request queue if the limiter is saturated.
3. Claim a worker or executor slot.
4. Borrow a connection from the pool.
5. Allocate buffers to read/write payloads.
6. Call downstream and wait for results.
7. Return connection, buffer, worker, and permit.
8. Write results or enqueue for retry if allowed.

At each step, document the acquired resource, acquisition time, release time, timeout, and metrics. Check whether a waiting step holds resources from an earlier step. For example, a request holding a worker while waiting for a connection can saturate the worker pool even when CPU is low.

### 9.2. Finding the First Bottleneck

In a ramp test, watch the sequence in which metrics begin shifting:

- Pool acquire wait rises before queue depth grows: the pool may be the first bottleneck.
- Executor queue grows while active workers equal max: worker service rate cannot keep up.
- Buffer bytes rise alongside consumer lag: consumers or downstream are slow.
- In-flight rises without throughput gains: concurrency is merely adding waiting work.
- CPU throttling climbs before latency: CPU quota may be capping service rate.
- Retry rate climbs after timeouts: retries may be amplifying the initial bottleneck.

Order of appearance is key evidence. Do not blame the queue just because the queue filled up if the queue filled only after the database had already slowed down.

### 9.3. Avoiding Deadlocks from Resource Acquisition Order

A dangerous scenario occurs when a request holds a permit or worker while waiting on a queue/connection, while the task needed to free that resource cannot run because the limiter itself is exhausted. Check:

- Are locks held while blocking on enqueue or pool waits?
- Are connections held while calling another dependency requiring a connection from the same pool?
- Can callbacks/cancellations run on an already saturated executor?
- Do retries run on the same full pool?
- Do cleanup tasks require workers or permits that are already exhausted?

Tests must include timeouts and abort conditions. Never run deadlock-prone scenarios unbounded in production.

## 10. Designing a Repeatable Test Suite

### 10.1. Preparation

- Fix application version, JVM, container image, and configuration.
- Confirm representative test data and payloads.
- Define min/max replicas and autoscaling policy.
- Verify dashboards/metrics for each queue, pool, buffer, and limiter.
- Synchronize timestamps across load generator, application, and dependencies.
- Set abort thresholds for error rate, latency, memory, CPU throttling, and downstream.
- Record baseline before applying load.
- Confirm the test environment is authorized for bursts and dependencies will not affect real users.

### 10.2. Test Matrix

| ID | Scenario | Varied parameter | Verification target |
|---|---|---|---|
| Q-01 | Queue ramp | Arrival rate | Queue depth, queue age, and overflow work correctly |
| Q-02 | Queue recovery | Reduced arrival rate | Backlog drains within budget |
| Q-03 | Queue payload | Payload size | Byte cap and memory cap hold |
| P-01 | Pool saturation | Concurrent connection requests | Active, pending, and acquire timeout work correctly |
| P-02 | Slow dependency | Query/response time | Hold time and pool wait respond accurately |
| P-03 | Scale-out | Replica count | Total connections stay within downstream budget |
| B-01 | Buffer growth | Payload and concurrency | Buffer bytes stay within budget |
| B-02 | Slow consumer | Consumer rate | Backpressure and release work correctly |
| B-03 | Cancellation | Timeout/disconnect | Buffers are freed |
| C-01 | Concurrency ramp | Arrival rate | In-flight never exceeds limit |
| C-02 | Fan-out | Calls per request | Per-dependency budgets hold |
| C-03 | Permit lifecycle | Exception/cancel | Zero permit leaks |
| X-01 | Combined saturation | Multiple parameters ramped per profile | Identify first bottleneck and protect downstream stages |
| X-02 | Soak | Extended steady load | No backlog or memory drift |

Not every case must run in a single execution. Each case should have its own objective, hypothesis, varied parameter, stop conditions, and expected outcome. After testing limits individually, run combined tests to validate interactions.

### 10.3. Pseudocode for an Arrival-Rate Scenario

Illustrative fixed-arrival-rate load generator logic; exact syntax depends on the tool:

~~~text
rate = 400 requests_per_second
duration = 10 minutes
max_in_flight = 1000

for each scheduled arrival:
    if in_flight >= max_in_flight:
        record_generator_limit
        continue

    start request asynchronously
    increment in_flight

    on completion:
        record latency, status, queue/acquire wait
        decrement in_flight

record actual_arrival_rate
record completed_rate
record dropped_by_generator
record in_flight_over_time
~~~

The load generator must have sufficient capacity to drive the load. If the generator itself hits CPU, socket, file descriptor, or connection limits, the test can falsely report that the service hit capacity. Record `actual_arrival_rate` and `dropped_by_generator` to separate generator bottlenecks from application errors.

### 10.4. Example Budget Test Configuration

This is a template for expressing budgets in test documentation; values must be replaced with your service's real figures:

~~~yaml
load_test:
  profile:
    arrival_rate_per_second: 400
    duration: 10m
    ramp_step_per_second: 50
  concurrency:
    service_max_in_flight: 120
    dependency_max_in_flight: 48
    executor_workers_per_instance: 32
    max_replicas: 3
  queue:
    scope: service_total
    max_items: 800
    max_bytes: 67108864
    max_wait: 2s
    overflow_policy: reject
  connection_pool:
    per_instance_max: 16
    max_replicas: 3
    background_connections: 0
    total_budget: 48
    acquire_timeout: 500ms
  buffer:
    scope: service_total
    max_bytes: 134217728
    release_after_cancel: true
  acceptance:
    request_deadline: 4s
    queue_wait_p99: 2s
    acquire_wait_p99: 500ms
    error_rate_max: 0.01
~~~

This template only illustrates structure. Values must be internally consistent: `dependency_max_in_flight` must not exceed total connection budget; `per_instance_max` times `max_replicas` must fit within the database budget; queue byte caps and buffer caps must fit within memory budgets; layer timeouts must fit within `request_deadline`.

## 11. Collecting and Reading Metrics

### 11.1. Minimum Metrics

| Group | Metrics |
|---|---|
| Load generator | Actual arrival rate, completed rate, in-flight, dropped requests, latency histogram |
| Service | Throughput, error rate, p50/p95/p99, timeouts, cancellations |
| Queue | Depth, capacity, bytes, oldest age, enqueue/dequeue rate, rejected/dropped |
| Pool | Active, idle, pending, acquire latency, hold time, timeouts, creation/close |
| Buffer | Allocated/in-use/reserved bytes, buffer count, allocation/release, pool hit/miss |
| Concurrency | In-flight, permits used/available, wait, rejected, active workers |
| JVM | Heap used/committed/max, GC pauses/time, allocation rate, thread count |
| Container | CPU usage/throttling, `memory.current`/`max`, OOM events, `pids.current`/`max` |
| Dependency | Latency, active sessions/connections, errors, queues/locks, saturation |

Label by service, version, replica, endpoint, or pool name with controlled cardinality. Avoid attaching request IDs, user IDs, or high-cardinality keys to metrics.

### 11.2. Computing Rates and Proportions Properly

For counters, compute rates or deltas over time rather than reading absolute cumulative values. When processes restart, counters reset; split data segments across restarts. For gauges, use time-series values and histograms to understand distributions.

A metric set must convey both quantity and time. A queue depth of 500 is incomplete without knowing whether the oldest item has waited 10 ms or 30 seconds. 40 active pool connections are incomplete without knowing how long requests wait to acquire one. A buffer count of 1,000 is incomplete when payload sizes vary.

### 11.3. Synchronized Time-Series Dashboards

On a single shared timeline, plot:

- Actual arrival rate and completed rate.
- In-flight and concurrency limits.
- Queue depth, capacity, and oldest item age.
- Pool active/max, pending, and acquire p99.
- Buffer bytes in-use and budget.
- CPU, throttling, heap, direct memory, and cgroup memory.
- Error rate, timeouts, retries, and latency p99.
- Markers for load shifts, replica scaling, config changes, and fault injection.

Synchronized dashboards reveal which metric changed first. Mark exact timestamps for load ramp-up, ramp-down, fault start, and recovery.

## 12. Pass/Fail Criteria and Stop Conditions

Set criteria before running to avoid subjective chart interpretation after the fact.

### 12.1. Pass Criteria

A test passes only when:

1. Actual count/bytes/in-flight limits never exceed configured bounds.
2. Overflow, timeouts, rejections, or backpressure execute per policy.
3. Queue wait, pool acquire wait, and request latency stay within budget at target load.
4. Downstream dependencies do not exceed connection, CPU, session, or rate budgets.
5. Heap, direct memory, RSS, and container memory maintain required headroom.
6. After load drops, queues, buffers, permits, and pools return to baseline.
7. No retry storms, permit leaks, connection leaks, or buffer leaks occur.
8. Results are reproducible across equivalent runs.

A single passing run does not prove all conditions hold. Document the profile, duration, replica count, payloads, and dependency behavior.

### 12.2. Abort Conditions

Stop or reduce load immediately if any predefined condition triggers:

- Error rate or latency crosses safety thresholds.
- Container nears its memory limit or an OOM event occurs.
- Prolonged CPU throttling impacts other workloads.
- Databases/sessions/connections hit safety limits.
- Queues or buffers grow faster than drain capacity.
- Retries or reconnects spike abnormally.
- Load generator can no longer sustain the scheduled arrival rate.
- The test impacts systems outside authorized scope.

Specific thresholds depend on SLOs and the environment. The test operator must have authority to stop the test and know how to shed load. Never wait for a process crash to declare you found capacity.

### 12.3. Result Definitions

| Outcome | Meaning |
|---|---|
| PASS | Met all acceptance criteria under the defined profile |
| PASS WITH LIMIT | Passed within a documented load/configuration range |
| FAIL | Violated one or more budgets or exhibited wrong overflow behavior |
| INVALID | Load generator, telemetry, or dependencies failed measurement conditions |
| ABORTED | Stopped by safety thresholds before completion |

INVALID and ABORTED runs must never be reported as successful tests. If the generator failed to deliver sufficient load, fix measurement conditions and rerun.

## 13. Integrated Example: Queue, Workers, and Database Pool

Suppose a service receives 600 tasks/second. Each task needs a worker and includes a database call stage. Load tests measure:

- Each worker completes an average of 50 tasks/second when unconstrained by downstream.
- Executor has 10 workers, giving a theoretical service rate of 500 tasks/second.
- Queue capacity is 2,000 tasks.
- Each task holds a database connection for an average of 0.01 seconds when the database is healthy.
- Database budget for the service is 4 connections.

### 13.1. Pre-Test Prediction

Theoretical worker capacity:

\[
\mu = 10 \times 50 = 500 \text{ task/s}
\]

With 4 connections and an average connection hold time of 0.01 seconds, theoretical pool/database capacity is:

\[
\mu_{db} = \frac{4}{0.01} = 400 \text{ task/s}
\]

Effective capacity is the lower of worker and pool/database capacity—roughly 400 tasks/second under the example's assumptions. Excess arrival rate over capacity:

\[
600 - 400 = 200 \text{ task/s}
\]

The 2,000-item queue can fill in roughly:

\[
2000 / 200 = 10 \text{ s}
\]

Average connection demand at 600 tasks/second:

\[
C_{avg} = 600 \times 0.01 = 6
\]

Estimated average demand of 6 connections exceeds the budget of 4. With one query per task and a 0.01-second connection hold time, four connections provide theoretical capacity around 400 queries/second. Thus, the pool/database is the limiting point before workers in this profile. Measure active, pending, acquire wait, and completed rate to confirm the hypothesis; actual capacity also depends on the database's query execution capacity.

### 13.2. Running and Interpreting the Test

1. Run baseline at 200 tasks/second; confirm queue stays near 0, active workers match expectations, and pool shows no pending.
2. Increase to 450 tasks/second; confirm the pool nears saturation, pending/acquire wait begin climbing, and the queue destabilizes if arrivals exceed 400 tasks/second.
3. Increase to 600 tasks/second; measure queue growth and worker completion rate.
4. Watch pool active, pending, acquire wait, and database latency to verify whether the pool is the first bottleneck.
5. As the queue nears 2,000, verify the rejection policy; do not wait for memory to reach dangerous thresholds.
6. Drop load to 300 tasks/second; if service rate holds around 400 tasks/second, backlog drains by about 100 tasks/second; measure time for the queue to return to baseline.
7. Repeat with controlled increases in database latency to verify concurrency/pool limiters protect the dependency.

If the queue grows at 600 tasks/second while pool active is low and workers stay busy, executor/worker capacity is the bottleneck. If workers are idle while pending connections grow, the pool or database is the bottleneck. If buffer bytes grow even while queue depth stays stable, payload sizes or buffer lifecycles need separate investigation.

### 13.3. Changing and Re-Validating

Do not increase workers, queue, and pool simultaneously. Each change requires a prediction:

- Increase workers: does completed rate rise, and can CPU and database sustain it?
- Shrink queue: do rejections appear sooner while queue wait and memory decrease?
- Reduce payload or batch size: do buffer bytes and latency improve?
- Cap concurrency: is downstream more stable, and do rejections stay within policy?
- Add replicas: does total pool/concurrency exceed system-wide budgets?

After each change, rerun the exact same profile and compare the same metrics. Record throughput, latency, rejections, resource usage, and recovery time.

## 14. Validation Result Reporting

Reports must enable others to reproduce measurements and understand the proven bounds.

~~~text
TEST ID:
Service / version / commit:
JVM / container image:
Environment / node / replica count:
Date, time, and timezone:
Operator:

Objective:
Hypothesis:
Load profile (arrival rate, duration, payload, mix):
Load generator and actual arrival rate:
Dependency behavior / fault injection:

Queue:
  capacity count / bytes:
  overflow policy:
  max depth / max bytes:
  queue wait p95 / p99:
  rejected / dropped:
  recovery time:

Connection pool:
  max per replica / max replicas:
  total connection budget:
  active / idle / pending:
  acquire wait p95 / p99:
  hold time:
  timeout / leak:

Buffer:
  budget bytes:
  max in-use / reserved:
  allocation / release:
  memory after recovery:

Concurrency / executor:
  max in-flight:
  active workers:
  queue wait:
  rejected:
  permit lifecycle:

JVM / container:
  heap / GC:
  direct memory / RSS:
  CPU / throttling:
  memory limit / OOM events:
  threads / PIDs:

Acceptance criteria:
Observed results:
PASS / PASS WITH LIMIT / FAIL / INVALID / ABORTED:
First bottleneck:
Evidence links / dashboards:
Changes during test:
Unvalidated limits:
Next actions / owner / deadline:
~~~

Reports must distinguish observed measurements from inferences. Without buffer byte metrics, you cannot claim buffers stay within memory budgets based solely on queue depth. If tested on a single replica, you cannot claim total pool safety when autoscaling to multiple replicas.

## 15. Common Pitfalls When Validating Budgets

| Mistake | Consequence | Remedy |
|---|---|---|
| Looking only at queue size | Misses queue age and large payloads | Measure count, bytes, and oldest age |
| Testing only one replica | Misses aggregate connections/concurrency | Test up to `N_max` and compute service-wide budgets |
| Using closed workload without recording actual rate | Load drops automatically when system slows | Use open workload or record actual send rate |
| Measuring only throughput | Misses rising latency and backlogs | Pair latency histograms, queue depth, and completed rate |
| Making queues huge to avoid rejections | Holds requests too long and consumes memory | Derive queue size from wait budget and memory budget |
| Enlarging pools when database is slow | Overloads downstream further | Measure hold time, DB capacity, and active sessions |
| Not testing cancellation | Permits, connections, or buffers remain held | Test success, exceptions, timeouts, and cancellations |
| Skipping soak tests | Misses leaks and memory drift | Hold load long enough and track trends |
| Ignoring generator limits | Wrong conclusions about service capacity | Monitor generator CPU/sockets/in-flight |
| Not testing recovery | Unknown whether backlogs and resources release | Measure queue drain time and resource release |
| Changing multiple settings at once | Cannot pinpoint what improved results | Vary one parameter under control and rerun profile |
| Testing only averages | Misses bursts and tail latency | Test spikes, large payloads, and p95/p99 |

## 16. Pre-Acceptance Checklist for Limits

- [ ] Count and byte limits defined for every queue/buffer.
- [ ] Total pool/concurrency calculated across maximum replicas.
- [ ] Reserves subtracted for other clients and background tasks.
- [ ] Queue wait, acquire wait, and request deadlines defined.
- [ ] Appropriate open/closed workload selected and actual arrival rate measured.
- [ ] Baseline, ramp, spike, stress, soak, and recovery executed per scope.
- [ ] Overflow, rejection, backpressure, and timeouts triggered to verify behavior.
- [ ] Large payloads, slow downstream, cancellations, and errors tested.
- [ ] Queue age, pool wait, buffer bytes, in-flight, and resource usage measured.
- [ ] Zero leaks confirmed for connections, buffers, and concurrency permits.
- [ ] Backlog drain and resource return to baseline confirmed after load drops.
- [ ] Pass/fail, proven bounds, profile, and evidence documented.
- [ ] Owners assigned for any unvalidated budgets.

A limit is verified only when tests reproduce boundary conditions, observe proper behavior at saturation, and prove the system recovers after load subsides. Queues, pools, buffers, and concurrency must be evaluated together against service-wide and dependency budgets, because a local limit can push pressure onto the next layer.
