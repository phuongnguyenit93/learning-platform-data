# Thread Counts, Handle Counts, Connection Counts, and Held Resources

## 1. Why Observe Held Resource Counts?

A program can still return correct results while gradually slowing down, refusing new connections, or failing to allocate new resources. Sometimes the root cause lies not in the core algorithm, but in the count of held resources: continuously growing threads, unclosed file descriptors, exhausted connection pools, uncancelled timers, or unreleased buffers/native memory.

Observing these counts helps answer:

- How many threads does the process actually have?
- How many tasks, workers, or callbacks are pending in the runtime?
- How many handles/descriptors are open, and what types are they?
- How many connections are active, idle, waiting, or held in pools?
- Which resources are held longer than expected?
- How far is current usage from quotas?
- Is growth driven by normal load, intentional pooling/caching, or a resource leak?

This lesson belongs to the **Runtime Observability** chapter of **RUNTIME_FUNDAMENTALS** — understanding language-agnostic runtime behavior. Runtime in this module means the runtime of **programs and software in general**, not belonging to a single programming language.

**Main idea:** resource counts are important signals, yet insufficient on their own to draw conclusions. You must examine resource type, owner, state, lifetime, creation/release rates, and limits at the runtime, process, OS, container, or external service layers.

## 2. What Does "Held Resource" Mean?

A resource is considered held while a component still owns, references, leases, registers, or bears responsibility for releasing it. That resource may be active, waiting, idle in a pool, or forgotten.

Examples:

- Running or waiting threads.
- Tasks sitting in a queue or waiting on I/O.
- Open file descriptors/socket handles.
- Database connections checked out by requests or sitting idle in a pool.
- Uncancelled timers, event subscriptions, or I/O registrations.
- Retained buffers, objects, native allocations, or memory mappings.
- Unreleased locks, leases, child processes, or GPU resources.

"Held" does not necessarily mean consuming CPU. An idle socket, a waiting lock, or a pooled connection still occupies resources and can impact limits.

## 3. No Single Number Represents All Resources

A system has many resource types and management layers. Do not sum them into one generic number and treat it as a health indicator.

| Group | Example Counts to Observe |
| --- | --- |
| Execution | Processes, kernel threads, runtime workers, tasks/coroutines |
| Handles and descriptors | Files, sockets, pipes, events, process handles, device handles |
| Connections | Active connections, idle pool connections, in-flight requests, remote sessions |
| Synchronization and events | Locks, semaphores, timers, callbacks, event registrations |
| Memory | Live objects, heap regions, native allocations, buffers, mappings |
| I/O and devices | Pending requests, queue entries, GPU contexts, device buffers |
| Child processes | Child processes, pipes, unreaped exits |
| External services | Database leases, broker sessions, distributed locks, API quotas |

Every metric requires a clear unit, scope, and definition. For example, `connections = 120` must specify whether that means 120 established sockets, 120 connections in a pool, or 120 active requests.

## 4. Distinguish Runtime Resources from OS Resources

A runtime may manage tasks, workers, objects, timers, or wrappers. The operating system manages processes, kernel threads, memory pages, descriptors, sockets, and kernel objects. A runtime resource may back an OS resource, yet counts at the two layers need not match.

Example:

~~~text
Application
    |
    +--> 5,000 logical tasks
    |
    +--> Runtime scheduler
              |
              +--> 24 worker threads
                         |
                         v
                    OS kernel threads
~~~

A runtime task may not occupy its own kernel thread. Likewise, a runtime connection wrapper may not correspond to a new socket if it represents a lease from a pool.

When observing, name metrics after their exact layer: `runtime_task_count`, `worker_thread_count`, `process_os_thread_count`, or `open_socket_count`.

## 5. Tasks, Workers, and Kernel Threads

Three concepts are often lumped together as "threads":

- **Task/coroutine/fiber:** logical unit of work managed by the runtime or scheduler.
- **Runtime worker:** execution entity typically used by the runtime to execute tasks.
- **Kernel thread:** thread visible to the OS scheduler and granted CPU time.

A runtime can multiplex many tasks onto a pool of workers. A worker often maps to a kernel thread, though exact mapping depends on the implementation.

### Why Count Them Separately?

If task count rises while kernel thread count stays flat, the issue may lie in backlogs or tasks waiting on I/O. If kernel threads spike rapidly, the runtime or a library may be spawning threads unboundedly. The two cases require different diagnostic approaches.

## 6. Task Count and Queue Depth

Task count indicates how many logical work units the runtime currently manages. Queue depth indicates how many work units are waiting in a specific queue.

Distinguish:

- Running tasks.
- Runnable tasks waiting for a worker.
- Tasks waiting on I/O or timers.
- Completed tasks not yet collected.
- Cancelled tasks whose cleanup has not finished.
- Tasks kept alive by continuations/callbacks.

A large task count can be normal if most are awaiting long-lived events. Continuously rising queue depth with flat throughput usually indicates consumers cannot keep pace with producers.

## 7. Worker Count and Worker Utilization

Worker count only indicates how many workers are configured or currently exist. It does not indicate whether workers are doing useful work effectively.

Combine:

- Worker count.
- Busy/idle worker count.
- Worker utilization.
- Queue depth.
- Queue wait time.
- Task execution time.
- Worker creation/destruction rate.

High worker count with low utilization may stem from an oversized pool or blocked work. Low worker count with high queue wait may indicate an undersized pool or workers tied up by long operations.

## 8. Process Kernel Thread Count

OS thread count reports how many kernel threads belong to the process at measurement time. This is an important indicator because each thread can consume:

- Stack reservation/commit.
- Kernel bookkeeping.
- Scheduler state.
- Thread-local storage.
- Runtime/driver state.

Rising thread count is not necessarily a leak. Runtimes may grow worker pools with load and retain them for reuse. Inspect trends, pool limits, thread names/categories, and lifetimes.

### Thread Count Does Not Equal CPU Parallelism

A process with 100 threads capped at a 2-CPU quota can still only execute roughly 2 CPUs worth of parallel work. High thread counts can raise context switching and memory overhead without increasing throughput.

## 9. Thread State and Wait Time

Total thread count should be broken down by state if the OS/runtime supports it:

- Running or runnable.
- Waiting/sleeping.
- Blocked on lock/condition.
- Waiting on I/O.
- Waiting on timer.
- Stopped or terminating.

State names and counting methods differ across OSes. A single snapshot shows only an instant; take multiple samples to tell long-stuck threads from brief waits.

Threads blocked long on locks can raise latency despite low CPU usage. Threads runnable yet unscheduled point to CPU contention or quota throttling.

## 10. What Is a Handle?

A **handle** is a value or token used to reference a resource managed by the OS, runtime, or a subsystem. A handle can be an integer, opaque pointer, object reference, or identifier depending on the API.

The word "handle" has several meanings:

- An OS handle to a kernel object.
- A file descriptor on Unix-like OSes.
- A runtime handle pinning or referencing an object or native resource.
- An application handle to a connection, session, or pool entry.
- A device handle supplied by a driver/API.

Thus, a "handle count" metric must clarify which kind of handle is counted and from which layer.

## 11. File Descriptors and OS Handles

On Unix-like OSes, a file descriptor is typically an integer index into a process descriptor table. It can represent a file, socket, pipe, event, or certain kernel objects.

On Windows, a `HANDLE` is a reference value to an OS-managed object such as a file, process, thread, event, or other resource.

These models are not strictly equivalent:

- A descriptor can point to a shared open file description after `dup`/`fork`.
- A Windows handle references a kernel object via a handle table.
- Not all kernel resources are represented by the same handle type.
- Runtime wrappers may hold or share underlying OS handles.

Do not compare Unix descriptor counts with Windows total handle counts as if they measured identical resource sets.

## 12. Runtime Handles and Object References

Some runtimes use handle tables or reference wrappers to prevent objects from moving or being reclaimed while native code uses them. Some APIs use opaque handles to represent runtime-managed resources.

A runtime handle can:

- Keep an object alive across a native boundary.
- Allow accessing an object from a callback.
- Represent a native allocation or resource.
- Hold an association to an OS handle.
- Serve as a token requiring explicit release after use.

Runtime handle count does not necessarily equal object count or OS handle count. Read the API contract to understand what a handle retains and when it must be released.

## 13. File Handles and File Lifecycles

A file wrapper may manage buffering, encoding, and read/write state; underneath, the OS allocates a descriptor/handle.

Observe:

- Open file count.
- Descriptor/handle count.
- Runtime stream/wrapper count.
- File open rate and close rate.
- Median or percentile open duration.
- Pending file operations.
- Open/close/flush errors.

High open file counts can be normal for file-serving servers or descriptor caches. However, if the open rate consistently exceeds the close rate and counts fail to return to baseline after load subsides, inspect cleanup logic.

## 14. Socket Handles and Network Connections Are Not Identical

A socket is an OS-managed communication endpoint. A connection is a logical/protocol communication relationship between peers. A socket may be unconnected, listening, established, or closing; an application connection may be backed by multiple sockets in proxy/tunnel models.

Common socket states:

- Listening.
- Connecting.
- Established.
- Half-closed.
- Closing.
- Closed.

TCP also has kernel states such as `TIME_WAIT`. `TIME_WAIT` can persist after the process closes its socket descriptor; therefore, host TCP connection state counts need not equal open socket handles in the process.

## 15. Distinguishing Connection, Session, Lease, and Request

Layers commonly grouped under "connection":

| Concept | Meaning |
| --- | --- |
| Application connection | Logical relationship between application and peer |
| Transport socket | OS socket used to transmit data |
| Pool connection | Connection retained by a pool for reuse |
| Pool lease/checkout | Permission to borrow a connection for a period |
| Protocol session | Session state at the protocol or server layer |
| In-flight request | A request currently executing over a connection |
| Remote session | State retained by an external server/service |

One HTTP connection can serve multiple requests. One request can traverse proxies and multiple connections. A pooled database connection may sit idle yet still hold a session on the database server.

## 16. Connection Pools: Active, Idle, and Leased

Connection pools commonly track these groups:

- **Total:** total connections managed by the pool.
- **Active/leased:** currently checked out by consumers.
- **Idle/available:** ready for reuse.
- **Pending/waiting:** requests waiting to acquire a connection.
- **Creating:** connections currently being established.
- **Closing/expired:** connections being closed or evicted from the pool.

Example:

~~~text
Pool maximum: 40
    total:      32
    active:     18
    idle:       14
    pending:     7
~~~

A pending count can exist even while total is below maximum if connections are still being created, marked invalid, or subject to separate pool limits. Understand the metric semantics of the specific pool.

## 17. Connection Lifetime and Timeouts

Connections can outlive individual requests:

- Pools retain idle connections for reuse.
- Servers retain sessions per idle timeouts.
- Proxies or load balancers close connections after an interval.
- Connections rotate per maximum lifetime.
- A lease is held too long because a request or transaction has not completed.

Measure:

- Connection age.
- Idle age.
- Lease duration.
- Time to establish.
- Time waiting for pool.
- Time since last I/O.
- Timeout/eviction/validation counts.

A long-lived idle connection is not automatically a leak if the pool enforces clear policies and bounds. An overly long active lease may show a consumer forgot to return the connection or hung.

## 18. Resources Beyond Threads, Handles, and Connections

For a complete picture, consider:

- Timers and scheduled callbacks.
- Event subscriptions and I/O registrations.
- Locks, semaphores, and conditions.
- Child processes.
- Memory buffers and native allocations.
- Memory mappings.
- Queue entries and messages.
- GPU/device contexts.
- Database transactions and distributed leases.
- Temporary files and mounts.

Not every type has a simple OS counter. Runtime or application instrumentation may be needed.

## 19. Ownership and Resource Creation Sites

Counting resources is not enough to identify who is responsible. A useful metric should tie resources to owners or subsystems:

- Component that created the resource.
- API/call site that opened it.
- Related request/job or tenant where appropriate.
- Pool or scope owning the resource.
- Creation timestamp and expected cleanup time.
- Reason the resource has not been released.

Do not label time-series metrics with every request ID or user ID because cardinality can grow without bound. Use trace/log sampling or controlled resource snapshots to locate specific owners.

## 20. Current Count, Creation Rate, and Release Rate

A count is a gauge: a value that can rise and fall over time. To understand trends, add rates:

- Open/create rate.
- Close/release rate.
- Allocation/free rate.
- Thread start/exit rate.
- Connection acquire/release rate.
- Task enqueue/dequeue/completion rate.

If current counts rise, compare creation rate to release rate. Over a steady interval, if creation persistently exceeds release, backlog/inventory grows.

~~~text
resource_count(t)
    = previous_count
    + created
    - released
    + imported_or_transferred
    - invalidated
~~~

This is a general model; some resources may be shared, transferred, or automatically reclaimed by the OS.

## 21. Snapshots and Time Series

Two complementary observation views:

- **Snapshot:** captures state at an instant, potentially including resource type, owner, age, and stack/call site.
- **Time series:** records count/rate/latency over time to reveal trends, spikes, seasonality, and load correlation.

Snapshots help while an incident is active; time series help show when it started and whether it recurs.

A snapshot should not be treated as complete truth about full lifetimes: a resource may have just been created or closed immediately after capture.

## 22. Resource Age and Lifetime Distribution

High counts can be normal if resources are created and closed quickly. Low counts can still hide a handful of resources held indefinitely.

Observe:

- Current age of open resources.
- Median, p95, and p99 lifetimes upon release.
- Count of resources exceeding expected lifetime.
- Count of overdue leases/locks/tasks.
- Count of resources lacking clear owners.

For instance, typical connection leases may last tens of milliseconds, while a cluster of leases lasting minutes points to hung requests or missing cleanup.

## 23. Comparing Against Quotas and Headroom

Counts are only meaningful compared to limits:

- Open descriptor count / descriptor limit.
- Thread count / process thread limit.
- Total connections / pool maximum.
- Memory usage / container memory limit.
- Child process count / PID limit.
- Queue depth / queue capacity.

**Headroom** is the remaining resource capacity before hitting a limit. It can be expressed as:

\[
\text{headroom} = \text{limit} - \text{current usage}
\]

With dynamic or multi-layered quotas, obtain the effective limit at measurement time. Do not use a runtime-configured maximum if the OS or container enforces a lower cap.

## 24. Thread Metrics to Monitor

A thread/task metric set may include:

| Metric | Meaning |
| --- | --- |
| `process_thread_count` | Number of OS threads belonging to the process |
| `runtime_worker_count` | Number of runtime workers |
| `runtime_task_count` | Number of tasks/coroutines managed by the runtime |
| `runnable_task_count` | Tasks ready yet waiting for a worker |
| `blocked_thread_count` | Threads blocked per available classification |
| `worker_busy_ratio` | Ratio of busy workers |
| `task_queue_depth` | Number of waiting tasks |
| `queue_wait_duration` | Time waited before a task starts executing |
| `thread_start_rate` | Thread creation rate |
| `thread_exit_rate` | Thread termination rate |

Not every runtime/OS exposes all metrics. Clearly document sources and definitions.

## 25. Handle Metrics to Monitor

Depending on the platform, monitor:

- Total descriptors/handles for the process.
- Handle counts by type if provided by the OS.
- Open file descriptors.
- Socket descriptors and socket states.
- Runtime native handle count.
- Handles created/closed over time.
- Age of open handles.
- Failures creating new resources due to exhausted quotas.

Break down by resource type whenever possible rather than relying only on total count. Total handles might grow legitimately with a socket pool while leaked file descriptors hide inside a small subgroup.

## 26. Connection Metrics to Monitor

For connection pools or network services, collect:

- Total, active, idle, pending, and creating.
- Connection acquire/release rate.
- Pool wait duration.
- Connection establishment duration.
- Connection age and idle age.
- Timeouts, resets, validation failures, and evictions.
- In-flight request count.
- Remote server session count if observable.

Do not sum socket counts, pool connection counts, and request counts into one total because they measure different layers.

## 27. Metrics for Held Resources

A held-resource metric set may include:

- Timer count and overdue timer count.
- Event subscription count.
- Pending I/O count.
- Lock waiters and lock hold duration.
- Child process count and process age.
- Native memory/buffer bytes.
- Temporary file count/bytes.
- GPU allocation/context count.
- Active transaction/lease count.

For resources lacking built-in counters, add instrumentation at creation/release APIs. Instrumentation must handle exceptions, cancellations, and ownership transfers so counters do not drift.

## 28. Combining Count, Rate, Latency, and Errors

A high count is not necessarily a problem. Combine:

- **Count:** how many are currently held?
- **Rate:** how fast are they created/released?
- **Latency:** how long are resources waited on or held?
- **Errors:** are creation/close/checkout operations failing?
- **Saturation:** how much headroom remains?
- **Workload:** did request rate, concurrency, and traffic rise proportionally?

For example, connection counts rising with request rate and falling after a traffic spike can be normal. Connection counts rising steadily while request rate is flat and release rate is low warrants investigation.

## 29. Dashboards and Presentation

Dashboards should present both current values and trends:

- Counts over time.
- Counts versus quota/maximum.
- Create and release rates on the same time axis.
- Age/lifetime percentiles.
- Queue depth and wait duration.
- Error/timeout rates.
- Workload throughput and latency for correlation.

Break down by process, instance, pool, or resource type. Avoid generating thousands of series keyed by request ID, connection ID, or filename.

A good dashboard helps operators answer: "Which resource is growing, since when, on which instance, is it approaching limits, and did load change simultaneously?"

## 30. Setting Thresholds and Alerts

Do not alert solely on an absolute count. Consider:

- Percentage of quota used.
- Growth rate over a time window.
- Projected remaining headroom.
- Duration spent above threshold.
- Error rates when creating resources.
- Queue wait or latency rising alongside counts.
- Hourly/daily or workload-adjusted baselines.

For example, alert when descriptor usage exceeds 80% of its limit for several minutes and continues rising; set another alert when active pool connections hit maximum alongside rising pending waits. Real thresholds must fit the environment's load and headroom.

## 31. Distinguishing Intentional Pools/Caches from Resource Leaks

Pools and caches intentionally retain resources to reduce recreation overhead. Retaining resources is not automatically a leak.

A valid pool typically has:

- A maximum size or quota.
- An idle timeout or eviction policy.
- An acquire/release contract.
- Active/idle/pending metrics.
- Defined shutdown/close behavior.

A valid cache typically has:

- A capacity or memory budget.
- An eviction policy.
- TTL or invalidation rules.
- Hit/miss/eviction metrics.

Suspect a leak when resources are unbounded, fail to be released after consumers finish, or grow continuously in count/age independent of workload.

## 32. Signs of Thread Leaks and Thread Starvation

**Thread leaks** may show:

- Kernel thread counts increasing with each request/job.
- Threads failing to drop after load finishes.
- Many threads sharing identical stacks waiting on the same condition.
- Thread creation failures or memory pressure from stacks.

**Thread starvation** differs from leaks:

- Thread counts may stay stable.
- All workers are busy or blocked.
- Task queues and queue waits grow.
- Throughput fails to keep up with incoming work.

During investigation, take thread dumps/snapshots, inspect stacks/states, identify owners, and compare thread start/exit rates against workload.

## 33. Signs of Handle Leaks

Handle leaks may show:

- Descriptor/handle counts rising over time.
- Open files/sockets failing to drop after requests finish.
- Failures creating new files/sockets/events upon hitting limits.
- One handle type growing faster than others.
- Resource ages exceeding expected lifetimes.

Diagnostic workflow:

1. Categorize handles by type if supported by the OS.
2. Capture a list of handles/descriptors during the incident.
3. Locate paths, object types, or call sites if the tool provides them.
4. Cross-check creation and cleanup components.
5. Audit exception/cancellation paths.
6. Check duplicated/inherited handles and ownership.

Do not close a handle merely because it looks old without knowing its owner; it may still be actively used by a valid operation.

## 34. Signs of Connection Leaks or Pool Exhaustion

Symptoms:

- Active pool count hits maximum and pending count rises.
- Lease durations rise abnormally.
- Connections are not returned after transactions/requests finish.
- Too many idle connections or missing eviction.
- Socket count grows even when application request rate stays flat.
- Database/server reports sessions exceeding quota.

Distinguish:

- **Connection leak:** consumers borrow connections without returning/closing per contract.
- **Pool undersizing:** pool is smaller than needed concurrency.
- **Slow dependency:** connections are held longer because queries/remote services are slow.
- **Idle retention:** pool intentionally retains connections.
- **Network state accumulation:** kernel or middleboxes keep socket states after application close.

Each cause needs a different fix; increasing pool maximum can worsen the issue if the root cause is a leak or slow dependency.

## 35. Capturing Resource Snapshots and Finding Owners

When counts are abnormal, a resource snapshot can record:

- Resource type.
- Internal identifier or handle value if safe.
- Owner component/pool.
- Creation timestamp and age.
- Current state.
- Sampled allocation/open call site or stack trace.
- Sampled association with a request/job.

Not every OS/runtime supplies all of these details. Combine process inspection, runtime diagnostics, profilers, tracing, and application instrumentation.

### Snapshots Must Be Protected

Handle values, paths, command lines, connection endpoints, or stack traces can expose sensitive info. Restrict access, retention, and collected fields to investigative needs.

## 36. Instrumentation and Counting Drift

If counting resources inside an application, counters must update accurately along every path:

- Successful creation.
- Creation failing mid-way.
- Successful close/release.
- Close/release error.
- Ownership transfer.
- Duplication/sharing.
- Cancellation or timeout.
- Process shutdown.

Incrementing a counter before creation succeeds without rolling back on failure causes drift. Decrementing twice on idempotent closes makes metrics negative or artificially low.

Under concurrency, update counters thread-safely and clearly define when counts take effect.

## 37. Sampling, Cardinality, and Observation Cost

Detailed observation can introduce overhead:

- Thread dumps pause or slow down a process briefly.
- Enumerating all handles can be expensive.
- Capturing stack traces on every allocation increases CPU and memory usage.
- Labeling by resource ID creates huge cardinality.
- Tracing every connection event increases storage.

Use:

- Continuous aggregate metrics.
- Snapshots triggered on thresholds or incidents.
- Sampled stack traces.
- Ring buffers or time-bounded traces.
- Low-cardinality labels such as instance, pool, and resource type.
- Access controls and retention policies for detailed data.

The goal is sufficient investigative data without degrading the system merely by observing it.

## 38. Composite Example: API Service Using Workers and a Database Pool

An API service receives requests, enqueues tasks, runs them on workers, and accesses a database:

| Indicator | Example Value | How to Read It |
| --- | ---: | --- |
| Kernel threads | 28 | OS threads belonging to the process |
| Runtime workers | 20 | Runtime workers currently available |
| Tasks | 640 | Total tasks managed by the runtime |
| Runnable queue | 110 | Tasks waiting for a worker |
| Open OS handles | 310 | Handles/descriptors per OS accounting |
| Pool total | 32 | Connections managed by the pool |
| Pool active | 32 | Connections currently leased |
| Pool idle | 0 | No idle connections remaining |
| Pool pending | 75 | Requests waiting for a connection |
| Active requests | 140 | Requests currently being processed |

These figures point to two areas to inspect: the worker queue is backing up, and the database pool is saturated. Check whether workers are blocking while waiting for the database, whether lease durations grew, whether query latency is high, and whether connections are returned after transactions.

Simply increasing worker count can increase the number of requests waiting on the database. Identify the bottleneck before raising concurrency.

## 39. Workflow for Diagnosing Abnormal Resource Growth

1. **Identify the metric:** thread, task, handle, socket, pool connection, or another resource?
2. **Identify the layer:** runtime, process, OS, container, or external service?
3. **Check the definition:** does it count active, idle, pending, total, or cumulative?
4. **Compare to baseline:** does the count match request rate or workload?
5. **Inspect create/release rates:** does creation rate exceed release rate?
6. **Inspect age/lifetime:** do any resources outlive expected lifetimes?
7. **Compare against quotas:** how much headroom remains, and at which layer is the effective limit?
8. **Take snapshots:** determine owners, states, and call sites if possible.
9. **Correlate latency/errors:** are queue waits, timeouts, allocation failures, or syscall errors rising?
10. **Audit lifecycles:** do exceptions, cancellations, timeouts, and shutdowns clean up properly?
11. **Check dependencies:** is a pool, remote service, or kernel retaining resources longer?
12. **Make controlled changes:** fix ownership/limits/timeouts and verify counts return to baseline.

## 40. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Thread count equals task count." | Runtimes can multiplex many tasks onto a pool of kernel threads. |
| "More threads always make programs faster." | Extra threads can increase context switching, stack memory, and contention. |
| "Handle count is a single resource type." | Handles have multiple meanings depending on OS, runtime, and API. |
| "File descriptor count equals open file count." | Descriptors can represent sockets, pipes, and other objects; one file can also have multiple descriptors. |
| "Socket count equals connection count." | Sockets may be listening/unconnected/closing; connections and requests exist at different layers. |
| "Idle pool connections are leaks." | Pools retain bounded idle connections for reuse. |
| "A stable count means no leaks." | A small number of resources held indefinitely can still be a leak or cause starvation. |
| "A rising count means a leak." | Higher load or valid pool expansion also raises counts. |
| "One snapshot is enough." | Time series, rates, and lifetimes are needed to spot trends. |
| "Raising limits always fixes resource exhaustion." | It may merely delay a leak or exhaust host resources faster. |
| "Low thread count means CPU is not saturated." | Workers can be busy, queues long, or the process throttled by quota. |
| "The OS closes all resources immediately when the app drops references." | Many wrappers/handles require explicit cleanup; losing a reference does not mean the resource is released. |

## 41. Self-Check

**Question 1.** Why distinguish tasks, workers, and kernel threads?

**Question 2.** Which resources can a file descriptor represent on a Unix-like OS?

**Question 3.** Why can OS socket counts differ from connection pool counts?

**Question 4.** What do active, idle, and pending mean in a connection pool?

**Question 5.** Why should counts be combined with create/release rates and resource age?

**Question 6.** How do you distinguish a thread leak from thread starvation?

**Question 7.** Why is a pool retaining idle connections not necessarily a leak?

**Question 8.** Which metrics help detect connection pool exhaustion?

**Question 9.** Why should you avoid attaching every resource ID as a metric label?

**Question 10.** When resource counts climb steadily while request rate is flat, in what order should you investigate?

### Suggested Answers

1. Tasks are logical work, workers are runtime execution units, and kernel threads are OS-scheduled resources; their counts and lifecycles differ.
2. Files, sockets, pipes, events, and certain other kernel objects depending on the OS.
3. Pools count logical connections/leases per abstraction; the OS counts sockets/handles and retains kernel TCP states after descriptors close.
4. Active means currently borrowed, idle means ready for reuse, and pending means consumers are waiting to acquire a connection.
5. Counts are snapshots; rates show creation/closing, and age reveals long-held resources. Combining them distinguishes normal load from leaks.
6. Leaks typically show rising thread counts that fail to drop after load subsides; starvation may keep counts stable while workers block/stay busy and queue wait rises.
7. Pools intentionally retain connections to cut recreation costs if bounded by max size, idle timeouts, and cleanup policies.
8. Pool total/maximum, active, idle, pending, acquire wait, lease duration, timeouts, and connection establishment failures.
9. Cardinality/time-series storage can grow unboundedly; use aggregate metrics alongside sampled snapshots/traces to locate specific resources.
10. Identify layer/metric semantics, compare baseline, check create-release rates, ages, quotas/headroom, snapshot owners/call sites, then inspect cleanup and dependencies.

## 42. Key Takeaways

When observing resource counts, ask:

1. **What is being counted?** Tasks, workers, kernel threads, OS handles, runtime handles, sockets, connections, or requests?
2. **At which layer?** Runtime, process, kernel, container, pool, or external service?
3. **Which states are included?** Active, idle, pending, blocked, closing, or cumulative?
4. **Who holds the resource?** Which component, request, pool, thread, process, or remote service?
5. **How long does it live?** Do ages/lifetimes exceed the contract?
6. **How fast is it changing?** Do create/open/acquire rates balance release/close rates?
7. **How much headroom remains?** What are the effective limits and quotas at each layer?
8. **What accompanying signals exist?** Queue wait, latency, timeouts, CPU throttling, or allocation failures?
9. **Can snapshots be captured safely?** Can owners/call sites be captured without exposing sensitive data?

Counts of threads, handles, connections, and held resources must be observed according to exact definitions and management layers. Tasks are not kernel threads; runtime wrappers are not OS handles; pool leases are not sockets or remote sessions. Counts should be paired with create/release rates, ages/lifetimes, active/idle/pending states, quotas/headroom, and workload. Bounded pools and caches retain resources legitimately; rising counts are not automatically leaks, nor do flat counts prove every resource is cleaned up.

For **program and software runtimes in general**, combining metrics, time series, resource snapshots, and ownership identifies thread/handle/connection leaks, reveals pool exhaustion and starvation, clarifies real resource limits, and enables fixing the true cause rather than merely raising quotas.
