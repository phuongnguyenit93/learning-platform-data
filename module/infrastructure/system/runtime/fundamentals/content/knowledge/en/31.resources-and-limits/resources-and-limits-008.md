# Resource Pressure, Growing Queues, and Cascading Effects

## 1. Why Can Resource Pressure Bring Down an Entire System?

A program can run smoothly when request volume fits processing capacity. As load increases, CPU, memory, connection pools, workers, sockets, disk capacity, or queues begin experiencing pressure. If the system continues accepting work faster than it can finish, waiting work accumulates. Longer waits cause requests to hold resources longer; resources held longer further reduce processing capacity. A single initial bottleneck can trigger a chain of failures across multiple components.

For example, a service calls a database. When the database slows down, requests hold connections longer. The connection pool quickly fills up, and new requests must wait. Waiting requests still hold workers and buffers. Memory grows, garbage collection or reclaim runs more frequently, and the CPU spends less time on useful work. Timeouts trigger client retries, pushing even more requests toward the database. From one slow dependency, the entire service can enter an overloaded state.

This is a **cascading effect/failure**: degradation in one resource or component increases pressure on another, and components continue amplifying each other's distress.

In the **RUNTIME_FUNDAMENTALS** module, runtime is understood as the runtime of **programs and software in general**, not belonging to a single programming language. This lesson examines resource pressure at the process, runtime, operating system, service, and distributed system levels; the principles apply to desktop applications, network services, background workers, embedded systems, and software in general.

### Learning Objectives

After this lesson, learners can:

1. Explain why queues grow when work arrival rate exceeds processing rate.
2. Distinguish queue depth, in-flight work, throughput, latency, and utilization.
3. Use Little's Law to relate work count, throughput, and time in the system.
4. Identify feedback loops that propagate resource pressure.
5. Design bounded queues, backpressure, admission control, and load shedding.
6. Understand why misconfigured retries, timeouts, and autoscaling can worsen overload.
7. Choose appropriate graceful degradation, isolation, and recovery strategies.
8. Monitor metrics that detect overload before the system loses availability.

## 2. Core Concepts of Load and Processing Capacity

To understand queues, distinguish the rate at which work enters from the rate at which the system completes work.

- **Arrival rate:** number of work items arriving per unit of time, commonly denoted \(\lambda\).
- **Service rate:** number of work items a worker or system can complete per unit of time, commonly denoted \(\mu\).
- **Throughput:** actual rate at which work is completed.
- **Queue depth:** number of work items waiting to be processed.
- **In-flight work:** number of work items accepted but not yet completed, including both waiting and executing work.
- **Latency:** time from when work is submitted/accepted until the result completes.
- **Utilization:** fraction of resource capacity currently in use.

### 2.1. When Load Is Below Capacity

If the arrival rate remains below processing capacity long enough, the system can finish pending work and queues typically drain. This does not guarantee zero temporary queueing, because load can arrive in bursts or multiple requests can contend for the same resource.

### 2.2. When Arrival Rate Exceeds Capacity

If \(\lambda > \mu\) persists, waiting work tends to grow. A system with an unbounded queue accumulates backlog until memory runs out or another limit is hit.

If \(\lambda = \mu\), the system has little margin to absorb fluctuations. Even a brief burst or an unusually slow request can grow the queue and take time to drain.

### 2.3. When Load Hovers Near Capacity

Even when average arrival rate is below service rate, a system running near full capacity can suffer sharp latency spikes when load fluctuates. There is not enough headroom to absorb bursts, long requests, or minor incidents.

### 2.4. Throughput Does Not Always Scale with Accepted Requests

When overloaded, a system may accept more requests yet complete less useful work due to context switching, contention, retries, garbage collection, timeouts, and error handling. Higher accepted request counts do not equal higher serving capacity.

## 3. How Do Queues Grow?

A queue receives work from producers and holds it for consumers to process. If producers generate work faster than consumers complete it, the backlog grows.

~~~text
Producer
   |
   | arrival rate = lambda
   v
+------------------+
|      Queue       |  depth increases when arrivals
+------------------+  exceed completed work
   |
   | dispatch
   v
Consumer / Workers
   |
   | service rate = mu
   v
Completed work
~~~

### 3.1. Simple Balance Equation

Over a short interval, we can picture:

\[
Q_{next} = \max(0,\; Q_{current} + A - C)
\]

Where:

- \(Q_{current}\) is the number of waiting items.
- \(A\) is the number of newly arriving items.
- \(C\) is the number of items pulled from the backlog and completed in that interval.
- \(Q_{next}\) is the backlog after the interval.

This is a simplified model; real queues also involve retries, cancellation, priorities, multiple workers, and dropped work.

### 3.2. Bursts Can Grow Queues Even When Average Load Is Low

A service might average 100 requests/second yet occasionally receive 1,000 requests in a single second. If workers process only 150 requests/second, the burst builds a backlog even though the long-term average sits below capacity.

### 3.3. Queues Take Time to Drain

After a burst, the backlog shrinks only once arrival rate drops back below service rate. If the system has little headroom, draining the queue can take long while stale requests keep holding resources.

### 3.4. Unbounded Queues Turn Overload into Latency and Memory Pressure

Unbounded queues often make an application appear to keep accepting requests initially. Yet each queued item consumes memory and can retain references to payloads, connections, or contexts. As backlog grows, latency and memory pressure climb together.

## 4. Utilization and Why Near-100% Is Fragile

Utilization is the proportion of capacity in use. For a simple single-server model, consider:

\[
\rho = \frac{\lambda}{\mu}
\]

Where \(\rho\) is theoretical utilization when arrival rate and service rate are measured in matching units.

### 4.1. Headroom

Headroom is spare capacity available to absorb bursts, variance in processing time, or degradation in part of the system. A service running continuously at 95% utilization has far less headroom than one running at 60%.

### 4.2. There Is No Single Safe Utilization Threshold for All Systems

CPU, memory, disk, network, connection pools, and worker pools have different characteristics. A batch system may tolerate high CPU briefly; a latency-sensitive interactive service may need much more headroom.

### 4.3. High Utilization Makes Wait Times Sensitive to Variance

When workers are almost always busy, one unusually slow request forces subsequent requests to wait. With varying service times, queueing delay can rise sharply as utilization approaches the limit.

### 4.4. The M/M/1 Model Is Just an Example

With a single queue, single server, Poisson arrivals, and exponentially distributed service times, time in system can be modeled as:

\[
W = \frac{1}{\mu - \lambda}, \quad \lambda < \mu
\]

This model illustrates how wait time accelerates rapidly as \(\lambda\) approaches \(\mu\). Real systems typically have multiple workers, layered queues, bursts, priorities, and different service-time distributions; do not use this formula as a direct predictor when its assumptions do not hold.

## 5. Little's Law: Work Count, Throughput, and Time

Little's Law relates the average number of work items in a system to average throughput and average time a work item spends in the system:

\[
L = \lambda W
\]

Where:

- \(L\): average number of work items in the system.
- \(\lambda\): average throughput in steady state.
- \(W\): average time a work item spends in the system.

### 5.1. Example

A service completes an average of 200 requests/second. If each request stays in the system for 0.25 seconds on average, the average number of requests waiting or executing is:

\[
L = 200 \times 0.25 = 50
\]

This does not mean there are always exactly 50 requests; it is the average under suitable conditions.

### 5.2. Rising Latency Increases Resource-Holding Work

If throughput stays constant while latency doubles, average in-flight requests also double. Each request may hold buffers, connections, worker slots, or contexts, increasing resource pressure.

### 5.3. Measure Across Consistent Boundaries

If you measure queue depth at one layer and throughput at another, applying Little's Law can mislead. Define the exact same system/boundary and work units.

### 5.4. Applicability Conditions

Little's Law applies to systems that are stable on average with consistent definitions of entering work, exiting work, and residence time. While a backlog grows without bound, you cannot treat an arbitrary short window as if the system were in steady state.

## 6. Resource Pressure Is Not Just CPU

A system has many resource types, and any of them can become the bottleneck:

| Resource | Pressure Signals | Possible Consequences |
| --- | --- | --- |
| **CPU** | Long run queue, high utilization, throttling | Scheduling delays, slow callbacks and requests |
| **Memory** | Rising working set, reclaim, paging, allocation failures | Prolonged GC/reclaim, OOM, swap storms |
| **Threads/workers** | Pool saturation, many waiting threads | Growing queues, context switching, starvation |
| **Connections** | Pool out of slots, long connection holds | Waiting requests, timeouts, retries |
| **File descriptors/handles** | Handle count near quota | Cannot open new sockets or files |
| **Storage** | Saturated IOPS/bandwidth, disk full | I/O latency, growing queues, write failures |
| **Network** | Saturated bandwidth, packet processing, or socket backlog | Retransmissions, timeouts, growing buffers |
| **Locks** | Rising wait times and contention | Blocked workers, falling throughput |
| **Queue capacity** | Queue depth near limit | Rejections, drops, or memory pressure |

### 6.1. Waiting Work Can Still Hold Resources

A request waiting on a database can hold a worker, request context, buffers, and trace spans. Even if the CPU is idle, other resources remain occupied.

### 6.2. Blocking Reduces Useful Capacity

If a worker pool is small and every worker blocks on slow I/O, the system cannot process new requests even with free CPU. Increasing workers without bound can shift the bottleneck to memory, the scheduler, or connection pools.

### 6.3. Resource Coupling

Resources are often coupled. A request holds a worker while waiting for a connection; once it gets a connection, it holds the connection while waiting on disk. Examine total resource hold duration rather than a single isolated metric.

## 7. Cascading Effects Across Multiple Components

A failure cascade often forms through a positive feedback loop: one slow component increases resource hold times; that reduces throughput; lower throughput grows queues; deeper queues further increase memory usage and latency.

~~~text
Slow dependency
      |
      v
Request duration increases
      |
      v
Workers / connections held longer
      |
      v
Queue depth and in-flight grow
      |
      v
Memory pressure / contention grows
      |
      v
Useful throughput drops
      |
      +------> Requests wait longer
                 |
                 +---- loop continues
~~~

### 7.1. Bottlenecks Can Shift

When adding workers to drain a queue, CPU or the database may become the new bottleneck. When adding connections, the database may overload. When enlarging buffers, memory pressure rises. Fixing one limit without examining the whole system can simply move the failure elsewhere.

### 7.2. A Shared Dependency Can Impact Many Services

If multiple services share one database, DNS resolver, or identity provider, degradation in that dependency can slow many request paths simultaneously. Concurrent client retries can amplify load on the shared dependency.

### 7.3. Queues Mask Failures Early On

A queue can absorb bursts briefly. Yet if arrival rate stays high, the backlog merely delays when the system exposes the failure. Monitor queue growth rate and estimated drain time, not merely whether requests are still accepted.

### 7.4. Failure Cascades Do Not Always Start in Hardware

A bug causing excessive retries, an oversized batch, or a change causing wide fan-out to dependencies can also trigger pressure even when hardware starts out healthy.

## 8. Head-of-Line Blocking and Long-Running Work

Head-of-line blocking happens when an item at the front of a queue or a processing lane forces items behind it to wait, even though later items could finish faster or use different resources.

### 8.1. A FIFO Queue Can Be Dominated by One Slow Task

If a FIFO queue places a 30-second job ahead of many 10 ms jobs, short jobs wait long even though they need little capacity.

### 8.2. Blocking Callbacks in an Event Loop

In a single-threaded event loop, a blocking callback prevents processing timers, I/O completions, and other requests. Queues grow even when callback counts are small.

### 8.3. Separate Queues by Work Type

CPU-bound work, I/O-bound work, long tasks, and short tasks can be separated into distinct pools/queues. This reduces head-of-line blocking and allows setting appropriate limits per class.

### 8.4. Priorities Must Be Designed Carefully

Priority queues let critical work run first, yet low-priority items risk starvation. Fairness, aging, or minimum budgets are needed if all work classes must make progress.

## 9. Unbounded Queues vs. Bounded Queues

Unbounded queues look simple because producers are rarely rejected. Yet they allow backlogs to consume resources until another limit breaks.

### 9.1. Bounded Queues

A bounded queue has a maximum capacity. When full, producers must wait, be rejected, slow down, or follow a defined drop/coalesce policy.

~~~text
if queue.size < queue.capacity:
    queue.enqueue(item)
else:
    applyOverflowPolicy(item)
~~~

### 9.2. Choosing Capacity

Capacity should be based on:

- Average and maximum item size.
- Memory budget available for the queue.
- Processing rate and burst duration to absorb.
- Work deadlines.
- Maximum tolerable wait time.
- Ability to drain backlog after a burst.

### 9.3. Queue Capacity Is Not "Larger Is Always Better"

Large queues can cut rejections during short bursts, yet also let requests wait longer and hold resources longer. An oversized queue can worsen latency without increasing throughput.

### 9.4. Byte Limits Matter Too

A 1,000-item queue is tiny if each item is a few bytes, yet huge if each item holds a multi-megabyte payload. Bound both item count and total bytes when item sizes vary.

## 10. Backpressure: Pushing Pressure Back to Producers

**Backpressure** slows down or pauses producers when consumers cannot keep up. Rather than accepting work without bound, the system signals that capacity is near or past its limit.

Implementation approaches:

- Producers wait when a bounded queue is full.
- Consumers issue tokens or permits before producers send work.
- APIs return busy or retry-after statuses.
- Streams propagate demand from consumers back to producers.
- Bounding in-flight request counts.
- Pausing reads from sockets or input sources when the protocol permits.

### 10.1. Backpressure Must Reach the Load Source

If an internal queue is bounded while a front-end layer still accepts and buffers requests without bound, pressure merely shifts to another layer. Place limits at boundaries where load sources can be rejected or slowed.

### 10.2. Backpressure Differs from Dropping

Backpressure tries to slow producers so work is preserved. Dropping discards a portion of work per policy. For telemetry, coalescing or dropping samples may be acceptable; for financial transactions, silent dropping is usually unacceptable.

### 10.3. Synchronous vs. Asynchronous Backpressure

In synchronous processing, producers can block waiting for capacity. In asynchronous systems, producers may receive demand signals, futures/promises, or rejection statuses. Avoid blocking an event loop while waiting on a queue.

### 10.4. Cross-Service Backpressure

A service can communicate overload to callers via error codes, quotas, retry-after hints, or concurrency limits. Callers must respect these signals instead of retrying immediately.

## 11. Admission Control and In-Flight Limits

Admission control decides which work is allowed to enter the system. It can reject early before a request claims substantial resources.

### 11.1. Limiting Active Requests

A semaphore or permit pool can cap concurrent requests. Once permits run out, new requests must wait within bounds or be rejected.

### 11.2. Limits per Tenant or Work Type

No single customer or request type should consume all capacity. Apply separate quotas, rate limits, or concurrency limits per tenant/capability.

### 11.3. Prioritizing by Deadline and Work Value

If a request has already missed its deadline before starting, processing it wastes resources. Admission control can reject work that has no chance of finishing on time.

### 11.4. Shed Load Early

Rejecting early with a clear response usually costs far less than accepting a request, queueing it long, and timing out. It also tells callers to slow down or retry later.

## 12. Load Shedding: Selective Work Dropping

Load shedding proactively drops or rejects part of incoming work when the system cannot process everything while maintaining service quality.

Examples:

- Rejecting new requests when concurrency hits the limit.
- Dropping non-essential telemetry when queues fill.
- Coalescing multiple cache refreshes into one.
- Disabling recommendations while preserving core operations.
- Reducing computation or result detail if the contract permits.

### 12.1. Pick the Right Load to Shed

Prioritize keeping core work, tight deadlines, or high business value. Secondary, regenerable, or already-expired work can be deprioritized or dropped if contracts permit.

### 12.2. Never Drop Silently

If work is dropped, respond or record it clearly per contract. For durable queues, maintain dead-letter state or failure records for investigation and replay.

### 12.3. Tiered Load Shedding

Degrade progressively: turn off optional features, shrink batches, throttle bursty tenants, and only then reject more broadly. Policies must avoid breaking fairness or misprioritizing work.

## 13. Retry Storms and Load Amplification

Retries help overcome transient failures, yet unbounded retries rapidly intensify pressure.

### 13.1. Retries Create Extra Arrivals

One original request can spawn multiple attempts. If every client retries immediately on timeout, arrival rate to the dependency can far exceed original business operations.

### 13.2. Overly Short Timeouts

If a timeout is shorter than normal tail latency, many operations are still running when clients start retrying. Old and new requests coexist, inflating in-flight work.

### 13.3. Backoff and Jitter

Exponential backoff increases wait intervals with attempts; jitter spreads out retry times so clients do not all wake up together.

~~~text
delay = min(maxDelay, baseDelay * 2^attempt)
retryAt = now + random(0, delay)
~~~

Retries still need attempt caps, overall deadlines, and idempotency checks.

### 13.4. Retry Budgets

A retry budget bounds the ratio or count of retries relative to original traffic over an interval. Once the budget is spent, the system stops retrying further to protect dependencies and preserve capacity for fresh requests.

### 13.5. Avoid Retrying at Every Layer

If client, gateway, service, and library each retry independently, one request can multiply attempts exponentially. Designate which layer owns retries and propagate deadline/attempt metadata accordingly.

## 14. Timeouts, Cancellation, and Orphaned Work

Timeouts bound waiting time, yet a caller timeout does not automatically stop downstream work.

### 14.1. Caller Stops Waiting While Worker Keeps Running

If a caller times out and frees its context while a worker still uses it, lifecycle errors can occur. If the worker finishes processing with nobody left to consume the result, resources are spent on orphaned work.

### 14.2. Cancellation Propagation

Cancellation requests should propagate to child operations where APIs support it. Workers should check cancellation at safe points and clean up resources once operations genuinely stop.

### 14.3. Cancellation Is Not Always Instant

A blocking call or non-cancelable device operation may continue running after cancellation is requested. Keep resources alive until you know the operation stopped using them.

### 14.4. Deadline Propagation

Passing an overall deadline across layers stops each dependency from spending its full independent timeout. Once the deadline expires, stop launching futile retries.

## 15. Connection Pools and Worker Pools

Pools limit concurrently usable resources. A pool that is too small becomes a bottleneck; a pool that is too large overloads downstream dependencies.

### 15.1. Connection Pools

If requests hold connections long, the pool drains quickly. Measure connection acquire wait times, hold durations, idle/active counts, and timeouts.

### 15.2. Worker Pools

Worker pools cap concurrently executing tasks. If workers block long, wait queues grow. Adding workers can help I/O-bound workloads within bounds, yet can raise memory, context switching, and dependency load.

### 15.3. Size Pools to Dependency Capacity

If a database handles only 100 concurrent queries well, opening 1,000 connections can overload it. Pools should match dependency capacity and resource hold durations.

### 15.4. Bulkheads

Separate pools by dependency or work type so one slow group cannot consume all workers. Bulkheads must cap total resources so separate pools do not sum into an overcommit.

## 16. Fan-Out and Amplification

One incoming request can trigger many dependency calls. This is fan-out. With wide fan-out, downstream load grows much faster than external request counts.

For example, if each request calls 10 services and each calls 5 more, one incoming request generates a vast number of internal operations.

### 16.1. Fan-Out Amplifies Tail Latency

If a response waits for all parallel calls, the probability that at least one call is slow rises with call count. One slow dependency stretches the entire request.

### 16.2. Retries Multiplied by Fan-Out

If every child call retries multiple times, operations can grow exponentially across layers. Retry budgets and fan-out caps are needed.

### 16.3. Bound Concurrency

You do not have to launch all child calls simultaneously. Cap concurrent calls, batch or cache results, and skip optional work when remaining deadline is tight.

### 16.4. Avoid Unnecessary Fan-Out

Coalescing queries, caching appropriately, using aggregate endpoints, or batching reduces dependency calls. However, oversized batches raise latency and memory; measure carefully.

## 17. Autoscaling Does Not Replace Backpressure

Autoscaling adds or removes instances/workers based on metrics. It adds capacity yet usually takes time to provision, load config, warm up, and receive traffic.

### 17.1. Scaling Lag

When load spikes suddenly, queues can grow rapidly before new instances are ready. Bounded queues and admission control remain necessary during that lag.

### 17.2. Scale-Out Can Overload Dependencies

Adding more instances of a database-calling service adds connections and queries while the database may not scale proportionally. Autoscaling one tier can shift the bottleneck to another tier.

### 17.3. Scaling Metrics Must Reflect Backlogs and Capacity

CPU utilization alone can miss workers waiting on I/O or full connection pools. You may need queue depth, queue age, in-flight counts, request latency, and dependency saturation.

### 17.4. Scale-In Carries Risks Too

Removing instances while backlogs or active requests remain can abort work or shift load abruptly. Use controlled draining, readiness checks, and graceful shutdown.

## 18. Queue Age and Deadline-Aware Scheduling

Queue depth tells you only how many items are waiting. **Queue age** tells you how long the oldest item has waited. A queue of 100 fast-moving items may be healthier than a 10-item queue whose head has waited for minutes.

### 18.1. Queue Age

Record enqueue and dispatch timestamps with an appropriate clock. Steadily climbing queue age signals processing cannot keep up or a class of work is starving.

### 18.2. Deadline-Aware Scheduling

If tasks have deadlines, the scheduler can prioritize work nearing its deadline or reject tasks that can no longer finish in time. Policies must avoid starving other work classes.

### 18.3. Earliest Deadline First

Earliest deadline first (EDF) prioritizes tasks with the nearest deadlines. EDF can help workloads with explicit deadlines, yet cannot guarantee deadlines if total load exceeds capacity or execution times are uncontrolled.

### 18.4. Fairness and Aging

If only new or high-priority requests are favored, older/lower-priority work may never run. Aging boosts priority as wait time grows to prevent starvation.

## 19. Graceful Degradation and Protecting Core Functions

Under overload, systems can reduce quality or turn off secondary features to keep core functions alive.

Examples:

- Temporarily disabling recommendations while returning primary data.
- Reducing cache refresh frequency.
- Returning cached results annotated with staleness.
- Shrinking batch sizes.
- Rejecting heavy reporting queries during peak load.
- Restricting large uploads or non-urgent background tasks.

### 19.1. Define Core Capabilities

Not every feature can be turned off. Authentication, authorization, or data integrity may be mandatory safety conditions. Degradation must never bypass those checks.

### 19.2. Communicate Degraded State

Callers should know whether responses omit data, use stale caches, or skip a capability. Do not return responses that look complete when a required step failed.

### 19.3. Controlled Feature Toggling

Feature flags or overload policies can disable capabilities. Avoid flapping when metrics oscillate around thresholds; use hysteresis and stabilization windows.

## 20. Circuit Breakers and Bulkheads

These two patterns are commonly used to contain dependency failures.

### 20.1. Circuit Breakers

A circuit breaker monitors errors or latency on a dependency. When thresholds are exceeded, it temporarily stops sending new requests so the dependency has time to recover.

~~~text
CLOSED
  |
  | failures exceed threshold
  v
OPEN
  |
  | after cooldown
  v
HALF_OPEN
  | success        | failure
  v                v
CLOSED             OPEN
~~~

A circuit breaker needs thresholds, measurement windows, open duration, and bounded probes. It does not replace timeouts or retry budgets.

### 20.2. Bulkheads

Bulkheads isolate workers, connections, or queues per dependency/work type. One slow dependency cannot consume all shared resources.

### 20.3. Combining Patterns

Timeouts cap wait times; circuit breakers cut calls to failing dependencies; bulkheads bound blast radius; backpressure and admission control limit incoming load. These mechanisms complement one another.

## 21. Durable Queues and Dead-Letter Queues

A queue can store work in memory or durable storage. Durable queues help work survive restarts, yet do not solve capacity limits on their own.

### 21.1. Durable Queues

Durable queues persist messages for recovery after consumer or process restarts. They need storage quotas, retention, replication, and policies for when storage is unavailable.

### 21.2. Durable Backlogs Can Still Grow Too Large

If producers continually outpace consumers, on-disk queues grow until storage fills. Durability does not replace backpressure.

### 21.3. Dead-Letter Queues

Messages that repeatedly fail or cannot be processed can move to a dead-letter queue for inspection. Bound its capacity, record failure causes, and provide safe replay procedures.

### 21.4. Poison Messages

A message that always crashes or fails consumers can be retried endlessly and block other messages. Cap retry attempts, isolate the message, and ensure replays do not cause duplicate side effects.

## 22. Recovery: Draining Backlogs After Pressure Subsides

Once a dependency recovers or load drops, the system still needs time to process accumulated backlogs. Immediately blasting the entire backlog at a newly recovered dependency can overload it again.

### 22.1. Controlled Drain

Drain queues at a controlled rate, cap concurrency, and ramp load gradually as the dependency proves stable.

### 22.2. Prioritize Still-Valuable Work

Drop or expire tasks past their deadlines; prioritize tasks that can still complete on time. For data that must be processed completely, use schedules and checkpoints to resume.

### 22.3. Retry Backlogs with Jitter

Do not let all failed messages retry simultaneously. Use backoff and spread retry timestamps to avoid a second burst.

### 22.4. Recovery Debt

During overload, unfinished background tasks, retries, or cleanups can accumulate. After primary service recovers, that backlog still consumes capacity. Track recovery backlogs as operational debt.

## 23. Measuring and Alerting on Resource Pressure

Do not alert only when CPU hits 100% or queues are completely full. Monitor trends and correlated metrics.

| Metric | Meaning |
| --- | --- |
| **Arrival rate** | Rate of incoming requests/work |
| **Completion throughput** | Rate of completed work |
| **Queue depth** | Number of waiting work items |
| **Queue age** | Wait time of oldest queued item |
| **In-flight count** | Accepted but unfinished work items |
| **Admission rejection** | Rate of early rejected work |
| **Latency percentiles** | p50, p95, p99, and maximum |
| **Worker utilization** | Fraction of workers busy or blocked |
| **Connection wait/hold time** | Time waiting for and holding connections |
| **Memory/GC/reclaim** | Memory pressure and reclamation cost |
| **Retry rate/budget** | Traffic generated by retries |
| **Dependency saturation** | Utilization and latency at dependencies |
| **Circuit state** | Whether circuit breaker is closed, open, or half-open |
| **Drop/dead-letter count** | Dropped or quarantined work |
| **Recovery backlog** | Remaining post-incident work |

### 23.1. Watch Arrivals and Completions Together

If arrivals climb while completions stay flat, the backlog grows. If both climb yet completions grow slower, the system is still accumulating work.

### 23.2. Queue Age Often Signals Deadline Risk Better Than Depth

Depth spikes can be brief bursts. Steadily rising queue age reveals work is waiting too long and may lose value by the time it runs.

### 23.3. Tail Latency

Averages can hide very slow requests. p95/p99 and maximums uncover subsets stuck in queues or blocked by dependencies.

### 23.4. Correlation and Traces

Cross-component traces pinpoint which queue, worker, or dependency introduces latency. Attach request/operation IDs, while avoiding individual IDs as high-cardinality metric labels.

## 24. Overload Response Workflow

When rising pressure is detected, follow a sequence:

1. **Confirm the bottleneck:** identify whether CPU, memory, workers, connections, storage, network, or a dependency is saturated.
2. **Compare arrivals and completions:** check whether the backlog is growing, steady, or shrinking.
3. **Protect resources:** enforce bounded queues, concurrency limits, and admission control.
4. **Stop amplification:** cap retries, propagate deadlines, use backoff/jitter, and halt unsafe retries.
5. **Isolate:** apply bulkheads or circuit breakers to affected dependencies.
6. **Shed load selectively:** disable optional capabilities, shed low-priority load, or shrink batches if contracts permit.
7. **Restore the dependency:** fix root causes rather than merely enlarging queues or worker pools.
8. **Drain in a controlled manner:** process backlog within capacity and prioritize still-valid work.
9. **Verify stability:** watch queue age, latency, throughput, error rate, and recovery backlog.
10. **Learn and adjust:** tune capacity, quotas, autoscaling, retry policies, and alerts.

## 25. Comprehensive Example: Web Service Hit by a Slow Database

A service receives 500 requests/second. Each request queries a database. Normally the database is fast, yet a query change increases latency from 20 ms to 400 ms.

### 25.1. Sequence of Events

1. Requests hold connections longer.
2. The connection pool hits its limit.
3. New requests queue up waiting for connections.
4. Workers are held while waiting.
5. Queue depth and queue age climb.
6. Callers time out and retry.
7. The database receives extra queries from retries.
8. The database slows further, making the pool even harder to free.

### 25.2. Why Simply Enlarging the Pool Can Make Things Worse

If the database is already CPU- or I/O-saturated, adding connections increases concurrent queries and can drive latency even higher. Pools must fit database capacity, not just external request counts.

### 25.3. Response

- Bound in-flight requests.
- Reject early or return busy when the pool hits its limit.
- Stop retry storms with retry budgets and backoff.
- Use a circuit breaker if the dependency continues failing.
- Reduce or disable secondary query features.
- Optimize the query and restore database health.
- Drain backlogs at a rate the database can sustain.

### 25.4. Confirmation Metrics

Watch connection wait times, connection hold times, p95/p99 query latency, queue age, worker utilization, retry rates, and database saturation. Only ramp traffic back up once these metrics drop sustainably.

## 26. Comprehensive Example: Image-Processing Workers and Background Queues

A system accepts image files and enqueues processing tasks. Each task can hold large buffers and require CPU.

### 26.1. Problem

Producers accept uploads faster than workers process them. The queue grows, each item holds references to files or buffers; memory pressure rises and GC/reclaim consumes more CPU. Workers slow down further, accelerating queue growth.

### 26.2. Protective Design

- Bound the queue by both item count and total bytes.
- Cap upload sizes and concurrent uploads.
- Store large payloads in storage so the queue holds only safe references.
- Bound image-processing concurrency to CPU and memory budgets.
- Apply backpressure or reject uploads when the queue nears full.
- Set deadlines, retry budgets, and dead-letter queues for failing tasks.

### 26.3. Recovery

When workers recover, ramp concurrency slowly and monitor memory, CPU, and queue age. Do not run the entire backlog at once if doing so starves the host again.

## 27. Common Misconceptions

**Misconception 1 — "Bigger queues handle overload better."**  
Large queues only delay hitting limits; they can drive up latency and memory pressure.

**Misconception 2 — "If CPU isn't 100%, the system isn't overloaded."**  
Connections, memory, workers, locks, disk, or dependencies can be bottlenecks while CPU remains idle.

**Misconception 3 — "Adding workers always increases throughput."**  
Extra workers can raise contention, memory usage, and dependency load; throughput may stall or drop.

**Misconception 4 — "Timeouts stop work on the server."**  
Caller timeouts only end waiting per contract; underlying work can keep running without cancellation.

**Misconception 5 — "Retries help services self-heal."**  
Unbounded retries can create retry storms and overload struggling dependencies further.

**Misconception 6 — "Autoscaling solves every overload."**  
Scaling has lag and can overload backend dependencies. Backpressure and admission control remain necessary.

**Misconception 7 — "Queue depth is enough to judge backlogs."**  
Queue age, in-flight counts, arrival/completion rates, and deadlines show whether work stays valuable and timely.

**Misconception 8 — "Bounded queues mean no work is lost."**  
When full, systems still need policies to wait, reject, drop, coalesce, or spill to durable storage.

**Misconception 9 — "Backpressure and load shedding are the same."**  
Backpressure slows the source; load shedding actively drops a portion of work.

**Misconception 10 — "A slow dependency affects only requests calling it."**  
Those requests can hold workers, connections, and buffers, impacting unrelated requests.

**Misconception 11 — "Durable queues cannot fill up."**  
Storage-backed queues still have capacity limits and need quotas, retention, and backpressure.

**Misconception 12 — "Once the dependency recovers, the system stabilizes immediately."**  
Accumulated backlogs, retries, and cleanups create recovery debt; controlled draining is required.

## 28. Self-Check Knowledge

### Scenario A: Arrivals Exceed Completions

A consumer completes 80 jobs/second while producers send 120 jobs/second over a long interval. What happens with an unbounded queue?

**Hint:** Backlog grows by roughly 40 jobs/second on average under simple conditions; eventually another resource limit is hit.

### Scenario B: Idle CPU

CPU is at only 40%, yet requests are slow and the worker pool is full. What should you inspect?

**Hint:** Connection pools, I/O wait, lock contention, queue age, dependency latency, and where workers are blocked.

### Scenario C: Little's Law

Average throughput is 100 requests/second and average time in system is 0.5 seconds. Roughly how many requests are in-flight on average?

**Hint:** \(L = \lambda W = 100 \times 0.5 = 50\) requests, if measured across the same boundary in steady state.

### Scenario D: Full Queue

An in-memory queue reaches capacity while producers keep sending. Which policies can be used?

**Hint:** Bounded blocking/waiting, returning busy status, shedding/dropping, coalescing, or spilling to a durable queue if contracts allow.

### Scenario E: Retry Storm

A dependency times out and thousands of clients retry immediately. What reduces amplification?

**Hint:** Exponential backoff, jitter, retry budgets, overall deadlines, circuit breakers, and admission control.

### Scenario F: Autoscaling

The system adds instances yet database latency keeps rising. Why?

**Hint:** Each new instance can open more connections and queries; the bottleneck is the database, so scaling out the caller tier raises backend load.

### Scenario G: Image-Processing Workers

A queue holds 500 items, each retaining a 20 MB buffer. Is bounding item count alone enough?

**Hint:** No. Bound total bytes, upload sizes, concurrent tasks, and avoid keeping large payloads in the queue.

### Scenario H: Recently Recovered Dependency

A durable queue has a large backlog after an outage. Should all messages be replayed simultaneously?

**Hint:** No. Drain in a controlled way, apply backoff/jitter, and ramp concurrency gradually to match dependency capacity.

## 29. Core Takeaways

**Resource pressure propagates when work arrives faster than it completes, growing backlogs and resource hold times, which further cuts useful processing capacity.**

- Compare arrival rate against completion throughput to spot growing backlogs.
- Utilization near limits leaves little headroom and makes the system fragile to bursts.
- Little's Law links average work in system, throughput, and residence time.
- Unbounded queues turn overload into latency and memory pressure.
- CPU is not the only resource; workers, connections, memory, storage, network, and locks can all bottleneck.
- Bounded queues, backpressure, admission control, and load shedding protect systems.
- Retry storms, overly short timeouts, and wide fan-out amplify load.
- Autoscaling lags and cannot replace load control; scaling one tier can overload downstream tiers.
- Queue age, in-flight counts, and tail latency assess backlogs better than raw queue depth alone.
- Circuit breakers and bulkheads isolate dependencies; cancellation and deadlines bound work that lost value.
- Post-incident backlogs need controlled draining to avoid a second overload wave.
- Tracking arrivals, completions, queues, resource saturation, and dependency health catches cascades early.

A resilient runtime and software system must bound accepted work, limit held resources, and recover in line with actual capacity. The goal is not merely accepting requests, but sustaining useful throughput, predictable latency, and contained blast radius. These principles apply to **runtimes of programs and software in general**, independent of programming language.
