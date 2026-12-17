# Request-Scoped, Task-Scoped, and Application-Scoped Resources

## 1. Why Manage Resources by Lifecycle Scope?

A runtime application handles many concurrent requests, executes background tasks, and maintains shared components throughout its uptime. Every activity requires specific resources: CPU to run code, heap to hold objects, off-heap memory for direct buffers, threads to execute work, file descriptors to open files or sockets, connections to access databases, and buffers to transfer data.

These resources have different lifetimes. A buffer needed only while reading one request can be reclaimed immediately afterward. An email-sending task may continue running after the request that triggered it has finished. A connection pool needs to serve many requests until the application stops. Assigning the wrong ownership scope can cause an application to release resources prematurely, hold them too long, or instantiate too many copies of the same component.

Lifecycle management starts with three questions:

- Who owns the resource and is responsible for ending its use?
- Over what time span does the resource need to exist?
- When work succeeds, fails, times out, or is cancelled, how is the resource returned or released?

Lifecycle scope is not merely where a variable or object is placed. It defines ownership, usage bounds, sharing rules, and reclamation timing.

## 2. Three Primary Lifecycle Scopes

### 2.1. Request-Scoped Resources

Request-scoped resources are needed only while processing an individual request, such as an HTTP request or an RPC call. Once the request completes, fails, or is cancelled, resources in this scope must be returned or released.

Common examples:

- Request context holding correlation IDs, authentication details, and the request deadline.
- Intermediate objects, temporary buffers, or decoded payloads used solely to build the response.
- Transactions and statements serving a single database operation.
- Temporary files created to process uploaded content.
- A connection borrowed from a connection pool while executing queries.

A connection borrowed from a pool must be distinguished from the connection pool itself. A request owns only the borrowed connection lease; it does not own the pool and must never close the pool when finishing. In Java APIs following the JDBC contract, calling `close()` on a pooled connection typically returns it to the pool for reuse.

Example of managing JDBC resources within an operation's scope:

```java
void loadAccount(DataSource dataSource, long accountId)
        throws SQLException {
    String sql = "SELECT id, balance FROM account WHERE id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, accountId);

        try (ResultSet result = statement.executeQuery()) {
            if (result.next()) {
                long id = result.getLong("id");
                BigDecimal balance = result.getBigDecimal("balance");
                // Map data into the application result.
            }
        }
    }
}
```

`try-with-resources` guarantees handles are closed even when statements throw exceptions. If the connection came from a pool, closing returns it to the pool. In real applications, transactions should open and close along proper business boundaries; avoid holding a connection while waiting on external services unnecessarily.

Never place request objects, response objects, transactions, or request-only data into `static` fields, shared caches, or background tasks that may outlive the request. Such references retain memory, operate on stale data, or access an already-closed context.

### 2.2. Task-Scoped Resources

A task is a unit of work that may run synchronously or asynchronously—such as processing a message, generating a report, sending notifications, syncing data, or running a scheduled job. A task can be spawned by a request yet continue after the request has already sent its response.

Task-scoped resources must live long enough to finish the job and be released when the task completes, fails, exceeds its deadline, or is cancelled. Examples:

- Input streams reading an object from a storage backend.
- Temporary files used to assemble a report.
- Buffers used to process a message.
- Transactions wrapping only the data-update portion of a task.
- Connection or session resources dedicated solely to that task.

When launching a background task from a request, pass only the required data as a DTO or immutable values, such as job ID, correlation ID, and deadline. The task acquires its own scoped resources. Do not retain the full request context for reuse after the request ends.

```java
record ReportJob(String reportId, String traceId, Instant deadline) {}

void submitReport(ReportJob job, ExecutorService executor) {
    executor.submit(() -> generateReport(job));
}

void generateReport(ReportJob job) {
    try (InputStream input = openSource(job.reportId())) {
        // Read data and build the report within task scope.
    } catch (IOException e) {
        // Record error per retry policy or mark task failed.
    }
}
```

Task cancellation must be paired with stopping execution and releasing resources. With `ExecutorService`, `Future.cancel(true)` sends an interrupt signal to the running thread. The task must cooperate with interruption: check interrupt status at appropriate points, never swallow `InterruptedException`, and place resource closing in `finally` or `try-with-resources`. An I/O library or driver that does not support interruption may keep blocking the thread; therefore, connection and operation timeouts remain necessary.

If a task spawns subtasks, clearly define ownership and cancellation rules. When the parent task is cancelled, are subtasks still valid or should they stop too? If a subtask must proceed independently, copy required data into its own context and manage its lifecycle as an independent task.

### 2.3. Application-Scoped Resources

Application-scoped resources are initialized when the application or a runtime component starts, shared across many requests or tasks, and closed only when their owning component shuts down.

Examples:

- Data sources and connection pools.
- HTTP clients, message broker clients, or remote service clients.
- Thread pools, schedulers, and shared workers.
- Capacity-bounded caches.
- Buffer pools or thread-safe shared data structures.
- Metrics collectors and runtime state managers.

These components carry significant initialization overhead and are built for reuse. Re-creating them per request drives up threads, sockets, connections, and memory while losing the benefits of pooling and persistent connections.

Shared components must have clear concurrency guarantees. Share a client or cache across threads only when its API supports concurrent access. If an object is not thread-safe, restrict access or create it in a narrower scope.

When the application stops, perform a controlled shutdown:

1. Stop accepting new requests and stop scheduling new work.
2. Give in-flight requests and tasks a finite grace period to finish.
3. Cancel or interrupt remaining tasks once the grace period expires.
4. Close clients, pools, schedulers, and shared resources in dependency order.
5. Log tasks that failed to terminate and unreleased resources for investigation.

Never close shared connection pools, executors, or clients inside a request handler. A single request does not own the lifecycle of those components.

### 2.4. Comparing the Scopes

| Scope | Start point | End point | Examples | Risk of mismanagement |
|---|---|---|---|---|
| Request | When a request is received | When the request finishes, fails, or is cancelled | Request context, transaction, temporary buffers, borrowed connection | Retaining resources past response or accidentally closing shared resources |
| Task | When a job is submitted for execution | When the job finishes, fails, times out, or is cancelled | Streams, temp files, message-processing buffers | Task using an expired context or leaking resources on cancellation |
| Application | At application/component startup | At owning component shutdown | Connection pool, HTTP client, executor, cache | Repeated creation, ballooning resource counts, or failing to close on shutdown |

Some resources have a scope narrower than a request, such as a stream used for a single read operation. Conversely, a task may contain multiple sub-operations with their own lifecycles. Pick the smallest scope sufficient for the job and place ownership where end-of-lifecycle cleanup can be guaranteed.

## 3. Rules for Ownership, Borrowing, and Releasing

### 3.1. Distinguishing Ownership from Usage

A component can use a resource without owning its lifecycle. For instance, a handler borrows a connection from a pool; a request uses an application-wide HTTP client; a task runs on a runtime-managed executor. Permission to use does not grant permission to close a shared component.

For every resource, specify:

- **Owner:** the component responsible for creating or borrowing the resource and ensuring its use ends properly.
- **User:** the component performing work with the resource.
- **Termination method:** closing, returning to a pool, cancelling a task, deleting a temp file, or letting memory management reclaim the object.
- **Transfer rules:** if a resource is handed off to another task, specify exactly when the receiver assumes responsibility.

Avoid letting multiple components believe they own the same resource. That can cause double-closing, use-after-close, or neither component releasing the resource.

### 3.2. Deterministic Release

For files, sockets, streams, statements, locks, and native handles, release them immediately once done. In Java, prefer `try-with-resources` for `AutoCloseable` types; use `finally` when the API lacks it. Never rely on the garbage collector to close files or sockets on time.

Heap objects are reclaimed by the garbage collector once no longer reachable. However, an object that is no longer business-relevant can still be retained by caches, static collections, listeners, `ThreadLocal`, callbacks, or unfinished tasks. Heap management therefore still demands reference hygiene and size caps even without calling `close()` on ordinary objects.

Off-heap and direct buffers reside outside the heap. They reduce copying overhead or GC pressure in appropriate cases, yet still consume process memory. Use buffer managers or pools strictly per library contracts, return buffers after use, and avoid retaining references to returned buffers. Never invoke internal or unsupported JVM deallocation mechanisms directly.

Threads are not reclaimed by closing a file-like handle. Finish the work, signal threads to stop cooperatively, and shut down the owning executor. CPU likewise cannot be closed with `close()`; applications control CPU by bounding concurrent work, avoiding unnecessary loops, and stopping execution when deadlines expire or tasks are cancelled.

### 3.3. Handling All Exit Paths

The lifecycle must hold across all four outcomes: success, exception, timeout, and cancellation. An abnormal exit path must never bypass resource release.

```java
Path temporaryFile = createTemporaryFile();
try {
    processUpload(temporaryFile);
} finally {
    Files.deleteIfExists(temporaryFile);
}
```

This example deletes the temporary file even if upload processing fails. In production systems, also plan how to clean up leftover files after abrupt process kills, such as storing files in TTL-managed directories with a safe cleanup job.

## 4. Resource Limits and Load Control

Timely release is still insufficient if the system permits unbounded resource creation. Every resource needs limits on count, capacity, or duration matched to application and dependency capabilities.

| Resource | Common limiting techniques | Metrics to monitor |
|---|---|---|
| CPU | Cap concurrent jobs, break up tasks, set deadlines | CPU usage, execution time, throttling rate |
| Heap | Cap request sizes, bound caches by size/weight, avoid long-lived retention | Heap used/committed, allocation rate, GC pauses |
| Off-heap | Cap direct buffers and pools, size buffers appropriately | Direct/mapped memory, process RSS |
| Thread | Use executors with bounded threads and queues | Live threads, queue depth, wait time |
| File/socket | Close handles, cap concurrent operations, set timeouts | Open file descriptors, socket states, resource open errors |
| Connection | Cap pool size, acquisition wait, and hold duration | Active/idle connections, pending borrowers, acquire latency |
| Buffer | Cap count and size, return buffers to pool exactly once | Buffers in use, pool utilization, allocation rate |

### 4.1. Concurrency and Queue Bounds

Thread pools control how many tasks run simultaneously. Bounded queues limit how many tasks wait. If a queue is unbounded and arrival rate exceeds processing rate, backlog grows and consumes heap until the application degrades or runs out of memory.

Example of an executor with bounded threads and queue:

```java
ExecutorService ioExecutor = new ThreadPoolExecutor(
        8,
        32,
        60,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(500),
        new ThreadPoolExecutor.AbortPolicy()
);
```

These numbers are configuration examples, not universal defaults. With a bounded queue like this, `ThreadPoolExecutor` fills core threads first, enqueues tasks, and only scales up to max threads once the queue fills. When capacity is exhausted, `AbortPolicy` throws `RejectedExecutionException`; the application must translate this into an overload response or appropriate backpressure.

Never inflate thread counts or queue capacities merely to mask slow processing. More threads increase context switching, stack memory, and pressure on dependencies. Larger queues make requests wait longer, expire before execution, and generate wasted work.

### 4.2. Estimating Concurrency Demand

Little's Law gives the average relationship among items in the system, arrival rate, and dwell time:

\[
L = \lambda \times W
\]

Where `L` is average items in the system, `λ` is average arrival rate, and `W` is average time an item remains in the system. For example, if a system processes 200 requests per second and each stays 0.25 seconds on average, roughly 50 requests are active or waiting at any moment.

This is a baseline average estimate to start design. When setting real limits, factor in peak bursts, latency distributions, p95/p99, database or downstream limits, and failure headroom. Never pick thread or connection caps solely from an average without load testing.

### 4.3. Timeouts and Deadlines

Timeouts prevent an operation from holding resources indefinitely. Separate timeout layers typically need explicit configuration:

- Pool connection acquisition timeout.
- Remote service connect timeout.
- Socket read and write timeouts.
- Query or business operation execution timeout.
- Overall request or task deadline.

The overall deadline should propagate across processing steps. Each step uses the remaining budget instead of starting a fresh full timeout. If a request has a 2-second budget and already spent 1.5 seconds in earlier steps, the next call has at most around 0.5 seconds left, excluding margin for returning the response.

Timeouts do not always halt running code automatically. CPU-bound work must explicitly check deadlines or cancellation flags. I/O calls need timeouts at the API or driver level. If only the calling thread times out while underlying work keeps running, the system continues burning threads, connections, and CPU after the caller gave up.

Retries also consume resources. Retry only when operations are safe or idempotent; apply backoff and jitter, cap attempts, and honor the overall deadline. Uncoordinated retries against an overloaded dependency trigger retry storms that worsen incidents.

## 5. Monitoring Resources in JVMs and Containers

Never judge application health from a single CPU or heap chart. Combine metrics across three layers: runtime, container/process, and business behavior.

### 5.1. JVM Metrics

- **Heap:** used, committed, and max size; object allocation rate; post-GC heap trend; GC frequency and pause times.
- **Off-heap:** direct/mapped buffer usage, native memory used by libraries, and trends over time.
- **Thread:** live threads, runnable/blocked/waiting threads; per-executor thread counts; queue depth and wait times.
- **Connection pool:** active/idle connections, pending wait count, acquisition time, and hold duration.
- **Task:** running, waiting, expired, and cancelled task counts, plus execution time by task type.

### 5.2. Process and Container Metrics

The `-Xmx` heap limit is not the entire container memory limit. Process memory also includes metaspace, code cache, thread stacks, direct buffers, library native allocations, and memory-mapped files. Thus, a JVM with spare heap space can still approach the container memory limit or be killed by the OS for running out of memory.

Monitor additionally:

- Process/container RSS or working set relative to the memory limit.
- CPU usage relative to CPU quota and throttled time.
- Open file descriptors and sockets by state.
- OOM kills, restarts, and container resource-throttling events.

In containers, verify the effective limits visible to the runtime and how the JVM detects cgroups. Setting max heap too close to the memory limit leaves insufficient space for thread stacks, direct memory, and native allocations.

### 5.3. Business and Workload Metrics

Pair resource metrics with traffic and request latency: in-flight requests, throughput, error rate, timeouts, p50/p95/p99 latency, queue wait time, and dependency latency. If queue depth and latency climb while CPU stays low, the system may be waiting on I/O or bottlenecked at a pool. If CPU and throttling rise, CPU limits or compute-heavy tasks may be the culprit.

Use bounded-cardinality metric labels such as task type or pool name. Avoid high-cardinality labels like request ID, user ID, or parameterized URLs; they can cause the metrics system itself to consume excessive memory.

## 6. Identifying Bottlenecks and Resource Leaks

A single data point is not enough to declare a leak. Track trends over time and correlate with traffic, deployments, and configuration changes.

| Symptom | Evidence to inspect | Initial investigation path |
|---|---|---|
| Heap climbs steadily across GC cycles | Post-GC heap, heap dump, retained size | Look for unbounded collections/caches, unregistered listeners, `ThreadLocal`, or tasks holding references |
| Process memory climbs while heap stays stable | RSS, direct buffers, native memory, thread count | Inspect off-heap usage, native libraries, thread stacks, and memory mappings |
| Thread count climbs over time | Thread count, thread dumps, thread names and stacks | Look for repeatedly created executors, non-terminating threads, or blocked tasks |
| File/socket open failures | File descriptors, socket states, allocation stacks | Audit all close paths for files/sockets, OS limits, and hung connections |
| Connection pool exhausted | Active connections, pending borrowers, acquire latency | Look for slow queries, overly long holds, long transactions, or error paths skipping close |
| High CPU or throttling | CPU usage, quota, runnable threads, profiler | Find CPU-heavy loops, repeated processing, heavy serialization, or excessive concurrency |
| Queue grows and tasks get increasingly delayed | Queue depth, queue wait, arrival rate, service time | Confirm whether arrival exceeds service rate; cap load, apply backpressure, or cut work |

An investigation workflow can follow these steps:

1. Identify when the anomaly began and the traffic profile at that time.
2. Inspect metrics per resource type alongside JVM, container, and OS limits.
3. Capture heap dumps, thread dumps, or native/FD telemetry when appropriate and permitted in production.
4. Locate components creating, retaining, or borrowing resources; audit success, exception, timeout, and cancellation paths.
5. Fix the faulty lifecycle or limit, then re-test under representative load and monitor post-change trends.

For connection pools, do not raise `maxPoolSize` immediately upon seeing exhaustion. First verify whether connections are held while waiting on another service, queries are slow, transactions are too long, or a code path forgets to return connections. Scaling a pool beyond database capacity can overload the database and slow down the entire system.

For sockets, `TIME_WAIT` states occur normally after TCP connections close. Distinguish normal network states from handles still held open by the process; inspect socket metrics alongside file descriptor counts and application connection behavior.

## 7. Common Design Mistakes

- **Creating pools per request:** every request creates new threads, connections, or clients, scaling resource count linearly with load. Initialize shared components at application scope.
- **Holding a connection across an entire request:** connections sit occupied while code runs non-database work. Narrow transactions and borrow duration.
- **Passing request objects to background tasks:** tasks may access expired contexts or retain large object graphs. Extract needed fields into an independent message/DTO.
- **Using unbounded queues:** backlogs consume heap and inflate wait times. Use bounded queues, backpressure, and controlled rejection policies.
- **Setting timeouts only on the caller side:** underlying I/O or work may keep executing. Enforce timeouts at the execution layer and support cancellation.
- **Relying on GC to close files or sockets:** GC timing is non-deterministic. Close handles immediately after use.
- **Returning buffers to pools too early or multiple times:** another component may read overwritten data or corrupt the pool. Define strict ownership and return buffers only when no users remain.
- **Failing to shut down executors:** threads and tasks can keep the JVM alive or retain resources after stopping traffic intake. Application-level owners must manage shutdown.
- **Unbounded or simultaneous retries:** retries pile load onto struggling dependencies. Use capped attempts, backoff, jitter, and deadlines.

## 8. Process for Choosing Scope and Auditing Lifecycles

When designing a feature, follow this sequence:

1. List every resource the feature needs: memory, buffers, threads, files, sockets, connections, and clients.
2. Determine the work scope requiring each resource: one operation, one request, one background task, or the whole application.
3. Choose an owner capable of controlling termination; distinguish self-created resources from pool-borrowed leases.
4. Set caps on capacity, count, concurrency, and wait time.
5. Define cleanup behavior for success, exception, timeout, cancellation, and shutdown.
6. Add metrics tracking counts, hold duration, wait time, and utilization.
7. Test under load, slow dependencies, task cancellation, and application shutdown.

Before deploying a feature to production, verify:

- Does each resource have one clear owner and an appropriate lifecycle scope?
- Are pooled resources always returned?
- Can any error or cancellation branch skip release?
- Are queues, caches, pools, buffers, and concurrency bounded?
- Are timeouts propagated end-to-end and able to halt underlying work?
- Do background tasks depend on expired request contexts?
- Are application-scoped resources shut down in order within a finite grace period?
- Are metrics sufficient to distinguish CPU, heap, off-heap, thread, file/socket, and connection bottlenecks?

## 9. Conclusion

Request-scoped resources fit work that ends with the request; task-scoped resources belong to jobs that may continue independently; application-scoped resources serve many requests and tasks until their owning component shuts down. Separating these three scopes cleanly prevents prematurely closing shared components, holding resources too long, and creating unbounded resources.

A resilient runtime design combines clear ownership, deterministic release, load bounds, enforceable timeouts, and telemetry across both JVM and container layers. Applied consistently, these practices enable the application to handle concurrent load, halt work safely, and diagnose bottlenecks or leaks from operational evidence.
