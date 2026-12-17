# Throughput, Latency, and Queue Length

## 1. Three Signals Showing How a Runtime Processes Work

When a program or service receives work, there are three critical operational questions:

- **Throughput:** over a unit of time, how much work does the system complete?
- **Latency:** how long does a single unit of work take from arrival to completion?
- **Queue length:** how many work items are waiting to be processed at a point in time?

These three signals complement each other. Throughput can remain high while latency for a subset of requests has already risen. Latency for recently completed requests can still look low while a queue is accumulating rapidly. A queue can be long while throughput remains steady if workers are draining a backlog; conversely, a short queue does not mean the system is healthy if requests are rejected before entering the queue.

This lesson belongs to the **Runtime Observability** chapter of the **RUNTIME_FUNDAMENTALS** module, exploring the runtime of programs and software in general, independent of programming language. The concepts apply to servers, workers, job processors, event loops, database clients, pipelines, runtime engines, and any component that accepts and processes work.

| Term | Meaning |
|---|---|
| **Throughput** | Number of work units completed per unit of time |
| **Latency** | Time taken for one work unit to traverse a defined processing scope |
| **Queue length / depth** | Number of work items currently waiting in a queue |
| **Queue wait time** | Time a work item waits before starting processing |
| **In-flight work** | Work that has been accepted but not yet completed |
| **Arrival rate** | Rate at which work enters the system |
| **Service rate** | Rate at which a worker/server can process work |
| **Saturation** | State where a resource or processing capacity approaches its limit |
| **Backpressure** | Mechanism to slow down or limit producers when the system cannot keep up |
| **Tail latency** | The upper tail of the latency distribution, commonly viewed via p95/p99/p99.9 |
| **SLO** | Quantified service level objective over a time window |

## 2. Throughput: How Much Work Does the System Complete?

Throughput is usually measured as completed operations per unit of time:

\[
\text{Throughput} = \frac{\text{Completed work}}{\text{Elapsed time}}
\]

Examples:

- An API completes 2,000 requests per second: `2,000 requests/s`.
- A worker processes 600 jobs per minute: `600 jobs/min`.
- A pipeline writes 80 MB of data per second: `80 MB/s`.
- A consumer processes 12,000 messages per second: `12,000 messages/s`.

Units must reflect the work type. Requests/s cannot be compared directly to MB/s or jobs/s if each job differs in size and cost.

### 2.1. Completed Throughput Differs from Offered Load

Distinguish:

- **Offered load / arrival rate:** rate at which clients or producers send work.
- **Admitted rate:** rate at which the system accepts work for processing.
- **Completion throughput:** rate at which work actually finishes.
- **Rejected/dropped rate:** rate at which work is rejected or discarded.

If producers send 10,000 requests/s yet the service completes only 7,000 requests/s and rejects 3,000 requests/s, you cannot say the service's throughput is 10,000 requests/s. Completion throughput is 7,000 requests/s; the rest is rejected/dropped work.

### 2.2. Successful Throughput vs. Total Throughput

A system may count all completions, including successes and failures. In operational monitoring, separate:

- Successful completions.
- Failed completions.
- Cancelled operations.
- Rejected requests.
- Retried operations.

If retries are counted as new requests, throughput can rise while completed business work does not increase. Separate logical operations from individual attempts.

### 2.3. Average Throughput Can Mask Fluctuations

A minute can process very fast most of the time yet stall during a brief pause. Per-minute averages may look normal even while users experience high latency or timeouts during the outage window. Combine windowed throughput with latency distributions and queue metrics.

## 3. Latency: How Long Must a Unit of Work Wait?

Latency is the time interval between two clearly defined milestones. For a request, you can measure:

- From client send to response receipt.
- From server receipt to response send.
- From queue entry to worker start.
- From worker start to processing completion.
- From message publish to consumer acknowledgment.

No single latency applies to every scope. Dashboards must state exact start points, end points, and units.

### 3.1. Latency Breakdown

A request can pass through:

~~~text
Client
  |
  | network / gateway
  v
Ingress
  |
  | queue wait
  v
Worker starts
  |
  | application processing
  v
Dependency calls
  |
  | response / serialization
  v
Client receives result
~~~

Total latency can include network, queue wait, scheduling delay, CPU execution, I/O, and dependencies. When total latency rises, identify which part grew rather than blindly optimizing whichever code happens to be visible.

### 3.2. Queue Wait Time and Service Time

- **Queue wait time:** from when work is enqueued until a worker begins.
- **Service time:** time the worker actually processes the work within the measured scope.
- **End-to-end latency:** from initial receipt to final completion.

In a simple model:

\[
T_{\text{end-to-end}} \approx T_{\text{queue}} + T_{\text{service}}
\]

In practice, it can also include network, admission, scheduling, retries, and other stages. If work waits before entering the queue, that wait must also be measured to reflect full user experience.

## 4. Queue Length and Waiting Work

Queue length is the number of elements waiting in a queue at measurement time. It shows accumulated backlog, yet does not by itself state how long each item has waited or how long it will take to process.

Distinguish:

- **Queued:** accepted and waiting for a worker.
- **In-flight:** picked up by a worker but not yet finished.
- **Completed:** finished processing.
- **Rejected/dropped:** not accepted or discarded.
- **Dead-letter/poisoned:** moved to an error-handling area per policy.

A dashboard showing only queue depth can miss thousands of items currently in-flight or stuck inside dependencies.

### 4.1. Zero Queue Depth Does Not Always Mean Zero Backlog

If workers pull work from the queue and immediately block on I/O, queue depth can be zero while in-flight work grows and throughput drops. Monitor active workers, in-flight count, oldest age, and completion rate together.

### 4.2. Queue Length Needs Queue Age

A queue of 100 items can be normal if workers drain them rapidly. A queue of 5 items can be alarming if the first item has been waiting 10 minutes. Two useful metrics:

- **Queue depth:** number of waiting items.
- **Oldest item age:** age of the item waiting the longest.

A queue wait time histogram shows the wait distribution of items already processed; oldest age detects items still stuck that have no completion yet to enter the histogram.

## 5. Relationship Between Arrival Rate and Service Rate

Suppose work arrives at rate \(\lambda\) and a worker processes an average of \(\mu\) items per second.

- If \(\lambda < \mu\), the worker has higher capacity than arrival rate in a simple stable model.
- If \(\lambda \approx \mu\), the system runs near saturation; minor fluctuations can noticeably spike queues and latency.
- If prolonged \(\lambda > \mu\), backlogs grow unless admission control, scale-out, or load shedding is applied.

With multiple equivalent workers, theoretical total service capacity may approach the sum of worker capacities. However, contention, locks, shared dependencies, and coordination overhead reduce effective capacity below simple addition.

### 5.1. Queues Grow When Arrivals Exceed Completions

Over a time interval, queue changes can be described as:

\[
Q_{t+1} = \max(0,\ Q_t + A_t - C_t)
\]

Where:

- \(Q_t\): items waiting at the start of the interval.
- \(A_t\): new items admitted to the queue.
- \(C_t\): items removed from the queue during the interval.

This is a simple counting model that does not cover retries, cancellations, priorities, or items moved to other queues. It illustrates that queues grow whenever admitted work exceeds served work.

### 5.2. Backlogs Can Persist Even After Arrivals Drop

If producers reduce load, queues do not necessarily vanish immediately. Workers need time to drain the existing backlog. When tracking recovery, monitor queue drain rate and oldest item age, not just current arrival rate.

## 6. Little's Law: Relating Count, Rate, and Time

Little's Law describes the relationship in a stable system:

\[
L = \lambda W
\]

Where:

- \(L\): average number of items in the system.
- \(\lambda\): average throughput/arrival rate through the stable system.
- \(W\): average time an item spends in the system.

For example, if a service completes an average of 200 requests/s and each request spends an average of 0.25 seconds inside the system scope:

\[
L = 200 \times 0.25 = 50
\]

On average, roughly 50 requests are in the system, including both waiting and processing requests if the measurement scope covers both.

### 6.1. Using Little's Law as a Consistency Check

If a dashboard reports 100 jobs/s throughput, 2 seconds average time, and only 10 jobs in-flight, at least one of those three metrics likely uses a different scope, different measurement window, or reflects a non-steady state. Little's Law helps question measurement definitions and quality.

### 6.2. Do Not Apply the Formula Mechanically

Little's Law applies to stable systems with consistent counting. During rapid queue growth, the system is not steady; arrivals and completions can diverge widely. Also ensure \(L\), \(\lambda\), and \(W\) measure the exact same boundary, work type, and retry/drop handling.

### 6.3. Distinguish Work in Queue from Work in the System

If using only queue depth for \(L\), \(W\) must be the corresponding queue wait time. If \(L\) includes queued + in-flight, \(W\) must be time from admission to completion. Mixing queue-only counts with end-to-end latency yields wrong conclusions.

## 7. Utilization and Saturation

Utilization expresses resource usage over a time window, such as CPU utilization, worker busy ratio, connection pool usage, or disk utilization.

High utilization does not automatically indicate an error. A worker pool busy 90% of the time may be operating efficiently if latency and queues remain within targets. However, as utilization approaches 100%, the system has little headroom to absorb bursts or service-time variance.

### 7.1. Why Latency Rises Sharply Near Saturation

When capacity is nearly exhausted, incoming work struggles to find an idle worker. Small variations in arrivals or service times build queues. Queue wait adds onto service time, driving rapid latency increases.

In a simple single-server model, utilization can be written as:

\[
\rho = \frac{\lambda}{\mu}
\]

As \(\rho\) approaches 1, queueing delay becomes highly sensitive to variance. This is an intuitive model; real systems have multiple workers, varying service-time distributions, and complex dependencies.

### 7.2. Saturation Is Not Only CPU

Other bottlenecks can include:

- Connection pools.
- Disk IOPS or storage throughput.
- Network bandwidth or connection tracking.
- Lock contention.
- Blocked thread pools or event loops.
- Database concurrency.
- GPU queues or accelerator capacity.
- Remote API rate limits.

Low CPU does not prove a service has spare capacity if every worker is waiting on a dependency.

## 8. Latency Distributions and Percentiles

Latency is rarely distributed uniformly. Many requests may finish fast while a small subset is drastically slower. Therefore, averages cannot adequately describe user experience.

### 8.1. Percentiles

- **p50:** 50% of requests finish in this time or faster; close to the median.
- **p90:** 90% of requests finish in this time or faster.
- **p95:** 95% of requests finish in this time or faster.
- **p99:** 99% of requests finish in this time or faster.
- **p99.9:** observes a tiny tail; requires sufficient sample volume.

Example:

| Metric | Illustrative Value |
|---|---:|
| p50 | 40 ms |
| p90 | 90 ms |
| p95 | 150 ms |
| p99 | 900 ms |

Most requests are fast, yet the slowest 1% can take nearly a second or more. Looking only at averages or p50 hides tail latency issues.

### 8.2. Averages and Percentiles Answer Different Questions

Averages are useful for total resource cost and trend analysis. Percentiles describe the experience of different segments of the distribution. Do not replace averages with percentiles or vice versa; use both together.

### 8.3. Percentiles Cannot Be Summed Across Components

You cannot add gateway p99 to database p99 and claim that is end-to-end p99. The slow requests at each layer may not be the same requests. To find end-to-end percentiles, measure across the same request or use correlated traces.

### 8.4. Histograms Suit Distribution Aggregation

Histograms store observation counts across latency buckets. Buckets should have sufficient granularity around SLO thresholds and the tail. Histograms can be aggregated accurately across instances, whereas taking the average of per-instance percentiles is usually meaningless.

## 9. Tail Latency and Coordinated Omission

### 9.1. Tail Latency

Tail latency affects the slowest requests and is especially critical in systems with multiple sequential or parallel dependencies. If a request requires responses from multiple services, the probability that at least one dependency is slow grows with the number of dependencies.

### 9.2. Coordinated Omission

A benchmark that sends the next request only after the previous one completes can stop generating load while the system stalls. It fails to measure requests that should have arrived during the stall. Resulting latency numbers can look more optimistic than user experience under steady arrival load.

To mitigate this, load generators should maintain the scheduled send cadence, record both intended send time and actual send time, or apply appropriate correction methods. Distinguish latency from actual send time versus delay relative to intended send schedule.

### 9.3. Timeouts and Censoring

Timed-out requests can drop out of latency histograms if a system only records latency for completed requests. Percentiles then appear healthier precisely while users experience errors. Record timeouts/rejections as distinct outcomes and include them in SLIs/SLOs by definition.

## 10. Queueing and Wait Time

Queues absorb temporary mismatches between arrival and service capacity. They smooth brief bursts but create no additional long-term processing capacity.

### 10.1. Bounded vs. Unbounded Queues

- **Bounded queue:** has a maximum capacity; when full, producers must wait, be rejected, or follow another policy.
- **Unbounded queue:** can continue growing until another resource, typically memory, is exhausted.

Unbounded queues easily mask overload: requests are accepted quickly yet wait very long before processing. Bounded queues establish clear backpressure points.

### 10.2. Queue Capacity Should Tie to Latency Budgets

A queue can hold many items yet force the last item to wait beyond its deadline. Capacity should be sized based on service rate, latency budget, burst size, and per-item memory cost—not an arbitrary item count.

### 10.3. Queue Age and Deadlines

If work has a deadline, queues should discard or reject expired items rather than spending capacity on results that are no longer valuable. High-priority work may need dedicated queues or scheduler policies, while avoiding starvation of lower-priority work.

### 10.4. Queue Length Does Not Reflect Work Size

10 small jobs and 10 large jobs can represent vastly different workloads. You may need to monitor queued bytes, estimated cost, weighted queue depth, or counts by class/priority.

## 11. Backpressure, Admission Control, and Load Shedding

When a system cannot keep up, there are three categories of action:

- **Backpressure:** signals producers to slow down or wait.
- **Admission control:** decides which work is allowed into the system.
- **Load shedding:** rejects or drops a portion of work when capacity is insufficient.

### 11.1. Backpressure

Backpressure can propagate via bounded queues, semaphores, credit-based flow control, or protocol demand. It adapts producer speed to consumer speed.

### 11.2. Admission Control

A service can cap in-flight requests or concurrency per resource budget. Upon reaching the limit, it returns retryable errors or asks clients to wait per policy.

### 11.3. Load Shedding

Under overload, keeping every request in an unbounded queue usually drives latency up and causes cascading timeouts. Load shedding can drop expired requests, low-priority work, or excess traffic above quota to protect work that can still complete.

### 11.4. Retries Can Worsen Overload

If clients retry immediately after timeouts, arrival rates surge right when the service lacks capacity. Use exponential backoff, jitter, retry budgets, idempotency, and distinguish transient errors from non-retryable failures.

Retries must be accounted for in offered load and attempt throughput; logical operation throughput should be measured separately to avoid counting a single task multiple times.

## 12. Queue Topology and Where Work Accumulates

A system may contain multiple queues:

~~~mermaid
flowchart LR
    A["Clients"] --> B["Gateway queue"]
    B --> C["Application workers"]
    C --> D["Database connection pool"]
    C --> E["Remote API queue"]
    C --> F["Background job queue"]
    F --> G["Job workers"]
~~~

Measuring only the gateway queue can miss backlogs inside connection pools, remote APIs, or background workers. Identify every admission, buffering, and scheduling point.

### 12.1. Event Loop Queues

An event loop may have a callback queue or task queue. If a callback blocks for long, queues grow and unrelated events are delayed even when total CPU is low.

### 12.2. Queues in Connection Pools

Requests may not sit in a message queue yet still wait for a connection. Pool waiter counts and acquire latency are queueing signals at the resource layer.

### 12.3. Queues in External Dependencies

A downstream service may accept requests yet queue them internally. Distributed tracing and dependency-side metrics distinguish whether latency grew at the caller, network, or server.

## 13. Selecting Metrics and Defining Measurement Boundaries

Every metric needs clear definitions:

- Unit of work: request, job, message, byte, transaction, or batch.
- Start/end points.
- Scope: single process, service, queue, or end-to-end.
- Aggregation window.
- Whether retries, cancellations, rejections, and failures are included.
- Aggregation by instance, tenant, priority, or operation class.

### 13.1. Metrics Should Have Clear Units

Examples:

| Metric | Unit |
|---|---|
| Completed requests | requests/s |
| Processed bytes | bytes/s or MiB/s |
| Queue depth | items |
| Oldest queue age | seconds |
| Queue wait | milliseconds |
| In-flight work | requests/jobs |
| Worker utilization | ratio or % |
| Rejected requests | requests/s |
| Pool acquire waiters | callers |

### 13.2. Rates and Counters

Counters typically increase monotonically, such as total completed requests since process start. Throughput computes the rate of a counter over a time window, handling counter resets on process restart.

Do not treat a cumulative counter value as instantaneous throughput.

### 13.3. Gauges

Queue depth, in-flight count, and active worker count are typically gauges: values that can go up or down. When aggregating gauges across instances, choose sum, max, average, or distribution based on the question.

### 13.4. Histograms

Latency histograms store time distributions. When aggregating across instances, sum bucket counts along identical boundaries and then compute percentiles from the combined histogram; do not average individual p99 values.

## 14. Cardinality and Data Segmentation

Segmenting metrics helps locate problem sources:

- Endpoint/operation class.
- Status code/outcome.
- Queue name/worker pool.
- Region/availability zone.
- Instance or service version.
- Priority class or tenant tier.

However, high-cardinality labels like request ID, user ID, raw URL, or exception message can consume heavy metrics memory and storage cost. Use traces/logs for per-request detail; metrics should stick to bounded label sets.

Do not collapse all requests into a single metric if workloads differ widely. A very slow endpoint can be masked by a fast, high-traffic endpoint.

## 15. Observing Throughput

A useful throughput metric set:

- Offered requests/jobs per second.
- Admitted requests/jobs per second.
- Successful completions per second.
- Failed/cancelled/rejected per second.
- Retry attempts per second.
- Bytes/messages processed per second.
- Batch size and items per batch.

### 15.1. Throughput by Operation Class

A system may process reads quickly while writes are slow. With only aggregate throughput, degradation on the write path is masked. Classifying by operation class isolates bottlenecks.

### 15.2. Throughput Is Not Maximum Capacity

Observed throughput is the work currently completing. Capacity is the level a system can sustain under defined conditions while still meeting latency/error objectives. A service handling 1,000 requests/s does not prove its maximum capacity is 1,000 requests/s.

### 15.3. Saturation Testing

To estimate capacity, raise offered load in a controlled manner and observe throughput, latency, errors, queues, and resource utilization. The point where throughput stops rising noticeably while latency/queues climb steeply typically signals saturation or a new bottleneck.

## 16. Observing Latency

Measure separately:

- End-to-end latency.
- Server-side processing latency.
- Queue wait time.
- Dependency latency.
- Lock/acquire wait.
- Scheduling delay.
- Timeouts and cancellations.

### 16.1. Use Monotonic Clocks for Durations

Duration measurements should use a monotonic clock or appropriate timer API. Wall clocks can be adjusted, synchronized, or jump due to timezone/NTP changes; they are a poor choice for computing durations.

### 16.2. Avoid Measuring the Wrong Scope

If a timer starts after a worker pulls an item from the queue, the metric excludes queue wait. If a timer stops before the response is flushed or sent, it is not end-to-end latency. Metric names must match actual boundaries.

### 16.3. Track Timeouts as Outcomes

Timed-out requests must be recorded explicitly and linked to deadlines. Do not record latencies solely for completed requests because the slowest requests drop out of the sample.

## 17. Observing Queues and In-Flight Work

Recommended metrics:

- Current queue depth and max within window.
- Queue depth by priority/class.
- Oldest item age.
- Queue wait histogram.
- Enqueue/dequeue rates.
- In-flight count.
- Active/idle worker counts.
- Worker busy time.
- Queue full/reject counts.
- Expired/cancelled/dropped item counts.

### 17.1. Enqueue and Dequeue Must Share Semantics

A system may dequeue when a worker starts, before processing finishes. Queue depth drops while in-flight rises. If dequeue happens only after acknowledgment, queue depth carries different semantics. Understand message/job lifecycles.

### 17.2. Poison Messages

A failing message may be retried repeatedly or remain at the head of a queue, blocking subsequent messages. Monitor retry counts, delivery attempts, dead-letter counts, and per-item ages.

### 17.3. Queue Partitions

In partitioned systems, one partition can become hot while total queue depth looks normal. Monitoring skew by partition/consumer catches a single worker or key creating a bottleneck.

## 18. SLOs, Alerts, and Operational Thresholds

SLOs should align with the experience or outcome to guarantee, for example:

- Percentage of requests completing successfully within deadline.
- p95/p99 latency below a threshold.
- Percentage of jobs finishing on time.
- Oldest queue age not exceeding a limit.
- Percentage of messages processed within a target window.

### 18.1. Do Not Alert Solely on Queue Depth

High queue depth for a few seconds may be a normal burst; low queue depth with high oldest age may mean a stuck item. Combine:

- Queue depth and oldest age.
- Arrival/completion rates.
- Latency percentiles.
- Rejection/timeout rates.
- Resource saturation.

### 18.2. Error Budgets

If an SLO permits a fraction of errors or latency violations, an error budget guides when to prioritize reliability over feature velocity. High throughput does not compensate for SLO violations when timely completion is the objective.

### 18.3. Multi-Window Alerts

Alerts may require conditions to exceed thresholds across multiple windows to avoid false positives from brief spikes. However, severe issues like queue age exceeding deadlines or sudden error bursts may demand faster alerting.

## 19. Example: Flat Throughput Yet Rising Latency

A worker service exhibits:

| Metric | Before | After |
|---|---|---|
| Arrival rate | 800 jobs/s | 1,000 jobs/s |
| Completion throughput | 800 jobs/s | 800 jobs/s |
| Queue depth | 20 | 12,000 |
| Queue wait p95 | 15 ms | 4.2 s |
| Worker utilization | 70% | 99% |

Throughput remains 800 jobs/s, yet arrivals rose to 1,000 jobs/s. The queue grew by roughly 200 jobs/s during the observed window, latency climbed sharply, and workers approached saturation.

Remediation steps:

1. Identify worker/service bottlenecks or slow dependencies.
2. Check whether capacity can scale out.
3. Bound admission so the queue does not grow indefinitely.
4. Apply backpressure or load shedding by priority/deadline.
5. Check whether retries are amplifying offered load.
6. Monitor queue drain once arrivals subside.

Merely increasing queue capacity holds more work without increasing service rate; it can lengthen wait times and cause more timeouts.

## 20. Example: Short Queue Yet Slow Requests

An API has near-zero queue depth yet rising p99 latency. Worker count is steady and CPU is low. Traces show most time spent in connection pool acquisition and remote database queries.

This can occur when:

- Work is dequeued immediately when a worker receives it.
- The worker then waits on a connection.
- Connections are held by long-running transactions.
- Database queries face lock contention.

Application queue depth does not reflect queues inside pools or databases. Inspect pool waiters, connection utilization, query latency, and transaction age.

## 21. Mistakes When Reading Dashboards

| Mistake | Why It Is Wrong | Better Approach |
|---|---|---|
| Looking only at throughput | Hides latency, errors, and queues | Pair completion rate, latency, and backlog |
| Looking only at average latency | Tail requests can be very slow | Check p50/p95/p99 and timeouts |
| Looking only at queue depth | Misses item age and in-flight work | Check oldest age, wait histogram, and in-flight |
| Treating offered load as throughput | Requests may be rejected/dropped | Separate offered, admitted, completed, and rejected |
| Mixing retries into logical throughput | One operation may be counted repeatedly | Measure logical operations and attempts separately |
| Summing per-service p99s | Percentiles do not sum that way | Measure end-to-end or trace the same request |
| Averaging per-instance p99s | Not the overall population percentile | Merge histogram buckets properly |
| Concluding low CPU means spare capacity | Dependencies/pools/locks may be saturated | Observe bottlenecks at every layer |
| Raising queue size to fix overload | Only delays queue exhaustion | Add real capacity or backpressure |
| Excluding timeouts from latency metrics | Slowest requests vanish from distributions | Record timeout/error outcomes and deadlines |
| Alerting on a single snapshot | Misses trends and hold duration | Use time series, rates, and multi-window checks |
| Using wall clock for duration | Clocks can be adjusted | Use monotonic clocks |

## 22. Investigation Workflow When Latency or Queues Rise

1. Confirm metric scope and units.
2. Compare offered, admitted, and completed rates.
3. Inspect latency distribution, timeouts, and error rates.
4. Check queue depth, oldest age, wait time, and in-flight counts.
5. Identify which resource or dependency is saturating.
6. Break down latency across ingress, queue, worker, and dependencies.
7. Check retries, cancellations, deadlines, and duplicate work.
8. Determine whether the bottleneck can scale or needs optimization.
9. Apply admission control/backpressure/load shedding if needed.
10. Monitor queue drain and SLOs after changes.

### 22.1. Identify Bottlenecks Before Scaling

Scaling workers does not help if the bottleneck is a database connection pool or downstream rate limit. It can worsen matters by driving higher concurrency into an already saturated dependency. Identify the constraining resource before adding workers.

### 22.2. Recovery Is Also a Metric

After a burst or outage, queues must drain. Measuring time to return to baseline and oldest item age evaluates recovery capability, not merely steady-state capacity.

## 23. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "High throughput means fast requests." | Throughput is completion rate; latency is per-item duration. |
| "Long queues always mean weak workers." | Arrival bursts, dependencies, or scheduling can also grow queues. |
| "Zero queue means no waiting work." | Work may be in-flight or waiting on another pool/dependency. |
| "Service rate equals observed throughput at any load." | Service capacity depends on saturation, contention, and workload mix. |
| "Little's Law works on any snapshot." | It requires a stable system and consistent boundaries/units. |
| "Average represents latency sufficiently." | Tail latency can severely impact users despite low averages. |
| "Per-layer p99s sum to end-to-end p99." | Percentiles cannot be summed like that; measure the same requests. |
| "Timeouts are not latency." | Timeouts are critical outcomes and hide the tail if dropped from samples. |
| "Increasing queue capacity increases throughput." | Queues only absorb bursts; they do not increase service capacity. |
| "Low CPU proves spare capacity." | Pools, locks, I/O, or downstream services may be the bottleneck. |
| "Retries always help requests succeed." | Retries can amplify overload without budgets/backoff. |
| "One total metric suffices for multi-queue systems." | Observe every admission/buffering point and dependency. |

## 24. Mental Model for Throughput, Latency, and Queues

~~~text
              OFFERED LOAD
                   |
             ADMISSION CONTROL
                   |
             ACCEPTED WORK
                   |
                QUEUE
          depth / age / wait
                   |
             WORKER CAPACITY
                   |
             IN-FLIGHT WORK
                   |
             COMPLETIONS
                   |
        THROUGHPUT + LATENCY
                   |
       SLO / BACKPRESSURE / SCALE
~~~

Throughput tells how much work completes; latency tells how long a unit of work takes through a measured scope; queue length and queue age show where work accumulates and waits. Prolonged arrival rates exceeding service capacity build backlogs; when utilization nears saturation, small fluctuations sharply increase queue waits and tail latency.

When observing a runtime, determine **which work unit is counted, whether throughput measures offered/admitted/completed or attempts, where latency starts and stops, whether queue depth includes in-flight work, how long the oldest item has waited, whether the bottleneck sits in workers or dependencies, and how the system responds when capacity runs short**. Combining metrics with Little's Law, percentiles, tracing, backpressure, and SLOs explains the runtime behavior of programs and software in general, independent of a specific programming language.
