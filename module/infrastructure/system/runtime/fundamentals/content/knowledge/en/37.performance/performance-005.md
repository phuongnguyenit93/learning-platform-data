# Identifying Bottlenecks in CPU, Memory, I/O, Locks, or Queues

When a program is slow, the first instinct is often to check CPU or RAM. However, the utilization of a single resource alone is insufficient to pinpoint the root cause. High CPU may represent legitimate computational load; low CPU can still accompany high latency if threads are waiting on I/O, locks, or worker slots. Plenty of memory may remain available yet allocations can still be slow due to GC, paging, or allocator contention. A disk may show low throughput yet high queue wait; queues can grow even when no individual operation looks abnormal.

A **bottleneck** is the component or limit governing the system's processing capability under the workload and timeframe under examination. It can lie in CPU, memory, I/O, locks, queues, connection pools, external dependencies, or resource policies. To locate the true bottleneck, measure completion time, throughput, utilization, saturation, and wait time; then test hypotheses through a controlled change.

This lesson belongs to the **Performance** chapter of **RUNTIME_FUNDAMENTALS**. Runtime here means program and software runtime in general, independent of a specific programming language. The principles apply to processes, services, workers, background jobs, native applications, managed runtimes, containers, and VMs; specific tool names depend on the operating system and platform.

## 1. What is a bottleneck?

A system has multiple components processing sequentially or in parallel. Overall system speed is constrained by the component unable to sustain the rate demanded by the rest.

For example, a request passes through:

1. Receiving data from the network.
2. Enqueueing the request.
3. Waiting for a worker.
4. Parsing and CPU processing.
5. Reading/writing data.
6. Waiting for the database.
7. Serializing the response and sending it to the client.

Slow requests can stem from any step, or from interactions across steps. Adding CPU capacity will not help if requests spend most of their time waiting on the database; adding workers will not help if all workers wait on the same lock.

### 1.1. Bottlenecks depend on the workload

A service may be CPU-bound when running large reports, database-bound when serving queries, and network-bound when transferring files. The bottleneck also shifts over time: a system may have ample capacity at low load yet saturate during burst traffic.

Therefore, never label a component as a permanent bottleneck from a single measurement.

### 1.2. Bottlenecks and symptoms

| Symptom | Possible causes |
| --- | --- |
| Latency increases | CPU saturation, lock wait, I/O, queueing, or slow dependency |
| Throughput stalls despite adding workers | Shared lock, downstream limit, CPU quota, or contention |
| High CPU | Real computation, busy loops, retry loops, GC, or spin locks |
| Low CPU yet slow requests | I/O wait, lock wait, queue wait, throttling, or dependency |
| Growing memory | Live data, cache, leak, queue, buffers, or native allocations |
| Low disk throughput yet high latency | I/O queue, random access, throttling, or storage backend |
| Queue grows continuously | Arrival rate exceeds service rate or workers are blocked |

Symptoms generate hypotheses; measurements and controlled experiments confirm them.

## 2. Four signals to observe together

A useful approach is monitoring four signal groups:

- **Latency:** how long an operation takes, typically inspecting the median and high percentiles such as p95/p99.
- **Throughput:** number of operations completed per unit of time.
- **Utilization:** how much of a resource is currently used.
- **Saturation:** how much work must wait because a resource cannot keep up.

Error rate must also be tracked because when overloaded, requests may time out, get rejected, or fail before latency is fully recorded.

### 2.1. Utilization is not saturation

90% CPU utilization indicates the CPU is busy most of the time. It does not by itself tell you whether work is waiting long. If throughput meets goals and queues are not growing, high utilization may simply mean efficiency.

Conversely, low CPU utilization does not rule out saturation in another resource such as a connection pool, disk queue, lock, or worker pool.

### 2.2. Percentiles matter more than averages alone

Average latency can hide a subset of very slow requests. For example, most requests finish quickly while some get held up by locks or GC pauses; p99 can rise sharply while the average barely moves.

When analyzing, check:

- Median/p50 to understand typical requests.
- p95 and p99 to see tail latency.
- Maximum along with outliers to catch rare incidents.
- Distributions broken down by route, tenant, payload size, and operation type.

Do not compare percentiles if measurement windows, sampling, or populations differ without documenting it.

## 3. Bottleneck investigation workflow

A repeatable investigation workflow:

1. Identify the symptom and violated goal: latency, throughput, error rate, or cost.
2. Select a representative workload and time window.
3. Record a baseline before making changes.
4. Map the operation path and its dependencies.
5. Measure CPU, memory, I/O, locks, and queues over the same time window.
6. Locate where waiting time or saturation rises.
7. Form a testable hypothesis.
8. Change one variable in a controlled environment.
9. Compare results against the baseline.
10. Keep the change only when performance improves while correctness and stability remain intact.

### 3.1. Ask testable questions

Good hypotheses describe a specific relationship:

- "p99 increases because workers wait on Lock X" can be tested via lock wait duration and owner stacks.
- "Requests are slow due to disk queuing" can be tested via I/O latency, queue depth, and device utilization.
- "Throughput is capped by CPU quota" can be tested via throttled time and runnable delay.
- "Queues grow because the database pool runs out of slots" can be tested via pool wait and connection utilization.

The hypothesis "the application needs more optimization" is too broad to guide useful measurement.

### 3.2. Measure before optimizing

Record concurrently:

- Artifact, runtime, and configuration versions.
- Instance, worker, and concurrency counts.
- Workload, input size, and request mix.
- Latency distribution and throughput.
- Resource utilization and saturation.
- Errors, retries, timeouts, and queue depth.

Without equivalent conditions, it is hard to tell whether a change actually produced the improvement.

## 4. Finding bottlenecks in CPU

A CPU bottleneck occurs when the workload requires more processing time than CPU capacity can supply within latency/throughput goals.

Common signs:

- Sustained high CPU utilization.
- Rising run queue or runnable delay.
- Throughput plateaus despite more incoming requests.
- Latency grows with load.
- CPU quota throttling or host CPU contention.
- Profiles show a few call paths consuming most CPU time.

### 4.1. Put CPU utilization in context

100% CPU on a single core may simply be one saturated single-threaded worker while other cores sit idle. 40% total CPU on a multicore host can still hide one maxed-out core or worker.

Inspect by:

- Process and thread.
- Core/CPU and NUMA node if relevant.
- Container/VM quota.
- Host and co-located workloads.
- Time window and burst patterns.

### 4.2. Run queue and runnable delay

The run queue shows how many runnable threads/processes are waiting for CPU. High runnable delay suggests CPU contention, quota throttling, or scheduling policy constraints.

Distinguish:

- Runnable thread: ready to run but waiting for CPU.
- Blocked thread: waiting on a lock, I/O, or other condition.
- Running thread: actively executing on CPU.

Adding workers when CPU is already saturated can increase the run queue and context switching, worsening latency.

### 4.3. CPU throttling and quotas

Containers or VMs can be capped by CPU time limits. Once the quota for a period is exhausted, the workload is throttled even when runnable tasks remain.

Useful metrics:

- CPU usage.
- Throttled periods/time.
- CPU quota and weight.
- Run queue/runnable delay.
- Host CPU contention.

If throttling is high, inspect container and ancestor group limits before concluding the application needs instruction-level optimization.

### 4.4. CPU profiling

A CPU profiler or sampling profiler helps locate CPU-consuming call paths:

- Hot functions or hot loops.
- Serialization/deserialization.
- Compression/cryptography.
- Parsing or validation.
- Garbage collection.
- Retry or polling loops.
- Context switching and scheduler overhead.

A sampling profile is a statistical estimate; it is useful for locating hot regions but does not necessarily count every invocation or instruction precisely.

### 4.5. High CPU is not always a problem

High CPU can be desirable if throughput meets goals, tail latency is stable, and adequate headroom remains. Optimizing purely to lower CPU utilization may increase memory, I/O, or complexity without improving user outcomes.

## 5. Finding bottlenecks in memory

A memory bottleneck can appear when a process needs to allocate, access, or retain more data than the memory subsystem can serve smoothly.

Common forms:

- High allocation rate.
- Continuously growing live heap or working set.
- Frequent garbage collection or long pauses.
- Native memory growth outside the heap.
- Memory fragmentation.
- Paging/swap or rising page faults.
- Limited memory bandwidth or NUMA locality.
- Container memory pressure or OOMs.

### 5.1. Distinguish memory metrics

| Metric | General meaning |
| --- | --- |
| Virtual size | Virtual address space mapped/reserved by the process |
| RSS | Pages currently resident in RAM per OS accounting |
| Working set | Set of pages actively used per tool definition |
| Heap used | Heap portion considered used by the allocator/runtime |
| Heap committed | Heap region committed/allocated to the runtime |
| Native memory | Memory allocated outside the managed heap |
| Container charge | Memory charged to the cgroup/container per platform semantics |
| Host available | Free capacity remaining on the host |

Metrics may double-count shared pages or account for caches differently. Do not add them mechanically.

### 5.2. Allocation rate vs. live set

A high allocation rate can stress the allocator or GC without proving a memory leak. A workload may create many temporary objects that are reclaimed quickly.

A live set growing over time may suggest object retention, unbounded caches, or growing backlogs. Inspect snapshots over time, object ownership, and workloads.

### 5.3. GC pauses and memory pressure

If the runtime has GC, distinguish:

- Total GC cycle duration.
- Stop-the-world pauses.
- Concurrent phases.
- Allocation rate.
- Heap before/after collection.
- Promotion and pinned objects.

A long GC cycle does not mean the application was paused for the entire cycle. Without GC, inspect the allocator, reference counting, manual lifetimes, or the runtime's actual memory management mechanism.

### 5.4. Paging and page faults

Page faults can be normal on first page access. Hard faults or swap-ins requiring storage reads can spike latency sharply.

When suspecting paging:

- Monitor page fault rates and swap activity.
- Check host/container memory pressure.
- Check whether the working set is being reclaimed/shrunk.
- Correlate I/O latency over the same period.
- Inspect memory mappings and cache behavior.

### 5.5. Memory bandwidth and locality

A workload may not lack RAM capacity yet still be bounded by data transfer speed between CPU and memory. Non-sequential access, high cache misses, or remote NUMA accesses can reduce throughput.

This differs from memory capacity. Profilers or hardware counters are needed to identify it.

## 6. Finding bottlenecks in I/O

I/O spans disks, filesystems, networks, devices, and external services. Threads can spend most of their time waiting on I/O even while CPU utilization stays low.

Signs:

- Rising I/O latency.
- Rising queue depth.
- Capped throughput.
- Requests waiting on reads/writes or dependency responses.
- Low CPU alongside high request latency.
- Retries and timeouts rising with load.

### 6.1. Disk and filesystem

Key metrics to inspect:

- Read/write latency.
- IOPS and throughput.
- Queue depth.
- Device utilization.
- Cache hit/miss.
- Random/sequential access patterns.
- Filesystem free bytes and inodes.
- I/O throttling.

100% disk utilization does not mean every workload suffers equally; inspect latency and queue depth. Conversely, a device with low average utilization can still experience latency spikes from backend behavior or bursts.

### 6.2. Network I/O

Network bottlenecks can stem from:

- Saturated bandwidth.
- Packet loss or retransmissions.
- High RTT.
- DNS lookups.
- TLS handshakes.
- Connection pools or socket backlogs.
- Proxies/load balancers.
- Slow processing on the remote server.

Distinguish data transfer time from remote dependency processing time. A request waiting long for a response does not mean the client's NIC is saturated.

### 6.3. I/O queues and concurrency

Increasing concurrent requests can lengthen I/O queues. Once a backend is saturated, adding concurrency usually increases latency while throughput barely changes.

Bounding concurrency, batching, or caching can ease pressure, though impacts on freshness, memory, and tail latency must be measured.

### 6.4. Synchronous vs. asynchronous I/O

Synchronous I/O typically holds a thread while waiting. Asynchronous I/O can free the thread for other work, but it does not speed up the backend or expand its capacity infinitely.

If many async tasks wait on one database, the bottleneck remains the database or pool. Async changes thread usage, not underlying resource limits.

## 7. Finding bottlenecks in locks and synchronization

A lock bottleneck appears when multiple threads need the same synchronized resource and lock wait time accounts for a significant fraction of an operation.

Signs:

- High lock wait duration.
- High waiter count on a single lock.
- Thread dumps showing many threads waiting on the same owner.
- Throughput fails to increase when adding workers.
- CPU may stay low despite slow requests.
- Long critical sections or I/O/callbacks inside locks.

### 7.1. Wait time vs. hold time

Two quantities to distinguish:

- **Wait time:** time a thread waits to acquire a lock.
- **Hold time:** time the owner holds the lock.

High wait time can result from long hold times, many contenders, or scheduling delays. If hold time is short yet waiters pile up, the lock may be accessed too frequently.

### 7.2. Contention and lock convoys

When many threads line up behind a lock, a woken thread may not run immediately or may end up waiting again. A preempted lock owner can leave many waiters stalled even if the critical section is short.

Lock convoys reduce throughput and cause fluctuating latency.

### 7.3. False sharing and atomic contention

Not all contention comes from mutexes. Multiple cores updating the same cache line or the same atomic counter can trigger cache coherence traffic and reduce throughput.

Hardware counters, profiles, and controlled benchmarks help identify this case.

### 7.4. Reducing contention

Directions to test:

- Shorten critical sections.
- Keep I/O and callbacks out of locks.
- Reduce shared state access frequency.
- Use batching or sharding.
- Use immutable snapshots or message passing.
- Partition locks when invariants permit.
- Reduce workers if extra concurrency only increases contention.

Do not remove locks or switch to lock-free structures solely because contention appears; correctness and memory model guarantees must be preserved.

## 8. Finding bottlenecks in queues

Queues appear between producers and consumers: request queues, worker queues, task queues, connection pool wait queues, message brokers, or I/O queues.

Queues absorb short bursts, but if the arrival rate persistently exceeds the service rate, the backlog grows continuously.

### 8.1. Arrival rate and service rate

Let:

- λ (lambda) be the rate of arriving work.
- μ (mu) be the rate at which work is processed.

If λ exceeds μ over a sufficiently long period, queues tend to grow. When λ approaches μ, even small fluctuations can raise wait times substantially.

### 8.2. Little's Law

In a stable system, Little's Law relates average work in the system (L), average arrival/completion rate (λ), and average time in the system (W):

[
L = lambda W
]

For example, if a system processes an average of 100 requests/second and each request spends 0.2 seconds in the system, the average number of requests in the system is about 20. This is a steady-state average relationship; do not use it to infer burst behavior or tail latency without additional data.

### 8.3. Queue depth is insufficient without queue age

Queue depth tells you how many items are waiting. Queue age tells you how long the oldest item has waited. A queue with small depth yet one item waiting very long can still breach deadlines.

Monitor:

- Queue depth and total bytes.
- Age of the oldest item.
- Enqueue-to-start delay.
- Service time.
- Reject/drop counts.
- Arrival rate and completion rate.
- Active/idle worker counts.

### 8.4. Head-of-line blocking

A slow item at the head of a queue can stall subsequent items even if they could finish quickly. Key partitioning, separate queues, or deadline/priority scheduling can mitigate this, though at higher complexity and requiring ordering semantics preservation.

### 8.5. Unbounded queues can turn bursts into outages

If every incoming request is accepted and retained, queues can exhaust memory, stretch latency, and trigger retry storms. Bounded queues, admission control, and backpressure limit backlogs.

## 9. Pools and dependencies can also be bottlenecks

A pool is a finite shared resource: workers, database connections, threads, buffers, or sessions.

Signs:

- Pool utilization near 100%.
- Growing wait queues.
- Increasing acquire timeouts.
- Idle workers while requests still wait on another pool.
- Increasing dependency latency.

### 9.1. Pool wait differs from service time

A request may wait 300 ms to acquire a connection and then hold it for only 20 ms. Measuring only query duration misses most of the latency.

Measure separately:

- Acquire wait.
- Hold duration.
- Active/idle counts.
- Pending waiter count.
- Connection creation/validation time.
- Downstream service time.

### 9.2. Too-small vs. too-large pools

Too-small pools create queue waits. Too-large pools can overload databases, remote services, or the host. Increasing pool size helps only if the dependency has remaining capacity.

### 9.3. Slow dependencies cause upstream queueing

A slow database causes connections to be held longer; connection pools fill up; workers wait on pools; request queues grow; ultimately API latency spikes. The root bottleneck may sit in the database while symptoms ripple upstream across layers.

## 10. Analyzing end-to-end latency

A request typically passes through multiple intervals:

~~~
Total latency
  = ingress/dispatch
  + queue wait
  + worker scheduling delay
  + lock/pool wait
  + CPU execution
  + I/O/dependency wait
  + serialization/egress
~~~

Components can overlap when executed in parallel, so they cannot always be summed directly. The goal is identifying the dominant interval and dependency path.

### 10.1. Traces and spans

Distributed traces reveal which services a request traversed, which spans are long, and which dependencies waited. Distinguish:

- Wall-clock duration of the span.
- Actual CPU time consumed.
- Queue wait.
- Lock/pool wait.
- Downstream duration.

A long span does not mean that service consumed heavy CPU; it may have spent most of that time waiting.

### 10.2. Critical path

In workflows with parallel steps, total completion time is usually governed by the slowest branch on the critical path. Optimizing a branch off the critical path may not reduce end-to-end latency.

### 10.3. Clocks and tracing overhead

When aligning timestamps across processes or hosts, account for clock synchronization and clock domains. Sampling, missing spans, or instrumentation overhead can leave traces incomplete or alter timing.

## 11. Bottlenecks can interact

One bottleneck can trigger another:

- Slow CPU causes workers to hold connections longer.
- Slow database fills up the connection pool.
- Full pool grows the worker queue.
- Growing queue increases memory usage.
- Memory pressure increases GC/reclaim work.
- GC pauses reduce worker throughput.
- Lower throughput grows the queue further.

This is a feedback loop. Fixing only a downstream symptom at the end of the chain may bring temporary relief before the system degrades again.

### 11.1. Example bottleneck cascade

```mermaid
flowchart TD
    A["Database latency increases"] --> B["Connections held longer"]
    B --> C["Connection pool saturates"]
    C --> D["Workers wait for connections"]
    D --> E["Request queue grows"]
    E --> F["Memory usage increases"]
    F --> G["Memory pressure / GC / reclaim"]
    G --> H["Worker throughput falls"]
    H --> E
```

In this example, the database is the initiating cause; queue growth and memory pressure are amplifying consequences. Adding workers may put more workers in line for connections and raise memory usage, making things worse.

## 12. Bottlenecks from resource limits

Workloads can be constrained by policy:

- CPU quota or CPU weight.
- Memory limit or container OOM policy.
- PID/thread limits.
- File descriptor limits.
- I/O bandwidth/IOPS quotas.
- Network rate limits.
- Application concurrency caps.
- Tenant quotas or global admission policies.

When suspected, measure usage alongside enforcement metrics. Low CPU usage may stem from periodic throttling; failed memory allocations may hit a cgroup limit even when the host has spare RAM.

### 12.1. Distinguish capacity from quota

Capacity is physical or total available capability. Quota is the amount a workload is permitted to consume by policy. A host with spare CPU can still throttle a container bound by a quota.

### 12.2. Ancestor limits

A container may have remaining local quota while a parent group or host is saturated. Check the entire limit hierarchy, not only the final process configuration.

## 13. Tools and data sources

Choose tools according to the question:

| Source | Data | Used to find |
| --- | --- | --- |
| Metrics | Latency, throughput, utilization, queue depth | Trends and saturation timing |
| CPU profiler | Hot functions/call paths | CPU-bound work |
| Memory profiler | Allocations, retention, heap/native usage | Memory pressure and object retention |
| I/O tracing | Read/write latency, syscalls, device queues | Disk/network waiting |
| Thread snapshot | Thread states, stacks, lock owners | Lock wait, blocking, and starvation |
| Lock profiler | Wait/hold durations, contention | Shared lock bottlenecks |
| Queue/pool metrics | Depth, age, acquire wait, active counts | Queueing and pool saturation |
| Distributed tracing | Span durations and dependency paths | End-to-end latency |
| OS/hypervisor metrics | Run queue, throttling, paging, CPU ready | Host/VM resource constraints |
| Application logs | Errors, retries, timeouts, and operation IDs | Correlating symptoms to requests |

Not every runtime provides every profiler or event type. Verify tool capabilities and overhead on the target platform.

## 14. Measuring without distorting results

Instrumentation consumes resources and can shift timing:

- Sampling profilers may miss short tasks.
- Detailed allocation tracing can increase overhead.
- Thread dumps may briefly pause or coordinate threads.
- Distributed tracing can add CPU, memory, and network traffic.
- Synchronous logging can itself become an I/O bottleneck.

### 14.1. Start with lightweight observation

A sensible strategy:

1. Collect aggregate metrics and latency distributions.
2. Identify anomalous time windows/routes/instances.
3. Enable targeted profilers or detailed traces with bounded scope.
4. Focus on the relevant process, thread, route, or resource.
5. Disable heavy capture once enough data is collected.

### 14.2. Preserve measurement metadata

Record:

- Build/runtime versions.
- Host/container/VM resource limits.
- Workload and concurrency.
- Capture duration and sampling rate.
- Tools and versions.
- Timestamps, clock source, and timezone.
- Changes made during measurement.

Without metadata, two profiles may be incomparable.

## 15. Testing and confirming bottlenecks

Once you have a hypothesis, change one variable under controlled conditions.

Examples:

- Reduce worker count to test lock contention.
- Increase CPU quota to test throttling.
- Reduce payload size to test allocation/parse cost.
- Move I/O outside a critical section.
- Bound queues to test backpressure.
- Adjust connection pool size within database capacity.

### 15.1. A/B or before/after

Compare identical workloads, input mixes, instance counts, and measurement windows. Where possible, run A/B or canary deployments to prevent environmental drift from skewing conclusions.

### 15.2. One change at a time

If you simultaneously add workers, resize pools, change caching, and raise CPU quotas, it becomes very hard to tell which change drove improvements or side effects.

Multiple test rounds may be needed, each with a clear hypothesis and success criteria.

### 15.3. Correctness and stability

An optimization is not successful if:

- Results are wrong or data is lost.
- Error rates increase.
- Tail latency worsens.
- Memory or storage exceeds budget.
- Other workloads are harmed.
- Resilience/recoverability degrades.

## 16. Reading benchmark results properly

Benchmarks must represent real workloads:

- Request mix and input sizes.
- Arrival rate and concurrency.
- Warm-up and steady state.
- Cold/warm cache states.
- Instance count and resource limits.
- Dependency latency.
- Errors, retries, and timeouts.

### 16.1. Closed-loop and open-loop load

A closed-loop load generator usually sends the next request after the prior one completes. When the system slows, send rate drops automatically, masking overload.

An open-loop generator sends on an arrival schedule independent of responses. It exposes queue growth and tail latency when the system falls behind, though it must be configured properly so the generator itself does not become a bottleneck.

### 16.2. Coordinated omission

If a load generator stops issuing requests while waiting for a very slow response, part of the waiting period can be omitted from the latency distribution. Use measurement methods and tools that account for coordinated omission to evaluate tail latency accurately.

### 16.3. Repeatability and confidence intervals

Run multiple trials, control noise, and compare distributions rather than single numbers. Improvements smaller than natural variance may be meaningless.

## 17. Example: API slows down as concurrency rises

An API processes requests using a worker pool, queries a database, and writes audit logs. As concurrency increases from low to high:

- CPU stays moderate.
- p99 latency spikes sharply.
- Active workers approach pool size.
- Connection pool wait increases.
- Database query duration stays roughly flat.
- Queue age grows.

Initial hypothesis: the database connection pool is the bottleneck. Investigate further:

1. Measure acquire wait and connection hold duration.
2. Check whether workers hold connections while doing CPU work or writing logs.
3. Check database connection capacity and query throughput.
4. Try shortening connection hold time by moving non-DB work outside transactions.
5. Re-run the workload at the same concurrency.

If pool wait and p99 drop while database throughput stays steady and correctness holds, the hypothesis is supported. If pool wait does not drop, inspect locks, worker scheduling, or other downstream services.

### 17.1. A CPU-bound example

A data compression job exhibits high CPU utilization, a growing run queue, and profiles showing compression routines dominating CPU time. I/O wait is low and downstream queues are not growing.

Options to test:

- Use an appropriate algorithm or compression level.
- Reduce the data needing compression.
- Leverage vectorized/native implementations if compatible.
- Align concurrency with core capacity.
- Isolate jobs from latency-sensitive requests.

Adding workers will likely fail to increase throughput if CPU is already saturated.

### 17.2. A lock-bound example

Multiple workers wait on the same lock guarding a global cache. CPU is low, lock wait is high, and hold time spikes during cache refreshes. You can try building a new cache snapshot outside the lock and publishing it atomically, or partitioning the cache by key if semantics allow.

After the change, verify cache consistency, snapshot memory overhead, and lock wait distribution.

## 18. Common mistakes when hunting bottlenecks

**Looking only at CPU utilization.** Misses I/O, lock, pool, or queue waits.

**Adding workers immediately when throughput is low.** Can increase contention, queueing, and memory usage.

**Increasing connection pools without checking the database.** Can shift the bottleneck to the database and overload downstream.

**Looking only at average latency.** Misses tail latency and outliers.

**Treating high memory usage as a memory leak.** Intentional caches or large working sets may explain it; inspect trends and retention.

**Treating low CPU as spare CPU.** The process may be quota-limited, blocked, or waiting on dependencies.

**Optimizing code before mapping the critical path.** May speed up segments that do not govern end-to-end latency.

**Running a benchmark once.** Noise, cache state, and warm-up skew results.

**Changing multiple parameters at once.** Prevents attributing improvements or regressions.

**Ignoring observer effect.** Heavy profilers or verbose logging can create bottlenecks themselves.

## 19. Quick diagnosis table

| Observed signal | First checks | Hypothesis direction |
| --- | --- | --- |
| High CPU, high run queue | CPU profile, quota, core-level usage | CPU saturation or hot path |
| Low CPU, blocked threads | Thread snapshots and wait targets | Lock, I/O, or dependency wait |
| Low CPU, high queue age | Worker/pool availability | Admission, pool saturation, or blocked workers |
| Steadily growing RSS/heap | Allocation/retention profiles | Leak, cache, or backlog |
| Increasing GC pauses | Pause events, allocation rate, live heap | Memory pressure or allocation pattern |
| High disk latency | Device queue, IOPS, throttling | Storage bottleneck |
| Increasing network RTT/retransmits | Network traces, dependency metrics | Network path or remote service |
| High lock wait | Lock owner, hold time, contention profile | Shared-state bottleneck |
| High pool wait | Acquire wait, active/idle counts | Pool capacity or overly long holds |
| Flat throughput, growing queue | Arrival vs. completion rate | Service rate below arrival rate |
| High throttled time | CPU/memory/I/O quotas and ancestor limits | Resource policy bottleneck |
| High p99 with stable p50 | Outlier traces and long-tail dependencies | Head-of-line, GC, locks, or downstream tail |

This table is a starting point, not an automatic conclusion rule. Always verify with concurrent timestamps and controlled experiments.

## 20. Sample investigation checklist

A short checklist when a service is slow:

1. Identify affected routes/jobs and latency percentiles.
2. Identify onset time, affected instance scope, and recent changes.
3. Compare arrival rate against completion rate.
4. Inspect queue depth, queue age, and worker utilization.
5. Inspect CPU usage, run queue, throttling, and hot paths.
6. Inspect memory, allocations, GC, paging, and OOM events.
7. Inspect I/O latency, queue depth, network RTT, and dependency time.
8. Inspect lock wait/hold, pool wait, and thread states.
9. Reconstruct the critical path from traces or events.
10. Form one hypothesis, change one variable, and re-benchmark.
11. Verify correctness, tail latency, error rate, and impact on other workloads.
12. Document conclusions, evidence, and applicability conditions.

## 21. Design principles for bottleneck observability

- **Measure per operation:** record time in queues, pools, locks, CPU, and dependencies.
- **Preserve correlation context:** link requests, tasks, workers, and traces.
- **Track percentiles:** not averages alone.
- **Measure saturation:** queue age, wait duration, throttling, and rejected work.
- **Separate resource scopes:** process, container, VM, host, and dependency.
- **Use bounded queues:** prevent unbounded backlogs from masking low service rates.
- **Measure pool wait separately:** distinguish acquire time from resource usage time.
- **Keep on-demand profiling ready:** enable detail over controlled time windows.
- **Store metadata:** build, runtime, config, workload, and resource limits.
- **Experiment under control:** one hypothesis and one change per round.
- **Preserve correctness:** performance must not trade off correctness.
- **Consider the whole critical path:** optimizing non-dominant components may not improve user experience.

## 22. Self-check

**Question 1.** How does a bottleneck differ from a symptom?

**Answer:** A symptom is an observable effect such as rising latency; a bottleneck is the component or limit governing processing capacity under a specific workload.

**Question 2.** Why can low CPU coincide with high latency?

**Answer:** Threads may be waiting on I/O, locks, pool slots, queues, or throttling; waiting time does not necessarily consume CPU.

**Question 3.** How does utilization differ from saturation?

**Answer:** Utilization measures how much of a resource is in use; saturation measures work waiting or rejected because the resource cannot keep up.

**Question 4.** Why inspect p95/p99 instead of averages alone?

**Answer:** Averages can hide a group of very slow requests; high percentiles expose tail latency and outliers.

**Question 5.** When can adding workers worsen performance?

**Answer:** When CPU, locks, pools, or downstream services are already saturated; adding workers raises contention, queueing, and memory without increasing service rate.

**Question 6.** What does a continuously growing queue suggest?

**Answer:** Over the observed interval, the arrival rate exceeds the completion/service rate or consumers are blocked; check workers, dependencies, and queue age.

**Question 7.** Why must pool wait be measured separately?

**Answer:** Requests may wait long to acquire a connection/worker and then use the resource briefly; measuring only service time misses queue wait.

**Question 8.** Why does a long trace span not prove a CPU bottleneck?

**Answer:** Span duration is wall-clock time and can include queue, lock, I/O, or remote wait rather than just CPU execution.

**Question 9.** How do you confirm a bottleneck hypothesis?

**Answer:** Record a baseline, change one variable under equivalent conditions, re-measure throughput/latency/saturation, and verify correctness and side effects.

**Takeaway:** Identify bottlenecks by combining latency, throughput, utilization, and saturation. CPU, memory, I/O, locks, queues, and pools can produce similar symptoms or amplify one another. Measure execution time separately from waiting time; track percentiles, queue age, lock/pool waits, throttling, and dependency spans. Use profilers/traces selectively, state specific hypotheses, and test one change at a time under equivalent conditions. Keep an optimization only when throughput or latency improves while correctness, stability, and related workloads remain preserved across program and software runtimes in general.
