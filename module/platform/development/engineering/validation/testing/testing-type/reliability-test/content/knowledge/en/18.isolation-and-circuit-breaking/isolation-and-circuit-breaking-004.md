# Bulkhead to isolate resources between task groups

## Lesson objectives

In reliability testing (`VALIDATION_TESTING_TYPE_RELIABILITY_TEST`), a slow or failing task can exhaust shared threads, connections, memory, or processing capacity. When that happens, healthy tasks must also wait or fail. Bulkhead is a design pattern that isolates resources by task group, tenant, dependency, or priority level to limit the blast radius when one group becomes overloaded.

This lesson explains how to choose isolation boundaries, allocate and limit resources, coordinate bulkheads with timeouts, backpressure, and circuit breakers, and then verify using fault injection and sustained load. The focus is on protecting essential functions, maintaining controlled degraded behavior, and proving that failures in one group do not bring down the entire system.

After this lesson, you can:

- Explain bulkhead and how it limits fault propagation scope.
- Choose appropriate isolation units by task, dependency, tenant, and priority.
- Design pools, semaphores, queues, and quotas with explicit limits.
- Estimate capacity, headroom, and behavior when a group's resources are exhausted.
- Distinguish bulkhead from circuit breaker, timeout, rate limiting, and backpressure.
- Build test scenarios verifying failing tasks do not consume another group's resources.
- Evaluate metrics, SLI/SLO, and recovery evidence when a bulkhead expands, shrinks, or rejects work.

## 1. What is a bulkhead and what does it protect?

Bulkhead takes its name from watertight compartments on a ship: if one compartment floods, bulkheads contain the water from spreading into the remaining compartments. In software, a bulkhead partitions shared resources into separate pools or distinct quotas. When a group of tasks becomes slow, fails, or spikes in load, that group can consume only the resources allocated to it.

For example, an e-commerce service has three types of work:

- Order confirmation and payment recording.
- Generating product recommendations.
- Exporting analytical reports.

If all three share a single thread pool and connection pool, a long-running report query can hold many connections and threads. Order confirmation requests must then wait even though order logic has no bugs. A bulkhead can partition processing capacity into groups: a prioritized pool for orders, a bounded pool for recommendations, and a dedicated pool for reporting. When reporting slows down, that group hits its limit and rejects or queues within its own boundary; resources dedicated to orders remain available.

The goal of a bulkhead is **limiting blast radius**, not making every task always succeed. One group may have requests rejected when its quota is exhausted. What matters is that rejections are controlled, observable, and do not exhaust another group's resources.

A bulkhead typically protects four dimensions:

1. **Resources:** threads, connections, CPU, memory, workers, file handles, or concurrent requests.
2. **Time:** limiting how many tasks can wait and how long they hold resources.
3. **Blast radius:** separating by dependency, tenant, work type, or criticality.
4. **Recoverability:** preserving enough capacity for essential tasks and letting failing groups recover independently.

## 2. When should bulkhead be applied?

Bulkhead is useful when workloads have different load characteristics or criticality levels yet compete for the same resources. Common symptoms include:

- A slow dependency increases waiting threads and drives up latency across many other routes.
- Background tasks occupy the connection pool, forcing interactive requests to wait for connections.
- One tenant's traffic spike degrades service quality for other tenants.
- Long reporting queries hold CPU, I/O, or connections while write transactions need fast responses.
- Retries or backlogs in one job group occupy all workers.
- A non-critical request group exhausts capacity before core functions can be served.

Not every application needs resource partitioning. If tasks have similar loads, low contention, and the system has effective global limits, adding many pools can increase complexity without benefit. Before designing, use metrics, traces, and load history to identify where contention occurs.

A practical question is: "If task group A hangs or increases load severalfold, will group B still have enough resources to complete essential journeys?" If the answer depends on whether A can consume unbounded resources, a bulkhead can help establish clear boundaries.

## 3. Choosing isolation boundaries

Bulkhead boundaries should reflect how the system can fail and how the product allocates capacity. Boundaries that are too wide fail to stop propagation; boundaries that are too narrow create many underutilized pools that are hard to operate.

### 3.1 Isolating by task type

Separate processing groups with different characteristics:

- **Interactive tasks:** require low latency, usually with a user waiting.
- **Transactional tasks:** require correctness and clear confirmation.
- **Background tasks:** can be processed with delay within agreed bounds.
- **Batch or reporting tasks:** typically consume heavy CPU, I/O, or query time.
- **Maintenance tasks:** backups, syncs, data cleanup, and reindexing.

For example, report generation should not occupy all workers serving order lookups. A separate executor or queue can be used for reporting while limiting concurrent jobs.

### 3.2 Isolating by dependency

Each external service has its own latency, limits, and failure characteristics. If multiple dependencies share a single pool, the slowest dependency can consume all resources. Separate pools can be created per dependency or group of dependencies with similar traits.

For example, calls to a payment gateway and a product recommendation service should have independent concurrency limits. When recommendations slow down, they must not occupy all threads for payment calls.

Dependency boundaries are especially helpful when a call may wait on the network for a long time. However, avoid creating separate pools for every minor endpoint if they actually share one dependency and the same policy.

### 3.3 Isolating by tenant or customer

In a multi-tenant system, one tenant can generate excessive load due to integration bugs, looping jobs, or traffic spikes. Per-tenant limits prevent one customer from consuming the service's entire capacity.

Combinations can include:

- per-tenant concurrency quotas;
- maximum request rates;
- limits on background jobs;
- storage or queue capacity quotas;
- resource limits by tenant tier or service tier.

Decide how to handle large and small tenants. Hard per-tenant isolation can create many pools and waste resources when some tenants are idle. A tiered model or dynamic quota may fit better, provided global limits exist and no single tenant can consume total capacity.

### 3.4 Isolating by priority level

Essential tasks can be protected with a minimum resource budget or dedicated pool. Less critical tasks use remaining capacity and can be rejected before the system exhausts resources.

For example:

| Task group | Priority | Behavior when group reaches limit |
|---|---|---|
| Transaction confirmation | High | Keep headroom; return retryable error if over limit |
| Status lookup | High or medium | Limit concurrency, prioritize short requests |
| Notification delivery | Medium | Queue within quota and process with delay |
| Content recommendations | Low | Can skip or return substitute content |
| Large reports | Low | Limit concurrent jobs, defer, or reject cleanly |

Priority levels should be based on business consequences. Do not mark every task as high priority, as that leaves no protection mechanism under overload.

## 4. Ways to implement bulkheads

Bulkheads can be implemented at multiple layers. A system often combines several mechanisms.

### 4.1 Dedicated thread pools or executors

Each task group has its own thread pool with bounded thread count and waiting queue. If a slow dependency occupies all threads in its pool, other groups still have their own threads.

Illustrative configuration example:

~~~yaml
executors:
  order-critical:
    max_workers: 24
    queue_capacity: 48
    rejection_policy: fail_fast
  recommendations:
    max_workers: 6
    queue_capacity: 12
    rejection_policy: return_fallback
  reporting:
    max_workers: 3
    queue_capacity: 20
    rejection_policy: defer
~~~

These numbers only illustrate how limits are declared, not default recommendations. Calculate them from load, processing time, instance count, and the environment's resource budget.

Dedicated thread pools provide clear boundaries and easy observability. The drawback is that many pools can increase thread count, stack memory, and context-switching overhead. A pool with an overly large queue also merely shifts the problem from threads to memory and queueing latency.

### 4.2 Semaphores or concurrency limits

A semaphore limits how many operations can enter a protected section simultaneously. Once all permits are taken, new requests are rejected or wait for a short defined duration.

~~~java
Semaphore paymentPermits = new Semaphore(12);

Result authorize(PaymentRequest request) {
    boolean acquired = paymentPermits.tryAcquire();
    if (!acquired) {
        return Result.overloaded();
    }

    try {
        return paymentClient.authorize(request);
    } finally {
        paymentPermits.release();
    }
}
~~~

This snippet is a conceptual example. In real implementations, ensure permits are released on all paths, including exceptions, cancellations, and timeouts. For asynchronous operations, the permit must be held until the work actually finishes; releasing right after creating a future/promise causes the limit to no longer reflect in-flight work.

Semaphores are usually lighter than dedicated thread pools when only limiting concurrent calls. However, they do not create dedicated workers or queues. If the caller holds a thread while waiting for a permit, evaluate whether caller threads become the bottleneck.

### 4.3 Dedicated connection pools

Separating connection pools keeps one query group from exhausting connections for another. For example, write transactions and analytical reads can have separate pools or separate quotas on the same pool.

Calculate total connections across all instances. If each instance creates a large pool, total connections may exceed the database's limit even though each individual pool looks reasonable.

Also consider shared underlying resources: separate connection pools do not stop two groups from competing for CPU, I/O, locks, or buffer cache on the same database. Application-layer bulkheads limit only part of the contention; query quotas, workload groups, or separate read replicas may be needed at the data layer.

### 4.4 Dedicated queues and workers

Separating queues by workload group prevents one group's backlog from blocking consumers of another group. Each queue should have its own depth limit, maximum message age, worker count, and retry policy.

For example:

- Transaction queue: small capacity, tight processing deadline, early alerting.
- Notification queue: can hold work longer and process at a rate-limited pace.
- Reporting queue: limit concurrent jobs and pause when resources are low.

Do not bound only message count. A queue holding large payloads can exhaust memory before hitting the message-count cap. Monitor byte size, oldest message age, retries, and dead-letters as well.

### 4.5 CPU, memory, and I/O quotas

At the container, process, or orchestration layer, CPU, memory, I/O, or process counts can be limited per workload. This reduces the chance of batch tasks exhausting machine resources.

Quotas must pair with requests/limits and capacity planning. Limits set too low cause frequent throttling; limits set too high fail to provide a protective boundary. When containers share a node, consider node resources, eviction, and workload rescheduling when a node degrades.

## 5. Resource allocation and sizing

A bulkhead is only effective when partitioned resources provide enough capacity for critical groups and total allocation does not exceed system capacity. Picking arbitrary numbers can yield a system with many pools that still overloads.

### 5.1 Estimating concurrency

For a task group, you can start with Little's Law:

\[
L = \lambda W
\]

Where:

- \(L\) is the average number of work items in the system;
- \(\lambda\) is the average arrival rate (items/second);
- \(W\) is the average time an item spends in the system (seconds).

For example, if a group receives an average of 40 calls/second and each call takes 0.2 seconds, the average number of in-flight calls is approximately:

\[
L = 40 \times 0.2 = 8
\]

This is a starting estimate, not the final pool size. Latency distribution, bursts, retries, dependency wait times, p95/p99 targets, and headroom all affect the needed concurrency.

### 5.2 Calculating across total capacity

With multiple instances, total allocated resources must be computed system-wide:

\[
C_{\text{total}} = \sum_{i=1}^{n} C_i
\]

If each instance has three thread pools, sum the limits of all pools across all instances and compare against actual CPU, memory, and connection limits. Do not treat local limits as system-wide limits.

For databases, sum maximum connection pools across all service replicas, job workers, and administrative tasks. Leave capacity for operational connections, migrations, health checks, and failover scenarios.

### 5.3 Headroom and flexible allocation

One of several approaches can be used:

- **Hard allocation:** each group has its own quota. Predictable and strongly isolated, though potentially wasteful when one group is idle.
- **Minimum guarantee plus shared pool:** ensures essential groups have baseline capacity while remaining capacity is shared on demand within limits.
- **Shared pool with per-group semaphores:** reduces thread/pool count while capping concurrency per group. Verify the shared pool itself does not become a common bottleneck.
- **Capped dynamic quotas:** adjusts quotas by load or policy, but requires hard caps, hysteresis, and metrics to prevent continuous oscillation.

Whichever approach is chosen, always determine the capacity reserved for essential tasks when other groups hit their limits. Also leave headroom for load spikes and recovery operations; if all resources are fully allocated under normal conditions, a single failover can overload the remaining cluster.

## 6. Behavior when a bulkhead is full

When a group hits its limit, the system must decide how new requests are handled. A good bulkhead has an explicit rejection or deferral policy.

Common options:

- **Fail fast:** reject immediately so callers do not wait and hold resources.
- **Bounded queue:** place requests in a bounded queue; reject when full.
- **Fallback:** return substitute results if business rules permit, such as omitting product recommendations.
- **Defer:** record work for later processing with a deadline and deduplication mechanism.
- **Priority admission:** admit only high-priority work when remaining capacity is low.
- **Load shedding:** deliberately drop less critical work to protect the core flow.

Do not assume waiting is safe. A queued request still consumes memory, may expire before processing, and adds large end-to-end latency. If queues are used, bound item count, byte size, wait time, and expiration policy.

When rejecting requests, return a signal distinguishable from other business errors. For instance, an overload error code can tell callers to retry after an appropriate delay. Avoid immediate retries from all clients, as that creates a fresh load spike right when the pool is full.

## 7. Bulkhead coordination with other protection mechanisms

Bulkhead does not replace other protection patterns. They address different aspects and must coordinate to avoid turning a minor fault into a broad outage.

| Mechanism | Role | Relationship to bulkhead |
|---|---|---|
| Timeout | Limits wait duration for an operation | Releases resources faster when a dependency is unresponsive |
| Circuit breaker | Stops calling a failing dependency for a period | Prevents pools from continuing to be occupied by calls certain to fail |
| Rate limiting | Limits request rate | Reduces incoming work to a group before its pool exhausts |
| Backpressure | Signals upstream to slow down | Helps align load with actual processing capacity |
| Retry with backoff | Retries with wait intervals and bounds | Prevents rapid retries from exhausting bulkhead quota |
| Load shedding | Drops lower-priority work under overload | Protects capacity reserved for essential tasks |

For example, a pool for the recommendation service has 6 slots. The recommendation dependency begins timing out. Timeouts release slots after the deadline; the circuit breaker opens to stop subsequent calls; the rate limiter caps incoming traffic; the bulkhead ensures recommendations do not take slots from payments. With fallback, the system can omit recommendations while still serving the product page.

Check mechanism ordering. If retries execute inside the pool and each attempt holds a slot for a long time, one logical request can occupy resources for an extended period. If retries sit outside the pool without backoff, multiple attempts can continuously contend for slots. Explicitly define retry budget, total timeout, and per-attempt timeout.

## 8. Observing bulkhead effectiveness

You cannot evaluate a bulkhead merely by seeing multiple pools in configuration. You must prove boundaries hold when one group hits its limit.

### 8.1 Pool or task-group metrics

Monitor per bulkhead:

- active slots or workers in use;
- available slots remaining;
- successful and failed acquisitions;
- wait time to acquire a slot;
- queue depth and oldest item age;
- rejected, fallback, or deferred requests;
- processing duration and error rate;
- tasks running past deadline;
- retry and cancellation rates.

### 8.2 System-wide metrics

Simultaneously monitor:

- completion rate of essential journeys;
- p95/p99 latency per journey;
- cluster-wide CPU, memory, threads, and connections;
- throughput by task type;
- database utilization, lock waits, and I/O;
- backlog count and unreconciled records;
- SLI/SLO before, during, and after one bulkhead saturates.

A group can stay within its slot limit while its queue grows endlessly. Therefore, look at both concurrency and completion rate. If arrival rate stays above completion rate, queues accumulate even while the bulkhead prevents tasks from stealing another group's resources.

### 8.3 Dashboard comparing impacted and control groups

A useful dashboard places groups side by side:

| Metric | Fault-impacted group | Unimpacted control group |
|---|---|---|
| Active slots | May reach limit | Stays within normal range |
| Rejected requests | Increases per policy | No abnormal increase |
| p95/p99 | May increase within group | Remains within SLO |
| Throughput | Bounded degradation | Maintains target level |
| Shared resources | Not exhausted | Headroom remains for essential tasks |
| Business outcome | Clear error/fallback status | Journeys still complete |

This is how isolation is verified: the faulted group may degrade, while the control group continues operating within bounds.

## 9. Designing bulkhead test scenarios

A test needs a hypothesis, impacted group, control group, background load, observation signals, and stop criteria. Start with one boundary and one fault mode, then expand if needed.

### 9.1 Testing a slow dependency

**Hypothesis:** when the recommendation dependency responds slowly, the recommendation pool hits its limit and rejects or uses fallback; the payment pool still retains capacity to complete transactions.

Steps:

1. Measure baselines for both task groups and the overall system.
2. Sustain representative load for both recommendations and payments.
3. Slow down the recommendation dependency within the chosen scope.
4. Monitor slot count, wait times, timeouts, and rejected requests of the recommendation pool.
5. Confirm the payment pool retains slots, and latency and completion rate remain within SLO.
6. Remove the fault, monitor recommendation pool recovery, and verify backlog handling per policy.

### 9.2 Testing a full background task queue

**Hypothesis:** when notification consumers slow down, the notification queue reaches its limit; order transactions still commit and the queue does not consume transaction workers.

Steps:

1. Record publish/consume rates and message age.
2. Slow down consumers or simulate a slow notification dependency.
3. Raise order load to a representative level.
4. Verify the notification queue has bounded capacity and an explicit defer/reject policy.
5. Confirm order workers and order SLIs are not impacted beyond bounds.
6. Recover consumers, observe backlog drain, and reconcile messages.

### 9.3 Testing a tenant generating abnormal load

**Hypothesis:** a tenant sending load beyond its quota is contained within its own resource allocation; other tenants continue to be served.

Steps:

1. Generate background traffic from multiple test tenants.
2. Ramp up load solely for the target tenant.
3. Monitor quotas, rate-limited requests, and latency per tenant.
4. Verify control tenants maintain completion rate and p95/p99 within target.
5. Reduce target tenant load and check that quotas are released.
6. Reconcile that no cross-tenant data leakage or mis-scoped request processing occurred.

### 9.4 Testing pool exhaustion and recovery

Deliberately drive a pool to its limit using controlled load or faults. Verify:

- new requests receive the expected rejection or fallback behavior;
- thread/connection count of the group does not exceed the limit;
- other groups retain resources;
- queues do not grow unboundedly;
- timeouts and cancellations release slots;
- after removing the fault, slots are freed and throughput returns;
- no leaked permits, hung tasks, or duplicate-processed requests remain.

### 9.5 Soak test across multiple task groups

Sustain long-running load to verify isolation boundaries still hold after hours. Monitor pools, threads, connections, queues, and resources every cycle. A bulkhead may work in short tests yet fail cumulatively due to unreleased permits or workers held after exceptions.

## 10. Comprehensive example: protecting the ordering journey

Suppose an application has four workload groups:

- ordering and payment;
- status lookup;
- product recommendations;
- reporting and aggregation.

If all share one executor and connection pool, large reports can exhaust resources and slow down ordering. A bulkhead design can split executors by group, cap concurrency, and apply policies when pools fill.

~~~text
                    Incoming requests
                           |
                    Request router
                           |
          +----------------+----------------+
          |                |                |
       Orders           Search         Recommendations
      pool/quota       pool/quota         pool/quota
          |                |                |
    Order database    Read service      Suggestion service
          |
      Event queue
          |
    Background workers
          |
    Reporting queue
~~~

Example allocation table:

| Group | Isolation mechanism | Policy when full | Outcome to protect |
|---|---|---|---|
| Ordering/payment | Dedicated executor and connection quota | Controlled rejection when out of capacity | Transactions have deterministic state |
| Lookup | Dedicated pool or semaphore | Limit waiting, can return retry status | Not starved of threads by reporting |
| Recommendations | Small pool, timeout, fallback | Omit recommendations or return default content | Does not impact ordering |
| Reporting | Dedicated queue and workers | Defer when queue reaches limit | Does not occupy transaction workers |

In testing, the team slows down the recommendation service and increases reporting volume. The sign of success is not all requests succeeding: recommendations may return fallback and reports may be deferred. What must be proved is that ordering and payment stay within SLO, their resources are not consumed by other groups, and data is processed properly once groups recover.

After removing the fault, check that reporting and notification queues drain within SLA, pools return all slots, connections do not leak, and no tasks execute twice. If ordering remains slow despite its dedicated pool having free slots, investigate shared resources such as database, CPU, or network; application-layer bulkheads do not protect against every kind of contention.

## 11. Common bulkhead design mistakes

- **Splitting pools while still sharing unbounded resources:** pools may be independent at the thread level yet jointly exhaust database connections or CPU. Examine the entire resource chain.
- **Oversized queues:** requests are not rejected, instead waiting a long time, holding memory, and expiring before processing. Bound depth, byte size, and age.
- **Undersized pools:** rejects even normal load, causing unnecessary throughput drops. Measure load and processing time before setting quotas.
- **Oversized pools:** multiple pools combined exceed machine or database capacity. Sum limits across all instances.
- **Failing to release permits:** exceptions, cancellations, or async handling leave slots held forever. Use constructs guaranteeing release and test error paths.
- **Unbounded retries:** callers keep retrying when the pool is full, adding extra load. Limit retries, backoff, and retry budgets.
- **Missing timeouts:** a task can hold a slot indefinitely when a dependency hangs. Set timeouts aligned with business deadlines.
- **No priority policy:** low-priority work consumes all quota before essential tasks. Define admission policies and reserved capacity.
- **Testing only the faulted group:** not measuring a control group fails to prove isolation. Monitor both sides and system-wide SLIs.
- **Not checking post-recovery:** pools may still have leaked permits or unprocessed backlogs. Verify drain, resources, and data after faults.
- **Too many boundaries:** many tiny pools raise operational overhead and fragment capacity. Create boundaries only where justified and backed by metrics.

## 12. Evaluation criteria and evidence

Before running, agree on pass criteria. For example, when the recommendation pool saturates:

- recommendation pool slots do not exceed the limit;
- new recommendation requests receive fallback or rejection per policy;
- the ordering pool retains its committed capacity;
- completion rate and p95/p99 of the ordering journey remain within SLO;
- shared CPU, connection pools, and queues stay within safe bounds;
- after dependency recovery, the recommendation pool frees slots and backlog shrinks within deadline;
- data and business outcomes are neither lost nor duplicated.

Do not apply a single fixed set of numbers across all products. Limits must tie to expected load, infrastructure capacity, headroom, and business impact.

Evidence records should include:

| Category | Contents |
|---|---|
| Configuration | Bulkhead boundaries, quotas, pool sizes, queue capacities, timeouts, and rejection policies |
| Load | Offered rate, concurrency, journey mix, and test data |
| Fault | Affected dependency or group, start/end timestamps, scope |
| Resources | Threads, connections, CPU, memory, queue depth, and oldest age |
| Service quality | SLI/SLO, p95/p99, error rate, and fallback rate |
| Control group | Metrics of non-faulted groups and essential journeys |
| Recovery | Slot release time, queue drain, probe results, and reconciliation |
| Conclusion | Pass/fail criteria, test limitations, and next actions |

When root-causing, correlate metrics with traces and logs via run ID, request ID, or trace ID. Record when the pool hit its limit, when rejections started, when the fault cleared, and when control groups returned to normal.

## 13. Completion checklist

Before concluding that a bulkhead works properly, confirm:

- [ ] Identified task groups, dependencies, or tenants needing isolation and business rationale.
- [ ] Each group has explicit resource, queue, and wait-time limits.
- [ ] Total threads, connections, workers, and quotas do not exceed overall system capacity.
- [ ] Rejection, fallback, or defer behavior exists when a group hits its limit.
- [ ] Timeouts, retries, backpressure, and circuit breakers coordinate per policy.
- [ ] Metrics exist per bulkhead as well as journey-level SLIs.
- [ ] Control groups exist to verify blast radius containment.
- [ ] Tested pool exhaustion, slow dependencies, backlogs, heavy-load tenants, and recovery paths.
- [ ] Long-running load verifies permits, connections, and workers are released.
- [ ] After faults, backlogs drain and data is reconciled.
- [ ] Evidence captures configuration, load, faults, metrics, traces, and recovery timestamps.
- [ ] Conclusions rest on agreed criteria and clearly state remaining limitations.

## Conclusion

Bulkheads partition resources into bounded groups so a slow or overloaded task cannot consume the capacity of other tasks. Good design begins with business boundaries and failure domains, then selects appropriate pools, semaphores, queues, quotas, timeouts, and rejection policies. Testing must deliberately saturate one group, measure control groups, and verify recovery. When essential SLIs remain protected, resources stay within bounds, and data is processed accurately after faults, the team has evidence that the bulkhead contains blast radius as intended.
