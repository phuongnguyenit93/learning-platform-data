# Relationship Between Concurrency, Throughput, and Service Time

## 1. Three Quantities Describing Processing Capacity

When an application receives many simultaneous requests, you need to know how much work is currently in progress, how many items the system finishes per unit time, and how long each item occupies a resource. These three quantities are closely tied together:

- **Concurrency:** the number of work items coexisting simultaneously within a defined boundary. You can measure in-flight requests in the system, running workers, borrowed connections, or queued tasks.
- **Throughput:** the number of work items completed per unit time, such as requests/second, messages/second, or transactions/second.
- **Service time:** the duration a resource is actually occupied serving one work item. Depending on measurement scope, this may be CPU processing time, connection hold duration, worker execution time, or database query execution time.

Distinguish service time from **response time**. Response time is the elapsed time from when the system receives work until it returns a result, which can include queue wait time, resource acquisition wait time, processing time, and waiting on dependencies. A request may only require 40 ms of actual processing yet take 500 ms to complete because it waited 460 ms.

| Quantity | Question answered | Example |
|---|---|---|
| Concurrency | How many items coexist or occupy resources at once? | 80 in-flight requests; 12 active connections |
| Throughput | How many items does the system finish per second? | 250 requests/second |
| Service time | How long does one item hold a resource? | One request holds a connection for 40 ms on average |
| Response time | How long does the caller wait for a result? | p95 response time is 320 ms |

Every measurement must bind to a specific scope. Concurrency across an entire API differs from concurrency inside a single thread pool. Application-level service time does not necessarily equal connection hold time or CPU time. Mixing measurement boundaries invalidates capacity calculations.

## 2. Little's Law: Work Count, Throughput, and Time in the System

Little's Law describes a steady-state system with the formula:

\[
L = \lambda W
\]

Where:

- \(L\) is the average number of work items inside the system, including waiting and actively served items.
- \(\lambda\) is average throughput, i.e., work items completed per unit time.
- \(W\) is the average time a work item spends in the system, from entering to leaving the measured boundary.

If measuring across an entire API, \(L\) is in-flight requests and \(W\) is average response time. If measuring a single queue, \(L\) is average queued tasks and \(W\) is average wait time in that queue. All three quantities must belong to the same measurement boundary.

For example, an API completes an average of 200 requests/second and each request spends an average of 0.5 seconds in the system. Average in-flight requests are:

\[
L = 200 \times 0.5 = 100\text{ requests}
\]

If response time rises to 1 second while throughput stays at 200 requests/second, average in-flight requests climb to 200. This does not mean system capacity increased; more requests may simply be waiting.

Little's Law applies to averages over a stable observation window, with ingress and egress flows measured consistently. Do not substitute a point-in-time queue snapshot or a brief load burst for steady-state averages.

## 3. Actively Served Concurrency vs. Waiting Concurrency

Total in-flight work usually consists of two parts:

1. **Actively served:** already holding a worker, connection, CPU, or corresponding resource.
2. **Waiting:** accepted but not yet granted the resource or not yet reached in the queue.

These two parts have different operational implications. Adding workers can raise actively served concurrency if downstream resources remain available. Increasing queue capacity only lets more waiting items accumulate; it does not increase how many items can finish per second.

For a resource type with average occupancy duration \(S\), the average number of busy resource units relates to throughput via:

\[
N_{active} = X S
\]

Where \(X\) is throughput and \(S\) is how long one work item holds that resource. This formula applies Little's Law to the service-time portion of the resource.

For example, if the system completes 300 requests/second and each holds a connection for an average of 30 ms, average borrowed connections are:

\[
N_{connection} = 300 \times 0.030 = 9
\]

The figure 9 is the average active count under those assumptions. The pool still needs room for variance, hold-time distribution, sudden concurrent surges, and other tasks sharing the pool. You cannot conclude max pool size should be exactly 9 from an average calculation alone.

If a request waits 200 ms for a connection before holding it for 30 ms, request response time increases by 200 ms, yet connection service time remains 30 ms. When sizing connection demand, use actual connection hold duration; when computing API-wide concurrency, use end-to-end response time.

## 4. Relationship Between Concurrency and Throughput

When resources have slack, increasing concurrency often lets the system utilize gaps while another work item waits on I/O or another resource. Multiple items make interleaved progress, so throughput climbs as concurrency rises.

This relationship holds only while the system has capacity left to serve more work. Once a resource hits its limit, throughput approaches a ceiling. Increasing concurrency past that point rapidly drives up queues and response time, while throughput grows minimally or stalls.

```mermaid
flowchart TD
    A[Concurrency increases] --> B{Resource capacity left?}
    B -->|Yes| C[More items served concurrently]
    C --> D[Throughput can rise]
    B -->|No| E[Resource saturated]
    E --> F[Queues and wait times rise]
    F --> G[Response time climbs; throughput nears ceiling]
```

You can picture the load curve in three zones:

- **Low-load zone:** low concurrency, idle resources. Increasing concurrency raises throughput nearly linearly while latency barely shifts.
- **Near-saturation zone:** primary resources start staying busy most of the time. Throughput may still climb, yet latency and queues become much more sensitive to load variance.
- **Overload zone:** demand exceeds serving capacity. Queues lengthen, timeouts and rejections rise; useful throughput may plateau or drop due to retries, context switching, GC, and cancelled work.

The transition point from near-saturation to overload is often called the *knee* of the performance curve. The operational goal is picking target concurrency and throughput with sufficient headroom ahead of this knee, guided by SLOs and real-world variance.

## 5. Service Time Dictates Resource Demand

The longer the service time, the longer each work item holds a resource. At the same throughput, longer hold times raise the number of resources that must stay active concurrently.

For example, an API completes 100 requests/second. If each holds a connection for 20 ms, average active demand is 2 connections. If connection hold duration grows to 100 ms, average active demand rises to 10 connections even though throughput is unchanged.

Service time can rise due to:

- Slow database queries, lock contention, or missing indexes.
- Slow responses from dependent HTTP services.
- CPU contention, CPU throttling, or increased computation.
- Prolonged garbage collection, high allocation rates, or memory pressure.
- Slow I/O, poorly sized buffers, or large payloads.
- Lock contention, blocked threads, or delayed CPU scheduling.
- Retries or repeated processing causing one request to consume extra work.

Service time does not always stay constant as concurrency climbs. CPU contention, cache misses, locks, and load on dependencies can cause service time to degrade with load. Therefore, do not measure service time at low load and treat it as an absolute constant to forecast very high load.

## 6. Estimating Capacity for Individual Resources

A request can consume multiple resources. Each resource has its own capacity, and the most constrained resource governs maximum path throughput.

For a resource with \(m\) parallel service units where each request uses the resource for an average duration \(D\), approximate resource utilization is:

\[
U = \frac{X D}{m}
\]

Where:

- \(U\) is resource utilization, ranging from 0 to 1 in an ideal model.
- \(X\) is request throughput.
- \(D\) is service demand: total time one request occupies a unit of the resource under consideration.
- \(m\) is the number of parallel service units, such as allocated cores or pool connections.

From this, ideal ceiling throughput at that resource's limit is:

\[
X_{max} \approx \frac{m}{D}
\]

This is a theoretical ceiling for that resource alone. Actual throughput also depends on other resources, coordination overhead, service-time distributions, downstream caps, and required headroom.

### 6.1. CPU

For CPU, \(D_{CPU}\) is CPU seconds consumed per request, not total request lifetime. If a request uses an average of 25 ms of CPU and the container has 4 effective cores, ideal CPU-bound ceiling is:

\[
X_{CPU,max} \approx \frac{4}{0.025} = 160\text{ requests/second}
\]

If a request takes 500 ms wall-clock time yet uses only 25 ms of CPU, never use 500 ms as CPU demand. The rest may be I/O or resource waits.

### 6.2. Thread Pools

In a thread pool with \(m\) workers, worker occupancy time per task is the pool's service demand. If a worker waits on synchronous I/O, that wait still occupies the worker and lowers pool capacity. A thread pool can saturate even when CPU is far from busy.

Adding workers can help if workers were waiting on I/O and dependencies have capacity to absorb more work. If the bottleneck is CPU or the database, adding workers merely increases contending items, thread stacks, and requests holding resources.

### 6.3. Connection Pools

For a connection pool with \(P\) connections, if each request holds a connection for an average of \(D_{conn}\) seconds:

\[
X_{conn,max} \approx \frac{P}{D_{conn}}
\]

Account for the total time connections are held within one request. If a request opens two connections concurrently or executes multiple sequential queries, service demand must reflect the corresponding occupancy time. Connections kept open while calling an unrelated API also increase demand on the pool.

### 6.4. Heap, Off-Heap, and Buffers

Memory lacks a simple throughput formula like workers or connections. Still, concurrency normally increases simultaneously live objects and buffers. If each request retains an average of 2 MB of data and 150 requests run concurrently, that data alone can occupy roughly 300 MB before counting object overhead, copies, caches, and shared memory.

Heap, direct buffers, native memory, and thread stacks must be tracked separately and checked against process/container memory limits. Raising concurrency can elevate heap occupancy, allocation rate, and GC pressure, which in turn lengthens service time and lowers throughput.

### 6.5. File Descriptors and Sockets

Concurrent requests can open files or sockets. Monitor open descriptor counts, connection counts, socket hold durations, and process limits. Long-lived sockets increase required connections even when request CPU demand is tiny. Descriptor caps or peer limits can become the throughput ceiling before CPU saturates.

## 7. Example Budget Calculation for an API

Suppose an API exhibits these measured traits under representative load:

- Each request uses an average of 25 ms of CPU.
- Each request holds a database connection for an average of 40 ms.
- Container is allocated 6 effective cores.
- Connection pool has 24 connections.
- Operations wants to keep primary resources below roughly 70% utilization under target load to preserve headroom.

Per-resource ceiling estimates:

| Resource | Capacity | Service demand per request | Ideal ceiling throughput |
|---|---:|---:|---:|
| CPU | 6 cores | 0.025 CPU seconds | 240 requests/second |
| Connection pool | 24 connections | 0.040 seconds | 600 requests/second |

CPU is the lower bound of the two resources examined. Targeting ~70% CPU utilization yields an initial target throughput of:

\[
X_{target} = 0.70 \times 240 = 168\text{ requests/second}
\]

At 168 requests/second, average demand across both resources is:

\[
N_{CPU-equivalent} = 168 \times 0.025 = 4.2\text{ cores}
\]

\[
N_{connection} = 168 \times 0.040 = 6.72\text{ connections}
\]

If API-wide average response time is 120 ms, average in-flight requests by Little's Law are:

\[
L = 168 \times 0.120 = 20.16\text{ requests}
\]

These three figures describe three distinct scopes: CPU-equivalent is CPU consumption, connection count is average active pool usage, and 20.16 is average requests across the entire API. You cannot substitute one number for another.

This is only a starting estimate. The database may impose a lower limit, service time may increase at higher load, and p95/p99 may violate SLOs before average utilization hits 70%. Validate with load tests and telemetry in a near-production environment.

## 8. Measuring Accurately to Compute Relationships

To compute and explain concurrency, throughput, and service time, collect metrics sharing the same boundaries and time intervals.

| Measurement group | Recommended metrics | Meaning |
|---|---|---|
| Traffic | Completed requests/messages, throughput by endpoint or task type | Work items finished per unit time |
| Concurrency | In-flight requests, active workers, active connections, running tasks | Work items existing or occupying resources simultaneously |
| Latency | Response time histogram, p50/p95/p99, timeouts | How long callers actually wait |
| Queue | Queue depth, oldest age, enqueue/dequeue rate, rejections | Waiting work and queue growth/drain speed |
| CPU | Process/container CPU, CPU time, throttling, run queue | CPU consumption and contention |
| JVM memory | Heap used/committed, allocation rate, GC pauses, post-GC live set | Allocation pressure and retained memory |
| Native/container memory | RSS, direct buffers, native memory, memory limit, OOM events | Total off-heap memory and container cap |
| Thread | Pool active/size/queue, thread states, blocked time | Worker occupancy and lock/I/O wait duration |
| Connection | Active/idle/pending, acquire latency, hold duration, timeouts | Demand and occupancy time for connections |
| I/O and sockets | I/O latency, descriptor count, socket count, network throughput | OS resource capacity and occupancy |

### 8.1. Measuring Service Time per Resource

A request should record enough timestamps to separate wait time from service time. For example:

1. Request arrives at ingress.
2. Request enters the queue.
3. Worker starts processing.
4. Connection is acquired.
5. Query starts and completes.
6. Connection is returned.
7. Response is sent.

From these checkpoints you can derive queue wait, connection acquire time, connection hold time, query duration, and total response time. Do not infer connection hold time from total response time if the request performs other work.

For CPU, measure CPU time per request or task group using a profiler or suitable observability tool. For thread pools, measure worker occupancy time and queue wait time. For buffers, track active bytes, hold duration, and allocation/release rates.

### 8.2. Using Histograms and Percentiles

Averages support general relationships, yet hide distribution tails. A few requests holding connections for several seconds can exhaust a pool even while average hold time looks low. Inspect histograms and p50/p95/p99 for response time, service time, and resource hold durations.

Percentiles across multiple stages cannot be added directly to yield end-to-end request percentiles. To understand slow requests, trace individual requests or analyze per-stage histograms on the same sample set.

### 8.3. Using Consistent Units and Time Intervals

If throughput is measured in requests/second, service time must convert to seconds/request. CPU demand must use CPU-seconds/request. Memory must standardize on bytes or MiB. When correlating metrics, use identical time windows and filter by matching endpoint, status, or task-type groups.

Measure throughput by successfully completed work, tracking errors, timeouts, rejections, and retries separately. Counting only incoming requests confuses intake rate with useful completion throughput.

## 9. Load Testing to Find the Saturation Point

Load testing reveals how throughput and latency change as concurrency or arrival rate increases. A practical workflow:

1. **Select a representative workload:** choose endpoints, payload sizes, read/write ratios, cache hits, dependencies, and data distributions close to production.
2. **Establish baseline:** measure at low load for baseline service time, CPU demand, connection hold time, and response time.
3. **Warm up the system:** let the JVM, JIT, caches, and pools stabilize before capturing primary metrics.
4. **Step load up incrementally:** raise concurrency or arrival rate in stages, holding each step long enough for queues and metrics to stabilize.
5. **Identify the knee:** spot where throughput flattens while latency, queues, or utilization climb sharply.
6. **Test target load and bursts:** confirm headroom and post-burst recovery.
7. **Repeat when varying a single factor:** e.g., adjust pool size, worker count, or timeouts to measure impact and new bounds.

### 9.1. Open vs. Closed Workload Models

In an **open workload**, the load generator sends requests at a scheduled arrival rate independent of system response time. This fits traffic from external users or upstream systems. If the system slows down, requests continue arriving and queues clearly expose accumulation risks.

In a **closed workload**, a fixed number of virtual clients submit the next request after the previous one completes, optionally with think time. As response time rises, submission rate naturally falls. This is useful for a fixed set of interactive users, yet can mask overload if substituted for a workload with an independent arrival rate.

For closed workloads, a common relation is:

\[
N = X(R + Z)
\]

Where \(N\) is active clients, \(X\) is throughput, \(R\) is response time, and \(Z\) is average think time. When think time is zero, the formula simplifies back to Little's Law for items in the system. Choose the load model matching the real behavior of the system under test.

### 9.2. Avoiding Single-Run Conclusions

The load generator itself can become a bottleneck if its CPU, network, or sockets hit limits. Overly warm caches, tiny test datasets, or short runs can yield overly optimistic numbers. Verify generator health, repeat runs, and archive configurations, versions, datasets, and run conditions for comparison.

Never report peak throughput alone. Report throughput achieved within acceptable latency and error thresholds, alongside utilization and queue metrics of related resources.

## 10. Choosing Concurrency Limits and Pool Sizes

Concurrency limits prevent a system from accepting more work than it can serve safely. Sizing limits combines:

- Target throughput and measured service demand per resource.
- Downstream capacity, such as databases or HTTP services.
- Response time SLOs, especially p95 and p99.
- Headroom for bursts, service-time variance, and background tasks.
- Memory budget for in-flight requests, thread stacks, buffers, and temporary objects.
- Overload rejection, backpressure, and business prioritization policies.

### 10.1. Computing Required Actively Served Concurrency

If target throughput is \(X\) and service time on a resource is \(S\), the average required busy resource units are:

\[
C_{active} = X S
\]

For example, a pool serving 150 requests/second where each request holds a worker for 80 ms requires on average:

\[
C_{active} = 150 \times 0.080 = 12\text{ workers}
\]

This is average busy occupancy, not a complete pool limit. Inspect service-time distributions, bursts, background tasks, blocked workers, and CPU/memory budgets before choosing final sizes.

### 10.2. Bounding Queues and Applying Backpressure

Finite queues cap waiting work and retained memory. When full, the system can fail fast, return an overload status code, slow producers, or persist tasks durably if business rules require it.

Overly large queues can hold requests past their deadlines, retain payloads, and inflate heap. Smaller queues surface overload earlier, though they demand explicit rejection handling. Choose queue capacity from wait-time budgets, drain speed, and memory per task—not arbitrary counts.

### 10.3. Separating Limits by Resource and Work Group

Thread pools, connection pools, and in-flight request caps serve different purposes. A request may hold a worker before needing a connection, then borrow a connection briefly. Sharing one cap across all stages can waste resources or allow one task group to starve another.

Bulkheads or dedicated pools isolate work groups with distinct traits, such as long report queries versus short lookup requests. Splitting pools must still respect overall resource budgets and downstream limits; splitting a pool does not create additional CPU or database connections.

## 11. Investigation Example: Raising Concurrency Without Raising Throughput

An API has 16 workers and holds steady at 180 requests/second. Operations raises workers to 32, yet throughput stays near 182 requests/second. Meanwhile, p95 response time jumps from 220 ms to 900 ms, requests waiting for connections climb, and application CPU sits at only 45%.

These observations suggest the bottleneck sits in the connection pool or database rather than CPU. Investigation sequence:

1. Compare throughput and latency across matching intervals before and after increasing workers.
2. Check active, idle, pending counts, and connection acquire latency on the pool.
3. Measure connection hold duration and database query duration.
4. Use traces to see whether requests hold workers while waiting to acquire connections or waiting on the database.
5. Inspect database load and limits before altering pool sizes.

If the connection pool is saturated, adding workers merely lets more requests queue for connections. Remediation may involve shortening connection hold time, optimizing queries, capping concurrency at the database call layer, or resizing the pool after confirming the database has spare capacity. The goal is improving throughput within acceptable latency bounds, not maximizing worker count.

## 12. Common Mistakes

- **Equating concurrency with throughput:** more active requests does not mean more completed requests.
- **Using response time in place of service time:** queue wait skews worker or connection demand estimates.
- **Using CPU utilization to claim the whole system has slack:** pools, threads, I/O, or downstreams may already be saturated.
- **Enlarging pools by intuition:** bigger pools can push overload to the database, raise memory usage, or increase context switching.
- **Looking only at averages:** tail latency and long hold times can exhaust pools even when averages look low.
- **Counting incoming requests instead of completed requests:** intake rate is not useful throughput.
- **Enlarging queues to hide latency:** big queues make work wait longer and retain more memory.
- **Extrapolating low-load service time:** contention and GC can increase service demand under high concurrency.
- **Ignoring errors and retries:** retries can inflate execution attempts and measured throughput without producing extra business outcomes.

## 13. Operational Principles

- Define the exact scope of every measurement: full request, queue, worker, connection, or single dependency.
- Apply Little's Law to link average work count, throughput, and time within the same scope.
- Measure service demand per resource; separate CPU time, wall-clock time, wait time, and resource hold time.
- Raise concurrency only when resources and dependencies have capacity to serve more work.
- Locate the knee via load tests and set targets with SLO headroom.
- Track completion throughput, latency percentiles, queue age, active/pending pools, CPU, memory, and errors together.
- Cap concurrency and queues; apply backpressure or fail-fast rejection near overload.
- Validate every change under comparable workloads and measurement conditions.

Understanding the relationship between concurrency, throughput, and service time helps determine how much work to admit concurrently, how much capacity to provision, and when a system begins to saturate. When quantities are measured within consistent scopes, operators can distinguish useful load growth from queued buildup, pinpoint bottlenecks, and set sound runtime resource budgets.
