# Finite Resources and the Shared-Resource Application Model

A runtime application always executes within a constrained environment. The CPU has only a fixed number of cores and a finite amount of processing time; memory is limited; the operating system caps the number of files and sockets a process can open; a database can sustain only a certain number of concurrent connections; and threads, queues, and buffers also consume resources. When multiple requests arrive together, they compete to use these resources.

Runtime resource management is the discipline of controlling how an application allocates, shares, uses, and releases resources throughout the lifecycle of a process. This scope covers CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers. The goal is to keep the application stable under expected load, limit impact during load spikes, detect bottlenecks or leaks early, and recover gracefully when a resource is exhausted.

## Learning Objectives

After completing this lesson, learners will be able to:

- Explain why runtime resources are finite and why multiple requests must share them.
- Identify the major resource categories in an application, along with their limits and common exhaustion symptoms.
- Describe the resource allocation, usage, and reclamation lifecycle.
- Explain the roles of pools, concurrency limits, queues, timeouts, and backpressure.
- Read baseline metrics to distinguish between high load, resource contention, and leaks.

## 1. Runtime Resources Are Finite

Runtime resources are capabilities or objects that an application needs during execution. Some are provided directly by the operating system or hardware; some are managed by a runtime such as the JVM; and some are external resources accessed over the network.

| Resource | What the application uses it for | What can happen when exhausted or overloaded |
|---|---|---|
| CPU | Running code, computation, encryption, decompression, and data processing | Latency increases, work queues grow, requests time out; CPU quota can cause process throttling |
| Heap | Storing objects created by the application and managed by the garbage collector | Frequent GC runs, long pauses, allocation failures, or `OutOfMemoryError` |
| Off-heap and native memory | Storing direct buffers, native memory regions, native libraries, and parts of runtime structures | The process may be terminated by the OS for exceeding the memory limit even when heap is not full |
| Thread | Executing concurrent tasks | Thread creation failures, CPU-heavy context switching, rising stack memory, sluggish responsiveness |
| File descriptor | Opening files, pipes, and I/O objects managed by the OS | Unable to open new files or sockets; errors may surface across multiple unrelated features |
| Socket and network connection | Communicating with clients, other services, or databases | Connection refusals, port or descriptor exhaustion, rising timeouts and network errors |
| Connection pool | Reusing connections to databases or external services | Requests wait to borrow connections, acquisition timeouts occur, downstream services become overloaded |
| Buffer and queue | Holding temporary data or pending work items | Rising memory usage, accumulating latency, dropped data, or the system stops accepting new work |
| Cache | Reducing repeated data fetches or redundant computation | Unbounded caches drive up memory usage; undersized caches increase load on the data source |

Limits can come from multiple layers. A host machine has a fixed number of CPUs and physical RAM; a container has a CPU quota and memory limit; the operating system enforces process limits; the JVM sets heap and specific memory region limits; the application itself sets pool and queue bounds; and dependent services have their own quotas. The effective limit of a processing flow is usually the tightest constraint across those layers.

Therefore, "the machine still has spare resources" does not mean "the application can accept more requests." For example, the machine may still have free RAM while the database connection pool is full; CPU usage may be low while the thread pool already has a long queue; or the heap may still have headroom while the process has hit the container memory limit due to direct buffers and thread stacks.

## 2. The Shared-Resource Application Model

In a server application, multiple requests are typically processed concurrently within the same process. They may share the heap, CPU, thread pools, caches, connection pools, buffers, and limit configurations. Requests that are independent at the business level can still contend with one another at the runtime level.

The sharing layers can be structured as follows:

1. **Request or task:** a unit of work that requires CPU, memory, and possibly connections or I/O.
2. **Application instance:** a running instance of the application, usually containing shared pools, caches, and resource managers.
3. **Process and runtime:** the process along with the JVM or another runtime, subject to limits on memory, threads, descriptors, and CPU time.
4. **Container or host:** multiple processes may share CPU, RAM, disk, and network bandwidth.
5. **Dependent services:** databases, message brokers, or external APIs with their own capacity and limits; multiple application instances may access them concurrently.

A pool is a common mechanism for multiple requests to share a finite set of resources. For instance, a connection pool holds a set of already open database connections. When a request needs to run a query, it borrows a connection, performs its work, and returns the connection to the pool. Reuse avoids the overhead of repeatedly opening connections and allows the application to cap concurrent connections.

Thread pools follow a similar principle: a set of threads are reused to execute many tasks. Buffer pools can reuse temporary memory regions. A semaphore can limit the number of tasks entering an expensive section simultaneously. All of these mechanisms turn a shared resource into a controllable capacity.

Overview diagram of a request passing through resource control points:

~~~mermaid
flowchart TD
    A[Request arrives] --> B{Admission quota available?}
    B -- No --> C[Reject or report busy]
    B -- Yes --> D[Enqueue into bounded queue]
    D --> E[Worker picks up task]
    E --> F[Borrow connection or buffer if needed]
    F --> G[Execute processing]
    G --> H[Return or release resources]
    H --> I[Return response]
    F --> J{Wait timed out?}
    J -- Yes --> K[Cancel operation and release allocated resources]
    J -- No --> G
~~~

The key point of the shared model is that every request must abide by a shared budget. If one request holds a connection for too long, other requests may fail to borrow one. If a task monopolizes the CPU continuously, other tasks slow down. If the work queue is unbounded, the application can keep accepting load even when processing rate falls below arrival rate, causing latency and memory usage to grow steadily.

## 3. Concurrency, Processing Capacity, and Shared Limits

Concurrency is the number of work items being processed or waiting within a given time window. Increasing concurrency can raise throughput when spare resources exist and tasks frequently wait on I/O. However, increasing the number of simultaneous requests does not automatically make the system faster. Once shared resources are saturated, higher concurrency typically increases contention, context switching, wait times, and request timeouts.

Little's Law is commonly used to estimate the relationship between throughput, processing time, and the number of work items in the system:

**Average items in the system = average throughput × average time in the system**

For example, if a service receives an average of 120 requests per second and each request stays in the system for an average of 0.25 seconds, the average number of requests currently being processed or waiting is about 30. This is a steady-state average estimate, not a thread pool setting or maximum limit. During traffic bursts or prolonged wait times, the number of concurrent requests also increases.

Each resource type requires its own limit calculation:

- **CPU:** capacity depends on the number of allocated cores and the CPU time consumed per request. Compute-heavy tasks can saturate the CPU even with a small number of threads.
- **Memory:** must account for heap objects, direct buffers, native allocations, thread stacks, metaspace, code cache, and process overhead.
- **Thread:** platform threads typically consume stack memory and scheduling overhead. Creating too many threads can increase memory usage and context switching.
- **Database connection:** total connections across all application instances must fit within the database's allowed budget, while leaving headroom for administration and other clients.
- **File descriptor and socket:** must account for files, client connections, outbound connections, logs, and other I/O objects held by the process.

When deploying multiple replicas, you cannot look only at a single instance's limits. If each instance has a database pool maximum of 30 connections and the system runs 8 instances, the application can open up to 240 connections. That figure must be checked against the connection budget of the database and other applications. The per-instance pool limit can be estimated using the formula:

**Max pool per instance ≤ (connection budget allocated to the app − reserve) / max number of instances**

This is a starting point for budgeting; the final configuration also depends on query duration, concurrency level, number of databases, and other workloads.

## 4. Allocation, Usage, and Reclamation Lifecycle

A resource with a clear lifecycle typically goes through three steps:

1. **Acquire:** request permission to use or obtain a resource from the system or a pool. This step may succeed immediately, wait, or fail.
2. **Use:** use the resource within the required scope. Resource hold duration should be short and bounded.
3. **Release:** return the resource to the pool or close an opened resource. Reclamation must occur on success as well as on exceptions, timeouts, or request cancellation.

If the release step is skipped, the resource can be retained unintentionally. A connection not returned to the pool reduces the number of connections available to other requests. An unclosed file or socket can exhaust descriptors. A listener or callback holding a reference to an unneeded object can prevent the garbage collector from reclaiming that memory.

In Java, try-with-resources ensures objects implementing `AutoCloseable` are closed even if an exception occurs inside the block:

~~~java
String sql = "SELECT id, name FROM customers WHERE id = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, customerId);

    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            return new Customer(
                resultSet.getLong("id"),
                resultSet.getString("name")
            );
        }
    }
}
~~~

With a connection pool, calling `close` on a `Connection` typically returns it to the pool rather than closing the physical connection. You must understand the contract of the library in use to avoid closing the wrong resource or holding a connection for too long. Avoid holding a connection while performing non-database work, such as calling an external API or waiting for user input.

Several principles keep the lifecycle safe:

- Clearly define which component owns a resource and which component is responsible for releasing it.
- Place release operations in a `finally` block or use an appropriate auto-closing construct.
- Do not double-release if the API forbids it; design close operations so that post-close state is well-defined.
- When cancelling a task, verify whether ongoing I/O operations and held resources are cancelled or closed.
- For pooled resources, return them to the proper pool and do not continue using them after release.
- Never hold scarce resources while waiting on an independent, long-running operation.

## 5. Concurrency Limits, Pools, and Queues

Pools and queues must be bounded. An undersized pool can limit throughput even when the dependent service still has capacity; an oversized pool can push excessive load onto the database or downstream services and overload them. An unbounded queue can mask insufficient processing capacity for a while, at the cost of steadily increasing latency and memory usage.

A thread pool configuration with a bounded queue in Java can be created as follows:

~~~java
ExecutorService executor = new ThreadPoolExecutor(
    16,
    16,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(200),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

In this example, at most 16 workers process tasks and the queue holds at most 200 waiting tasks. When both workers and queue are full, the rejection policy signals that the executor is not accepting more tasks. The application must handle that rejection, such as returning an appropriate overload error, throttling work intake, or routing the work to a pre-designed alternate flow. Never silently drop tasks if the business logic requires complete processing.

When the application shuts down, the executor must be closed gracefully:

~~~java
executor.shutdown();
try {
    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
        executor.shutdownNow();
    }
} catch (InterruptedException exception) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
~~~

Limiting concurrency with a `Semaphore` is suitable when protecting a processing section or a dependent service:

~~~java
if (!semaphore.tryAcquire(50, TimeUnit.MILLISECONDS)) {
    throw new ServiceBusyException();
}

try {
    return callExpensiveDependency();
} finally {
    semaphore.release();
}
~~~

The wait timeout for acquiring a permit must align with the request deadline. If a permit cannot be acquired within the allowed time, failing fast is usually better than keeping the request in a long queue where it will almost certainly expire.

Control mechanisms typically work together:

- **Bounded pool:** limits the number of resources created or borrowed concurrently.
- **Bounded queue:** caps waiting tasks; when full, an explicit policy is required.
- **Admission control:** decides whether to accept additional requests based on current capacity.
- **Backpressure:** slows down or signals upstream callers to reduce their sending rate when downstream cannot keep up.
- **Bulkhead:** isolates resource budgets across workload groups or dependencies so one overloaded group does not consume all resources of another.
- **Rate limit:** caps request rate per user, tenant, or endpoint.

Limits should be set according to real capacity and verified under load testing. There is no universal thread, connection, or queue size that fits every application.

## 6. Timeouts and Deadlines

Timeouts set an upper bound on how long the application waits for an operation. Without timeouts, a connection or task can be held indefinitely when a dependent service hangs or the network fails. In that scenario, the pool gradually fills up even though no requests are completing.

Common timeouts include:

| Timeout type | What it bounds |
|---|---|
| Connection timeout | Time allowed to establish a network connection |
| Pool acquisition timeout | Time spent waiting to borrow a connection or resource from a pool |
| Read timeout | Time spent waiting to read data from a socket |
| Write timeout | Time allowed to send data |
| Query timeout | Execution time of a query |
| Idle timeout | Duration an idle connection is retained |
| Request deadline | Total end-to-end time allowed to process a request |

Per-layer timeouts must coordinate with the overall deadline. For example, if a request has only 800 ms remaining before expiration, a downstream dependency call should not wait another 2 seconds. The application should propagate the remaining budget to subsequent steps and stop work once the deadline has passed.

Timeouts must also be paired with cancellation and release behavior. Timing out on the caller side does not guarantee that server-side work or a database query automatically stops. Verify whether the library, driver, and protocol support cancellation; otherwise, downstream operations may keep consuming resources after the caller has given up.

## 7. JVM Memory and Container Limits

In a JVM, the heap is only one part of process memory. A heap limit such as `Xmx` does not represent the total memory a container must allocate. A realistic memory budget must account for:

- Heap holding application objects.
- JVM metaspace and code cache.
- Direct buffers and off-heap memory regions.
- Native memory allocated by the JVM, native libraries, and the OS for the process.
- Platform thread stacks.
- Data structures, buffers, and internal memory used by libraries.
- Headroom for load fluctuations and operational activities.

Therefore, if a container memory limit is 2 GiB, you should not default `Xmx` to the full 2 GiB. The JVM and application also need memory outside the heap. Configurations must be verified with real measurements when running inside the target container type and deployment limits.

Heap growth can result from high object allocation rates, cache growth, unintended reference retention, or leaks. Off-heap growth may not show up fully in heap charts. When a container is terminated for exceeding its memory limit, a heap dump might not be captured in time; both process and container memory usage must be monitored.

CPU also has container-level limits. High CPU utilization can come from compute-heavy workloads; CPU throttling can occur when a process tries to use more CPU than its allocated quota. In that case, latency rises even when the physical host still has unused CPU available for other workloads.

## 8. Recognizing Bottlenecks and Resource Leaks

A **bottleneck** occurs when a resource or component limits the processing rate of the entire system. A **leak** occurs when a resource is allocated but never released, or is no longer needed yet remains retained. Both phenomena can appear together, but their diagnostic approaches differ.

| Observed symptom | Possibilities to investigate |
|---|---|
| Sustained high CPU, throughput not increasing | Compute-heavy tasks, CPU-intensive loops, lock contention, or CPU quota |
| Low CPU yet requests remain slow | Waiting on I/O, exhausted pools, locks, slow dependencies, or long queues |
| Post-GC heap continuously climbs across cycles | Retained object references, unbounded caches, or growing workload |
| Heap is stable while container memory rises | Direct buffers, native memory, thread stacks, or native libraries |
| Thread count steadily climbs | Unbounded thread creation, unclosed executors, or stuck tasks |
| Thread pool constantly busy, queue growing | Insufficient workers, slow tasks, or downstream bottleneck |
| Connection pool has many waiting requests | Connections held too long, slow queries, undersized pool, or missing releases |
| File descriptors continuously increase | Unclosed files, sockets, or streams |
| Timeouts and dependency errors increase | Overloaded dependency, network issues, misconfigured timeouts, or retry amplification |

A diagnostic workflow can begin with the following steps:

1. Determine the scope of impact: one endpoint, one instance, the entire service, or a dependency.
2. Correlate throughput, latency, error rate, and concurrency along the same timeline.
3. Inspect CPU, throttling, heap, GC, process memory, threads, queues, descriptors, and pools.
4. Identify which resource is near its limit or trending steadily upward.
5. Use thread dumps to find threads waiting on locks, I/O, or stuck; use heap dumps to find objects retaining large memory; use Java Flight Recorder or profiling tools to inspect CPU, allocations, and runtime behavior.
6. Correlate with logs and the timing of deployments, configuration changes, or dependency incidents.
7. After remediation, verify that metrics return to a steady state and test under similar load to prevent recurrence.

Do not conclude there is a memory leak from a single heap spike. Heap can naturally grow under high load and drop after GC. Likewise, a full thread pool at a single moment does not prove a thread leak. You need to observe trends, behavior after load subsides, and correlations across metrics.

## 9. Design Principles for Safe Resource Usage

**Set intentional limits.** Pools, queues, caches, and concurrent task counts need explicit bounds. Configuration values must be grounded in the runtime and dependency budgets.

**Release close to allocation.** Place acquire and release in the same easily audited scope. Use try-with-resources or `finally` to guarantee release on exceptions.

**Wait with a time limit.** Every resource wait or critical I/O operation needs an appropriate timeout. Use an end-to-end deadline to prevent per-layer waits from accumulating excessively.

**Shed load before the bottleneck.** Rejecting or slowing requests when the system is full protects the rest of the system. Retries must have caps, backoff, and jitter; continuous retries can overload a dependency further.

**Isolate workloads.** Background jobs, interactive requests, and administrative tasks may require separate pools or quotas. One slow processing group should not consume all capacity meant for critical paths.

**Monitor both counts and wait times.** Knowing a pool has 20 connections is not enough; you need to know how many are active, how many are idle, how long requests wait, and how many timeouts occur.

**Budget system-wide.** When scaling replicas, recalculate total connections, threads, memory, and load hitting dependencies. A configuration that is safe for one instance may be unsafe when multiplied across many instances.

**Test under load and failure.** Testing should cover normal load, peak load, slow dependencies, timeouts, request cancellation, and shutdown. Observe recovery behavior after load drops.

Java virtual threads can help handle many blocking operations at lower cost than creating one platform thread per request. However, virtual threads do not increase database capacity, socket limits, or CPU. Scarce downstream resources still require appropriate pools, semaphores, timeouts, and concurrency limits.

## 10. End-to-End Example: A Database-Backed API

Suppose an API receives a request, reads data from a database, and calls a profile service. A controlled design might include:

1. Admission control limits concurrent requests and rejects early when the system is overloaded.
2. Workers or execution mechanisms bound task concurrency and queue length.
3. Database connections are borrowed from a bounded pool; acquisition wait has a timeout.
4. Queries have a query timeout; the connection is returned to the pool immediately after the query completes.
5. The profile service call has connect/read timeouts and uses the remaining request deadline.
6. Retries apply only to retryable errors, with a max attempt count and backoff.
7. Metrics track request latency, queue wait, pool active/idle/pending counts, query latency, timeouts, CPU, and memory.

If the database slows down, the pool can fill up and requests begin waiting. An unbounded queue will retain more requests, increase memory usage, and cause many requests to miss their deadlines. With a bounded queue and explicit timeouts, the application can signal overload early, keeping in-flight requests controllable. Metrics on pool wait and query latency then reveal whether the bottleneck lies in connection acquisition or in query execution.

This example shows that resource limits, the acquire-use-release lifecycle, timeouts, admission control, and observability must work together. Simply increasing pool size can shift the bottleneck from the application to the database; simply adding threads can increase the number of requests waiting on the database; and simply increasing memory only delays—rather than solves—an unbounded queue.

## 11. Application Review Checklist

- [ ] Listed critical resources and their limits across application, runtime, container, and dependencies.
- [ ] Every critical pool, queue, and cache has a size limit or eviction/bounding policy.
- [ ] Each resource has a clear owner and release path.
- [ ] Pool waits, I/O operations, and dependency calls have appropriate timeouts.
- [ ] Requests carry an overall deadline; sub-operations respect the remaining time budget.
- [ ] Explicit policies exist when queues or pools are full: rejection, backpressure, or appropriate fallback.
- [ ] Total connections and load are calculated across all replicas.
- [ ] Container memory budget includes heap, off-heap, native memory, and thread stacks.
- [ ] Metrics track utilization, pending counts, wait times, timeouts, and errors.
- [ ] Operational procedures exist for capturing thread dumps, heap dumps, or profiling during investigations.
- [ ] Tested behavior under slow dependencies, request cancellation, and application shutdown.

## Conclusion

Runtime resources are finite and are frequently shared across many requests, threads, or instances. A stable application must know which resources it consumes, where its limits lie, who owns each resource, and when each resource is returned. Bounded pools, bounded queues, timeouts, deadlines, backpressure, and monitoring turn resource sharing into predictable behavior. When bottlenecks or leaks occur, correlating trends across CPU, memory, threads, descriptors, pools, and latency points directly to the area that needs attention.
