# Distinguishing Steady, Burst, and Sustained Loads

In runtime resource management, knowing the average requests per second is not enough to decide how much CPU, heap, off-heap memory, threads, sockets, or database connections are needed. Two systems with the same average throughput can require vastly different resource budgets if one receives requests steadily while the other receives requests in large bursts or must sustain high load for many hours.

This lesson belongs to module **RUNTIME_RESOURCE_MANAGEMENT**, focusing on measuring CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; controlling allocation and reclamation lifecycles; setting timeouts and load limits; and monitoring JVM/container metrics to diagnose bottlenecks or leaks. Distinguishing these three load patterns is the first step toward building budgets aligned with how the application is actually used.

## 1. Reading Load by Level, Volatility, and Duration

A service's load can be described with three questions:

1. **Level:** How much work arrives per unit time? For example: 300 requests/second, 2,000 messages/second, or 40 concurrent tasks.
2. **Volatility:** Is the arrival rate steady or does it change abruptly? A service may routinely receive 300 requests/second yet occasionally spike to 1,500 requests/second.
3. **Duration:** How long does that load level last? A 20-second high-load burst creates different risks than a similar load sustained for 4 hours.

These three questions complement each other. Steady load is about uniformity; burst load is about rapid change; sustained load is about duration. Therefore, they are not three mutually exclusive categories. A system can experience steady load for many hours, or encounter repeated bursts throughout an entire session.

When measuring load, track at a minimum:

- **Throughput:** number of requests, messages, or tasks completed per second.
- **Arrival rate:** number of new work items entering the system per second. Arrival rate can exceed completion throughput while queues are growing.
- **Concurrency:** number of work items currently being processed or waiting for resources simultaneously.
- **Latency:** time it takes a work item to traverse the system.
- **Duration and load shape:** how quickly load ramps up, how it decays, and whether it repeats.

Do not rely on averages alone. An average of 300 requests/second can conceal periods of nearly zero traffic interspersed with spikes into thousands of requests/second. View time series across windows short enough to expose peaks while keeping longer windows to assess trends.

## 2. Three Load Patterns and How to Recognize Them

| Characteristic | Steady load | Burst load | Sustained load |
|---|---|---|---|
| Shape | Arrival rate and concurrency fluctuate within a relatively narrow band | Arrival rate or concurrent work items rise sharply over a short interval | A load level is maintained over an extended period |
| Example | Internal API receiving around 300 requests/second during business hours | Ticket sale launch jumping traffic from 300 to 1,500 requests/second in tens of seconds | Workers continuously draining a large queue for many hours |
| Primary risk | Under-provisioned capacity or waste from over-allocation | Rapid queue growth, timeouts, pool exhaustion before autoscaling reacts | Memory accumulation, prolonged GC, resource leaks, throttling, or performance degradation |
| How to test | Steady-state load testing and long-term utilization measurement | Spike, step, and post-peak recovery testing | Soak testing, trend monitoring, and post-GC resource tracking |
| How to control | Budget for operational capacity and maintain appropriate headroom | Rate limiting, bounded queues, backpressure, load shedding, and headroom-aware scaling | Resource lifecycle management, timeouts, pool limits, leak monitoring, and capacity planning |

### 2.1. Steady Load

Steady load has a relatively uniform arrival rate and concurrency over the observation interval. That does not mean all requests are identical or the chart is completely flat; load still exhibits natural fluctuations by user, processing duration, and request type.

For example, an API receives roughly 300 requests/second for 30 minutes. CPU fluctuates slightly around one level, active thread and connection counts do not climb continuously, queues show no upward trend, and p95 latency stays within service objectives. This is a good baseline for measuring resource cost per unit of work.

With steady load, the key question is: can the system sustain this throughput while meeting SLOs? If CPU is perpetually near its limit, latency climbs when traffic nudges upward, or pools frequently fill up, the system lacks headroom. Conversely, if CPU and memory are consistently low while allocated resources are huge, the budget may be over-provisioned.

### 2.2. Burst Load

Burst load occurs when arrival rate or concurrency jumps rapidly over a short time. Causes include marketing campaigns, flash sales, scheduled batch triggers, synchronized retries after an outage, or many clients reconnecting simultaneously after network recovery.

For example, an API normally receives 300 requests/second but surges to 1,500 requests/second for 30 seconds. Processing capacity does not scale instantaneously with arrival rate. Excess requests pile up in queues, occupy memory, hold threads, or wait on connection pools. When wait times exceed timeouts, client retries can generate additional load and worsen the situation.

Even a short peak can cause an incident if queues are unbounded or each request retains substantial resources. Thus, measure peak height, ramp rate, peak duration, and recovery speed. Knowing only peak requests/second is not enough.

### 2.3. Sustained Load

Sustained load is load maintained long enough to expose cumulative issues. Load may be continuously high, or moderate without idle gaps for the system to recover.

For example, a group of workers processes a queue continuously for 8 hours. During the first 10 minutes, throughput and latency look great. After several hours, post-GC heap trends steadily upward, open socket counts grow, connection pools have long-held connections, or processing times climb. These are signals to investigate in sustained-load tests.

Sustained load is particularly effective at revealing:

- **Memory leaks:** objects no longer needed remain referenced, causing post-GC live heap to grow over time.
- **Resource leaks:** files, sockets, connections, or buffers are not released promptly.
- **GC degradation:** high allocation rates or large live object sets cause frequent GC and longer pauses.
- **Operational limits:** CPU throttled by container quotas, pools hitting caps, or external dependencies slowing down.
- **Queue accumulation:** average arrival rate matching or exceeding processing rate over long intervals prevents backlogs from draining.

A system can face sustained load and bursts at the same time. In that case, evaluate both its ability to sustain baseline load and its ability to absorb individual peaks.

## 3. Why the Same Throughput Consumes Different Resources

Runtime resources are governed by active work count, processing cost per item, and how long items hold resources. At the same 300 requests/second, an API serving cached responses may use little CPU and few connections; an API calling multiple external services, holding large buffers, and processing images can require far more CPU, memory, and sockets.

### CPU

CPU mainly reflects computational work and work that resumes execution once I/O completes. When load rises quickly, CPU can hit its limit before new instances become ready. If CPU usage stays high, latency usually rises as requests wait to be scheduled or processed.

In containers, examine both CPU usage and CPU throttling. A container can be throttled by its quota even when the physical host has idle CPU. Looking only at host CPU utilization can miss the application's actual constraint.

### Heap and Off-Heap

In-flight requests can hold objects, strings, payloads, intermediate results, and cache references. As concurrency rises, concurrent live memory typically rises with it. Sustained load can also expose leaks or unbounded cache growth.

Distinguish between:

- **Allocated/used heap:** JVM heap memory currently in use or committed.
- **Post-GC live heap:** objects still retained after GC reclaims unreferenced objects.
- **Allocation rate:** speed of creating new objects; high allocation does not automatically imply a leak.
- **Off-heap/direct memory:** buffers and memory regions outside the heap that may not appear fully in heap charts.
- **Container memory:** also includes native memory, thread stacks, libraries, and other off-heap areas.

If heap looks stable while container memory climbs, check direct buffers, native memory, thread stacks, and off-heap components. Do not infer a heap leak solely from rising container memory.

### Threads, Pools, and Queues

Threads held while waiting on I/O, locks, or connections still consume stack memory and scheduling overhead. If thread counts grow without bound, the system can spend excessive memory and CPU managing threads instead of doing useful work.

Connection pools cap concurrent connections. When a pool is full, requests must wait for a connection. Arbitrarily increasing pool size can shift load onto the database or downstream service and trigger a bottleneck there. Size limits based on the capacity of both ends of the connection.

Queues help absorb brief mismatches between arrival rate and processing rate, but queues do not create additional capacity. Unbounded queues can turn a short spike into a memory incident and prolonged latency.

### Files, Sockets, and Buffers

Each connection or I/O operation can hold file descriptors, sockets, buffers, and associated state. Bursts can rapidly drive up concurrent connections; sustained load can expose improper closing of streams, sockets, or files. Track open counts, active counts, hold durations, and OS/container limit errors.

## 4. What to Measure to Properly Distinguish Load

Align application, JVM, and container metrics on the same timeline. When latency increases, comparing arrival rate, concurrency, queue depth, CPU, GC, and pools helps determine whether requests are actively consuming resources or waiting on a constrained resource.

| Measurement group | Metrics to track | Question to answer |
|---|---|---|
| Traffic | Arrival rate, throughput, requests by type, error rate | Did input load rise or did processing capacity drop? |
| Latency | p50, p95, p99, timeouts | How severely are users affected? Is the distribution tail worsening? |
| Concurrency and queues | In-flight requests, queue depth, queue wait time | Is work being processed or waiting? Is the backlog growing steadily? |
| CPU | CPU usage, runnable threads, throttling | Is the CPU genuinely busy or is the container quota-throttled? |
| JVM memory | Heap used/committed/max, post-GC live level, allocation rate, GC pauses | Is memory rising due to temporary allocation, live object set, or a leak? |
| Off-heap/container | Direct memory, native memory if available, container memory | Is off-heap consumption growing? |
| Threads | Total threads, runnable/blocked/waiting states, thread pool active/queue | Are threads busy, locked, or waiting? |
| Connections and I/O | Pool active/idle/pending, sockets, file descriptors, connection hold time | Are pools or OS limits being reached? |

Several principles for reading metrics:

- Look at p95 and p99 alongside p50. Stable p50 with rising p99 often indicates that a subset of requests is waiting on queues, pools, or dependencies.
- Compare arrival rate against completion rate. If arrival rate exceeds processing rate over an interval, the backlog will grow.
- Watch post-GC trends. Rising heap used during increasing load can be normal; a steadily rising post-GC live baseline across multiple cycles is a signal worth investigating.
- Distinguish busy CPU from waiting threads. Low CPU paired with high latency may point to locks, pools, network, or slow dependencies.
- Tag metrics per instance/container and per request type. Cluster-wide averages can hide a hot instance or a single expensive endpoint.

## 5. Building Resource Budgets from Load Profiles

A resource budget should start from SLOs and load profiles, then be validated by testing on a configuration close to production. The calculations below assist with initial estimation; they do not replace measurement because request cost, GC, I/O, and dependencies can shift with data and concurrency.

### Step 1: Describe Load Scenarios

Document baseline load, expected peak, peak duration, sustained load, and recovery rate. For each scenario, specify request types, payloads, cache hit rates, called dependencies, and latency/error SLOs.

Example load profile:

| Scenario | Arrival rate | Duration | Observation objective |
|---|---:|---:|---|
| Baseline load | 400 requests/second | 30 minutes | Steady capacity and headroom |
| Burst | 900 requests/second | 2 minutes | Queues, p99, timeouts, and recovery capability |
| Sustained load | 400 requests/second | 6 hours | Post-GC heap, off-heap, pools, and resource trends |

These numbers are illustrative examples. Replace them with actual traffic or evidence-based forecasts for the service.

### Step 2: Measure Processing Cost of One Request

Use profiling or metrics under representative load to estimate CPU time, allocation, memory held during processing, dependency call counts, and connection hold time. Separate by request type because a cache-reading endpoint and a data-aggregating endpoint can have drastically different costs.

Measure multiple times and use appropriate distributions or representative values. A single average can overlook heavy requests, large payloads, or rare but resource-intensive branches.

### Step 3: Estimate CPU Demand

Estimate CPU cores needed for application work using:

**CPU cores needed for work ≈ requests/second × CPU seconds/request**

For example, if the system receives 400 requests/second and each request consumes an average of 0.012 CPU seconds:

**400 × 0.012 = 4.8 CPU cores**

If you choose a target utilization of 65% to leave room for fluctuations and background work, initial planned capacity is:

**4.8 / 0.65 ≈ 7.4 vCPU**

This is an estimate for baseline load under the measured assumptions. You still need to check bursts, GC, background tasks, CPU quota limits, and actual scaling efficiency as instance counts grow. Do not treat 65% as a mandatory threshold for every service; target utilization must match SLOs and scaling behavior.

### Step 4: Estimate Concurrency and Memory for Active Requests

Little's Law for a steady-state system gives the relationship:

**Average items in system ≈ arrival rate × average time in system**

If the system receives 400 requests/second and average processing time is 0.08 seconds:

**Average concurrency ≈ 400 × 0.08 = 32 requests**

When load spikes to 900 requests/second and latency rises to 0.12 seconds, concurrency can reach roughly:

**900 × 0.12 = 108 requests**

If each active request holds an average of 256 KiB of temporary memory, memory tied to active requests increases from roughly 8 MiB to roughly 27 MiB. The actual figure can be higher if requests hold large payloads, buffers, objects, or response data; or lower if most state lives off-heap.

Little's Law describes averages in steady state. During spikes or growing queues, measure concurrency and queue depth directly rather than treating this calculation as a peak bound.

### Step 5: Compute the Overall Memory Budget

You can decompose a memory budget into:

**Required memory ≈ baseline memory + concurrent request memory + caches + buffers/off-heap + native memory and thread stacks + headroom**

Check this budget against container limits, JVM heap settings, and direct memory limits. Ensure room for GC and load variance. Do not set heap equal to the entire container memory limit because the JVM and OS still need off-heap space.

Monitor heap and container memory separately. If heap appears stable while container memory approaches its limit, look for native/off-heap consumption or thread stacks. If post-GC heap rises steadily during a soak test, inspect retained objects, caches, and reference lifecycles.

### Step 6: Set Limits for Threads, Connections, and Files/Sockets

Size thread pools, connection pools, and queues based on expected concurrency and dependency limits. Account for background tasks and other call paths sharing the same dependency.

Pools that are too small cause waiting; pools that are too large can overload the database or downstream service. Measure connection wait times, active/pending connections, connection hold times, and dependency throughput. Set timeouts for connection acquisition and individual I/O calls so resources are not held indefinitely.

For files and sockets, determine maximum concurrent open counts, lifetimes, container/OS limits, and release paths. Ensure resources close reliably even when exceptions or timeouts occur.

### Step 7: Choose Headroom and Validate

Headroom is remaining capacity reserved to absorb variance, GC, background tasks, skew across instances, and scaling lag. Choose headroom based on peak scenarios and SLOs; do not apply a fixed percentage without testing.

After drafting the budget, run tests on a configuration close to production. When scaling instance count, check both total capacity and shared limits such as databases, brokers, networks, or quotas. Adding instances will not help if the bottleneck sits in a dependency that does not scale proportionally.

## 6. Designing Tests for Each Load Pattern

A solid test suite requires multiple load shapes, because a load test holding one steady requests/second rate cannot prove a system survives spikes or runs stably for hours.

| Test type | How load is generated | What to verify |
|---|---|---|
| Baseline | Run low load or no load | Baseline resource usage, cache warm-up, initial threads and pools |
| Steady-state | Ramp to a target level and hold steady | Throughput, latency, errors, CPU, GC, and headroom |
| Ramp | Increase load in steps or continuously | Onset of saturation and capacity ceiling |
| Spike | Jump rapidly to a high level then drop | Peak absorption, queues, timeouts, and recovery |
| Soak | Hold representative load for many hours | Leaks, memory trends, pools, sockets, and performance degradation |
| Recovery | Drop load after a spike or soak | Whether backlog drains and resources return to normal |

In a spike test, do not just record the moment load peaks. Measure when the system begins to slow down, when queues peak, and how long it takes to return to normal. In a soak test, log post-GC live heap, direct memory, thread counts, sockets, and connections over time. A steadily climbing trend chart tells you far more than a single snapshot.

Tests must use realistic data and request ratios. Sending traffic only to one lightweight endpoint will not represent endpoints with database queries, large payloads, or multiple service calls.

## 7. Controlling Load by Scenario Characteristics

### For Steady Load

- Set target capacity based on SLOs and steady-state test results.
- Keep enough headroom for normal variance, GC, and background tasks.
- Track trends in CPU, latency, queues, and pools to spot saturation early.
- Optimize high-CPU or high-allocation code paths before adding resources.

### For Burst Load

- Use rate limiting or admission control to cap accepted work.
- Bound queue sizes; reject or fail in a controlled way when intake capacity is exceeded.
- Apply backpressure so upstream components slow down when downstream components cannot keep up.
- Use load shedding for lower-priority work when protecting core flows.
- Design autoscaling with startup and warm-up time in mind; autoscaling cannot replace immediate load limits.
- Configure bounded retries with backoff and jitter. Synchronized retries can amplify a spike.
- Set timeouts aligned with the request time budget and each dependency to avoid holding threads, sockets, or connections too long.

### For Sustained Load

- Run soak tests and inspect resource trends across multiple GC cycles.
- Ensure files, streams, sockets, connections, and buffers are released according to proper lifecycles.
- Cap caches, pools, queues, and concurrent task counts.
- Monitor CPU throttling, GC pauses, allocation rates, and dependency wait times.
- Check whether horizontal scaling increases load on shared databases, brokers, or services beyond their capacity.
- Alert on sustained upward trends, not merely instantaneous thresholds.

## 8. Reading Scenarios to Locate Bottlenecks

**Scenario A: Load rises, CPU rises, latency rises, queue grows.**  
This may indicate CPU saturation or processing capacity falling behind arrival rate. Check CPU usage, throttling, runnable threads, and CPU time per endpoint. If CPU is saturated, optimize processing, limit load, or add appropriate capacity.

**Scenario B: Latency rises while CPU stays low.**  
Requests may be waiting on connection pools, locks, network, or dependencies. Check pool pending counts, connection acquisition time, threads in waiting/blocked state, and downstream service latency. Adding CPU usually does not fix this type of bottleneck.

**Scenario C: Heap climbs during a spike then drops after GC.**  
This may be temporary allocation from many concurrent requests. Check post-GC live heap and whether peaks stay within container limits. If heap does not drop sufficiently or the post-GC baseline rises over multiple cycles, investigate retained objects and caches.

**Scenario D: Heap is stable while container memory rises over time.**  
Check direct buffers, native memory, thread stacks, native libraries, and off-heap regions. Heap metrics alone cannot explain total container memory.

**Scenario E: Connections or file descriptors rise continuously during a soak test.**  
Inspect where resources are opened and closed, exception paths, timeouts, and pool return logic. Verify resources are released even when requests fail or are cancelled.

**Scenario F: The spike ends yet latency stays high.**  
Backlogs may still be draining, retries may still be generating load, or dependencies may still be overloaded. Measure queue depth, arrival rate versus completion rate, and backlog drain time. Do not treat falling ingress traffic as proof that the system has recovered.

## 9. Example: Estimating the Impact of a Spike

Suppose a service can process up to 650 requests/second under current conditions. For 2 minutes, traffic jumps to 900 requests/second. Without timely rate limiting or scaling, incoming work exceeds capacity by approximately:

**(900 − 650) × 120 = 30,000 requests**

This is the estimated backlog if processing capacity stays constant and all requests are accepted. Queues need enough memory to hold the work, though simply enlarging the queue does not solve the capacity deficit.

When traffic drops back to 400 requests/second and capacity remains 650 requests/second, spare capacity to drain the backlog is 250 requests/second. Ideal drain time is roughly:

**30,000 / (650 − 400) = 120 seconds**

Actual drain time can be longer because queued requests may expire, processing costs may shift, retries keep arriving, or dependencies remain degraded. This example shows how a 2-minute spike can create effects lasting several minutes after traffic subsides.

To protect the service, cap acceptance rates, bound queues, and prioritize critical work. If work cannot finish within a useful deadline, controlled fail-fast rejection is usually better than holding requests in a queue too long only to return timeouts.

## 10. Practical Workflow for Budgeting

1. Collect real traffic data and characterize baseline load, peaks, peak duration, sustained load, and recurring cycles.
2. Define SLOs for latency, error rate, and recovery time.
3. Measure CPU time, allocation, per-request retained memory, concurrency, and resource hold times by work type.
4. Estimate CPU, memory, threads, connections, files/sockets, and queue capacity.
5. Reconcile estimates against JVM, container, OS, and dependency limits.
6. Run steady-state, ramp, spike, soak, and recovery tests on a representative configuration.
7. Tune limits, timeouts, pools, queues, and headroom based on measurements.
8. Operationalize metrics and alerts; revisit budgets whenever traffic, payloads, code, or dependencies change.

When reviewing a resource budget, always ask: what load level is supported, for how long, at what SLO, and how quickly does the system recover after exceeding normal levels? Answers must rest on metrics from the application, JVM, container, and dependencies. Distinguishing steady, burst, and sustained loads lets you pick the right tests, place limits in the right places, and keep a short traffic surge from turning into a prolonged resource outage.
