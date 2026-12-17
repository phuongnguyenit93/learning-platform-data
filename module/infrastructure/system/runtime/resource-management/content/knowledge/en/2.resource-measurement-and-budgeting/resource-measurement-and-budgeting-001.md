# Defining Units of Work and Service Workload Models

When managing runtime resources, the first question is not how much CPU or heap a service is using, but **what types of work the service is performing, and at what rate and concurrency**. Without defining the work first, resource metrics are very hard to interpret: a CPU spike could be caused by increased request volume, a new request type appearing, larger payloads, or more computation required per request.

Within the scope of **RUNTIME_RESOURCE_MANAGEMENT**, the unit of work is the basis for relating application load to CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers. A solid workload model helps operations teams forecast demand, set limits, select test scenarios, and recognize when a service is approaching a bottleneck.

## Learning Objectives

After this lesson, you will be able to:

- Select units of work that are meaningful to service behavior and objectives.
- Group work items with different resource consumption characteristics.
- Describe load in terms of arrival rate, completion throughput, concurrency, data size, and resource occupancy time.
- Distinguish open workload models, closed workload models, and batch or stream workload patterns.
- Estimate resource demand from consumption per unit of work.
- Translate a workload model into measurement, testing, and resource budgeting scenarios.

## 1. Starting from the Unit of Work

A **unit of work** is an identifiable, countable piece of work that can be tied to a processing cost. This unit must be clear enough to answer three questions:

1. How much work has the service received or completed?
2. Which resources does each unit of work consume, and for how long?
3. Does the processing outcome meet objectives for latency, errors, and service quality?

For an API, a unit may be a business request such as looking up an order or creating an order. For an event-processing system, a unit may be an acknowledged message. For a background job, a unit may be a processed record or a converted file. For long-running tasks, you need to clearly define a processing session, a data stream, or a data batch as the appropriate unit of measurement.

You should not assume by default that every HTTP request is the same unit of work. A request that reads cached data may be very lightweight, whereas an export report request may read millions of records, hold multiple buffers, and run for several minutes. If you lump them into a single group, average consumption will mask the heavy group and skew forecasts.

### 1.1. Criteria for Choosing a Unit

A useful unit of work typically meets the following criteria:

| Criterion | Question to answer | Example |
|---|---|---|
| Business meaningful | What is the user or system asking to complete? | Creating an order, looking up a profile, processing an event |
| Countable | Can the start, end, and status of a unit be determined? | A successfully acknowledged message |
| Attributable to resources | Can CPU, memory, I/O, or connection hold time be measured per work group? | CPU milliseconds per request |
| Stable | Does the definition stay consistent across versions and environments? | One report export, independent of thread count |
| Useful for SLOs | Can the unit be tied to latency, error rate, or completion deadline? | 99% of lookup requests complete under 300 ms |

The unit should reflect the work the service is actually responsible for. Do not choose thread count, function call count, or SQL query count as the default business unit: those are usually implementation details and may change when code is optimized.

### 1.2. Defining Boundaries and States

For metrics to be comparable, you must standardize:

- **Start point:** when the service receives the request, when the message is placed into the queue, or when a worker begins processing.
- **End point:** when the response is returned, when the message is acknowledged, or when a background task durably persists its result.
- **Status:** success, error, timeout, cancelled, rejected due to overload, or retried.
- **Counting unit during retries:** whether to count each attempt or only one logical unit of work. Track both if retries significantly increase cost.
- **Measurement scope:** one instance, the entire service, one partition, or an entire processing chain across multiple services.

For example, a message retried three times may be one business unit of work, yet it generates three runtime executions. If you only count logical work, operations may miss the extra load caused by retries. If you only count attempts, the count will not accurately reflect the amount of work users requested. Therefore, keep two separate metrics: logical work items and execution attempts.

## 2. Grouping Work by Resource Characteristics

After defining the unit, group units that share similar processing behavior. You can start by API route, message type, or job type, then split further by data size, execution branch, or level of external dependency.

Common work groups:

| Work group | Load characteristics | Resources to watch |
|---|---|---|
| Small data reads | Many requests, short processing, often cached | CPU, temporary heap, sockets, cache |
| Data writes | Validation and transactions, may wait on database | CPU, connection pool, connection hold time |
| Search or aggregation | Cost depends on filters and result size | CPU, heap, I/O, buffers |
| Upload or download | Large payloads, long transfer duration | Network, sockets, direct buffers, file descriptors |
| Background jobs | May run on a schedule or from a queue | Threads, queue, heap, I/O |
| Batch | Processes many records in a single run | CPU, heap, I/O, concurrent workers |
| Stream or message | Continuous event flow with latency and backlog | Sockets, buffers, threads, consumer lag |
| Long-running tasks | Hold resources for an extended duration | Threads, connections, files, per-session memory |

You do not need a separate group for every minor variation. Split groups when differences in cost or SLOs are large enough to affect operational decisions. For instance, you can split search requests into small-result and large-result groups if the large-result group has noticeably higher heap allocation or query duration.

For each group, document:

- Name and definition of the unit of work.
- Share of total load.
- Typical input and output sizes, along with percentiles or size buckets.
- External dependencies called during processing.
- Resource usage per unit.
- SLOs, timeouts, concurrency limits, and retry policies.

## 3. Describing Load with Measurable Quantities

A workload model is more than a single requests-per-second number. At a minimum, it must describe arrival rate, completion throughput, concurrency, processing time, data size, and work-type mix.

### 3.1. Arrival Rate and Completion Throughput

**Arrival rate** (commonly denoted as λ) is the number of units of work arriving at the system per unit time, for example 150 requests/second or 600 messages/minute.

**Completion throughput** is the number of units finished per unit time. In steady state, if there are no rejections, data loss, or growing backlogs, arrival rate and completion throughput can be close. When a service is overloaded, the two numbers can diverge sharply: requests keep arriving fast while queues grow and completion rate does not rise accordingly.

Track separately:

- Work items received.
- Work items accepted for processing.
- Work items completed successfully.
- Work items failed, timed out, cancelled, or rejected.
- Retry attempts and work items remaining in queues.

Define the denominator clearly when computing ratios. For instance, error rate over total incoming requests differs from error rate over requests admitted for processing.

### 3.2. Concurrency and Processing Time

**Concurrency** is the number of work items currently being processed or holding resources at the same time. Two services with the same 100 requests/second but different processing times may require vastly different numbers of processing slots, threads, or connections.

Under steady-state conditions, Little's Law states:

**L = λ × W**

Where:

- L is the average number of work items inside the measured system boundary.
- λ is the average rate of work crossing that boundary.
- W is the average time a work item spends within that boundary.

Example: an API completes an average of 120 requests/second, and each request stays in the system for an average of 0.25 seconds. The average number of requests present within the measurement boundary at any moment is:

120 × 0.25 = **30 concurrent requests**.

This calculation is useful for estimating average concurrency. It does not directly tell you the maximum worker count to configure, nor does it replace measuring latency percentiles, queue wait times, or short load bursts. You must use the exact same measurement boundary for λ and W; do not pair service-wide rate with the latency of just one endpoint.

### 3.3. Latency and Percentiles

Average latency helps with aggregate calculations, but it can hide a group of slow requests. When evaluating user experience and SLOs, track at least p50, p95, and p99 when traffic is high enough for percentiles to be meaningful.

- p50 describes the request at the middle of the distribution.
- p95 indicates that 5% of requests are slower than this threshold.
- p99 helps observe the slow tail, often impacted by queues, GC, locks, I/O, or external dependencies.

Do not substitute p95 or p99 for the average time in Little's Law. Use averages for the relationship between throughput and average counts; use percentiles to evaluate latency tails and service objectives.

### 3.4. Data Size and Composition

Payload size, record count, number of fields to decode, and result size can change the cost of a unit of work. Measure by buckets or percentiles rather than recording only a single average.

For example, a 1 KB file download request and a 20 MB request should not be treated as equivalent just because both are a single request. When the share of large payloads increases, network, sockets, direct buffers, and connection hold time can rise sharply even if requests/second remains unchanged.

### 3.5. Workload Mix

Let pᵢ be the share of work group i in total units; the sum of shares equals 1. If the total arrival rate is λ, the rate for group i is approximately:

**λᵢ = λ × pᵢ**

For example, total load is 200 requests/second, with 70% reads, 25% writes, and 5% exports. The corresponding rates are 140, 50, and 10 requests/second. If the share of exports rises, resource consumption can increase sharply even while total requests remain 200/second.

Therefore, a workload model must capture both the total rate and each group's share. A single average figure is insufficient to forecast when the work mix shifts.

## 4. Choosing the Right Workload Model

A workload model describes how work appears and enters the system over time. The appropriate model depends on how the service receives work in practice.

### 4.1. Open Workload

In an **open workload** model, work arrives on a schedule or at a predetermined rate, independent of whether previous work has completed. For example, a system receives 300 requests/second from external users, even when latency is rising.

This model fits public APIs, webhooks, event ingestion systems, and streams whose arrival rate is driven by external sources. It tests whether the service can sustain the expected arrival rate or whether queues begin to grow when processing capacity is bounded.

When testing an open workload, define the behavior under overload: fail fast, return errors, enqueue, or apply backpressure. If the load generator backs off when the service slows down, the test may accidentally hide bottlenecks.

### 4.2. Closed Workload

In a **closed workload** model, a fixed number of users or workers repeat a cycle: submit work, wait for completion, then submit the next unit. The generation rate therefore depends on response latency.

This model fits fixed worker pools, internal jobs, or applications with a bounded number of active sessions. It is useful for observing the behavior of a fixed set of concurrent clients.

A closed workload can mask service overload: when responses slow down, clients naturally send fewer requests, causing the arrival rate to drop. Consequently, you should not rely solely on closed-load testing to conclude that a service can sustain a fixed requests/second rate.

### 4.3. Batch and Stream Workloads

**Batch workloads** typically have a defined number of records or files, a start time, and a completion deadline. The model should specify batch size, worker count, chunk size, retry count, and allowed parallel resource usage.

**Stream workloads** continuously ingest events. The model should specify events/second, message size, partition count, consumer count, processing latency, and backlog limits. For streams, a processing rate lower than the arrival rate over an extended period causes backlog growth; measuring CPU at a single point in time may fail to detect this early.

A service may need to combine multiple models: an open API receives requests, a queue passes work to closed workers, and an export task runs in batches. Model each boundary and the relationships between them.

## 5. Describing Resource Demand per Unit of Work

After grouping the workload, measure the resources consumed by one unit of each group. This can be represented as a demand vector:

| Resource | Quantity to measure | Operational question |
|---|---|---|
| CPU | CPU time per unit, in milliseconds or CPU-seconds | How much actual CPU time does one unit of work require? |
| Heap | Allocated bytes, live memory, and object lifetime | How much garbage does the work create and how much data does it retain? |
| Off-heap/native | Direct memory, native allocations, active buffers | Does any off-heap memory grow with session count or payload size? |
| Thread | Thread occupancy time, active threads, and wait time | Does the work hold a thread while waiting on I/O? |
| File and socket | Concurrent descriptors or connections, open duration | How many resources does each work unit open and hold, and for how long? |
| Connection pool | Connection borrow duration, concurrent leases, pool wait time | Does the pool have enough capacity and are connections held too long? |
| I/O and network | Bytes, operation counts, read/write wait time per unit | Is the work bottlenecked by bandwidth or I/O latency? |
| Buffer and queue | Held bytes, item count, item age, and residence time | Is the backlog growing and holding data for too long? |

Distinguish **allocation rate** from **retained memory**. For example, allocating 30 KB per request at 200 requests/second equals roughly 6 MB of data allocated per second. That 6 MB/s figure does not mean the heap needs an extra 6 MB permanently every second: objects may be reclaimed quickly, or some portion may be long-lived and accumulate. To budget heap, you must observe allocation rate, post-GC heap, live object set, and reference retention duration.

Similarly, thread count does not equal concurrent requests. A request waiting on a database may hold one thread in a blocking model, whereas in a non-blocking architecture, many requests can wait on a small number of event-loop threads. Measuring thread occupancy time and queue depth is more informative than merely counting threads.

### 5.1. Estimating CPU Load

Let DCPU be the CPU-seconds required for one unit of work. At a rate of λ units/second, the average number of CPU cores needed for that portion of work can be estimated as:

**Average CPU cores ≈ λ × DCPU**

For example, a request group arrives at 200 requests/second and each request consumes an average of 8 ms of CPU:

200 × 0.008 = **1.6 CPU cores** at that load level.

This is the average CPU demand of the measured work, not the final machine configuration. When budgeting, you must also account for runtime, GC, background tasks, sidecars, unmeasured overhead, and headroom. If you target a maximum CPU utilization of 65%, a demand of 1.6 cores corresponds to roughly 1.6 / 0.65 = 2.46 cores of usable capacity before adding other overhead components.

Do not use response time as a substitute for CPU time. A request taking 300 ms while waiting 250 ms on a database may use only a few milliseconds of CPU. CPU time must be measured with a profiler or appropriate runtime metrics.

### 5.2. Estimating Concurrent Resources

For resources held over a duration, Little's Law can help estimate the average number in use. For example, if a service borrows a database connection 50 times/second and holds each connection for an average of 40 ms, the average number of borrowed connections is:

50 × 0.040 = **2 connections**.

This is not a recommendation to configure a pool of only two connections. A pool is also affected by bursts, variance across transactions, other work streams, wait times, timeouts, and latency requirements. You must measure percentiles of connection hold time, concurrent leases, and pool wait time under peak load.

For occupied sockets, file descriptors, buffers, or threads, a similar reasoning applies: initiation rate multiplied by average hold time yields average utilization. You must then inspect distributions, peak concurrency, and safety limits.

### 5.3. Calculating Demand by Workload Mix

Suppose group i accounts for share pᵢ and consumes an average of dᵢ resource units per work item. The average demand per work item across the whole service is:

**D̄ = Σ(pᵢ × dᵢ)**

With total rate λ, the corresponding resource load is approximately:

**Resource load = λ × D̄**

This calculation is only valid when groups are measured across the same boundary, in the same units, and under comparable conditions. If one group uses CPU milliseconds and another uses wall-clock milliseconds, you must not add those two quantities directly.

## 6. Example: Building a Workload Model for an API Service

Suppose a service has three work groups:

| Group | Unit of work | Observed rate | Average CPU per unit | Other characteristics |
|---|---|---:|---:|---|
| Catalog lookup | One lookup request | 120 requests/second | 4 ms | Mostly cache reads, small payload |
| Order creation | One create-order request | 20 requests/second | 18 ms | Borrows DB connection for 60 ms on average |
| Report export | One export request | 1 report/second | 0.7 seconds | Builds large temporary dataset, concurrency-limited |

The numbers above are hypothetical data to illustrate modeling, not default benchmarks for every system.

**Step 1 — Compute workload mix.** The combined rate of the two short API groups is 140 requests/second; exports are tracked separately because one report is not equivalent to a small read request. Within the short API portion, lookups account for 120/140, approximately 85.7%; order creation accounts for 14.3%.

**Step 2 — Estimate average CPU.**

- Lookup: 120 × 0.004 = 0.48 cores.
- Order creation: 20 × 0.018 = 0.36 cores.
- Report export: 1 × 0.7 = 0.70 cores.
- Total measured work: 0.48 + 0.36 + 0.70 = **1.54 cores**.

If lookup and order creation rates double while exports remain at one report/second, estimated CPU demand becomes 0.96 + 0.72 + 0.70 = **2.38 cores**. When translating this into configuration, add runtime, GC, background tasks, and headroom according to operational targets.

**Step 3 — Estimate average DB connections for order creation.**

20 order creations/second × 0.060 seconds connection hold time = **1.2 borrowed connections on average**. When order creation load doubles, the estimated average becomes 2.4. This result provides a sanity check on pool metrics; it is not enough to size the pool because bursts, p95/p99 hold times, and other groups sharing the pool must also be examined.

**Step 4 — Set dedicated limits for reports.** Reports have much higher CPU time and temporary memory than lookups. If too many reports are allowed to run concurrently, heap, direct buffers, or I/O may exhaust before overall CPU reaches its threshold. Set dedicated concurrency limits, input size limits, timeouts, and queuing policies for this group.

**Step 5 — Validate with mixed load.** The test should generate all three groups concurrently at their expected shares, then vary export rate, data size, and API rate independently to observe impact. Record throughput, per-group latency, CPU time, post-GC heap, allocation rate, borrowed connections, pool wait time, and queue depth.

## 7. Translating the Model into Measurement and Test Scenarios

A usable workload model must describe both everyday conditions and situations that can alter resource decisions.

| Scenario | How load is generated | Purpose |
|---|---|---|
| Baseline load | Typical rate and mix | Establish normal consumption |
| Peak load | Highest expected rate over a sustained interval | Verify sustained processing capacity |
| Burst | Rapid rate increase over a short duration | Check queues, pools, buffers, and recovery |
| Growth | Controlled step-wise load increases | Identify where degradation begins |
| Mix shift | Hold total rate constant while increasing heavy-group share | Test the impact of workload mix |
| Large payload | Increase input or output size | Evaluate heap, off-heap, network, and I/O |
| Soak / sustained load | Sustain load over a long enough duration | Detect leaks, backlog accumulation, and degradation over time |
| Recovery | Reduce load after a burst or after an external dependency recovers | Verify queue draining and resource reclamation |

For each scenario, specify:

1. Arrival rate over time and per-group shares.
2. Number of participating clients, workers, or partitions.
3. Data sizes and size distributions.
4. Timeouts, retries, concurrency limits, and overload behavior.
5. Run duration, warm-up phase, and termination criteria.
6. Resource, throughput, latency, and error metrics to collect.

In open-load tests, verify that the load generator actually sustains the configured generation rate. In closed-load tests, record concurrent client counts and client wait times. Do not compare results from the two types of tests as if they had the same load-generation conditions.

## 8. Practical Workflow for Building a Workload Model

You can apply the following workflow per service:

**1. Draw processing boundaries.** Identify where work enters, major steps, external dependencies, and completion criteria. For asynchronous flows, mark both message receipt and result acknowledgment.

**2. List units and work groups.** Start with primary business flows. Split groups when there are significant differences in cost, data size, resource hold duration, or SLOs.

**3. Define counting metrics.** Standardize how to count logical work, attempts, successes, failures, rejections, and backlogs. Use the same measurement boundary for metrics combined in calculations.

**4. Measure actual load.** Collect arrival rate, throughput, concurrency, mean and percentile latency, payloads, queue depth, retries, and group shares. Observe over time to identify peak hours, bursts, and mix shifts.

**5. Measure cost per unit.** Combine metrics, tracing, and profiling to measure CPU time, allocation, live memory, and hold times for threads, connections, sockets, and buffers. Tag data by work group while avoiding user IDs, request IDs, or high-cardinality values in metric labels.

**6. Build a quantitative model.** Compute per-group rates, average concurrency, CPU demand, and time-held resources. Document assumptions, units, measurement windows, and unattributed overhead.

**7. Test and calibrate.** Run baseline, peak, burst, mix-shift, and sustained-load scenarios. Compare forecasts against measurements. If discrepancies are large, re-examine work boundaries, grouping, input data, retries, and background costs.

**8. Translate into budgets and limits.** Use validated results to set headroom and limits for workers, pools, queues, payloads, and timeouts. Specify which thresholds trigger fail-fast rejection, backpressure, load shedding, or alerts.

## 9. Common Pitfalls

- **Counting only requests/second:** ignoring payloads, work mix, processing time, and concurrency.
- **Lumping light and heavy work together:** averages hide groups that put pressure on heap, CPU, or connection pools.
- **Confusing latency with CPU time:** I/O wait time does not mean the CPU is busy.
- **Using p95 instead of the mean in Little's Law:** distorts the estimate of average item count in the system.
- **Ignoring retries and rejections:** misses the actual load the runtime has to handle.
- **Using only closed-load tests for external APIs:** clients back off when responses slow down, causing tests to underestimate incoming load pressure.
- **Measuring only averages:** misses bursts, tail percentiles, backlogs, and long resource hold times.
- **Treating allocation rate as required heap capacity:** fails to distinguish short-lived objects from live memory.
- **Treating averages as limit configurations:** pools, threads, and sockets also require accounting for bursts, distributions, and headroom.

## 10. Pre-Budgeting Checklist

- [ ] Every critical business flow has a defined unit of work.
- [ ] Start boundaries, end boundaries, and work states are standardized.
- [ ] Light, heavy, batch, stream, and long-running work are grouped appropriately.
- [ ] Metrics exist for arrival rate, throughput, concurrency, latency, and data size.
- [ ] Group shares and workload-mix shift scenarios are documented.
- [ ] Open, closed, batch, or stream workload models match actual load sources.
- [ ] Costs for CPU, heap, off-heap, threads, sockets, files, connection pools, and relevant buffers are measured.
- [ ] Allocated resources are distinguished from retained/held resources.
- [ ] Calculations use consistent boundaries and units; assumptions are explicitly stated.
- [ ] The model has been cross-checked against baseline, peak, burst, and sustained load.
- [ ] Limits, timeouts, backpressure, or rejection behaviors are tailored to each work group.

When units of work and workload models are clearly defined, runtime metrics can be interpreted by root cause: which group's load increased, which resource each unit consumes more of, which resource is being held too long, and which limit will be hit first. This forms the foundation for evidence-based resource measurement and budgeting across CPU, memory, threads, connections, and other runtime resources.
