# Resource Budgeting for Programs and Auxiliary Components

> **Chapter:** Resources and Limits
> **Scope:** Runtimes of programs and software in general, independent of programming language. This lesson explains how to determine resource capacity, allocate budgets to a program and its auxiliary components, set limits, preserve reserves, and handle nearing or reaching resource exhaustion.

## 1. Why Does a Program Need a Resource Budget?

A program consumes more than CPU and memory. While running, it also uses file descriptors/handles, threads, processes, sockets, connections, queues, buffers, caches, temporary files, network bandwidth, I/O, and background services. Auxiliary components such as loggers, metrics exporters, worker pools, schedulers, cache managers, telemetry agents, or backup tasks use those exact same resources.

If each component independently spawns more threads, opens more connections, or retains more data without a shared ceiling, aggregate usage can exceed machine capacity or limits imposed by the operating system/container. Consequences include rising latency, swelling queues, failed allocations, process termination by the OS, or complete service unavailability.

**Resource budgeting** is the process of defining how much resource a program and each component are permitted to use, how sharing works, what reserves remain, and how the system behaves when hitting limits.

Budgets help:

- Keep usage within deliverable capacity.
- Prevent an auxiliary component from exhausting resources needed by core business work.
- Contain cascading effects when a dependency slows down or goes down.
- Predict serving capability under rising load.
- Establish a baseline for quotas, rate limits, autoscaling, and capacity planning.
- Clarify responsibilities across the application, runtime, operating system, and infrastructure.

After this lesson, you should be able to:

1. Distinguish capacity, allocation, usage, limits, quotas, and reservations.
2. Build budgets by resource type and by component.
3. Calculate reserves for bursts, background load, and failure scenarios.
4. Design limits for threads, processes, connections, queues, caches, and logs.
5. Apply backpressure, rate limiting, and graceful degradation when resources run short.
6. Monitor, alert on, and tune budgets based on real measurements.

## 2. What Is a Resource Budget?

A resource budget is a set of quantitative targets and limits for a defined scope. The scope may be an entire machine, container, VM, process, service, tenant, or an internal program component.

A budget should answer:

- **Resource:** which resource type is being bounded?
- **Scope:** does the limit apply to a machine, process, service, tenant, or worker?
- **Amount:** what is the maximum count, size, rate, or ratio?
- **Time window:** is the limit instantaneous, per second, per minute, or periodic?
- **Owner:** which component is responsible for consumption?
- **Policy:** what happens when nearing or exceeding the threshold?
- **Reserve:** how much is kept for the OS, runtime, and emergency handling?

### 2.1. Capacity, Allocation, and Usage

| Concept | Meaning | Example |
|---|---|---|
| Capacity | Total capability deliverable within a scope | 8 CPU cores, 16 GiB RAM |
| Allocation | Portion assigned or committed to a component | Worker pool granted up to 3 GiB |
| Usage | Current consumption at an instant or over an interval | Process currently using 2.1 GiB |
| Limit | Ceiling not to be exceeded or throttled when hit | Process memory limit 4 GiB |
| Quota | Resource amount permitted within a scope or window | 20,000 requests per minute |
| Reservation | Resource portion held or guaranteed by platform policy | 2 CPU cores reserved for critical service |

Platforms may define allocation, reservation, and quota differently. Read the exact semantics of your OS, orchestrator, or provider rather than treating them as identical concepts.

### 2.2. A Budget Is More Than a Limit

Setting a single limit does not form a complete resource plan. For example, capping process memory at 8 GiB still does not specify how much loggers, caches, and worker pools may use, how much stays free for bursts, or what the application does upon hitting the limit.

A budget combines capacity, allocation, limits, reserves, ownership, and response policies.

## 3. Identifying Scopes and Resource Consumers

Before dividing a budget, list every component consuming resources:

- Main request or business processing logic.
- Worker pools, schedulers, and background jobs.
- Loggers, audit trails, and telemetry.
- Metrics exporters, health checks, and diagnostics.
- Caches, connection pools, and message queue clients.
- Retry, timeout, circuit breaker, and recovery components.
- Security, backup, update, or sidecar agents.
- Runtime, underlying libraries, operating system, and hypervisor.

### 3.1. Distinguishing Processes from Logical Components

A logical component may run inside the same process as the application or in a separate process/container. Inside the same process, components share file descriptor limits, address space, CPU scheduling, and certain global resources. Across separate processes, each has some separate limits yet still competes for host CPU, RAM, disk, and network.

Never sum per-process limits and assume that equals physical capacity. Total allocations across processes must still fit within the shared budget of the host or deployment environment.

### 3.2. Identifying Owners

Every resource category needs a responsible owner. For example, a connection pool manages DB connections; a worker supervisor manages workers; a logger manages log queues and disk space; a cache manager manages cached memory.

If multiple components independently spin up pools without a shared owner, predicting total consumption becomes very hard. A resource manager or centralized configuration helps enforce total limits and divide shares across consumers.

### 3.3. Hidden and Shared Resources

Not every resource appears directly in business code. The runtime, allocator, TLS, DNS resolver, logging framework, monitoring agent, and networking libraries can open handles, allocate memory, or spawn threads. Include background and shared consumption in the budget.

## 4. Budget-Building Workflow

A practical sequence:

1. **Inventory:** identify resources, processes, and auxiliary components in use.
2. **Measure baseline:** measure usage under normal load, peak load, and failure conditions.
3. **Determine capacity:** gather actual limits from hardware, OS, containers, VMs, and external dependencies.
4. **Set targets:** define SLOs, target serving load, and headroom.
5. **Divide budgets:** allocate across core work, auxiliary components, and reserves.
6. **Set guardrails:** configure hard limits, quotas, pool sizes, timeouts, and queue bounds.
7. **Define reactions:** reject, queue, degrade quality, bounded retry, or stop components.
8. **Test:** simulate load, bursts, dependency failures, and resource exhaustion.
9. **Monitor:** compare usage against budgets and alert before hitting ceilings.
10. **Adjust:** update based on actual traffic, product changes, and growth.

### 4.1. Never Rely on a Single Static Number for All Times

Usage varies by hour, request type, payload size, and dependency health. Examine averages, peaks, p95/p99, burst durations, and growth rates. A queue may sit near empty most of the time yet grow without bound when a dependency slows down.

### 4.2. Distinguish Application Limits from Platform Limits

An application might configure up to 100 connections while the OS or container permits the process only 60 more file descriptors. The tighter platform limit governs reality. Budgets must account for the tightest constraint along the path.

### 4.3. Layered Budgets

Budgets can be organized hierarchically:

~~~mermaid
flowchart TD
    A[Host or environment capacity] --> B[Service or VM budget]
    B --> C[Core processing]
    B --> D[Auxiliary components]
    B --> E[Headroom and reserves]
    C --> F[Request workers]
    C --> G[Connection pools]
    D --> H[Logging and telemetry]
    D --> I[Cache and background jobs]
~~~

Lower-layer budgets must not exceed the parent budget. With shared resources, avoid double-counting the same slice of capacity.

## 5. CPU Budgets

CPU budgets can be expressed in cores, CPU ratio, CPU time per window, concurrency level, or active tasks. Distinguish visible CPU count from guaranteed actual CPU capacity.

### 5.1. Dividing CPU Across Work Classes

A program may spend CPU on:

- Low-latency interactive requests and tasks.
- Background or batch workers.
- Garbage collection, allocators, and runtime maintenance.
- Logging, metrics, tracing, and health checks.
- Retries, recovery, and administrative tasks.

If background workers consume all CPU, primary requests can stall even when total host CPU stays below maximum. Use scheduler priorities, CPU quotas, worker concurrency caps, or process isolation to contain impact.

### 5.2. Bounding Concurrency

More threads do not mean higher throughput. Threads consume stack memory, scheduler overhead, and synchronization resources. For I/O-bound workloads, many waiting tasks may be needed; for CPU-bound workloads, concurrency above granted CPU cores typically increases context switching.

Choose thread pools based on work type, available CPUs, I/O wait times, and target latency. Measure queue waits, active workers, context switches, and CPU time before enlarging pools.

### 5.3. CPU Quotas and Throttling

A CPU quota caps the CPU time a process or container may consume within a window. Upon hitting quota, tasks may be throttled until the next window. Average CPU usage can look moderate while latency spikes on quota-period boundaries.

Monitor throttled time alongside latency. To meet strict latency targets, set quotas and headroom for actual bursts rather than average CPU alone.

## 6. Memory Budgets

Memory budgets must cover resident memory, virtual allocations, heap, stacks, memory-mapped files, shared memory, buffers, caches, and memory retained by the runtime or underlying libraries.

### 6.1. Splitting a Memory Budget

A conceptual split:

| Component | Usage Examples |
|---|---|
| Core application | Business objects, request state, and working set |
| Workers/threads | Stacks, task state, and per-worker buffers |
| Cache | Reusable data, indexes, and metadata |
| I/O | Network buffers, file buffers, and serialization |
| Logging/telemetry | Log queues, spans, metric aggregation |
| Runtime/system | Allocator metadata, runtime heap, shared libraries, and OS overhead |
| Reserve | Bursts, cleanup, shutdown, and error handling |

This is a budgeting taxonomy; physical memory regions may be shared or managed differently by allocators.

### 6.2. Heap, Stack, and Native Memory

A heap limit does not necessarily bound total process memory. Thread stacks, native allocations, memory mappings, shared libraries, GPU/device buffers, or page caches may sit outside a specific heap limit.

When a process OOMs, identify which layer enforced the limit and which memory categories were counted. Measure RSS, virtual size, working set, committed heap, native allocations, and cgroup/container memory according to platform semantics.

### 6.3. Caches Need Budgets and Eviction Policies

Caches must never grow without bound by key count or object size. Bound by bytes or entries, configure TTL/eviction policies, and monitor hit rates and eviction rates. A cache with a high hit rate consuming nearly all RAM can trigger memory pressure and OOM the main processing path.

### 6.4. Memory Reserves and Near-Exhaustion Reactions

Reserve memory for completing in-flight requests, minimal logging, releasing resources, and orderly shutdown. As memory pressure climbs, trim caches, reject new requests, shrink batch sizes, or pause background jobs.

Do not wait until allocations fail to start recovery. Once nearly out of memory, handlers and loggers themselves may fail to allocate.

## 7. Storage and I/O Budgets

Storage budgets go beyond disk space. Factor in capacity, write rates, IOPS, bandwidth, queue depth, file counts, temporary file sizes, and retention durations.

### 7.1. Data Classification

- Durable business data.
- Logs and audits.
- Temporary files, spools, and staging data.
- Caches or regenerable data.
- Dumps, traces, and diagnostic artifacts.
- Backups, snapshots, and migration data.

Each category needs its own retention, quota, cleanup, and durability rules. Never let temporary files or logs fill the volume holding primary data.

### 7.2. Write Rates and I/O Queues

A program can write faster than the storage backend commits. Queues then grow, memory buffers swell, and latency climbs. Use bounded queues, sensible batching, write throttling, or backpressure to cap pending data.

### 7.3. Space vs. Inode/File Counts

A volume may have free bytes left yet run out of inodes or hit file count limits. Components creating many small files, temporary files, or rotated logs must budget object counts and metadata storage too.

### 7.4. Safe, Bounded Cleanup

Cleanup must distinguish deletable temp files from business data or files actively held by other processes. Use clear naming/ownership, minimum ages, locks, or manifests where appropriate. Avoid broad wildcard deletions without verifying scope.

## 8. Network and Connection Budgets

Network budgets cover bandwidth, packet rates, socket counts, concurrent connections, connection establishment rates, retry traffic, and buffer sizes.

### 8.1. Connection Pools

Pools bound connections to dependencies such as databases, caches, or APIs. Total connections across all replicas must stay within dependency capacity:

~~~text
total_connections = replicas * pool_size_per_replica
~~~

For example, 8 replicas with a max pool of 20 connections each can open up to 160 connections. Still reserve connections for administration, migrations, monitoring, and other clients.

### 8.2. Sockets and File Descriptors

On many operating systems, sockets consume file descriptors or handles. Bounding only the database pool while loggers, file watchers, pipes, or other clients open handles without limit still leaves the process vulnerable to descriptor exhaustion.

### 8.3. Rate Limits and Retry Budgets

Rate limits cap request or packet rates over time. Retry budgets cap retry counts or ratios so a failing dependency does not draw traffic exceeding original load.

Apply exponential backoff, jitter, timeouts, and retry caps. Retry only safely retryable errors; avoid synchronized retries the moment a dependency recovers to prevent thundering herds.

### 8.4. Network Buffers

Buffers that are too small drop packets or lower throughput; buffers that are too large raise memory usage and queueing latency. Watch packet drops, retransmissions, socket queues, and latency to tune bounds.

## 9. Process, Thread, and Handle Budgets

Countable resources can run out even while CPU and RAM remain free:

- Processes and child processes.
- Active threads and tasks.
- File descriptors, sockets, and OS handles.
- Timers, events, semaphores, and synchronization objects.
- Database connections and connection pools.
- Shared memory segments, mappings, and kernel objects.

### 9.1. Process and Worker Limits

Every new process incurs startup cost, baseline memory, handles, and supervision overhead. If requests can spawn arbitrary processes, load spikes can exhaust host process tables or memory. Use bounded worker pools and bounded queues instead of unbounded spawning.

### 9.2. Thread Leaks and Handle Leaks

Threads or handles retained after work completes drive usage upward over time. Monitor open counts, creation/close rates, resource ages, and growth trends. Tie cleanup to lifecycles with clear owners.

### 9.3. Thread Stack Budgets

Each thread may require stack reservations and committed pages. Spawning too many threads can consume significant address space or memory even when idle. Choose stack sizes to fit actual needs and cap thread counts while keeping enough depth for valid call stacks.

### 9.4. Child Processes and External Tasks

When invoking external tools, shell commands, or helper processes, budget concurrent processes, execution durations, output buffers, temp files, and timeout cleanup. Avoid spawning a fresh process per request when a pool or dedicated service works instead.

## 10. Queue, Buffer, and Cache Budgets

Queues absorb speed mismatches between producers and consumers. Yet queues add no processing capacity; they only defer when work must be processed or rejected.

### 10.1. Queues Must Be Bounded

Unbounded queues can grow memory endlessly when producers outpace consumers or dependencies slow down. Bound by message count, total bytes, message age, or a combination.

### 10.2. Choosing Queue Size

Queues that are too small reject short bursts; queues that are too large inflate memory and wait times. Waiting item counts can be estimated via Little's Law:

~~~text
L = lambda * W
~~~

Where `L` is the average number of items in the system (waiting and executing), `lambda` is average arrival rate (items/second), and `W` is average time an item stays in the system (seconds). This holds when the system is steady and quantities share the exact same scope. When measuring queue wait time alone, pair average waiting items with average queue wait time.

For example, if 200 messages/second flow through a system and average end-to-end residence time is 0.25 seconds, average waiting or executing messages are roughly 50. This is an average estimate; real capacity needs extra headroom for bursts and tail latency.

### 10.3. Backpressure

Backpressure signals that consumers cannot take more work. Producers can wait, slow down, reject, or write to a bounded durable queue. If producers keep pushing relentlessly, queues merely shift pressure into memory or storage.

### 10.4. Buffer Budgets

Buffers exist across layers: request bodies, serialization, networking, file I/O, compression, message queues, and logging. When each request holds multiple buffers simultaneously, memory scales with concurrency.

Rough estimate:

~~~text
buffer_memory = concurrent_operations * buffers_per_operation * average_buffer_size
~~~

Factor in allocator overhead, metadata, buffer pooling, and worst-case buffer sizes. Pooling cuts allocation churn, yet pools retaining too many regions still require caps.

### 10.5. Cache Budgets

Bounding by bytes is generally safer than counting entries because entry sizes vary. Watch hit/miss ratios, evictions, item sizes, stale entries, and lifetimes. Under memory pressure, caches are often first to shrink if data can be regenerated.

## 11. Budgets for Loggers, Metrics, and Telemetry

Observability components aid operations yet also consume CPU, memory, disk, and network. If logs or telemetry surge alongside error rates, observability itself can worsen an incident.

### 11.1. Logging

- Bound log queues by bytes or record count.
- Define slow-sink policies: block, selective drop, sample, or write to a bounded spool.
- Cap single-record sizes and avoid logging massive payloads.
- Set retention, rotation, and disk quotas.
- Sample or rate-limit repetitive logs.
- Preserve a minimal emergency log path for critical errors.

Blocking loggers stall requests on disk/network; async loggers can fill queues or lose logs on process exit. Match semantics to log type: debug, operational, security audit, or transaction record.

### 11.2. Metrics

High-cardinality metrics consume memory and rapidly bloat storage backends. Avoid putting user IDs, request IDs, or unbounded values in labels. Cap series counts, sampling intervals, and retention per observability needs.

### 11.3. Tracing

Tracing can emit many spans per request. Sampling, attribute caps, event caps, and batch exporters contain cost. Under overload, telemetry should support deliberate load shedding so it never competes for life-critical resources.

### 11.4. Health Checks and Diagnostics

Health checks must be lightweight, bounded by timeouts, and concurrency-limited. High-frequency deep health checks probing every dependency can become self-inflicted load. Diagnostics such as heap dumps or profiles need frequency, size, and access controls.

## 12. Budgets for Auxiliary Components

Auxiliary components sit outside the primary business path yet can impact the whole system:

| Component | Primary Resources | Budget or Guardrail |
|---|---|---|
| Logger | CPU, queue memory, disk, network | Queue bounds, record size, retention, sampling |
| Metrics/tracing | CPU, memory, network, backend series | Cardinality, sampling, batch size, export rate |
| Cache | Memory, CPU, and disk | Byte cap, TTL, eviction, admission policy |
| Worker pool | CPU, stack memory, queues | Worker max, queue max, timeouts, concurrency |
| Scheduler/timer | Threads, timer objects, CPU | Timer count, tick rate, coalescing |
| Backup/snapshot | Disk, network, CPU | Schedule, bandwidth cap, retention |
| Retry/recovery | CPU, network, queues | Retry budget, backoff, jitter, deadlines |
| Security/monitoring agent | CPU, memory, handles, network | Sampling, polling interval, resource caps |

### 12.1. Auxiliary Components Need Dedicated Budget Slices

Never treat loggers, telemetry, or backups as free. Carve out dedicated capacity and set firm bounds. If they share pools with primary requests, ensure error storms cannot let them monopolize the pool.

### 12.2. Prioritization Under Scarcity

Work can be tiered:

1. Work essential for correctness and data safety.
2. Critical business requests.
3. Necessary background tasks that can be deferred.
4. Cache warm-up, prefetching, debug telemetry, and droppable work.

Actual ordering depends on the product. Mandatory audit records, for instance, may outrank optional requests; never drop logs or data required by compliance/policy.

## 13. Hard Limits, Soft Limits, Quotas, and Reservations

Limit types carry distinct semantics:

| Mechanism | General Meaning | Use Cases |
|---|---|---|
| Hard limit | Strict ceiling; exceeding can reject, kill, or fail | Prevent processes from exceeding maximums |
| Soft limit | Target/warning threshold or temporarily exceedable limit | Early detection and adjustment before hard limits |
| Quota | Consumption cap within a scope or time window | Request rates, disk space, CPU time, or API usage |
| Reservation | Capacity guaranteed to consumers by policy | Protect critical components during contention |
| Throttling | Regulating usage rate or time slice | Throttle CPU, I/O, or request rates |
| Admission control | Deciding whether to accept new work | Reject requests when capacity is gone |

Names and semantics vary across OSes, container runtimes, hypervisors, databases, and cloud services. Verify whether limits apply per process, process group, user, container, or host.

### 13.1. Soft Limits and Early Alerts

Soft thresholds should sit far enough below hard limits to allow reaction time. Alerting only once file descriptors or memory are exhausted can leave the application unable to log or return error responses.

### 13.2. Reservations and Headroom

Reservations give critical components guaranteed capacity per platform policy. Headroom is unallocated or unused capacity absorbing bursts, variance, and recovery. Never treat headroom as spare capacity to hand out to steady-state workloads.

### 13.3. Hierarchical Quotas

Quotas can apply hierarchically: host, tenant, service, process, and component. Child group quotas must fit within parent group quotas. If one tenant burns through its quota, other tenants must still retain their shares under fairness policies.

## 14. Estimating Budgets with Numbers

Budgets should start from target load and observed per-unit work costs. The formulas below are planning estimates; validate them with benchmarks and production telemetry.

### 14.1. Memory by Concurrency

If each active request holds `M` bytes on average and `C` requests run concurrently, per-request memory estimates as:

~~~text
request_memory = C * M
~~~

Total memory must add shared working set, caches, thread stacks, runtime, buffers, native allocations, and reserves. Use p95/p99 or representative large sizes rather than averages alone when request sizes vary widely.

### 14.2. Connection Pools

If each replica caps its pool at `P` connections across `N` replicas:

~~~text
max_connections = N * P + admin_connections + other_clients
~~~

This total must stay below the database or dependency's sustainable capacity while keeping connections for administration, migrations, and monitoring.

### 14.3. CPU by Throughput

If a request consumes `t` CPU-seconds on average and the system must serve `R` requests per second, theoretical CPU demand is:

~~~text
cpu_cores_required = R * t
~~~

For example, 500 requests/second at 0.004 CPU-seconds each equates to roughly 2 CPU cores before runtime overhead, background work, bursts, and headroom. This arithmetic ignores queueing, lock contention, and actual parallelism limits.

### 14.4. Headroom

Headroom can be expressed as remaining capacity after budgeting:

~~~text
headroom = capacity - planned_peak_usage
headroom_ratio = headroom / capacity
~~~

No single headroom ratio fits every system. Steady workloads, bursty workloads, autoscaled systems, and systems surviving host failures need different margins.

### 14.5. Budgets by Tenant or Request Class

With multiple tenants or request classes, partition quotas by service tier and fairness. Keep one tenant from exhausting queues, connections, or caches. Combine hard per-tenant caps with a bounded shared pool for unused capacity.

## 15. Behavior When Resources Near or Hit Exhaustion

A budget is useful only when paired with deterministic system behavior. Never wait until the OS refuses allocations or kills the process to decide what to do.

### 15.1. Admission Control

Admission control decides whether to accept new work. Before admitting a request, inspect worker slots, queue depth, connection capacity, memory reserves, or dependency health. If capacity is missing, fail fast with an overload error or ask callers to retry later.

Early rejection beats accepting a request and holding memory, sockets, and deadlines while unable to process it.

### 15.2. Backpressure

Backpressure paces producers to match consumer speed via pause signals, in-flight caps, pull-rate tuning, smaller batches, or busy statuses.

Backpressure must propagate far enough upstream. Bounding a front queue while producers hold huge in-memory buffers merely relocates the pressure.

### 15.3. Load Shedding

Load shedding intentionally drops part of work when overloaded—rejecting low-priority requests, dropping repeatable work, lowering telemetry sampling, or deferring batch jobs. Always preserve work essential for correctness, audits, and data safety.

### 15.4. Graceful Degradation

Graceful degradation lowers service levels to preserve core functionality—disabling personalized recommendations, shrinking result sets, skipping cache warm-up, or lowering refresh rates while keeping primary operations working.

Pre-define which features can degrade, trigger conditions, and recovery criteria. Never sacrifice security checks or durability guarantees just to boost throughput.

### 15.5. Bulkhead Isolation

Bulkheads split resource pools or concurrency limits by work type/dependency. If one dependency slows down, only its dedicated pool fills; unrelated requests keep running with their own workers or connections.

Bulkheads can use separate pools, queues, processes, or quotas. Conversely, splitting pools too finely fragments capacity and strands idle resources.

### 15.6. Timeouts, Deadlines, and Cancellation

Timeouts bound individual waits; deadlines bound end-to-end request duration. When deadlines expire, propagate cancellation to child operations where possible to free CPU, connections, and buffers.

Caller timeouts alone do not stop downstream work. Without cancellation or completion confirmation, workers may still hold resources and create side effects after callers give up.

### 15.7. Retry Budgets

Retries can amplify load on struggling dependencies. Cap total retries per request, tenant, or service; apply backoff and jitter; never retry past deadlines. For non-idempotent operations, inspect state before retrying to avoid duplicate side effects.

## 16. Monitoring and Alerting on Budgets

Compare budgets against usage over time. A point-in-time snapshot misses gradual creep toward limits or transient bursts.

### 16.1. Metrics to Monitor

| Resource | Suggested Metrics |
|---|---|
| CPU | Usage, throttled time, run queues, ready/steal time, CPU time per component |
| Memory | RSS/working set, allocations, peaks, page faults, swap, OOM events |
| Storage | Free bytes, inode/file counts, IOPS, queues, latency, write rates |
| Network | Throughput, packet rates, drops, retransmissions, open sockets |
| Process/thread | Process count, active threads, thread creation/exit rates, handle counts |
| Connections | Pool active/idle, waiters, timeouts, connection creation rates |
| Queues | Depth, bytes, oldest item age, enqueue/dequeue rates, rejections |
| Caches | Bytes, entries, hit/miss, evictions, item sizes |
| Logging/telemetry | Queue depth, dropped records, export latency, cardinality, disk use |

### 16.2. Measure Per-Component and Aggregate Totals

Process totals catch global ceilings yet do not identify which consumer drove growth. Per-component metrics aid attribution, though shared allocations and unattributable overhead must still be tracked. Combine direct measurements, tracing, pool metrics, and per-request estimates.

### 16.3. Alert Before Hitting Hard Limits

Base alerts on thresholds and trends: usage past soft thresholds, abnormal growth rates, shrinking headroom, or rising queue age. For resources that exhaust abruptly like file descriptors, alert on both remaining count and burn rate.

### 16.4. Tie Alerts to Actions

A good alert names the resource, scope, current level, limit, trend, and owner. Runbooks must specify procedures for throttling background work, scaling out, shedding load, cleaning temp files, or expanding capacity.

### 16.5. Avoid Adding Load Through Monitoring

Over-frequent polling, high-cardinality labels, or constant diagnostic dumps consume the very resources running scarce. Bound monitoring frequency, payload sizes, and sampling.

## 17. Budgets Across Deployment Layers

Limits can sit at multiple layers. Application config must align with actual limits enforced externally.

### 17.1. Operating System

OSes can limit processes, threads, file descriptors, memory mappings, sockets, signals, or other kernel resources—per process, user, process group, or host. Read effective limits in the runtime environment, not development defaults.

### 17.2. Containers and Resource Groups

Containers use kernel mechanisms to cap CPU, memory, process count, and I/O. On Linux, cgroups exemplify resource grouping and accounting; other OSes have equivalents. Container limits can be lower than host capacity and trigger throttling or OOM even when the physical host has spare resources.

### 17.3. VMs and Hypervisors

Guests see only provisioned virtual CPUs, RAM, and devices. Hypervisors may overcommit or enforce reservations, limits, and shares. Visible guest capacity is therefore not always guaranteed under host contention or reclaim.

### 17.4. Orchestrators and Schedulers

Orchestrators may use resource requests for scheduling and resource limits for bounding containers/workloads. Requests typically affect placement/capacity planning; limits typically cap maximum usage. Understand platform-specific semantics, especially around CPU throttling, memory limits, and eviction.

### 17.5. External Dependencies

Databases, message brokers, third-party APIs, and object storage carry their own quotas. Scaling up application replicas can push aggregate connections or request rates past dependency quotas. Budgets must sum across all replicas and other clients.

### 17.6. Effective Limit Principle

For every resource, identify all limits along the path. Effective availability is usually governed by the tightest limit, though platforms with time-window quotas, bursts, or group caps require understanding how layers interact.

## 18. Practical Scenario: Service Exhausting Resources on a Slow Dependency

An API service runs multiple replicas. Each receives requests, queries a database, writes logs, and emits metrics. When the database slows down, requests hold connections longer; workers and queues swell; async loggers also accumulate records if the sink lags. Average CPU stays modest while memory and connections climb steadily.

### 18.1. Tracing the Consumption Chain

1. Rising database latency lengthens connection hold times.
2. Waiting requests hold worker slots, buffers, and request state.
3. Queues grow as producers accept requests faster than consumers finish.
4. Retries push extra requests toward the database.
5. Loggers accumulate queued records and consume memory.
6. Once memory or connection limits break, new requests fail and recovery struggles to execute.

### 18.2. Setting the Budgets

- Bound in-flight requests and queue depth per replica.
- Size connection pools to total replicas and database capacity.
- Propagate deadlines/cancellation so expired requests release connections.
- Set retry budgets, backoff, and circuit breakers for the database.
- Bound log queues by bytes, sample repetitive logs, and preserve mandatory audits.
- Reserve memory headroom for finishing requests and shutdown.
- Isolate background jobs from the main request pool with bulkheads.

### 18.3. Overload Reaction

When queues or connection pools cross soft thresholds, slow producers and defer batch jobs. At hard thresholds, admission control rejects low-priority requests. Retries halt when budgets or deadlines expire. Once the database recovers, ramp load back up gradually to avoid thundering herds.

### 18.4. Target Outcome

The system may reject part of incoming load yet keeps core functionality alive, prevents unbounded queue growth, and stops loggers or retries from consuming all resources. Budgets turn a dependency failure into a controlled overload.

## 19. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Only CPU and RAM need limits. | Handles, threads, connections, queues, storage, and networks can also exhaust. |
| Application limits equal effective limits. | OS, containers, VMs, or external dependencies may enforce tighter limits. |
| Bigger queues handle load better. | Large queues retain memory long and drive up latency; need bounds and backpressure. |
| Cache memory is free to use arbitrarily. | Caches need byte limits, eviction, and memory-pressure policies. |
| Loggers and telemetry do not impact requests. | They consume CPU, memory, disk, and network; telemetry queues can worsen incidents. |
| Adding threads always increases throughput. | Extra threads increase stack, scheduling, and contention overhead. |
| Retries help dependencies recover faster. | Unbounded retries amplify load and trigger thundering herds. |
| Scaling replicas does not affect the database. | Total connections and request rates usually scale with replica count. |
| Soft limits and hard limits are identical. | Soft thresholds warn or allow temporary overages; hard limits are enforced ceilings. |
| Headroom can be used during normal operations. | Headroom exists for bursts, variance, and recovery. |
| OOM affects only the offending component. | OOM killer or host pressure can impact other processes depending on scope and policy. |
| Caller timeouts mean resources are freed. | Underlying work can keep running unless cancellation propagates downward. |

## 20. Resource Budgeting Checklist

Before putting a program into production or increasing load, ask:

1. Have CPU, memory, storage, network, and countable resources been inventoried?
2. Have the runtime, OS, agents, and auxiliary components been accounted for?
3. What is actual capacity across host, VM, container, and dependencies?
4. Have allocation, usage, limits, quotas, and reservations been distinguished?
5. Does every resource have an accountable owner?
6. Are there per-component budgets and a total service budget?
7. Are CPU concurrency and worker pools bounded?
8. Does the memory budget cover heap, stacks, native memory, buffers, and caches?
9. Do caches have byte limits, TTLs, and eviction policies?
10. Does the storage budget include logs, temp files, inodes, snapshots, and retention?
11. Does the network budget sum connection pools across all replicas?
12. Are processes, threads, file descriptors, sockets, and handles bounded?
13. Are queues bounded by item count, total bytes, and message age?
14. Do loggers, metrics, tracing, and diagnostics have their own budgets?
15. Is headroom reserved for bursts, cleanup, shutdown, and recovery?
16. Are hard/soft limits, quotas, throttling, and admission control semantics clear?
17. Are backpressure, load shedding, bulkheads, and graceful degradation in place?
18. Are timeouts, cancellation, and retry budgets configured?
19. Can metrics and alerts catch exhaustion trends before hard limits hit?
20. Have resource exhaustion tests and runbooks been prepared for each scenario?

## 21. Practice Exercises

### Exercise 1 — Distinguishing Capacity and Budget

A machine has 16 GiB of RAM and a service has an 8 GiB memory limit. Explain why 8 GiB does not mean the service always has a full 8 GiB available and list what components belong inside the budget.

### Exercise 2 — Total Connection Math

A service runs 6 replicas, each with a pool max of 24 connections. The database also serves 20 admin connections and 30 connections from other clients. Compute maximum total connections and propose pool sizing if the database sustains only 160 connections.

### Exercise 3 — Queues and Backpressure

Producers send 300 messages per second while consumers process 240 messages per second. Explain how the queue evolves over time and propose bounds and backpressure policies.

### Exercise 4 — Memory Budgeting

Each active request holds an average of 2 MiB of buffers and the service allows 400 concurrent requests. Estimate buffer memory, then list the additional items to sum before choosing the process memory limit.

### Exercise 5 — Logger Causing Memory Pressure

A slow log sink causes the log queue to grow steadily. Compare blocking, selective dropping, sampling, and bounded spooling; identify which log types must be preserved.

### Exercise 6 — Soft Limits and Hard Limits

A process has a file descriptor hard limit of 4,000 and a soft limit of 3,000. Explain how to use a soft threshold for alerting, along with other resources that could fail the process before hitting the hard limit.

### Exercise 7 — Retries Amplifying Load

A dependency starts timing out and clients automatically retry three times per request. Describe how retries inflate load, then design a suitable retry budget, backoff, jitter, and deadline.

### Exercise 8 — Allocating Budgets for Auxiliary Components

A service needs request workers, cache, logger, metrics, and backups. Create a budget table across CPU, memory, storage, network, and headroom; state which components can shed load before primary requests suffer.

## 22. Conclusion

Resource budgeting turns finite capacity into manageable limits, reserves, and usage policies. Budgets must cover CPU, memory, storage, network, processes, threads, handles, connections, queues, as well as auxiliary components like loggers, telemetry, caches, backups, and retries.

A sound budget has clear scope and ownership, rests on real workload measurements, incorporates OS/container/VM and external dependency limits, and defines behavior when nearing or reaching exhaustion. Headroom, bounded queues, backpressure, admission control, load shedding, bulkheads, and graceful degradation protect essential functions when load fluctuates or dependencies fail. Monitoring usage against budgets and testing resource exhaustion are indispensable so budgets stay accurate as the program evolves.
