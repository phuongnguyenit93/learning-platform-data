# CPU, Memory, Threads, Open Files, Sockets, and Storage Capacity

A program can be written correctly and still fail to operate when environmental resources are exhausted. CPU running out of processing time, memory exceeding limits, thread counts growing too high, full file descriptor tables, inability to open more sockets, or disks running out of space can all cause requests to fail. These limits do not occur only on small machines; they also exist on large servers, in containers, on embedded devices, and in systems running multiple competing workloads.

A runtime needs to use resources in a controlled way: knowing which resources are currently held, whether limits sit at the process or host level, when to reject new work, how to reclaim resources, and how to recover when an operation fails midway. Monitoring only CPU or RAM is not enough, because file handles, sockets, threads, inodes, quotas, and buffers can also become bottlenecks.

In the **RUNTIME_FUNDAMENTALS** module, this lesson examines resources at the level of programs and software in general, independent of any specific programming language. Specific APIs depend on the operating system, runtime, and deployment environment; the principles of budgets, limits, lifecycles, and load control apply broadly.

## 1. What Is a Resource?

### 1.1. Resources Are What a Program Needs to Perform Work

A **resource** is a finite capability or object that a program uses while running. Examples:

- CPU time to execute instructions.
- Memory to hold code, data, stacks, heap, and buffers.
- Threads or execution slots to process work concurrently.
- File descriptors or handles to access files and OS objects.
- Sockets and network ports to communicate.
- Storage capacity to store data, logs, caches, and temporary files.
- Network bandwidth and I/O throughput.
- Connection pools, queue slots, or shared devices.

A resource may be shared across multiple processes or belong to a single process. Some resources are measured by count, others by capacity, time, or rate.

### 1.2. Resources Are Always Finite

Limits can come from:

- Physical hardware.
- The operating system and kernel.
- Process configuration.
- User/session limits.
- Containers or cgroups.
- Orchestrators or service managers.
- Filesystem or service quotas.
- Runtime or application policies.

A machine with plenty of RAM can still run a container constrained to a low memory limit. A host with many CPU cores can still grant a small CPU quota to a workload.

### 1.3. Resource Limits and Capacity

- **Capacity** is the capability that can be provided within a scope and at a given time.
- **Limit** is the maximum threshold or policy restricting usage.
- **Usage** is the amount of resource currently being consumed.
- **Headroom** is the remaining capacity before hitting the limit.

An application may work well when usage is low yet become unstable when headroom nears zero. Therefore, knowing only the maximum limit without tracking current usage and growth trends is insufficient.

### 1.4. Scope of Limits

Limits can be applied at multiple scopes:

| Scope | Examples |
|---|---|
| Task/request | Deadline, memory budget, or retry count for an operation |
| Worker/thread | Concurrent work count or stack size |
| Process | Address space, handle count, CPU/memory policy |
| User/session | Number of processes, files, or quotas |
| Container/cgroup | CPU quota, memory limit, PID limit |
| Host | CPU cores, RAM, file table, disk capacity |
| Cluster/service | Total replicas, connection budget, storage quota |

When investigating errors, identify the right scope. A process may still have resources while the container has hit its quota; the container may still have quota while the host is overloaded.

## 2. Resources and Lifecycles

### 2.1. Resources Are Acquired, Used, and Released

A basic lifecycle:

~~~text
Request resource
      │
      ▼
Acquire / allocate
      │
      ▼
Use resource
      │
      ▼
Close / release
      │
      ▼
Resource returns to pool or system
~~~

If not released on time, a resource may be held longer than needed. If released too early, another component may access a closed resource. Clear ownership and lifetime must be defined.

### 2.2. Leaks and Exhaustion

- **Resource leak:** a resource is allocated or opened but not freed when no longer needed.
- **Resource exhaustion:** available resources are insufficient to satisfy new requests.

A leak can lead to exhaustion over time. However, exhaustion can also occur without a leak—for example, due to a sudden workload spike or capacity configured too low.

### 2.3. Short-Lived and Long-Lived Resources

Some resources are needed only within a single request, such as buffers or file handles. Some are held for the entire process lifetime, such as listener sockets or connection pools. Some must persist across restarts, such as data on disk.

The longer the lifetime, the higher the cost of holding the resource and the greater the risk of accumulation.

### 2.4. Ownership

Every resource should have an owner or management rules:

- Which component creates or opens it?
- Which component may use it?
- Who is responsible for closing it?
- Can it be shared concurrently?
- What happens when the owner is destroyed?
- If cleanup fails, who handles it?

Clear ownership helps avoid double close, use-after-close, and resource leaks.

## 3. CPU Time and CPU Capacity

### 3.1. CPU Time

CPU time is the time a processor actually spends executing work for a process or thread. It differs from wall-clock time, which is the elapsed time from start to finish.

For example, a request might take 2 seconds of wall-clock time but use only 100 ms of CPU; the rest may be spent waiting on a database or network.

### 3.2. CPU-Bound Workloads

A CPU-bound workload spends most of its time computing. When CPU capacity saturates, new requests must wait or are delayed.

Symptoms may include:

- High CPU utilization over extended periods.
- Growing run queues.
- Latency increasing as concurrency rises.
- Throughput failing to increase even when adding workers.

### 3.3. CPU Quotas and Throttling

In quota-constrained environments, a workload may be allowed a certain amount of CPU time per period. When it uses up its quota, it may be throttled until the next period.

Consequently, the number of CPU cores visible inside a container does not necessarily reflect the full CPU time granted. A workload might see multiple logical CPUs while having a quota equivalent to only a fraction of a core.

### 3.4. CPU Affinity and Placement

Some environments restrict which CPUs a process or thread can run on. CPU affinity, NUMA placement, and scheduler policies can affect locality and latency.

Optimizing affinity helps only when topology and workload are understood. Pinning threads to unsuitable cores can reduce load-balancing effectiveness.

### 3.5. Context Switching

When the CPU switches from one thread/process to another, the system must save and restore the execution context. Context switching is necessary, but too much of it creates overhead.

Creating too many threads does not equate to increasing compute capacity. If runnable threads far exceed CPU capacity, they can contend and increase latency.

### 3.6. CPU Budgets

An application can set budgets at the task or request level:

- Maximum deadline.
- Instruction/time budget for jobs.
- Concurrency limits.
- Retry count limits.
- Priority levels or workload classes.

Budgets prevent a single task from monopolizing resources indefinitely and protect other work.

## 4. Memory

### 4.1. Process Memory Consists of Multiple Regions

Process memory is not just the heap. It can include:

- Code and static data.
- Thread stacks.
- Managed heap if the runtime manages objects.
- Native heap and allocator arenas.
- Memory-mapped files.
- Shared memory.
- JIT code cache.
- Direct buffers and regions allocated by native libraries.
- Runtime and library metadata.

A dashboard showing only the managed heap can miss native memory or stacks.

### 4.2. Virtual Memory

Operating systems typically provide a virtual address space for each process. A virtual address does not mean every byte is occupying physical RAM. A region can be reserved without being committed or accessed yet.

Common concepts:

- **Virtual size/address space:** the address range mapped or reserved by the process according to system measurement.
- **Resident memory/RSS:** the portion of pages currently resident in RAM as defined by the operating system.
- **Committed memory:** the amount of memory the system has committed to back according to its management mechanism.
- **Working set:** the set of pages actively in use according to a specific measurement definition.

Metric names and semantics can vary across OSes and tools.

### 4.3. Heap and Stack

- **Heap:** typically used for data with dynamic lifetimes or shared across parts of a program.
- **Stack:** typically used for call frames, local state, and thread control information.

The heap can grow due to allocations or long-lived objects. Stacks can grow due to call depth or the combined stack sizes of many threads. A process can run out of memory from many small stacks adding up even when the heap is not large.

### 4.4. Managed and Native Memory

A runtime may manage its own heap while native libraries still allocate memory outside that heap. A process using a managed runtime can hit OOM even with low heap metrics if native allocations, direct buffers, code caches, or memory mappings grow large.

### 4.5. Memory Limits and OOM

Memory limits can be applied to processes, containers, or hosts. When exceeded:

- Allocations can fail.
- The runtime can throw an error or report an out-of-memory state.
- The operating system can terminate the process.
- The container can be OOM-killed.
- The system can page/swap and slow down severely before termination.

Do not assume every environment returns a catchable allocation error allowing the program to continue. An OOM killer or forced termination may give the application no chance to clean up.

### 4.6. Memory Pressure

Memory pressure occurs when memory demand approaches or exceeds capacity. The system may have to reclaim caches, page, compact the heap, or run GC more frequently.

Symptoms:

- Increased latency due to GC or page faults.
- Increased swap activity.
- Failed allocations.
- Process kills.
- Decreased throughput even when CPU is not saturated.

### 4.7. Memory Leaks and Retention

A memory leak is not merely failing to free a memory region. In a GC runtime, objects can still be kept reachable by caches, listeners, callbacks, global collections, or reference cycles that the collector cannot reclaim under that model.

Distinguish between:

- High allocation rate where objects are reclaimed normally.
- Growing retained memory due to long-lived objects.
- Native leaks outside the managed heap.
- Fragmentation reducing usable memory space.

### 4.8. Memory Budgets

A memory budget should account for:

- Heap or managed objects.
- Native allocations.
- Thread stacks.
- Code cache and runtime metadata.
- Buffers and queues.
- Memory mappings/shared memory.
- Headroom for bursts and cleanup operations.

Setting the heap equal to the entire memory limit leaves no room for off-heap components.

## 5. Threads and Execution Slots

### 5.1. Threads Are Resources

A thread is an execution unit with state and management overhead. Each thread may require a stack, kernel bookkeeping, scheduling, and TLS. Increasing thread count can increase memory usage and contention.

### 5.2. Thread Count Does Not Equal Useful Concurrency

An application with 1,000 threads does not necessarily process 1,000 tasks efficiently. If the CPU only has capacity for a few threads running simultaneously, the rest must wait.

For I/O-bound workloads, more threads can help if most are waiting, yet limits are still needed to avoid memory and scheduler overhead.

### 5.3. Thread Pools

A thread pool reuses a group of threads instead of creating a new thread per task. A pool can bound worker count and coordinate queues.

Parameters to manage:

- Core/minimum worker count.
- Maximum worker count.
- Queue capacity.
- Idle timeout.
- Task deadline.
- Rejection/backpressure policy.

A pool without a queue limit can accumulate an unbounded number of waiting tasks and cause memory exhaustion.

### 5.4. Stack Size

Each thread typically requires its own stack. A stack size that is too large increases virtual memory reservations or committed memory; one that is too small can cause stack overflow when call depth or local allocations are large.

Do not change stack size arbitrarily without understanding the runtime, OS, and workload.

### 5.5. Thread Leaks

A thread leak occurs when threads are created but never terminate even though no useful work remains. Threads can be held by blocking I/O, deadlocks, loops without cancellation, or executors that are never shut down.

### 5.6. Process and Thread Limits

The OS or container may limit the number of processes/tasks. A runtime creating many threads can hit the PID/task limit even while CPU and RAM remain available.

When thread creation fails, the application must treat it as a resource exhaustion condition rather than retrying thread creation infinitely.

### 5.7. Concurrency Budgets

A concurrency budget should be based on the bottleneck:

- CPU-bound: the number of CPU-running workers is usually close to usable CPU capacity.
- I/O-bound: more concurrent tasks may be needed, but connections, memory, and downstream capacity must be bounded.
- Mixed workloads: pools can be separated by work type so one group does not starve another.

There is no single optimal thread count for every system.

## 6. File Descriptors and Handles

### 6.1. What Is a File Descriptor/Handle?

The operating system provides an identifier so a process can operate on files, sockets, pipes, devices, or other system objects. On some platforms it is called a file descriptor; others use handles or object references according to their own mechanisms.

### 6.2. Opening Many Objects Has Limits

A process or user may have a limit on open file descriptors/handles. If an application continually opens files or sockets without closing them, new open operations can fail.

Symptoms may include:

- Inability to open new files.
- Inability to accept new connections.
- Inability to create pipes or process channels.
- Errors appearing after running for a while rather than at startup.

### 6.3. File Descriptor Leaks

A common failure path:

~~~text
Request arrives
   │
   ▼
Open file
   │
   ▼
Read data
   │
   ├─ success path: close
   │
   └─ exception/timeout path: forgot to close
~~~

If errors occur on only one branch, handles can leak gradually. Ensure closing happens on every exit path, including cancellation and exceptions.

### 6.4. Handle Sharing and Ownership

Not every handle can be used concurrently or closed from any thread. You must know:

- Can the handle be shared?
- Is the API thread-safe?
- Does copying create a new handle or only duplicate a reference?
- Who is responsible for closing it?
- Does closing the handle cancel all pending operations?

### 6.5. System and Process Limits

Some OSes have per-process, per-user, or system-wide limits. Containers may impose additional limits. When diagnosing, examine both the current handle count and the effective limit within the process's scope.

## 7. Sockets and Network Resources

### 7.1. Sockets Are Lifecycle-Managed Resources

A socket must be created, bound or connected, used, and closed. Each socket can consume kernel memory, buffers, descriptors/handles, and protocol state.

### 7.2. Connection Budgets

A service can be constrained by:

- Number of sockets or connections.
- Connection pool size.
- File descriptor limit.
- Kernel socket buffers.
- Available ephemeral ports.
- Connection tracking/NAT tables.
- Peer or load balancer limits.

Increasing connection counts does not always increase throughput; it can raise memory usage, context switching, and load on peers.

### 7.3. Port Exhaustion

A client making many short-lived connections can consume ephemeral source ports or hit system connection-state limits. Connection reuse, pooling, and rate-limiting connection creation can relieve pressure.

### 7.4. Socket Buffers

Send/receive buffers affect burst absorption and throughput. Buffers that are too large can increase memory footprint; buffers that are too small can reduce throughput or increase processing overhead.

The kernel and application may have multiple buffering layers, so distinguish socket buffers, runtime buffers, and business/application buffers.

### 7.5. Connection Pools

Pools enable connection reuse but require:

- Maximum connection count.
- Minimum/idle connection policy.
- Acquire timeout.
- Idle/lifetime timeout.
- Validation and reconnection.
- Wait queue limits in the pool.

If a pool is full, new requests may wait. Waiting indefinitely can exhaust workers and trigger cascading failures.

### 7.6. Socket Leaks and Half-Open Connections

Unclosed sockets or undetected dead connections can hold resources for a long time. Keepalive, application heartbeats, idle timeouts, and connection validation can help, though they should be chosen based on protocol and workload.

### 7.7. Network Resource Budgets

Budgets should calculate total connections across processes, instances, and the service—not just a single pool. If each replica opens up to 100 connections and 20 replicas are deployed, the dependency can receive up to 2,000 connections.

## 8. Storage Capacity

### 8.1. Disk Capacity

Storage capacity is finite. An application can consume disk space through:

- Business data.
- Logs and audits.
- Caches.
- Uploaded/downloaded files.
- Temporary files.
- Database journals/WALs.
- Core dumps and crash dumps.
- Artifacts or packages.

A temp directory can fill up even while another partition still has free space.

### 8.2. Quotas

Filesystems or storage services can enforce quotas per user, project, container, volume, or tenant. Therefore, disk-wide free space does not guarantee an application can write more data within its quota.

### 8.3. Inodes and Metadata Capacity

A filesystem can run out of inodes or hit metadata limits even when plenty of free bytes remain. This often happens when creating very large numbers of small files.

A symptom may be inability to create new files even though space-usage commands show available capacity.

### 8.4. Temporary Storage and Ephemeral Storage

Temp directories or ephemeral volumes may have size limits and may be wiped when a container/instance is replaced. Do not use them for unique data that must persist long-term.

### 8.5. Disk I/O Capacity

A disk may have free capacity yet lack sufficient IOPS or throughput. I/O queues grow, read/write latency spikes, and the application slows down without encountering a "disk full" error.

### 8.6. Storage Budgets

A storage budget should account for:

- Data growth over time.
- Log rate and retention.
- Temporary files and caches.
- Database growth, WAL/journals, and compaction.
- Backups/snapshots.
- Headroom for updates, migrations, and cleanup.

Do not consume 100% of nominal capacity; leave room for filesystem metadata, journals, and recovery operations.

## 9. Other Related Limits

### 9.1. Network Bandwidth

Bandwidth limits the amount of data transmitted per unit of time. An application can be network-bottlenecked even with spare CPU and memory.

### 9.2. Queue Capacity

Bounded queues can fill up when producers outpace consumers. Unbounded queues can accumulate memory and drive latency up without bound.

### 9.3. Connection Pools and Database Sessions

Databases typically limit session/connection counts. If each request holds a connection while waiting on unrelated tasks, the pool can exhaust even when actual queries are fast.

### 9.4. Process, PID, and Task Limits

The OS/container can limit the number of processes or tasks. Subprocesses, threads, and helper processes can all consume this budget depending on the platform.

### 9.5. Kernel Objects

Timers, event queues, shared memory segments, semaphores, pipes, and other kernel objects also have limits. Monitoring only file descriptors or thread counts will not catch every kind of exhaustion.

## 10. Resource Exhaustion and Cascading Failures

### 10.1. Exhaustion Can Propagate

For example, a slow database causes requests to hold connections longer. Full connection pools cause requests to wait. Workers are held while waiting, queues grow, memory grows, and clients time out. Client retries generate additional load, making it even harder for the database to recover.

~~~text
Slow database
     │
     ▼
Connections held longer
     │
     ▼
Pool exhausted
     │
     ▼
Workers waiting + queue growing
     │
     ▼
Latency / timeouts rising
     │
     ▼
Client retries
     │
     └────────► Additional load
~~~

### 10.2. Leaks and Bursts Differ

- Leaks cause usage to climb steadily even under steady workload.
- Bursts cause usage to spike rapidly in a short interval.
- Capacity mismatches cause the system to frequently run near its limits.
- Throttling reduces service rate even though usage may not hit maximum counts.

Different scenarios may require different mitigations.

### 10.3. Fail Fast When Unable to Accept More

When resources run out, rejecting or deferring new work can be safer than accepting every request and letting queues grow without bound.

A system should have clear policies:

- Reject with an appropriate error code.
- Return a retry-after hint if retryable.
- Enqueue into a durable queue if work must be retained.
- Degrade service level if business requirements allow.
- Stop accepting traffic to recover.

### 10.4. Do Not Retry Allocations or Opens Infinitely

Retrying an out-of-resource operation without waiting for conditions to change can make the situation worse. Retries need deadlines, backoff, and attempt limits; for sustained resource exhaustion, report errors or trigger shedding mechanisms.

## 11. Resource Budgets and Admission Control

### 11.1. Per-Workload Budgets

A **resource budget** defines the resource amount a task, request, tenant, or service is permitted to use. Examples:

- Maximum CPU time for a job.
- Maximum memory for an operation.
- Number of concurrently open files/sockets.
- Number of active threads or tasks.
- Disk quota for temporary files.
- Connection hold duration.

Budgets limit the blast radius of an abnormal workload.

### 11.2. Admission Control

**Admission control** decides whether to accept new work based on current capacity and policy.

~~~text
New work arrives
       │
       ▼
Check resource budget
       │
   ┌───┴────┐
   ▼        ▼
Capacity  No capacity
available
   │        │
   ▼        ▼
Accept    Reject / defer /
          shed / queue
~~~

Admission control can rely on queue depth, worker availability, memory headroom, connection pools, or deadlines.

### 11.3. Backpressure

Backpressure signals upstream to producers that consumers cannot accept more at the current rate. Producers can slow down, pause, batch, or reject work.

Backpressure prevents unbounded queue growth and keeps latency bounded.

### 11.4. Load Shedding

Load shedding proactively drops or rejects a portion of work when overloaded to protect the remainder.

Prioritization can favor:

- More critical requests.
- Tenants within quota.
- Work with still-feasible deadlines.
- Operations essential for correctness.

Do not shed a mandatory audit or durability step if it is part of the contract.

### 11.5. Bulkheads

Bulkheads isolate resource pools or concurrency budgets across workload groups. If one group slows down, it does not consume all workers/connections of other groups.

For example, separating pools for interactive requests and background batches prevents batch jobs from exhausting connections needed by critical requests.

### 11.6. Deadline Propagation

A request with an overall deadline should propagate its remaining time to dependencies. If each layer waits on its own timeout unaware of the shared deadline, an operation may hold resources longer than the caller will accept.

## 12. Pooling and Resource Reuse

### 12.1. Why Use Pools?

Pools reuse resources that are expensive to create, such as:

- Threads.
- Database connections.
- Buffers.
- Sockets or sessions per contract.
- Objects or native contexts.

### 12.2. Pools Must Be Bounded

A pool should have:

- Maximum size.
- Queue or wait capacity.
- Acquire timeout.
- Idle eviction.
- Validation.
- Leak detection if supported.
- Shutdown policy.

An unbounded pool can turn resource exhaustion into memory exhaustion or open too many connections to dependencies.

### 12.3. Pooling Is Not Always Faster

Pools can introduce:

- Contention when acquiring/returning resources.
- Long-term memory retention.
- Reusing objects in dirty state.
- Data leaks across requests.
- Reset and validation overhead.

Use pooling only when creation cost is measurably significant and lifetime can be managed safely.

### 12.4. Resource Pools and Fairness

If one tenant holds resources too long, other tenants may suffer starvation. Per-tenant quotas, lease time limits, or fair scheduling may be necessary.

## 13. Cleanup and Recovery on Resource Exhaustion

### 13.1. Scoped Release

Resources should be freed as soon as their usage scope ends rather than waiting for process exit. File handles, sockets, connections, and temporary buffers require cleanup on success, error, and cancellation paths alike.

### 13.2. Cleanup Does Not Always Succeed

Closing/deleting can fail due to permissions, device state, I/O errors, or a handle still in use. Log cleanup errors and avoid assuming the resource was freed.

### 13.3. Recovery by Resource Type

| Resource | Potentially Appropriate Recovery Actions |
|---|---|
| CPU saturation | Reduce concurrency, shed load, optimize bottlenecks |
| Memory pressure | Reduce admission, evict caches, limit allocations, controlled restart if needed |
| Thread/task exhaustion | Stop creating new tasks, find thread leaks, address blocking |
| File handle exhaustion | Close held handles, fix ownership/leaks |
| Socket/connection exhaustion | Limit connections, reuse, close stale connections |
| Disk full/quota | Clean regenerable data, expand quota, reduce logging, or reject writes |
| Queue full | Backpressure, reject, or durable spillover |

Do not delete user data or unique data just to free disk space without a clear policy.

### 13.4. Do Not Recover by Hiding Errors

For example, ignoring a file write error when the disk is full can cause an application to report success even though data was not saved. Degraded states must be surfaced and handled per contract.

## 14. Observing and Diagnosing Resource Usage

### 14.1. Track Usage Alongside Limits

A metric is meaningful only when its corresponding limit and scope are known. Examples:

- CPU usage vs. CPU quota.
- Memory RSS/working set vs. memory limit.
- Thread count vs. PID/task limit.
- Open descriptor count vs. process limit.
- Active/waiting connection pool vs. max size.
- Disk usage and inode usage vs. quota.

### 14.2. Useful Metrics

| Category | Metrics |
|---|---|
| CPU | CPU time, utilization, throttled time, run queue |
| Memory | RSS, heap/native usage, allocation rate, GC time, page faults |
| Threads | Active/runnable/blocked thread count, thread creation failures |
| File handles | Open descriptor/handle count, open failures |
| Sockets | Active connections, connection wait, socket errors, ephemeral port usage |
| Storage | Free bytes, quota usage, inode usage, I/O latency/throughput |
| Queues | Depth, oldest item age, enqueue rejections, processing rate |
| Pools | Active, idle, pending acquires, timeouts, evictions |

### 14.3. Trends Matter More Than Single Snapshots

A snapshot shows state at a single point in time. Trends help identify:

- Memory steadily growing under steady traffic.
- Handle count not dropping after each batch.
- Queue depth continuously climbing.
- Disk usage growing with log retention.
- Connection pools frequently hitting max.

These patterns help distinguish leaks, bursts, and capacity mismatches.

### 14.4. Correlation with Workload

Correlate resource metrics with:

- Request rate.
- Payload size.
- Concurrency.
- Error rate.
- Deployments/versions.
- Background jobs.
- Dependency latency.

Resources growing alongside traffic may be normal behavior; resources growing under flat workload may suggest a leak or internal state change.

### 14.5. Logging Resource Exhaustion

When an operation fails, logs should capture:

- Resource type.
- Scope and applicable limit.
- Requested amount.
- Current usage if obtainable.
- Relevant operation/tenant ID.
- Action taken: reject, retry, shed, or cleanup.

Do not log sensitive data or dump the entire environment solely for diagnostics.

## 15. Capacity Planning

### 15.1. Forecasting by Workload

Capacity planning estimates required resources based on:

- Request rate.
- Number of users/tenants.
- Average payload and data sizes.
- Concurrency.
- Resource hold duration.
- Data growth.
- Bursts and seasonality.

### 15.2. Headroom

Do not operate routinely right against limits. Headroom absorbs bursts, GC, rollouts, background maintenance, and transient incidents.

Headroom levels should be based on measurements and SLOs rather than picking a universal percentage for every system.

### 15.3. N+1 and Rollout Capacity

When deploying a new version, the system may run old and new instances concurrently. Capacity must be sufficient for overlap, warm-up, and draining phases.

If each instance holds a large connection pool, a rollout can push total connections past the database limit even though no single instance exceeds it.

### 15.4. Per-Tenant Resource Budgets

In multi-tenant services, one tenant may generate abnormal load and consume resources needed by other tenants. Quotas, rate limits, concurrency caps, and fairness policies help contain noisy neighbors.

### 15.5. Testing Under Limits

Tests should simulate:

- Low CPU quota.
- Low memory limit.
- Full disk quota.
- Small handle/FD limit.
- Thread/PID limit.
- Small connection pool.
- Low queue capacity.
- Slow dependencies.

The goal is to verify that the system rejects, applies backpressure, and recovers properly when near or at limits.

## 16. Comprehensive Example: Upload Processing Service

A service receives uploads, writes temporary files, spawns workers to inspect content, stores them in storage, and writes metadata to a database.

### 16.1. Resources Used

- CPU for checksums and content processing.
- Memory for buffers and parsers.
- Thread/task slots for workers.
- File descriptors for uploaded files.
- Sockets/connections to clients and storage.
- Disk quota for temporary files.
- Database connections.

### 16.2. Limits

Suppose the service has a memory limit, maximum worker pool, finite connection pool, and a temporary volume with a quota. A large upload can consume substantial memory/disk and hold a connection for a long time.

### 16.3. Admission Control

Before accepting an upload, the service checks:

- Maximum file size.
- Number of concurrent uploads.
- Disk headroom.
- Worker/queue capacity.
- Deadline and tenant quota.

If capacity is insufficient, the service rejects early or returns appropriate retry guidance rather than receiving the entire payload only to fail at the end.

### 16.4. Streaming and Backpressure

The service reads uploads in chunks instead of holding the entire file in RAM. If storage writes slowly, the consumer slows reading or pauses receiving more chunks per protocol. This keeps memory bounded.

### 16.5. Cleanup and Recovery

If an upload is canceled, the service closes sockets/files, deletes temporary files per ownership, and returns workers/connections to their pools. If the process crashes, startup cleanup can remove stale temp sessions after verifying no worker is still using them.

### 16.6. Observability

Track active uploads, buffered bytes, temporary disk usage, worker queue depth, open handles, storage latency, database pool wait, and upload rejections. This reveals whether failures stem from CPU, memory, disk, workers, or dependencies.

## 17. Common Design Mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Monitoring only total RAM | Misses native memory, stacks, or quotas | Monitor by scope and memory type |
| Confusing CPU cores with CPU quota | Workload throttled unexpectedly | Measure CPU time and throttled time |
| Spawning a thread per request | Thread/stack exhaustion and context switching | Bounded worker pools or async models |
| Unbounded queues | Uncontrolled memory and latency growth | Bounded queues and backpressure |
| Forgetting to close files/handles on error paths | FD/handle leaks | Cleanup on every exit path |
| Opening a new connection per operation | Connection/port exhaustion | Reuse and bounded pools |
| Pools without acquire timeouts | Workers held indefinitely | Deadlines and timeouts |
| Checking only free disk bytes | Misses inodes or quotas | Track bytes, inodes, and quotas |
| Using temp storage for long-lived data | Data loss on cleanup/instance replacement | Use appropriate persistent storage |
| Retrying when resources are exhausted | Increases load and worsens exhaustion | Backoff, budgets, rejection, or shedding |
| Unbounded caches | Memory exhaustion | Max size, eviction, and TTL |
| Not resetting pooled object state | Data leakage across requests | Reset/validate before reuse |
| Cleaning up too early | Use-after-close or I/O errors | Clear ownership and lifetime |
| Setting heap equal to entire memory limit | Native/runtime overhead causes OOM | Reserve headroom for the whole process |
| Not checking container quotas | Runs on host but fails when deployed | Test under exact resource limits |

## 18. Resource Management Workflow

1. **Inventory resources.** CPU, memory, threads, files, sockets, storage, queues, pools, and dependencies.
2. **Identify scopes.** Task, process, user, container, host, or cluster?
3. **Read effective limits.** Do not infer capacity from visible configuration or hardware alone.
4. **Set budgets.** Define maximums per request, tenant, and service.
5. **Manage ownership.** Who acquires, uses, closes, and cleans up?
6. **Bound concurrency.** Bounded workers, connection pools, and queues.
7. **Apply backpressure/admission control.** Do not accept work beyond capacity.
8. **Set deadlines.** Do not hold workers, sockets, or connections indefinitely.
9. **Track usage and trends.** Measure usage, limits, headroom, and failures.
10. **Handle exhaustion intentionally.** Reject, defer, shed, degrade, or recover.
11. **Test limits.** Simulate OOM, disk full, FD exhaustion, CPU throttling, and queue full.
12. **Capacity planning.** Reserve headroom for bursts, rollouts, and recovery.

## 19. Pre-Deployment Checklist

- Do CPU quota and affinity match the workload?
- Is the memory limit sufficient for heap, native memory, stacks, and code cache?
- Is there headroom for bursts and GC/cleanup?
- Are thread pools and task queues bounded?
- Do tasks have deadlines and cancellation?
- Are file descriptors/handles closed on all error paths?
- Do sockets and connection pools have max sizes, acquire timeouts, and idle policies?
- Is there a risk of ephemeral port or connection tracking exhaustion?
- Are disk bytes, inodes, and quotas monitored?
- Could temporary storage be wiped when an instance is replaced?
- Do logs, caches, dumps, and temporary files have retention policies?
- Are admission control and backpressure in place?
- Can one tenant exhaust resources for another tenant?
- Are metrics tracking usage against limits and trends?
- Has testing been done in containers/resource limits matching production?
- Is there a cleanup and recovery procedure if the process is killed?

## 20. Self-Check Questions

**Question 1.** How does resource exhaustion differ from a resource leak?

**Answer:** A leak is a resource not released when no longer needed; exhaustion is lacking enough resources to meet demand. Leaks can lead to exhaustion, though bursts or low capacity also cause exhaustion.

**Question 2.** How does CPU time differ from wall-clock time?

**Answer:** CPU time measures processor execution time; wall-clock time measures actual elapsed time, including I/O or scheduler waits.

**Question 3.** Why do CPU quotas matter in containers?

**Answer:** A container may see many CPUs yet receive only a fraction of CPU time; when its quota is exhausted, the workload is throttled.

**Question 4.** Why can a process OOM even when the managed heap is low?

**Answer:** Native memory, thread stacks, direct buffers, code caches, or memory mappings also consume process/container memory.

**Question 5.** Why does increasing thread count not always increase throughput?

**Answer:** Threads consume stacks and scheduler overhead, and can contend on CPU, locks, or dependencies, increasing contention.

**Question 6.** What must a thread pool bound?

**Answer:** Worker count, queue capacity, acquire/rejection policy, idle timeout, and task deadlines.

**Question 7.** How can file descriptor exhaustion manifest?

**Answer:** The process cannot open new files, sockets, pipes, or system objects even when other resources remain available.

**Question 8.** Why does a socket pool need an acquire timeout?

**Answer:** If the pool is full and requests wait indefinitely, workers are held and can trigger cascading failures.

**Question 9.** Why can a disk still have free bytes yet fail to create new files?

**Answer:** The filesystem may be out of inodes, quotas, or another metadata limit.

**Question 10.** What does backpressure accomplish?

**Answer:** It signals producers to slow down or pause when consumers lack sufficient capacity, preventing unbounded queue growth.

**Question 11.** How does admission control differ from load shedding?

**Answer:** Admission control decides whether to accept new work; load shedding proactively rejects/drops a portion of load when the system is overloaded.

**Question 12.** Why should heap not be set equal to the entire memory limit?

**Answer:** The process still needs native memory, stacks, runtime metadata, code cache, and buffers; leaving no headroom can lead to OOM.

**Question 13.** Why must resource usage be tracked alongside limits?

**Answer:** A usage number alone does not indicate how much headroom remains or which scope enforces the limit.

**Question 14.** When should requests be rejected instead of continuing to accept them?

**Answer:** When capacity is insufficient or deadlines are no longer feasible; early controlled rejection is usually safer than holding work indefinitely and exhausting the system.

## 21. Summary Mindset

CPU, memory, threads, file handles, sockets, and storage are all finite resources. Limits can apply at the task, process, user, container, host, or entire service level. Thus, you need to know actual usage, limits, scopes, and headroom. CPU quotas differ from visible core counts; process memory includes many regions beyond the heap; threads, handles, connections, inodes, and queues can all exhaust independently.

Resources need clear owners, lifetimes, and cleanup. Pools and caches must be bounded; queues need backpressure; requests need deadlines; services need admission control and load shedding when capacity is insufficient. Infinite retries or accepting all work can turn a localized failure into a cascading failure.

Reliable operation requires tracking usage alongside limits, observing trends, testing under resource-constrained conditions, and reserving headroom for bursts, rollouts, and recovery. When resource exhaustion occurs, choose to reject, defer, shed, degrade, or recover according to contracts and data invariants. This is the foundation for managing CPU, memory, threads, open files, sockets, and storage capacity in runtimes of programs and software in general.
