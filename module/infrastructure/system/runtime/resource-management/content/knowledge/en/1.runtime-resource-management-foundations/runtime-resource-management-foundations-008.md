# Dependency Map Among Threads, Memory, Files, Sockets, and Pools

## 1. Why View Resources as a Dependency Graph?

A runtime application uses multiple resource types simultaneously. A single request may be picked up by a thread, allocate heap objects, read configuration files, borrow a connection from a pool, transmit data over a socket, and hold a buffer throughout processing. Each resource has its own bounds, allocation mechanism, and reclamation timing.

Consequently, incidents often emerge in the relationships among resources. For example:

- A thread waiting for a pooled connection still occupies a thread slot and may retain references to numerous heap objects.
- A connection borrowed from a pool is typically tied to a socket and I/O buffers; failing to return it exhausts the pool even while the database stays healthy.
- Unclosed sockets or files hold OS handles, kernel buffers, and native memory.
- Direct buffers ease heap pressure in some I/O paths, yet still consume off-heap memory and require management.
- An oversized pool can create more connections and buffers than the database, OS, or container can sustain.

Runtime resource management must therefore answer three questions together: which resources are created, what other resources they depend on, and who is responsible for releasing them?

This lesson builds a relationship map connecting threads, memory, files, sockets, and pools in a Java application running on a JVM/container. The objective is to trace a request from arrival to completion, identify where resources remain held, and design limits so one bottleneck does not cascade into a system-wide outage.

## 2. Overall Map

A typical execution flow can be sketched as follows:

    Request
      |
      v
    Work queue
      |
      v
    Executor thread --------------------------+
      |                                       |
      | allocates & retains references        | may wait on
      v                                       v
    Heap objects                        Connection pool
      |                                  (acquire / lease)
      |                                       |
      v                                       v
    Heap or direct buffer                Connection
      |                                       |
      +-------------------+-------------------+
                          |
                          v
                    Socket / File
                          |
                          v
                OS handles and buffers
                          |
                          v
                   External service

This is a conceptual map, not a mandatory sequence for every request. A request might skip file access, skip the database, or need no direct buffers. A thread also handles many tasks over time. What matters is observing which resources coexist during a time window and which resources wait on others.

The map can be read in two directions:

- **Along the workflow:** a request enters a queue, a thread picks it up, creates or accesses objects, borrows pooled resources, performs I/O, and releases resources.
- **Along the resource lifecycle:** which component allocates a resource, who holds it, where limits apply, and what triggers its reclamation.

| Resource | Key relationships | What happens when held too long |
|---|---|---|
| Thread | Executes work, owns a stack and object references; may wait on pools or I/O | Exhausts workers, grows queues, inflates stack memory, reduces request capacity |
| Heap | Holds objects allocated or referenced by threads | Grows live set, raises GC pressure, risks `OutOfMemoryError` |
| Off-heap/direct memory | Holds buffers or native data for I/O and libraries | Container memory grows while heap is not full; direct buffer allocation may fail |
| File | Tied to OS handles/descriptors and I/O state | Exhausts handle limits, prevents opening new files, leaks files or locks |
| Socket | Tied to network connections, protocol state, and kernel buffers | Exhausts handles/ports, grows lingering connections, raises timeouts and network errors |
| Pool | Manages a finite set of reusable resources | Runs out of slots, forces requests to wait, causes timeouts or task rejections |

## 3. Threads Are Where Work Holds Other Resources

A thread is the unit of execution. While handling a request, a thread owns its stack and typically holds references to active objects. During execution, a thread may:

1. Read request payloads and allocate intermediate objects.
2. Hold buffers while moving data across processing layers.
3. Borrow a connection from a pool.
4. Read or write files, send or receive socket data.
5. Wait on I/O, locks, or a pooled resource.
6. Finish work, drop references, and close borrowed resources.

A blocked thread is still an active thread. It may not consume CPU while waiting, yet it occupies an executor slot, holds a stack, and can retain a request context, objects, locks, or connections. Adding threads is therefore not a default fix when requests slow down.

### 3.1. Thread Pools and Queues

Executors typically cap worker counts to control concurrency. When all workers are busy, new tasks are queued or rejected depending on configuration.

If a queue is unbounded, the system keeps admitting tasks even when processing falls behind arrival rate. Each queued item may retain a request, payload, and related heap objects. Queue buildup thus simultaneously stretches latency and swells live memory.

An illustrative configuration with bounded workers and queue:

    ExecutorService executor = new ThreadPoolExecutor(
        8,
        16,
        60,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy()
    );

Here, max workers is 16 and the queue holds at most 200 waiting tasks. Once both workers and queue reach their caps, the rejection policy triggers. Actual values must reflect processing time, CPU, per-task memory, and downstream capacity. Close executors when their owning component ends its lifecycle, awaiting in-flight tasks per application shutdown policy.

### 3.2. Threads Waiting on Resources Still Carry Cost

Suppose 100 workers handle requests concurrently, yet the database pool has only 20 connections. If every request needs a connection immediately, many workers block waiting on the pool. Those waiting workers produce zero extra throughput; they simply tie up execution slots and retain request objects.

Raising workers from 100 to 300 in this scenario usually increases waiting tasks and retained memory. Consider lowering intake concurrency, tuning the pool to database capacity, shortening connection hold times, or removing unnecessary waits.

### 3.3. Thread-Locals and Extended References

Data stored in `ThreadLocal` follows the lifetime of the thread. With thread pools, workers are reused across many requests; request data in `ThreadLocal` must therefore be cleared at the end of each task. Otherwise, objects stay retained longer than intended, or stale data from an earlier request leaks into subsequent requests on that worker.

Best practice sets data within task scope and removes it inside a `finally` block or equivalent construct, even when exceptions occur.

## 4. Memory: Heap, Stack, Off-Heap, and OS Memory

Not all application memory lives inside the Java heap. When evaluating JVM memory limits inside containers, examine off-heap regions as well.

### 4.1. Heap

The heap stores Java objects. Threads allocate heap objects and retain them via local variables, fields, collections, queues, caches, or futures. The Garbage Collector reclaims objects once they are no longer reachable from GC roots.

An object stays unreclaimed because a reference path still reaches it—for example:

- A task still sitting in an executor queue.
- A collection or cache holding data longer than intended.
- A blocked thread holding a request context.
- A static field or `ThreadLocal` retaining an object.
- An unfinished callback or future retaining input payloads.

GC cannot free reachable objects simply because a client timed out. The application must cancel or finish the task, clear references, and close associated resources per lifecycle rules.

### 4.2. Thread Stacks

Each platform thread has a dedicated stack for call frames, local variables, and execution state. As thread count rises, total stack memory grows proportionally. Stack size is configured by the JVM and depends on the platform.

Setting thread counts too high can therefore strain native memory or container limits even while heap remains free. Include thread count and stack settings alongside heap when analyzing memory footprint.

### 4.3. Off-Heap and Direct Buffers

Direct buffers are commonly used in I/O to exchange data with native code or the OS without always copying through a heap byte array. They can reduce copying overhead, yet they are not free:

- Data occupies memory outside the heap.
- Allocation and reclamation carry dedicated overhead.
- A buffer referenced by a Java object stays alive as long as that object remains reachable.
- Direct memory limits may differ from heap limits.
- Other native memory, such as JNI libraries, also contributes to process RSS.

When heap stays flat while container memory climbs, inspect direct buffers, native allocations, thread stacks, metaspace, native libraries, and memory-mapped regions instead of looking solely at heap graphs.

### 4.4. Kernel Memory

Files and sockets also use OS-managed memory, such as network send/receive buffers and handle metadata. These regions are not accounted for as heap objects. An application opening many sockets can drive up kernel memory and handle counts even without matching heap growth.

A simple budgeting model for a JVM process:

    Process/container memory
      ≈ Java heap
      + metaspace and code cache
      + thread stacks
      + direct/native memory
      + libraries and memory mappings
      + kernel memory attributed to the workload
      + runtime and OS overhead

This is an investigative breakdown, not an exact additive formula across every platform. How RSS, cgroups, and shared memory are accounted for depends on the OS and runtime. Cross-check JVM figures against container or process telemetry rather than concluding from a single metric.

## 5. Files and Sockets Are OS Resources

Applications access files and sockets through Java APIs, yet their lifecycles are bound to OS resources. Opening a file or socket creates a handle/descriptor and holds kernel state until closed or terminated.

### 5.1. Files

A file workflow typically opens a file, reads/writes, flushes if needed, and closes. Skipping the close step keeps handles open beyond business scope. Typical symptoms include rising open file counts, failures opening new files, retained file locks, or unflushed writes.

Use `try-with-resources` to ensure resources close on scope exit, including exceptions:

    try (InputStream input = Files.newInputStream(path)) {
        byte[] buffer = new byte[8192];
        int count;
        while ((count = input.read(buffer)) >= 0) {
            process(buffer, count);
        }
    }

If one task opens multiple files at once, factor per-task handle usage into concurrency bounds. One worker might open only one file, yet hundreds of concurrent workers create hundreds of open handles.

### 5.2. Sockets

A socket represents a network communication endpoint. A connection may hold:

- A process handle/descriptor.
- Kernel TCP or protocol state.
- Send and receive buffers.
- Application-layer buffers such as byte arrays or direct buffers.
- A waiting thread or task depending on the I/O model.

Close sockets when no longer needed. For persistent or long-lived connections, set appropriate connect, read, and total operation timeouts. Without timeouts, a silent peer or partitioned network can hold threads and connections indefinitely.

When using HTTP clients or networking libraries, understand how the client manages connections, keep-alive, idle connections, and pooling. Closing a response body or stream is part of returning a connection to a reusable state. Skipping this step can exhaust the pool even when the request finished logically.

### 5.3. Handles and Connection Counts

File handle, socket, port, and concurrent connection limits depend on the OS, process/container configuration, and network architecture. Never assume one default fits every environment. Measure open handles, sockets by state, connection creation rate, and close rate.

Common patterns:

- Steadily rising handle count: suspect missing file/socket closes or unreturned connections.
- Many sockets in closing states: review timeouts, keep-alive settings, connection churn, and peer behavior.
- Errors opening new sockets while heap is normal: check handle limits, ephemeral ports, and kernel resources.
- Connections outliving requests: audit pools, response bodies, streams, and exception branches.

## 6. Pools: Bounds, Reuse, and Ownership

Pools manage sets of resources that are costly to create or must be count-limited. Common examples include database connection pools, HTTP connection pools, worker thread pools, and buffer pools.

A pool typically tracks three states:

- **Idle:** resources ready to be borrowed.
- **Leased/active:** resources currently in use by a task.
- **Creating/closing:** resources being initialized or retired.

When a task requests a resource, the pool supplies an idle item or creates one if below the cap. Once at capacity, the task waits or fails on timeout. After finishing, the task returns the resource to the pool for reuse.

Pools do not eliminate resource consumption. They extend resource lifetimes across requests to avoid initialization costs. Consequently, pools carry baseline footprint: connections hold sockets, buffers hold memory, workers hold stacks, and idle items still occupy OS or downstream slots.

### 6.1. A Connection Pool Is a Dependency Chain

For a database connection pool, the typical chain is:

    Request thread
        |
        v
    Acquire connection from pool
        |
        v
    Leased connection
        |
        v
    Socket to database
        |
        v
    Database session and DB-side resources

Holding a leased connection too long reduces availability for other requests. If a task holds a connection while calling an external API or waiting on a lock, hold duration climbs while the database sits idle. Confine leases strictly to database access and avoid holding connections across unrelated waits.

JDBC example:

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement(
                 "select status from orders where id = ?")) {
        statement.setLong(1, orderId);
        try (ResultSet result = statement.executeQuery()) {
            if (result.next()) {
                return result.getString("status");
            }
        }
    }

With `try-with-resources`, `ResultSet`, `PreparedStatement`, and `Connection` close in reverse creation order. For pooled connections, `close()` normally returns the connection to the pool without necessarily closing the physical socket right away. Verify your pooling library's exact contract.

### 6.2. Sizing Pools to Downstream Capacity

A larger pool is not always better. For databases, total concurrent connections must fit within the database's budget after reserving capacity for administration, migrations, and other clients.

If each replica caps its pool at 30 connections and the service runs 10 replicas, the application can open up to 300 connections. When autoscaling adds replicas, potential connections grow too. Budget system-wide:

    Total max connections
      = replica count × per-replica connection limit
        + other connection sources

Size limits according to database capacity and test scale-out scenarios. Oversized pools burden the database with excess sessions without raising throughput, while worsening context switching, lock contention, and memory overhead.

### 6.3. Timeouts and Fairness When Waiting on Pools

Every pool needs an acquisition timeout. Without one, requests can wait indefinitely while holding threads and associated objects. Align acquisition timeout with the overall request deadline: pool wait plus query time and subsequent steps must fit within the latency budget.

On timeout, handle the error explicitly, emit metrics, and return an appropriate response. Never automatically trigger aggressive immediate retries, as retries spike load right when the pool or database is struggling.

## 7. Lifecycle Stages and Ownership Handoff Points

A resource can span multiple layers. Clarifying who owns it and when ownership transfers is essential.

| Stage | Question to answer | Examples |
|---|---|---|
| Allocation | Which component creates the resource? | Executor spawns worker; pool opens connection; API opens file |
| Acquisition | Who currently holds the resource? | Request thread holds a connection lease |
| Usage | How long is the resource held? | Database query, stream read, buffer processing |
| Handoff | Can it transfer to another component? | Submitting task to executor; returning buffer to pool |
| Reclamation | Who closes, returns, or destroys it? | `close()`, `release()`, `shutdown()` |
| Verification | Do metrics confirm the resource was reclaimed? | Active connections drop; open files stay stable |

A straightforward rule: **the component creating a resource or explicitly taking ownership must define release responsibility**. If an API returns a stream, connection, or buffer, docs and code must state clearly whether the caller must close or return it.

Avoid holding one scarce resource while waiting on another whenever operations can be reordered. For instance, do not hold a database connection while calling an external payment API. If holding multiple resources is unavoidable, enforce a consistent acquire/release order to prevent deadlocks.

## 8. When Limits Form Cascading Bottlenecks

Because resources depend on one another, pressure on one limit propagates to others.

### Scenario A: Pool Exhaustion Ties Up Threads

1. Database responds slowly; connection leases lengthen.
2. Idle connections drop to 0.
3. New requests wait to acquire connections.
4. Worker threads stay occupied by waiting requests.
5. Executor queue grows; every queued task retains heap objects.
6. Latency and live memory rise; requests eventually time out or the system sheds load.

Looking only at thread dumps shows threads waiting on the pool. Looking only at heap shows abundant request objects. The root cause may be slow queries or database overload. Correlate metrics over the same window.

### Scenario B: Unclosed Sockets Break Pool Availability

1. Requests receive responses from an external service.
2. An exception branch fails to close the response body or stream.
3. Connections fail to return to idle state.
4. Active or pending counts climb; the pool runs out of slots.
5. Threads block waiting on the pool and requests time out.
6. Retries add load and prolong the outage.

Audit both success and error paths, especially timeout, cancel, and client disconnect branches.

### Scenario C: Adding Workers Raises Memory and Downstream Pressure

1. Rising latency prompts operators to raise worker counts.
2. More requests run concurrently, retaining stacks, buffers, and objects.
3. Requests contend for connections or sockets to a fixed-capacity downstream service.
4. Waiting tasks, memory usage, and context switching all rise.
5. Throughput stays flat because the real limit lies downstream.

Capping concurrency at ingress and per dependency stabilizes the system better than adding workers.

## 9. Resource Budgets Must Be Calculated Together

Each resource type needs its own bound, and those bounds must be mutually compatible.

### 9.1. Thread and Concurrency Budget

Set worker counts based on workload type and CPU/I/O capacity. CPU-bound work rarely benefits from workers far exceeding available CPUs. I/O-bound work may use higher concurrency, yet workers must still align with connection, socket, memory, and external service limits.

Measure:

- Active, idle, and blocked worker counts.
- Queue depth, oldest item age, and rejected task counts.
- Actual execution time vs. time spent waiting on pools, locks, and I/O.
- CPU utilization, throttling, and context switching where exposed by the environment.

### 9.2. Memory Budget

Budget heap alongside direct/native memory, stacks, metaspace, and process overhead. Leave headroom for GC, traffic spikes, and runtime tasks. Container limits must exceed expected total footprint; heap must never consume the entire container limit.

Monitor heap used/committed, GC pauses, thread count, direct buffer usage, process RSS, and container memory usage together. When RSS climbs while heap stays flat, investigate off-heap memory.

### 9.3. File and Socket Budget

Count open handles by type over time. Track open/close rates, active/idle connections, socket states, and process/container limits. Set connection and I/O timeouts; cap concurrent requests to each dependency.

### 9.4. Pool Budget

For every pool, document:

- Minimum and maximum sizes.
- Idle, active/leased, and waiting counts.
- Acquisition timeout and resource hold duration.
- Creation, health-check, idle eviction, and shutdown-closing policies.
- Total capacity multiplied across replicas and co-tenant clients.

Design pools as an integrated system. For instance, if each request needs one database connection and one HTTP connection, setting both pools high can generate higher concurrency than either the database or HTTP service supports. Cap concurrency at the calling layer and define resource acquisition order clearly.

## 10. Observing and Diagnosing by Symptom

No single metric proves a leak or bottleneck. Align load spikes, request latency, and per-resource telemetry on the same timeline.

| Symptom | Check first | Investigation direction |
|---|---|---|
| Slow requests, many waiting workers | Thread dumps, queue depth, pool pending | Determine whether threads wait on pools, locks, or I/O |
| Active connections stay near max | Acquire wait, lease duration, query latency | Look for slow queries, unclosed code paths, or an undersized pool relative to capacity |
| Heap climbs with load and fails to drop | Heap dumps, dominator trees, GC logs | Find queues/caches/`ThreadLocal` retaining objects or unfinished tasks |
| RSS climbs while heap stays flat | Direct memory, thread count, native allocations, container metrics | Separate off-heap, stack, native library, and kernel pressure |
| Open files/sockets climb steadily | Handle counts, socket states, open/close rates | Audit missing closes, response bodies, streams, and timeouts |
| Low CPU yet high latency | Thread states, I/O wait, pool wait | Locate waiting points and slow dependencies |
| High CPU, growing queues | CPU profile, throttling, task duration | Find CPU-bound work, retries, or excessive concurrency |
| Errors appear during scale-out | Total pool capacity, replica count, database/OS limits | Recalculate system-wide budgets |

A diagnostic sequence can proceed as follows:

1. Select an incident window and pinpoint which request or dependency slowed down first.
2. Compare request rate, latency, and error rate with queue depth and worker counts.
3. Inspect thread dumps to measure proportions of running, blocked, waiting, and parked threads; read stack traces to locate wait points.
4. Correlate pool active/idle/pending counts, acquire timeouts, and lease durations.
5. Check heap, GC, direct/native memory, and thread counts to separate heap pressure from off-heap pressure.
6. Inspect file/socket handles, lingering connections, and I/O timeouts.
7. Identify the root resource being held or exhausted, then adjust lifecycles, concurrency, timeouts, or capacity at the right layer.
8. Re-check the same metric group afterward to confirm the bottleneck subsided without shifting onto another dependency.

When capturing thread dumps, collect multiple snapshots spaced briefly apart. A single snapshot shows one instant; multiple snapshots distinguish normal waits from stuck threads. Protect heap dumps carefully, as dumps may contain sensitive payloads or request data.

## 11. Design Principles to Avoid Dangerous Dependencies

1. **Bound every queue and pool.** Unbounded queues turn overload into memory growth and long latencies. Unbounded pools push overload onto databases or the OS.
2. **Align timeouts with overall deadlines.** Coordinate connect, read, acquire, and processing timeouts so requests never exceed their budget.
3. **Keep lease durations short.** Hold connections, locks, files, or sockets only during the step that needs them.
4. **Close resources on every branch.** Cover success, exception, timeout, cancellation, and client disconnect. Use `try-with-resources` when APIs implement `AutoCloseable`.
5. **Return resources to the right pool.** Distinguish closing wrappers, returning leases, and closing physical connections per library contract.
6. **Never hold resources across unrelated waits.** Avoid holding a database connection while calling an external API or waiting on slow operations.
7. **Avoid acquisition cycles.** If a task must acquire multiple resource types, standardize acquire/release order; consider splitting stages to avoid holding them simultaneously.
8. **Apply backpressure.** Once capacity limits are hit, slow intake, fail fast, or throttle producers instead of queuing indefinitely.
9. **Budget capacity system-wide.** Multiply per-instance limits by max replicas and add load from other clients.
10. **Measure wait times alongside utilization.** High active pool counts can reflect either scarce capacity or prolonged leases; each requires a different fix.
11. **Design graceful shutdown.** Stop accepting new work, let active tasks finish within a deadline, close app-owned pools/clients/executors, and verify handle release.
12. **Test under overload and dependency failures.** Simulate pool exhaustion, slow databases, socket timeouts, blocked workers, and shutdown with active tasks.

## 12. End-to-End Example: Tracing One Request

Suppose an endpoint loads order details, reads an attached file, and queries the database:

1. The HTTP server receives the request and submits a task to an executor.
2. A worker pops the task from the queue. The worker owns a stack and holds the request object.
3. The application allocates order objects and a file-reading buffer.
4. The application opens the file inside `try-with-resources`, reads data, and closes the file.
5. The application borrows a connection from the database pool. During the lease, the connection represents a database session and socket.
6. The application runs the query, reads results, closes statements/result sets, and returns the connection to the pool.
7. The application builds the response, finishes the task, and drops unnecessary references.
8. The container and JVM continue managing memory; GC reclaims unreachable objects when appropriate.

Every step carries its own bound: queue and workers cap active work; heap and direct memory cap in-process data; file handles cap open files; the pool caps leased connections; sockets and the database cap physical connections. A request completes quickly and safely only when those bounds coordinate properly.

If step 5 waits too long on the pool, the worker stays occupied holding request objects. If step 4 leaks the file handle, handles outlive the request. If step 6 keeps the connection while doing unrelated work, pool capacity shrinks for other requests. If the response buffer is oversized, heap or direct memory grows. The dependency map ties each symptom back to its exact step in the lifecycle.

## 13. Checklist for Auditing a Processing Path

When reviewing an endpoint, background job, or consumer, trace these questions:

- Which executor receives the task? What are max workers and max queue size? What happens when full?
- What objects and buffers does each request create or hold? Is anything retained in caches, queues, futures, or `ThreadLocal`?
- Are files, streams, sockets, or response bodies opened? Which component closes them?
- Are connections or resources borrowed from pools? Where does each lease start and end?
- Is one resource held while waiting on another resource, calling external services, or waiting on locks?
- Does every wait have a timeout aligned with the overall deadline?
- On exception, timeout, or cancellation, are all resources returned or closed?
- Are per-instance pools and limits still safe at maximum replica count?
- Which metrics indicate when queues, pools, handles, heap, direct memory, and threads approach limits?
- Does shutdown stop intake, finish or cancel tasks, and close application-owned resources?

A solid map reveals the request path, each resource's owner, applicable limits, and signals confirming resource return. Once those relationships are clear, operators can rapidly separate under-capacity from prolonged holds, lifecycle leaks, and external dependency failures.
