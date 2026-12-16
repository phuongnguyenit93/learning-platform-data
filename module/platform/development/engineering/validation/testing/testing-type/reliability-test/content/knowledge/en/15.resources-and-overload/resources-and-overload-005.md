# Thread Pool, Connection Pool, and Queue Exhaustion

A service can stay alive yet be unable to process further work because its execution resources are fully occupied. A thread pool may fill with threads waiting on dependencies; a connection pool may run out of available connections because queries or transactions hold them too long; a queue may accumulate because incoming work exceeds processing rate. Once timeouts start occurring, clients and intermediate services may retry concurrently, generating extra requests against the very system already starved for resources. This feedback loop can turn a slow dependency into a widespread outage.

Reliability testing must distinguish these three types of limits, identify why resources are held, measure wait times, and verify how the system protects itself. The goal is not merely enlarging pool sizes. A larger pool can shift overload to the database or dependency, while a longer queue may simply hold requests longer before timing out.

This lesson belongs to the **Resources and Overload** chapter of the **Reliability Testing** module. It focuses on thread pool, connection pool, and queue exhaustion, while examining retry storms and load amplification as factors that worsen overload. The objective is to design fault injection scenarios, measure SLIs/SLOs, and prove the service recovers safely once the dependency resumes normal operation.

## 1. The Three Resource Types and How They Exhaust

### 1.1. Thread Pool

A thread pool is a managed set of threads for executing work. Instead of spawning a new thread per request, an application uses a bounded number of threads and dispatches tasks to them.

A thread pool can exhaust when:
- All workers are busy with long-running tasks.
- Many threads block waiting on databases, HTTP dependencies, or locks.
- A task lacks a timeout and holds a thread indefinitely.
- Retries spawn additional tasks while earlier tasks are still waiting.
- The task queue fills and the executor rejects new work.
- Threads are held by deadlocks, lock contention, or non-terminating callbacks.

A thread waiting on I/O still occupies a pool slot in a blocking runtime model. Therefore, CPU can be low while the thread pool is saturated. High active thread count does not automatically mean CPU is doing work; inspect thread states, stack traces, wait durations, and work types.

### 1.2. Connection Pool

A connection pool maintains pre-opened connections for the application to borrow and return. For databases, establishing and authenticating connections carries overhead; reusing connections lowers overhead and caps concurrent connections.

A connection pool can exhaust when:
- Queries or transactions run too long.
- Connections are held while the application waits on another dependency.
- Connections are not returned due to missing close logic or error-path bugs.
- Transactions are opened without commit/rollback.
- Lock contention causes queries to hold connections longer.
- Traffic or retries exceed pool capacity.
- Large per-instance pools across multiple instances exceed the database's total connection limit.

Connection pool exhaustion typically appears as active connections hitting max, threads waiting to borrow connections increasing, rising acquisition latency, and connection acquire timeouts. Distinguish legitimately active connections from leaked or abnormally long-held connections.

### 1.3. Queues

Queues store work awaiting execution. They can exist in executors, message brokers, ingress request queues, or connection-wait queues.

Queues exhaust capacity in two ways:
- **Full queue:** reaching its item or memory bound causes new work to be rejected, dropped, or blocked at the producer.
- **Unbounded queue growth:** the system keeps accepting work while backlog and item age grow, consuming memory and pushing latency past deadlines.

A long queue does not create extra processing capacity. It only delays when requests must be rejected or time out, while allowing already-expired work to keep consuming resources.

## 2. Distinguishing Pool Saturation, Leaks, and Slow Dependencies

Symptoms may look similar, yet root causes and remedies differ.

| Phenomenon | Common signs | Causes to check |
|---|---|---|
| Thread pool saturation | Active threads at max, task queue grows, rejections appear | Blocking I/O, long tasks, lock contention, retries |
| Connection pool saturation | Active connections at max, pending borrowers and acquire wait rise | Slow queries, long transactions, connection leaks, higher traffic |
| Queue saturation | Queue depth hits capacity, enqueues block/reject or drop | Slow consumers, too few workers, downstream bottleneck |
| Resource leak | Held resources grow steadily despite steady load | Failure to release connections/permits/threads/file handles |
| Slow dependency | Downstream call duration rises, resources held longer | Dependency latency, network, quota, or server overload |
| Retry amplification | Attempts grow faster than logical requests | Multi-layer retries, short timeouts, backoff lacking jitter |

A pool can saturate without a leak. For example, connections are returned properly yet each query takes 2 seconds instead of 100 ms; required concurrent connections spike. Conversely, a leak may surface only after hours as resources are gradually retained until the pool fills.

### 2.1. Long-Held Connections Do Not Equal Connection Leaks

Record connection borrow duration and where connections are borrowed. If connections are returned once queries finish yet queries drag due to locks or dependencies, it is a hold-time issue. If connections are not returned after requests end, it may be a leak or lifecycle bug.

Useful signals:
- Connection borrow duration p50/p95/p99.
- Stack traces at the moment connections are borrowed.
- Active, idle, and pending acquire connection counts.
- Transaction age and commit/rollback state.
- Query duration, lock wait, and database wait events.
- Leak detection logs if supported by the pool.

Do not conclude a leak solely from continuously high active connections; correlate with load and connection hold duration.

## 3. Using Little's Law to Understand Accumulation

Little's Law describes the average relationship between work in a system, arrival rate, and residence time:

\[
L = \lambda W
\]

Where:
- \(L\): average number of work items in the system.
- \(\lambda\): average arrival rate.
- \(W\): average time an item spends in the system.

For a resource held throughout an operation, a similar relation estimates required concurrent slots.

For example, a service receives 400 operations per second. Each operation holds a connection for 50 ms on average:

\[
400 \times 0.05 = 20
\]

About 20 connections are used concurrently on average. If a slow dependency raises connection hold time to 500 ms:

\[
400 \times 0.5 = 200
\]

Concurrent connection demand jumps to around 200 despite unchanged arrival rate. If the pool holds only 100 connections, requests must wait or time out.

This is a steady-state average estimate. Pool sizing must also account for peaks, hold-time distributions, bursts, transaction mixes, and headroom. When arrival rate exceeds service rate over an extended period, the system is no longer in steady state and queues keep growing.

### 3.1. Arrival Rate and Completion Rate

Let \(\lambda\) be incoming work rate and \(\mu\) be completion rate:

- If \(\lambda < \mu\), the system can drain backlog and maintain stability under suitable conditions.
- If \(\lambda \approx \mu\), headroom is low; minor fluctuations can grow queues.
- If \(\lambda > \mu\) persistently, backlog grows until queues fill, requests expire, or other resources exhaust.

When a dependency slows down, \(\mu\) can drop abruptly while \(\lambda\) stays constant. Retries then increase effective \(\lambda\), widening the gap between arrival and completion rates.

## 4. Retry Storms and Load Amplification

Retries are necessary for certain transient errors, yet unbounded retries or retries without backoff can worsen overload.

A retry storm typically unfolds in sequence:

1. A dependency slows down or rejects requests.
2. Callers hold threads and connections longer, or time out before knowing the outcome.
3. Clients/services retry nearly simultaneously.
4. Retries send extra requests to the degraded dependency.
5. The dependency slows further, filling queues and pools.
6. Multiple layers continue retrying, multiplying attempt counts.
7. New requests also time out, spawning more retries and prolonging the incident.

When many clients share identical timeouts and retry schedules, they can synchronize retries (thundering herd). Even after the dependency recovers, a large retry burst can overload it again.

### 4.1. Logical Requests vs. Attempts

Distinguish:
- **Logical request:** a client's business intent, such as creating an order.
- **Attempt:** an actual request sent to execute that logical request.
- **Retry:** an extra attempt after an outcome deemed retryable.

If 1,000 logical requests generate 4,000 attempts, the amplification factor is:

\[
A = \frac{\text{Total attempts}}{\text{Logical requests}} = 4
\]

This factor shows how many attempts each logical request generates on average in the measurement window. Measure attempt success, logical-operation success, and duplicate side effects separately. A logical request that eventually succeeds may still have generated multiplied internal load.

### 4.2. Multi-Layer Retries Can Multiply Load

Suppose the client, API service, and downstream adapter all retry. If each layer can make up to 3 attempts per child call and calls nest, calls reaching the dependency can multiply in the worst case. With three layers, each trying up to 3 times, the theoretical ceiling can reach \(3^3 = 27\) calls per logical request, depending on implementation and whether layers share an attempt budget.

Not every system hits that exact factor; the point is that independent retry policies across layers can strongly amplify load. Use an end-to-end retry budget, cap total attempts, and assign retry responsibility to a single layer where possible.

### 4.3. Backoff, Jitter, and Retry Budgets

A safe retry policy typically includes:
- A cap on retry count.
- Exponential backoff or a bounded wait schedule.
- Jitter to spread out retry timing.
- An end-to-end deadline so total time does not exceed budget.
- Retries only for transient errors and safely repeatable operations.
- A retry budget to cap generated extra load.
- Circuit breakers or load shedding when a dependency degrades.

For instance, a backoff schedule might step 100 ms, 200 ms, 400 ms, while adding jitter and capping total duration. Do not use a single default config for all dependencies; timeouts and backoff must fit operation latency, SLOs, and semantics.

### 4.4. Idempotency and Unknown Outcomes

A timeout does not prove the dependency never executed the operation. For example, a payment service may have recorded the payment while the response was lost. Retrying a non-idempotent command can create a duplicate transaction.

For operations with side effects:
- Use a stable idempotency key for the same logical request.
- Log attempt ID and logical operation ID separately.
- Query state before retrying when outcomes are unknown.
- Enforce deduplication where side effects are committed.
- Reconcile transactions after fault injection.

Do not automatically retry every timeout error before verifying whether the operation is safe to repeat.

## 5. Thread Pool Exhaustion When Dependencies Slow Down

In blocking I/O models, each request may hold a thread while waiting on a dependency. As downstream latency rises, thread hold time grows and required threads increase per Little's Law.

For example:
- A thread pool has 80 workers.
- Normally each request holds a thread for 100 ms.
- A slow dependency increases wait time to 2 seconds.
- Concurrent waiting requests occupy all workers.
- New requests enter the task queue or get rejected.
- Health endpoints sharing the same pool may also fail to be served in time.

CPU may be only 25% because most threads are waiting on I/O. Enlarging the thread pool can temporarily allow more requests to wait on the dependency, yet without extra downstream capacity this can raise connections and memory and shift the outage to the next layer.

### 5.1. Blocking Pools vs. Non-Blocking I/O

With blocking I/O, threads are typically held during waits. With non-blocking I/O or async runtimes, one thread can manage many pending operations without blocking proportionally. However, non-blocking does not eliminate limits on connections, queues, memory, downstream concurrency, or CPU.

An async application can still overload if it:
- Spawns too many pending tasks.
- Uses unbounded queues.
- Holds connections for long durations.
- Lacks backpressure.
- Executes CPU-heavy callbacks on the event loop.
- Spawns endless retry tasks.

Therefore, measure both thread pools and pending operations rather than assuming an async runtime cannot exhaust resources.

### 5.2. Bulkheads and Isolated Pools

Bulkheads partition resources by dependency or work type so one slow dependency cannot consume every worker in the service. For example, payment, search, and reporting can use separate semaphores or executors with distinct concurrency limits.

Determine:
- Which pools are shared and which are isolated.
- Whether each pool has its own active and queue bounds.
- Whether health/control paths share pools with business requests.
- Whether a failing dependency can consume all service threads.
- Whether total thread and connection limits fit host resources.

Bulkheads do not make dependencies faster. They contain blast radius and preserve resources for other functions.

## 6. Connection Pool Exhaustion When Connections Are Held Too Long

A connection borrowed from a pool is normally held until the operation finishes and returns it. If the operation depends on a slow external call, the connection may stay checked out far longer than intended.

A common anti-pattern is opening a transaction or borrowing a database connection, then calling an external API while keeping the transaction open. If the external API takes 3 seconds, the database connection—and potentially locks—are held for the full 3 seconds even though the database is idle most of that time.

Design short connection-holding scopes:
1. Read or write required data in a short transaction.
2. Commit/close the transaction before calling external dependencies if semantics allow.
3. Call dependencies with explicit timeouts/deadlines.
4. Open a new transaction to record the outcome or next state.
5. Use outbox, saga, or pending states when business logic requires multi-system guarantees.

Not every workflow can split transactions this way. Preserve required invariants and design explicit recovery instead of stretching transactions across network calls.

### 6.1. Connection Acquisition Timeout

Connection acquisition timeout is the maximum time a caller waits to borrow a connection from the pool. It differs from:
- Connection establishment timeout: time to open a new connection.
- Query/statement timeout: time to execute a statement.
- Socket/read timeout: time waiting for data on a connection.
- Transaction timeout: time limit for an entire transaction.
- Request deadline: overall time budget of the logical request.

Timeouts must align. If 300 ms remain on the request deadline yet acquisition timeout is 2 seconds, the caller can wait past its deadline. If query timeout exceeds the request deadline without cancellation propagation, the query can keep holding the connection after the client gave up.

### 6.2. Connection Leaks and Connection Hold Time

A connection leak occurs when a borrowed connection is never properly returned. Long connection hold times can stem from slow queries, long transactions, lock waits, or code holding connections across network waits.

Analysis should include:
- Active/idle/pending connections over time.
- Acquisition wait p50/p95/p99.
- Hold duration p50/p95/p99.
- Transaction age and open transaction count.
- Query latency and lock waits.
- Leak detection events and stack traces.
- Connection resets, validation failures, and churn.

If active connections constantly hit max while hold duration is normal, the pool may be too small for legitimate concurrency or traffic exceeds capacity. If hold duration spikes after fault injection, locate the code or dependency keeping connections checked out.

## 7. Full or Unboundedly Growing Queues

Queues absorb brief mismatches between arrival and processing rates. However, queues cannot solve sustained capacity shortages.

Risks include:
- Unbounded queues consuming memory.
- Overly long queues pushing latency past deadlines before workers start processing.
- Expired work still getting executed, creating wasted load.
- Retries adding tasks while original tasks remain queued.
- Slow consumers raising message age.
- Full queues blocking producers and holding threads/connections.
- Backlog draining too fast when the dependency recovers, causing a recovery storm.

Bound queues by both item count and work age where appropriate. Under overload, enforce clear behavior: fail fast, drop discardable work types, apply producer backpressure, prioritize critical work, or spill to durable capacity-managed queues.

### 7.1. Queue Depth and Queue Age

Queue depth is the number of items waiting; queue age is how long the oldest item has waited. These metrics complement each other.

Queue depth may be low while one message is stuck for a long time. Queue depth may be high while workers process quickly and message age remains low. Monitor:
- Depth and capacity utilization.
- Oldest message age.
- Enqueue/dequeue rates.
- Consumer lag.
- Rejected/dropped/expired work.
- Redelivery and dead-letter counts.
- Drain duration after load declines.

### 7.2. Backpressure and Load Shedding

Backpressure regulates incoming work rate based on downstream processing capacity. Load shedding proactively rejects part of incoming requests when the system approaches or breaches safe thresholds.

Verify behavior:
- Are producers blocked for too long?
- Do clients receive clear status/reasons when rejected?
- Do immediate retries follow rejections?
- Is critical work prioritized?
- Are queues bounded in memory and wait time?
- When the dependency recovers, does admission rate ramp up gradually or spike abruptly?

Controlled early rejection is usually better than accepting all requests and letting them occupy threads, connections, and memory until timing out.

## 8. Timeouts, Deadlines, and Cancellation Must Align

A request often traverses multiple layers: ingress, service, connection pool, database, dependencies, and queues. Each layer has its own timeout yet must obey the end-to-end deadline.

For example, a request with a 2-second budget:
- Wait for connection at most 200 ms.
- Call dependency at most 800 ms.
- Internal processing and writing results use the remainder.
- Retry only while sufficient budget remains and the operation is safe.

Do not assign a 2-second timeout independently at every layer so they add up to multiples of the budget. Propagate remaining deadlines across layers or use deadline propagation mechanisms. Once the deadline expires, propagate cancellation to queries, HTTP calls, or tasks where libraries support it.

If cancellation does not free connections or workers, the system may keep doing useless work after the caller timed out. Test cancellation and verify resources are returned.

## 9. Pool Sizing: Raising Limits Is Not Always the Solution

Pool sizes must balance application concurrency against downstream capacity.

For databases:
- Total connections can equal per-instance pool size multiplied by instance count.
- Reserve connections for admin, migrations, monitoring, and background tasks.
- Databases have connection limits and per-connection memory costs.
- Excessive concurrent connections can heighten contention and slow queries.

For instance, 10 instances with a pool of 50 each can create up to 500 database connections. If the database only has safe capacity for 300 application connections, each per-instance pool looks reasonable yet the aggregate exceeds limits.

For thread pools:
- Too few workers raise queues and lower throughput.
- Too many workers increase context switching, memory, and contention.
- Thread pools for CPU-bound and I/O-bound work require different sizing.
- Blocking dependencies need separate concurrency limits or bulkheads.

For queues:
- Too small a queue can reject valid bursts.
- Too large a queue hides capacity deficits and pushes latency past deadlines.
- Queue capacity must consider payload size, memory budget, expiry, and recovery rate.

Derive pool/queue sizes from measured workloads, resource budgets, and SLOs; then test under peak and failure conditions.

## 10. Safe Retry Policies to Prevent Overload Amplification

A retry policy should answer:

1. Which errors are retryable?
2. Is the operation idempotent?
3. What is the maximum attempts per logical request?
4. How are backoff and jitter calculated?
5. How much total deadline remains?
6. Is there a service- or dependency-level retry budget?
7. When does the circuit breaker open and how does it recover?
8. Are retries happening across multiple layers?
9. Is the retry queue bounded?
10. How are unknown outcomes reconciled?

Illustrative pseudocode:

~~~python
def call_with_retry(operation, deadline, max_attempts):
    for attempt in range(max_attempts):
        remaining = deadline.monotonic_remaining()
        if remaining <= 0:
            raise TimeoutError("request deadline exhausted")

        try:
            return operation(timeout=remaining)
        except TransientDependencyError:
            if attempt + 1 >= max_attempts:
                raise

            delay = backoff_with_jitter(attempt)
            if delay >= deadline.monotonic_remaining():
                raise TimeoutError("no budget for another attempt")

            sleep_monotonic(delay)
~~~

This is pseudocode. In real applications, distinguish retryable errors, cancellations, unknown outcomes, and non-idempotent operations. `sleep_monotonic` is an elapsed-time timer; do not use wall-clock subtraction to compute backoff.

### 10.1. Circuit Breakers

A circuit breaker can transition across states:
- **Closed:** allows requests through and tracks failures.
- **Open:** fails fast or returns fallbacks while the dependency is degraded.
- **Half-open:** permits a limited number of probes to test whether the dependency has recovered.

Circuit breakers must cap probes so multiple callers do not create a burst upon transitioning to half-open. Also avoid tripping the breaker on errors unrelated to the dependency, or setting thresholds so sensitive that state flaps repeatedly.

## 11. Designing Fault Injection Scenarios

Scenarios should recreate the exact conditions that retain resources or accumulate work, while maintaining guardrails against out-of-scope impact.

| Scenario | Fault injection | What to observe |
|---|---|---|
| Elevated dependency latency | Add controlled delay | Thread/connection hold time, pool wait, p95/p99 |
| Dependency unresponsive | Blackhole or delay beyond timeout | Cancellation, timeouts, whether resources are released |
| Connection resets | Close active connections | Connection churn, retries, pool refill |
| Slow database queries | Query delay or lock contention in test data | Active connections, transaction age, lock waits |
| Dependency returns 503/429 | Inject transient/rate-limit errors | Retry policy, retry budget, circuit breaker |
| Burst traffic | Step up arrival rate per profile | Queue depth, rejections, headroom |
| Slowed consumer | Throttle workers or processing speed | Backlog, oldest message age, drain time |
| Simulated pool leak | Hold a subset of connections controlledly | Leak detection, pool utilization, and alerts |
| Partial failure | One endpoint/zone slow, others normal | Bulkheads, isolation, and blast radius |

Do not kill or exhaust resources in shared environments without isolation and limits. The fault controller needs defined targets, duration, Run ID, and deterministic fault-removal mechanisms.

## 12. Test Execution Procedure

### Step 1: Define the Hypothesis

Example: "When the dependency slows from 100 ms to 1,500 ms, the service keeps thread pools, connection pools, and queues within guardrails; retries remain bounded; requests exceeding deadlines are rejected controlledly; after the dependency recovers, resources and SLIs return to baseline."

### Step 2: Record Baseline

- Arrival rate, concurrency, and operation mix.
- Thread pool active/idle/queue/rejections.
- Connection pool active/idle/pending/acquire wait/hold time.
- Queue depth/oldest age/consumer lag.
- Dependency latency and error rate.
- Retry attempts and amplification factor.
- Business journey SLIs/SLOs.
- CPU, memory, GC, and database capacity.

### Step 3: Apply Steady Load

Run a representative workload at normal or peak load. Confirm the load generator is not the bottleneck and baseline metrics are stable. Record pool, queue, timeout, retry, and instance-count configs.

### Step 4: Inject Faults Step by Step

Increase dependency latency in stages, or inject timeouts/503s/connection resets. Start with a single failure mode to establish causality. Only afterward test bursts or retry interactions.

### Step 5: Observe When Resources Saturate

Record:
- Active threads and thread wait time.
- Active connections, pending acquires, and hold duration.
- Queue depth and oldest age.
- Retry amplification and request attempts.
- Latency/errors by endpoint and dependency.
- When circuit breakers open, load shedding activates, and rejections begin.

### Step 6: Verify Recovery

Remove the fault and observe:
- Dependency latency returns to normal.
- Pool wait and resource utilization decline.
- Queue backlog drains within target.
- Retry rate stops fueling storms.
- Circuit breakers half-open/close per rules.
- Transactions/messages are reconciled.
- Business journeys recover and sustain SLIs over a stability window.

### Step 7: Repeat with Different Failure Scopes

Once behavior for one dependency is understood, test other dependencies, peak loads, or loss of a replica/zone. Keep workload profiles and comparison conditions consistent when evaluating configuration changes.

## 13. Metrics and Evidence to Collect

| Group | Metrics | Meaning |
|---|---|---|
| Thread pool | active, idle, max, queue depth, rejected tasks | Is the pool out of workers or queue space? |
| Thread state | blocked, waiting, runnable, stack traces | Are workers on CPU, waiting on locks, or waiting on I/O? |
| Connection pool | active, idle, max, pending borrowers | Are available connections exhausted? |
| Acquisition | acquire wait p50/p95/p99, timeout count | How long do callers wait on the pool? |
| Hold duration | borrow-to-return duration, transaction age | Are connections held long or leaked? |
| Queue | depth, capacity, oldest age, enqueue/dequeue rates | Is backlog growing and able to drain? |
| Retries | attempts/logical request, retry reason, retry rate | Is load being amplified? |
| Dependency | latency, timeouts, 429/5xx, connection resets | What pressure is the dependency causing? |
| Protection | breaker state, rejected requests, load shedding | Are protective mechanisms working? |
| User SLIs | success rate, p95/p99, availability | How are users impacted? |
| Recovery | pool recovery, queue drain, first success, stable window | How long did the service take to recover? |
| Data | duplicates, missing, pending transactions, DLQ | Was work processed accurately? |

Tag every metric with timestamp, service, instance, dependency, Run ID, and version. Retain both per-instance and aggregate data; cluster-wide averages can hide a single exhausted pool.

## 14. Example: Slow Dependency Exhausts Connection Pool

Suppose an API handles 300 logical requests/second. Each request calls the database and holds a connection for 80 ms on average. Estimated concurrent connection demand:

\[
300 \times 0.08 = 24
\]

The pool has 40 connections, leaving baseline headroom.

After injecting latency into a dependency inside the transaction boundary, connection hold time climbs to 600 ms:

\[
300 \times 0.6 = 180
\]

Estimated demand jumps to 180 connections, exceeding the 40-connection pool. Callers begin waiting on connections, request latency rises, deadlines expire, and clients retry. If retries multiply attempts by 1.8x, effective arrival rate can reach roughly 540 attempts/second. Pool contention intensifies and queues grow further.

Investigation must verify:
1. Did connection hold time rise exactly when the dependency slowed?
2. Were transactions held open across network waits?
3. Were connections returned after timeouts/cancellations?
4. Did retries share deadlines and stay idempotent?
5. Were queues and pending borrowers bounded?
6. After dependency recovery, did the pool return to baseline?

Remediation may include shortening transactions, moving network calls outside connection-holding scopes, limiting concurrency, curbing retries, adding backpressure, or fixing connection lifecycle. Simply raising the pool to 180 may not solve the problem because the database may not sustain that many connections.

## 15. Example: Thread Pool and Queue Occupied by Retries

Suppose a service has 100 worker threads and queue capacity 500. A dependency normally responds in 100 ms. When the dependency slows to 5 seconds, all 100 workers can be held waiting. New tasks enter the queue. If callers time out after 2 seconds and retry, new attempts re-enter the queue while old attempts may still be running.

Outcomes can include:
- The queue fills rapidly to 500.
- New tasks are rejected or callers block.
- Retries inflate attempt counts.
- CPU remains low because workers are waiting.
- The dependency receives a flood of requests just as it starts recovering.
- Expired requests still occupy workers if cancellation is not propagated.

Inspect thread dumps, task ages, queue waits, cancellation propagation, retry counts, and dependency concurrency. Protective controls can include sub-deadline timeouts, cancellation, bulkheads, bounded queues, fail-fast rejection, and retry budgets.

## 16. Pass Criteria and Stop Conditions

Pass criteria must reflect both resources and user experience.

Examples:
- The thread pool does not hold all workers indefinitely; queues and rejections stay within defined bounds.
- The connection pool maintains acquisition wait and hold duration within limits; no leaks remain after workload ends.
- Queues have finite capacity or explicit admission policies; oldest message age stays within targets.
- Retry amplification stays within budget; no prolonged retry storm follows dependency recovery.
- Circuit breakers, bulkheads, backpressure, and load shedding operate per policy.
- Critical SLIs/SLOs are met within approved degraded modes.
- No duplicate or missing business side effects occur.
- Once faults are removed, backlogs drain and resources stabilize within target recovery times.

Stop conditions may include:
- Error rate or p99 exceeds safety thresholds.
- Pools/queues hit thresholds risking loss of management or cleanup capability.
- Database connections exceed safe quotas.
- Retry amplification exceeds limits.
- Data invariants are violated.
- Fault spreads beyond designated dependencies/tenants.
- Loss of observability or safe fault-removal capability.

Do not wait until the entire pool is exhausted to stop. The objective is verifying guardrails and controlled degradation.

## 17. Experiment Specification Template

~~~yaml
experiment_id: REL-RESOURCE-POOL-005
scenario: slow-dependency-pool-exhaustion-and-retry
objective: Verify bounded resource usage and recovery under dependency latency

workload:
  logical_arrival_rate_rps: 300
  operation_mix: checkout-api-v2
  duration_minutes: 20
  retry_budget_per_operation: 2
  request_deadline_ms: 2000

resources:
  thread_pool:
    max_workers: 100
    queue_capacity: 500
  connection_pool:
    max_connections: 40
    acquisition_timeout_ms: 200
  work_queue:
    max_depth: 1000
    max_message_age_seconds: 30

fault:
  dependency: inventory-api
  type: latency-injection
  baseline_latency_ms: 100
  injected_latency_ms: 1500
  duration_seconds: 120

observations:
  - thread_pool_active
  - thread_queue_depth
  - rejected_task_count
  - connection_active
  - connection_pending_acquire
  - connection_acquire_wait_p95
  - connection_hold_duration_p95
  - work_queue_depth
  - oldest_message_age
  - retry_attempts_per_logical_request
  - dependency_timeout_rate
  - request_latency_p95
  - critical_journey_success_rate

acceptance:
  - Resource and queue guardrails remain within approved limits
  - Retry amplification stays within the configured budget
  - Dependency recovery does not trigger a second overload
  - No connection leak remains after the run
  - No duplicate or missing business operation is found
  - Critical journey returns to its SLO within the recovery target

stop_conditions:
  - Database connection safety limit reached
  - Queue memory or age safety threshold exceeded
  - Critical data invariant violated
  - Fault escapes the isolated test scope

recovery:
  - Remove injected dependency latency
  - Observe breaker and retry recovery
  - Drain bounded queues
  - Reconcile transactions and messages
  - Verify stable resource and SLI window

evidence:
  - Pool metrics and thread dumps
  - Dependency fault timeline
  - Retry and circuit-breaker events
  - Application logs and traces
  - Database and queue audit
  - UTC timeline and run manifest
~~~

Values are illustrative examples showing structure. Pool sizes, queue capacities, timeouts, retry budgets, and stop thresholds must be grounded in measured capacity, dependency limits, and environment SLOs.

## 18. Common Mistakes

- **Merely enlarging the thread pool:** allows more requests to stall on dependencies and can raise memory/context switching.
- **Merely enlarging the connection pool:** can breach database limits or heighten contention.
- **Enlarging queues to avoid rejections:** hides capacity shortages and raises latency/queue age.
- **Not distinguishing leaks from long hold times:** leads to choosing the wrong fix.
- **Setting independent per-layer timeouts:** total duration exceeds the end-to-end deadline.
- **Retrying all timeout errors:** can repeat side effects or pile load onto failing dependencies.
- **Omitting jitter:** causes synchronized client retries.
- **Retrying across multiple layers:** attempts multiply unexpectedly.
- **Not propagating cancellation:** expired work keeps holding threads/connections.
- **Holding database transactions during external API calls:** connections and locks stay held across network waits.
- **Using unbounded queues:** backlog consumes memory and retains expired work.
- **Monitoring only CPU:** threads/connections/queues can exhaust while CPU is low.
- **Looking only at aggregate metrics:** an individual instance or dependency pool may already be saturated.
- **Ending tests right as the dependency recovers:** misses backlog drain and retry recovery storms.
- **Not reconciling business outcomes:** timed-out or retried requests can create duplicate transactions.

## 19. Thread Pool, Connection Pool, and Queue Testing Checklist

- [ ] Identified which pools and queues lie on critical journey processing paths.
- [ ] Distinguished saturation, leaks, and long resource hold times.
- [ ] Recorded baseline arrival rate, throughput, operation mix, and latency.
- [ ] Thread pool tracks active, queue, rejections, and thread states.
- [ ] Connection pool tracks active/idle/pending, acquire wait, and hold duration.
- [ ] Queues track depth, capacity, oldest age, enqueue/dequeue, and rejections.
- [ ] Timeouts, deadlines, and cancellation align across layers.
- [ ] Retries have caps, backoff, jitter, budgets, and idempotency.
- [ ] No unintended retry amplification exists across layers.
- [ ] Bulkheads, circuit breakers, backpressure, and load shedding have explicit policies.
- [ ] Pool sizes and total connections are reconciled against downstream capacity.
- [ ] Fault injection tests latency, timeouts, resets, bursts, and consumer slowdowns.
- [ ] Verified resources are released after timeouts/cancellations.
- [ ] After removing faults, queues drain and pools return to baseline.
- [ ] SLIs/SLOs, transactions, duplicates, and missing work are reconciled.
- [ ] Stop conditions, Run ID, and traceable evidence are in place.

## 20. Key Takeaways

Thread pools exhaust when all workers are occupied; connection pools exhaust when connections are not returned fast enough; queues overload when work arrives faster than processing or backlogs exceed bounds. Slow dependencies lengthen resource hold times, while retry storms amplify arrival rates and turn localized issues into cascading overloads.

Measure wait times and resource hold times, distinguish leaks from slow operations, enforce aligned timeouts/deadlines, apply backoff/jitter/budgets to retries, guarantee idempotency, and bound queues. Test via fault injection under normal and peak loads, monitor SLIs/SLOs alongside pool/queue metrics, then verify resources are freed, backlogs drain, and data remains intact after dependencies recover.
