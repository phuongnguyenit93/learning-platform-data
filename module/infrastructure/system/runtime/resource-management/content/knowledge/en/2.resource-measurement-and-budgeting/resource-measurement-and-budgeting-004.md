# Budgeting CPU, Heap, Native Memory, and Thread Counts

A runtime application only operates reliably when the resources it consumes stay within the limits the environment can provide. If the heap is set too large, the JVM can push total process memory past the container's memory limit. If too many threads are created, stack memory and scheduling overhead increase. If less CPU is allocated than processing requires, queues and latency grow; if too much CPU or too many connections are allocated while dependencies cannot keep up, resources are still wasted.

**Resource budgeting** is the practice of dividing CPU and memory capacity into portions with clear purposes, limits, and headroom. For a Java application, you need separate budgets for CPU, Java heap, native memory, and threads, then verify the total at the process and container levels. Numbers must derive from measured load, deployment limits, and service objectives; you should not copy a template configuration and apply it blindly to every application.

Within runtime resource management, budgets must be tied to allocation and reclamation lifecycles, timeouts, load limits, JVM/container metrics, and the ability to detect bottlenecks or leaks. The goal is to enable the application to handle expected load, absorb reasonable variance, and degrade in a controlled way when reaching limits.

## 1. What Does a Resource Budget Include?

A request may consume CPU for computation, heap to hold objects, native memory for buffers or system libraries, and threads to execute or wait on I/O. These components are interconnected:

```mermaid
flowchart TD
    A[Container resource limits] --> B[CPU budget]
    A --> C[Memory budget]
    C --> D[Java heap]
    C --> E[Native memory]
    E --> F[Thread stacks]
    E --> G[Direct buffers, metaspace, JVM and native libraries]
    B --> H[Threads and worker pools]
    D --> I[Objects, caches, request data]
    H --> J[Concurrency and queues]
    I --> J
    G --> J
```

| Component | Budget meaning | Risk when uncontrolled |
|---|---|---|
| CPU | Allocated compute capacity and headroom for load increases | CPU throttling, runnable queues, rising latency |
| Java heap | Capacity for objects and collections on the heap | Overly frequent GC, long pauses, `OutOfMemoryError` |
| Native memory | Off-heap memory for JVM, stacks, direct buffers, and native libraries | RSS exceeds limit even when heap is low, container OOM-killed |
| Thread | Number of threads allowed to exist and run concurrently | Stack memory consumption, context switching, PID or file descriptor exhaustion |
| Queue and concurrency | Number of work items admitted, waiting, and processed simultaneously | Unbounded queue growth, prolonged object retention, higher latency and memory pressure |

Budgets must be consistent. For instance, increasing concurrent requests typically increases live objects, held buffers, and connection demand. Thus, limits on CPU, heap, native memory, threads, and queues cannot be designed in isolation.

## 2. Starting from Deployment Limits and Service Objectives

Before calculating budgets, clearly define the scope:

- Is the application running on a VM, bare metal, or container; if in a container, what are the CPU and memory requests/limits?
- Which endpoints, consumers, or jobs does one instance handle? What are normal load rates, peak load rates, and data sizes?
- What are the targets for throughput, p95/p99 latency, error rate, and recovery time?
- Are there sidecars, agents, or auxiliary processes sharing the container/pod limits?
- Which JVM, framework, native libraries, and threading model are in use?

Distinguish limits at the process, container, pod, and node levels. If a pod contains multiple containers, their combined demand must fit within node capacity and allocation policies. If a container has its own memory limit, the JVM and every native portion of the process must all fit within that limit. You cannot simply add heap alone and treat it as total required memory.

Budgets are typically expressed in three layers:

1. **Hard limits:** CPU quota, memory limit, PID limit, or platform-enforced caps.
2. **Operational budget:** the portion of resources expected to be used by the application at target load.
3. **Headroom:** remaining capacity reserved for bursts, GC, data variance, background activity, and measurement error.

Headroom is not capacity meant to be consumed by default. If the application continually taps into this reserve, re-evaluate load, configuration, or provisioned capacity.

## 3. Budgeting CPU

### 3.1. Understanding Effective CPU Capacity

A CPU budget is typically expressed in cores or vCPUs available to the process. Inside a container, check the CPU limit/quota and the number of CPUs visible to the JVM. Free CPU on the node does not mean the container is allowed to use all of that capacity.

Application CPU is spent across many activities:

- Business logic on requests or messages.
- Parsing, validation, serialization, compression, encryption, and decryption.
- Garbage collection, JIT compilation, and internal JVM operations.
- Schedulers, frameworks, logging, metrics, and background tasks.
- Native libraries or agents running in the same process.

When sizing a CPU budget, measure CPU for the entire process/container and use a profiler to inspect internal consumers. Measuring only business function duration can miss GC, JIT, or native libraries.

### 3.2. Estimating CPU Demand from Load

A simple way to estimate demand is multiplying processing rate by average CPU time per unit of work:

\[
\text{Required CPU cores} \approx \lambda \times S_{CPU}
\]

Where:

- \(\lambda\) is throughput, in requests or jobs per second.
- \(S_{CPU}\) is CPU time consumed per request or job, in seconds.

The result is in cores. This is the average CPU needed to process that load, excluding headroom and temporal fluctuations. If you want to maintain a target utilization \(U\), you can estimate required provisioned capacity:

\[
\text{CPU capacity} \approx \frac{\lambda \times S_{CPU}}{U}
\]

\(U\) is a target utilization ratio below 1, chosen based on workload characteristics and latency objectives. This is an initial planning tool; validate with load tests because CPU time and performance do not always scale linearly with load.

**Example:** an instance is expected to receive 80 requests/second. Each request consumes an average of 12 ms of CPU, i.e. 0.012 seconds:

\[
80 \times 0.012 = 0.96\ \text{core}
\]

If you choose an illustrative target utilization of 65%, estimated CPU capacity is:

\[
0.96 / 0.65 \approx 1.48\ \text{vCPU}
\]

A 2 vCPU limit can serve as a starting point for load testing in this example. The final result still depends on bursts, GC, background tasks, throttling, parallel processing time, and latency targets. The 65% figure is not a mandatory threshold for all systems.

### 3.3. Metrics Used for Validation

| Metric | How to interpret |
|---|---|
| Process/container CPU usage | Actual CPU currently consumed |
| CPU quota and throttling | Whether the process is capped by quota despite available node CPU |
| CPU time per request or job | Computational cost of each workload type |
| Runnable threads and run queue | Whether many threads are ready to run but waiting for CPU |
| JFR/profiler | Which methods, call paths, or JVM activities consume CPU |
| Throughput and p95/p99 latency | Whether performance degrades as CPU increases |

Sustained high CPU usage accompanied by throttling and rising latency signals that the CPU budget needs review. Low CPU usage paired with high latency may stem from I/O, locks, or queues; do not automatically add CPU.

### 3.4. Setting Limits and Headroom

- Set CPU requests/limits aligned with actual capacity and deployment policies.
- Measure both baseline and peak load; avoid relying solely on averages.
- Monitor throttling and latency together to observe quota impact.
- Cap CPU-bound workers. Concurrent compute worker counts must be validated against effective cores and task characteristics.
- Reserve capacity for GC, JIT, and background activities; do not budget assuming 100% of CPU goes to business logic.

Adding threads does not increase CPU quota. When cores are already busy, adding CPU-bound threads can increase context switching and latency without increasing throughput.

## 4. Budgeting Java Heap

### 4.1. What Does the Heap Serve?

The Java heap is the JVM region used to allocate most Java objects. The heap needs enough room for the live working set, temporary objects created during processing, and fluctuations caused by allocation/reclamation rates. A heap budget must rely on post-GC behavior and realistic load, not merely input data sizes.

Common heap consumers:

- Objects and collections tied to in-flight requests.
- Query results, messages being consumed, and batches in progress.
- Caches, sessions, application-level metadata, and shared data.
- Temporary objects produced by parsing, mapping, serialization, and logging.
- Work queues waiting for execution.

### 4.2. Determining the Heap Budget

Track at least the following metrics:

- Heap used and heap committed.
- Heap after GC cycles appropriate for the collector in use.
- Allocation rate and promotion rate into long-lived regions.
- GC frequency, pause duration, and CPU spent on GC.
- Live object counts, cache sizes, and data retained by queues.

Post-GC heap indicates how much data remains retained at the time of measurement. If this baseline climbs steadily across multiple equivalent load cycles, investigate object retention, caches, or leaks. If heap rises rapidly then drops sharply after GC, the issue may be allocation pressure or overly large batches.

One planning approach is starting from the live set at target load, adding growth margin and room for allocation bursts/GC, then testing under normal load, peak load, and recovery scenarios to verify. There is no single fixed reserve ratio suitable for every garbage collector and workload.

### 4.3. Choosing Xms and Xmx

`-Xmx` sets the maximum heap limit. `-Xms` sets the initial heap size. Both values influence how the JVM uses memory and how the heap expands.

```bash
java -Xms512m -Xmx1024m -jar app.jar
```

The example above illustrates syntax only; these values are not recommended defaults. When choosing them:

- Ensure `Xmx` fits inside the total process/container memory budget.
- Do not set `Xmx` equal to the full memory limit because the JVM still needs native memory and headroom.
- Choose `Xms` based on startup behavior, load stability, and environment memory policies.
- Re-measure RSS and post-GC heap during long runs; heap max cannot represent total process memory.
- Account for heap limits when running multiple instances on the same node so their sum does not exceed machine capacity.

Raising `Xmx` can reduce GC when the heap is genuinely undersized, but it also raises the amount of memory the JVM can consume. If the root cause is an unbounded cache, overly long queues, or a leak, increasing heap only delays hitting the limit.

## 5. Budgeting Native Memory

### 5.1. Why Heap Is Not Total Memory

A JVM process uses memory outside the Java heap. Major components include:

| Native component | Example |
|---|---|
| Metaspace | Metadata of loaded classes |
| Code cache | Machine code compiled by JIT |
| Thread stacks | Stacks of platform threads |
| Direct buffers | Off-heap buffers used for I/O or libraries |
| JVM and native libraries | Internal JVM structures, JNI, TLS, compression, or system libraries |
| Allocators and memory mappings | Native allocators, memory mapping, and runtime regions |

Consequently, a process with low heap usage can still consume high RSS. Conversely, `Xmx` is a maximum heap cap, not a guarantee that the entire capacity is always resident in RAM. Monitor heap, native memory, RSS, and container memory together.

### 5.2. Total Memory Budget Formula

You can start with the model:

\[
M_{container} \geq M_{heap} + M_{native} + M_{headroom}
\]

Where:

- \(M_{container}\) is the available container memory limit.
- \(M_{heap}\) is the planned maximum heap budget.
- \(M_{native}\) is the budget for metaspace, code cache, thread stacks, direct buffers, JVM, and native libraries.
- \(M_{headroom}\) is the reserve for variance, measurement error, and uncategorized activity.

This is a budgeting model to avoid over-allocation; when cross-checking metrics, pay attention to how the platform accounts for memory usage, page cache, and reserved/committed regions. Do not blindly sum all virtual memory values because they can overlap or remain uncommitted/non-resident.

### 5.3. Measuring and Controlling Native Memory

- Track container memory/RSS alongside heap to detect diverging growth.
- Monitor metaspace, code cache, direct buffers, and thread counts using appropriate JVM metrics.
- Enable Native Memory Tracking (NMT) in supported environments to break down JVM native allocation categories; weigh observation overhead and JVM-version configuration details.
- Inspect JNI libraries, drivers, network clients, and native components when RSS grows without explanation in heap dumps.
- Cap direct memory if the application uses direct buffers and the API/JVM supports suitable configuration.
- Close files, sockets, streams, and connections on proper lifecycles; release buffers according to library ownership rules.

Steadily rising native memory can result from leaks, unbounded native caches, thread growth, or workloads creating many direct buffers. Analyze by category rather than drawing conclusions from a single RSS snapshot.

## 6. Budgeting Thread Counts

### 6.1. What Do Threads Cost?

A platform thread typically has its own stack along with management structures and scheduling overhead. More threads can increase:

- Native memory devoted to stacks and thread structures.
- Number of threads the scheduler must manage and context-switching overhead.
- Number of file descriptors, sockets, or connections that can be opened concurrently.
- Number of requests simultaneously holding objects, buffers, and query results.
- Lock contention and pressure on dependencies.

Hence, a thread budget must be set alongside memory budgets, concurrency limits, connection pools, and queue limits.

### 6.2. Estimating Stack Memory

For platform threads, stack allocation can be roughly estimated as:

\[
M_{stack,reserve} \approx N_{platform} \times S_{stack}
\]

Where \(N_{platform}\) is the number of platform threads and \(S_{stack}\) is the configured or environment-default stack size. This estimates reserved stack space; actual committed/resident memory may be lower and accounting depends on the OS/JVM.

Illustrative example: if stack size is configured to 1 MiB and the process has 200 platform threads, simple multiplication estimates roughly 200 MiB of reserved stack. This is not the total native cost of 200 threads, nor does it prove all 200 MiB are resident. Measure in the actual runtime environment.

### 6.3. Distinguishing CPU-Bound and I/O-Bound Threads

- **CPU-bound workers:** threads frequently performing computation. Concurrent workers should be capped based on effective CPU capacity and benchmark results. Creating too many workers increases CPU contention.
- **Blocking I/O-bound workers:** threads may spend significant time waiting on databases or networks. Concurrency higher than core count may be needed, yet must remain bounded by dependency capacity, connection pools, memory, and latency.
- **Async/non-blocking:** avoids holding a platform thread during I/O waits, though in-flight tasks, callbacks, buffers, and queues still require management.
- **Virtual threads:** reduce the Java-level cost of creating many blocking execution flows in suitable workloads, but do not remove limits on CPU, native memory, sockets, connection pools, or waiting requests. Do not assume infinite concurrency can be accepted.

### 6.4. Estimating Concurrency

Little's Law provides a way to estimate the number of items inside the system:

\[
L = \lambda \times W
\]

Where \(L\) is the average number of in-flight requests, \(\lambda\) is throughput, and \(W\) is the average time a request stays in the system. If a service receives 100 requests/second and each has an average response time of 0.2 seconds, average in-flight requests are roughly 20.

This number helps estimate required concurrency, not prescribe a thread count directly. With blocking I/O, worker count may relate to concurrency, yet also depends on CPU time, wait time, queues, and dependency limits. With async or virtual threads, in-flight tasks can exceed concurrently executing OS threads.

### 6.5. Setting Thread and Pool Limits

- Separate pools by work type when CPU-bound and I/O-bound workloads need isolation.
- Set upper bounds on workers and queues; define full-queue behavior such as rejection, controlled errors, or backpressure.
- Monitor active, idle, queued, rejected counts, and worker acquisition wait time.
- Set timeouts on blocking operations and cancel work once deadlines expire.
- Do not enlarge thread pools to compensate for a slow database or an undersized connection pool.
- Track total process threads, stacks, file descriptors, sockets, and container/node PID limits.

## 7. Combining the Four Budgets

CPU, heap, native memory, and threads must be balanced within a single model. Common interactions include:

| Change | Potential impact | Check alongside |
|---|---|---|
| Increase threads | Increases stack/native memory, concurrency, and CPU contention | RSS, thread count, CPU throttling, queues, dependency latency |
| Increase heap | Increases maximum memory the JVM may use; can alter GC behavior | RSS/container memory, native headroom, post-GC heap, GC pauses |
| Increase concurrency | Increases live objects, buffers, connections, and waiting work | Heap, direct memory, threads, connection pools, queues |
| Increase CPU quota | Can increase processing capacity if CPU is the bottleneck | Throughput, CPU time/request, throttling, dependency capacity |
| Increase connection pool | Increases concurrent connections to dependencies | Database capacity, active/pending counts, latency, sockets, and memory |

For example, increasing a thread pool from 100 to 300 can allow more requests to hold query results and buffers simultaneously. Heap rises from more live objects, direct memory rises from more concurrent data transfers, while the database may receive more concurrent queries than it can serve. Looking only at thread count or CPU can miss this cascading effect.

## 8. Example Budget for a Container

Suppose a Java service runs in a container with a 2 GiB memory limit and a 2 vCPU limit. This is an illustrative calculation explaining allocation, not a universal configuration.

### 8.1. Memory Allocation

| Line item | Illustrative budget |
|---|---:|
| Max Java heap (`Xmx`) | 1,280 MiB |
| Native memory | 512 MiB |
| Headroom | 256 MiB |
| **Total** | **2,048 MiB (2 GiB)** |

Within the 512 MiB native memory budget, operations can maintain a sub-table tracking metaspace/code cache, direct buffers, thread stacks, and JVM/native libraries. For example, if 160 platform threads are configured with a 1 MiB stack, estimated reserved stack is 160 MiB; the remainder goes to other native categories. Re-measure because reserved stack does not mean all of it is resident and native usage varies by library.

The 256 MiB headroom is the reserve in this example. If load tests show native memory or RSS exceeding budget, reduce heap, concurrency, or native usage, or adjust deployment limits after confirming node capacity. Do not treat headroom as space to use casually without monitoring.

### 8.2. CPU Allocation

With 2 vCPUs, measure CPU time/request under representative load. If target throughput is 80 requests/second and each request needs 12 ms of CPU, average demand is roughly 0.96 cores. Also examine GC, JIT, logging, and background tasks; then run peak load to inspect CPU throttling, p95/p99, and throughput.

### 8.3. Thread and Concurrency Allocation

Size CPU-bound workers according to measured CPU capacity. Size I/O concurrency based on wait durations and database/HTTP client limits. If in-flight requests increase, check held objects, direct buffers, and connections. Queues must be bounded so excess load does not turn into unbounded memory growth.

### 8.4. Validating the Budget

Test at least the following scenarios:

1. Normal load long enough to verify stable post-GC heap and RSS.
2. Peak or burst load to observe CPU throttling, queues, threads, and memory headroom.
3. Slow dependencies to verify timeouts, backpressure, waiting request counts, and resource release.
4. Larger payload sizes to surface allocation pressure, cache growth, or native buffer growth.
5. Restarts or multi-instance scaling to check total CPU/memory demand at the node level.

Only approve the budget when metrics stay within limits and latency/throughput targets are met across representative scenarios.

## 9. Process for Establishing and Tuning Budgets

### Step 1: Document Limits and Targets

Tabulate CPU limit, memory limit, PID limit, throughput, target latency, data sizes, and expected concurrency. Note whether figures come from deployment configuration or measurements.

### Step 2: Measure Baseline

Collect process/container CPU, throttling, post-GC heap, allocation rate, GC pauses, RSS, direct memory, metaspace, thread count, queues, connection pools, and dependency latency. Measure under repeatable load conditions.

### Step 3: Allocate Initial Budgets

Estimate CPU from CPU time and throughput; heap from live set and allocation; native memory from allocation categories; threads from processing model, concurrency, and stacks. Leave headroom suited to real-world variance.

### Step 4: Place Protective Limits

Set `Xmx`, direct memory limits where applicable, worker/queue bounds, timeouts, connection pools, request/batch size limits, and cache limits. Ensure every resource has clear reclamation or lifecycle rules.

### Step 5: Load Test and Tune in a Controlled Manner

Step up load incrementally, recording throughput, p95/p99, errors, CPU, GC, RSS, and queues. Change one group of parameters at a time so impact can be isolated. When adjusting heap, threads, or pools, inspect related budgets rather than watching only the metric you tuned.

### Step 6: Operationalize the Budget

Set alerts before hitting hard limits. Track trends across releases and load cycles. Update budgets whenever JVM, libraries, caches, data sizes, replica counts, or container limits change.

## 10. Common Mistakes

- **Setting `Xmx` equal to the memory limit.** The JVM still needs native memory, thread stacks, direct buffers, and headroom.
- **Using heap usage to represent total RAM.** RSS/container memory can rise from native memory even when heap stays flat.
- **Sizing CPU from host core count.** Containers may receive a smaller quota; use the actual CPU capacity the process is allowed to consume.
- **Adding threads when CPU is already saturated.** This typically increases contention and stack cost.
- **Adding threads or connections to handle slow dependencies.** Dependencies may overload further while queues grow.
- **Treating virtual threads as unlimited concurrency.** Sockets, heap, native memory, CPU, and dependencies remain bounded.
- **Measuring only at average load.** Bursts, large batches, and slow dependencies can unbalance the budget.
- **Having unbounded queues.** Unbounded queues retain requests and objects longer, steadily increasing memory pressure.
- **Treating headroom as wasted capacity.** Headroom protects the application against variance and measurement error.
- **Tuning multiple parameters at once.** Makes it hard to tell which change produced the result or caused an outage.

## 11. Operational Checklist

Before releasing or increasing load, verify the following:

- [ ] CPU limits/quotas are reconciled against CPU time and target throughput.
- [ ] CPU throttling, runnable threads, and latency are monitored.
- [ ] `Xmx` fits within the total memory budget, accounting for native memory and headroom.
- [ ] Post-GC heap, allocation rate, and GC pauses have baselines.
- [ ] RSS/container memory is tracked alongside heap.
- [ ] Metaspace, direct buffers, thread stacks, and native usage have appropriate observability.
- [ ] Thread pools and queues are bounded; full-queue behavior is defined.
- [ ] Connection pools match database/target service capacity.
- [ ] Timeouts, deadlines, backpressure, and resource reclamation rules are established.
- [ ] Load tests cover peak load, bursts, large payloads, and slow dependencies.
- [ ] Headroom is preserved and alerts fire before hitting hard limits.

CPU, heap, native memory, and thread budgets form one unified model of how an application consumes resources. Start from deployment limits and measured load, estimate each component, set limits with headroom, and validate via load tests and operational metrics. When a metric approaches its limit, trace the cause across requests, queues, JVM, container, and dependencies to tune the right component. This keeps runtime performance predictable and prevents growth in one resource category from exhausting the rest.
