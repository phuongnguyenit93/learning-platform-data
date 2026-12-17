# Distinguishing Runtime-Managed Resources from OS Resources

## 1. Why Distinguish Between the Two Resource Types?

A program uses many resources to operate: memory, threads, tasks, files, sockets, timers, devices, child processes, and connections to external services. Some are created and managed by the runtime; others are allocated or controlled by the operating system. Many runtime objects are simply a representation layer over an underlying OS resource.

If the two layers are confused, a program may:

- Assume that reclaiming an object means the file or socket has been closed.
- Assume that freeing an object from the managed heap immediately returns RAM to the operating system.
- Create too many tasks even though the OS thread count looks small.
- Close a wrapper while asynchronous I/O is still using the handle.
- Check only the heap limit while ignoring native memory, file descriptor, or process limits.
- Fail to understand why a container runs out of memory even though the runtime heap still has free capacity.

This lesson belongs to the **Resources and Limits** chapter of **RUNTIME_FUNDAMENTALS** — exploring runtimes independently of any specific programming language. Within the scope of this module, runtime refers to the runtime of **programs and software in general**, not belonging to a single programming language.

**Key point:** runtime resources are logical resources or objects managed by the runtime; operating system resources are resources allocated and limited by the kernel/OS. The two groups are related but not identical. Ownership, lifecycle, and limits must be tracked at each layer.

## 2. What Is a Resource?

A **resource** is a finite capability, storage area, or object that a program needs to use. A resource may consume capacity, time, access rights, or a finite slot.

Examples:

- Memory and address space.
- CPU time and scheduling capacity.
- Threads, tasks, and workers.
- Files, sockets, pipes, and handles.
- Timers, event registrations, and callbacks.
- Child processes and devices.
- Connection pools, queue slots, and buffers.
- GPU contexts, GPU memory, or specialized devices.

Some resources can be shared or reused; some must be explicitly released; others are automatically reclaimed by the operating system when the process terminates.

## 3. What Is a Runtime Resource?

A **runtime-managed resource** is a logical resource or object that the runtime creates, tracks, schedules, manages the lifecycle of, or exposes via APIs for the program to use.

Examples:

- Objects on the managed heap.
- Tasks, coroutines, fibers, or continuations.
- Thread pools and worker slots managed by the runtime.
- Timer registrations and scheduled callbacks.
- Streams, connection wrappers, or resource objects.
- Runtime modules, loaded class/type metadata, or execution contexts.
- Buffers and object references tracked by the runtime.
- GC roots, finalization queues, or runtime handle tables.

A runtime may manage a resource directly, or manage a wrapper representing an OS-allocated resource. Therefore, the label runtime-managed does not mean the resource resides entirely within the runtime's own memory.

## 4. What Is an OS Resource?

An **OS-managed resource** is a resource allocated, managed, protected, and limited by the operating system or kernel.

Examples:

- Processes and kernel threads.
- Virtual address spaces, physical pages, and page mappings.
- File descriptors or OS handles.
- Kernel file objects, sockets, and pipes.
- Kernel timers, event objects, or synchronization objects.
- Child processes, device handles, and shared memory mappings.
- CPU scheduling, memory quotas, and I/O resources.
- Network buffers, socket buffers, and connection states.

Applications typically access them through system APIs or system libraries. The runtime may wrap these APIs in objects, tasks, or higher-level abstractions.

## 5. Distinguishing by Managing Authority

| Question | Runtime-managed resource | OS-managed resource |
| --- | --- | --- |
| Who creates/manages it? | Runtime, framework, or execution component | Kernel or operating system service |
| Common forms | Object, task, wrapper, queue, pool entry | Process, thread, handle, page, socket, kernel object |
| Lifecycle | Governed by runtime API, scope, or object/task lifecycle | Governed by OS API, handle ownership, and kernel state |
| Limits | Runtime configuration, pool/queue limit, heap policy | Process/OS quota, kernel limit, container/host capacity |
| Reclamation | Runtime cleanup, GC, or explicit dispose depending on type | Close/release OS handle, unmap, terminate, or kernel cleanup |
| Observation | Runtime metrics, heap/task/queue diagnostics | OS metrics, process counters, handle/thread/page counters |

This is a distinction by primary managing authority. A single resource may have multiple management layers simultaneously.

## 6. A Runtime Object Can Represent an OS Resource

For example, a FileStream object may hold a file descriptor or OS handle:

~~~text
Application
    |
    v
Runtime file object / stream wrapper
    |
    v
OS file descriptor or handle
    |
    v
Kernel file object / filesystem
    |
    v
Storage device
~~~

The runtime object and the OS handle have related but non-identical lifecycles:

- The runtime object may continue to exist after the handle has been closed.
- The handle may remain open even when the application no longer holds an obvious reference to the wrapper.
- A wrapper may share or duplicate a handle according to its contract.
- Garbage collection may reclaim the wrapper later than the moment the application stops using it.

Therefore, you must know exactly which operation closes the runtime object and which operation releases the OS resource.

## 7. Memory: Multiple Layers Coexisting

Memory is the clearest example of the difference between the runtime and the OS.

A process may have:

- **Managed heap:** the region the runtime uses for objects tracked by the runtime.
- **Native heap:** regions allocated via a native allocator or system libraries.
- **Thread stacks:** stacks of OS threads or stacks/tasks managed by the runtime.
- **Virtual memory mappings:** address regions mapped from files, shared memory, or anonymous memory.
- **Direct/off-heap buffers:** buffers outside the managed heap or allocated via native APIs.
- **Code/JIT memory:** regions containing machine code and execution metadata.
- **Memory-mapped files:** address regions mapped to files.

These regions ultimately reside in or are mapped into the process's address space, but they are managed through different mechanisms.

## 8. Managed Heap and OS-Allocated Memory

The managed heap is typically requested by the runtime from the OS as address regions or backing pages. The runtime then divides those regions into objects and manages allocation/freeing at the object level itself.

~~~text
Operating system
    |
    +--> Virtual address space / pages
              |
              v
        Runtime memory manager
              |
              +--> Managed heap regions
              |       +--> object A
              |       +--> object B
              |       +--> free space
              |
              +--> GC metadata / allocation metadata
~~~

When an object is no longer used, the runtime may mark that space as reusable. This does not mean the OS immediately receives the same number of bytes of RAM back.

The runtime may retain heap regions to serve subsequent allocations, or return only some pages to the OS when heap policy and state allow.

## 9. Garbage Collection Does Not Equal Returning Memory to the OS

A garbage collector (GC) identifies and reclaims objects that are no longer reachable according to the runtime's memory management model. After GC:

- Objects may be logically reclaimed.
- Object memory may be reused for new objects.
- The heap may compact or change regions.
- The runtime may retain committed heap to avoid frequent reallocations.
- Some pages may be decommitted or returned to the OS depending on the implementation.

As a result, three numbers can differ:

1. The size of live objects.
2. The amount of heap the runtime has retained or committed.
3. The process memory currently resident in RAM (RSS/working set).

You should not conclude there is a memory leak solely because RSS does not drop immediately after GC. Nor should you conclude there is no leak just because the managed heap still has plenty of free space; native memory or OS resources can still be leaking.

## 10. Native Memory and Off-Heap Allocation

Native memory can be allocated outside the managed heap:

- Native allocator.
- Direct buffers or I/O buffers.
- Memory mappings.
- Codec, database, or graphics libraries.
- GPU/accelerator allocations.
- Runtime/JIT code cache.

These regions may not be visible to the GC as ordinary object payloads. A runtime wrapper may hold a pointer to a native region, but reclaiming native allocations requires a separate mechanism.

### Risks

- The managed heap is small yet the process still exceeds the memory limit.
- Native allocations are not freed when the wrapper loses its reference.
- A buffer is freed while native code is still using it.
- An allocator retains arenas/caches, causing RSS not to drop immediately.

Both managed heap, native allocations, mapped memory, and process memory must be monitored.

## 11. Virtual Memory, Resident Memory, and Memory Limits

Memory metrics are not interchangeable:

| Metric | General Meaning |
| --- | --- |
| Virtual address space | Total address range reserved/mapped by the process |
| Committed memory | Memory the system/runtime has committed backing for per platform semantics |
| Resident memory (RSS/working set) | Pages currently resident in RAM |
| Managed heap used | Portion of the runtime heap currently used by live/allocated objects |
| Managed heap committed/reserved | Runtime heap that has been committed or reserved |
| Native memory | Memory allocated via native allocators, mappings, or external libraries |
| Container memory usage | Usage accounted under container/cgroup or equivalent platform mechanisms |

A process may reserve a large address space while using little resident RAM. Conversely, an application with a modest managed heap can still consume substantial native memory.

## 12. Runtime Threads and Kernel Threads

Threads are another example of a multi-layered resource:

- The runtime may manage logical tasks, fibers, or user-level threads.
- The runtime may maintain a thread pool of workers.
- The OS manages kernel threads and schedules them onto CPUs.
- A runtime task may run on one kernel thread and then migrate to another worker depending on the model.

### One-to-One Model

Each runtime thread corresponds to one kernel thread. An increase in application threads typically causes a corresponding increase in kernel threads.

### Many-to-One or Many-to-Many Model

Multiple tasks/fibers can be multiplexed onto one or a group of kernel threads. This enables creating many lighter-weight work units, but the runtime must manage the scheduler, stack/context, and blocking behavior.

A high task count does not necessarily mean the same number of kernel threads; conversely, the OS thread count may be high because libraries or the runtime spawn additional workers.

## 13. Tasks, Coroutines, and Worker Slots

A task/coroutine typically represents a logical unit of work. It can:

- Wait on I/O without occupying a kernel thread for the duration of the wait.
- Yield so the runtime can run another task.
- Resume on a different worker thread.
- Hold a continuation, local state, and context.

A runtime can manage thousands or more tasks while bounding the number of worker threads. These limits differ from OS process/thread limits.

### Tasks Are Not Free

Tasks still consume memory for state/continuations, queue slots, timer registrations, and bookkeeping. If tasks are created without bound, the runtime can exhaust memory or queues even when the kernel thread count is low.

## 14. Thread Stacks and Task Stacks

OS threads typically have stacks with reserved/committed sizes per platform policy. Runtime tasks may use:

- Dedicated stacks.
- Segmented/growable stacks.
- Heap-allocated continuations instead of traditional stacks.
- Shared worker stacks with task state stored separately.

Different models have different costs and limits. You should not infer a task's stack size from the kernel thread's stack size.

Stack overflow can occur at the OS thread layer or due to runtime stack/task limits. You need to identify which layer triggered it and how the runtime surfaces the error.

## 15. Runtime File Objects and OS File Handles

A high-level file API may provide a stream, reader/writer, or buffered file object. Underneath, the OS may allocate a file descriptor or handle.

The two layers have different responsibilities:

- The runtime wrapper manages buffering, encoding, read/write state, and the API.
- The OS handle represents access rights to the file/kernel object.
- The kernel manages file operations, caching, permissions, and filesystem interactions.

Closing the wrapper must typically flush/clean up per contract and close the handle it owns. However, a wrapper should not close a shared handle if ownership does not belong to it.

### Opening Many Files

An application can run out of file descriptors/handles even while the heap still has capacity. This is an OS/process limit, not a managed heap limit.

## 16. Sockets and Network Resources

A runtime socket object typically wraps an OS-allocated socket handle. Beyond the wrapper object, a connection also involves:

- Kernel socket state.
- Send/receive buffers.
- TCP control block or protocol state.
- Timers and retransmission state.
- NAT/firewall/load balancer state outside the host.
- Connection pool entries and request state in the runtime/application.

Closing the wrapper object, shutting down one direction, and closing the socket handle have different semantics. A connection pool may keep sockets open after a request completes for reuse.

### Why Can Connection Counts Differ?

The runtime may have multiple connection wrappers, logical requests, or pool entries; the OS counts only actual socket handles according to its accounting rules. You must distinguish between active requests, pooled idle connections, half-closed sockets, and kernel sockets.

## 17. Timers and Event Registrations

The runtime may manage timer objects, scheduled callbacks, or deadline queues. The OS may provide timer primitives, waitable objects, event notifications, or timer queues.

A runtime timer may:

- Simply be an entry in an event loop's priority queue.
- Use a single shared OS timer for many callbacks.
- Create a dedicated OS timer handle.
- Rely on scheduler ticks or clock APIs.

Canceling a runtime timer does not necessarily correspond to immediately releasing a dedicated OS timer object, because the implementation may use a shared timer. Conversely, a forgotten event registration can retain a kernel handle or callback reference.

## 18. Child Processes and Process Objects

A runtime or application framework may provide a Process object to launch and track a child process. This object is a runtime abstraction; the real process is created and managed by the OS.

Related resources:

- PID or process identifier.
- Kernel process object.
- Kernel threads inside the child process.
- Inherited/shared pipes, sockets, or handles.
- Exit status and process notifications.
- Runtime buffers/readers/writers used for communication.

If the application simply drops its reference to the Process wrapper without waiting on or managing the child process per contract, the child process may continue running and holding OS resources.

## 19. Device, GPU, and Accelerator Resources

A graphics or compute runtime may provide objects representing:

- GPU contexts.
- Command queues.
- Buffers/textures.
- Shader/program objects.
- Accelerator streams/events.
- Device memory allocations.

The driver and OS manage device contexts, mappings, DMA buffers, kernel queues, and device access permissions. The runtime object may simply be a high-level handle to those resources.

An object reclaimed on the managed heap does not necessarily release GPU memory if the native/device resource has not been destroyed according to contract.

## 20. Resource Ownership and Lifetime

Every resource needs a clear owner:

- Which component creates the resource?
- Who is allowed to use it?
- Who is responsible for closing or releasing it?
- Can it be shared among multiple consumers?
- Can resource ownership be transferred?
- What happens when the owner is destroyed or a task is canceled?

### Ownership Does Not Equal Reference

Multiple objects may hold references to the same resource, but only one component has the authority to close or destroy it. If every consumer closes it independently, double-close or use-after-close can occur.

A good design clearly distinguishes owner, borrower, and shared references.

## 21. Garbage Collection Does Not Replace Explicit Cleanup

GC is suited for reclaiming unreachable object memory. It does not guarantee timely release of all OS resources or off-heap resources.

Resources that typically require explicit cleanup include:

- File and socket handles.
- Database connections.
- Locks and synchronization handles.
- Native memory and GPU resources.
- Child processes.
- Subscriptions, event registrations, and timers.
- External transactions or leases.

Finalizers or GC-triggered cleanup hooks may run at unpredictable times, run late, or not run before the process exits. Do not rely on finalization to stay within file/socket limits or guarantee transaction completion.

## 22. Explicit Close, Dispose, and Scope

An API may provide close/dispose/release operations or a scope that automatically cleans up upon exiting scope.

Principles:

- Close resources as soon as the work finishes.
- Ensure cleanup even when exceptions or cancellation occur.
- Only the owner performs the final close.
- Do not use a resource after it has been closed.
- If shared by multiple parties, use reference counting or an explicit ownership protocol.
- Cleanup should be idempotent if the API permits multiple calls.

### Dependency-Ordered Cleanup

If a stream depends on a socket, close the stream first or follow the wrapper contract. If a task is using a buffer, wait for/cancel the operation to complete before freeing the buffer. Cleanup order must follow dependency relationships.

## 23. Resource Limits Across Multiple Layers

An application can be subject to multiple layers of limits simultaneously:

~~~text
Application policy
    - maximum concurrent requests
    - queue capacity
    - connection pool size
          |
          v
Runtime limits
    - heap/GC policy
    - task and worker limits
    - runtime handle/buffer limits
          |
          v
Process limits
    - address space
    - open handles
    - process/thread count
          |
          v
OS / container limits
    - memory and CPU quota
    - file/process limits
    - device and I/O policy
          |
          v
Host / infrastructure capacity
    - physical RAM and CPU
    - storage and network
    - external service quotas
~~~

A request can be rejected at any layer. Limits closer to the application help control load; OS/container limits protect the host and other workloads.

## 24. How Do Runtime Limits and OS Limits Differ?

| Limit Type | Examples | Consequence When Threshold Is Hit |
| --- | --- | --- |
| Application policy | Max concurrent requests, queue length | Backpressure, rejection, or queue wait |
| Runtime memory | Heap maximum, allocation budget | Allocation failure, GC pressure, or runtime error |
| Runtime scheduler | Worker count, task queue capacity | Task waiting, rejection, or starvation |
| Process/OS | Handle, descriptor, thread, address-space limit | System call failure or inability to create resource |
| Container/cgroup | Memory limit, CPU quota, PID limit | Throttling, allocation failure, or process kill depending on mechanism |
| Host/infrastructure | RAM, CPU, storage, network capacity | Contention, increased latency, or service unavailable |
| External service | Database connection quota, API rate limit | Request rejected or throttled by dependency |

A limit can be enforced at multiple layers. For example, a connection pool limits connections in the application; the OS also has handle limits; the database server has its own session limit.

## 25. Memory Limit and Heap Maximum

Heap maximum is the limit of the heap region managed by the runtime per configuration or implementation. It does not necessarily equal the process/container memory limit.

Example:

- Heap maximum is 2 GB.
- Native libraries use 700 MB.
- Thread stacks and code cache use an additional 300 MB.
- Memory mappings and shared buffers use an additional 400 MB.

Total process memory can exceed a 3 GB container limit even though the managed heap has not hit 2 GB.

Conversely, heap maximum can be larger than the container's memory limit. The runtime may start up but encounter allocation failures or be terminated by the OS/container as total memory grows.

## 26. CPU Quota and Scheduler

The runtime scheduler may manage worker count or logical concurrency level. The OS/container scheduler determines actual CPU time granted.

Concepts to distinguish:

- **Worker limit:** number of runtime workers created.
- **Thread limit:** number of kernel threads the process is allowed to use.
- **CPU affinity:** set of CPUs the process/thread is allowed to run on.
- **CPU quota:** amount of CPU time allowed within a period.
- **CPU shares/weight:** relative weight during CPU contention.
- **Host capacity:** actual physical CPU capability available.

A runtime having 16 workers does not mean the process always receives 16 CPU cores. Container quotas may allow only a fraction of CPU, leading to queue delays and timer lateness.

## 27. Handles, Descriptors, and Kernel Limits

File descriptors on Unix-like systems or HANDLEs on Windows are examples of OS resources. They can represent files, sockets, pipes, events, processes, or other objects depending on the platform.

A process can exhaust handles because:

- Files/sockets are not closed.
- Connections are opened in a loop without being returned to the pool.
- Event registrations or timers are retained.
- Child processes and pipes are not cleaned up.
- Handles are duplicated without closing the copies.

The symptom is usually not heap out-of-memory. System calls that create new resources may return errors; the application should record the resource type and creation site.

## 28. Connection Pools, Queues, and Backpressure

Pools and queues are usually runtime/application-managed resources, yet they hold or coordinate OS resources:

- Connection pools hold sockets/database connections.
- Worker pools hold kernel threads.
- I/O queues hold buffers, requests, and event registrations.
- Message queues hold memory and may hold file/socket handles.

If a queue is unbounded, the system can accept more work than it can process, increasing memory and latency.

### Backpressure

Backpressure limits the rate of accepting work to match processing capacity:

- Bound queue capacity.
- Limit the number of in-flight requests.
- Reject or return a retryable status when overloaded.
- Pause producers if the protocol supports it.
- Use timeouts/deadlines and cancellation.
- Adjust pool sizes based on quotas and observed latency.

Application-layer limits help protect both the runtime and the OS from cascading resource exhaustion.

## 29. Resource Exhaustion and Symptoms

| Exhausted Resource | Possible Symptoms | Where to Check |
| --- | --- | --- |
| Managed heap | Allocation failure, continuous GC, rising pauses | Heap usage, allocation rate, live objects |
| Native memory | Process memory grows despite stable heap | Native allocator, direct buffers, mappings, libraries |
| OS handles/descriptors | Opening/creating sockets/files fails | Handle count, close paths, leaks |
| Kernel threads | Thread creation fails, scheduling overhead | Thread count, stack reservation, process limits |
| Runtime task slots/queues | Long task waits, queue full | Task count, queue depth, worker saturation |
| CPU quota | Increased latency, throttling | CPU usage, throttled time, runnable queue |
| File/socket quota | I/O setup fails | Process/OS limits, pools, cleanup |
| GPU/device memory | Allocation or command submission fails | Driver/device counters, context lifetime |
| External connection quota | Dependency rejects connections | Pools, server quotas, retry rate |

You should not diagnose every allocation error as a heap leak. Pinpoint the exact resource class and limit layer.

## 30. Resource Leaks Differ from Memory Leaks

A **memory leak** is memory that is no longer needed yet remains retained or cannot be reused/reclaimed as expected.

A **resource leak** is a resource such as a handle, socket, timer, connection, lock, or child process that is not released on time.

Both can occur together, but not necessarily:

- A program can have a small heap while leaking file descriptors.
- A program can close every socket while retaining many objects in the heap.
- A wrapper can be GC'd while its native handle still leaks if cleanup is not attached properly.
- A process can intentionally keep many idle connections, which is not a leak if the pool is bounded and has a clear lifecycle.

## 31. Ownership and Limits When Sharing Resources

Sharing resources saves overhead but requires control:

- Reference counts or leases.
- Exclusive/shared access.
- Locks and synchronization.
- Pool capacity.
- Timeouts when borrowing resources.
- Cleanup when a consumer crashes or cancels.
- Rules for returning resources to a pool.

A lock held forever may not increase memory but can prevent the system from making progress. A connection held by a hung request can exhaust a pool even when the OS still has plenty of socket quota.

## 32. Resource Management in Container Environments

Containers typically share the host kernel but can be limited via cgroups or equivalent mechanisms:

- Memory limits and memory accounting.
- CPU quota/weight.
- PID/thread limits.
- I/O bandwidth or IOPS.
- Device access.

A runtime inside a container may be able to see some limits via cgroups or platform APIs, though behavior depends on kernel version, runtime/container engine, and configuration.

### Why Does the Runtime Need to Be Container-Limit Aware?

If the runtime relies solely on total host resources, it may spawn too many workers or set heap maximum too large relative to the container quota. The result is workload throttling, OOM kills, or instability.

Heap, workers, connection pools, and concurrency should be configured according to the workload's actual quota.

## 33. Cleanup on Exceptions, Cancellation, or Process Shutdown

The resource lifecycle must handle all exit paths:

- Normal success.
- Mid-operation exceptions.
- Timeouts.
- Cancellation.
- Worker/thread termination.
- Process shutdown.
- Abrupt host or container termination.

Not every case has a chance to run cleanup code. When a process is killed or a host loses power, the OS reclaims certain process-owned resources, but external transactions, remote leases, or side effects may persist.

### Graceful Shutdown

A shutdown procedure can:

1. Stop accepting new requests.
2. Stop creating new tasks.
3. Wait for or cancel running tasks within a deadline.
4. Flush data and complete appropriate transactions.
5. Close connections, files, device handles, and event registrations.
6. Stop worker/thread pools.
7. Record any remaining unfinished resources before exiting.

Forced termination must be treated as a crash path; do not assume runtime/application cleanup has run.

## 34. Observing Resources in Both the Runtime and the OS

For complete diagnostics, correlate runtime metrics with process/OS metrics:

| Runtime metrics | OS/process metrics |
| --- | --- |
| Live object/heap usage | RSS/working set, committed memory |
| Allocation rate and GC pauses | Page faults, paging, memory pressure |
| Task count and queue depth | Kernel thread/process count |
| Worker utilization | CPU usage, throttling, run queue |
| Runtime connection pool | Open socket/handle count |
| Timer/callback queue | Kernel timer/event resources if observable |
| Native buffer counters if available | Process memory maps/native memory |
| Runtime exceptions/cancellations | Process exits, OS errors, and resource-limit events |

### Correlation

When heap decreases but RSS does not, the runtime may be retaining heap regions or the process may still have native/mapped memory. When task count is steady but latency rises, OS CPU quota may be throttled or workers may be blocked. Correlate across time and resource classes rather than looking at a single metric in isolation.

## 35. Resource Limit Diagnostic Workflow

1. **Identify the symptom:** allocation failure, thread creation failure, handle exhaustion, queue full, or throttling?
2. **Identify the resource class:** memory, CPU, thread, file/socket, timer, device, or external quota?
3. **Identify the owner:** runtime object, application pool, or OS handle?
4. **Measure in the runtime:** heap, tasks, queues, workers, pools, and native allocations.
5. **Measure in the OS/container:** process memory, handles, threads, CPU quota, cgroups, and kernel errors.
6. **Find the creation site:** which call site opens, allocates, or registers the resource?
7. **Check cleanup:** are close/dispose, cancellation, finalization, and shutdown running properly?
8. **Check sharing:** are pools, locks, reference counts, or leases being held too long?
9. **Check limits:** runtime config, process limits, container quotas, host capacity, and external service quotas.
10. **Run controlled experiments:** ramp load, inject faults, and observe resources after the workload finishes.
11. **Put guardrails in place:** bounded queues, concurrency limits, timeouts, backpressure, and alerts.

## 36. Designing Resource Limits and Usage Policies

A resilient system does not merely detect resource exhaustion; it enforces limits upfront:

- Set heap/native memory budgets aligned with the process/container.
- Bound workers, tasks, queues, and in-flight requests.
- Bound connection pools and connection hold durations.
- Close files/sockets/timers under clear ownership.
- Use timeouts and cancellation for operations that can hang.
- Apply backpressure when producers outpace consumers.
- Reserve capacity for shutdown, health checks, and recovery.
- Monitor headroom and alert before hitting quotas.

Do not set every limit to a single fixed number for all environments. Base them on workload, quota, target latency, and recovery capability.

## 37. Comprehensive Example: Request-Handling Service

A service receives requests over sockets, creates tasks, reads files, and queries a database:

| Resource | Primary Management Layer | What Must Be Controlled |
| --- | --- | --- |
| Request task | Runtime/application | Task count, deadline, cancellation |
| Worker thread | Runtime + OS | Worker limit, kernel thread count, CPU quota |
| Request buffer | Runtime or native allocator | Byte budget, lifetime, release |
| Socket | OS, managed by runtime wrapper | Handle ownership, pool size, close |
| File stream | Runtime wrapper + OS handle | Explicit close, buffering, descriptor limit |
| Database connection | Application pool + OS/network + database server | Pool capacity, lease, timeout, remote quota |
| Managed objects | Runtime memory manager | Allocation rate, live heap, GC pressure |
| Native library buffer | Native allocator/driver | Native memory budget, explicit release |

If the service receives load faster than it can process, task queues and buffers can grow. If only workers are bounded without bounding the queue, the system can still exhaust memory. If only the heap is bounded, native buffers and socket handles can still exceed quotas.

The design must simultaneously bound request count, queue capacity, memory budgets, and pool sizes; when overloaded, apply backpressure or reject in a controlled manner.

## 38. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "A runtime object is the OS resource itself." | The object may simply be a wrapper managing an OS handle or logical resource. |
| "When GC runs, every resource is released." | GC reclaims object memory; files, sockets, native memory, and device resources require cleanup per contract. |
| "Free heap space means the process has enough memory." | Native memory, stacks, mappings, and container limits can still be exhausted. |
| "RSS not dropping after GC proves a memory leak." | The runtime/allocator may retain pages for reuse; inspect live heap and native memory. |
| "Task count equals kernel thread count." | Many tasks can be multiplexed onto a pool of worker threads. |
| "Closing a wrapper always closes the underlying handle." | Depends on ownership and contract; the wrapper might not own the handle or the handle may be shared. |
| "Dropping the reference to a process object stops the child process." | The OS process may keep running if not terminated/waited on per contract. |
| "A runtime timer always maps to one kernel timer." | The runtime may multiplex many timers onto one OS timer or event loop. |
| "You only need to monitor heap maximum." | You must monitor native memory, handles, threads, queues, CPU, and external quotas. |
| "A container has all the host's resources." | Containers can be constrained by quotas and policies. |
| "Resource leaks and memory leaks are the same thing." | They can occur independently; handles, locks, connections, or processes can also leak. |
| "When a process is killed, all side effects are rolled back." | The OS reclaims process-owned resources, but remote transactions or external side effects may persist. |

## 39. Self-Check

**Question 1.** How does a runtime-managed resource differ from an OS-managed resource?

**Question 2.** Why are a FileStream object and its underlying file handle not the same resource?

**Question 3.** Why does GC reclaiming objects not necessarily mean RSS drops immediately?

**Question 4.** Why can a process hit its memory limit even when the managed heap has not reached its maximum?

**Question 5.** How do tasks/coroutines differ from kernel threads?

**Question 6.** Why does dropping a reference to a Process wrapper not guarantee the child process has exited?

**Question 7.** Why must resource limits be checked at the runtime, process, container, and host layers?

**Question 8.** What kinds of resource exhaustion does backpressure help prevent?

**Question 9.** Can a resource leak occur without a memory leak? Give an example.

**Question 10.** When a service fails to create new sockets, what information should be measured before concluding the heap is exhausted?

### Suggested Answers

1. A runtime resource is a logical object/task/resource managed by the runtime; an OS resource is a process, thread, page, handle, socket, or kernel object managed by the operating system.
2. FileStream manages the runtime API/buffering/lifecycle; the handle is an OS resource representing file access rights. Ownership and lifecycles are related but not identical.
3. GC may simply reuse heap regions; the runtime or allocator retains pages, so RSS may not drop immediately.
4. Native allocations, thread stacks, mapped memory, code caches, shared buffers, or OS accounting can push total process/container memory past the limit.
5. Tasks are logical units of work scheduled by the runtime; kernel threads are execution resources scheduled by the OS. Multiple tasks can run across a pool of kernel threads.
6. The wrapper merely represents/observes the process; the real process is managed by the OS and can continue running if not terminated or awaited per contract.
7. Each layer has its own quotas and accounting mechanisms; a resource can be blocked at the runtime, process, cgroup, host, or external service layer.
8. Backpressure bounds queues, in-flight work, and buffer growth, preventing memory exhaustion, worker saturation, and cascading latency increases.
9. Yes. For example, an application opens sockets without closing them while the heap stays stable; the handle quota can be exhausted.
10. Open handle/socket count, process/OS descriptor limits, container PID/resource policies, socket errors, pool usage, and cleanup paths; also inspect memory without assuming the heap is the cause.

## 40. Takeaways

When analyzing a resource, ask:

1. **Who manages it?** Runtime, application pool, OS/kernel, driver, or external service?
2. **What does it represent?** Logical object, wrapper, handle, page, thread, socket, or quota?
3. **Who owns its lifecycle?** Who creates, uses, closes/releases it, and what happens on cancellation?
4. **At which layer is the limit?** Runtime, process, container, host, or external dependency?
5. **Which metric is being measured?** Heap used, RSS, native memory, task count, kernel threads, handles, or queues?
6. **What guardrails exist?** Have bounded pools/queues, timeouts, backpressure, cleanup, and alerts been designed?

Runtime resources and OS resources are closely related but not identical. The runtime may manage objects, tasks, heaps, timers, and wrappers; the OS manages processes, kernel threads, pages, file descriptors, sockets, devices, and underlying quotas. A runtime object may hold an OS handle, while GC only reclaims object memory and does not guarantee timely closure of all underlying resources. Practical limits can come from the runtime, process, container, host, or external services; therefore, you must measure the right layer, establish ownership, perform explicit cleanup, and apply bounded pools/queues, timeouts, and backpressure.

For **runtimes of programs and software in general**, properly distinguishing these two layers helps prevent resource leaks, understand memory usage accurately, design sound schedulers and pools, diagnose resource exhaustion, and operate reliably in quota-constrained environments.
